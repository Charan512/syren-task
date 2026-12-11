"""Optional live Gemini Flash REST client with bounded timeout and safe fallback."""
from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


class GeminiClient:
    """Thin async client for Gemini generateContent API with timeout & single retry."""

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite", timeout_seconds: float = 10.0) -> None:
        self._api_key = api_key.strip()
        self._model = model
        self._timeout = timeout_seconds

    async def polish_grounded_reply(
        self,
        *,
        user_query: str,
        target_lang: str,
        deterministic_reply: str,
        grounded_json: str,
    ) -> Optional[str]:
        """Ask Gemini to rephrase deterministic_reply naturally while preserving all numbers."""
        if not self._api_key:
            return None

        lang_name = {"en": "English", "te": "Telugu", "hi": "Hindi"}.get(target_lang, "English")
        prompt = (
            f"You are FreshFizz Smart Sales Assistant. Rewrite the draft reply naturally in {lang_name} "
            "for a field sales rep. STRICT RULES: "
            "1) Do NOT add, change, or round ANY number, percentage, quantity, rupee amount, or date. "
            "2) Keep exact English SKU names and scheme IDs. "
            "3) Rely ONLY on the verified JSON below.\n\n"
            f"User query: {user_query}\n"
            f"Verified JSON: {grounded_json}\n"
            f"Draft reply: {deterministic_reply}\n"
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600},
        }

        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(
                        url,
                        headers={"x-goog-api-key": self._api_key},
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts") or []
                        text = "".join(p.get("text", "") for p in parts).strip()
                        if text:
                            return text
            except Exception as exc:
                logger.warning(
                    "Gemini request failed, attempt=%d: %s",
                    attempt + 1,
                    str(exc),
                )
                if attempt == 0:
                    await asyncio.sleep(0.25)
        return None
