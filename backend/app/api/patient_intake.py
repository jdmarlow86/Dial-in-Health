from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.intake_schemas import IntakeSubmissionCreate, PatientIntakeReply
from app.core.tenant import PatientContext, get_patient_context
from app.db.session import get_db
from app.models.entities import AuditEvent, IntakeForm, IntakeMessage, IntakeSubmission
from app.services.intake import validate_responses

router = APIRouter(prefix="/patient/intake", tags=["patient-intake"])


@router.get("/forms")
def list_available_forms(context: PatientContext = Depends(get_patient_context), db: Session = Depends(get_db)):
    forms = (
        db.query(IntakeForm)
        .filter(IntakeForm.organization_id == context.organization_id, IntakeForm.status == "active")
        .order_by(IntakeForm.name, IntakeForm.version.desc())
        .all()
    )
    return [{"id": str(form.id), "name": form.name, "version": form.version} for form in forms]


@router.get("/forms/{form_id}")
def get_available_form(form_id: UUID, context: PatientContext = Depends(get_patient_context), db: Session = Depends(get_db)):
    form = (
        db.query(IntakeForm)
        .filter(IntakeForm.id == form_id, IntakeForm.organization_id == context.organization_id, IntakeForm.status == "active")
        .one_or_none()
    )
    if form is None:
        raise HTTPException(status_code=404, detail="Intake form not found")
    return {"id": str(form.id), "name": form.name, "version": form.version, "fields": form.form_schema["fields"]}


@router.post("/submissions", status_code=status.HTTP_201_CREATED)
def submit_intake(payload: IntakeSubmissionCreate, context: PatientContext = Depends(get_patient_context), db: Session = Depends(get_db)):
    form = (
        db.query(IntakeForm)
        .filter(IntakeForm.id == payload.form_id, IntakeForm.organization_id == context.organization_id, IntakeForm.status == "active")
        .one_or_none()
    )
    if form is None:
        raise HTTPException(status_code=404, detail="Intake form not found")
    validate_responses(form.form_schema["fields"], payload.responses)
    submission = IntakeSubmission(
        id=uuid4(), organization_id=context.organization_id, patient_id=context.patient_id,
        form_id=form.id, responses=payload.responses, status="submitted",
    )
    db.add(submission)
    db.flush()
    db.add(AuditEvent(
        organization_id=context.organization_id, actor_subject=context.patient_subject,
        action="intake.submitted", resource_type="intake_submission",
        resource_id=str(submission.id), metadata_json={},
    ))
    db.commit()
    return {"id": str(submission.id), "form_id": str(submission.form_id), "status": submission.status, "submitted_at": submission.submitted_at}


@router.get("/submissions")
def list_my_submissions(context: PatientContext = Depends(get_patient_context), db: Session = Depends(get_db)):
    submissions = (
        db.query(IntakeSubmission)
        .filter(IntakeSubmission.organization_id == context.organization_id, IntakeSubmission.patient_id == context.patient_id)
        .order_by(IntakeSubmission.submitted_at.desc()).limit(100).all()
    )
    return [
        {
            "id": str(item.id), "form_id": str(item.form_id), "responses": item.responses,
            "status": item.status, "submitted_at": item.submitted_at, "reviewed_at": item.reviewed_at,
        }
        for item in submissions
    ]


def _patient_submission(db: Session, context: PatientContext, submission_id: UUID):
    item = (
        db.query(IntakeSubmission)
        .filter(
            IntakeSubmission.id == submission_id,
            IntakeSubmission.organization_id == context.organization_id,
            IntakeSubmission.patient_id == context.patient_id,
        ).one_or_none()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Intake submission not found")
    return item


@router.get("/submissions/{submission_id}/messages")
def list_submission_messages(submission_id: UUID, context: PatientContext = Depends(get_patient_context), db: Session = Depends(get_db)):
    _patient_submission(db, context, submission_id)
    rows = (
        db.query(IntakeMessage)
        .filter(
            IntakeMessage.organization_id == context.organization_id,
            IntakeMessage.submission_id == submission_id,
            IntakeMessage.patient_id == context.patient_id,
        ).order_by(IntakeMessage.created_at.asc()).limit(100).all()
    )
    return [{"id": str(row.id), "author_type": row.author_type, "body": row.body, "created_at": row.created_at} for row in rows]


@router.post("/submissions/{submission_id}/messages", status_code=status.HTTP_201_CREATED)
def reply_to_intake_request(
    submission_id: UUID,
    payload: PatientIntakeReply,
    context: PatientContext = Depends(get_patient_context),
    db: Session = Depends(get_db),
):
    item = _patient_submission(db, context, submission_id)
    if item.status != "needs_information":
        raise HTTPException(status_code=409, detail="This submission is not awaiting additional information")
    if payload.responses is not None:
        form = db.query(IntakeForm).filter(
            IntakeForm.id == item.form_id,
            IntakeForm.organization_id == context.organization_id,
        ).one_or_none()
        if form is None:
            raise HTTPException(status_code=404, detail="Original intake form not found")
        validate_responses(form.form_schema["fields"], payload.responses)
        item.responses = {**item.responses, **payload.responses}
    message = IntakeMessage(
        id=uuid4(), organization_id=context.organization_id, submission_id=item.id,
        patient_id=context.patient_id, author_type="patient",
        author_subject=context.patient_subject, body=payload.body,
    )
    db.add(message)
    item.status = "submitted"
    item.reviewed_at = None
    item.reviewed_by = None
    db.add(AuditEvent(
        organization_id=context.organization_id, actor_subject=context.patient_subject,
        action="intake.patient_response", resource_type="intake_submission",
        resource_id=str(item.id), metadata_json={"message_id": str(message.id), "responses_updated": payload.responses is not None},
    ))
    db.commit()
    return {"id": str(message.id), "status": item.status, "created_at": message.created_at}
