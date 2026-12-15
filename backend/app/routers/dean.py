"""Dean (super_admin) domain FastAPI router matching docs/api-contract.md."""
from datetime import datetime, timedelta, timezone
import secrets
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
from app.core.names import doctor_display_name
from app.core.security import hash_password
from app.db.session import get_db
from app.deps.auth import require_role
from app.models.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Broadcast,
    Course,
    Department,
    Enrollment,
    Message,
    PointsLedger,
    QuizAttempt,
    Rating,
    Setting,
    Submission,
    User,
)

router = APIRouter(prefix="/dean", tags=["super_admin"])


class CreateDepartmentRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=10)
    college: str = Field(default="Faculty of Computing & Information Technology", max_length=160)
    admin_full_name: str = Field(..., min_length=1, max_length=120)
    admin_email: str = Field(..., min_length=3, max_length=120)


class UpdateSettingsRequest(BaseModel):
    absence_warning_threshold: int | None = None
    rating_cooldown_days: int | None = None
    points_submission_on_time: int | None = None
    points_quiz_completion: int | None = None
    points_attendance_present: int | None = None


class SendDeanMessageRequest(BaseModel):
    audience: str = Field(..., min_length=1)
    department_id: str | None = None
    course_id: str | None = None
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1)


def _utc_naive() -> datetime:
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def _iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def _period_start(period: str) -> datetime | None:
    if period == "last_week":
        return _utc_naive() - timedelta(days=7)
    if period == "last_30_days":
        return _utc_naive() - timedelta(days=30)
    return None


def _assignments_in_period(
    db: Session,
    course_ids: list[str],
    period_start: datetime | None,
) -> list[Assignment]:
    if not course_ids:
        return []
    stmt = select(Assignment).where(
        Assignment.course_id.in_(course_ids),
        Assignment.created_at <= _utc_naive(),
    )
    if period_start is not None:
        stmt = stmt.where(
            Assignment.due_date >= period_start,
            Assignment.due_date <= _utc_naive(),
        )
    return db.scalars(stmt).all()


def _course_submission_metrics(
    db: Session,
    course_id: str,
    assignments: list[Assignment],
    academic_level: str | None = None,
) -> tuple[list[Submission], int]:
    if not assignments:
        return [], 0

    enrollment_stmt = (
        select(Enrollment.student_id)
        .join(User, Enrollment.student_id == User.id)
        .where(Enrollment.course_id == course_id, User.role == "student")
    )
    if academic_level is not None:
        enrollment_stmt = enrollment_stmt.where(
            User.academic_level == academic_level,
            User.disabled.is_(False),
        )
    enrolled_ids = set(db.scalars(enrollment_stmt).all())
    assignment_ids = [assignment.id for assignment in assignments]
    submissions = db.scalars(
        select(Submission).where(Submission.assignment_id.in_(assignment_ids))
    ).all()
    valid_submissions = {
        (submission.assignment_id, submission.student_id): submission
        for submission in submissions
        if submission.student_id in enrolled_ids and submission.submitted_at <= _utc_naive()
    }
    return list(valid_submissions.values()), len(enrolled_ids) * len(assignments)


