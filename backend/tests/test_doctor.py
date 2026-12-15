"""Backend Stage B3 Doctor domain MySQL integration tests."""
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.models import Message
from sqlalchemy import select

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


def test_doctor_message_uses_english_title_in_student_inbox() -> None:
    response = client.post(
        "/doctor/messages",
        headers=_doctor_headers(),
        json={
            "course_id": "crs-a",
            "recipient_ids": ["usr-1"],
            "type": "notice",
            "subject": "Instructor name check",
            "body": "Please review the lecture notes.",
        },
    )
    assert response.status_code == 201
    assert response.json()["sent_count"] == 1

    student_token = create_access_token("usr-1", "student", "dept-1")
    inbox = client.get(
        "/student/inbox",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert inbox.status_code == 200
    message = next(item for item in inbox.json() if item["subject"] == "Instructor name check")
    assert message["sender_name"] == "Dr. Ahmed Mansour"

    with SessionLocal() as db:
        stored_message = db.scalar(
            select(Message).where(Message.subject == "Instructor name check")
        )
        assert stored_message is not None
        stored_message.sender_name = "Old Display Name"
        db.commit()

    refreshed_inbox = client.get(
        "/student/inbox",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    refreshed_message = next(
        item for item in refreshed_inbox.json() if item["subject"] == "Instructor name check"
    )
    assert refreshed_message["sender_name"] == "Dr. Ahmed Mansour"


def test_ai_doctor_ratings_include_lecture_counts() -> None:
    response = client.get(
        "/doctor/ratings",
        headers=_doctor_headers("usr-doc-2", "dept-ai"),
    )
    assert response.status_code == 200
    body = response.json()
    ai_lecture_rows = [
        row
        for row in body["lecture_ratings"]
        if row["course_code"] in {"AI201", "AI202"}
    ]
    assert ai_lecture_rows
    assert all(row["lecture_count"] > 0 for row in ai_lecture_rows)
    assert all(
        row["lecture_average"] is not None
        and 3 <= row["lecture_average"] <= 5
        for row in ai_lecture_rows
    )
    lecture_breakdown = next(
        item for item in body["breakdown"] if item["metric"] == "Lecture Quality"
    )
    assert lecture_breakdown["score"] is not None
    assert 3 <= lecture_breakdown["score"] <= 5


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
        json={"final_grade": with_subs["max_grade"] - 1, "doctor_feedback": "Well done"},
    )
    assert ok.status_code == 200
    assert ok.json()["doctor_final_grade"] == with_subs["max_grade"] - 1


def test_doctor_can_create_sections_only_for_owned_courses() -> None:
    headers = _doctor_headers("usr-6")
    created = client.post(
        "/doctor/sections",
        headers=headers,
        json={
            "course_id": "crs-a",
            "number": 4,
            "title": "Section 4",
            "date": "2026-10-28",
            "material_url": "https://materials.example/section-4.pdf",
        },
    )
    assert created.status_code == 201
    assert created.json()["number"] == 4
    assert created.json()["material_url"] == "https://materials.example/section-4.pdf"

    updated = client.patch(
        f"/doctor/sections/{created.json()['id']}",
        headers=headers,
        json={
            "number": 5,
            "title": "Section 5",
            "date": "2026-10-29",
            "material_url": "https://materials.example/section-5.pdf",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["number"] == 5
    assert updated.json()["title"] == "Section 5"
    assert updated.json()["date"] == "2026-10-29"
    assert updated.json()["material_url"] == "https://materials.example/section-5.pdf"

    duplicate_update = client.patch(
        f"/doctor/sections/{created.json()['id']}",
        headers=headers,
        json={"number": 1},
    )
    assert duplicate_update.status_code == 422
    foreign_update = client.patch(
        f"/doctor/sections/{created.json()['id']}",
        headers=_doctor_headers("usr-12", "dept-2"),
        json={"title": "Unauthorized"},
    )
    assert foreign_update.status_code == 403

    duplicate = client.post(
        "/doctor/sections",
        headers=headers,
        json={"course_id": "crs-a", "number": 4, "title": "Section 4", "date": "2026-10-28"},
    )
    assert duplicate.status_code == 422

    foreign_course = client.post(
        "/doctor/sections",
        headers=headers,
        json={"course_id": "crs-c", "number": 1, "title": "Foreign section", "date": "2026-10-28"},
    )
    assert foreign_course.status_code == 403


def test_doctor_can_edit_published_quiz_and_assignment() -> None:
    headers = _doctor_headers("usr-6")
    current_time = datetime.now(timezone.utc)
    quiz = client.post(
        "/doctor/quizzes",
        headers=headers,
        json={
            "course_id": "crs-a",
            "title": "Editable quiz",
            "duration_minutes": 15,
            "available_from": (current_time - timedelta(minutes=1)).isoformat(),
            "available_to": (current_time + timedelta(hours=1)).isoformat(),
            "questions": [
                {
                    "id": "q1",
                    "text": "Original question",
                    "options": ["A", "B"],
                    "correct_index": 1,
                    "points": 2,
                }
            ],
        },
    )
    assert quiz.status_code == 201
    quiz_id = quiz.json()["id"]

    updated_quiz = client.patch(
        f"/doctor/quizzes/{quiz_id}",
        headers=headers,
        json={
            "title": "Updated quiz",
            "duration_minutes": 30,
            "available_to": (current_time + timedelta(days=30)).isoformat(),
            "questions": [
                {
                    "id": "q1",
                    "text": "Updated question",
                    "options": ["A", "B"],
                    "correct_index": 0,
                    "points": 3,
                }
            ],
        },
    )
    assert updated_quiz.status_code == 200
    visible_quiz = next(
        item
        for item in client.get("/doctor/quizzes", headers=headers).json()
        if item["id"] == quiz_id
    )
    assert visible_quiz["title"] == "Updated quiz"
    assert visible_quiz["duration_minutes"] == 30
    assert visible_quiz["questions"][0]["text"] == "Updated question"
    assert visible_quiz["questions"][0]["points"] == 3

    assignment = client.post(
        "/doctor/assignments",
        headers=headers,
        json={
            "course_id": "crs-a",
            "title": "Editable assignment",
            "description": "Original description",
            "due_date": (current_time + timedelta(days=1)).isoformat(),
            "max_grade": 20,
        },
    )
    assert assignment.status_code == 201
    assignment_id = assignment.json()["id"]
    updated_assignment = client.patch(
        f"/doctor/assignments/{assignment_id}",
        headers=headers,
        json={
            "title": "Updated assignment",
            "description": "Updated description",
            "reference_solution": "Updated answer",
            "due_date": (current_time + timedelta(days=30)).isoformat(),
            "max_grade": 50,
        },
    )
    assert updated_assignment.status_code == 200
    visible_assignment = next(
        item
        for item in client.get("/doctor/assignments", headers=headers).json()
        if item["id"] == assignment_id
    )
    assert visible_assignment["title"] == "Updated assignment"
    assert visible_assignment["description"] == "Updated description"
    assert visible_assignment["reference_solution"] == "Updated answer"
    assert visible_assignment["max_grade"] == 50

    course = client.get("/doctor/courses/crs-a", headers=headers)
    assert [section["number"] for section in course.json()["sections"]] == [1, 2, 3, 5]

    student_headers = {
        "Authorization": f"Bearer {create_access_token('usr-1', 'student', 'dept-1')}"
    }
    student_course = client.get("/student/courses/crs-a", headers=student_headers)
    assert [section["number"] for section in student_course.json()["sections"]] == [1, 2, 3, 5]
    assert student_course.json()["sections"][3]["title"] == "Section 5"
    assert student_course.json()["sections"][3]["date"] == "2026-10-29"
    assert student_course.json()["sections"][3]["material_url"] == "https://materials.example/section-5.pdf"


def test_doctor_ratings_never_expose_student_identity() -> None:
    h_doc1 = _doctor_headers("usr-6")
    res = client.get("/doctor/ratings", headers=h_doc1)
    assert res.status_code == 200
    body = res.json()
    assert "average_score" in body
    assert any(row["section_id"] == "sec-a1" for row in body["section_ratings"])
    for c in body["comments"]:
        assert "student_id" not in c
