"""Add optional lecture association to ratings.

Revision ID: 0003_rating_lecture_id
Revises: 0002_assignment_ai_eval
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_rating_lecture_id"
down_revision = "0002_assignment_ai_eval"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ratings",
        sa.Column("lecture_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_ratings_lecture_id",
        "ratings",
        "lectures",
        ["lecture_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_ratings_lecture_id", "ratings", type_="foreignkey")
    op.drop_column("ratings", "lecture_id")
