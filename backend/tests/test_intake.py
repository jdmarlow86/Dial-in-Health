import pytest
from fastapi import HTTPException

from app.api.intake_schemas import IntakeField, IntakeFormCreate
from app.services.intake import validate_responses


def test_intake_form_rejects_duplicate_field_keys():
    with pytest.raises(ValueError):
        IntakeFormCreate.model_validate({
            "name": "Synthetic intake",
            "fields": [
                {"key": "reason", "label": "Reason", "type": "text"},
                {"key": "reason", "label": "Other reason", "type": "text"},
            ],
        })


def test_select_field_requires_options():
    with pytest.raises(ValueError):
        IntakeField.model_validate({"key": "choice", "label": "Choice", "type": "select"})


def test_submission_requires_required_field():
    with pytest.raises(HTTPException) as error:
        validate_responses(
            [{"key": "reason", "label": "Reason", "type": "text", "required": True}],
            {},
        )
    assert error.value.status_code == 422


def test_submission_rejects_unknown_fields():
    with pytest.raises(HTTPException) as error:
        validate_responses(
            [{"key": "reason", "label": "Reason", "type": "text"}],
            {"unexpected": "value"},
        )
    assert error.value.status_code == 422


def test_submission_validates_select_options_and_boolean_types():
    fields = [
        {"key": "visit_type", "label": "Visit type", "type": "select", "options": ["New", "Follow-up"]},
        {"key": "consent", "label": "Consent", "type": "boolean"},
    ]
    validate_responses(fields, {"visit_type": "New", "consent": True})
    with pytest.raises(HTTPException):
        validate_responses(fields, {"visit_type": "Other", "consent": "yes"})
