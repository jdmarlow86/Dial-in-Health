from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_type: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]{0,63}$")
    name: str = Field(min_length=1, max_length=160)
    version_label: str = Field(min_length=1, max_length=40)
    effective_date: date
    content: str = Field(min_length=1, max_length=100000)


class DocumentVersionOut(BaseModel):
    id: UUID
    document_id: UUID
    document_type: str
    name: str
    version_label: str
    effective_date: date
    content: str
    status: str


class DocumentPublishOut(BaseModel):
    status: str


class DocumentAcknowledgmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_version_id: UUID
    acknowledgment_type: str = Field(min_length=1, max_length=64)
    typed_name: str = Field(min_length=1, max_length=160)
    signature_intent: bool
    signature_method: str = Field(default="typed_name", pattern=r"^typed_name$")

    @field_validator("typed_name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Typed name cannot be blank")
        return value
