from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.intake_schemas import IntakeFormCreate, IntakeMessageCreate, IntakeReviewUpdate
from app.core.tenant import ClinicContext, require_clinic_roles
from app.db.session import get_db
from app.models.entities import IntakeForm, IntakeMessage, IntakeSubmission, Patient
from app.services.audit import append_audit_event

router = APIRouter(prefix="/clinic/intake", tags=["clinic-intake"])
INTAKE_ROLES = ("clinic_admin", "clinician", "front_desk")
FORM_ADMIN_ROLES = ("clinic_admin",)


@router.post("/forms", status_code=status.HTTP_201_CREATED)
def create_form_version(payload: IntakeFormCreate, context: ClinicContext = Depends(require_clinic_roles(*FORM_ADMIN_ROLES)), db: Session = Depends(get_db)):
    latest = db.query(IntakeForm).filter(IntakeForm.organization_id == context.organization_id, IntakeForm.name == payload.name).order_by(IntakeForm.version.desc()).first()
    version = (latest.version + 1) if latest else 1
    form = IntakeForm(
        id=uuid4(), organization_id=context.organization_id, name=payload.name, version=version,
        form_schema={"fields": [field.model_dump() for field in payload.fields]}, status="draft",
    )
    db.add(form)
    db.flush()
    append_audit_event(db, context, action="intake_form.created", resource_type="intake_form", resource_id=form.id)
    db.commit()
    return {"id": str(form.id), "name": form.name, "version": form.version, "status": form.status}


@router.get("/forms")
def list_form_versions(status_filter: str | None = Query(default=None, alias="status"), context: ClinicContext = Depends(require_clinic_roles(*INTAKE_ROLES)), db: Session = Depends(get_db)):
    query = db.query(IntakeForm).filter(IntakeForm.organization_id == context.organization_id)
    if status_filter:
        if status_filter not in {"draft", "active", "inactive", "retired"}:
            raise HTTPException(status_code=422, detail="Invalid form status filter")
        query = query.filter(IntakeForm.status == status_filter)
    rows = query.order_by(IntakeForm.name.asc(), IntakeForm.version.desc()).limit(100).all()
    return [{"id": str(f.id), "name": f.name, "version": f.version, "fields": f.form_schema.get("fields", []), "status": f.status, "created_at": f.created_at} for f in rows]


@router.post("/forms/{form_id}/activate")
def activate_form(form_id: UUID, context: ClinicContext = Depends(require_clinic_roles(*FORM_ADMIN_ROLES)), db: Session = Depends(get_db)):
    form = db.query(IntakeForm).filter(
        IntakeForm.id == form_id, IntakeForm.organization_id == context.organization_id, IntakeForm.status == "draft"
    ).with_for_update().one_or_none()
    if form is None:
        raise HTTPException(status_code=404, detail="Draft intake form not found")
    form.status = "active"
    append_audit_event(db, context, action="intake_form.activated", resource_type="intake_form", resource_id=form.id)
    db.commit()
    return {"id": str(form.id), "status": form.status}


@router.get("/submissions")
def list_submissions(status_filter: str | None = Query(default=None, alias="status"), context: ClinicContext = Depends(require_clinic_roles(*INTAKE_ROLES)), db: Session = Depends(get_db)):
    query = db.query(IntakeSubmission).filter(IntakeSubmission.organization_id == context.organization_id)
    if status_filter:
        allowed = {"submitted", "in_review", "needs_information", "accepted", "closed"}
        if status_filter not in allowed:
            raise HTTPException(status_code=422, detail="Invalid status filter")
        query = query.filter(IntakeSubmission.status == status_filter)
    rows = query.order_by(IntakeSubmission.submitted_at.desc()).limit(100).all()
    form_names = {str(f.id): f.name for f in db.query(IntakeForm).filter(IntakeForm.organization_id == context.organization_id).all()}
    patients = {str(p.id): p for p in db.query(Patient).filter(Patient.organization_id == context.organization_id).all()}
    return [
        {
            "id": str(row.id), "patient_id": str(row.patient_id) if row.patient_id else None,
            "patient_display_name": patients[str(row.patient_id)].display_name if row.patient_id and str(row.patient_id) in patients else None,
            "medical_record_number": patients[str(row.patient_id)].medical_record_number if row.patient_id and str(row.patient_id) in patients else None,
            "form_id": str(row.form_id), "form_name": form_names.get(str(row.form_id), "Intake form"),
            "responses": row.responses, "status": row.status, "submitted_at": row.submitted_at,
            "reviewed_at": row.reviewed_at, "reviewed_by": row.reviewed_by,
        }
        for row in rows
    ]


