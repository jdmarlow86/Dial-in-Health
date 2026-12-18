"""Widen workforce identity key to store issuer and subject together.

Revision ID: 0003_subject_key
Revises: 0002_tenant_rls
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_subject_key"
down_revision = "0002_tenant_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "organization_memberships",
        "account_subject",
        existing_type=sa.String(length=255),
        type_=sa.String(length=1024),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "organization_memberships",
        "account_subject",
        existing_type=sa.String(length=1024),
        type_=sa.String(length=255),
        existing_nullable=False,
    )
