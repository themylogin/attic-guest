"""requests

Revision ID: 8b2c4d6e1f3a
Revises: 60e17a8e2f4e
Create Date: 2026-12-09 14:10:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "8b2c4d6e1f3a"
down_revision = "60e17a8e2f4e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ip", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_requests_ip_created_at", "requests", ["ip", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_requests_ip_created_at", table_name="requests")
    op.drop_table("requests")