@router.patch("/submissions/{submission_id}")
def review_submission(submission_id: UUID, payload: IntakeReviewUpdate, context: ClinicContext = Depends(require_clinic_roles(*INTAKE_ROLES)), db: Session = Depends(get_db)):
    submission = db.query(IntakeSubmission).filter(
        IntakeSubmission.id == submission_id, IntakeSubmission.organization_id == context.organization_id
    ).with_for_update().one_or_none()
    if submission is None:
        raise HTTPException(status_code=404, detail="Intake submission not found")
    transitions = {
        "submitted": {"in_review", "needs_information", "accepted", "closed"},
        "in_review": {"needs_information", "accepted", "closed"},
        "needs_information": {"in_review", "closed"},
        "accepted": {"closed"}, "closed": set(),
    }
    if payload.status not in transitions[submission.status]:
        raise HTTPException(status_code=409, detail="Invalid intake review status transition")
    submission.status = payload.status
    submission.reviewed_at = datetime.now(timezone.utc)
    submission.reviewed_by = context.workforce_subject
    append_audit_event(db, context, action=f"intake.{payload.status}", resource_type="intake_submission", resource_id=submission.id)
    db.commit()
    return {"id": str(submission.id), "status": submission.status, "reviewed_at": submission.reviewed_at}


@router.get("/submissions/{submission_id}/messages")
def list_staff_messages(submission_id: UUID, context: ClinicContext = Depends(require_clinic_roles(*INTAKE_ROLES)), db: Session = Depends(get_db)):
    submission = db.query(IntakeSubmission).filter(
        IntakeSubmission.id == submission_id, IntakeSubmission.organization_id == context.organization_id
    ).one_or_none()
    if submission is None:
        raise HTTPException(status_code=404, detail="Intake submission not found")
    rows = db.query(IntakeMessage).filter(
        IntakeMessage.organization_id == context.organization_id, IntakeMessage.submission_id == submission_id
    ).order_by(IntakeMessage.created_at.asc()).limit(100).all()
    return [{"id": str(row.id), "author_type": row.author_type, "body": row.body, "created_at": row.created_at} for row in rows]


@router.post("/submissions/{submission_id}/messages", status_code=status.HTTP_201_CREATED)
def request_patient_information(
    submission_id: UUID, payload: IntakeMessageCreate,
    context: ClinicContext = Depends(require_clinic_roles(*INTAKE_ROLES)), db: Session = Depends(get_db),
):
    submission = db.query(IntakeSubmission).filter(
        IntakeSubmission.id == submission_id, IntakeSubmission.organization_id == context.organization_id
    ).with_for_update().one_or_none()
    if submission is None:
        raise HTTPException(status_code=404, detail="Intake submission not found")
    if submission.status not in {"submitted", "in_review"}:
        raise HTTPException(status_code=409, detail="A request for information can only be sent while a submission is under review")
    message = IntakeMessage(
        id=uuid4(), organization_id=context.organization_id, submission_id=submission.id,
        patient_id=submission.patient_id, author_type="workforce",
        author_subject=context.workforce_subject, body=payload.body,
    )
    db.add(message)
    submission.status = "needs_information"
    submission.reviewed_at = datetime.now(timezone.utc)
    submission.reviewed_by = context.workforce_subject
    append_audit_event(db, context, action="intake.information_requested", resource_type="intake_submission", resource_id=submission.id)
    db.commit()
    return {"id": str(message.id), "status": submission.status, "created_at": message.created_at}