def _student_points_for_period(
    db: Session,
    student_id: str,
    period_start: datetime | None,
    period_end: datetime,
) -> int:
    submission_event = select(Submission.id).where(
        Submission.id == PointsLedger.reference_id,
        Submission.student_id == PointsLedger.student_id,
        Submission.is_late.is_(False),
        Submission.submitted_at <= period_end,
    )
    quiz_event = select(QuizAttempt.id).where(
        QuizAttempt.id == PointsLedger.reference_id,
        QuizAttempt.student_id == PointsLedger.student_id,
        QuizAttempt.submitted_at <= period_end,
    )
    attendance_event = (
        select(AttendanceRecord.id)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .where(
            AttendanceSession.id == PointsLedger.reference_id,
            AttendanceRecord.student_id == PointsLedger.student_id,
            AttendanceRecord.status == "present",
            AttendanceSession.date <= period_end.date(),
        )
    )
    bonus_event = PointsLedger.created_at <= period_end
    if period_start is not None:
        submission_event = submission_event.where(
            Submission.submitted_at >= period_start
        )
        quiz_event = quiz_event.where(QuizAttempt.submitted_at >= period_start)
        attendance_event = attendance_event.where(
            AttendanceSession.date >= period_start.date()
        )
        bonus_event = and_(
            bonus_event,
            PointsLedger.created_at >= period_start,
        )
    eligible_source = or_(
        and_(PointsLedger.source == "submission", exists(submission_event)),
        and_(PointsLedger.source == "quiz", exists(quiz_event)),
        and_(PointsLedger.source == "attendance", exists(attendance_event)),
        and_(PointsLedger.source == "bonus", bonus_event),
    )
    return int(
        db.scalar(
            select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                PointsLedger.student_id == student_id,
                eligible_source,
            )
        )
        or 0
    )


def _get_or_init_settings(db: Session) -> Setting:
    setting = db.scalar(select(Setting))
    if setting is None:
        setting = Setting(
            id="settings-1",
            absence_warning_threshold=2,
            rating_cooldown_days=7,
            points_submission_on_time=50,
            points_quiz_completion=30,
            points_attendance_present=10,
            updated_at=_utc_naive(),
            updated_by=None,
        )
        db.add(setting)
        db.flush()
    return setting


