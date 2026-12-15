"""Backend Stage B2 Student domain MySQL integration tests."""
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


def _student_headers(user_id: str = "usr-1", dept_id: str = "dept-1") -> dict[str, str]:
    token = create_access_token(user_id, "student", dept_id)
    return {"Authorization": f"Bearer {token}"}


def test_student_dashboard_courses_and_profile() -> None:
    headers = _student_headers("usr-1")
    dash = client.get("/student/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["enrolled_courses"] >= 1

    courses = client.get("/student/courses", headers=headers)
    assert courses.status_code == 200
    items = courses.json()
    assert len(items) >= 1
    assert all(course["doctor_name"].startswith("Dr. ") for course in items)

    detail = client.get(f"/student/courses/{items[0]['id']}", headers=headers)
    assert detail.status_code == 200
    assert "lectures" in detail.json()
    assert detail.json()["doctor_name"].startswith("Dr. ")

    profile = client.get("/student/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["role"] == "student"


def test_student_assignment_submit_once_and_no_ai_score_leak() -> None:
    headers = _student_headers("usr-1")
    doctor_headers = {
        "Authorization": f"Bearer {create_access_token('usr-6', 'doctor', 'dept-1')}"
    }
    current_time = datetime.now(timezone.utc)
    created = client.post(
        "/doctor/assignments",
        headers=doctor_headers,
        json={
            "course_id": "crs-a",
            "title": "Points-enabled assignment",
            "description": "Submit this before its deadline.",
            "due_date": (current_time + timedelta(days=1)).isoformat(),
            "max_grade": 20,
        },
    )
    assert created.status_code == 201
    assignment_id = created.json()["id"]
    points_before = client.get("/student/points", headers=headers).json()

    res1 = client.post(
        f"/student/assignments/{assignment_id}/submit",
        headers=headers,
        json={"content": "My solution"},
    )
    assert res1.status_code == 201
    body1 = res1.json()
    assert "ai_feedback" in body1
    assert "ai_score_out_of_10" not in body1
    assert "ai_confidence" not in body1
    points_after = client.get("/student/points", headers=headers).json()
    assert points_after["current_points"] == (
        points_before["current_points"] + points_before["award_rules"]["submission"]
    )

    res2 = client.post(
        f"/student/assignments/{assignment_id}/submit",
        headers=headers,
        json={"content": "Duplicate"},
    )
    assert res2.status_code == 409

    detail = client.get(f"/student/assignments/{assignment_id}", headers=headers).json()
    assert "ai_score_out_of_10" not in (detail.get("submission") or {})


def test_student_quiz_attempt_once() -> None:
    student_headers = _student_headers("usr-1")
    doctor_headers = {
        "Authorization": f"Bearer {create_access_token('usr-6', 'doctor', 'dept-1')}"
    }
    current_time = datetime.now(timezone.utc)
    created = client.post(
        "/doctor/quizzes",
        headers=doctor_headers,
        json={
            "course_id": "crs-a",
            "title": "Array answers quiz",
            "duration_minutes": 20,
            "available_from": (current_time - timedelta(minutes=1)).isoformat(),
            "available_to": (current_time + timedelta(hours=1)).isoformat(),
            "questions": [
                {
                    "id": "question-one",
                    "text": "Which option is correct?",
                    "options": ["A", "B", "C", "D"],
                    "correct_index": 1,
                    "points": 2,
                }
            ],
        },
    )
    assert created.status_code == 201
    quiz_id = created.json()["id"]
    points_before = client.get("/student/points", headers=student_headers).json()

    quizzes = client.get("/student/quizzes", headers=student_headers).json()
    created_quiz = next(quiz for quiz in quizzes if quiz["id"] == quiz_id)
    assert created_quiz["status"] == "available"
    assert created_quiz["course_code"] == "SE301"

    detail = client.get(f"/student/quizzes/{quiz_id}", headers=student_headers)
    assert detail.status_code == 200
    assert detail.json()["questions"][0]["id"] == "question-one"
    assert "correct_index" not in detail.json()["questions"][0]

    res1 = client.post(
        f"/student/quizzes/{quiz_id}/attempt",
        headers=student_headers,
        json={"answers": [1]},
    )
    assert res1.status_code == 201
    assert res1.json()["score"] == 2
    assert res1.json()["total"] == 2
    points_after = client.get("/student/points", headers=student_headers).json()
    assert points_after["current_points"] == (
        points_before["current_points"] + points_before["award_rules"]["quiz"]
    )

    res2 = client.post(
        f"/student/quizzes/{quiz_id}/attempt",
        headers=student_headers,
        json={"answers": [1]},
    )
    assert res2.status_code == 409

    completed = client.get(f"/student/quizzes/{quiz_id}", headers=student_headers)
    assert completed.json()["questions"][0]["correct_index"] == 1
    assert completed.json()["attempt"]["answers"] == {"question-one": 1}


def test_student_todos_crud_and_isolation() -> None:
    headers1 = _student_headers("usr-1")
    headers2 = _student_headers("usr-2")

    created = client.post(
        "/student/todos",
        headers=headers1,
        json={"title": "Review lectures", "priority": "high"},
    )
    assert created.status_code == 201
    todo_id = created.json()["id"]

    assert client.patch(f"/student/todos/{todo_id}", headers=headers2, json={"completed": True}).status_code == 403
    assert client.delete(f"/student/todos/{todo_id}", headers=headers2).status_code == 403

    updated = client.patch(f"/student/todos/{todo_id}", headers=headers1, json={"completed": True})
    assert updated.status_code == 200
    assert updated.json()["completed"] is True

    deleted = client.delete(f"/student/todos/{todo_id}", headers=headers1)
    assert deleted.status_code == 200


def test_student_inbox_and_rating_cooldown() -> None:
    headers = _student_headers("usr-2")
    unread = client.get("/student/inbox/unread-count", headers=headers)
    assert unread.status_code == 200

    inbox = client.get("/student/inbox", headers=headers)
    assert inbox.status_code == 200

    r1 = client.post(
        "/student/ratings",
        headers=headers,
        json={"target_type": "doctor", "target_id": "usr-6", "course_id": "crs-b", "score": 5, "comment": "Great"},
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/student/ratings",
        headers=headers,
        json={"target_type": "doctor", "target_id": "usr-6", "course_id": "crs-b", "score": 4},
    )
    assert r2.status_code == 429


def test_student_can_rate_an_enrolled_section_once() -> None:
    headers = _student_headers("usr-1")
    payload = {
        "target_type": "section",
        "target_id": "sec-a2",
        "course_id": "crs-a",
        "score": 4,
        "comment": "Helpful section session",
    }

    created = client.post("/student/ratings", headers=headers, json=payload)
    assert created.status_code == 201

    ratings = client.get("/student/ratings", headers=headers)
    assert ratings.status_code == 200
    saved_rating = next(rating for rating in ratings.json() if rating["target_id"] == "sec-a2")
    assert saved_rating["section_id"] == "sec-a2"
    assert saved_rating["target_type"] == "section"

    duplicate = client.post("/student/ratings", headers=headers, json=payload)
    assert duplicate.status_code == 429

    not_enrolled = client.post(
        "/student/ratings",
        headers=_student_headers("usr-13", "dept-2"),
        json=payload,
    )
    assert not_enrolled.status_code == 403
