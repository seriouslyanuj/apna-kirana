"""Rate-limit email verification and remember allowed Google return paths."""

import sqlalchemy as sa
from alembic import op


revision = "0006_email_sign_in"
down_revision = "0005_product_search_aliases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "email_login_rates" not in inspector.get_table_names():
        op.create_table(
            "email_login_rates",
            sa.Column("key", sa.String(64), primary_key=True),
            sa.Column("window_started", sa.DateTime(), nullable=False),
            sa.Column("last_requested", sa.DateTime(), nullable=False),
            sa.Column("count", sa.Integer(), nullable=False),
        )
        op.create_index("ix_email_login_rates_last_requested", "email_login_rates", ["last_requested"])
    columns = {column["name"] for column in inspector.get_columns("google_login_attempts")}
    if "return_to" not in columns:
        op.add_column("google_login_attempts", sa.Column("return_to", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("google_login_attempts", "return_to")
    op.drop_table("email_login_rates")
