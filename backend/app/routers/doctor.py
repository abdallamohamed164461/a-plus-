"""Doctor domain FastAPI router matching docs/api-contract.md."""
import base64
from datetime import date as dt_date, datetime, timedelta, timezone
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import uuid
import httpx
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
from app.core.names import doctor_display_name
from app.core.quiz_utils import normalize_quiz_questions
from app.db.session import get_db
from app.deps.auth import require_role
from app.models.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Course,
    CourseMarket,
    Department,
    Enrollment,
    Lecture,
    Message,
    PointsLedger,
    Quiz,
    QuizAttempt,
    Rating,
    Section,
    Setting,
    Submission,
    User,
)

router = APIRouter(prefix="/doctor", tags=["doctor"])


class CreateAssignmentRequest(BaseModel):
    course_id: str
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    reference_solution: str | None = None
    grading_criteria: list[dict[str, Any]] | None = None
    due_date: datetime
    max_grade: int = Field(default=20, ge=1, le=1000)


class UpdateAssignmentRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    reference_solution: str | None = None
    grading_criteria: list[dict[str, Any]] | None = None
    due_date: datetime | None = None
    max_grade: int | None = Field(default=None, ge=1, le=1000)


class CreateLectureRequest(BaseModel):
    course_id: str
    number: int = Field(..., ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    date: dt_date
    material_url: str | None = Field(default=None, max_length=500)


class CreateSectionRequest(BaseModel):
    course_id: str
    number: int = Field(..., ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    date: dt_date
    material_url: str | None = Field(default=None, max_length=500)


class UpdateSectionRequest(BaseModel):
    number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    date: dt_date | None = None
    material_url: str | None = Field(default=None, max_length=500)


class UpdateLectureRequest(BaseModel):
    number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    date: dt_date | None = None
    material_url: str | None = Field(default=None, max_length=500)


class CourseMarketRequest(BaseModel):
    why_important: str = Field(..., min_length=1, max_length=5000)
    department_importance: str = Field(..., min_length=1, max_length=5000)
    recommended_courses: list[str] = Field(default_factory=list, max_length=12)
    projects: list[str] = Field(default_factory=list, max_length=12)
    resources: list[dict[str, str]] = Field(default_factory=list, max_length=20)
    published: bool = False
    agreement_confirmed: bool = False

    @field_validator("why_important", "department_importance")
    @classmethod
    def require_market_copy(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @field_validator("recommended_courses", "projects")
    @classmethod
    def clean_market_lists(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(len(value) > 300 for value in cleaned):
            raise ValueError("Each item must be 300 characters or fewer.")
        return cleaned

    @field_validator("resources")
    @classmethod
    def validate_resources(cls, resources: list[dict[str, str]]) -> list[dict[str, str]]:
        cleaned = []
        for resource in resources:
            title = resource.get("title", "").strip()
            url = resource.get("url", "").strip()
            if not title or not url:
                raise ValueError("Each resource needs a title and URL.")
            if len(title) > 200 or len(url) > 500:
                raise ValueError("Resource titles and URLs are too long.")
            parsed_url = urlparse(url)
            if not (
                (url.startswith("/uploads/") and ".." not in url.split("/"))
                or (parsed_url.scheme in {"http", "https"} and parsed_url.netloc)
            ):
                raise ValueError("Resources must use an HTTPS/HTTP URL or an uploaded file path.")
            cleaned.append({"title": title, "url": url})
        return cleaned


class GradeSubmissionRequest(BaseModel):
    doctor_final_grade: int = Field(validation_alias=AliasChoices("final_grade", "doctor_final_grade"))
    doctor_feedback: str | None = None
    release_grade: bool = True


class CreateQuizRequest(BaseModel):
    course_id: str
    title: str = Field(..., min_length=1, max_length=200)
    duration_minutes: int = Field(..., ge=1, le=300)
    available_from: datetime
    available_to: datetime
    questions: list[dict[str, Any]] = Field(default_factory=list, min_length=1)

    @model_validator(mode="after")
    def validate_availability_window(self) -> "CreateQuizRequest":
        if _to_naive(self.available_to) <= _to_naive(self.available_from):
            raise ValueError("available_to must be after available_from.")
        return self


class UpdateQuizRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    duration_minutes: int | None = Field(default=None, ge=1, le=300)
    available_from: datetime | None = None
    available_to: datetime | None = None
    questions: list[dict[str, Any]] | None = Field(default=None, min_length=1)


class AttendanceEntry(BaseModel):
    student_id: str
    status: str


class RecordAttendanceRequest(BaseModel):
    course_id: str
    lecture_id: str | None = None
    date: dt_date
    method: str = Field(default="manual")
    records: list[AttendanceEntry]


class UpdateAttendanceRequest(BaseModel):
    date: dt_date | None = None
    records: list[AttendanceEntry]


class GrantBonusRequest(BaseModel):
    points: int = Field(..., ge=1, le=1000)
    description: str = Field(default="Doctor bonus points", min_length=1, max_length=200)


class SendDoctorMessageRequest(BaseModel):
    course_id: str
    recipient_ids: list[str] | None = None
    type: str = Field(default="notice")
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1)


def _utc_naive() -> datetime:
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def _to_naive(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _iso(dt: datetime | dt_date | None) -> str | None:
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return dt.isoformat()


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


def _require_owned_course(db: Session, doctor_id: str, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise api_error(404, "Course not found.")
    if course.doctor_id != doctor_id:
        raise api_error(403, "Forbidden: you do not own this course.")
    return course


def _format_course_market(market: CourseMarket | None) -> dict | None:
    if market is None or not market.published:
        return None
    return {
        "why_important": market.why_important,
        "department_importance": market.department_importance,
        "recommended_courses": market.recommended_courses,
        "projects": market.projects,
        "resources": market.resources,
    }


@router.get("/dashboard/summary")
def get_dashboard_summary(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    courses = db.scalars(select(Course).where(Course.doctor_id == user.id)).all()
    course_ids = [c.id for c in courses]
    pending_grading = 0
    total_students = 0
    if course_ids:
        total_students = (
            db.scalar(
                select(func.count(func.distinct(Enrollment.student_id))).where(
                    Enrollment.course_id.in_(course_ids)
                )
            )
            or 0
        )
        pending_grading = (
            db.scalar(
                select(func.count(Submission.id))
                .join(Assignment, Submission.assignment_id == Assignment.id)
                .where(
                    Assignment.course_id.in_(course_ids),
                    Submission.doctor_final_grade.is_(None),
                )
            )
            or 0
        )
    unread_count = (
        db.scalar(
            select(func.count(Message.id)).where(
                Message.recipient_id == user.id,
                Message.is_read.is_(False),
            )
        )
        or 0
    )
    upcoming_deadlines = 0
    students_at_risk = 0
    avg_rating = 0.0
    if course_ids:
        current_dt = _utc_naive()
        week_end = current_dt + timedelta(days=7)
        upcoming_deadlines = (
            db.scalar(
                select(func.count(Assignment.id)).where(
                    Assignment.course_id.in_(course_ids),
                    Assignment.due_date >= current_dt,
                    Assignment.due_date <= week_end,
                )
            )
            or 0
        )
        threshold = _get_settings(db).absence_warning_threshold
        absent_rows = db.execute(
            select(
                AttendanceRecord.student_id,
                AttendanceSession.course_id,
                func.count(AttendanceRecord.id),
            )
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(
                AttendanceSession.course_id.in_(course_ids),
                AttendanceRecord.status == "absent",
            )
            .group_by(AttendanceRecord.student_id, AttendanceSession.course_id)
        ).all()
        students_at_risk = sum(1 for _, _, cnt in absent_rows if cnt >= threshold)

        ratings = db.scalars(
            select(Rating).where(
                ((Rating.target_type == "doctor") & (Rating.target_id == user.id))
                | Rating.course_id.in_(course_ids)
            )
        ).all()
        if ratings:
            avg_rating = round(sum(r.score for r in ratings) / len(ratings), 2)

    return {
        "active_courses_count": len(courses),
        "pending_submissions_to_grade": int(pending_grading),
        "students_at_absence_risk": int(students_at_risk),
        "upcoming_deadlines": int(upcoming_deadlines),
        "average_student_rating": avg_rating,
        "total_enrolled_students": int(total_students),
        "courses_count": len(courses),
        "students_count": int(total_students),
        "pending_grading": int(pending_grading),
        "unread_messages": int(unread_count),
    }


@router.get("/courses")
def get_courses(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(select(Course).where(Course.doctor_id == user.id)).all()
    items = []
    for c in courses:
        enrolled_count = (
            db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == c.id)) or 0
        )
        items.append(
            {
                "id": c.id,
                "code": c.code,
                "title": c.title,
                "department_id": c.department_id,
                "credit_hours": c.credit_hours,
                "schedule": c.schedule,
                "room": c.room,
                "total_lectures": c.total_lectures,
                "enrolled_count": int(enrolled_count),
            }
        )
    return items


@router.get("/courses/{course_id}")
def get_course_detail(
    course_id: str,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course = _require_owned_course(db, user.id, course_id)
    lectures = db.scalars(
        select(Lecture).where(Lecture.course_id == course_id).order_by(Lecture.number)
    ).all()
    sections = db.scalars(
        select(Section).where(Section.course_id == course_id).order_by(Section.number)
    ).all()
    market = db.scalar(select(CourseMarket).where(CourseMarket.course_id == course_id))
    enrolled_count = (
        db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)) or 0
    )
    return {
        "id": course.id,
        "code": course.code,
        "title": course.title,
        "department_id": course.department_id,
        "credit_hours": course.credit_hours,
        "schedule": course.schedule,
        "room": course.room,
        "total_lectures": course.total_lectures,
        "enrolled_count": int(enrolled_count),
        "lectures": [
            {
                "id": lec.id,
                "number": lec.number,
                "title": lec.title,
                "date": _iso(lec.date),
                "material_url": lec.material_url,
            }
            for lec in lectures
        ],
        "sections": [
            {
                "id": section.id,
                "number": section.number,
                "title": section.title,
                "date": _iso(section.date),
                "material_url": section.material_url,
            }
            for section in sections
        ],
        "market": {
            "why_important": market.why_important,
            "department_importance": market.department_importance,
            "recommended_courses": market.recommended_courses,
            "projects": market.projects,
            "resources": market.resources,
            "published": market.published,
            "agreement_confirmed": market.agreement_confirmed,
        } if market else None,
    }


@router.put("/courses/{course_id}/market")
def save_course_market(
    course_id: str,
    payload: CourseMarketRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course = _require_owned_course(db, user.id, course_id)
    if payload.published and not payload.agreement_confirmed:
        raise api_error(
            422,
            "Department-head agreement is required before publishing.",
            {"agreement_confirmed": "Confirm the department-head agreement before publishing."},
        )
    if payload.published and (not payload.recommended_courses or not payload.projects):
        raise api_error(
            422,
            "Add recommended courses and project ideas before publishing.",
            {"recommended_courses": "Add at least one recommended course and project idea."},
        )

    market = db.scalar(select(CourseMarket).where(CourseMarket.course_id == course.id))
    current_time = _utc_naive()
    if market is None:
        market = CourseMarket(
            id=str(uuid.uuid4()),
            course_id=course.id,
            updated_at=current_time,
        )
        db.add(market)

    market.why_important = payload.why_important
    market.department_importance = payload.department_importance
    market.recommended_courses = payload.recommended_courses
    market.projects = payload.projects
    market.resources = payload.resources
    market.published = payload.published
    market.agreement_confirmed = payload.agreement_confirmed if payload.published else False
    market.published_by = user.id if payload.published else None
    market.published_at = current_time if payload.published else None
    market.updated_at = current_time
    db.commit()
    db.refresh(market)
    result = _format_course_market(market) or {}
    result.update({
        "published": market.published,
        "agreement_confirmed": market.agreement_confirmed,
    })
    return result


@router.post("/courses/{course_id}/market/resources", status_code=201)
async def upload_course_market_resource(
    course_id: str,
    title: str = Form(..., min_length=1, max_length=200),
    file: UploadFile = File(...),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, course_id)
    title = title.strip()
    if not title:
        raise api_error(422, "A resource title is required.", {"title": "Enter a resource title."})
    filename = (file.filename or "").lower()
    if not filename.endswith(".pdf"):
        raise api_error(422, "Only PDF resources are supported.", {"file": "Choose a PDF file."})
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise api_error(413, "PDF resources must be 10 MB or smaller.")
    if not data.startswith(b"%PDF-"):
        raise api_error(422, "The uploaded file is not a valid PDF.", {"file": "Choose a valid PDF file."})

    uploads_dir = Path(__file__).resolve().parents[2] / "uploads" / "market"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved_name = f"{uuid.uuid4().hex}.pdf"
    (uploads_dir / saved_name).write_bytes(data)
    return {"title": title.strip(), "url": f"/uploads/market/{saved_name}"}


@router.get("/assignments/pending-count")
def get_pending_count(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    if not course_ids:
        return {"pending_count": 0}
    count = (
        db.scalar(
            select(func.count(Submission.id))
            .join(Assignment, Submission.assignment_id == Assignment.id)
            .where(
                Assignment.course_id.in_(course_ids),
                Submission.doctor_final_grade.is_(None),
            )
        )
        or 0
    )
    return {"pending_count": int(count)}


@router.get("/assignments")
def get_assignments(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(select(Course).where(Course.doctor_id == user.id)).all()
    if course_id:
        courses = [course for course in courses if course.id == course_id]
    course_map = {c.id: c for c in courses}
    if not course_map:
        return []

    assignments = db.scalars(
        select(Assignment)
        .where(Assignment.course_id.in_(list(course_map.keys())))
        .order_by(Assignment.due_date)
    ).all()
    items = []
    for a in assignments:
        subs = db.scalars(select(Submission).where(Submission.assignment_id == a.id)).all()
        c = course_map.get(a.course_id)
        submission_rows = []
        for sub in subs:
            student = db.get(User, sub.student_id)
            submission_rows.append({
                "id": sub.id,
                "student_id": sub.student_id,
                "student_name": student.full_name if student else "",
                "content": sub.content,
                "submitted_at": _iso(sub.submitted_at),
                "is_late": sub.is_late,
                "ai_score_out_of_10": float(sub.ai_score_out_of_10) if sub.ai_score_out_of_10 is not None else None,
                "ai_score": float(sub.ai_score_out_of_10) if sub.ai_score_out_of_10 is not None else None,
                "ai_evaluation": {
                    "score_out_of_10": float(sub.ai_score_out_of_10) if sub.ai_score_out_of_10 is not None else 0,
                    "feedback_summary": sub.ai_feedback or "",
                    "confidence": float(sub.ai_confidence) if sub.ai_confidence is not None else 0,
                },
                "ai_feedback": sub.ai_feedback,
                "ai_confidence": float(sub.ai_confidence) if sub.ai_confidence is not None else None,
                "ai_criteria": sub.ai_criteria,
                "ai_rationale": sub.ai_rationale,
                "doctor_final_grade": sub.doctor_final_grade,
                "doctor_feedback": sub.doctor_feedback,
                "grade_released": sub.grade_released,
                "graded_at": _iso(sub.graded_at),
            })
        items.append(
            {
                "id": a.id,
                "course_id": a.course_id,
                "course_code": c.code if c else "",
                "title": a.title,
                "description": a.description,
                "reference_solution": a.reference_solution,
                "grading_criteria": a.grading_criteria,
                "due_date": _iso(a.due_date),
                "max_grade": a.max_grade,
                "submissions_count": len(subs),
                "pending_count": sum(1 for s in subs if s.doctor_final_grade is None),
                "total_submissions": len(subs),
                "pending_submissions": sum(1 for s in subs if s.doctor_final_grade is None),
                "graded_submissions": sum(1 for s in subs if s.doctor_final_grade is not None),
                "submissions": submission_rows,
            }
        )
    return items


@router.post("/assignments", status_code=201)
def create_assignment(
    payload: CreateAssignmentRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
    assignment = Assignment(
        id=f"asg-{uuid.uuid4().hex[:12]}",
        course_id=payload.course_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        reference_solution=payload.reference_solution,
        grading_criteria=payload.grading_criteria,
        due_date=_to_naive(payload.due_date),
        max_grade=payload.max_grade,
        created_at=_utc_naive(),
    )
    db.add(assignment)
    db.commit()
    return {
        "id": assignment.id,
        "course_id": assignment.course_id,
        "title": assignment.title,
        "due_date": _iso(assignment.due_date),
        "max_grade": assignment.max_grade,
    }


@router.patch("/assignments/{assignment_id}")
def update_assignment(
    assignment_id: str,
    payload: UpdateAssignmentRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise api_error(404, "Assignment not found.")
    _require_owned_course(db, user.id, assignment.course_id)

    if payload.title is not None:
        assignment.title = payload.title.strip()
    if payload.description is not None:
        assignment.description = payload.description.strip()
    if payload.reference_solution is not None:
        assignment.reference_solution = payload.reference_solution
    if payload.grading_criteria is not None:
        assignment.grading_criteria = payload.grading_criteria
    if payload.due_date is not None:
        assignment.due_date = _to_naive(payload.due_date)
    if payload.max_grade is not None:
        assignment.max_grade = payload.max_grade
    db.commit()
    return {"id": assignment.id, "title": assignment.title, "max_grade": assignment.max_grade}


@router.post("/lectures/upload-pdf", status_code=201)
async def upload_lecture_pdf(
    file: UploadFile = File(...),
    user: User = Depends(require_role("doctor")),
) -> dict:
    data = await file.read()
    if not data:
        raise api_error(422, "Validation failed", {"file": "Uploaded PDF is empty."})
    uploads_dir = Path(__file__).resolve().parents[2] / "uploads" / "lectures"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:10]}_{(file.filename or 'lecture.pdf').replace(' ', '_')}"
    target = uploads_dir / safe_name
    target.write_bytes(data)
    return {"material_url": f"http://localhost:8000/uploads/lectures/{safe_name}"}


@router.post("/lectures", status_code=201)
def create_lecture(
    payload: CreateLectureRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
    existing_numbers = list(
        db.scalars(select(Lecture.number).where(Lecture.course_id == payload.course_id)).all()
    )
    if payload.number in existing_numbers:
        raise api_error(422, "Validation failed", {"number": "Lecture number already exists."})
    existing_titles = list(
        db.scalars(select(Lecture.title).where(Lecture.course_id == payload.course_id)).all()
    )
    if payload.title.strip().lower() in {title.strip().lower() for title in existing_titles}:
        raise api_error(422, "Validation failed", {"title": "Lecture name already exists in this course."})
    lec = Lecture(
        id=f"lec-{uuid.uuid4().hex[:12]}",
        course_id=payload.course_id,
        number=payload.number,
        title=payload.title.strip(),
        date=payload.date,
        material_url=payload.material_url,
    )
    db.add(lec)
    db.commit()
    return {"id": lec.id, "course_id": lec.course_id, "number": lec.number, "title": lec.title}


@router.post("/sections", status_code=201)
def create_section(
    payload: CreateSectionRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
    if not payload.title.strip():
        raise api_error(422, "Validation failed", {"title": "Section name cannot be empty."})
    duplicate = db.scalar(
        select(Section.id).where(
            Section.course_id == payload.course_id,
            Section.number == payload.number,
        )
    )
    if duplicate is not None:
        raise api_error(422, "Validation failed", {"number": "Section number already exists in this course."})
    duplicate_title = db.scalar(
        select(Section.id).where(
            Section.course_id == payload.course_id,
            func.lower(Section.title) == payload.title.strip().lower(),
        )
    )
    if duplicate_title is not None:
        raise api_error(422, "Validation failed", {"title": "Section name already exists in this course."})

    section = Section(
        id=f"sec-{uuid.uuid4().hex[:12]}",
        course_id=payload.course_id,
        number=payload.number,
        title=payload.title.strip(),
        date=payload.date,
        material_url=payload.material_url.strip() or None if payload.material_url else None,
    )
    db.add(section)
    db.commit()
    return {
        "id": section.id,
        "course_id": section.course_id,
        "number": section.number,
        "title": section.title,
        "date": _iso(section.date),
        "material_url": section.material_url,
    }


@router.patch("/sections/{section_id}")
def update_section(
    section_id: str,
    payload: UpdateSectionRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    section = db.get(Section, section_id)
    if section is None:
        raise api_error(404, "Section not found.")
    _require_owned_course(db, user.id, section.course_id)

    if payload.number is not None:
        duplicate = db.scalar(
            select(Section.id).where(
                Section.course_id == section.course_id,
                Section.number == payload.number,
                Section.id != section_id,
            )
        )
        if duplicate is not None:
            raise api_error(422, "Validation failed", {"number": "Section number already exists in this course."})
        section.number = payload.number
    if payload.title is not None:
        if not payload.title.strip():
            raise api_error(422, "Validation failed", {"title": "Section name cannot be empty."})
        duplicate_title = db.scalar(
            select(Section.id).where(
                Section.course_id == section.course_id,
                func.lower(Section.title) == payload.title.strip().lower(),
                Section.id != section_id,
            )
        )
        if duplicate_title is not None:
            raise api_error(422, "Validation failed", {"title": "Section name already exists in this course."})
        section.title = payload.title.strip()
    if "date" in payload.model_fields_set:
        section.date = payload.date
    if "material_url" in payload.model_fields_set:
        section.material_url = payload.material_url.strip() or None if payload.material_url else None

    db.commit()
    return {
        "id": section.id,
        "course_id": section.course_id,
        "number": section.number,
        "title": section.title,
        "date": _iso(section.date),
        "material_url": section.material_url,
    }


@router.patch("/lectures/{lecture_id}")
def update_lecture(
    lecture_id: str,
    payload: UpdateLectureRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    lec = db.get(Lecture, lecture_id)
    if lec is None:
        raise api_error(404, "Lecture not found.")
    _require_owned_course(db, user.id, lec.course_id)

    if payload.number is not None:
        duplicate_number = db.scalar(
            select(Lecture.id).where(
                Lecture.course_id == lec.course_id,
                Lecture.number == payload.number,
                Lecture.id != lecture_id,
            )
        )
        if duplicate_number:
            raise api_error(422, "Validation failed", {"number": "Lecture number already exists in this course."})
    if payload.title is not None:
        duplicate_title = db.scalar(
            select(Lecture.id).where(
                Lecture.course_id == lec.course_id,
                func.lower(Lecture.title) == payload.title.strip().lower(),
                Lecture.id != lecture_id,
            )
        )
        if duplicate_title:
            raise api_error(422, "Validation failed", {"title": "Lecture name already exists in this course."})
    if payload.number is not None:
        lec.number = payload.number
    if payload.title is not None:
        lec.title = payload.title.strip()
    if payload.date is not None:
        lec.date = payload.date
    if payload.material_url is not None:
        lec.material_url = payload.material_url
    db.commit()
    return {"id": lec.id, "number": lec.number, "title": lec.title}


@router.post("/submissions/{submission_id}/grade")
def grade_submission(
    submission_id: str,
    payload: GradeSubmissionRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    sub = db.get(Submission, submission_id)
    if sub is None:
        raise api_error(404, "Submission not found.")
    assignment = db.get(Assignment, sub.assignment_id)
    if assignment is None:
        raise api_error(404, "Assignment not found.")
    _require_owned_course(db, user.id, assignment.course_id)

    if payload.doctor_final_grade < 0 or payload.doctor_final_grade > assignment.max_grade:
        raise api_error(
            422,
            "Validation failed",
            {"doctor_final_grade": f"Grade must be between 0 and {assignment.max_grade}."},
        )

    sub.doctor_final_grade = payload.doctor_final_grade
    sub.doctor_feedback = payload.doctor_feedback
    sub.grade_released = payload.release_grade
    sub.graded_at = _utc_naive()
    db.commit()
    return {
        "id": sub.id,
        "doctor_final_grade": sub.doctor_final_grade,
        "doctor_feedback": sub.doctor_feedback,
        "grade_released": sub.grade_released,
        "graded_at": _iso(sub.graded_at),
    }


@router.post("/submissions/{submission_id}/release")
def release_submission_grade(
    submission_id: str,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    sub = db.get(Submission, submission_id)
    if sub is None:
        raise api_error(404, "Submission not found.")
    assignment = db.get(Assignment, sub.assignment_id)
    if assignment is None:
        raise api_error(404, "Assignment not found.")
    _require_owned_course(db, user.id, assignment.course_id)
    if sub.doctor_final_grade is None:
        raise api_error(422, "Validation failed", {"doctor_final_grade": "Grade must be set before releasing."})
    sub.grade_released = True
    db.commit()
    return {"id": sub.id, "grade_released": True}


@router.post("/quizzes/generate-ai")
async def generate_quiz_with_ai(
    file: UploadFile = File(...),
    num_questions: int = Form(5),
    easy_pct: int = Form(30),
    medium_pct: int = Form(50),
    hard_pct: int = Form(20),
    lecture_name: str = Form("Lecture"),
    user: User = Depends(require_role("doctor")),
) -> dict:
    n8n_url = os.getenv("N8N_QUIZ_WEBHOOK_URL", "").strip()
    if not n8n_url:
        raise api_error(503, "AI Quiz Generator webhook (N8N_QUIZ_WEBHOOK_URL) is not configured.")
    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise api_error(422, "Validation failed", {"file": "Uploaded PDF is empty."})
    pdf_b64 = base64.b64encode(pdf_bytes).decode("ascii")
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                n8n_url,
                json={
                    "lecture_name": lecture_name,
                    "file_name": file.filename or "lecture.pdf",
                    "num_questions": num_questions,
                    "easy_pct": easy_pct,
                    "medium_pct": medium_pct,
                    "hard_pct": hard_pct,
                    "question_types": ["mcq"],
                    "pdf_base64": pdf_b64,
                },
            )
    except Exception as exc:
        raise api_error(502, f"Could not reach AI Quiz Generator: {exc}")
    if resp.status_code != 200:
        raise api_error(502, "AI Quiz Generator failed to produce questions.")
    data = resp.json()
    return {"questions": data.get("questions", [])}


@router.get("/quizzes")
def get_quizzes(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Course.id).where(Course.doctor_id == user.id)
    if course_id:
        stmt = stmt.where(Course.id == course_id)
    course_ids = list(db.scalars(stmt).all())
    if not course_ids:
        return []
    quizzes = db.scalars(select(Quiz).where(Quiz.course_id.in_(course_ids))).all()
    course_map = {
        course.id: course
        for course in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    }
    current = _utc_naive()
    rows = []
    for quiz in quizzes:
        attempts = db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id)).all()
        scores = [attempt.score for attempt in attempts]
        total_enrolled = db.scalar(
            select(func.count(func.distinct(Enrollment.student_id))).where(
                Enrollment.course_id == quiz.course_id
            )
        ) or 0
        status = "closed" if current > quiz.available_to else ("active" if current >= quiz.available_from else "upcoming")
        course = course_map.get(quiz.course_id)
        rows.append({
            "id": quiz.id,
            "course_id": quiz.course_id,
            "course_code": course.code if course else "",
            "title": quiz.title,
            "duration_minutes": quiz.duration_minutes,
            "available_from": _iso(quiz.available_from),
            "available_to": _iso(quiz.available_to),
            "status": status,
            "total_enrolled": int(total_enrolled),
            "completed_count": len(attempts),
            "average_score": round(sum(scores) / len(scores), 2) if scores else None,
            "questions_count": len(quiz.questions_json or []),
            "questions": normalize_quiz_questions(quiz.questions_json or []),
        })
    return rows


@router.post("/quizzes", status_code=201)
def create_quiz(
    payload: CreateQuizRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
    available_from = _to_naive(payload.available_from)
    available_to = _to_naive(payload.available_to)
    if available_to <= available_from:
        raise api_error(422, "Validation failed", {"available_to": "Must be after the opening time."})
    quiz = Quiz(
        id=f"quiz-{uuid.uuid4().hex[:12]}",
        course_id=payload.course_id,
        title=payload.title.strip(),
        duration_minutes=payload.duration_minutes,
        available_from=available_from,
        available_to=available_to,
        questions_json=normalize_quiz_questions(payload.questions),
    )
    db.add(quiz)
    db.commit()
    return {"id": quiz.id, "course_id": quiz.course_id, "title": quiz.title}


@router.patch("/quizzes/{quiz_id}")
def update_quiz(
    quiz_id: str,
    payload: UpdateQuizRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise api_error(404, "Quiz not found.")
    _require_owned_course(db, user.id, quiz.course_id)

    available_from = _to_naive(payload.available_from) if payload.available_from is not None else quiz.available_from
    available_to = _to_naive(payload.available_to) if payload.available_to is not None else quiz.available_to
    if available_to <= available_from:
        raise api_error(422, "Validation failed", {"available_to": "Must be after the opening time."})
    if payload.title is not None:
        quiz.title = payload.title.strip()
    if payload.duration_minutes is not None:
        quiz.duration_minutes = payload.duration_minutes
    if payload.available_from is not None:
        quiz.available_from = available_from
    if payload.available_to is not None:
        quiz.available_to = available_to
    if payload.questions is not None:
        quiz.questions_json = normalize_quiz_questions(payload.questions)
    db.commit()
    return {"id": quiz.id, "title": quiz.title}


@router.get("/quizzes/{quiz_id}/results")
def get_quiz_results(
    quiz_id: str,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise api_error(404, "Quiz not found.")
    _require_owned_course(db, user.id, quiz.course_id)
    attempts = db.scalars(select(QuizAttempt).where(QuizAttempt.quiz_id == quiz_id)).all()
    student_ids = list({a.student_id for a in attempts})
    students_map = (
        {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(student_ids))).all()}
        if student_ids
        else {}
    )
    return {
        "quiz_id": quiz.id,
        "title": quiz.title,
        "attempts": [
            {
                "id": a.id,
                "student_id": a.student_id,
                "student_name": students_map.get(a.student_id, ""),
                "score": a.score,
                "total": a.total,
                "submitted_at": _iso(a.submitted_at),
            }
            for a in attempts
        ],
    }


@router.get("/attendance")
def get_attendance(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Course.id).where(Course.doctor_id == user.id)
    if course_id:
        stmt = stmt.where(Course.id == course_id)
    course_ids = list(db.scalars(stmt).all())
    if not course_ids:
        return []
    sessions = db.scalars(
        select(AttendanceSession)
        .where(AttendanceSession.course_id.in_(course_ids))
        .order_by(AttendanceSession.date.desc())
    ).all()
    course_map = {
        course.id: course
        for course in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    }
    rows = []
    for session in sessions:
        records = db.scalars(
            select(AttendanceRecord).where(AttendanceRecord.session_id == session.id)
        ).all()
        lecture = db.get(Lecture, session.lecture_id) if session.lecture_id else None
        rows.append({
            "id": session.id,
            "course_id": session.course_id,
            "course_code": course_map.get(session.course_id).code if session.course_id in course_map else "",
            "lecture_id": session.lecture_id,
            "lecture_title": lecture.title if lecture else "",
            "lecture_number": lecture.number if lecture else None,
            "date": _iso(session.date),
            "method": session.method,
            "present_count": sum(1 for record in records if record.status == "present"),
            "absent_count": sum(1 for record in records if record.status == "absent"),
            "total": len(records),
            "records": [
                {"student_id": record.student_id, "status": record.status}
                for record in records
            ],
        })
    return rows


@router.post("/attendance", status_code=201)
def record_attendance(
    payload: RecordAttendanceRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course = _require_owned_course(db, user.id, payload.course_id)
    if payload.method not in {"manual", "dynamic_qr"}:
        raise api_error(422, "Validation failed", {"method": "Must be manual or dynamic_qr."})
    if payload.lecture_id:
        lecture = db.get(Lecture, payload.lecture_id)
        if lecture is None or lecture.course_id != course.id:
            raise api_error(422, "Validation failed", {"lecture_id": "Lecture does not belong to this course."})

    enrolled_ids = set(
        db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)).all()
    )
    for entry in payload.records:
        if entry.student_id not in enrolled_ids:
            raise api_error(422, "Validation failed", {"records": f"Student {entry.student_id} is not enrolled."})
        if entry.status not in {"present", "absent", "excused"}:
            raise api_error(422, "Validation failed", {"records": f"Invalid status: {entry.status}"})

    current_time = _utc_naive()
    session = AttendanceSession(
        id=f"att-{uuid.uuid4().hex[:12]}",
        course_id=course.id,
        lecture_id=payload.lecture_id,
        date=payload.date,
        method=payload.method,
    )
    db.add(session)
    db.flush()

    setting = _get_settings(db)
    warnings_created = 0
    for entry in payload.records:
        db.add(
            AttendanceRecord(
                id=f"rec-{uuid.uuid4().hex[:12]}",
                session_id=session.id,
                student_id=entry.student_id,
                status=entry.status,
            )
        )
        if entry.status == "present" and setting.points_attendance_present > 0:
            db.add(
                PointsLedger(
                    id=f"pts-{uuid.uuid4().hex[:12]}",
                    student_id=entry.student_id,
                    month=current_time.strftime("%Y-%m"),
                    source="attendance",
                    points=setting.points_attendance_present,
                    reference_id=session.id,
                    description=f"Attended {course.code}",
                    created_at=current_time,
                )
            )
        elif entry.status == "absent":
            absent_count = (
                db.scalar(
                    select(func.count(AttendanceRecord.id))
                    .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
                    .where(
                        AttendanceRecord.student_id == entry.student_id,
                        AttendanceSession.course_id == course.id,
                        AttendanceRecord.status == "absent",
                    )
                )
                or 0
            )
            if absent_count >= setting.absence_warning_threshold:
                already_warned = db.scalar(
                    select(Message.id).where(
                        Message.recipient_id == entry.student_id,
                        Message.course_id == course.id,
                        Message.sender_type == "system",
                        Message.type == "warning",
                    )
                )
                if already_warned is None:
                    db.add(
                        Message(
                            id=f"msg-{uuid.uuid4().hex[:12]}",
                            sender_id=None,
                            sender_type="system",
                            sender_name="A Plus System",
                            recipient_id=entry.student_id,
                            course_id=course.id,
                            type="warning",
                            subject=f"Absence Warning – {course.code}",
                            body=f"You have reached {absent_count} absences in {course.title}.",
                            is_read=False,
                            created_at=current_time,
                        )
                    )
                    warnings_created += 1

    db.commit()
    return {"session_id": session.id, "warnings_created": warnings_created}


@router.patch("/attendance/{session_id}")
def update_attendance(
    session_id: str,
    payload: UpdateAttendanceRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise api_error(404, "Attendance session not found.")
    course = _require_owned_course(db, user.id, session.course_id)
    enrolled_ids = set(
        db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)).all()
    )
    seen_ids: set[str] = set()
    for entry in payload.records:
        if entry.student_id not in enrolled_ids:
            raise api_error(422, "Validation failed", {"records": "Student is not enrolled."})
        if entry.status not in {"present", "absent", "excused"}:
            raise api_error(422, "Validation failed", {"records": "Invalid attendance status."})
        if entry.student_id in seen_ids:
            raise api_error(422, "Validation failed", {"records": "A student may appear only once."})
        seen_ids.add(entry.student_id)
    if payload.date is not None:
        session.date = payload.date

    old_records = db.scalars(
        select(AttendanceRecord).where(AttendanceRecord.session_id == session.id)
    ).all()
    for record in old_records:
        db.delete(record)
    old_points = db.scalars(
        select(PointsLedger).where(
            PointsLedger.reference_id == session.id,
            PointsLedger.source == "attendance",
        )
    ).all()
    for entry in old_points:
        db.delete(entry)

    setting = _get_settings(db)
    current_time = _utc_naive()
    for entry in payload.records:
        db.add(
            AttendanceRecord(
                id=f"rec-{uuid.uuid4().hex[:12]}",
                session_id=session.id,
                student_id=entry.student_id,
                status=entry.status,
            )
        )
        if entry.status == "present" and setting.points_attendance_present > 0:
            db.add(
                PointsLedger(
                    id=f"pts-{uuid.uuid4().hex[:12]}",
                    student_id=entry.student_id,
                    month=current_time.strftime("%Y-%m"),
                    source="attendance",
                    points=setting.points_attendance_present,
                    reference_id=session.id,
                    description=f"Attended {course.code}",
                    created_at=current_time,
                )
            )
    db.commit()
    return {"session_id": session.id, "updated": len(payload.records)}


@router.delete("/attendance/{session_id}")
def delete_attendance(
    session_id: str,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise api_error(404, "Attendance session not found.")
    _require_owned_course(db, user.id, session.course_id)

    records = db.scalars(
        select(AttendanceRecord).where(AttendanceRecord.session_id == session.id)
    ).all()
    for record in records:
        db.delete(record)
    points = db.scalars(
        select(PointsLedger).where(
            PointsLedger.reference_id == session.id,
            PointsLedger.source == "attendance",
        )
    ).all()
    for entry in points:
        db.delete(entry)
    db.delete(session)
    db.commit()
    return {"deleted": True, "session_id": session_id}


@router.get("/students")
def get_students(
    course_id: str | None = Query(default=None),
    course: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    owned_courses = db.scalars(select(Course).where(Course.doctor_id == user.id)).all()
    owned_ids = [c.id for c in owned_courses]
    by_code = {c.code: c.id for c in owned_courses}
    selected_course = course_id or course
    if selected_course and selected_course != "all":
        resolved_id = selected_course if selected_course in owned_ids else by_code.get(selected_course)
        if not resolved_id:
            raise api_error(403, "Forbidden: you do not own this course.")
        target_courses = [resolved_id]
    else:
        target_courses = owned_ids

    if not target_courses:
        return []

    student_ids = list(
        db.scalars(
            select(func.distinct(Enrollment.student_id)).where(
                Enrollment.course_id.in_(target_courses)
            )
        ).all()
    )
    if not student_ids:
        return []
    students = db.scalars(select(User).where(User.id.in_(student_ids))).all()
    enrolled_pairs = set(
        db.execute(
            select(Enrollment.student_id, Enrollment.course_id).where(
                Enrollment.course_id.in_(target_courses)
            )
        ).all()
    )
    threshold = _get_settings(db).absence_warning_threshold
    rows = []
    for s in students:
        for cid in target_courses:
            if (s.id, cid) not in enrolled_pairs:
                continue
            course = db.get(Course, cid)
            if course is None:
                continue
            session_ids = list(
                db.scalars(select(AttendanceSession.id).where(AttendanceSession.course_id == cid)).all()
            )
            records = db.scalars(
                select(AttendanceRecord).where(
                    AttendanceRecord.student_id == s.id,
                    AttendanceRecord.session_id.in_(session_ids),
                )
            ).all() if session_ids else []
            present_count = sum(1 for record in records if record.status == "present")
            absences_count = sum(1 for record in records if record.status == "absent")
            total_sessions = len(records)
            attendance_rate = round((present_count / total_sessions) * 100, 1) if total_sessions else 100.0
            assignments = db.scalars(select(Assignment).where(Assignment.course_id == cid)).all()
            max_grade = max((assignment.max_grade for assignment in assignments), default=None)
            grades = []
            for assignment in assignments:
                submissions = db.scalars(
                    select(Submission).where(
                        Submission.assignment_id == assignment.id,
                        Submission.student_id == s.id,
                        Submission.doctor_final_grade.is_not(None),
                    )
                ).all()
                grades.extend(sub.doctor_final_grade for sub in submissions)
            current_grade = round(sum(grades) / len(grades), 1) if grades else None
            month_key = _utc_naive().strftime("%Y-%m")
            points = db.scalar(
                select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                    PointsLedger.student_id == s.id,
                    PointsLedger.month == month_key,
                )
            ) or 0
            rows.append({
                "student_id": s.id,
                "id": s.id,
                "name": s.full_name,
                "full_name": s.full_name,
                "email": s.email,
                "university_id": s.university_id,
                "course_code": course.code,
                "course_id": cid,
                "attendance_rate": attendance_rate,
                "present_count": present_count,
                "total_sessions": total_sessions,
                "absences_count": absences_count,
                "at_penalty_risk": absences_count >= threshold,
                "current_grade": current_grade,
                "max_grade": max_grade,
                "current_month_points": int(points),
            })
    return rows


@router.post("/students/{student_id}/bonus", status_code=201)
def grant_bonus(
    student_id: str,
    payload: GrantBonusRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    owned_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    enrolled = (
        db.scalar(
            select(Enrollment.id).where(
                Enrollment.student_id == student_id,
                Enrollment.course_id.in_(owned_ids),
            )
        )
        if owned_ids
        else None
    )
    if enrolled is None:
        raise api_error(403, "Forbidden: student is not enrolled in any of your courses.")

    current_time = _utc_naive()
    entry = PointsLedger(
        id=f"pts-{uuid.uuid4().hex[:12]}",
        student_id=student_id,
        month=current_time.strftime("%Y-%m"),
        source="bonus",
        points=payload.points,
        reference_id=user.id,
        description=payload.description.strip(),
        created_at=current_time,
    )
    db.add(entry)
    db.commit()
    return {"id": entry.id, "student_id": student_id, "points": entry.points}


@router.get("/messages")
def get_sent_messages(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Message).where(Message.sender_id == user.id)
    if course_id:
        stmt = stmt.where(Message.course_id == course_id)
    msgs = db.scalars(stmt.order_by(Message.created_at.desc())).all()
    return [
        {
            "id": m.id,
            "recipient_id": m.recipient_id,
            "course_id": m.course_id,
            "type": m.type,
            "subject": m.subject,
            "body": m.body,
            "created_at": _iso(m.created_at),
        }
        for m in msgs
    ]


@router.post("/messages", status_code=201)
def send_message(
    payload: SendDoctorMessageRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course = _require_owned_course(db, user.id, payload.course_id)
    if payload.type not in {"warning", "notice", "suggestion"}:
        raise api_error(422, "Validation failed", {"type": "Must be warning, notice, or suggestion."})

    enrolled_ids = list(
        db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)).all()
    )
    targets = payload.recipient_ids if payload.recipient_ids else enrolled_ids
    for rid in targets:
        if rid not in enrolled_ids:
            raise api_error(403, f"Forbidden: student {rid} is not enrolled in this course.")

    current_time = _utc_naive()
    sender_name = doctor_display_name(user.full_name)
    for rid in targets:
        db.add(
            Message(
                id=f"msg-{uuid.uuid4().hex[:12]}",
                sender_id=user.id,
                sender_type="doctor",
                sender_name=sender_name,
                recipient_id=rid,
                course_id=course.id,
                type=payload.type,
                subject=payload.subject.strip(),
                body=payload.body.strip(),
                is_read=False,
                created_at=current_time,
            )
        )
    db.commit()
    return {"sent_count": len(targets)}


@router.get("/inbox")
def get_inbox(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Message).where(Message.recipient_id == user.id)
    if course_id:
        stmt = stmt.where(Message.course_id == course_id)
    msgs = db.scalars(stmt.order_by(Message.created_at.desc())).all()
    return [
        {
            "id": m.id,
            "sender_name": m.sender_name,
            "sender_type": m.sender_type,
            "course_id": m.course_id,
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
    user: User = Depends(require_role("doctor")),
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
    user: User = Depends(require_role("doctor")),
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


@router.get("/ratings")
def get_ratings(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    course_map = {
        course.id: course
        for course in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    } if course_ids else {}
    lecture_map = {
        lecture.id: lecture
        for lecture in db.scalars(select(Lecture).where(Lecture.course_id.in_(course_ids))).all()
    } if course_ids else {}
    section_map = {
        section.id: section
        for section in db.scalars(select(Section).where(Section.course_id.in_(course_ids))).all()
    } if course_ids else {}
    ratings = db.scalars(
        select(Rating).where(
            ((Rating.target_type == "doctor") & (Rating.target_id == user.id))
            | (Rating.course_id.in_(course_ids) if course_ids else False)
        )
    ).all()
    avg_score = round(sum(r.score for r in ratings) / len(ratings), 2) if ratings else 0.0
    comments_list = [
        {
            "score": r.score,
            "comment": r.comment,
            "course_code": course_map.get(r.course_id).code if r.course_id in course_map else "",
            "lecture_id": r.target_id if r.target_type == "lecture" else r.lecture_id,
            "section_id": r.section_id,
            "target_type": r.target_type,
            "target_title": (
                lecture_map[r.target_id].title
                if r.target_type == "lecture" and r.target_id in lecture_map
                else section_map[r.section_id].title
                if r.target_type == "section" and r.section_id in section_map
                else "Doctor Rating"
            ),
            "date": r.created_at.strftime("%Y-%m-%d"),
            "created_at": _iso(r.created_at),
        }
        for r in ratings
        if r.comment
    ]
    doctor_ratings = [r for r in ratings if r.target_type == "doctor"]
    lecture_ratings = [r for r in ratings if r.target_type == "lecture"]
    section_ratings = [r for r in ratings if r.target_type == "section"]
    doctor_avg = round(sum(r.score for r in doctor_ratings) / len(doctor_ratings), 2) if doctor_ratings else None
    lecture_avg = round(sum(r.score for r in lecture_ratings) / len(lecture_ratings), 2) if lecture_ratings else None
    section_avg = round(sum(r.score for r in section_ratings) / len(section_ratings), 2) if section_ratings else None
    lecture_rows = []
    lecture_feedbacks = []
    for lecture in db.scalars(
        select(Lecture)
        .where(Lecture.course_id.in_(course_ids))
        .order_by(Lecture.number)
    ).all():
        lecture_rows_ratings = [
            r
            for r in lecture_ratings
            if r.target_id == lecture.id or r.lecture_id == lecture.id
        ]
        lecture_feedbacks.extend(
            {
                "lecture_id": lecture.id,
                "course_code": course_map.get(lecture.course_id).code if lecture.course_id in course_map else "",
                "score": r.score,
                "comment": r.comment,
                "date": r.created_at.strftime("%Y-%m-%d"),
                "created_at": _iso(r.created_at),
            }
            for r in lecture_rows_ratings
        )
        lecture_average = (
            round(sum(r.score for r in lecture_rows_ratings) / len(lecture_rows_ratings), 2)
            if lecture_rows_ratings else None
        )
        lecture_rows.append({
            "lecture_id": lecture.id,
            "lecture_number": lecture.number,
            "lecture_title": lecture.title,
            "course_code": course_map.get(lecture.course_id).code if lecture.course_id in course_map else "",
            "lecture_average": lecture_average,
            "lecture_count": len(lecture_rows_ratings),
        })
    section_rows = []
    for section in db.scalars(
        select(Section)
        .where(Section.course_id.in_(course_ids))
        .order_by(Section.course_id, Section.number)
    ).all() if course_ids else []:
        section_rows_ratings = [r for r in section_ratings if r.section_id == section.id]
        section_average = (
            round(sum(r.score for r in section_rows_ratings) / len(section_rows_ratings), 2)
            if section_rows_ratings else None
        )
        section_rows.append({
            "section_id": section.id,
            "section_number": section.number,
            "section_title": section.title,
            "section_date": _iso(section.date),
            "course_code": course_map.get(section.course_id).code if section.course_id in course_map else "",
            "section_average": section_average,
            "section_count": len(section_rows_ratings),
        })
    return {
        "overall_average": avg_score,
        "total_count": len(ratings),
        "overall_score": avg_score if ratings else None,
        "total_evaluations": len(ratings),
        "breakdown": [
            {"metric": "Overall Doctor Rating", "score": doctor_avg},
            {"metric": "Lecture Quality", "score": lecture_avg},
            {"metric": "Section Quality", "score": section_avg},
        ],
        "lecture_ratings": lecture_rows,
        "lecture_feedbacks": lecture_feedbacks,
        "section_ratings": section_rows,
        "doctor_feedbacks": [
            {
                "score": r.score,
                "comment": r.comment,
                "course_code": course_map.get(r.course_id).code if r.course_id in course_map else "",
                "date": r.created_at.strftime("%Y-%m-%d"),
            }
            for r in doctor_ratings
        ],
        "courses": [
            {
                "course_id": course.id,
                "course_code": course.code,
                "average_score": round(
                    sum(r.score for r in ratings if r.course_id == course.id) /
                    len([r for r in ratings if r.course_id == course.id]),
                    2,
                ) if any(r.course_id == course.id for r in ratings) else None,
            }
            for course in course_map.values()
        ],
        "average_score": avg_score,
        "count": len(ratings),
        "anonymous_comments": comments_list,
        "comments": comments_list,
    }


@router.get("/profile")
def get_profile(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    dept = db.get(Department, user.department_id) if user.department_id else None
    return {
        "id": user.id,
        "full_name": doctor_display_name(user.full_name),
        "email": user.email,
        "role": user.role,
        "university_id": user.university_id,
        "department": dept.name if dept else None,
    }
