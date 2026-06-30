from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class AgentClientConfig:
    base_url: str
    api_key: str
    model: str
    timeout: float = 60.0


class AgentClient:
    """Small OpenAI-compatible chat client for the paper's networked Agent mode."""

    def __init__(self, config: AgentClientConfig | None = None) -> None:
        self.config = config or self.from_env()
        self.last_error: str | None = None

    @classmethod
    def from_env(cls) -> AgentClientConfig:
        return AgentClientConfig(
            base_url=os.getenv("NEST_AGENT_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            api_key=os.getenv("NEST_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("NEST_AGENT_MODEL", "gpt-4o"),
            timeout=float(os.getenv("NEST_AGENT_TIMEOUT", "60")),
        )

    @property
    def available(self) -> bool:
        return bool(self.config.api_key and self.config.model and self.config.base_url)

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> dict[str, Any] | None:
        if not self.available:
            self.last_error = "Agent mode requested, but no NEST_AGENT_API_KEY or OPENAI_API_KEY is configured."
            return None

        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
            response_payload = json.loads(body)
            content = response_payload["choices"][0]["message"]["content"]
            return json.loads(content)
        except (KeyError, json.JSONDecodeError, urllib.error.URLError, TimeoutError) as exc:
            self.last_error = f"Agent request failed: {exc}"
            return None