@router.get("/overview/summary")
def get_overview_summary(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    students_count = db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0
    doctors_count = db.scalar(select(func.count(User.id)).where(User.role == "doctor")) or 0
    courses_count = db.scalar(select(func.count(Course.id))) or 0
    departments_count = db.scalar(select(func.count(Department.id))) or 0

    records = db.scalars(select(AttendanceRecord)).all()
    present = sum(1 for r in records if r.status == "present")
    attendance_rate = round((present / len(records)) * 100) if records else 100

    ratings = db.scalars(select(Rating)).all()
    avg_rating = round(sum(r.score for r in ratings) / len(ratings), 2) if ratings else 0.0

    return {
        "dept_count": int(departments_count),
        "total_students": int(students_count),
        "total_doctors": int(doctors_count),
        "total_courses": int(courses_count),
        "college_avg_attendance": int(attendance_rate),
        "college_avg_grade": None,
        "students_count": int(students_count),
        "doctors_count": int(doctors_count),
        "courses_count": int(courses_count),
        "departments_count": int(departments_count),
        "attendance_rate": int(attendance_rate),
        "average_doctor_rating": avg_rating,
        "academic_levels": sorted(
            {
                level
                for level in db.scalars(
                    select(User.academic_level).where(
                        User.role == "student",
                        User.academic_level.is_not(None),
                        User.disabled.is_(False),
                    )
                ).all()
                if level
            }
        ),
    }


@router.get("/departments")
def get_departments(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    departments = db.scalars(select(Department).order_by(Department.name)).all()
    items = []
    for d in departments:
        admin = db.scalar(
            select(User).where(User.department_id == d.id, User.role == "department_admin")
        )
        students = (
            db.scalar(
                select(func.count(User.id)).where(User.department_id == d.id, User.role == "student")
            )
            or 0
        )
        department_courses = db.scalars(
            select(Course)
            .where(Course.department_id == d.id)
            .order_by(Course.code)
        ).all()
        doctors = (
            db.scalar(
                select(func.count(func.distinct(Course.doctor_id)))
                .join(User, Course.doctor_id == User.id)
                .where(
                    Course.department_id == d.id,
                    User.role == "doctor",
                    User.disabled.is_(False),
                )
            )
            or 0
        )
        items.append(
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "college": d.college,
                "admin_name": admin.full_name if admin else None,
                "admin": admin.full_name if admin else None,
                "student_count": int(students),
                "doctor_count": int(doctors),
                "course_count": len(department_courses),
                "students_count": int(students),
                "doctors_count": int(doctors),
                "courses_count": len(department_courses),
                "courses": [
                    {"id": course.id, "code": course.code, "title": course.title}
                    for course in department_courses
                ],
            }
        )
    return items


@router.post("/departments", status_code=201)
def create_department(
    payload: CreateDepartmentRequest,
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    dept = Department(
        id=f"dept-{uuid.uuid4().hex[:12]}",
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        college=payload.college.strip(),
        created_at=_utc_naive(),
    )
    temp_password = secrets.token_urlsafe(10)
    admin = User(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        email=payload.admin_email.strip().lower(),
        password_hash=hash_password(temp_password),
        full_name=payload.admin_full_name.strip(),
        role="department_admin",
        department_id=dept.id,
        university_id=None,
        disabled=False,
        created_at=_utc_naive(),
    )
    db.add(dept)
    db.flush()
    db.add(admin)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "Department name/code or admin email already exists.")
    return {
        "department": {"id": dept.id, "name": dept.name, "code": dept.code},
        "admin": {
            "id": admin.id,
            "full_name": admin.full_name,
            "email": admin.email,
            "temporary_password": temp_password,
        },
    }


@router.get("/departments/{department_id}")
def get_department_detail(
    department_id: str,
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    dept = db.get(Department, department_id)
    if dept is None:
        raise api_error(404, "Department not found.")
    courses = db.scalars(select(Course).where(Course.department_id == department_id)).all()
    course_ids = [course.id for course in courses]
    student_count = db.scalar(
        select(func.count(User.id)).where(
            User.department_id == department_id,
            User.role == "student",
        )
    ) or 0
    assigned_doctor_ids = sorted(
        {course.doctor_id for course in courses if course.doctor_id}
    )
    department_doctors = (
        db.scalars(
            select(User).where(
                User.id.in_(assigned_doctor_ids),
                User.role == "doctor",
                User.disabled.is_(False),
            )
        ).all()
        if assigned_doctor_ids
        else []
    )
    doctor_count = len(department_doctors)
    attendance_records = db.scalars(
        select(AttendanceRecord)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .where(AttendanceSession.course_id.in_(course_ids))
    ).all() if course_ids else []
    present_count = sum(1 for record in attendance_records if record.status == "present")
    avg_attendance = round((present_count / len(attendance_records)) * 100) if attendance_records else None

    setting = _get_or_init_settings(db)
    at_risk_students = []
    for course in courses:
        student_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)).all()
        )
        for student_id in set(student_ids):
            absence_count = db.scalar(
                select(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(
                    AttendanceSession.course_id == course.id,
                    AttendanceRecord.student_id == student_id,
                    AttendanceRecord.status == "absent",
                )
            ) or 0
            if absence_count >= setting.absence_warning_threshold:
                student = db.get(User, student_id)
                at_risk_students.append({
                    "student_name": student.full_name if student else "",
                    "course_code": course.code,
                    "course_name": course.title,
                    "absence_count": int(absence_count),
                })
    at_risk_students.sort(
        key=lambda row: (-row["absence_count"], row["course_name"], row["student_name"])
    )

    month_key = _utc_naive().strftime("%Y-%m")
    students = db.scalars(
        select(User).where(User.department_id == department_id, User.role == "student")
    ).all()
    student_scores = []
    for student in students:
        points_stmt = select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
            PointsLedger.student_id == student.id,
        )
        points_stmt = points_stmt.where(PointsLedger.month == month_key)
        points = db.scalar(points_stmt) or 0
        student_scores.append((student.full_name, int(points)))
    student_scores.sort(key=lambda item: (-item[1], item[0]))
    top_students = [
        {"rank": index + 1, "full_name": name, "points": points}
        for index, (name, points) in enumerate(student_scores[:3])
    ]

    doctor_rows = []
    for doctor in department_doctors:
        doctor_courses = [
            course.title for course in courses if course.doctor_id == doctor.id
        ]
        doctor_rows.append({
            "id": doctor.id,
            "full_name": doctor_display_name(doctor.full_name),
            "courses": doctor_courses,
        })

    course_rows = []
    for course in courses:
        doctor = db.get(User, course.doctor_id) if course.doctor_id else None
        enrolled_count = db.scalar(
            select(func.count(func.distinct(Enrollment.student_id))).where(
                Enrollment.course_id == course.id
            )
        ) or 0
        course_rows.append({
            "id": course.id,
            "code": course.code,
            "title": course.title,
            "doctor": doctor_display_name(doctor.full_name) if doctor else "",
            "enrolled_count": int(enrolled_count),
        })

    return {
        "id": dept.id,
        "dept_name": dept.name,
        "name": dept.name,
        "code": dept.code,
        "college": dept.college,
        "student_count": int(student_count),
        "doctor_count": int(doctor_count),
        "course_count": len(courses),
        "avg_attendance_rate": int(avg_attendance) if avg_attendance is not None else None,
        "top_students": top_students,
        "at_risk_students": at_risk_students,
        "doctors": doctor_rows,
        "courses": course_rows,
    }


