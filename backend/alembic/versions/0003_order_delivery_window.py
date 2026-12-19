"""Store the delivery window accepted at checkout."""

import sqlalchemy as sa
from alembic import op


revision = "0003_order_delivery_window"
down_revision = "0002_google_login"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("orders")}
    for name in ("delivery_start_time", "delivery_end_time"):
        if name not in existing:
            op.add_column("orders", sa.Column(name, sa.String(5), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "delivery_end_time")
    op.drop_column("orders", "delivery_start_time")
