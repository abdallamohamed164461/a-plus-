"""Doctor domain FastAPI router matching docs/api-contract.md."""
from datetime import date as dt_date, datetime, timedelta, timezone
from typing import Any
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
from app.db.session import get_db
from app.deps.auth import require_role
from app.models.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Course,
    Department,
    Enrollment,
    Lecture,
    Message,
    PointsLedger,
    Quiz,
    QuizAttempt,
    Rating,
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


class UpdateLectureRequest(BaseModel):
    number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    date: dt_date | None = None
    material_url: str | None = Field(default=None, max_length=500)


class GradeSubmissionRequest(BaseModel):
    doctor_final_grade: int
    doctor_feedback: str | None = None
    release_grade: bool = False


class CreateQuizRequest(BaseModel):
    course_id: str
    title: str = Field(..., min_length=1, max_length=200)
    duration_minutes: int = Field(..., ge=1, le=300)
    available_from: datetime
    available_to: datetime
    questions: list[dict[str, Any]] = Field(default_factory=list)


class UpdateQuizRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    duration_minutes: int | None = Field(default=None, ge=1, le=300)
    available_from: datetime | None = None
    available_to: datetime | None = None
    questions: list[dict[str, Any]] | None = None


class AttendanceEntry(BaseModel):
    student_id: str
    status: str


class RecordAttendanceRequest(BaseModel):
    course_id: str
    lecture_id: str | None = None
    date: dt_date
    method: str = Field(default="manual")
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
    }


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
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    courses = db.scalars(select(Course).where(Course.doctor_id == user.id)).all()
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
                "submissions": [
                    {
                        "id": s.id,
                        "student_id": s.student_id,
                        "content": s.content,
                        "submitted_at": _iso(s.submitted_at),
                        "is_late": s.is_late,
                        "ai_score_out_of_10": float(s.ai_score_out_of_10) if s.ai_score_out_of_10 is not None else None,
                        "ai_feedback": s.ai_feedback,
                        "ai_confidence": float(s.ai_confidence) if s.ai_confidence is not None else None,
                        "ai_criteria": s.ai_criteria,
                        "ai_rationale": s.ai_rationale,
                        "doctor_final_grade": s.doctor_final_grade,
                        "doctor_feedback": s.doctor_feedback,
                        "grade_released": s.grade_released,
                        "graded_at": _iso(s.graded_at),
                    }
                    for s in subs
                ],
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


@router.post("/lectures", status_code=201)
def create_lecture(
    payload: CreateLectureRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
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


@router.get("/quizzes")
def get_quizzes(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    course_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    if not course_ids:
        return []
    quizzes = db.scalars(select(Quiz).where(Quiz.course_id.in_(course_ids))).all()
    return [
        {
            "id": q.id,
            "course_id": q.course_id,
            "title": q.title,
            "duration_minutes": q.duration_minutes,
            "available_from": _iso(q.available_from),
            "available_to": _iso(q.available_to),
            "questions_count": len(q.questions_json or []),
        }
        for q in quizzes
    ]


@router.post("/quizzes", status_code=201)
def create_quiz(
    payload: CreateQuizRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    _require_owned_course(db, user.id, payload.course_id)
    quiz = Quiz(
        id=f"quiz-{uuid.uuid4().hex[:12]}",
        course_id=payload.course_id,
        title=payload.title.strip(),
        duration_minutes=payload.duration_minutes,
        available_from=_to_naive(payload.available_from),
        available_to=_to_naive(payload.available_to),
        questions_json=payload.questions,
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

    if payload.title is not None:
        quiz.title = payload.title.strip()
    if payload.duration_minutes is not None:
        quiz.duration_minutes = payload.duration_minutes
    if payload.available_from is not None:
        quiz.available_from = _to_naive(payload.available_from)
    if payload.available_to is not None:
        quiz.available_to = _to_naive(payload.available_to)
    if payload.questions is not None:
        quiz.questions_json = payload.questions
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
    return {
        "quiz_id": quiz.id,
        "title": quiz.title,
        "attempts": [
            {
                "id": a.id,
                "student_id": a.student_id,
                "score": a.score,
                "total": a.total,
                "submitted_at": _iso(a.submitted_at),
            }
            for a in attempts
        ],
    }


@router.get("/attendance")
def get_attendance(
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    course_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    if not course_ids:
        return []
    sessions = db.scalars(
        select(AttendanceSession)
        .where(AttendanceSession.course_id.in_(course_ids))
        .order_by(AttendanceSession.date.desc())
    ).all()
    return [
        {
            "id": s.id,
            "course_id": s.course_id,
            "lecture_id": s.lecture_id,
            "date": _iso(s.date),
            "method": s.method,
        }
        for s in sessions
    ]


@router.post("/attendance", status_code=201)
def record_attendance(
    payload: RecordAttendanceRequest,
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> dict:
    course = _require_owned_course(db, user.id, payload.course_id)
    if payload.method not in {"manual", "dynamic_qr"}:
        raise api_error(422, "Validation failed", {"method": "Must be manual or dynamic_qr."})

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


@router.get("/students")
def get_students(
    course_id: str | None = Query(default=None),
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    owned_ids = list(db.scalars(select(Course.id).where(Course.doctor_id == user.id)).all())
    if course_id is not None:
        if course_id not in owned_ids:
            raise api_error(403, "Forbidden: you do not own this course.")
        target_courses = [course_id]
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
    return [
        {
            "id": s.id,
            "full_name": s.full_name,
            "email": s.email,
            "university_id": s.university_id,
        }
        for s in students
    ]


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
    user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    msgs = db.scalars(
        select(Message).where(Message.sender_id == user.id).order_by(Message.created_at.desc())
    ).all()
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
    for rid in targets:
        db.add(
            Message(
                id=f"msg-{uuid.uuid4().hex[:12]}",
                sender_id=user.id,
                sender_type="doctor",
                sender_name=user.full_name,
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
    user: User = Depends(require_role("doctor")),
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


@router.patch("/inbox/{message_id}/read")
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
    ratings = db.scalars(
        select(Rating).where(
            ((Rating.target_type == "doctor") & (Rating.target_id == user.id))
            | (Rating.course_id.in_(course_ids) if course_ids else False)
        )
    ).all()
    avg_score = round(sum(r.score for r in ratings) / len(ratings), 2) if ratings else 0.0
    comments_list = [
        {"score": r.score, "comment": r.comment, "created_at": _iso(r.created_at)}
        for r in ratings
        if r.comment
    ]
    return {
        "overall_average": avg_score,
        "total_count": len(ratings),
        "courses": [],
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
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "university_id": user.university_id,
        "department": dept.name if dept else None,
    }
