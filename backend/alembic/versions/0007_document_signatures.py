"""Add tenant-scoped clinic documents and patient acknowledgments.

Revision ID: 0007_document_signatures
Revises: 0006_intake_access
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_document_signatures"
down_revision = "0006_intake_access"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clinic_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_type", sa.String(64), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("created_by", sa.String(1024), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("organization_id", "id", name="uq_clinic_documents_org_id"),
        sa.CheckConstraint("status IN ('active', 'retired')", name="ck_clinic_documents_status"),
    )
    op.create_index("ix_clinic_documents_org_type", "clinic_documents", ["organization_id", "document_type"])
    op.create_table(
        "clinic_document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_label", sa.String(40), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("created_by", sa.String(1024), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "document_id"], ["clinic_documents.organization_id", "clinic_documents.id"], name="fk_document_version_document_same_org", ondelete="RESTRICT"),
        sa.UniqueConstraint("organization_id", "id", name="uq_clinic_document_versions_org_id"),
        sa.UniqueConstraint("organization_id", "document_id", "version_label", name="uq_clinic_document_version_label"),
        sa.CheckConstraint("status IN ('draft', 'published', 'archived')", name="ck_clinic_document_version_status"),
    )
    op.create_index("ix_clinic_document_versions_current", "clinic_document_versions", ["organization_id", "document_id", "status"])
    op.create_index("uq_clinic_document_one_published", "clinic_document_versions", ["organization_id", "document_id"], unique=True, postgresql_where=sa.text("status = 'published'"))
    op.create_table(
        "patient_document_acknowledgments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledgment_type", sa.String(64), nullable=False),
        sa.Column("typed_name", sa.String(160), nullable=False),
        sa.Column("signature_intent", sa.Boolean(), nullable=False),
        sa.Column("signature_method", sa.String(32), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_account_subject", sa.String(1024), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "patient_id"], ["patients.organization_id", "patients.id"], name="fk_document_ack_patient_same_org", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id", "document_version_id"], ["clinic_document_versions.organization_id", "clinic_document_versions.id"], name="fk_document_ack_version_same_org", ondelete="RESTRICT"),
        sa.UniqueConstraint("organization_id", "id", name="uq_patient_document_ack_org_id"),
        sa.CheckConstraint("signature_intent = true", name="ck_document_ack_signature_intent"),
    )
    op.create_index("ix_patient_document_ack_patient_time", "patient_document_acknowledgments", ["organization_id", "patient_id", "acknowledged_at"])

    for table in ("clinic_documents", "clinic_document_versions", "patient_document_acknowledgments"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    op.execute("""
        CREATE POLICY clinic_documents_tenant ON clinic_documents
        USING (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND (current_setting('app.access_mode', true) = 'workforce'
            OR (current_setting('app.access_mode', true) = 'patient'
              AND EXISTS (SELECT 1 FROM clinic_document_versions v
                WHERE v.organization_id = clinic_documents.organization_id
                  AND v.document_id = clinic_documents.id AND v.status = 'published'))))
        WITH CHECK (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND current_setting('app.access_mode', true) = 'workforce')
    """)
    op.execute("""
        CREATE POLICY clinic_document_versions_access ON clinic_document_versions
        USING (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND (current_setting('app.access_mode', true) = 'workforce'
            OR (current_setting('app.access_mode', true) = 'patient' AND status = 'published'))
        )
        WITH CHECK (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND current_setting('app.access_mode', true) = 'workforce')
    """)
    op.execute("""
        CREATE POLICY patient_document_ack_access ON patient_document_acknowledgments
        FOR SELECT USING (
          organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND (current_setting('app.access_mode', true) = 'workforce'
            OR (current_setting('app.access_mode', true) = 'patient'
              AND patient_id = NULLIF(current_setting('app.current_patient_id', true), '')::uuid))
        )
    """)
    op.execute("""
        CREATE POLICY patient_document_ack_insert ON patient_document_acknowledgments
        FOR INSERT WITH CHECK (
          organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
          AND current_setting('app.access_mode', true) = 'patient'
          AND patient_id = NULLIF(current_setting('app.current_patient_id', true), '')::uuid
          AND patient_account_subject = current_setting('app.current_account_subject', true)
          AND signature_intent = true
          AND EXISTS (SELECT 1 FROM clinic_document_versions v
            WHERE v.id = document_version_id AND v.organization_id = organization_id AND v.status = 'published')
        )
    """)
    op.execute("GRANT SELECT, INSERT ON clinic_documents TO dialin_app")
    op.execute("GRANT SELECT, INSERT ON clinic_document_versions TO dialin_app")
    op.execute("GRANT UPDATE (status, published_at) ON clinic_document_versions TO dialin_app")
    op.execute("GRANT SELECT, INSERT ON patient_document_acknowledgments TO dialin_app")
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON patient_document_acknowledgments FROM dialin_app")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS patient_document_ack_insert ON patient_document_acknowledgments")
    op.execute("DROP POLICY IF EXISTS patient_document_ack_access ON patient_document_acknowledgments")
    op.execute("DROP POLICY IF EXISTS clinic_document_versions_access ON clinic_document_versions")
    op.execute("DROP POLICY IF EXISTS clinic_documents_tenant ON clinic_documents")
    op.drop_table("patient_document_acknowledgments")
    op.drop_table("clinic_document_versions")
    op.drop_table("clinic_documents")
