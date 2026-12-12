"""Add Google identities and one-time login attempts."""

import sqlalchemy as sa
from alembic import op

revision = "0002_google_login"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The legacy baseline uses live metadata when initializing an empty database.
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "google_identities" not in existing:
        op.create_table(
            "google_identities",
            sa.Column("subject", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        )
    if "google_login_attempts" not in existing:
        op.create_table(
            "google_login_attempts",
            sa.Column("state_hash", sa.String(64), primary_key=True),
            sa.Column("browser_hash", sa.String(64), nullable=False),
            sa.Column("nonce", sa.String(64), nullable=False),
            sa.Column("verifier", sa.String(128), nullable=False),
            sa.Column("guest_key", sa.String(64)),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_google_login_attempts_expires_at", "google_login_attempts", ["expires_at"])


def downgrade() -> None:
    op.drop_table("google_login_attempts")
    op.drop_table("google_identities")
