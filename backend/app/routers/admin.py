"""Department Admin domain FastAPI router matching docs/api-contract.md."""
from datetime import datetime, timezone
import secrets
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
from app.core.names import canonical_doctor_name, doctor_display_name
from app.core.security import hash_password
from app.db.session import get_db
from app.deps.auth import require_role
from app.models.models import (
    AttendanceRecord,
    AttendanceSession,
    Broadcast,
    Course,
    Department,
    Enrollment,
    Message,
    PointsLedger,
    Setting,
    User,
)

router = APIRouter(prefix="/admin", tags=["department_admin"])


class CreateStudentRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)
    university_id: str | None = Field(default=None, max_length=50)
    academic_level: str | None = Field(default=None, max_length=20)
    level: str | None = Field(default=None, max_length=20)


class UpdateStudentRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    academic_level: str | None = Field(default=None, max_length=20)
    level: str | None = Field(default=None, max_length=20)


class CreateDoctorRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)
    university_id: str | None = Field(default=None, max_length=50)


class UpdateDoctorRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)


class CreateCourseRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    title: str = Field(..., min_length=1, max_length=150)
    doctor_id: str
    credit_hours: int = Field(default=3, ge=1, le=12)
    schedule: str | None = Field(default=None, max_length=100)
    room: str | None = Field(default=None, max_length=50)
    total_lectures: int = Field(default=12, ge=1, le=60)


class UpdateCourseRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    doctor_id: str | None = None
    credit_hours: int | None = Field(default=None, ge=1, le=12)
    schedule: str | None = None
    room: str | None = None


class EnrollStudentRequest(BaseModel):
    student_id: str


class SendAdminMessageRequest(BaseModel):
    audience: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1)


def _utc_naive() -> datetime:
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def _iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def _get_settings(db: Session) -> Setting:
    setting = db.scalar(select(Setting))
    if setting is None:
        return Setting(
            id="settings-1",
            absence_warning_threshold=2,
            rating_cooldown_days=7,
            points_submission_on_time=50,
            points_quiz_completion=30,
            points_attendance_present=10,
            updated_at=_utc_naive(),
            updated_by=None,
        )
    return setting


def _require_dept_user(db: Session, user_id: str, dept_id: str | None, expected_role: str) -> User:
    target = db.get(User, user_id)
    if target is None or target.role != expected_role:
        raise api_error(404, f"{expected_role.capitalize()} not found.")
    if target.department_id != dept_id:
        raise api_error(403, "Forbidden: user belongs to another department.")
    return target


def _require_course_doctor(db: Session, doctor_id: str) -> User:
    doctor = db.get(User, doctor_id)
    if doctor is None or doctor.role != "doctor":
        raise api_error(404, "Doctor not found.")
    if doctor.disabled:
        raise api_error(422, "Disabled doctors cannot be assigned to courses.")
    return doctor


