"""Information Security lab tests: salted hashing, password policy, brute-force lockout, and audit logs."""
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.information_security import hash_password, validate_password_strength, verify_password
from app.information_security.audit_logger import LOG_FILE_PATH
from app.main import app
from app.models.models import LoginLog

client = TestClient(app)


def test_password_policy_enforces_strong_passwords() -> None:
    assert validate_password_strength("short")
    assert validate_password_strength("alllowercase1!")
    assert validate_password_strength("ALLUPPERCASE1!")
    assert validate_password_strength("NoDigitsHere!")
    assert validate_password_strength("NoSymbol1234")
    assert validate_password_strength("StrongPass1!") == []


def test_salted_hashing_never_stores_plaintext() -> None:
    h1 = hash_password("StrongPass1!")
    h2 = hash_password("StrongPass1!")
    assert h1 != "StrongPass1!"
    assert h1 != h2  # unique random salt per hash
    assert verify_password("StrongPass1!", h1)
    assert not verify_password("WrongPass1!", h1)


def test_brute_force_locks_after_3_attempts_and_logs_all() -> None:
    # 1st and 2nd wrong attempts -> 401
    r1 = client.post("/auth/login", json={"identifier": "student@aplus.edu", "password": "Wrong1!"})
    r2 = client.post("/auth/login", json={"identifier": "student@aplus.edu", "password": "Wrong2!"})
    assert r1.status_code == 401
    assert r2.status_code == 401

    # 3rd wrong attempt -> locks account and returns 429
    r3 = client.post("/auth/login", json={"identifier": "student@aplus.edu", "password": "Wrong3!"})
    assert r3.status_code == 429

    # 4th attempt even with correct password -> still locked (429)
    r4 = client.post("/auth/login", json={"identifier": "student@aplus.edu", "password": "Student123"})
    assert r4.status_code == 429

    with SessionLocal() as db:
        logs = db.query(LoginLog).filter(LoginLog.identifier == "student@aplus.edu").all()
        assert len(logs) >= 4
        assert all(not log.success for log in logs)
    assert LOG_FILE_PATH.is_file()


def test_change_password_rejects_weak_and_accepts_strong() -> None:
    token = create_access_token("usr-1", "student", "dept-1")
    headers = {"Authorization": f"Bearer {token}"}

    weak = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "Student123", "new_password": "weak"},
    )
    assert weak.status_code == 422

    strong = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "Student123", "new_password": "NewStrong1!"},
    )
    assert strong.status_code == 200

    login_ok = client.post(
        "/auth/login",
        json={"identifier": "student@aplus.edu", "password": "NewStrong1!"},
    )
    assert login_ok.status_code == 200
