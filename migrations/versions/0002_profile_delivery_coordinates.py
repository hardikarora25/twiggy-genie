"""Add optional delivery coordinates to profiles.

Revision ID: 0002
Revises: 0001
"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("delivery_lat", sa.Float(), nullable=True))
    op.add_column("profiles", sa.Column("delivery_lng", sa.Float(), nullable=True))
    op.create_check_constraint(
        "ck_profiles_delivery_coordinates",
        "profiles",
        "(delivery_lat IS NULL AND delivery_lng IS NULL) OR "
        "(delivery_lat IS NOT NULL AND delivery_lng IS NOT NULL "
        "AND delivery_lat BETWEEN -90 AND 90 AND delivery_lng BETWEEN -180 AND 180)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_profiles_delivery_coordinates", "profiles", type_="check")
    op.drop_column("profiles", "delivery_lng")
    op.drop_column("profiles", "delivery_lat")
