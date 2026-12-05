"""Add optional lecture association to messages.

Revision ID: 0004_message_lecture_id
Revises: 0003_rating_lecture_id
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_message_lecture_id"
down_revision = "0003_rating_lecture_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("lecture_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_messages_lecture_id",
        "messages",
        "lectures",
        ["lecture_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_messages_lecture_id", "messages", type_="foreignkey")
    op.drop_column("messages", "lecture_id")
