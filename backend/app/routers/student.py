"""Student domain FastAPI router matching docs/api-contract.md."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
import uuid
import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import now
from app.core.errors import api_error
from app.core.names import doctor_display_name
from app.core.quiz_utils import normalize_quiz_questions, quiz_total_points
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
    Todo,
    User,
)

router = APIRouter(prefix="/student", tags=["student"])


class SubmitAssignmentRequest(BaseModel):
    content: str = Field(..., min_length=1)


class AttemptQuizRequest(BaseModel):
    answers: list[int] = Field(default_factory=list)


class CreateTodoRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    course_code: str | None = Field(default=None, max_length=20)
    due_date: date | None = None
    priority: str = Field(default="medium")


class UpdateTodoRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    course_code: str | None = Field(default=None, max_length=20)
    due_date: date | None = None
    priority: str | None = None
    completed: bool | None = None


class CreateRatingRequest(BaseModel):
    target_type: str
    target_id: str
    course_id: str | None = None
    lecture_id: str | None = None
    section_id: str | None = None
    score: int
    comment: str | None = None


def _utc_naive() -> datetime:
    current = now()
    if current.tzinfo is not None:
        return current.astimezone(timezone.utc).replace(tzinfo=None)
    return current


def _iso(dt: datetime | date | None) -> str | None:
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


def _enrolled_course_ids(db: Session, student_id: str) -> list[str]:
    return list(
        db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == student_id)).all()
    )


def _require_enrolled(db: Session, student_id: str, course_id: str) -> None:
    enrolled = db.scalar(
        select(Enrollment.id).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course_id,
        )
    )
    if enrolled is None:
        raise api_error(403, "Forbidden: not enrolled in this course.")


@router.get("/dashboard/summary")
def get_dashboard_summary(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    course_ids = _enrolled_course_ids(db, user.id)
    month_key = _utc_naive().strftime("%Y-%m")

    points_total = (
        db.scalar(
            select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                PointsLedger.student_id == user.id,
                PointsLedger.month == month_key,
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

    pending_todos = (
        db.scalar(
            select(func.count(Todo.id)).where(
                Todo.student_id == user.id,
                Todo.completed.is_(False),
            )
        )
        or 0
    )

    total_records = 0
    present_records = 0
    if course_ids:
        records = db.scalars(
            select(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(
                AttendanceRecord.student_id == user.id,
                AttendanceSession.course_id.in_(course_ids),
            )
        ).all()
        total_records = len(records)
        present_records = sum(1 for r in records if r.status == "present")

    attendance_rate = round((present_records / total_records) * 100) if total_records else 100

    submitted_ids = set(
        db.scalars(select(Submission.assignment_id).where(Submission.student_id == user.id)).all()
    )
    pending_assignments = 0
    upcoming_quizzes = 0
    if course_ids:
        all_asgs = db.scalars(select(Assignment.id).where(Assignment.course_id.in_(course_ids))).all()
        pending_assignments = sum(1 for aid in all_asgs if aid not in submitted_ids)
        attempted_qids = set(
            db.scalars(select(QuizAttempt.quiz_id).where(QuizAttempt.student_id == user.id)).all()
        )
        all_quizzes = db.scalars(select(Quiz.id).where(Quiz.course_id.in_(course_ids))).all()
        upcoming_quizzes = sum(1 for qid in all_quizzes if qid not in attempted_qids)

    dept = db.get(Department, user.department_id) if user.department_id else None
    dept_students = db.scalars(
        select(User.id).where(User.role == "student", User.department_id == user.department_id)
    ).all()
    dept_scores = []
    for sid in dept_students:
        pts = (
            db.scalar(
                select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                    PointsLedger.student_id == sid,
                    PointsLedger.month == month_key,
                )
            )
            or 0
        )
        dept_scores.append((sid, int(pts)))
    dept_scores.sort(key=lambda x: -x[1])
    actual_rank = next((i + 1 for i, (sid, _) in enumerate(dept_scores) if sid == user.id), 1)

    return {
        "enrolled_courses": len(course_ids),
        "pending_assignments": pending_assignments,
        "upcoming_quizzes": upcoming_quizzes,
        "attendance_rate": attendance_rate,
        "points": int(points_total),
        "monthly_points": int(points_total),
        "rank": actual_rank,
        "department": dept.name if dept else "",
        "unread_messages": int(unread_count),
        "pending_todos": int(pending_todos),
    }


@router.get("/courses")
def get_courses(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    course_ids = _enrolled_course_ids(db, user.id)
    if not course_ids:
        return []

    courses = db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    doctors = {
        u.id: u.full_name
        for u in db.scalars(select(User).where(User.id.in_([c.doctor_id for c in courses]))).all()
    }
    items = []
    for c in courses:
        items.append(
            {
                "id": c.id,
                "code": c.code,
                "title": c.title,
                "doctor_id": c.doctor_id,
                "doctor_name": doctor_display_name(doctors[c.doctor_id]) if c.doctor_id in doctors else "",
                "credit_hours": c.credit_hours,
                "schedule": c.schedule,
                "room": c.room,
                "total_lectures": c.total_lectures,
            }
        )
    return items


@router.get("/courses/{course_id}")
def get_course_detail(
    course_id: str,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    course = db.get(Course, course_id)
    if course is None:
        raise api_error(404, "Course not found.")
    _require_enrolled(db, user.id, course_id)

    doctor = db.get(User, course.doctor_id)
    lectures = db.scalars(
        select(Lecture).where(Lecture.course_id == course_id).order_by(Lecture.number)
    ).all()
    sections = db.scalars(
        select(Section).where(Section.course_id == course_id).order_by(Section.number)
    ).all()
    market = db.scalar(
        select(CourseMarket).where(
            CourseMarket.course_id == course_id,
            CourseMarket.published.is_(True),
        )
    )

    return {
        "id": course.id,
        "code": course.code,
        "title": course.title,
        "doctor_id": course.doctor_id,
        "doctor_name": doctor_display_name(doctor.full_name) if doctor else "",
        "credit_hours": course.credit_hours,
        "schedule": course.schedule,
        "room": course.room,
        "total_lectures": course.total_lectures,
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
        } if market else None,
    }


@router.get("/assignments")
def get_assignments(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    course_ids = _enrolled_course_ids(db, user.id)
    if not course_ids:
        return []

    assignments = db.scalars(
        select(Assignment).where(Assignment.course_id.in_(course_ids)).order_by(Assignment.due_date)
    ).all()
    courses = {
        c.id: c
        for c in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    }
    submissions = {
        s.assignment_id: s
        for s in db.scalars(
            select(Submission).where(Submission.student_id == user.id)
        ).all()
    }

    current_time = _utc_naive()
    items = []
    for a in assignments:
        sub = submissions.get(a.id)
        course = courses.get(a.course_id)
        if sub is not None:
            status = "graded" if (sub.grade_released and sub.doctor_final_grade is not None) else "submitted"
        elif a.due_date < current_time:
            status = "missed"
        else:
            status = "pending"
        final_grade = sub.doctor_final_grade if (sub and sub.grade_released) else None
        items.append(
            {
                "id": a.id,
                "course_id": a.course_id,
                "course_code": course.code if course else "",
                "course_title": course.title if course else "",
                "title": a.title,
                "description": a.description,
                "due_date": _iso(a.due_date),
                "max_grade": a.max_grade,
                "status": status,
                "submitted": sub is not None,
                "grade_released": bool(sub.grade_released) if sub else False,
                "final_grade": final_grade,
                "doctor_final_grade": final_grade,
            }
        )
    return items


@router.get("/assignments/{assignment_id}")
def get_assignment_detail(
    assignment_id: str,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise api_error(404, "Assignment not found.")
    _require_enrolled(db, user.id, assignment.course_id)

    course = db.get(Course, assignment.course_id)
    sub = db.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment_id,
            Submission.student_id == user.id,
        )
    )

    current_time = _utc_naive()
    if sub is not None:
        status = "graded" if (sub.grade_released and sub.doctor_final_grade is not None) else "submitted"
    elif assignment.due_date < current_time:
        status = "missed"
    else:
        status = "pending"

    return {
        "id": assignment.id,
        "course_id": assignment.course_id,
        "course_code": course.code if course else "",
        "course_title": course.title if course else "",
        "title": assignment.title,
        "description": assignment.description,
        "due_date": _iso(assignment.due_date),
        "max_grade": assignment.max_grade,
        "status": status,
        "submitted_at": _iso(sub.submitted_at) if sub else None,
        "content": sub.content if sub else None,
        "is_late": sub.is_late if sub else None,
        "ai_feedback": sub.ai_feedback if sub else None,
        "grade_released": bool(sub.grade_released) if sub else False,
        "final_grade": sub.doctor_final_grade if (sub and sub.grade_released) else None,
        "doctor_feedback": sub.doctor_feedback if (sub and sub.grade_released) else None,
        "graded_at": _iso(sub.graded_at) if (sub and sub.grade_released) else None,
        "submission": (
            {
                "id": sub.id,
                "content": sub.content,
                "submitted_at": _iso(sub.submitted_at),
                "is_late": sub.is_late,
                "ai_feedback": sub.ai_feedback,
                "grade_released": bool(sub.grade_released),
                "doctor_final_grade": sub.doctor_final_grade if sub.grade_released else None,
                "doctor_feedback": sub.doctor_feedback if sub.grade_released else None,
                "graded_at": _iso(sub.graded_at) if sub.grade_released else None,
            }
            if sub
            else None
        ),
    }


@router.post("/assignments/{assignment_id}/submit", status_code=201)
def submit_assignment(
    assignment_id: str,
    payload: SubmitAssignmentRequest,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise api_error(404, "Assignment not found.")
    _require_enrolled(db, user.id, assignment.course_id)

    existing = db.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment_id,
            Submission.student_id == user.id,
        )
    )
    if existing is not None:
        raise api_error(409, "Assignment already submitted.")

    current_time = _utc_naive()
    is_late = current_time > assignment.due_date
    sub_id = f"sub-{uuid.uuid4().hex[:12]}"

    ai_feedback = "Submission received. Structure and clarity look solid; review edge cases."
    ai_score = Decimal("8.0")
    ai_criteria = None
    ai_rationale = None

    n8n_url = os.getenv("N8N_WEBHOOK_URL", "").strip()
    if n8n_url:
        headers = {}
        hdr_name = os.getenv("N8N_WEBHOOK_HEADER_NAME", "").strip()
        hdr_val = os.getenv("N8N_WEBHOOK_HEADER_VALUE", "").strip()
        if hdr_name and hdr_val:
            headers[hdr_name] = hdr_val
        try:
            resp = httpx.post(
                n8n_url,
                headers=headers,
                json={
                    "submission_id": sub_id,
                    "assignment": {
                        "title": assignment.title,
                        "description": assignment.description,
                    },
                    "reference_solution": assignment.reference_solution or "",
                    "criteria": assignment.grading_criteria or [],
                    "student_answer": payload.content.strip(),
                    "language": "auto",
                },
                timeout=120.0,
            )
            if resp.status_code == 200:
                ai_data = resp.json()
                student_part = ai_data.get("student") if isinstance(ai_data.get("student"), dict) else {}
                doctor_part = ai_data.get("doctor") if isinstance(ai_data.get("doctor"), dict) else {}
                ai_feedback = str(
                    student_part.get("feedback")
                    or ai_data.get("student_feedback")
                    or ai_feedback
                )
                suggested = doctor_part.get("suggested_score", ai_data.get("suggested_score"))
                if suggested is not None:
                    ai_score = Decimal(str(suggested))
                ai_criteria = doctor_part.get("criteria", ai_data.get("criteria"))
                ai_rationale = doctor_part.get("rationale", ai_data.get("doctor_rationale"))
        except Exception:
            pass

    sub = Submission(
        id=sub_id,
        assignment_id=assignment_id,
        student_id=user.id,
        content=payload.content.strip(),
        submitted_at=current_time,
        is_late=is_late,
        ai_score_out_of_10=ai_score,
        ai_feedback=ai_feedback,
        ai_confidence=Decimal("0.85"),
        ai_criteria=ai_criteria,
        ai_rationale=ai_rationale,
        grade_released=False,
    )
    db.add(sub)

    if not is_late:
        setting = _get_settings(db)
        if setting.points_submission_on_time > 0:
            db.add(
                PointsLedger(
                    id=f"pts-{uuid.uuid4().hex[:12]}",
                    student_id=user.id,
                    month=current_time.strftime("%Y-%m"),
                    source="submission",
                    points=setting.points_submission_on_time,
                    reference_id=sub.id,
                    description=f"On-time submission: {assignment.title}",
                    created_at=current_time,
                )
            )

    db.commit()
    return {
        "id": sub.id,
        "assignment_id": sub.assignment_id,
        "submitted_at": _iso(sub.submitted_at),
        "is_late": sub.is_late,
        "ai_feedback": sub.ai_feedback,
    }


@router.get("/quizzes")
def get_quizzes(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    course_ids = _enrolled_course_ids(db, user.id)
    if not course_ids:
        return []

    quizzes = db.scalars(select(Quiz).where(Quiz.course_id.in_(course_ids))).all()
    courses = {
        course.id: course
        for course in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    }
    attempts = {
        a.quiz_id: a
        for a in db.scalars(select(QuizAttempt).where(QuizAttempt.student_id == user.id)).all()
    }
    current_time = _utc_naive()
    items = []
    for q in quizzes:
        att = attempts.get(q.id)
        questions = normalize_quiz_questions(q.questions_json or [])
        if att is not None:
            status = "completed"
        elif current_time < q.available_from:
            status = "upcoming"
        elif current_time > q.available_to:
            status = "missed"
        else:
            status = "available"
        items.append(
            {
                "id": q.id,
                "course_id": q.course_id,
                "course_code": courses[q.course_id].code if q.course_id in courses else "",
                "title": q.title,
                "duration_minutes": q.duration_minutes,
                "available_from": _iso(q.available_from),
                "available_to": _iso(q.available_to),
                "status": status,
                "attempted": att is not None,
                "score": att.score if att else None,
                "total": att.total if att else quiz_total_points(questions),
                "total_score": att.total if att else quiz_total_points(questions),
                "questions_count": len(questions),
            }
        )
    return items


@router.get("/quizzes/{quiz_id}")
def get_quiz_detail(
    quiz_id: str,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise api_error(404, "Quiz not found.")
    _require_enrolled(db, user.id, quiz.course_id)

    questions = normalize_quiz_questions(quiz.questions_json or [])
    attempt = db.scalar(
        select(QuizAttempt).where(
            QuizAttempt.quiz_id == quiz_id,
            QuizAttempt.student_id == user.id,
        )
    )
    current_time = _utc_naive()
    if attempt is not None:
        status = "completed"
    elif current_time < quiz.available_from:
        status = "upcoming"
    elif current_time > quiz.available_to:
        status = "missed"
    else:
        status = "available"
    if attempt is not None:
        questions_out = questions
    elif status == "available":
        questions_out = [
            {key: value for key, value in question.items() if key != "correct_index"}
            for question in questions
        ]
    else:
        questions_out = []
    course = db.get(Course, quiz.course_id)
    return {
        "id": quiz.id,
        "course_id": quiz.course_id,
        "course_code": course.code if course else "",
        "title": quiz.title,
        "duration_minutes": quiz.duration_minutes,
        "available_from": _iso(quiz.available_from),
        "available_to": _iso(quiz.available_to),
        "status": status,
        "questions_count": len(questions),
        "total_score": attempt.total if attempt else quiz_total_points(questions),
        "score": attempt.score if attempt else None,
        "submitted_at": _iso(attempt.submitted_at) if attempt else None,
        "questions": questions_out,
        "attempt": (
            {
                "id": attempt.id,
                "score": attempt.score,
                "total": attempt.total,
                "answers": attempt.answers_json,
                "submitted_at": _iso(attempt.submitted_at),
            }
            if attempt
            else None
        ),
    }


@router.post("/quizzes/{quiz_id}/attempt", status_code=201)
def attempt_quiz(
    quiz_id: str,
    payload: AttemptQuizRequest,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise api_error(404, "Quiz not found.")
    _require_enrolled(db, user.id, quiz.course_id)

    existing = db.scalar(
        select(QuizAttempt).where(
            QuizAttempt.quiz_id == quiz_id,
            QuizAttempt.student_id == user.id,
        )
    )
    if existing is not None:
        raise api_error(409, "Quiz already attempted.")

    current_time = _utc_naive()
    if current_time < quiz.available_from or current_time > quiz.available_to:
        raise api_error(400, "This quiz is not currently available.")

    questions = normalize_quiz_questions(quiz.questions_json or [])
    if len(payload.answers) != len(questions):
        raise api_error(
            422,
            "Validation failed",
            {"answers": f"Expected {len(questions)} answers."},
        )
    score = 0
    answer_map = {}
    for index, question in enumerate(questions):
        answer = payload.answers[index]
        options = question.get("options") or []
        if answer < 0 or answer >= len(options):
            raise api_error(
                422,
                "Validation failed",
                {"answers": f"Answer {index + 1} is not a valid option."},
            )
        answer_map[question["id"]] = answer
        if answer == question.get("correct_index"):
            score += question["points"]

    current_time = _utc_naive()
    attempt = QuizAttempt(
        id=f"qat-{uuid.uuid4().hex[:12]}",
        quiz_id=quiz_id,
        student_id=user.id,
        answers_json=answer_map,
        score=score,
        total=quiz_total_points(questions),
        submitted_at=current_time,
    )
    db.add(attempt)

    setting = _get_settings(db)
    if setting.points_quiz_completion > 0:
        db.add(
            PointsLedger(
                id=f"pts-{uuid.uuid4().hex[:12]}",
                student_id=user.id,
                month=current_time.strftime("%Y-%m"),
                source="quiz",
                points=setting.points_quiz_completion,
                reference_id=attempt.id,
                description=f"Completed quiz: {quiz.title}",
                created_at=current_time,
            )
        )

    db.commit()
    return {
        "id": attempt.id,
        "quiz_id": attempt.quiz_id,
        "score": attempt.score,
        "total": attempt.total,
        "submitted_at": _iso(attempt.submitted_at),
    }


@router.get("/attendance")
def get_attendance(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    course_ids = _enrolled_course_ids(db, user.id)
    threshold = _get_settings(db).absence_warning_threshold
    if not course_ids:
        return {
            "overall_percentage": 100,
            "total_lectures": 0,
            "attended_lectures": 0,
            "absence_count": 0,
            "grade_penalty_risk": False,
            "warning_threshold": threshold,
            "courses": [],
            "history": [],
        }

    courses = db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    result = []
    history = []
    total_lectures = 0
    total_attended = 0
    total_absences = 0

    for c in courses:
        rows = db.execute(
            select(AttendanceRecord, AttendanceSession)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .where(
                AttendanceRecord.student_id == user.id,
                AttendanceSession.course_id == c.id,
            )
            .order_by(AttendanceSession.date.desc())
        ).all()
        present = sum(1 for rec, _ in rows if rec.status == "present")
        absent = sum(1 for rec, _ in rows if rec.status == "absent")
        total = len(rows)
        pct = round((present / total) * 100) if total else 100
        penalty_status = "penalty" if absent > threshold else ("warning" if absent == threshold else "ok")
        total_lectures += total
        total_attended += present
        total_absences += absent
        result.append(
            {
                "course_id": c.id,
                "course_code": c.code,
                "course_title": c.title,
                "attended": present,
                "absences": absent,
                "total_sessions": total,
                "percentage": pct,
                "rate": pct,
                "penalty_status": penalty_status,
                "at_risk": absent >= threshold,
            }
        )
        for rec, sess in rows:
            lec = db.get(Lecture, sess.lecture_id) if sess.lecture_id else None
            history.append(
                {
                    "course_code": c.code,
                    "course_title": c.title,
                    "lecture_title": lec.title if lec else f"{c.code} Session",
                    "date": _iso(sess.date),
                    "status": rec.status,
                }
            )

    overall_pct = round((total_attended / total_lectures) * 100) if total_lectures else 100
    history.sort(key=lambda x: x["date"] or "", reverse=True)
    return {
        "overall_percentage": overall_pct,
        "total_lectures": total_lectures,
        "attended_lectures": total_attended,
        "absence_count": total_absences,
        "grade_penalty_risk": any(c["penalty_status"] in {"warning", "penalty"} for c in result),
        "warning_threshold": threshold,
        "courses": result,
        "history": history,
    }


@router.get("/todos")
def get_todos(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    todos = db.scalars(
        select(Todo).where(Todo.student_id == user.id).order_by(Todo.created_at.desc())
    ).all()
    return [
        {
            "id": t.id,
            "title": t.title,
            "course_code": t.course_code,
            "due_date": _iso(t.due_date),
            "priority": t.priority,
            "completed": t.completed,
            "created_at": _iso(t.created_at),
        }
        for t in todos
    ]


@router.post("/todos", status_code=201)
def create_todo(
    payload: CreateTodoRequest,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    if payload.priority not in {"high", "medium", "low"}:
        raise api_error(422, "Validation failed", {"priority": "Must be high, medium, or low."})
    current_time = _utc_naive()
    todo = Todo(
        id=f"todo-{uuid.uuid4().hex[:12]}",
        student_id=user.id,
        title=payload.title.strip(),
        course_code=payload.course_code,
        due_date=payload.due_date,
        priority=payload.priority,
        completed=False,
        created_at=current_time,
    )
    db.add(todo)
    db.commit()
    return {
        "id": todo.id,
        "title": todo.title,
        "course_code": todo.course_code,
        "due_date": _iso(todo.due_date),
        "priority": todo.priority,
        "completed": todo.completed,
        "created_at": _iso(todo.created_at),
    }


@router.patch("/todos/{todo_id}")
def update_todo(
    todo_id: str,
    payload: UpdateTodoRequest,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    todo = db.get(Todo, todo_id)
    if todo is None:
        raise api_error(404, "Todo not found.")
    if todo.student_id != user.id:
        raise api_error(403, "Forbidden: cannot modify another student's todo.")

    if payload.title is not None:
        todo.title = payload.title.strip()
    if payload.course_code is not None:
        todo.course_code = payload.course_code
    if payload.due_date is not None:
        todo.due_date = payload.due_date
    if payload.priority is not None:
        if payload.priority not in {"high", "medium", "low"}:
            raise api_error(422, "Validation failed", {"priority": "Must be high, medium, or low."})
        todo.priority = payload.priority
    if payload.completed is not None:
        todo.completed = payload.completed

    db.commit()
    return {
        "id": todo.id,
        "title": todo.title,
        "course_code": todo.course_code,
        "due_date": _iso(todo.due_date),
        "priority": todo.priority,
        "completed": todo.completed,
        "created_at": _iso(todo.created_at),
    }


@router.delete("/todos/{todo_id}")
def delete_todo(
    todo_id: str,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    todo = db.get(Todo, todo_id)
    if todo is None:
        raise api_error(404, "Todo not found.")
    if todo.student_id != user.id:
        raise api_error(403, "Forbidden: cannot delete another student's todo.")
    db.delete(todo)
    db.commit()
    return {"message": "Todo deleted."}


@router.get("/points")
def get_points(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    current_dt = _utc_naive()
    month_key = current_dt.strftime("%Y-%m")
    settings = _get_settings(db)
    entries = db.scalars(
        select(PointsLedger)
        .where(PointsLedger.student_id == user.id, PointsLedger.month == month_key)
        .order_by(PointsLedger.created_at.desc())
    ).all()
    total = sum(e.points for e in entries)

    dept = db.get(Department, user.department_id) if user.department_id else None
    dept_students = db.scalars(
        select(User).where(User.role == "student", User.department_id == user.department_id)
    ).all()
    totals = []
    for s in dept_students:
        pts = (
            db.scalar(
                select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
                    PointsLedger.student_id == s.id, PointsLedger.month == month_key
                )
            )
            or 0
        )
        totals.append({"id": s.id, "name": s.full_name, "points": int(pts)})
    totals.sort(key=lambda x: (-x["points"], x["name"]))
    rank = next((i + 1 for i, t in enumerate(totals) if t["id"] == user.id), 1)
    top3 = [
        {
            "rank": i + 1,
            "id": t["id"],
            "name": t["name"],
            "points": t["points"],
            "is_current_user": t["id"] == user.id,
        }
        for i, t in enumerate(totals[:3])
    ]

    source_map: dict[str, int] = {}
    for e in entries:
        source_map[e.source] = source_map.get(e.source, 0) + e.points
    breakdown = [{"source": k, "points": v} for k, v in source_map.items()]

    next_month_year = current_dt.year + (1 if current_dt.month == 12 else 0)
    next_month_num = 1 if current_dt.month == 12 else current_dt.month + 1
    reset_date = f"{next_month_year:04d}-{next_month_num:02d}-01"

    return {
        "current_points": total,
        "total_points": total,
        "department_rank": rank,
        "department_name": dept.name if dept else "",
        "current_month": month_key,
        "points_reset_date": reset_date,
        "award_rules": {
            "submission": settings.points_submission_on_time,
            "quiz": settings.points_quiz_completion,
            "attendance": settings.points_attendance_present,
        },
        "monthly_top_3": top3,
        "breakdown": breakdown,
        "ledger": [
            {
                "id": e.id,
                "source": e.source,
                "points": e.points,
                "description": e.description,
                "created_at": _iso(e.created_at),
            }
            for e in entries
        ],
    }


@router.get("/roadmaps")
def get_roadmaps(
    user: User = Depends(require_role("student")),
) -> list[dict]:
    return []


@router.get("/inbox/unread-count")
def get_unread_count(
    user: User = Depends(require_role("student")),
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
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.execute(
        select(Message, User.full_name)
        .outerjoin(User, Message.sender_id == User.id)
        .where(Message.recipient_id == user.id)
        .order_by(Message.created_at.desc())
    ).all()
    return [
        {
            "id": m.id,
            "sender_name": (
                doctor_display_name(account_name)
                if account_name and m.sender_type == "doctor"
                else account_name or m.sender_name
            ),
            "sender_type": m.sender_type,
            "course_id": m.course_id,
            "type": m.type,
            "subject": m.subject,
            "body": m.body,
            "is_read": m.is_read,
            "created_at": _iso(m.created_at),
        }
        for m, account_name in rows
    ]


@router.put("/inbox/{message_id}/read")
def mark_message_read(
    message_id: str,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    msg = db.get(Message, message_id)
    if msg is None:
        raise api_error(404, "Message not found.")
    if msg.recipient_id != user.id:
        raise api_error(403, "Forbidden: cannot read another student's message.")
    msg.is_read = True
    db.commit()
    return {"id": msg.id, "is_read": True}


@router.get("/profile")
def get_profile(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    dept = db.get(Department, user.department_id) if user.department_id else None
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "university_id": user.university_id,
        "academic_level": user.academic_level,
        "department": dept.name if dept else None,
    }


@router.get("/ratings")
def get_my_ratings(
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[dict]:
    ratings = db.scalars(
        select(Rating).where(Rating.student_id == user.id).order_by(Rating.created_at.desc())
    ).all()
    return [
        {
            "id": rating.id,
            "target_type": rating.target_type,
            "target_id": rating.target_id,
            "course_id": rating.course_id,
            "lecture_id": rating.lecture_id,
            "section_id": rating.section_id,
            "score": rating.score,
            "comment": rating.comment,
            "created_at": _iso(rating.created_at),
        }
        for rating in ratings
    ]


@router.post("/ratings", status_code=201)
def create_rating(
    payload: CreateRatingRequest,
    user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> dict:
    if payload.target_type not in {"lecture", "doctor", "section"}:
        raise api_error(422, "Validation failed", {"target_type": "Must be lecture, section, or doctor."})
    if payload.score < 1 or payload.score > 5:
        raise api_error(422, "Validation failed", {"score": "Must be between 1 and 5."})
    if payload.lecture_id:
        lecture = db.get(Lecture, payload.lecture_id)
        if lecture is None:
            raise api_error(404, "Lecture not found.")
        if payload.course_id and lecture.course_id != payload.course_id:
            raise api_error(422, "Validation failed", {"lecture_id": "Lecture does not belong to this course."})
        payload.course_id = lecture.course_id
    if payload.target_type == "lecture":
        lecture = db.get(Lecture, payload.target_id)
        if lecture is None:
            raise api_error(404, "Lecture not found.")
        if payload.course_id and lecture.course_id != payload.course_id:
            raise api_error(422, "Validation failed", {"course_id": "Course does not match the lecture."})
        payload.course_id = lecture.course_id
        payload.lecture_id = lecture.id
        payload.section_id = None
    elif payload.target_type == "section":
        section = db.get(Section, payload.target_id)
        if section is None:
            raise api_error(404, "Section not found.")
        if payload.course_id and section.course_id != payload.course_id:
            raise api_error(422, "Validation failed", {"course_id": "Course does not match the section."})
        payload.course_id = section.course_id
        payload.section_id = section.id
        payload.lecture_id = None
    else:
        doctor = db.get(User, payload.target_id)
        if doctor is None or doctor.role != "doctor":
            raise api_error(404, "Doctor not found.")
        doctor_course_ids = list(
            db.scalars(select(Course.id).where(Course.doctor_id == doctor.id)).all()
        )
        if payload.course_id:
            if payload.course_id not in doctor_course_ids:
                raise api_error(403, "Forbidden: doctor does not teach this course.")
        else:
            enrolled_course_ids = set(_enrolled_course_ids(db, user.id))
            matching_course_id = next(
                (course_id for course_id in doctor_course_ids if course_id in enrolled_course_ids),
                None,
            )
            if matching_course_id is None:
                raise api_error(403, "Forbidden: not enrolled in a course taught by this doctor.")
            payload.course_id = matching_course_id
        if payload.lecture_id:
            lecture = db.get(Lecture, payload.lecture_id)
            if lecture is None or lecture.course_id != payload.course_id:
                raise api_error(422, "Validation failed", {"lecture_id": "Lecture does not belong to this course."})
        payload.section_id = None

    if payload.course_id is None:
        raise api_error(422, "Validation failed", {"course_id": "A course is required for this rating."})
    _require_enrolled(db, user.id, payload.course_id)

    if payload.target_type == "lecture":
        existing = db.scalar(
            select(Rating).where(
                Rating.student_id == user.id,
                Rating.target_type == "lecture",
                Rating.target_id == payload.target_id,
                Rating.lecture_id == payload.lecture_id,
            )
        )
        if existing is not None:
            raise api_error(429, "You have already submitted a rating for this lecture.")
    elif payload.target_type == "section":
        existing = db.scalar(
            select(Rating).where(
                Rating.student_id == user.id,
                Rating.target_type == "section",
                Rating.section_id == payload.section_id,
            )
        )
        if existing is not None:
            raise api_error(429, "You have already submitted a rating for this section.")
    else:
        cooldown_days = _get_settings(db).rating_cooldown_days
        cooldown_start = _utc_naive() - timedelta(days=cooldown_days)
        existing = db.scalar(
            select(Rating).where(
                Rating.student_id == user.id,
                Rating.target_type == "doctor",
                Rating.target_id == payload.target_id,
                Rating.course_id == payload.course_id,
                Rating.lecture_id.is_(None),
                Rating.section_id.is_(None),
                Rating.created_at >= cooldown_start,
            )
        )
        if existing is not None:
            raise api_error(
                429,
                f"You can rate this doctor again after {cooldown_days} days.",
            )

    rating = Rating(
        id=f"rat-{uuid.uuid4().hex[:12]}",
        student_id=user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        course_id=payload.course_id,
        lecture_id=payload.lecture_id,
        section_id=payload.section_id,
        score=payload.score,
        comment=payload.comment,
        created_at=_utc_naive(),
    )
    db.add(rating)
    db.commit()
    return {"id": rating.id, "score": rating.score, "created_at": _iso(rating.created_at)}
