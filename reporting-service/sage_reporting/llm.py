"""LLMProvider: the only place that knows how to call a language model (SDD 4.13)."""

from dataclasses import dataclass
from typing import Protocol

import httpx

from sage_reporting import config


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None


class LLMProvider(Protocol):
    model: str

    def complete(self, instructions: str, data: str) -> Completion: ...


class ChatCompletionsProvider:
    """Works with every service that offers the "chat completions" API, for example Azure OpenAI."""

    def __init__(self, base_url: str, api_key: str, model: str, transport: httpx.BaseTransport | None = None) -> None:
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}", "api-key": api_key}  # Azure reads "api-key"
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"), headers=headers, timeout=config.LLM_TIMEOUT_SECONDS, transport=transport
        )

    def complete(self, instructions: str, data: str) -> Completion:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": data}],
            "response_format": {"type": "json_object"},
        }
        answer = self._client.post("/chat/completions", json=body)
        answer.raise_for_status()
        result = answer.json()
        usage = result.get("usage") or {}
        return Completion(
            result["choices"][0]["message"]["content"], usage.get("prompt_tokens"), usage.get("completion_tokens")
        )


def provider_from_settings() -> LLMProvider | None:
    if config.LLM_BASE_URL and config.LLM_API_KEY and config.LLM_MODEL:
        return ChatCompletionsProvider(config.LLM_BASE_URL, config.LLM_API_KEY, config.LLM_MODEL)
    return None