@router.get("/analytics")
def get_analytics(
    period: str = Query(default="all"),
    level: str | None = Query(default=None),
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    if period not in {"last_week", "last_30_days", "all_time", "all"}:
        raise api_error(422, "Validation failed", {"period": "Must be last_week, last_30_days, or all_time."})
    available_levels = set(
        db.scalars(
            select(User.academic_level).where(
                User.role == "student",
                User.academic_level.is_not(None),
                User.disabled.is_(False),
            )
        ).all()
    )
    if level is not None and level not in available_levels:
        raise api_error(422, "Validation failed", {"level": "Choose an available academic level."})
    period_start = _period_start(period)
    departments = db.scalars(select(Department).order_by(Department.name)).all()
    period_end = _utc_naive()
    setting = _get_or_init_settings(db)
    comparison = []
    needs_attention = []
    college_attendance_present = 0
    college_attendance_total = 0
    college_submission_count = 0
    college_submission_opportunities = 0
    college_graded_percentages = []
    for d in departments:
        course_ids = list(
            db.scalars(select(Course.id).where(Course.department_id == d.id)).all()
        )
        attendance_stmt = (
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .join(
                Enrollment,
                and_(
                    Enrollment.student_id == AttendanceRecord.student_id,
                    Enrollment.course_id == AttendanceSession.course_id,
                ),
            )
            .where(AttendanceSession.course_id.in_(course_ids))
        )
        if level is not None:
            attendance_stmt = (
                attendance_stmt
                .join(User, AttendanceRecord.student_id == User.id)
                .where(
                    User.role == "student",
                    User.academic_level == level,
                    User.disabled.is_(False),
                )
            )
        if period_start is not None:
            attendance_stmt = attendance_stmt.where(AttendanceSession.date >= period_start.date())
        attendance_stmt = attendance_stmt.where(AttendanceSession.date <= period_end.date())
        att_records = (
            db.scalars(attendance_stmt).all()
            if course_ids
            else []
        )
        present = sum(1 for r in att_records if r.status == "present")
        att_rate = round((present / len(att_records)) * 100) if att_records else None
        college_attendance_present += present
        college_attendance_total += len(att_records)

        assignments = _assignments_in_period(db, course_ids, period_start)
        assignments_by_course = {
            course_id: [assignment for assignment in assignments if assignment.course_id == course_id]
            for course_id in course_ids
        }
        submission_count = 0
        submission_opportunities = 0
        graded_percentages = []
        for course_id, course_assignments in assignments_by_course.items():
            course_submissions, course_opportunities = _course_submission_metrics(
                db, course_id, course_assignments, level
            )
            submission_count += len(course_submissions)
            submission_opportunities += course_opportunities
            assignment_max_grades = {
                assignment.id: assignment.max_grade for assignment in course_assignments
            }
            for submission in course_submissions:
                grade = submission.doctor_final_grade
                max_grade = assignment_max_grades.get(submission.assignment_id)
                if grade is not None and max_grade:
                    graded_percentages.append(
                        min(max(grade / max_grade * 100, 0), 100)
                    )
        avg_grade = round(sum(graded_percentages) / len(graded_percentages), 1) if graded_percentages else None
        submission_rate = (
            round(min(submission_count / submission_opportunities * 100, 100), 1)
            if submission_opportunities
            else None
        )
        college_submission_count += submission_count
        college_submission_opportunities += submission_opportunities
        college_graded_percentages.extend(graded_percentages)

        student_stmt = select(User).where(
            User.department_id == d.id,
            User.role == "student",
            User.disabled.is_(False),
        )
        if level is not None:
            student_stmt = student_stmt.where(User.academic_level == level)
        students = db.scalars(student_stmt).all()
        student_scores = [
            (
                student.full_name,
                _student_points_for_period(db, student.id, period_start, period_end),
            )
            for student in students
        ]
        student_scores.sort(key=lambda item: (-item[1], item[0]))
        top_period = {
            "period": period,
            "ranking": [
                {
                    "rank": index + 1,
                    "name": name,
                    "full_name": name,
                    "points": points,
                }
                for index, (name, points) in enumerate(student_scores[:3])
            ],
        }

        for course_id in course_ids:
            course = db.get(Course, course_id)
            course_students = db.scalars(
                select(Enrollment.student_id)
                .join(User, Enrollment.student_id == User.id)
                .where(
                    Enrollment.course_id == course_id,
                    User.role == "student",
                    User.disabled.is_(False),
                    *([User.academic_level == level] if level is not None else []),
                )
            ).all()
            reasons = []
            absent_counts = []
            for student_id in set(course_students):
                absence_stmt = (
                    select(func.count(AttendanceRecord.id))
                    .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                    .where(
                        AttendanceSession.course_id == course_id,
                        AttendanceRecord.student_id == student_id,
                        AttendanceRecord.status == "absent",
                    )
                )
                if period_start is not None:
                    absence_stmt = absence_stmt.where(
                        AttendanceSession.date >= period_start.date()
                    )
                absence_stmt = absence_stmt.where(
                    AttendanceSession.date <= period_end.date()
                )
                absent_counts.append(db.scalar(absence_stmt) or 0)
            if any(absences >= setting.absence_warning_threshold for absences in absent_counts):
                reasons.append("high_absence")
            overdue_assignments = [
                assignment
                for assignment in assignments_by_course.get(course_id, [])
                if assignment.due_date <= _utc_naive()
            ]
            course_submissions, course_opportunities = _course_submission_metrics(
                db, course_id, overdue_assignments, level
            )
            course_submission_rate = (
                min(len(course_submissions) / course_opportunities * 100, 100)
                if course_opportunities
                else None
            )
            if course_submission_rate is not None and course_submission_rate < 60:
                reasons.append("low_submissions")
            if reasons:
                needs_attention.append({
                    "department_id": d.id,
                    "department_name": d.name,
                    "course_code": course.code if course else "",
                    "course_name": course.title if course else "",
                    "reasons": reasons,
                })

        comparison.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "attendance_rate": att_rate,
                "submission_rate": submission_rate,
                "average_grade": avg_grade,
                "top_students": [top_period],
            }
        )
    return {
        "period": period,
        "level": level,
        "attendance_rate": round(
            college_attendance_present / college_attendance_total * 100
        ) if college_attendance_total else None,
        "submission_rate": (
            round(college_submission_count / college_submission_opportunities * 100, 1)
            if college_submission_opportunities
            else None
        ),
        "avg_grade": (
            round(sum(college_graded_percentages) / len(college_graded_percentages), 1)
            if college_graded_percentages
            else None
        ),
        "needs_attention": needs_attention,
        "departments": comparison,
    }


