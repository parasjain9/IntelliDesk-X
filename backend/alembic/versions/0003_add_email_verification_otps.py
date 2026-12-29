"""Add email verification columns on users and email_verification_otps table

Revision ID: 0003_add_email_verification_otps
Revises: 0002_add_knowledge_chunks
Create Date: 2026-12-29 17:00:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_add_email_verification_otps"
down_revision: str | Sequence[str] | None = "0002_add_knowledge_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Default existing rows to true so existing accounts are not locked out on upgrade.
    op.add_column(
        "users",
        sa.Column(
            "is_email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "email_verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.execute(
        "UPDATE users "
        "SET is_email_verified = true, "
        "    email_verified_at = COALESCE(created_at, CURRENT_TIMESTAMP) "
        "WHERE email_verified_at IS NULL"
    )
    # New rows created outside application code default to unverified.
    op.alter_column(
        "users",
        "is_email_verified",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("false"),
    )

    op.create_table(
        "email_verification_otps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("otp_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            server_default="5",
            nullable=False,
        ),
        sa.Column(
            "last_sent_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_email_verification_otps_attempts"),
        sa.CheckConstraint(
            "max_attempts > 0",
            name="ck_email_verification_otps_max_attempts",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_email_verification_otps_user_id"),
        "email_verification_otps",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_email_verification_otps_expires_at"),
        "email_verification_otps",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_email_verification_otps_user_active",
        "email_verification_otps",
        ["user_id", "consumed_at", "invalidated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_email_verification_otps_user_active",
        table_name="email_verification_otps",
    )
    op.drop_index(
        op.f("ix_email_verification_otps_expires_at"),
        table_name="email_verification_otps",
    )
    op.drop_index(
        op.f("ix_email_verification_otps_user_id"),
        table_name="email_verification_otps",
    )
    op.drop_table("email_verification_otps")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "is_email_verified")
