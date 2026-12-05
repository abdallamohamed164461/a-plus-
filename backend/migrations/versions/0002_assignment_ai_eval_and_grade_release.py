"""Add reference_solution, grading_criteria, ai_criteria, ai_rationale, and grade_released.

Revision ID: 0002_assignment_ai_eval
Revises: 0001_initial
Create Date: 2026-12-05 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_assignment_ai_eval"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assignments", sa.Column("reference_solution", sa.Text(), nullable=True))
    op.add_column("assignments", sa.Column("grading_criteria", sa.JSON(), nullable=True))
    op.add_column("submissions", sa.Column("ai_criteria", sa.JSON(), nullable=True))
    op.add_column("submissions", sa.Column("ai_rationale", sa.Text(), nullable=True))
    op.add_column(
        "submissions",
        sa.Column("grade_released", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("submissions", "grade_released")
    op.drop_column("submissions", "ai_rationale")
    op.drop_column("submissions", "ai_criteria")
    op.drop_column("assignments", "grading_criteria")
    op.drop_column("assignments", "reference_solution")
