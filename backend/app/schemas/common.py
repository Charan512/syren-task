"""Common, health, and auth persona schemas."""
from __future__ import annotations

from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Frozen error envelope inner object."""

    code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    """Frozen error envelope matching docs/api-contract.json."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Response for GET /api/v1/health."""

    status: Literal["ok", "degraded"]
    db: str
    active_schemes: int
    cache_entries: int
    timestamp: str


class PersonaInfo(BaseModel):
    """Demo persona metadata for RBAC & RLS testing."""

    user_id: str
    name: str
    role: Literal["rep", "manager", "admin"]
    territory_id: str
    region: str
    beat_size: int
    preferred_lang: Literal["en", "te", "hi"]


class PersonasResponse(BaseModel):
    """Response for GET /api/v1/auth/personas."""

    personas: List[PersonaInfo]