@router.get("/reports")
def get_reports(
    department_id: str | None = Query(default=None),
    period: str = Query(default="all_time"),
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    if period not in {"last_week", "last_30_days", "all_time"}:
        raise api_error(422, "Validation failed", {"period": "Must be last_week, last_30_days, or all_time."})
    period_start = _period_start(period)
    dept_map = {
        dept.id: dept
        for dept in db.scalars(select(Department)).all()
    }
    stmt = select(Course)
    if department_id:
        stmt = stmt.where(Course.department_id == department_id)
    courses = db.scalars(stmt).all()
    attendance_rows = []
    for c in courses:
        attendance_stmt = (
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(AttendanceSession.course_id == c.id)
        )
        if period_start is not None:
            attendance_stmt = attendance_stmt.where(AttendanceSession.date >= period_start.date())
        records = db.scalars(attendance_stmt).all()
        present = sum(1 for r in records if r.status == "present")
        threshold = _get_or_init_settings(db).absence_warning_threshold
        enrolled_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == c.id)).all()
        )
        at_risk_count = 0
        for student_id in set(enrolled_ids):
            absence_stmt = (
                select(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(
                    AttendanceSession.course_id == c.id,
                    AttendanceRecord.student_id == student_id,
                    AttendanceRecord.status == "absent",
                )
            )
            if period_start is not None:
                absence_stmt = absence_stmt.where(
                    AttendanceSession.date >= period_start.date()
                )
            absence_count = db.scalar(absence_stmt) or 0
            if absence_count >= threshold:
                at_risk_count += 1
        attendance_rows.append(
            {
                "department_id": c.department_id,
                "department_name": dept_map.get(c.department_id).name if c.department_id in dept_map else "",
                "course_id": c.id,
                "course_code": c.code,
                "course_title": c.title,
                "course_name": c.title,
                "attendance_rate": round((present / len(records)) * 100) if records else None,
                "at_risk_count": at_risk_count,
            }
        )
    ratings = db.scalars(select(Rating)).all()
    submissions_rows = []
    ratings_rows = []
    at_risk_rows = []
    threshold = _get_or_init_settings(db).absence_warning_threshold
    for c in courses:
        dept = dept_map.get(c.department_id)
        assignments = _assignments_in_period(db, [c.id], period_start)
        submissions, opportunities = _course_submission_metrics(db, c.id, assignments)
        assignment_max_grades = {assignment.id: assignment.max_grade for assignment in assignments}
        grades = [
            min(
                max(
                    (submission.doctor_final_grade / assignment_max_grades[submission.assignment_id]) * 100,
                    0,
                ),
                100,
            )
            for submission in submissions
            if submission.doctor_final_grade is not None
            and assignment_max_grades.get(submission.assignment_id)
        ]
        average_grade = round(sum(grades) / len(grades), 1) if grades else None
        max_grade = max((assignment.max_grade for assignment in assignments), default=None)
        submission_rate = (
            round(min(len(submissions) / opportunities * 100, 100), 1)
            if opportunities
            else None
        )
        submissions_rows.append({
            "department_id": c.department_id,
            "department_name": dept.name if dept else "",
            "course_id": c.id,
            "course_code": c.code,
            "course_name": c.title,
            "submission_rate": submission_rate,
            "average_grade": average_grade,
            "max_grade": max_grade,
        })
        course_ratings = [
            rating
            for rating in ratings
            if rating.target_type == "doctor"
            and rating.course_id == c.id
            and (period_start is None or rating.created_at >= period_start)
        ]
        average_rating = round(sum(rating.score for rating in course_ratings) / len(course_ratings), 2) if course_ratings else None
        ratings_rows.append({
            "department_id": c.department_id,
            "department_name": dept.name if dept else "",
            "course_id": c.id,
            "course_code": c.code,
            "course_name": c.title,
            "average_doctor_rating": average_rating,
            "doctor_rating_count": len(course_ratings),
            "feedback_comments": [
                {
                    "student_name": db.get(User, rating.student_id).full_name,
                    "comment": rating.comment,
                    "created_at": _iso(rating.created_at),
                }
                for rating in course_ratings
                if rating.comment
            ],
        })
        session_stmt = select(AttendanceSession).where(AttendanceSession.course_id == c.id)
        if period_start is not None:
            session_stmt = session_stmt.where(AttendanceSession.date >= period_start.date())
        sessions = db.scalars(session_stmt).all()
        session_ids = [session.id for session in sessions]
        enrolled_ids = list(db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == c.id)).all())
        at_risk_count = 0
        for student_id in set(enrolled_ids):
            absences = db.scalar(
                select(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(
                    AttendanceSession.id.in_(session_ids),
                    AttendanceRecord.student_id == student_id,
                    AttendanceRecord.status == "absent",
                )
            ) if session_ids else 0
            if (absences or 0) >= threshold:
                at_risk_count += 1
                student = db.get(User, student_id)
                at_risk_rows.append({
                    "department_id": c.department_id,
                    "department_name": dept.name if dept else "",
                    "student_name": student.full_name if student else "",
                    "course_id": c.id,
                    "course_code": c.code,
                    "course_name": c.title,
                    "absence_count": int(absences or 0),
                })
    return {
        "attendance": attendance_rows,
        "ratings": [
            {"target_type": rating.target_type, "score": rating.score, "comment": rating.comment}
            for rating in ratings
        ],
        "submissions_and_grades": submissions_rows,
        "doctor_ratings": ratings_rows,
        "at_risk_students": at_risk_rows,
    }


@router.get("/settings")
def get_settings(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    s = _get_or_init_settings(db)
    return {
        "absence_warning_threshold": s.absence_warning_threshold,
        "rating_cooldown_days": s.rating_cooldown_days,
        "points_submission_on_time": s.points_submission_on_time,
        "points_quiz_completion": s.points_quiz_completion,
        "points_attendance_present": s.points_attendance_present,
        "updated_at": _iso(s.updated_at),
    }


@router.patch("/settings")
def update_settings(
    payload: UpdateSettingsRequest,
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    s = _get_or_init_settings(db)
    if payload.absence_warning_threshold is not None:
        if not 1 <= payload.absence_warning_threshold <= 20:
            raise api_error(422, "Validation failed", {"absence_warning_threshold": "Must be 1–20."})
        s.absence_warning_threshold = payload.absence_warning_threshold
    if payload.rating_cooldown_days is not None:
        if not 1 <= payload.rating_cooldown_days <= 365:
            raise api_error(422, "Validation failed", {"rating_cooldown_days": "Must be 1–365."})
        s.rating_cooldown_days = payload.rating_cooldown_days
    for field in ("points_submission_on_time", "points_quiz_completion", "points_attendance_present"):
        val = getattr(payload, field)
        if val is not None:
            if not 0 <= val <= 1000:
                raise api_error(422, "Validation failed", {field: "Must be 0–1000."})
            setattr(s, field, val)
    s.updated_at = _utc_naive()
    s.updated_by = user.id
    db.commit()
    return {
        "absence_warning_threshold": s.absence_warning_threshold,
        "rating_cooldown_days": s.rating_cooldown_days,
        "points_submission_on_time": s.points_submission_on_time,
        "points_quiz_completion": s.points_quiz_completion,
        "points_attendance_present": s.points_attendance_present,
        "updated_at": _iso(s.updated_at),
    }


@router.get("/messages")
def get_sent_messages(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    broadcasts = db.scalars(
        select(Broadcast).where(Broadcast.sender_id == user.id).order_by(Broadcast.created_at.desc())
    ).all()
    return [
        {
            "id": b.id,
            "audience": b.audience,
            "department_id": b.department_id,
            "subject": b.subject,
            "body": b.body,
            "recipient_count": b.recipient_count,
            "created_at": _iso(b.created_at),
        }
        for b in broadcasts
    ]


@router.post("/messages", status_code=201)
def send_message(
    payload: SendDeanMessageRequest,
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    if payload.audience == "course" and not payload.department_id:
        raise api_error(
            422,
            "Validation failed",
            {"department_id": "Department is required for a course announcement."},
        )
    broadcast_department_id = payload.department_id
    if payload.audience == "college":
        recipients = list(db.scalars(select(User).where(User.id != user.id)).all())
    elif payload.audience == "students":
        stmt = select(User).where(User.role == "student")
        if payload.department_id:
            stmt = stmt.where(User.department_id == payload.department_id)
        recipients = list(db.scalars(stmt).all())
    elif payload.audience == "doctors":
        stmt = select(User).where(User.role == "doctor")
        if payload.department_id:
            stmt = stmt.where(User.department_id == payload.department_id)
        recipients = list(db.scalars(stmt).all())
    elif payload.audience == "department" and payload.department_id:
        recipients = list(
            db.scalars(select(User).where(User.department_id == payload.department_id)).all()
        )
    elif payload.audience == "course" and payload.course_id:
        course = db.get(Course, payload.course_id)
        if course is None:
            raise api_error(404, "Course not found.")
        if course.department_id != payload.department_id:
            raise api_error(
                422,
                "Validation failed",
                {"course_id": "Course must belong to the selected department."},
            )
        student_ids = list(
            db.scalars(
                select(Enrollment.student_id).where(Enrollment.course_id == course.id)
            ).all()
        )
        recipients = (
            list(
                db.scalars(
                    select(User).where(
                        User.id.in_(student_ids),
                        User.role == "student",
                        User.disabled.is_(False),
                    )
                ).all()
            )
            if student_ids
            else []
        )
        broadcast_department_id = course.department_id
    else:
        raise api_error(422, "Validation failed", {"audience": "Invalid audience or missing target."})

    current_time = _utc_naive()
    for r in recipients:
        db.add(
            Message(
                id=f"msg-{uuid.uuid4().hex[:12]}",
                sender_id=user.id,
                sender_type="super_admin",
                sender_name=user.full_name,
                recipient_id=r.id,
                course_id=payload.course_id,
                type="notice",
                subject=payload.subject.strip(),
                body=payload.body.strip(),
                is_read=False,
                created_at=current_time,
            )
        )
    broadcast = Broadcast(
        id=f"brd-{uuid.uuid4().hex[:12]}",
        sender_id=user.id,
        scope="college",
        audience=payload.audience,
        department_id=broadcast_department_id,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        recipient_count=len(recipients),
        created_at=current_time,
    )
    db.add(broadcast)
    db.commit()
    return {"id": broadcast.id, "recipient_count": len(recipients)}


@router.get("/inbox")
def get_inbox(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    msgs = db.scalars(
        select(Message).where(Message.recipient_id == user.id).order_by(Message.created_at.desc())
    ).all()
    return [
        {
            "id": m.id,
            "sender_name": m.sender_name,
            "sender_type": m.sender_type,
            "type": m.type,
            "subject": m.subject,
            "body": m.body,
            "is_read": m.is_read,
            "created_at": _iso(m.created_at),
        }
        for m in msgs
    ]


@router.get("/inbox/unread-count")
def get_unread_count(
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    count = (
        db.scalar(
            select(func.count(Message.id)).where(
                Message.recipient_id == user.id,
                Message.is_read.is_(False),
            )
        )
        or 0
    )
    return {"unread_count": int(count)}


@router.put("/inbox/{message_id}/read")
def mark_message_read(
    message_id: str,
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    msg = db.get(Message, message_id)
    if msg is None:
        raise api_error(404, "Message not found.")
    if msg.recipient_id != user.id:
        raise api_error(403, "Forbidden: cannot read another user's message.")
    msg.is_read = True
    db.commit()
    return {"id": msg.id, "is_read": True}


@router.get("/profile")
def get_profile(
    user: User = Depends(require_role("super_admin")),
) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "university_id": user.university_id,
    }
