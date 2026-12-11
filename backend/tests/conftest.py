"""Pytest fixtures providing isolated in-memory FastAPI TestClient instances."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def client() -> TestClient:
    """Create an isolated TestClient backed by an in-memory SQLite database."""
    settings = Settings(
        use_in_memory_db=True,
        database_url="sqlite:///:memory:",
        mock_llm=True,
        google_api_key="",
        demo_today="2026-12-11",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as test_client:
        yield test_client
