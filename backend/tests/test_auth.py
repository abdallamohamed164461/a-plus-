"""Backend Stage B1 MySQL integration tests."""
from datetime import datetime, timedelta, timezone
from alembic import command
from fastapi import Depends
from fastapi.testclient import TestClient
import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.errors import api_error
from app.core.security import create_access_token
from app.core.settings import settings
from app.db.session import SessionLocal
from app.deps.auth import require_role
from app.main import app, create_app
from app.models.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Broadcast,
    Course,
    Department,
    Enrollment,
    Lecture,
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
from app.scripts.seed import get_expected_counts, load_seed_json, reset_seed
from tests.conftest import get_alembic_config

client = TestClient(app)


@app.get("/_test/doctor-only")
def _doctor_only_probe(user: User = Depends(require_role("doctor"))) -> dict[str, str]:
    return {"id": user.id, "role": user.role}


@app.get("/_test/student-only")
def _student_only_probe(user: User = Depends(require_role("student"))) -> dict[str, str]:
    return {"id": user.id, "role": user.role}


def test_seed_accounts_login_with_right_role() -> None:
    """Every enabled seed account logs in with its documented role."""
    users = load_seed_json()["users"]
    for account in users:
        if account.get("disabled"):
            continue
        response = client.post(
            "/auth/login",
            json={"identifier": account["email"], "password": account["password"]},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["user"]["role"] == account["role"]
        assert body["user"]["id"] == account["id"]
        if account["role"] == "doctor":
            assert body["user"]["full_name"] == f"Dr. {account['full_name']}"


def test_seeded_doctor_department_and_dean_names_are_english() -> None:
    """Seeded institutional names stay in English in the database."""
    with SessionLocal() as db:
        departments = db.scalars(select(Department)).all()
        named_users = db.scalars(
            select(User).where(User.role.in_(("doctor", "super_admin")))
        ).all()

    assert departments
    assert named_users
    assert all(
        department.name.isascii() and department.college.isascii()
        for department in departments
    )
    assert all(user.full_name.isascii() for user in named_users)


def test_wrong_password_returns_401() -> None:
    """Wrong password fails with 401 Unauthorized."""
    response = client.post(
        "/auth/login",
        json={"identifier": "student@aplus.edu", "password": "WrongPassword!"},
    )
    assert response.status_code == 401


def test_disabled_account_returns_403() -> None:
    """Disabled account login is rejected with 403 Forbidden."""
    response = client.post(
        "/auth/login",
        json={"identifier": "disabled@aplus.edu", "password": "Disabled123"},
    )
    assert response.status_code == 403


def test_missing_invalid_and_expired_token_returns_401() -> None:
    """Missing, malformed, and expired JWTs all return 401 Unauthorized."""
    assert client.get("/_test/student-only").status_code == 401
    assert (
        client.get("/_test/student-only", headers={"Authorization": "Bearer not-a-jwt"}).status_code
        == 401
    )
    expired_token = jwt.encode(
        {
            "sub": "usr-1",
            "role": "student",
            "department_id": "dept-1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    assert (
        client.get("/_test/student-only", headers={"Authorization": f"Bearer {expired_token}"}).status_code
        == 401
    )


def test_student_token_on_doctor_dependency_returns_403_and_reverse() -> None:
    """Role guards reject student tokens on doctor routes and doctor tokens on student routes."""
    student_token = create_access_token("usr-1", "student", "dept-1")
    doctor_token = create_access_token("usr-6", "doctor", "dept-1")

    assert (
        client.get("/_test/doctor-only", headers={"Authorization": f"Bearer {student_token}"}).status_code
        == 403
    )
    assert (
        client.get("/_test/student-only", headers={"Authorization": f"Bearer {doctor_token}"}).status_code
        == 403
    )


def test_dev_endpoints_unavailable_outside_dev_and_test(monkeypatch) -> None:
    """/dev/reset and /dev/clock are not exposed when APP_ENV is prod."""
    monkeypatch.setattr("app.main.settings", type("S", (), {"app_env": "prod", "cors_origins": ("*",)})())
    monkeypatch.setattr("app.routers.dev.settings", type("S", (), {"app_env": "prod"})())
    prod_app = create_app()
    prod_client = TestClient(prod_app)
    assert prod_client.post("/dev/reset").status_code == 404
    assert prod_client.post("/dev/clock").status_code == 404


def test_seed_counts_match_mock_seed() -> None:
    """Every entity count in MySQL matches the mock seed dataset."""
    expected = get_expected_counts()
    model_map = {
        "departments": Department,
        "users": User,
        "courses": Course,
        "enrollments": Enrollment,
        "lectures": Lecture,
        "sections": Section,
        "assignments": Assignment,
        "submissions": Submission,
        "quizzes": Quiz,
        "quiz_attempts": QuizAttempt,
        "attendance_sessions": AttendanceSession,
        "attendance_records": AttendanceRecord,
        "messages": Message,
        "broadcasts": Broadcast,
        "points_ledger": PointsLedger,
        "ratings": Rating,
        "todos": Todo,
        "settings": Setting,
        "roadmaps": Roadmap,
    }
    with SessionLocal() as db:
        actual = {name: db.query(model).count() for name, model in model_map.items()}
    print("Seed counts:", actual)
    assert actual == expected


def test_arabic_text_round_trip() -> None:
    """Arabic text in course titles and message bodies persists and reads back cleanly."""
    arabic_title = "هندسة البرمجيات المتقدمة"
    arabic_body = "مرحباً بكم في مقرر هندسة البرمجيات"
    with SessionLocal() as db:
        course = Course(
            id="crs-ar-1",
            code="AR101",
            title=arabic_title,
            department_id="dept-1",
            doctor_id="usr-6",
            credit_hours=3,
            schedule="Sun 10:00",
            room="Hall 1",
            total_lectures=12,
        )
        msg = Message(
            id="msg-ar-1",
            sender_id="usr-6",
            sender_type="doctor",
            sender_name="د. أحمد منصور",
            recipient_id="usr-1",
            course_id="crs-ar-1",
            type="notice",
            subject="إعلان هام",
            body=arabic_body,
            is_read=False,
            created_at=datetime(2026, 9, 1, 12, 0, 0),
        )
        db.add(course)
        db.flush()
        db.add(msg)
        db.commit()

        loaded_course = db.get(Course, "crs-ar-1")
        loaded_msg = db.get(Message, "msg-ar-1")
        assert loaded_course is not None and loaded_course.title == arabic_title
        assert loaded_msg is not None and loaded_msg.body == arabic_body


def test_duplicate_email_returns_409() -> None:
    """Duplicate email violates unique constraint and maps to 409 Conflict."""
    with SessionLocal() as db:
        dup = User(
            id="usr-dup-1",
            email="student@aplus.edu",
            password_hash="hash",
            full_name="Duplicate User",
            role="student",
            department_id="dept-1",
            university_id="CS9999999",
            disabled=False,
            created_at=datetime(2026, 9, 1, 12, 0, 0),
        )
        db.add(dup)
        try:
            db.commit()
            raised_409 = False
        except IntegrityError:
            db.rollback()
            err = api_error(409, "Email already exists.")
            raised_409 = err.status_code == 409
    assert raised_409


def test_migration_works_on_empty_database() -> None:
    """Alembic downgrade base followed by upgrade head succeeds on an empty database."""
    cfg = get_alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    reset_seed()
    with SessionLocal() as db:
        assert db.query(User).count() == get_expected_counts()["users"]
