"""Client LLM. Interface minimale + implémentation pour API compatible OpenAI."""
from __future__ import annotations

from typing import Protocol

import httpx

from .config import ChatSettings


class LLMUnavailableError(Exception):
    """Le LLM est injoignable, en erreur ou a répondu de façon inexploitable."""


class LLMClient(Protocol):
    async def generate(self, messages: list[dict[str, str]], *, temperature: float, max_tokens: int) -> str: ...


class OpenAICompatibleClient:
    def __init__(self, settings: ChatSettings | None = None) -> None:
        self.s = settings or ChatSettings()

    async def generate(self, messages: list[dict[str, str]], *, temperature: float, max_tokens: int) -> str:
        url = self.s.llm_base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.s.llm_api_key:
            headers["Authorization"] = f"Bearer {self.s.llm_api_key}"
        payload = {
            "model": self.s.llm_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        try:
            async with httpx.AsyncClient(timeout=self.s.llm_timeout_s) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
            text = data["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
            raise LLMUnavailableError(str(exc)) from exc
        if not isinstance(text, str) or not text.strip():
            raise LLMUnavailableError("Réponse vide du LLM")
        return text.strip()
