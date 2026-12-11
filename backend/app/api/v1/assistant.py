"""Multilingual assistant router for POST /api/v1/assistant/query."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import AppContainer, AuthContext, get_container, get_current_user
from app.schemas.assistant import AssistantQueryRequest, AssistantQueryResponse

router = APIRouter(prefix="/api/v1/assistant", tags=["assistant"])


@router.post("/query", response_model=AssistantQueryResponse)
async def query_assistant(
    req: AssistantQueryRequest,
    user: AuthContext = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> AssistantQueryResponse:
    """Run RLS-enforced, grounded multilingual Q&A assistant."""
    return await container.qa_service.answer_query(
        user_id=user.user_id,
        user_role=user.role,
        territory_ids=user.territory_ids,
        req=req,
    )
