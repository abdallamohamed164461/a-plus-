"""Shared quiz question normalization and score totals."""
from typing import Any


def normalize_quiz_questions(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensures every quiz question has a stable ID and a default point value."""
    normalized = []
    for index, question in enumerate(questions):
        item = dict(question)
        item["id"] = str(item.get("id") or f"question-{index + 1}")
        item["points"] = int(item.get("points", 1))
        normalized.append(item)
    return normalized


def quiz_total_points(questions: list[dict[str, Any]]) -> int:
    return sum(int(question.get("points", 1)) for question in questions)
