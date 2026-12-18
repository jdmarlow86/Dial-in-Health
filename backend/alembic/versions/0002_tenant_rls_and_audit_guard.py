"""Enable tenant row-level security and append-only audit events.

Revision ID: 0002_tenant_rls
Revises: 0001_initial_schema
"""
from alembic import op

revision = "0002_tenant_rls"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

TENANT_TABLES = (
    "organization_memberships",
    "patients",
    "intake_forms",
    "intake_submissions",
    "audit_events",
)


def upgrade() -> None:
    # Organization lookup is restricted to the explicitly selected organization.
    op.execute("ALTER TABLE organizations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organizations FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY organization_self_scope ON organizations
        USING (id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)
        WITH CHECK (id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)
        """
    )

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (
                organization_id =
                NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id =
                NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            """
        )

    op.execute("ALTER TABLE patient_account_links ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE patient_account_links FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY patient_account_link_tenant_isolation ON patient_account_links
        USING (patient_id IN (SELECT id FROM patients))
        WITH CHECK (patient_id IN (SELECT id FROM patients))
        """
    )

    op.execute(
        """
        CREATE FUNCTION reject_audit_event_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit events are append-only';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_events_append_only
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION reject_audit_event_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_events_no_truncate
        BEFORE TRUNCATE ON audit_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_event_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_events_no_truncate ON audit_events")
    op.execute("DROP TRIGGER IF EXISTS audit_events_append_only ON audit_events")
    op.execute("DROP FUNCTION IF EXISTS reject_audit_event_mutation()")
    op.execute("DROP POLICY IF EXISTS patient_account_link_tenant_isolation ON patient_account_links")
    op.execute("ALTER TABLE patient_account_links NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE patient_account_links DISABLE ROW LEVEL SECURITY")
    for table in reversed(TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS organization_self_scope ON organizations")
    op.execute("ALTER TABLE organizations NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organizations DISABLE ROW LEVEL SECURITY")
