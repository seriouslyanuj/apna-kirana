"""Split shop operations from administrator access."""

from datetime import datetime

import sqlalchemy as sa
from alembic import op


revision = "0008_staff_roles"
down_revision = "0007_email_notifications"
branch_labels = None
depends_on = None

ROLE_CHECK = "ck_users_role"
ROLE_NAMES = ("admin", "shopkeeper", "customer")


def upgrade() -> None:
    connection = op.get_bind()
    users = sa.table("users", sa.column("id", sa.Integer()), sa.column("role", sa.String(32)))
    roles = sa.table("roles", sa.column("name", sa.String(32)))
    sessions = sa.table(
        "sessions", sa.column("user_id", sa.Integer()), sa.column("revoked_at", sa.DateTime()),
    )
    unknown = connection.scalar(sa.select(users.c.id).where(users.c.role.not_in(ROLE_NAMES)).limit(1))
    if unknown is not None:
        raise RuntimeError("Resolve unsupported user roles before migrating staff access")

    inspector = sa.inspect(connection)
    if "staff_access_events" not in inspector.get_table_names():
        op.create_table(
            "staff_access_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id")),
            sa.Column("subject_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("event", sa.String(32), nullable=False),
            sa.Column("previous_role", sa.String(32), nullable=False),
            sa.Column("new_role", sa.String(32), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    if ROLE_CHECK not in {check["name"] for check in inspector.get_check_constraints("users")}:
        with op.batch_alter_table("users") as batch:
            batch.create_check_constraint(ROLE_CHECK, "role IN ('admin', 'shopkeeper', 'customer')")

    existing_roles = set(connection.scalars(sa.select(roles.c.name)))
    for name in ROLE_NAMES:
        if name not in existing_roles:
            connection.execute(roles.insert().values(name=name))

    legacy_ids = list(connection.scalars(sa.select(users.c.id).where(users.c.role == "admin")))
    if legacy_ids:
        now = datetime.utcnow()
        events = sa.table("staff_access_events", *[sa.column(name) for name in (
            "subject_user_id", "event", "previous_role", "new_role", "created_at",
        )])
        connection.execute(events.insert(), [dict(
            subject_user_id=user_id, event="SHOPKEEPER_MIGRATED", previous_role="admin",
            new_role="shopkeeper", created_at=now,
        ) for user_id in legacy_ids])
        connection.execute(users.update().where(users.c.id.in_(legacy_ids)).values(role="shopkeeper"))
        connection.execute(sessions.update().where(
            sessions.c.user_id.in_(legacy_ids), sessions.c.revoked_at.is_(None),
        ).values(revoked_at=now))


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT 1 FROM users WHERE role IN ('admin', 'shopkeeper') LIMIT 1")):
        raise RuntimeError("Restore a pre-migration backup instead of collapsing active staff roles")
    if connection.scalar(sa.text("SELECT 1 FROM staff_access_events LIMIT 1")):
        raise RuntimeError("Restore a pre-migration backup to preserve the staff access audit trail")
    op.drop_table("staff_access_events")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint(ROLE_CHECK, type_="check")
    op.execute(sa.text("DELETE FROM roles WHERE name = 'shopkeeper'"))
