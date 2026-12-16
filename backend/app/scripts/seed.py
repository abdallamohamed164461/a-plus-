"""Deterministic MySQL 8 seed loader using mock-compatible IDs and data."""
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
from typing import Any
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Broadcast,
    Course,
    Department,
    Enrollment,
    Lecture,
    LoginLog,
    Message,
    PointsLedger,
    Quiz,
    QuizAttempt,
    Rating,
    Roadmap,
    Section,
    Setting,
    Submission,
    Todo,
    User,
)

SEED_DATA_PATH = Path(__file__).resolve().with_name("seed_data.json")


def _parse_dt(value: str | None) -> datetime | None:
    """Parses an ISO-8601 timestamp into a naive UTC datetime for MySQL DATETIME(6)."""
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_date(value: str | None) -> date | None:
    """Parses a YYYY-MM-DD string into a date."""
    if not value:
        return None
    return date.fromisoformat(value[:10])


def load_seed_json() -> dict[str, Any]:
    """Reads the exported mock seed dataset."""
    return json.loads(SEED_DATA_PATH.read_text(encoding="utf-8"))


def get_expected_counts() -> dict[str, int]:
    """Returns expected entity counts from the mock seed dataset."""
    data = load_seed_json()
    return {
        "departments": len(data.get("departments", [])),
        "users": len(data.get("users", [])),
        "courses": len(data.get("courses", [])),
        "enrollments": len(data.get("enrollments", [])),
        "lectures": len(data.get("lectures", [])),
        "sections": len(data.get("sections", [])),
        "assignments": len(data.get("assignments", [])),
        "submissions": len(data.get("submissions", [])),
        "quizzes": len(data.get("quizzes", [])),
        "quiz_attempts": len(data.get("quiz_attempts", [])),
        "attendance_sessions": len(data.get("attendance_sessions", [])),
        "attendance_records": len(data.get("attendance_records", [])),
        "messages": len(data.get("messages", [])),
        "broadcasts": len(data.get("broadcasts", [])),
        "points_ledger": len(data.get("points_ledger", [])),
        "ratings": len(data.get("ratings", [])),
        "todos": len(data.get("todos", [])),
        "settings": 1 if data.get("settings") else 0,
        "roadmaps": len(data.get("roadmaps", [])),
    }


