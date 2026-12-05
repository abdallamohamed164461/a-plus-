"""Backend Stage B4 Department Admin & Dean MySQL integration tests."""
from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


def _admin_headers(user_id: str = "usr-8", dept_id: str = "dept-1") -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, 'department_admin', dept_id)}"}


def _dean_headers(user_id: str = "usr-9") -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, 'super_admin', None)}"}


def test_admin_department_scope_and_duplicate_email_409() -> None:
    h1 = _admin_headers("usr-8", "dept-1")
    h2 = _admin_headers("usr-11", "dept-2")

    s1 = client.get("/admin/students", headers=h1)
    assert s1.status_code == 200
    assert len(s1.json()) >= 1

    # Admin of dept-2 cannot deactivate a student in dept-1
    dept1_student_id = s1.json()[0]["id"]
    assert client.post(f"/admin/students/{dept1_student_id}/deactivate", headers=h2).status_code == 403

    # Duplicate email returns 409
    dup = client.post(
        "/admin/students",
        headers=h1,
        json={"full_name": "Dup", "email": "student@aplus.edu"},
    )
    assert dup.status_code == 409


def test_admin_student_search_matches_name_email_and_university_id() -> None:
    h = _admin_headers("usr-8", "dept-1")

    students = client.get("/admin/students", headers=h, params={"search": "student"}).json()
    assert all(
        "student" in (student["full_name"] or "").lower()
        or "student" in (student["email"] or "").lower()
        or "student" in (student["university_id"] or "").lower()
        for student in students
    )


def test_dean_create_department_settings_and_privacy() -> None:
    h_dean = _dean_headers()

    created = client.post(
        "/dean/departments",
        headers=h_dean,
        json={
            "name": "Artificial Intelligence",
            "code": "AI",
            "admin_full_name": "Nadia Kamal",
            "admin_email": "ai_admin@aplus.edu",
        },
    )
    assert created.status_code == 201
    assert "temporary_password" in created.json()["admin"]

    # Settings validation 422 and valid update
    assert client.patch("/dean/settings", headers=h_dean, json={"absence_warning_threshold": 99}).status_code == 422
    ok_settings = client.patch("/dean/settings", headers=h_dean, json={"absence_warning_threshold": 3})
    assert ok_settings.status_code == 200
    assert ok_settings.json()["absence_warning_threshold"] == 3

    # Analytics & reports never expose student identities or AI scores
    analytics = client.get("/dean/analytics", headers=h_dean).json()
    assert "departments" in analytics
    reports = client.get("/dean/reports", headers=h_dean).json()
    assert "attendance" in reports
    for r in reports["ratings"]:
        assert "student_id" not in r
