"""Add role members and assignee chain fields on approval records

Revision ID: 003
Revises: 002
Create Date: 2026-06-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "approval_role_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("role", sa.String(length=100), nullable=False),
        sa.Column("user_id", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("role", "user_id", name="uq_role_member_user"),
    )
    op.create_index("ix_role_members_role_priority", "approval_role_members", ["role", "priority"])

    op.add_column("approval_records", sa.Column("assignee_chain_json", sa.Text(), nullable=True))
    op.add_column(
        "approval_records",
        sa.Column("current_assignee_index", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("approval_records", sa.Column("current_notified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("approval_records", sa.Column("stage_timeout_hours", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("approval_records", "stage_timeout_hours")
    op.drop_column("approval_records", "current_notified_at")
    op.drop_column("approval_records", "current_assignee_index")
    op.drop_column("approval_records", "assignee_chain_json")
    op.drop_index("ix_role_members_role_priority", table_name="approval_role_members")
    op.drop_table("approval_role_members")
