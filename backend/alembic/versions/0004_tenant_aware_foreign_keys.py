"""Enforce organization-consistent references between tenant records.

Revision ID: 0004_tenant_fks
Revises: 0003_subject_key
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_tenant_fks"
down_revision = "0003_subject_key"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_patients_org_id", "patients", ["organization_id", "id"])
    op.create_unique_constraint("uq_intake_forms_org_id", "intake_forms", ["organization_id", "id"])

    op.drop_constraint("intake_submissions_patient_id_fkey", "intake_submissions", type_="foreignkey")
    op.drop_constraint("intake_submissions_form_id_fkey", "intake_submissions", type_="foreignkey")
    op.create_foreign_key(
        "fk_submission_patient_same_org", "intake_submissions", "patients",
        ["organization_id", "patient_id"], ["organization_id", "id"], ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_submission_form_same_org", "intake_submissions", "intake_forms",
        ["organization_id", "form_id"], ["organization_id", "id"], ondelete="RESTRICT",
    )

    # This backfill is a schema migration performed by the dedicated owner role.
    # Temporarily disable FORCE RLS so existing rows are not silently hidden.
    op.execute("ALTER TABLE patient_account_links NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE patient_account_links DISABLE ROW LEVEL SECURITY")
    op.add_column(
        "patient_account_links",
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        """
        UPDATE patient_account_links AS link
        SET organization_id = patient.organization_id
        FROM patients AS patient
        WHERE patient.id = link.patient_id
        """
    )
    op.alter_column("patient_account_links", "organization_id", nullable=False)
    op.create_foreign_key(
        "fk_patient_account_link_org", "patient_account_links", "organizations",
        ["organization_id"], ["id"], ondelete="RESTRICT",
    )
    op.drop_constraint("patient_account_links_patient_id_fkey", "patient_account_links", type_="foreignkey")
    op.create_foreign_key(
        "fk_patient_account_link_patient_same_org", "patient_account_links", "patients",
        ["organization_id", "patient_id"], ["organization_id", "id"], ondelete="RESTRICT",
    )
    op.create_index("ix_patient_account_links_org", "patient_account_links", ["organization_id"])
    op.execute("DROP POLICY IF EXISTS patient_account_link_tenant_isolation ON patient_account_links")
    op.execute("ALTER TABLE patient_account_links ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE patient_account_links FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY patient_account_link_tenant_isolation ON patient_account_links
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


def downgrade() -> None:
    op.drop_index("ix_patient_account_links_org", table_name="patient_account_links")
    op.drop_constraint("fk_patient_account_link_patient_same_org", "patient_account_links", type_="foreignkey")
    op.drop_constraint("fk_patient_account_link_org", "patient_account_links", type_="foreignkey")
    op.create_foreign_key(
        "patient_account_links_patient_id_fkey", "patient_account_links", "patients",
        ["patient_id"], ["id"], ondelete="RESTRICT",
    )
    op.drop_column("patient_account_links", "organization_id")
    op.drop_constraint("fk_submission_form_same_org", "intake_submissions", type_="foreignkey")
    op.drop_constraint("fk_submission_patient_same_org", "intake_submissions", type_="foreignkey")
    op.create_foreign_key(
        "intake_submissions_form_id_fkey", "intake_submissions", "intake_forms",
        ["form_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "intake_submissions_patient_id_fkey", "intake_submissions", "patients",
        ["patient_id"], ["id"], ondelete="RESTRICT",
    )
    op.drop_constraint("uq_intake_forms_org_id", "intake_forms", type_="unique")
    op.drop_constraint("uq_patients_org_id", "patients", type_="unique")
