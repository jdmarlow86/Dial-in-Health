from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.intake_schemas import IntakeSubmissionCreate
from app.core.tenant import PatientContext, get_patient_context
from app.db.session import get_db
from app.models.entities import AuditEvent, IntakeForm, IntakeSubmission
from app.services.intake import validate_responses

router = APIRouter(prefix="/patient/intake", tags=["patient-intake"])


@router.get("/forms")
def list_available_forms(
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    forms = (
        db.query(IntakeForm)
        .filter(IntakeForm.organization_id == context.organization_id, IntakeForm.status == "active")
        .order_by(IntakeForm.name, IntakeForm.version.desc())
        .all()
    )
    return [{"id": str(form.id), "name": form.name, "version": form.version} for form in forms]


@router.get("/forms/{form_id}")
def get_available_form(
    form_id: UUID,
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    form = (
        db.query(IntakeForm)
        .filter(
            IntakeForm.id == form_id,
            IntakeForm.organization_id == context.organization_id,
            IntakeForm.status == "active",
        )
        .one_or_none()
    )
    if form is None:
        raise HTTPException(status_code=404, detail="Intake form not found")
    return {"id": str(form.id), "name": form.name, "version": form.version, "fields": form.form_schema["fields"]}


@router.post("/submissions", status_code=status.HTTP_201_CREATED)
def submit_intake(
    payload: IntakeSubmissionCreate,
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    form = (
        db.query(IntakeForm)
        .filter(
            IntakeForm.id == payload.form_id,
            IntakeForm.organization_id == context.organization_id,
            IntakeForm.status == "active",
        )
        .one_or_none()
    )
    if form is None:
        raise HTTPException(status_code=404, detail="Intake form not found")
    validate_responses(form.form_schema["fields"], payload.responses)

    submission = IntakeSubmission(
        id=uuid4(),
        organization_id=context.organization_id,
        patient_id=context.patient_id,
        form_id=form.id,
        responses=payload.responses,
        status="submitted",
    )
    db.add(submission)
    db.flush()
    db.add(AuditEvent(
        organization_id=context.organization_id,
        actor_subject=context.patient_subject,
        action="intake.submitted",
        resource_type="intake_submission",
        resource_id=str(submission.id),
        metadata_json={},
    ))
    db.commit()
    db.refresh(submission)
    return {
        "id": str(submission.id),
        "form_id": str(submission.form_id),
        "status": submission.status,
        "submitted_at": submission.submitted_at,
    }


@router.get("/submissions")
def list_my_submissions(
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    submissions = (
        db.query(IntakeSubmission)
        .filter(
            IntakeSubmission.organization_id == context.organization_id,
            IntakeSubmission.patient_id == context.patient_id,
        )
        .order_by(IntakeSubmission.submitted_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(item.id),
            "form_id": str(item.form_id),
            "responses": item.responses,
            "status": item.status,
            "submitted_at": item.submitted_at,
            "reviewed_at": item.reviewed_at,
        }
        for item in submissions
    ]
