"""Support student ratings for course sections.

Revision ID: 0006_section_ratings
Revises: 0005_course_sections
"""

from alembic import op
import sqlalchemy as sa


revision = "0006_section_ratings"
down_revision = "0005_course_sections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ratings", sa.Column("section_id", sa.String(length=36), nullable=True))
    op.create_foreign_key(
        "fk_ratings_section_id",
        "ratings",
        "sections",
        ["section_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_ratings_student_section",
        "ratings",
        ["student_id", "section_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_ratings_student_section", "ratings", type_="unique")
    op.drop_constraint("fk_ratings_section_id", "ratings", type_="foreignkey")
    op.drop_column("ratings", "section_id")
