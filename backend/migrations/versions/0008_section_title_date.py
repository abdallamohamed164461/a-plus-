"""Use lecture-style title and date fields for course sections.

Revision ID: 0008_section_title_date
Revises: 0007_section_material_url
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_section_title_date"
down_revision = "0007_section_material_url"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sections", sa.Column("title", sa.String(length=200), nullable=True))
    op.add_column("sections", sa.Column("date", sa.Date(), nullable=True))
    op.execute("UPDATE sections SET title = CONCAT('Section ', number) WHERE title IS NULL")
    op.alter_column("sections", "title", existing_type=sa.String(length=200), nullable=False)
    op.drop_column("sections", "schedule")
    op.drop_column("sections", "room")


def downgrade() -> None:
    op.add_column("sections", sa.Column("schedule", sa.String(length=100), nullable=True))
    op.add_column("sections", sa.Column("room", sa.String(length=50), nullable=True))
    op.drop_column("sections", "date")
    op.drop_column("sections", "title")
