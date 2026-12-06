"""Add an optional material URL to course sections.

Revision ID: 0007_section_material_url
Revises: 0006_section_ratings
"""

from alembic import op
import sqlalchemy as sa


revision = "0007_section_material_url"
down_revision = "0006_section_ratings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sections", sa.Column("material_url", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("sections", "material_url")
