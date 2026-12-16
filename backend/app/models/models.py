"""MySQL 8 SQLAlchemy 2 models for every documented A Plus entity."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

MYSQL_TABLE_ARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


class IdModel(Base):
    """Provides the string identifiers shared by mock-compatible entities."""
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True)


class Department(IdModel):
    """Academic department within the college."""
    __tablename__ = "departments"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    college: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class User(IdModel):
    """Authenticated account across all four roles."""
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_role", "role"),
        Index("ix_users_department_id", "department_id"),
        MYSQL_TABLE_ARGS,
    )

    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("student", "doctor", "department_admin", "super_admin", name="user_role", native_enum=False, length=30),
        nullable=False,
    )
    department_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    university_id: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    academic_level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Course(IdModel):
    """Department curriculum course."""
    __tablename__ = "courses"
    __table_args__ = (
        Index("ix_courses_department_id", "department_id"),
        Index("ix_courses_doctor_id", "doctor_id"),
        MYSQL_TABLE_ARGS,
    )

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    doctor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    credit_hours: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    schedule: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    room: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    total_lectures: Mapped[int] = mapped_column(Integer, default=12, nullable=False)


class CourseMarket(IdModel):
    """Doctor-authored market guidance and its publication agreement."""
    __tablename__ = "course_markets"
    __table_args__ = (
        UniqueConstraint("course_id", name="uq_course_markets_course"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    why_important: Mapped[str] = mapped_column(Text, nullable=False)
    department_importance: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_courses: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    projects: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    resources: Mapped[list[dict[str, str]]] = mapped_column(JSON, nullable=False, default=list)
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    agreement_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    published_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DATETIME(fsp=6), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Enrollment(IdModel):
    """Unique student-course registration."""
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_enrollments_student_course"),
        Index("ix_enrollments_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    enrolled_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Lecture(IdModel):
    """Course lecture topic and optional material link."""
    __tablename__ = "lectures"
    __table_args__ = (
        Index("ix_lectures_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    material_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class Section(IdModel):
    """Course section with its own title, date, and materials."""
    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint("course_id", "number", name="uq_sections_course_number"),
        Index("ix_sections_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    material_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class Assignment(IdModel):
    """Doctor-published course assignment."""
    __tablename__ = "assignments"
    __table_args__ = (
        Index("ix_assignments_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reference_solution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    grading_criteria: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    due_date: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    max_grade: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Submission(IdModel):
    """One student assignment submission with doctor-only AI metadata."""
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "student_id", name="uq_submissions_assignment_student"),
        Index("ix_submissions_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    assignment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    is_late: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_score_out_of_10: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 1), nullable=True)
    ai_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_confidence: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 2), nullable=True)
    ai_criteria: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    ai_rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    doctor_final_grade: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    doctor_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    grade_released: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    graded_at: Mapped[Optional[datetime]] = mapped_column(DATETIME(fsp=6), nullable=True)


class Quiz(IdModel):
    """Automated course quiz."""
    __tablename__ = "quizzes"
    __table_args__ = (
        Index("ix_quizzes_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    available_from: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    available_to: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    questions_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False)


class QuizAttempt(IdModel):
    """Unique student quiz attempt."""
    __tablename__ = "quiz_attempts"
    __table_args__ = (
        UniqueConstraint("quiz_id", "student_id", name="uq_quiz_attempts_quiz_student"),
        Index("ix_quiz_attempts_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    quiz_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    answers_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class AttendanceSession(IdModel):
    """One course attendance event."""
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        Index("ix_attendance_sessions_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    lecture_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("lectures.id", ondelete="SET NULL"), nullable=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    method: Mapped[str] = mapped_column(
        Enum("manual", "dynamic_qr", name="attendance_method", native_enum=False, length=20),
        nullable=False,
    )


class AttendanceRecord(IdModel):
    """Unique attendance state for a student/session."""
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance_records_session_student"),
        Index("ix_attendance_records_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum("present", "absent", "excused", name="attendance_status", native_enum=False, length=20),
        nullable=False,
    )


class Message(IdModel):
    """Delivered inbox message."""
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_recipient_read", "recipient_id", "is_read"),
        Index("ix_messages_course_id", "course_id"),
        MYSQL_TABLE_ARGS,
    )

    sender_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    sender_type: Mapped[str] = mapped_column(
        Enum("doctor", "department_admin", "admin", "super_admin", "dean", "system", name="sender_type", native_enum=False, length=20),
        nullable=False,
    )
    sender_name: Mapped[str] = mapped_column(String(100), nullable=False)
    recipient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    lecture_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("lectures.id", ondelete="SET NULL"), nullable=True
    )
    type: Mapped[str] = mapped_column(
        Enum("warning", "notice", "suggestion", "system", name="message_type", native_enum=False, length=20),
        nullable=False,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Broadcast(IdModel):
    """Administrative broadcast audit record."""
    __tablename__ = "broadcasts"
    __table_args__ = (
        Index("ix_broadcasts_department_id", "department_id"),
        MYSQL_TABLE_ARGS,
    )

    sender_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    scope: Mapped[str] = mapped_column(
        Enum("college", "department", name="broadcast_scope", native_enum=False, length=30),
        nullable=False,
    )
    audience: Mapped[str] = mapped_column(String(50), nullable=False)
    department_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class PointsLedger(IdModel):
    """Immutable monthly student points entry."""
    __tablename__ = "points_ledger"
    __table_args__ = (
        Index("ix_points_ledger_student_month", "student_id", "month"),
        MYSQL_TABLE_ARGS,
    )

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    month: Mapped[str] = mapped_column(String(7), nullable=False)
    source: Mapped[str] = mapped_column(
        Enum("submission", "quiz", "attendance", "bonus", name="points_source", native_enum=False, length=30),
        nullable=False,
    )
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Rating(IdModel):
    """Anonymous student rating stored with private ownership for cooldown checks."""
    __tablename__ = "ratings"
    __table_args__ = (
        UniqueConstraint("student_id", "section_id", name="uq_ratings_student_section"),
        CheckConstraint("score >= 1 AND score <= 5", name="ck_ratings_score_range"),
        Index("ix_ratings_target", "target_type", "target_id"),
        Index("ix_ratings_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(
        Enum("lecture", "doctor", "section", name="rating_target_type", native_enum=False, length=20),
        nullable=False,
    )
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    course_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    lecture_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("lectures.id", ondelete="SET NULL"), nullable=True
    )
    section_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("sections.id", ondelete="SET NULL"), nullable=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Todo(IdModel):
    """Private student to-do item."""
    __tablename__ = "todos"
    __table_args__ = (
        Index("ix_todos_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    course_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(
        Enum("high", "medium", "low", name="todo_priority", native_enum=False, length=10),
        nullable=False,
    )
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class Setting(IdModel):
    """Institutional policy values configured by the Dean."""
    __tablename__ = "settings"
    __table_args__ = (MYSQL_TABLE_ARGS,)

    absence_warning_threshold: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    rating_cooldown_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    points_submission_on_time: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    points_quiz_completion: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    points_attendance_present: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class Roadmap(IdModel):
    """Provisional student roadmap record."""
    __tablename__ = "roadmaps"
    __table_args__ = (
        Index("ix_roadmaps_student_id", "student_id"),
        MYSQL_TABLE_ARGS,
    )

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    steps_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)


class LoginLog(IdModel):
    """Audit trail for every login attempt (success and failure)."""
    __tablename__ = "login_logs"
    __table_args__ = (
        Index("ix_login_logs_identifier", "identifier"),
        Index("ix_login_logs_created_at", "created_at"),
        MYSQL_TABLE_ARGS,
    )

    identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
