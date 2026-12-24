"""Persist per-user Genie conversations and serialize overlapping turns."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("turns", JSONB(), nullable=False),
        sa.Column("limits", JSONB(), nullable=False),
        sa.Column("pending", JSONB()),
        sa.Column("lease", sa.Uuid()),
        sa.Column("busy_until", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("conversations")
