from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    branding_config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (
        UniqueConstraint("organization_id", "account_subject", name="uq_org_account_subject"),
        Index("ix_memberships_account_subject", "account_subject"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    account_subject: Mapped[str] = mapped_column(String(1024), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="invited")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("organization_id", "medical_record_number", name="uq_patient_org_mrn"),
        UniqueConstraint("organization_id", "id", name="uq_patients_org_id"),
        Index("ix_patients_organization", "organization_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    medical_record_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_identity_verification")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PatientAccountLink(Base):
    """Explicit, verified link between a patient record and a patient identity realm."""

    __tablename__ = "patient_account_links"
    __table_args__ = (
        UniqueConstraint("patient_id", "account_subject", name="uq_patient_account_subject"),
        ForeignKeyConstraint(["organization_id", "patient_id"], ["patients.organization_id", "patients.id"], name="fk_patient_account_link_patient_same_org", ondelete="RESTRICT"),
        Index("ix_patient_account_subject", "account_subject"),
        Index("ix_patient_account_links_org", "organization_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    patient_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    account_subject: Mapped[str] = mapped_column(String(1024), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class IntakeForm(Base):
    """One immutable version of a clinic-configured intake form."""

    __tablename__ = "intake_forms"
    __table_args__ = (
        Index("ix_intake_forms_org_status", "organization_id", "status"),
        UniqueConstraint("organization_id", "id", name="uq_intake_forms_org_id"),
        UniqueConstraint("organization_id", "name", "version", name="uq_intake_form_version"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False, default=1)
    form_schema: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class IntakeSubmission(Base):
    __tablename__ = "intake_submissions"
    __table_args__ = (
        Index("ix_submissions_org_status_submitted", "organization_id", "status", "submitted_at"),
        ForeignKeyConstraint(["organization_id", "patient_id"], ["patients.organization_id", "patients.id"], name="fk_submission_patient_same_org", ondelete="RESTRICT"),
        ForeignKeyConstraint(["organization_id", "form_id"], ["intake_forms.organization_id", "intake_forms.id"], name="fk_submission_form_same_org", ondelete="RESTRICT"),
        UniqueConstraint("organization_id", "id", name="uq_intake_submissions_org_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    patient_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    form_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    responses: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="submitted")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(1024), nullable=True)


class IntakeMessage(Base):
    """Auditable, tenant-scoped patient/staff messages about one intake submission."""

    __tablename__ = "intake_messages"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "submission_id"], ["intake_submissions.organization_id", "intake_submissions.id"], name="fk_intake_message_submission_same_org", ondelete="RESTRICT"),
        ForeignKeyConstraint(["organization_id", "patient_id"], ["patients.organization_id", "patients.id"], name="fk_intake_message_patient_same_org", ondelete="RESTRICT"),
        CheckConstraint("author_type IN ('patient', 'workforce')", name="ck_intake_message_author_type"),
        Index("ix_intake_messages_submission_created", "organization_id", "submission_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    submission_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    patient_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    author_type: Mapped[str] = mapped_column(String(16), nullable=False)
    author_subject: Mapped[str] = mapped_column(String(1024), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_org_occurred", "organization_id", "occurred_at"),)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    actor_subject: Mapped[str] = mapped_column(String(1024), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)


class ClinicDocument(Base):
    """Tenant-owned document identity; each content revision is a separate version."""

    __tablename__ = "clinic_documents"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_clinic_documents_org_id"),
        Index("ix_clinic_documents_org_type", "organization_id", "document_type"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_by: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ClinicDocumentVersion(Base):
    """Versioned clinic document content. Published versions are immutable by policy."""

    __tablename__ = "clinic_document_versions"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "document_id"], ["clinic_documents.organization_id", "clinic_documents.id"], name="fk_document_version_document_same_org", ondelete="RESTRICT"),
        UniqueConstraint("organization_id", "id", name="uq_clinic_document_versions_org_id"),
        UniqueConstraint("organization_id", "document_id", "version_label", name="uq_clinic_document_version_label"),
        Index("ix_clinic_document_versions_current", "organization_id", "document_id", "status"),
        Index("uq_clinic_document_one_published", "organization_id", "document_id", unique=True, postgresql_where=text("status = 'published'")),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    version_label: Mapped[str] = mapped_column(String(40), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    created_by: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PatientDocumentAcknowledgment(Base):
    """Append-only patient record of an explicitly intended electronic acknowledgment."""

    __tablename__ = "patient_document_acknowledgments"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "patient_id"], ["patients.organization_id", "patients.id"], name="fk_document_ack_patient_same_org", ondelete="RESTRICT"),
        ForeignKeyConstraint(["organization_id", "document_version_id"], ["clinic_document_versions.organization_id", "clinic_document_versions.id"], name="fk_document_ack_version_same_org", ondelete="RESTRICT"),
        UniqueConstraint("organization_id", "id", name="uq_patient_document_ack_org_id"),
        Index("ix_patient_document_ack_patient_time", "organization_id", "patient_id", "acknowledged_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    patient_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    document_version_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    acknowledgment_type: Mapped[str] = mapped_column(String(64), nullable=False)
    typed_name: Mapped[str] = mapped_column(String(160), nullable=False)
    signature_intent: Mapped[bool] = mapped_column(nullable=False)
    signature_method: Mapped[str] = mapped_column(String(32), nullable=False, default="typed_name")
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    patient_account_subject: Mapped[str] = mapped_column(String(1024), nullable=False)
