"""Add token_version column on users for JWT revocation

Revision ID: 0005_add_user_token_version
Revises: 0004_add_password_reset_tokens
Create Date: 2026-12-30 12:45:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_add_user_token_version"
down_revision: str | Sequence[str] | None = "0004_add_password_reset_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing users default to token_version=0 so all existing accounts are preserved.
    op.add_column(
        "users",
        sa.Column(
            "token_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_check_constraint(
        "ck_users_token_version",
        "users",
        "token_version >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_token_version", "users", type_="check")
    op.drop_column("users", "token_version")
