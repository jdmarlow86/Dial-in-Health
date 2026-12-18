from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.document_schemas import DocumentAcknowledgmentCreate, DocumentVersionCreate
from app.core.tenant import ClinicContext, PatientContext, require_clinic_roles, get_patient_context
from app.db.session import get_db
from app.models.entities import (
    AuditEvent, ClinicDocument, ClinicDocumentVersion, PatientDocumentAcknowledgment,
)
from app.services.audit import append_audit_event

router = APIRouter(tags=["documents"])
DOCUMENT_ROLES = ("clinic_admin", "clinician", "front_desk")
DOCUMENT_ADMIN_ROLES = ("clinic_admin",)


def _version_out(version, document):
    return {
        "id": str(version.id), "document_id": str(document.id),
        "document_type": document.document_type, "name": document.name,
        "version_label": version.version_label, "effective_date": version.effective_date,
        "content": version.content, "status": version.status,
    }


@router.post("/clinic/documents/versions", status_code=status.HTTP_201_CREATED)
def create_document_version(
    payload: DocumentVersionCreate,
    context: ClinicContext = Depends(require_clinic_roles(*DOCUMENT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    document = db.query(ClinicDocument).filter(
        ClinicDocument.organization_id == context.organization_id,
        ClinicDocument.document_type == payload.document_type,
        ClinicDocument.name == payload.name,
        ClinicDocument.status == "active",
    ).with_for_update().one_or_none()
    if document is None:
        document = ClinicDocument(
            id=uuid4(), organization_id=context.organization_id,
            document_type=payload.document_type, name=payload.name,
            status="active", created_by=context.workforce_subject,
        )
        db.add(document)
        db.flush()
    duplicate = db.query(ClinicDocumentVersion).filter(
        ClinicDocumentVersion.organization_id == context.organization_id,
        ClinicDocumentVersion.document_id == document.id,
        ClinicDocumentVersion.version_label == payload.version_label,
    ).one_or_none()
    if duplicate:
        raise HTTPException(status_code=409, detail="That document version already exists")
    version = ClinicDocumentVersion(
        id=uuid4(), organization_id=context.organization_id, document_id=document.id,
        version_label=payload.version_label, effective_date=payload.effective_date,
        content=payload.content, status="draft", created_by=context.workforce_subject,
    )
    db.add(version)
    db.flush()
    append_audit_event(db, context, action="document.version_created",
                       resource_type="clinic_document_version", resource_id=version.id)
    db.commit()
    return _version_out(version, document)


@router.get("/clinic/documents")
def list_documents(
    context: ClinicContext = Depends(require_clinic_roles(*DOCUMENT_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.query(ClinicDocument, ClinicDocumentVersion).join(
        ClinicDocumentVersion,
        (ClinicDocumentVersion.document_id == ClinicDocument.id)
        & (ClinicDocumentVersion.organization_id == ClinicDocument.organization_id),
    ).filter(
        ClinicDocument.organization_id == context.organization_id,
    ).order_by(ClinicDocument.name, ClinicDocumentVersion.created_at.desc()).limit(300).all()
    return [{
        **_version_out(version, document),
        "created_at": version.created_at,
        "published_at": version.published_at,
    } for document, version in rows]


@router.post("/clinic/documents/versions/{version_id}/publish")
def publish_document_version(
    version_id: UUID,
    context: ClinicContext = Depends(require_clinic_roles(*DOCUMENT_ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    version = db.query(ClinicDocumentVersion).filter(
        ClinicDocumentVersion.id == version_id,
        ClinicDocumentVersion.organization_id == context.organization_id,
    ).with_for_update().one_or_none()
    if version is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    if version.status == "published":
        return {"id": str(version.id), "status": version.status}
    if version.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft versions can be published")
    previous = db.query(ClinicDocumentVersion).filter(
        ClinicDocumentVersion.organization_id == context.organization_id,
        ClinicDocumentVersion.document_id == version.document_id,
        ClinicDocumentVersion.status == "published",
    ).with_for_update().one_or_none()
    if previous:
        previous.status = "archived"
    version.status = "published"
    version.published_at = datetime.now(timezone.utc)
    append_audit_event(db, context, action="document.version_published",
                       resource_type="clinic_document_version", resource_id=version.id)
    db.commit()
    return {"id": str(version.id), "status": version.status}


@router.get("/patient/documents/current")
def get_current_patient_documents(
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    rows = db.query(ClinicDocument, ClinicDocumentVersion).join(
        ClinicDocumentVersion,
        (ClinicDocumentVersion.document_id == ClinicDocument.id)
        & (ClinicDocumentVersion.organization_id == ClinicDocument.organization_id),
    ).filter(
        ClinicDocument.organization_id == context.organization_id,
        ClinicDocument.status == "active",
        ClinicDocumentVersion.status == "published",
    ).order_by(ClinicDocument.document_type, ClinicDocument.name).all()
    return [_version_out(version, document) for document, version in rows]


@router.post("/patient/documents/acknowledgments", status_code=status.HTTP_201_CREATED)
def acknowledge_patient_document(
    payload: DocumentAcknowledgmentCreate,
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    version = db.query(ClinicDocumentVersion).filter(
        ClinicDocumentVersion.id == payload.document_version_id,
        ClinicDocumentVersion.organization_id == context.organization_id,
        ClinicDocumentVersion.status == "published",
    ).one_or_none()
    if version is None:
        raise HTTPException(status_code=404, detail="Published document version not found")
    if payload.signature_intent is not True:
        raise HTTPException(status_code=422, detail="Explicit signature intent is required")
    record = PatientDocumentAcknowledgment(
        id=uuid4(), organization_id=context.organization_id, patient_id=context.patient_id,
        document_version_id=version.id, acknowledgment_type=payload.acknowledgment_type,
        typed_name=payload.typed_name, signature_intent=True,
        signature_method=payload.signature_method,
        patient_account_subject=context.patient_subject,
    )
    db.add(record)
    db.add(AuditEvent(
        organization_id=context.organization_id, actor_subject=context.patient_subject,
        action="document.patient_acknowledged", resource_type="patient_document_acknowledgment",
        resource_id=str(record.id), metadata_json={"document_version_id": str(version.id)},
    ))
    db.commit()
    return {
        "id": str(record.id), "document_version_id": str(record.document_version_id),
        "acknowledged_at": record.acknowledged_at,
    }


@router.get("/clinic/documents/acknowledgments")
def list_document_acknowledgments(
    context: ClinicContext = Depends(require_clinic_roles(*DOCUMENT_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.query(PatientDocumentAcknowledgment, ClinicDocumentVersion, ClinicDocument).join(
        ClinicDocumentVersion,
        (ClinicDocumentVersion.id == PatientDocumentAcknowledgment.document_version_id)
        & (ClinicDocumentVersion.organization_id == PatientDocumentAcknowledgment.organization_id),
    ).join(
        ClinicDocument,
        (ClinicDocument.id == ClinicDocumentVersion.document_id)
        & (ClinicDocument.organization_id == ClinicDocumentVersion.organization_id),
    ).filter(
        PatientDocumentAcknowledgment.organization_id == context.organization_id,
    ).order_by(PatientDocumentAcknowledgment.acknowledged_at.desc()).limit(500).all()
    return [{
        "id": str(record.id), "patient_id": str(record.patient_id),
        "document_name": document.name, "document_type": document.document_type,
        "version": version.version_label, "typed_name": record.typed_name,
        "acknowledgment_type": record.acknowledgment_type,
        "acknowledged_at": record.acknowledged_at,
    } for record, version, document in rows]
