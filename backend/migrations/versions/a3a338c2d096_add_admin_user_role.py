"""add admin user role

Revision ID: a3a338c2d096
Revises: 03f41b384a94
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a3a338c2d096"
down_revision: Union[str, Sequence[str], None] = "03f41b384a94"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add ADMIN to the existing PostgreSQL userrole enum."""
    op.execute(
        "ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'ADMIN'"
    )


def downgrade() -> None:
    """PostgreSQL does not directly support removing an enum value."""
    pass
