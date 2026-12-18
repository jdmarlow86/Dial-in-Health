from datetime import date
from uuid import uuid4

from app.models.entities import ClinicDocument, ClinicDocumentVersion, PatientDocumentAcknowledgment


def test_document_models_use_tenant_scoped_identity():
    organization_id = uuid4()
    document_id = uuid4()
    version_id = uuid4()
    document = ClinicDocument(
        id=document_id, organization_id=organization_id,
        document_type="notice_of_privacy_practices", name="Privacy notice",
        status="active", created_by="staff-subject",
    )
    version = ClinicDocumentVersion(
        id=version_id, organization_id=organization_id, document_id=document_id,
        version_label="1.0", effective_date=date(2026, 12, 18),
        content="Synthetic sample only", status="draft", created_by="staff-subject",
    )
    acknowledgment = PatientDocumentAcknowledgment(
        id=uuid4(), organization_id=organization_id, patient_id=uuid4(),
        document_version_id=version_id, acknowledgment_type="npp_receipt",
        typed_name="Sample Patient", signature_intent=True,
        signature_method="typed_name", patient_account_subject="patient-subject",
    )
    assert document.organization_id == version.organization_id == acknowledgment.organization_id
    assert version.document_id == document.id
    assert acknowledgment.document_version_id == version.id


def test_document_routes_are_registered():
    from app.main import app

    paths = {route.path for route in app.routes}
    assert "/clinic/documents/versions" in paths
    assert "/clinic/documents" in paths
    assert "/clinic/documents/versions/{version_id}/publish" in paths
    assert "/patient/documents/current" in paths
    assert "/patient/documents/acknowledgments" in paths
    assert "/clinic/documents/acknowledgments" in paths
