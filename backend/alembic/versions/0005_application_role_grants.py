"""Grant minimal privileges to the non-owner application role.

Revision ID: 0005_app_grants
Revises: 0004_tenant_fks
"""
from alembic import op

revision = "0005_app_grants"
down_revision = "0004_tenant_fks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The deployment/bootstrap process must create dialin_app before migrations run.
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public TO dialin_app")
    op.execute(
        """
        GRANT SELECT ON
            organizations,
            organization_memberships,
            patients,
            patient_account_links,
            intake_forms,
            intake_submissions,
            audit_events
        TO dialin_app
        """
    )
    # The audit writer can append, but cannot revise or erase history.
    op.execute("GRANT INSERT ON audit_events TO dialin_app")
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM dialin_app")
    op.execute(
        """
        ALTER DEFAULT PRIVILEGES FOR ROLE dialin_migrator IN SCHEMA public
        REVOKE ALL ON TABLES FROM PUBLIC
        """
    )


def downgrade() -> None:
    op.execute("REVOKE INSERT ON audit_events FROM dialin_app")
    op.execute(
        """
        REVOKE SELECT ON
            organizations,
            organization_memberships,
            patients,
            patient_account_links,
            intake_forms,
            intake_submissions,
            audit_events
        FROM dialin_app
        """
    )
