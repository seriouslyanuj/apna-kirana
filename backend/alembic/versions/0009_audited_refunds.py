"""Link manual refunds to receipts and record payout details."""

import sqlalchemy as sa
from alembic import op


revision = "0009_audited_refunds"
down_revision = "0008_staff_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("payments")}
    # The original baseline creates tables from current metadata on fresh installs.
    if "refund_reference_key" in columns:
        return
    with op.batch_alter_table("payments") as payments:
        payments.add_column(sa.Column("receipt_id", sa.Integer(), nullable=True))
        payments.add_column(sa.Column("processed_by_user_id", sa.Integer(), nullable=True))
        payments.add_column(sa.Column("processed_at", sa.DateTime(), nullable=True))
        payments.add_column(sa.Column("refund_reference_key", sa.String(64), nullable=True))
        payments.create_foreign_key("fk_payment_refund_receipt", "payments", ["receipt_id"], ["id"])
        payments.create_foreign_key("fk_payment_processed_by", "users", ["processed_by_user_id"], ["id"])
        payments.create_unique_constraint("uq_payment_refund_reference", ["refund_reference_key"])


def downgrade() -> None:
    with op.batch_alter_table("payments") as payments:
        payments.drop_constraint("uq_payment_refund_reference", type_="unique")
        payments.drop_constraint("fk_payment_processed_by", type_="foreignkey")
        payments.drop_constraint("fk_payment_refund_receipt", type_="foreignkey")
        payments.drop_column("refund_reference_key")
        payments.drop_column("processed_at")
        payments.drop_column("processed_by_user_id")
        payments.drop_column("receipt_id")
