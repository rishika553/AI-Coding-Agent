from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib import error, request

LOGGER = logging.getLogger(__name__)


class LLMClientError(RuntimeError):
    """Raised when the configured LLM client cannot complete a request."""


class LLMClient(Protocol):
    """Provider-neutral interface used by the modifier."""

    @property
    def enabled(self) -> bool: ...

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str: ...


@dataclass(slots=True)
class OpenAICompatibleConfig:
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    timeout: int = 90
    extra_headers: dict[str, str] = field(default_factory=dict)


class OpenAICompatibleLLMClient:
    """Single interface for OpenAI-compatible APIs, including Grok and Gemini."""

    def __init__(self, config: OpenAICompatibleConfig) -> None:
        self.config = config

    @property
    def enabled(self) -> bool:
        return bool(self.config.api_key and self.config.model and self.config.base_url)

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        if not self.enabled:
            raise LLMClientError("LLM client is not configured with api key, model, and base_url.")

        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=data,
            headers=self._build_headers(),
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.config.timeout) as response:
                body = response.read().decode("utf-8")
        except error.URLError as exc:
            raise LLMClientError(f"LLM request failed: {exc}") from exc

        try:
            payload = json.loads(body)
            choice = payload["choices"][0]
            message = choice["message"]
            content = message.get("content", "")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise LLMClientError("Unable to parse LLM response.") from exc

        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    parts.append(str(part.get("text", "")))
                elif isinstance(part, str):
                    parts.append(part)
            content = "".join(parts)

        text = str(content).strip()
        if not text:
            raise LLMClientError("LLM response was empty.")
        return text

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        headers.update(self.config.extra_headers)
        return headers


def build_llm_client(
    *,
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout: int = 90,
) -> OpenAICompatibleLLMClient:
    """Create a provider-neutral client from explicit arguments and environment variables."""

    resolved_provider = _resolve_provider(provider)
    resolved_api_key = (
        api_key
        or os.getenv("LLM_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("GROK_API_KEY")
        or os.getenv("XAI_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or ""
    ).strip()
    resolved_model = (model or os.getenv("LLM_MODEL") or _default_model_for_provider(resolved_provider)).strip()
    resolved_base_url = (base_url or os.getenv("LLM_BASE_URL") or _default_base_url_for_provider(resolved_provider)).strip()

    return OpenAICompatibleLLMClient(
        OpenAICompatibleConfig(
            api_key=resolved_api_key,
            model=resolved_model,
            base_url=resolved_base_url,
            timeout=timeout,
            extra_headers=_extra_headers_for_provider(resolved_provider),
        )
    )


def _resolve_provider(provider: str | None) -> str:
    raw = (provider or os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    if raw != "auto":
        return raw
    if os.getenv("GROK_API_KEY") or os.getenv("XAI_API_KEY"):
        return "grok"
    if os.getenv("GEMINI_API_KEY"):
        return "gemini"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return "openai"


def _default_base_url_for_provider(provider: str) -> str:
    if provider == "grok":
        return "https://api.x.ai/v1"
    if provider == "gemini":
        return "https://generativelanguage.googleapis.com/v1beta/openai/"
    return "https://api.openai.com/v1"


def _default_model_for_provider(provider: str) -> str:
    if provider == "grok":
        return os.getenv("GROK_MODEL", "grok-4.5")
    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    return os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def _extra_headers_for_provider(provider: str) -> dict[str, str]:
    if provider == "gemini":
        return {}
    return {}

