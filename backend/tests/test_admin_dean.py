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


def test_admin_doctors_support_search_course_and_status_filters() -> None:
    h = _admin_headers("usr-8", "dept-1")

    doctors = client.get("/admin/doctors", headers=h, params={"search": "doctor"}).json()
    assert all(
        "doctor" in (doctor["full_name"] or "").lower()
        or "doctor" in (doctor["email"] or "").lower()
        or "doctor" in (doctor["university_id"] or "").lower()
        for doctor in doctors
    )
    assert client.get("/admin/doctors", headers=h, params={"status": "active"}).status_code == 200
    assert client.get("/admin/doctors", headers=h, params={"status": "disabled"}).status_code == 200


def test_admin_attendance_and_points_include_filters_and_warnings() -> None:
    h = _admin_headers("usr-8", "dept-1")

    attendance = client.get("/admin/attendance", headers=h).json()
    assert all("at_risk_count" in course and "warning_count" in course for course in attendance)

    points = client.get("/admin/points", headers=h, params={"level": "3"}).json()
    assert all(student["level"] == "3" for student in points)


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


def test_dean_department_detail_uses_real_students_and_submission_opportunities() -> None:
    headers = _dean_headers()
    detail = client.get("/dean/departments/dept-1", headers=headers)
    assert detail.status_code == 200
    data = detail.json()
    assert data["top_students"]
    assert data["top_students"][0]["full_name"]
    assert all(row["student_name"] for row in data["at_risk_students"])

    analytics = client.get("/dean/analytics", headers=headers).json()
    assert analytics["submission_rate"] is None or 0 <= analytics["submission_rate"] <= 100
    assert all(
        row["submission_rate"] is None or 0 <= row["submission_rate"] <= 100
        for row in analytics["departments"]
    )
    reports = client.get("/dean/reports", headers=headers).json()
    assert all(
        row["submission_rate"] is None or 0 <= row["submission_rate"] <= 100
        for row in reports["submissions_and_grades"]
    )


def test_dean_analytics_filters_leaderboard_by_academic_level_and_period() -> None:
    headers = _dean_headers()
    for period in ("last_week", "last_30_days", "all_time"):
        response = client.get(
            "/dean/analytics",
            headers=headers,
            params={"period": period, "level": "2"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["period"] == period
        assert data["level"] == "2"
        assert all(
            department["top_students"][0]["period"] == period
            and all(isinstance(student["points"], int) for student in department["top_students"][0]["ranking"])
            for department in data["departments"]
        )

    unavailable = client.get(
        "/dean/analytics",
        headers=headers,
        params={"period": "all_time", "level": "not-a-level"},
    )
    assert unavailable.status_code == 422


def test_dean_settings_are_shared_with_student_points_policy() -> None:
    headers = _dean_headers()
    update = client.patch(
        "/dean/settings",
        headers=headers,
        json={
            "points_submission_on_time": 23,
            "points_quiz_completion": 12,
            "points_attendance_present": 4,
        },
    )
    assert update.status_code == 200

    student_headers = {
        "Authorization": f"Bearer {create_access_token('usr-1', 'student', 'dept-1')}"
    }
    points = client.get("/student/points", headers=student_headers)
    assert points.status_code == 200
    assert points.json()["award_rules"] == {
        "submission": 23,
        "quiz": 12,
        "attendance": 4,
    }


def test_department_admin_can_assign_an_active_cross_department_doctor() -> None:
    headers = _admin_headers("usr-8", "dept-1")
    response = client.post(
        "/admin/courses",
        headers=headers,
        json={
            "code": "CS499X",
            "title": "Visiting Instructor Course",
            "doctor_id": "usr-12",
            "credit_hours": 3,
        },
    )
    assert response.status_code == 201
    course_id = response.json()["id"]

    course = next(
        item
        for item in client.get("/admin/courses", headers=headers).json()
        if item["id"] == course_id
    )
    assert course["doctor_id"] == "usr-12"

    assigned_doctor = client.get(
        "/admin/doctors",
        headers=headers,
        params={"course_id": course_id},
    )
    assert assigned_doctor.status_code == 200
    assert [doctor["id"] for doctor in assigned_doctor.json()] == ["usr-12"]
    assert assigned_doctor.json()[0]["is_external"] is True
