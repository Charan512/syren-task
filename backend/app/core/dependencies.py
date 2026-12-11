"""FastAPI dependency providers for store, cache, services, and demo RBAC/RLS auth."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from fastapi import Depends, Header, Request

from app.agents.llm_client import GeminiClient
from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.repositories.cache import TTLCache
from app.repositories.store import StoreRepository
from app.services.admin_service import AdminSchemeService
from app.services.manager_service import ManagerService
from app.services.order_service import OrderService
from app.services.qa_service import QAService
from app.services.visit_planner import VisitPlannerService


@dataclass
class AuthContext:
    """Verified user claims simulating decoded JWT claims."""

    user_id: str
    name: str
    role: str
    territory_id: str
    territory_ids: List[str]
    region: str
    beat_size: int
    preferred_lang: str


class AppContainer:
    """Application-scoped dependency container initialized during FastAPI lifespan."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = StoreRepository(
            database_url=settings.database_url,
            use_in_memory=settings.use_in_memory_db,
        )
        self.cache = TTLCache(default_ttl_seconds=3600)
        self.gemini_client = (
            GeminiClient(
                api_key=settings.google_api_key,
                model=settings.gemini_model,
                timeout_seconds=settings.llm_timeout_seconds,
            )
            if settings.is_live_llm_enabled
            else None
        )
        self.visit_planner = VisitPlannerService(
            store=self.store,
            cache=self.cache,
            today_str=settings.demo_today,
        )
        self.order_service = OrderService(
            store=self.store,
            cache=self.cache,
            today_str=settings.demo_today,
        )
        self.manager_service = ManagerService(store=self.store)
        self.admin_service = AdminSchemeService(store=self.store, cache=self.cache)
        self.qa_service = QAService(
            store=self.store,
            cache=self.cache,
            today_str=settings.demo_today,
            gemini_client=self.gemini_client,
        )


def get_container(request: Request) -> AppContainer:
    """Retrieve (or lazily initialize) AppContainer from FastAPI app state."""
    container = getattr(request.app.state, "container", None)
    if container is None:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        container = AppContainer(settings)
        request.app.state.container = container
    return container


def get_current_user(
    request: Request,
    x_demo_user_id: Optional[str] = Header(default=None, alias="X-Demo-User-Id"),
    x_demo_role: Optional[str] = Header(default=None, alias="X-Demo-Role"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> AuthContext:
    """Resolve and validate simulated JWT claims from headers."""
    container = get_container(request)
    user_id = (x_demo_user_id or "").strip()

    if not user_id and authorization:
        parts = authorization.strip().split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            user_id = parts[1].strip()

    if not user_id:
        # Default to REP_101 only when no explicit user header is supplied (for smoke curls)
        if x_demo_role and x_demo_role.strip().lower() in ("manager", "admin"):
            role_default = {"manager": "MGR_01", "admin": "ADM_01"}[x_demo_role.strip().lower()]
            user_id = role_default
        else:
            user_id = "REP_101"

    persona = container.store.get_persona(user_id)
    if not persona:
        raise UnauthorizedError(f"Unknown demo user: {user_id}", {"user_id": user_id})

    if x_demo_role and x_demo_role.strip().lower() != persona["role"]:
        raise ForbiddenError(
            "Role header does not match user persona",
            {"user_id": user_id, "claimed_role": x_demo_role, "actual_role": persona["role"]},
        )

    return AuthContext(
        user_id=persona["user_id"],
        name=persona["name"],
        role=persona["role"],
        territory_id=persona["territory_id"],
        territory_ids=persona["territory_ids"],
        region=persona["region"],
        beat_size=persona["beat_size"],
        preferred_lang=persona["preferred_lang"],
    )


def require_rep(user: AuthContext = Depends(get_current_user)) -> AuthContext:
    """Enforce that the caller has the sales rep role."""
    if user.role != "rep":
        raise ForbiddenError("Only sales reps have personal daily visit plans")
    return user


def require_manager_or_admin(user: AuthContext = Depends(get_current_user)) -> AuthContext:
    """Enforce that the caller is a territory manager or admin."""
    if user.role not in ("manager", "admin"):
        raise ForbiddenError("Manager or Admin role required")
    return user


def require_admin(user: AuthContext = Depends(get_current_user)) -> AuthContext:
    """Enforce that the caller has the Trade Marketing admin role."""
    if user.role != "admin":
        raise ForbiddenError("Admin role required")
    return user
