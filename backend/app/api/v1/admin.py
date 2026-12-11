"""Admin scheme management router for /api/v1/admin/schemes/*."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import AppContainer, AuthContext, get_container, require_admin
from app.schemas.admin import (
    AdminSchemesListResponse,
    SchemeApproveResponse,
    SchemeUploadRequest,
    SchemeUploadResponse,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/schemes", response_model=AdminSchemesListResponse)
def list_schemes(
    user: AuthContext = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> AdminSchemesListResponse:
    """List all scheme rules and slabs across draft, active, and expired versions."""
    return container.admin_service.list_schemes()


@router.post("/schemes/upload", response_model=SchemeUploadResponse)
def upload_scheme(
    req: SchemeUploadRequest,
    user: AuthContext = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> SchemeUploadResponse:
    """Create a draft scheme pending HITL admin approval."""
    return container.admin_service.upload_draft(req)


@router.post("/schemes/{scheme_id}/approve", response_model=SchemeApproveResponse)
def approve_scheme(
    scheme_id: str,
    user: AuthContext = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> SchemeApproveResponse:
    """Approve draft scheme, expire superseded version, and purge scheme cache."""
    return container.admin_service.approve_scheme(scheme_id=scheme_id, approved_by=user.user_id)
