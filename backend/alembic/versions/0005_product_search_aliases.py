"""Allow localized and Roman Hindi product search aliases."""

import sqlalchemy as sa
from alembic import op


revision = "0005_product_search_aliases"
down_revision = "0004_payment_note"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("products")}
    if "search_aliases" not in existing:
        op.add_column("products", sa.Column("search_aliases", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("products", "search_aliases")
