from uuid import UUID

import pytest

from app.core.tenant import ClinicContext
from app.services.audit import append_audit_event


class FakeSession:
    def __init__(self):
        self.added = None
        self.flushed = False

    def add(self, value):
        self.added = value

    def flush(self):
        self.flushed = True


def test_audit_writer_records_minimal_context_without_metadata():
    db = FakeSession()
    context = ClinicContext(
        organization_id=UUID("00000000-0000-0000-0000-000000000001"),
        workforce_subject="staff-subject",
        role="clinic_admin",
    )

    event = append_audit_event(
        db,
        context,
        action="intake.reviewed",
        resource_type="intake_submission",
        resource_id="submission-123",
    )

    assert db.added is event
    assert db.flushed is True
    assert event.organization_id == context.organization_id
    assert event.actor_subject == context.workforce_subject
    assert event.metadata_json == {}


def test_audit_writer_rejects_empty_action():
    db = FakeSession()
    context = ClinicContext(
        organization_id=UUID("00000000-0000-0000-0000-000000000001"),
        workforce_subject="staff-subject",
        role="clinic_admin",
    )
    with pytest.raises(ValueError):
        append_audit_event(
            db, context, action="", resource_type="patient", resource_id="p-1"
        )