def _insert_seed_records(db: Session, data: dict[str, Any], *, merge: bool) -> None:
    """Inserts or merges all seed entities in dependency order."""
    op = db.merge if merge else db.add

    for item in data.get("departments", []):
        op(
            Department(
                id=item["id"],
                name=item["name"],
                code=item["code"],
                college=item["college"],
                created_at=_parse_dt(item.get("created_at")) or datetime(2026, 9, 1),
            )
        )
    db.flush()

    for item in data.get("users", []):
        op(
            User(
                id=item["id"],
                email=item["email"],
                password_hash=hash_password(item["password"]),
                full_name=item["full_name"],
                role=item["role"],
                department_id=item.get("department_id"),
                university_id=item.get("university_id"),
                academic_level=item.get("academic_level"),
                disabled=bool(item.get("disabled", False)),
                created_at=_parse_dt(item.get("created_at")) or datetime(2026, 9, 1),
            )
        )
    db.flush()

    for item in data.get("courses", []):
        op(
            Course(
                id=item["id"],
                code=item["code"],
                title=item["title"],
                department_id=item["department_id"],
                doctor_id=item["doctor_id"],
                credit_hours=int(item.get("credit_hours", 3)),
                schedule=item.get("schedule"),
                room=item.get("room"),
                total_lectures=int(item.get("total_lectures", 12)),
            )
        )
    db.flush()

    for item in data.get("enrollments", []):
        op(
            Enrollment(
                id=item["id"],
                student_id=item["student_id"],
                course_id=item["course_id"],
                enrolled_at=_parse_dt(item.get("enrolled_at")) or datetime(2026, 9, 1),
            )
        )

    for item in data.get("lectures", []):
        op(
            Lecture(
                id=item["id"],
                course_id=item["course_id"],
                number=int(item["number"]),
                title=item["title"],
                date=_parse_date(item["date"]),
                material_url=item.get("material_url"),
            )
        )
    db.flush()

    for item in data.get("sections", []):
        op(
            Section(
                id=item["id"],
                course_id=item["course_id"],
                number=int(item["number"]),
                title=item["title"],
                date=_parse_date(item.get("date")),
                material_url=item.get("material_url"),
            )
        )
    db.flush()

    for item in data.get("assignments", []):
        op(
            Assignment(
                id=item["id"],
                course_id=item["course_id"],
                title=item["title"],
                description=item["description"],
                due_date=_parse_dt(item["due_date"]),
                max_grade=int(item.get("max_grade", 20)),
                created_at=_parse_dt(item.get("created_at")) or datetime(2026, 9, 1),
            )
        )
    db.flush()

    for item in data.get("submissions", []):
        ai_score = item.get("ai_score_out_of_10")
        ai_conf = item.get("ai_confidence")
        op(
            Submission(
                id=item["id"],
                assignment_id=item["assignment_id"],
                student_id=item["student_id"],
                content=item["content"],
                submitted_at=_parse_dt(item["submitted_at"]),
                is_late=bool(item.get("is_late", False)),
                ai_score_out_of_10=Decimal(str(ai_score)) if ai_score is not None else None,
                ai_feedback=item.get("ai_feedback"),
                ai_confidence=Decimal(str(ai_conf)) if ai_conf is not None else None,
                doctor_final_grade=item.get("doctor_final_grade"),
                doctor_feedback=item.get("doctor_feedback"),
                graded_at=_parse_dt(item.get("graded_at")),
            )
        )

    for item in data.get("quizzes", []):
        op(
            Quiz(
                id=item["id"],
                course_id=item["course_id"],
                title=item["title"],
                duration_minutes=int(item["duration_minutes"]),
                available_from=_parse_dt(item["available_from"]),
                available_to=_parse_dt(item["available_to"]),
                questions_json=item.get("questions_json", item.get("questions", [])),
            )
        )
    db.flush()

    for item in data.get("quiz_attempts", []):
        op(
            QuizAttempt(
                id=item["id"],
                quiz_id=item["quiz_id"],
                student_id=item["student_id"],
                answers_json=item.get("answers_json", item.get("answers", {})),
                score=int(item["score"]),
                total=int(item["total"]),
                submitted_at=_parse_dt(item["submitted_at"]),
            )
        )

    for item in data.get("attendance_sessions", []):
        op(
            AttendanceSession(
                id=item["id"],
                course_id=item["course_id"],
                lecture_id=item.get("lecture_id"),
                date=_parse_date(item["date"]),
                method=item["method"],
            )
        )
    db.flush()

    for item in data.get("attendance_records", []):
        op(
            AttendanceRecord(
                id=item["id"],
                session_id=item["session_id"],
                student_id=item["student_id"],
                status=item["status"],
            )
        )

    for item in data.get("messages", []):
        op(
            Message(
                id=item["id"],
                sender_id=item.get("sender_id"),
                sender_type=item["sender_type"],
                sender_name=item["sender_name"],
                recipient_id=item["recipient_id"],
                course_id=item.get("course_id"),
                type=item["type"],
                subject=item["subject"],
                body=item["body"],
                is_read=bool(item.get("is_read", False)),
                created_at=_parse_dt(item["created_at"]),
            )
        )

    for item in data.get("broadcasts", []):
        op(
            Broadcast(
                id=item["id"],
                sender_id=item["sender_id"],
                scope=item["scope"],
                audience=item["audience"],
                department_id=item.get("department_id"),
                subject=item["subject"],
                body=item["body"],
                recipient_count=int(item.get("recipient_count", 0)),
                created_at=_parse_dt(item["created_at"]),
            )
        )

    for item in data.get("points_ledger", []):
        op(
            PointsLedger(
                id=item["id"],
                student_id=item["student_id"],
                month=item["month"],
                source=item["source"],
                points=int(item["points"]),
                reference_id=item.get("reference_id"),
                description=item["description"],
                created_at=_parse_dt(item["created_at"]),
            )
        )

    for item in data.get("ratings", []):
        op(
            Rating(
                id=item["id"],
                student_id=item["student_id"],
                target_type=item["target_type"],
                target_id=item["target_id"],
                course_id=item.get("course_id"),
                lecture_id=item.get("lecture_id"),
                section_id=item.get("section_id"),
                score=int(item["score"]),
                comment=item.get("comment"),
                created_at=_parse_dt(item["created_at"]),
            )
        )

    for item in data.get("todos", []):
        op(
            Todo(
                id=item["id"],
                student_id=item["student_id"],
                title=item["title"],
                course_code=item.get("course_code"),
                due_date=_parse_date(item.get("due_date")),
                priority=item["priority"],
                completed=bool(item.get("completed", False)),
                created_at=_parse_dt(item["created_at"]),
            )
        )

    settings_item = data.get("settings")
    if settings_item:
        op(
            Setting(
                id=settings_item["id"],
                absence_warning_threshold=int(settings_item["absence_warning_threshold"]),
                rating_cooldown_days=int(settings_item["rating_cooldown_days"]),
                points_submission_on_time=int(settings_item["points_submission_on_time"]),
                points_quiz_completion=int(settings_item["points_quiz_completion"]),
                points_attendance_present=int(settings_item["points_attendance_present"]),
                updated_at=_parse_dt(settings_item.get("updated_at")) or datetime(2026, 9, 1),
                updated_by=settings_item.get("updated_by"),
            )
        )

    for item in data.get("roadmaps", []):
        op(
            Roadmap(
                id=item["id"],
                student_id=item["student_id"],
                title=item["title"],
                steps_json=item["steps_json"],
                created_at=_parse_dt(item["created_at"]),
            )
        )


def seed_all() -> None:
    """Idempotently loads all mock seed records into the configured database."""
    data = load_seed_json()
    with SessionLocal() as db:
        _insert_seed_records(db, data, merge=True)
        db.commit()


def reset_seed() -> None:
    """Deletes all rows in reverse dependency order inside a transaction and reloads the seed."""
    data = load_seed_json()
    with SessionLocal() as db:
        for model in (
            LoginLog,
            Roadmap,
            Setting,
            Todo,
            Rating,
            PointsLedger,
            Broadcast,
            Message,
            AttendanceRecord,
            AttendanceSession,
            QuizAttempt,
            Quiz,
            Submission,
            Assignment,
            Section,
            Lecture,
            Enrollment,
            Course,
            User,
            Department,
        ):
            db.execute(delete(model))
        db.flush()
        _insert_seed_records(db, data, merge=False)
        db.commit()


if __name__ == "__main__":
    seed_all()
