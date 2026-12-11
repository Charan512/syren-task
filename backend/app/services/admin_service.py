"""Admin scheme circular HITL upload and approval service."""
from __future__ import annotations

from typing import List

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.repositories.cache import TTLCache
from app.repositories.store import StoreRepository
from app.schemas.admin import (
    AdminSchemesListResponse,
    SchemeApproveResponse,
    SchemeRuleDetail,
    SchemeUploadRequest,
    SchemeUploadResponse,
)


class AdminSchemeService:
    """Manages draft scheme uploads, HITL approvals, expiry, and cache purging."""

    def __init__(self, store: StoreRepository, cache: TTLCache) -> None:
        self._store = store
        self._cache = cache

    def list_schemes(self) -> AdminSchemesListResponse:
        """Return all schemes across draft, active, and expired states."""
        rows = self._store.list_schemes()
        return AdminSchemesListResponse(schemes=[SchemeRuleDetail(**row) for row in rows])

    def upload_draft(self, req: SchemeUploadRequest) -> SchemeUploadResponse:
        """Create a draft scheme rule & circular chunk pending admin approval."""
        if req.valid_from > req.valid_to:
            raise ValidationDomainError(
                code="INVALID_DATE_RANGE",
                message="valid_from must be on or before valid_to",
                details={"valid_from": req.valid_from, "valid_to": req.valid_to},
            )
        product = self._store.get_product_with_stock(req.sku_id)
        if not product:
            raise NotFoundError(f"SKU {req.sku_id} not found", {"sku_id": req.sku_id})

        created = self._store.create_draft_scheme(
            title=req.title,
            circular_id=req.circular_id,
            sku_id=req.sku_id,
            benefit_type=req.benefit_type,
            region=req.region,
            excluded_channels=req.excluded_channels,
            valid_from=req.valid_from,
            valid_to=req.valid_to,
            supersedes_scheme_id=req.supersedes_scheme_id,
            slabs=[s.model_dump() for s in req.slabs],
            circular_notes=req.circular_notes,
        )
        return SchemeUploadResponse(**created)

    def approve_scheme(self, scheme_id: str, approved_by: str) -> SchemeApproveResponse:
        """Approve a draft scheme, expire superseded version, and purge affected cache."""
        result = self._store.approve_draft_scheme(scheme_id=scheme_id, approved_by=approved_by)
        if result is None:
            raise NotFoundError("Draft scheme not found", {"scheme_id": scheme_id})

        region = result.get("region")
        prefixes: List[str] = ["visit_plan:"]
        if region and region != "All":
            prefixes.append(f"qa:{region}:")
            prefixes.append("qa:All:")
        else:
            prefixes.append("qa:")

        cleared_keys = self._cache.delete_by_prefix(prefixes)

        return SchemeApproveResponse(
            scheme_id=result["scheme_id"],
            status="active",
            expired_scheme_id=result["expired_scheme_id"],
            cache_cleared_keys=cleared_keys,
        )
