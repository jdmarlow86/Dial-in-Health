from datetime import date
from typing import Any

from fastapi import HTTPException, status

from app.api.intake_schemas import IntakeField


def validate_responses(fields: list[dict[str, Any]], responses: dict[str, Any]) -> None:
    """Validate answers against the server-owned, versioned form definition."""
    definitions = {field["key"]: IntakeField.model_validate(field) for field in fields}
    unknown = set(responses) - set(definitions)
    if unknown:
        raise HTTPException(status_code=422, detail="Response contains unknown field keys")

    for key, definition in definitions.items():
        value = responses.get(key)
        if value is None:
            if definition.required:
                raise HTTPException(status_code=422, detail=f"Missing required field: {key}")
            continue
        if definition.type in ("text", "textarea"):
            max_length = 5000 if definition.type == "textarea" else 500
            if not isinstance(value, str) or len(value) > max_length:
                raise HTTPException(status_code=422, detail=f"Invalid text response for: {key}")
        elif definition.type == "boolean":
            if not isinstance(value, bool):
                raise HTTPException(status_code=422, detail=f"Invalid boolean response for: {key}")
        elif definition.type == "date":
            if not isinstance(value, str):
                raise HTTPException(status_code=422, detail=f"Invalid date response for: {key}")
            try:
                date.fromisoformat(value)
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid date response for: {key}")
        elif definition.type == "select":
            if not isinstance(value, str) or value not in definition.options:
                raise HTTPException(status_code=422, detail=f"Invalid selection for: {key}")
