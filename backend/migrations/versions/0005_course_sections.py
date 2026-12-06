"""Add course sections.

Revision ID: 0005_course_sections
Revises: 0004_message_lecture_id
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_course_sections"
down_revision = "0004_message_lecture_id"
branch_labels = None
depends_on = None


MYSQL_KWARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


def upgrade() -> None:
    op.create_table(
        "sections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("course_id", sa.String(length=36), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("schedule", sa.String(length=100), nullable=True),
        sa.Column("room", sa.String(length=50), nullable=True),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("course_id", "number", name="uq_sections_course_number"),
        **MYSQL_KWARGS,
    )
    op.create_index("ix_sections_course_id", "sections", ["course_id"])


def downgrade() -> None:
    op.drop_index("ix_sections_course_id", table_name="sections")
    op.drop_table("sections")
