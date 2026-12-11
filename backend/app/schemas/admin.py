"""Admin scheme management schemas for /api/v1/admin/schemes/*."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.assistant import SchemeSlabSchema


class SchemeRuleDetail(BaseModel):
    """Full scheme rule + slabs representation for admin review."""

    scheme_id: str
    circular_id: str
    title: str
    benefit_type: Literal["percentage", "free_goods", "flat_amount"]
    region: Optional[str] = None
    sku_id: str
    combo_skus: List[str] = Field(default_factory=list)
    excluded_channels: List[str] = Field(default_factory=list)
    valid_from: str
    valid_to: str
    version: int
    superseded_by: Optional[str] = None
    supersedes_scheme_id: Optional[str] = None
    status: Literal["draft", "active", "expired"]
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    circular_notes: str = ""
    slabs: List[SchemeSlabSchema] = Field(default_factory=list)


class AdminSchemesListResponse(BaseModel):
    """Response for GET /api/v1/admin/schemes."""

    schemes: List[SchemeRuleDetail]


class SchemeUploadRequest(BaseModel):
    """Request body for POST /api/v1/admin/schemes/upload."""

    title: str = Field(min_length=2, max_length=200)
    circular_id: str = Field(min_length=2, max_length=100)
    sku_id: str = Field(min_length=2)
    benefit_type: Literal["percentage", "free_goods", "flat_amount"]
    region: Optional[str] = None
    excluded_channels: List[str] = Field(default_factory=list)
    valid_from: str
    valid_to: str
    supersedes_scheme_id: Optional[str] = None
    slabs: List[SchemeSlabSchema] = Field(min_length=1)
    circular_notes: str = ""


class SchemeUploadResponse(BaseModel):
    """Response for POST /api/v1/admin/schemes/upload."""

    scheme_id: str
    status: Literal["draft"]
    version: int


class SchemeApproveResponse(BaseModel):
    """Response for POST /api/v1/admin/schemes/{scheme_id}/approve."""

    scheme_id: str
    status: Literal["active"]
    expired_scheme_id: Optional[str] = None
    cache_cleared_keys: int
