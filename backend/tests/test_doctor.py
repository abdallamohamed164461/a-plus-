"""Backend Stage B3 Doctor domain MySQL integration tests."""
from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


def _doctor_headers(user_id: str = "usr-6", dept_id: str = "dept-1") -> dict[str, str]:
    token = create_access_token(user_id, "doctor", dept_id)
    return {"Authorization": f"Bearer {token}"}


def test_doctor_dashboard_courses_and_cross_doctor_isolation() -> None:
    h_doc1 = _doctor_headers("usr-6")
    h_doc3 = _doctor_headers("usr-12", "dept-2")

    dash = client.get("/doctor/dashboard/summary", headers=h_doc1)
    assert dash.status_code == 200
    assert dash.json()["courses_count"] >= 1

    courses = client.get("/doctor/courses", headers=h_doc1).json()
    assert len(courses) >= 1
    owned_course_id = courses[0]["id"]

    # Another doctor cannot view or create assignments in doc1's course
    assert client.get(f"/doctor/courses/{owned_course_id}", headers=h_doc3).status_code == 403
    assert (
        client.post(
            "/doctor/assignments",
            headers=h_doc3,
            json={
                "course_id": owned_course_id,
                "title": "Illegal",
                "description": "Nope",
                "due_date": "2026-12-01T12:00:00Z",
                "max_grade": 20,
            },
        ).status_code
        == 403
    )


def test_doctor_grading_validation_and_ai_score_visibility() -> None:
    h_doc1 = _doctor_headers("usr-6")
    assignments = client.get("/doctor/assignments", headers=h_doc1).json()
    with_subs = next(a for a in assignments if a["submissions"])
    sub = with_subs["submissions"][0]
    assert "ai_score_out_of_10" in sub

    bad = client.post(
        f"/doctor/submissions/{sub['id']}/grade",
        headers=h_doc1,
        json={"doctor_final_grade": with_subs["max_grade"] + 10},
    )
    assert bad.status_code == 422

    ok = client.post(
        f"/doctor/submissions/{sub['id']}/grade",
        headers=h_doc1,
        json={"doctor_final_grade": with_subs["max_grade"] - 1, "doctor_feedback": "Well done"},
    )
    assert ok.status_code == 200
    assert ok.json()["doctor_final_grade"] == with_subs["max_grade"] - 1


def test_doctor_ratings_never_expose_student_identity() -> None:
    h_doc1 = _doctor_headers("usr-6")
    res = client.get("/doctor/ratings", headers=h_doc1)
    assert res.status_code == 200
    body = res.json()
    assert "average_score" in body
    for c in body["comments"]:
        assert "student_id" not in c
