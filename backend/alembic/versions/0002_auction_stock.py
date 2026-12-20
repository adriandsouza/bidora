"""Enforce one sellable unit per auction listing."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_check_constraint(
        "auction_single_unit", "products", "listing_type = 'FIXED_PRICE' OR stock <= 1"
    )


def downgrade():
    op.drop_constraint("auction_single_unit", "products", type_="check")
