"""Store course market guidance and its publication agreement.

Revision ID: 0009_course_market
Revises: 0008_section_title_date
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision = "0009_course_market"
down_revision = "0008_section_title_date"
branch_labels = None
depends_on = None

MYSQL_KWARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
}


def upgrade() -> None:
    op.create_table(
        "course_markets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("course_id", sa.String(length=36), nullable=False),
        sa.Column("why_important", sa.Text(), nullable=False),
        sa.Column("department_importance", sa.Text(), nullable=False),
        sa.Column("recommended_courses", sa.JSON(), nullable=False),
        sa.Column("projects", sa.JSON(), nullable=False),
        sa.Column("resources", sa.JSON(), nullable=False),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("agreement_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("published_by", sa.String(length=36), nullable=True),
        sa.Column("published_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["published_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("course_id", name="uq_course_markets_course"),
        **MYSQL_KWARGS,
    )


def downgrade() -> None:
    op.drop_table("course_markets")