@router.get("/dashboard/summary")
def get_dashboard_summary(
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    students_count = (
        db.scalar(
            select(func.count(User.id)).where(
                User.department_id == user.department_id, User.role == "student"
            )
        )
        or 0
    )
    doctors_count = (
        db.scalar(
            select(func.count(User.id)).where(
                User.department_id == user.department_id, User.role == "doctor"
            )
        )
        or 0
    )
    courses_count = (
        db.scalar(select(func.count(Course.id)).where(Course.department_id == user.department_id))
        or 0
    )
    dept = db.get(Department, user.department_id) if user.department_id else None
    course_ids = list(
        db.scalars(select(Course.id).where(Course.department_id == user.department_id)).all()
    )
    setting = _get_settings(db)

    attendance_records = db.scalars(
        select(AttendanceRecord)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .where(AttendanceSession.course_id.in_(course_ids))
    ).all() if course_ids else []
    total_attendance_records = len(attendance_records)
    present_attendance_records = sum(
        1 for record in attendance_records if record.status == "present"
    )
    avg_attendance_rate = (
        round((present_attendance_records / total_attendance_records) * 100)
        if total_attendance_records
        else 100
    )

    at_risk_students = []
    for course_id in course_ids:
        course = db.get(Course, course_id)
        student_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course_id)).all()
        )
        for student_id in set(student_ids):
            absent_count = db.scalar(
                select(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(
                    AttendanceSession.course_id == course_id,
                    AttendanceRecord.student_id == student_id,
                    AttendanceRecord.status == "absent",
                )
            ) or 0
            if absent_count >= setting.absence_warning_threshold:
                student = db.get(User, student_id)
                at_risk_students.append({
                    "student_id": student_id,
                    "full_name": student.full_name if student else "",
                    "course_code": course.code if course else "",
                    "absence_count": int(absent_count),
                })

    month_key = _utc_naive().strftime("%Y-%m")
    dept_students = db.scalars(
        select(User).where(
            User.department_id == user.department_id,
            User.role == "student",
            User.disabled.is_(False),
        )
    ).all()
    top_students = []
    for student in dept_students:
        points = db.scalar(
            select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                PointsLedger.student_id == student.id,
                PointsLedger.month == month_key,
            )
        ) or 0
        top_students.append({
            "student_id": student.id,
            "full_name": student.full_name,
            "points": int(points),
        })
    top_students.sort(key=lambda item: (-item["points"], item["full_name"]))
    top_students = [
        {**student, "rank": index + 1}
        for index, student in enumerate(top_students[:3])
    ]

    return {
        "dept_name": dept.name if dept else "",
        "student_count": int(students_count),
        "doctor_count": int(doctors_count),
        "course_count": int(courses_count),
        "avg_attendance_rate": int(avg_attendance_rate),
        "at_risk_students": at_risk_students,
        "top_students": top_students,
        "students_count": int(students_count),
        "doctors_count": int(doctors_count),
        "courses_count": int(courses_count),
    }


@router.get("/students")
def get_students(
    course_id: str | None = Query(default=None),
    academic_level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(User).where(User.department_id == user.department_id, User.role == "student")
    if academic_level:
        stmt = stmt.where(User.academic_level == academic_level)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            func.lower(User.full_name).like(func.lower(term))
            | func.lower(User.email).like(func.lower(term))
            | func.lower(User.university_id).like(func.lower(term))
        )
    if course_id:
        enrolled_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course_id)).all()
        )
        stmt = stmt.where(User.id.in_(enrolled_ids)) if enrolled_ids else stmt.where(User.id == "")
    students = db.scalars(stmt.order_by(User.full_name)).all()
    all_courses = {
        c.id: c
        for c in db.scalars(select(Course).where(Course.department_id == user.department_id)).all()
    }
    enrollments = db.scalars(
        select(Enrollment).where(Enrollment.student_id.in_([s.id for s in students]))
    ).all() if students else []
    by_student: dict[str, list[dict]] = {}
    for e in enrollments:
        c = all_courses.get(e.course_id)
        if c:
            by_student.setdefault(e.student_id, []).append(c.code)
    return [
        {
            "id": s.id,
            "full_name": s.full_name,
            "email": s.email,
            "university_id": s.university_id,
            "academic_level": s.academic_level,
            "level": s.academic_level,
            "disabled": s.disabled,
            "enrolled_courses": by_student.get(s.id, []),
        }
        for s in students
    ]


