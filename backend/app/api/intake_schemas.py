from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class IntakeField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    label: str = Field(min_length=1, max_length=160)
    type: Literal["text", "textarea", "boolean", "date", "select"]
    required: bool = False
    options: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("options")
    @classmethod
    def validate_options(cls, values):
        if any(not value.strip() or len(value) > 100 for value in values):
            raise ValueError("Options must contain 1 to 100 characters")
        if len(set(values)) != len(values):
            raise ValueError("Options must be unique")
        return values

    @model_validator(mode="after")
    def select_requires_options(self):
        if self.type == "select" and not self.options:
            raise ValueError("Select fields require at least one option")
        if self.type != "select" and self.options:
            raise ValueError("Only select fields may define options")
        return self


class IntakeFormCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=160)
    fields: list[IntakeField] = Field(min_length=1, max_length=40)

    @field_validator("fields")
    @classmethod
    def unique_keys(cls, fields):
        keys = [field.key for field in fields]
        if len(keys) != len(set(keys)):
            raise ValueError("Field keys must be unique")
        return fields


class IntakeSubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    form_id: UUID
    responses: dict[str, object] = Field(max_length=40)


class IntakeReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["in_review", "needs_information", "accepted", "closed"]


class IntakeMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=4000)

    @field_validator("body")
    @classmethod
    def non_blank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be blank")
        return value.strip()


class PatientIntakeReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=4000)
    responses: dict[str, object] | None = Field(default=None, max_length=40)

    @field_validator("body")
    @classmethod
    def non_blank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be blank")
        return value.strip()


class IntakeFormOut(BaseModel):
    id: UUID
    name: str
    version: int
    form_schema: dict
    status: str


class IntakeSubmissionOut(BaseModel):
    id: UUID
    form_id: UUID
    patient_id: UUID | None
    responses: dict
    status: str
    submitted_at: object
    reviewed_at: object | None = None
    reviewed_by: str | None = None
