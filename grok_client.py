from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any
from urllib import error, request

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class GrokInsight:
    opportunities: list[str] = field(default_factory=list)
    plan_steps: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class GrokClient:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        model: str | None = None,
        base_url: str = "https://api.x.ai/v1",
        timeout: int = 60,
    ) -> None:
        self.api_key = (api_key or os.getenv("GROK_API_KEY") or os.getenv("XAI_API_KEY") or "").strip()
        self.model = (model or os.getenv("GROK_MODEL") or "grok-4.5").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def analyze_repository(self, *, request_text: str, repository_overview: str, analysis_summary: str) -> GrokInsight:
        if not self.enabled:
            return GrokInsight()

        prompt = f"""
You are helping improve a software repository.
Return only valid JSON with these keys:
- opportunities: array of short strings
- plan_steps: array of short strings
- notes: array of short strings

User request:
{request_text}

Repository overview:
{repository_overview}

Local analysis:
{analysis_summary}

Focus on practical improvements that preserve existing behavior.
""".strip()

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a precise coding assistant that returns only JSON when asked."},
                {"role": "user", "content": prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except error.URLError as exc:
            LOGGER.warning("Grok request failed: %s", exc)
            return GrokInsight()

        try:
            payload = json.loads(body)
            content = payload["choices"][0]["message"].get("content", "")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            LOGGER.warning("Unable to parse Grok response")
            return GrokInsight()

        parsed = self._parse_json_content(content)
        return GrokInsight(
            opportunities=self._string_list(parsed.get("opportunities")),
            plan_steps=self._string_list(parsed.get("plan_steps")),
            notes=self._string_list(parsed.get("notes")),
        )

    def _parse_json_content(self, content: str) -> dict[str, Any]:
        stripped = content.strip()
        if stripped.startswith("```"):
            stripped = stripped.strip("`")
            if stripped.lower().startswith("json"):
                stripped = stripped[4:]
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            start = stripped.find("{")
            end = stripped.rfind("}")
            if start >= 0 and end > start:
                try:
                    return json.loads(stripped[start : end + 1])
                except json.JSONDecodeError:
                    return {}
            return {}

    def _string_list(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        result: list[str] = []
        for item in value:
            text = str(item).strip()
            if text and text not in result:
                result.append(text)
        return result

