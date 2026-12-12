"""Queue customer and owner notifications with order transactions."""

import sqlalchemy as sa
from alembic import op


revision = "0007_email_notifications"
down_revision = "0006_email_sign_in"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "email_notifications" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "email_notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("order_number", sa.String(32), nullable=False),
            sa.Column("event", sa.String(32), nullable=False),
            sa.Column("attempts", sa.Integer(), nullable=False),
            sa.Column("available_at", sa.DateTime(), nullable=False),
            sa.Column("sent_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_email_notifications_available_at", "email_notifications", ["available_at"])


def downgrade() -> None:
    op.drop_table("email_notifications")
