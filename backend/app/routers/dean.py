"""Dean (super_admin) domain FastAPI router matching docs/api-contract.md."""
from datetime import datetime, timezone
import secrets
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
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
        "students_count": int(students_count),
        "doctors_count": int(doctors_count),
        "courses_count": int(courses_count),
        "departments_count": int(departments_count),
        "attendance_rate": attendance_rate,
        "average_doctor_rating": avg_rating,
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
        doctors = (
            db.scalar(
                select(func.count(User.id)).where(User.department_id == d.id, User.role == "doctor")
            )
            or 0
        )
        courses = (
            db.scalar(select(func.count(Course.id)).where(Course.department_id == d.id)) or 0
        )
        items.append(
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "college": d.college,
                "admin_name": admin.full_name if admin else None,
                "students_count": int(students),
                "doctors_count": int(doctors),
                "courses_count": int(courses),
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
    return {
        "id": dept.id,
        "name": dept.name,
        "code": dept.code,
        "college": dept.college,
        "courses": [{"id": c.id, "code": c.code, "title": c.title} for c in courses],
    }


@router.get("/analytics")
def get_analytics(
    period: str = Query(default="all"),
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
    departments = db.scalars(select(Department)).all()
    comparison = []
    for d in departments:
        course_ids = list(
            db.scalars(select(Course.id).where(Course.department_id == d.id)).all()
        )
        att_records = (
            db.scalars(
                select(AttendanceRecord)
                .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                .where(AttendanceSession.course_id.in_(course_ids))
            ).all()
            if course_ids
            else []
        )
        present = sum(1 for r in att_records if r.status == "present")
        att_rate = round((present / len(att_records)) * 100) if att_records else 100

        subs = (
            db.scalars(
                select(Submission)
                .join(Course, Course.id.in_(course_ids))
                .where(Submission.doctor_final_grade.is_not(None))
            ).all()
            if course_ids
            else []
        )
        avg_grade = (
            round(sum(s.doctor_final_grade for s in subs if s.doctor_final_grade is not None) / len(subs), 1)
            if subs
            else 0.0
        )
        comparison.append(
            {
                "department_id": d.id,
                "department_name": d.name,
                "attendance_rate": att_rate,
                "average_grade": avg_grade,
            }
        )
    return {"period": period, "departments": comparison}


@router.get("/reports")
def get_reports(
    department_id: str | None = Query(default=None),
    user: User = Depends(require_role("super_admin")),
    db: Session = Depends(get_db),
) -> dict:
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
        records = db.scalars(
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(AttendanceSession.course_id == c.id)
        ).all()
        present = sum(1 for r in records if r.status == "present")
        attendance_rows.append(
            {
                "department_id": c.department_id,
                "department_name": dept_map.get(c.department_id).name if c.department_id in dept_map else "",
                "course_id": c.id,
                "course_code": c.code,
                "course_title": c.title,
                "attendance_rate": round((present / len(records)) * 100) if records else 100,
            }
        )
    ratings = db.scalars(select(Rating)).all()
    submissions_rows = []
    ratings_rows = []
    at_risk_rows = []
    threshold = _get_or_init_settings(db).absence_warning_threshold
    for c in courses:
        dept = dept_map.get(c.department_id)
        assignments = db.scalars(select(Assignment).where(Assignment.course_id == c.id)).all()
        assignment_ids = [assignment.id for assignment in assignments]
        submissions = db.scalars(
            select(Submission).where(
                Submission.assignment_id.in_(assignment_ids),
                Submission.doctor_final_grade.is_not(None),
            )
        ).all() if assignment_ids else []
        grades = [submission.doctor_final_grade for submission in submissions if submission.doctor_final_grade is not None]
        average_grade = round(sum(grades) / len(grades), 1) if grades else None
        max_grade = max((assignment.max_grade for assignment in assignments), default=None)
        submissions_rows.append({
            "department_id": c.department_id,
            "department_name": dept.name if dept else "",
            "course_id": c.id,
            "course_code": c.code,
            "submission_rate": round((len(submissions) / max(db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == c.id)) or 0, 1)) * 100, 1) if submissions else 0,
            "average_grade": average_grade,
            "max_grade": max_grade,
        })
        course_ratings = [rating for rating in ratings if rating.target_type == "doctor" and rating.course_id == c.id]
        average_rating = round(sum(rating.score for rating in course_ratings) / len(course_ratings), 2) if course_ratings else None
        ratings_rows.append({
            "department_id": c.department_id,
            "department_name": dept.name if dept else "",
            "course_id": c.id,
            "course_code": c.code,
            "average_doctor_rating": average_rating,
            "doctor_rating_count": len(course_ratings),
            "anonymous_comments": [
                {"comment": rating.comment, "created_at": _iso(rating.created_at)}
                for rating in course_ratings
                if rating.comment
            ],
        })
        sessions = db.scalars(select(AttendanceSession).where(AttendanceSession.course_id == c.id)).all()
        session_ids = [session.id for session in sessions]
        enrolled_ids = list(db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == c.id)).all())
        at_risk_count = 0
        for student_id in set(enrolled_ids):
            absences = db.scalar(
                select(func.count(AttendanceRecord.id)).where(
                    AttendanceRecord.session_id.in_(session_ids),
                    AttendanceRecord.student_id == student_id,
                    AttendanceRecord.status == "absent",
                )
            ) if session_ids else 0
            if (absences or 0) >= threshold:
                at_risk_count += 1
                at_risk_rows.append({
                    "department_id": c.department_id,
                    "department_name": dept.name if dept else "",
                    "course_id": c.id,
                    "course_code": c.code,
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
        student_ids = list(
            db.scalars(
                select(Enrollment.student_id).where(Enrollment.course_id == payload.course_id)
            ).all()
        )
        recipients = (
            list(db.scalars(select(User).where(User.id.in_(student_ids))).all())
            if student_ids
            else []
        )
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
        department_id=payload.department_id,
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


@router.patch("/inbox/{message_id}/read")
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
