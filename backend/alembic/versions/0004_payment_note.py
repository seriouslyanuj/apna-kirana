"""Preserve owner refund reasons with each transaction."""

import sqlalchemy as sa
from alembic import op


revision = "0004_payment_note"
down_revision = "0003_order_delivery_window"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("payments")}
    if "note" not in existing:
        op.add_column("payments", sa.Column("note", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("payments", "note")
