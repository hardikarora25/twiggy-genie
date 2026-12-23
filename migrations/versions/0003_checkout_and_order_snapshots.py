"""Persist checkout confirmations and order snapshots.

Revision ID: 0003
Revises: 0002
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("checkout_revision", sa.BigInteger(), server_default="0", nullable=False))
    op.create_table(
        "checkout_confirmations",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cart_revision", sa.Integer(), nullable=False),
        sa.Column("profile_revision", sa.BigInteger(), nullable=False),
        sa.Column("stage", sa.Integer(), nullable=False),
        sa.Column("summary", JSONB(), nullable=False),
        sa.Column("limits", JSONB(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("stage IN (1, 2)", name="ck_checkout_confirmations_stage"),
    )
    op.create_index("ix_checkout_confirmations_owner_id", "checkout_confirmations", ["owner_id"])
    op.create_index("ix_checkout_confirmations_expires_at", "checkout_confirmations", ["expires_at"])
    op.add_column("orders", sa.Column("cart_revision", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("summary", JSONB(), nullable=True))
    op.create_unique_constraint("uq_orders_owner_cart_revision", "orders", ["owner_id", "cart_revision"])


def downgrade() -> None:
    op.drop_constraint("uq_orders_owner_cart_revision", "orders", type_="unique")
    op.drop_column("orders", "summary")
    op.drop_column("orders", "cart_revision")
    op.drop_table("checkout_confirmations")
    op.drop_column("profiles", "checkout_revision")
