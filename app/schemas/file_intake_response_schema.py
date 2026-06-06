from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FileMetadata(BaseModel):
    file_name: str
    file_path: str
    extension: str
    mime_type: str | None = None
    magic_signature: str | None = None
    size_bytes: int = 0
    sha256: str | None = None


class Classification(BaseModel):
    detected_family: str
    detected_subtype: str
    is_supported: bool
    recommended_parser: str


class FileIntakeResponse(BaseModel):
    status: str
    agent_name: str = "file_intake_agent"
    file: FileMetadata | None = None
    classification: Classification | None = None
    inspection: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)
