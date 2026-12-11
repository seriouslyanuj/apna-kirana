"""Create baseline schema and evolve the early SQLite prototype.

Revision ID: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.db.models import Base
from app.db import models  # noqa: F401


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if "users" not in inspector.get_table_names():
        Base.metadata.create_all(bind=bind)
        return

    op.create_table(
        "_legacy_prototype_marker",
        sa.Column("id", sa.Integer(), primary_key=True),
    )
    additions = {
        "users": [("phone_verified_at", sa.DateTime(), True)],
        "orders": [
            ("request_fingerprint", sa.String(64), True),
            ("address_snapshot", sa.Text(), True),
        ],
        "payments": [
            ("kind", sa.String(16), True),
            ("operation_key", sa.String(64), True),
            ("actor_user_id", sa.Integer(), True),
        ],
    }
    for table_name, columns in additions.items():
        if table_name not in inspector.get_table_names():
            continue
        existing = {column["name"] for column in inspect(bind).get_columns(table_name)}
        for name, column_type, nullable in columns:
            if name not in existing:
                op.add_column(table_name, sa.Column(name, column_type, nullable=nullable))

    inspector = inspect(bind)
    if "payments" in inspector.get_table_names():
        payment_columns = {column["name"] for column in inspector.get_columns("payments")}
        if {"kind", "operation_key"} <= payment_columns:
            bind.execute(sa.text("UPDATE payments SET kind = 'RECEIPT' WHERE kind IS NULL"))
            bind.execute(sa.text("UPDATE payments SET operation_key = 'legacy-' || id WHERE operation_key IS NULL"))

    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if "_legacy_prototype_marker" in inspector.get_table_names():
        for table_name in (
            "store_settings",
            "offline_sale_items",
            "offline_sales",
            "inventory_movements",
            "inventory_reservations",
            "order_status_history",
            "sessions",
        ):
            if table_name in inspect(bind).get_table_names():
                op.drop_table(table_name)
        for table_name, columns in (
            ("users", ("phone_verified_at",)),
            ("orders", ("request_fingerprint", "address_snapshot")),
            ("payments", ("kind", "operation_key", "actor_user_id")),
        ):
            if table_name not in inspect(bind).get_table_names():
                continue
            present = {column["name"] for column in inspect(bind).get_columns(table_name)}
            drop = [column for column in columns if column in present]
            if drop:
                with op.batch_alter_table(table_name) as batch:
                    for column in drop:
                        batch.drop_column(column)
        op.drop_table("_legacy_prototype_marker")
        return

    for table_name in (
        "sessions",
        "store_settings",
        "offline_sale_items",
        "offline_sales",
        "inventory_movements",
        "order_status_history",
        "inventory_reservations",
        "delivery_batch_orders",
        "delivery_batches",
        "payments",
        "order_items",
        "orders",
        "cart_items",
        "carts",
        "products",
        "categories",
        "email_verification_codes",
        "addresses",
        "users",
        "roles",
    ):
        if table_name in inspector.get_table_names():
            op.drop_table(table_name)
