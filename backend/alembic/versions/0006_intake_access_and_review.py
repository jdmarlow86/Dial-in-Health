"""Add patient-scoped intake access and controlled staff review.

Revision ID: 0006_intake_access
Revises: 0005_app_grants
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_intake_access"
down_revision = "0005_app_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("intake_submissions", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("intake_submissions", sa.Column("reviewed_by", sa.String(1024), nullable=True))
    op.alter_column("patient_account_links", "account_subject", existing_type=sa.String(255), type_=sa.String(1024), existing_nullable=False)
    op.alter_column("audit_events", "actor_subject", existing_type=sa.String(255), type_=sa.String(1024), existing_nullable=False)
    op.create_unique_constraint("uq_intake_form_version", "intake_forms", ["organization_id", "name", "version"])
    op.create_check_constraint(
        "ck_intake_submission_status",
        "intake_submissions",
        "status IN ('submitted', 'in_review', 'needs_information', 'accepted', 'closed')",
    )
    op.create_check_constraint(
        "ck_intake_form_status",
        "intake_forms",
        "status IN ('draft', 'active', 'retired')",
    )

    # Replace broad tenant-only policies with access-mode and patient-scoped rules.
    for table, policy in (
        ("organization_memberships", "tenant_isolation"),
        ("patients", "tenant_isolation"),
        ("patient_account_links", "patient_account_link_tenant_isolation"),
        ("intake_forms", "tenant_isolation"),
        ("intake_submissions", "tenant_isolation"),
        ("audit_events", "tenant_isolation"),
    ):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")

    op.execute("""
        CREATE POLICY workforce_memberships_only ON organization_memberships
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
    """)
    op.execute("""
        CREATE POLICY patient_or_workforce_patient_scope ON patients
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND (
                current_setting('app.access_mode', true) = 'workforce'
                OR (
                    current_setting('app.access_mode', true) = 'patient'
                    AND id = NULLIF(current_setting('app.current_patient_id', true), '')::uuid
                )
            )
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
    """)
    op.execute("""
        CREATE POLICY verified_patient_link_lookup ON patient_account_links
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND (
                current_setting('app.access_mode', true) = 'workforce'
                OR (
                    current_setting('app.access_mode', true) = 'patient'
                    AND account_subject = current_setting('app.current_account_subject', true)
                    AND verification_status = 'verified'
                )
            )
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
    """)
    op.execute("""
        CREATE POLICY active_forms_for_patients ON intake_forms
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND (
                current_setting('app.access_mode', true) = 'workforce'
                OR (current_setting('app.access_mode', true) = 'patient' AND status = 'active')
            )
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
    """)
    op.execute("""
        CREATE POLICY own_intake_submissions_select ON intake_submissions
        FOR SELECT
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND (
                current_setting('app.access_mode', true) = 'workforce'
                OR (
                    current_setting('app.access_mode', true) = 'patient'
                    AND patient_id = NULLIF(current_setting('app.current_patient_id', true), '')::uuid
                )
            )
        )
    """)
    op.execute("""
        CREATE POLICY patient_intake_submission_insert ON intake_submissions
        FOR INSERT
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'patient'
            AND patient_id = NULLIF(current_setting('app.current_patient_id', true), '')::uuid
            AND EXISTS (
                SELECT 1 FROM intake_forms AS form
                WHERE form.id = form_id
                  AND form.organization_id = organization_id
                  AND form.status = 'active'
            )
        )
    """)
    op.execute("""
        CREATE POLICY workforce_intake_submission_update ON intake_submissions
        FOR UPDATE
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
    """)
    op.execute("""
        CREATE POLICY workforce_audit_events_only ON audit_events
        USING (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) = 'workforce'
        )
        WITH CHECK (
            organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            AND current_setting('app.access_mode', true) IN ('workforce', 'patient')
        )
    """)

    # Runtime grants are narrow. The API validates which identity may use each operation.
    op.execute("GRANT INSERT ON intake_submissions TO dialin_app")
    op.execute("GRANT UPDATE (status, reviewed_at, reviewed_by) ON intake_submissions TO dialin_app")
    op.execute("GRANT INSERT ON intake_forms TO dialin_app")
    op.execute("GRANT UPDATE (status) ON intake_forms TO dialin_app")
    op.execute("GRANT INSERT ON audit_events TO dialin_app")
    op.execute("GRANT USAGE ON SCHEMA public TO dialin_app")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS workforce_audit_events_only ON audit_events")
    op.execute("DROP POLICY IF EXISTS workforce_intake_submission_update ON intake_submissions")
    op.execute("DROP POLICY IF EXISTS patient_intake_submission_insert ON intake_submissions")
    op.execute("DROP POLICY IF EXISTS own_intake_submissions_select ON intake_submissions")
    op.execute("DROP POLICY IF EXISTS active_forms_for_patients ON intake_forms")
    op.execute("DROP POLICY IF EXISTS verified_patient_link_lookup ON patient_account_links")
    op.execute("DROP POLICY IF EXISTS patient_or_workforce_patient_scope ON patients")
    op.execute("DROP POLICY IF EXISTS workforce_memberships_only ON organization_memberships")
    op.drop_constraint("ck_intake_form_status", "intake_forms", type_="check")
    op.drop_constraint("ck_intake_submission_status", "intake_submissions", type_="check")
    op.drop_constraint("uq_intake_form_version", "intake_forms", type_="unique")
    op.drop_column("intake_submissions", "reviewed_by")
    op.drop_column("intake_submissions", "reviewed_at")