@router.post("/students", status_code=201)
def create_student(
    payload: CreateStudentRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    temp_password = secrets.token_urlsafe(10)
    level = payload.level if payload.level is not None else payload.academic_level
    student = User(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        email=payload.email.strip().lower(),
        password_hash=hash_password(temp_password),
        full_name=payload.full_name.strip(),
        role="student",
        department_id=user.department_id,
        university_id=payload.university_id,
        academic_level=level,
        disabled=False,
        created_at=_utc_naive(),
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "Email or university ID already exists.")
    return {
        "id": student.id,
        "full_name": student.full_name,
        "email": student.email,
        "temporary_password": temp_password,
    }


@router.patch("/students/{student_id}")
def update_student(
    student_id: str,
    payload: UpdateStudentRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    student = _require_dept_user(db, student_id, user.department_id, "student")
    if payload.full_name is not None:
        student.full_name = payload.full_name.strip()
    level = payload.level if payload.level is not None else payload.academic_level
    if level is not None:
        student.academic_level = level
    db.commit()
    return {
        "id": student.id,
        "full_name": student.full_name,
        "academic_level": student.academic_level,
        "level": student.academic_level,
    }


@router.post("/students/{student_id}/deactivate")
def deactivate_student(
    student_id: str,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    student = _require_dept_user(db, student_id, user.department_id, "student")
    student.disabled = True
    db.commit()
    return {"id": student.id, "disabled": True}


@router.post("/students/{student_id}/reactivate")
def reactivate_student(
    student_id: str,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    student = _require_dept_user(db, student_id, user.department_id, "student")
    student.disabled = False
    db.commit()
    return {"id": student.id, "disabled": False}


@router.get("/doctors")
def get_doctors(
    search: str | None = Query(default=None),
    course_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(
        select(Course).where(Course.department_id == user.department_id)
    ).all()
    if course_id:
        course = next((item for item in courses if item.id == course_id), None)
        if course is None:
            raise api_error(403, "Forbidden: course belongs to another department.")
        doctor_ids = [course.doctor_id] if course.doctor_id else []
        stmt = select(User).where(User.id.in_(doctor_ids), User.role == "doctor")
    else:
        assigned_doctor_ids = {course.doctor_id for course in courses if course.doctor_id}
        stmt = select(User).where(
            User.role == "doctor",
            or_(
                User.department_id == user.department_id,
                User.id.in_(assigned_doctor_ids),
            ),
        )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            func.lower(User.full_name).like(func.lower(term))
            | func.lower(User.email).like(func.lower(term))
            | func.lower(User.university_id).like(func.lower(term))
        )
    if status == "active":
        stmt = stmt.where(User.disabled.is_(False))
    elif status == "disabled":
        stmt = stmt.where(User.disabled.is_(True))
    doctors = db.scalars(stmt.order_by(User.full_name)).all()
    by_doctor: dict[str, list[dict]] = {}
    for c in courses:
        by_doctor.setdefault(c.doctor_id, []).append({"id": c.id, "code": c.code, "title": c.title})
    return [
        {
            "id": d.id,
            "full_name": doctor_display_name(d.full_name),
            "email": d.email,
            "university_id": d.university_id,
            "disabled": d.disabled,
            "is_external": d.department_id != user.department_id,
            "courses": by_doctor.get(d.id, []),
        }
        for d in doctors
    ]


@router.post("/doctors", status_code=201)
def create_doctor(
    payload: CreateDoctorRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    temp_password = secrets.token_urlsafe(10)
    doctor = User(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        email=payload.email.strip().lower(),
        password_hash=hash_password(temp_password),
        full_name=canonical_doctor_name(payload.full_name),
        role="doctor",
        department_id=user.department_id,
        university_id=payload.university_id,
        disabled=False,
        created_at=_utc_naive(),
    )
    db.add(doctor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "Email or university ID already exists.")
    return {
        "id": doctor.id,
        "full_name": doctor_display_name(doctor.full_name),
        "email": doctor.email,
        "temporary_password": temp_password,
    }


@router.patch("/doctors/{doctor_id}")
def update_doctor(
    doctor_id: str,
    payload: UpdateDoctorRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    doctor = _require_dept_user(db, doctor_id, user.department_id, "doctor")
    if payload.full_name is not None:
        doctor.full_name = canonical_doctor_name(payload.full_name)
    db.commit()
    return {"id": doctor.id, "full_name": doctor_display_name(doctor.full_name)}


@router.post("/doctors/{doctor_id}/deactivate")
def deactivate_doctor(
    doctor_id: str,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    doctor = _require_dept_user(db, doctor_id, user.department_id, "doctor")
    doctor.disabled = True
    db.commit()
    return {"id": doctor.id, "disabled": True}


@router.post("/doctors/{doctor_id}/reactivate")
def reactivate_doctor(
    doctor_id: str,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    doctor = _require_dept_user(db, doctor_id, user.department_id, "doctor")
    doctor.disabled = False
    db.commit()
    return {"id": doctor.id, "disabled": False}


@router.get("/courses")
def get_courses(
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(select(Course).where(Course.department_id == user.department_id)).all()
    doctor_ids = list({course.doctor_id for course in courses if course.doctor_id})
    doctors = {
        doctor.id: doctor
        for doctor in db.scalars(select(User).where(User.id.in_(doctor_ids))).all()
    } if doctor_ids else {}
    return [
        {
            "id": c.id,
            "code": c.code,
            "title": c.title,
            "doctor_id": c.doctor_id,
            "doctor": doctor_display_name(doctors[c.doctor_id].full_name) if c.doctor_id in doctors else "",
            "student_count": db.scalar(
                select(func.count(func.distinct(Enrollment.student_id))).where(
                    Enrollment.course_id == c.id
                )
            ) or 0,
            "color": f"course-color-{index % 6 + 1}",
            "credit_hours": c.credit_hours,
            "schedule": c.schedule,
            "room": c.room,
            "total_lectures": c.total_lectures,
        }
        for index, c in enumerate(courses)
    ]


@router.post("/courses", status_code=201)
def create_course(
    payload: CreateCourseRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    _require_course_doctor(db, payload.doctor_id)
    course = Course(
        id=f"crs-{uuid.uuid4().hex[:12]}",
        code=payload.code.strip().upper(),
        title=payload.title.strip(),
        department_id=user.department_id,
        doctor_id=payload.doctor_id,
        credit_hours=payload.credit_hours,
        schedule=payload.schedule,
        room=payload.room,
        total_lectures=payload.total_lectures,
    )
    db.add(course)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "Course code already exists.")
    return {"id": course.id, "code": course.code, "title": course.title}


@router.patch("/courses/{course_id}")
def update_course(
    course_id: str,
    payload: UpdateCourseRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    course = db.get(Course, course_id)
    if course is None:
        raise api_error(404, "Course not found.")
    if course.department_id != user.department_id:
        raise api_error(403, "Forbidden: course belongs to another department.")
    if payload.doctor_id is not None:
        _require_course_doctor(db, payload.doctor_id)
        course.doctor_id = payload.doctor_id
    if payload.title is not None:
        course.title = payload.title.strip()
    if payload.credit_hours is not None:
        course.credit_hours = payload.credit_hours
    if payload.schedule is not None:
        course.schedule = payload.schedule
    if payload.room is not None:
        course.room = payload.room
    db.commit()
    return {"id": course.id, "code": course.code, "title": course.title}


@router.post("/courses/{course_id}/enroll", status_code=201)
def enroll_student(
    course_id: str,
    payload: EnrollStudentRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    course = db.get(Course, course_id)
    if course is None:
        raise api_error(404, "Course not found.")
    if course.department_id != user.department_id:
        raise api_error(403, "Forbidden: course belongs to another department.")
    _require_dept_user(db, payload.student_id, user.department_id, "student")

    enrollment = Enrollment(
        id=f"enr-{uuid.uuid4().hex[:12]}",
        student_id=payload.student_id,
        course_id=course_id,
        enrolled_at=_utc_naive(),
    )
    db.add(enrollment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "Student is already enrolled in this course.")
    return {"id": enrollment.id, "student_id": payload.student_id, "course_id": course_id}


@router.delete("/courses/{course_id}/enroll/{student_id}")
def unenroll_student(
    course_id: str,
    student_id: str,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    course = db.get(Course, course_id)
    if course is None:
        raise api_error(404, "Course not found.")
    if course.department_id != user.department_id:
        raise api_error(403, "Forbidden: course belongs to another department.")
    enrollment = db.scalar(
        select(Enrollment).where(
            Enrollment.course_id == course_id,
            Enrollment.student_id == student_id,
        )
    )
    if enrollment is None:
        raise api_error(404, "Enrollment not found.")
    db.delete(enrollment)
    db.commit()
    return {"message": "Unenrolled."}


@router.get("/attendance")
def get_attendance(
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(select(Course).where(Course.department_id == user.department_id)).all()
    setting = _get_settings(db)
    threshold = setting.absence_warning_threshold
    items = []
    for c in courses:
        sessions = db.scalars(
            select(AttendanceSession).where(AttendanceSession.course_id == c.id)
        ).all()
        records = db.scalars(
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(AttendanceSession.course_id == c.id)
        ).all()
        total = len(records)
        present = sum(1 for r in records if r.status == "present")
        rate = round((present / total) * 100) if total else 100
        enrolled_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == c.id)).all()
        )
        at_risk_count = sum(
            1
            for student_id in set(enrolled_ids)
            if sum(1 for r in records if r.student_id == student_id and r.status == "absent") >= threshold
        )
        items.append(
            {
                "course_id": c.id,
                "course_code": c.code,
                "course_title": c.title,
                "total_sessions": len(sessions),
                "avg_attendance_rate": rate,
                "at_risk_count": at_risk_count,
                "warning_count": at_risk_count,
            }
        )
    return items


@router.get("/points")
def get_points(
    course_id: str | None = Query(default=None),
    level: str | None = Query(default=None),
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    month_key = _utc_naive().strftime("%Y-%m")
    stmt = (
        select(User).where(
            User.department_id == user.department_id,
            User.role == "student",
            User.disabled.is_(False),
        )
    )
    if level:
        stmt = stmt.where(User.academic_level == level)
    if course_id:
        course = db.get(Course, course_id)
        if course is None or course.department_id != user.department_id:
            raise api_error(403, "Forbidden: course belongs to another department.")
        enrolled_ids = list(
            db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course_id)).all()
        )
        stmt = stmt.where(User.id.in_(enrolled_ids)) if enrolled_ids else stmt.where(User.id == "")
    students = db.scalars(stmt).all()
    ranking = []
    for s in students:
        pts = (
            db.scalar(
                select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                    PointsLedger.student_id == s.id,
                    PointsLedger.month == month_key,
                )
            )
            or 0
        )
        ranking.append({
            "student_id": s.id,
            "full_name": s.full_name,
            "points": int(pts),
            "level": s.academic_level,
        })
    ranking.sort(key=lambda x: x["points"], reverse=True)
    return [
        {
            "rank": idx + 1,
            "student_id": entry["student_id"],
            "full_name": entry["full_name"],
            "points": entry["points"],
            "level": entry["level"],
        }
        for idx, entry in enumerate(ranking)
    ]


@router.get("/messages")
def get_sent_messages(
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    broadcasts = db.scalars(
        select(Broadcast).where(Broadcast.sender_id == user.id).order_by(Broadcast.created_at.desc())
    ).all()
    return [
        {
            "id": b.id,
            "audience": b.audience,
            "subject": b.subject,
            "body": b.body,
            "recipient_count": b.recipient_count,
            "created_at": _iso(b.created_at),
        }
        for b in broadcasts
    ]


@router.post("/messages", status_code=201)
def send_message(
    payload: SendAdminMessageRequest,
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    if payload.audience == "dean":
        recipients = list(db.scalars(select(User).where(User.role == "super_admin")).all())
    elif payload.audience == "students":
        recipients = list(
            db.scalars(
                select(User).where(User.department_id == user.department_id, User.role == "student")
            ).all()
        )
    elif payload.audience == "doctors":
        recipients = list(
            db.scalars(
                select(User).where(User.department_id == user.department_id, User.role == "doctor")
            ).all()
        )
    elif payload.audience == "both":
        recipients = list(
            db.scalars(
                select(User).where(
                    User.department_id == user.department_id,
                    User.role.in_(["student", "doctor"]),
                )
            ).all()
        )
    else:
        raise api_error(422, "Validation failed", {"audience": "Invalid audience."})

    current_time = _utc_naive()
    for r in recipients:
        db.add(
            Message(
                id=f"msg-{uuid.uuid4().hex[:12]}",
                sender_id=user.id,
                sender_type="department_admin",
                sender_name=user.full_name,
                recipient_id=r.id,
                course_id=None,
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
        scope="department",
        audience=payload.audience,
        department_id=user.department_id,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        recipient_count=len(recipients),
        created_at=current_time,
    )
    db.add(broadcast)
    db.commit()
    return {"id": broadcast.id, "recipient_count": len(recipients)}


@router.get("/settings")
def get_settings(
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    s = _get_settings(db)
    return {
        "absence_warning_threshold": s.absence_warning_threshold,
        "rating_cooldown_days": s.rating_cooldown_days,
        "points_submission_on_time": s.points_submission_on_time,
        "points_quiz_completion": s.points_quiz_completion,
        "points_attendance_present": s.points_attendance_present,
    }


@router.get("/inbox/unread-count")
def get_unread_count(
    user: User = Depends(require_role("department_admin")),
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


@router.get("/inbox")
def get_inbox(
    user: User = Depends(require_role("department_admin")),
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


@router.put("/inbox/{message_id}/read")
def mark_message_read(
    message_id: str,
    user: User = Depends(require_role("department_admin")),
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
    user: User = Depends(require_role("department_admin")),
    db: Session = Depends(get_db),
) -> dict:
    dept = db.get(Department, user.department_id) if user.department_id else None
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "university_id": user.university_id,
        "department": dept.name if dept else None,
    }
