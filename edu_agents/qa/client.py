from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

import requests

from ..knowledge_base import read_api_config
from .models import ChatConfig, QaError


class OpenAIChatClient:
    def __init__(self, config: ChatConfig, timeout: float = 180.0, max_retries: int = 3) -> None:
        self.config = config
        self.timeout = timeout
        self.max_retries = max_retries

    def chat(self, model: str, messages: list[dict[str, Any]], temperature: float = 0.0) -> str:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    f"{self.config.api_base}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={"model": model, "messages": messages, "temperature": temperature},
                    timeout=self.timeout,
                )
                if response.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries:
                    time.sleep(_retry_delay(response, attempt))
                    continue
                if response.status_code >= 400:
                    raise QaError(f"Chat request failed with HTTP {response.status_code}")
                return str(response.json()["choices"][0]["message"]["content"])
            except requests.RequestException as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    raise QaError(f"Chat request failed: {exc.__class__.__name__}") from exc
                time.sleep(_retry_delay(None, attempt))
        raise QaError(f"Chat request failed: {last_error}")


def read_chat_config(path: Path) -> ChatConfig:
    api_config = read_api_config(path)
    if api_config is None:
        raise QaError(f"API config is missing or incomplete: {path}")
    return ChatConfig(
        api_base=api_config.api_base,
        api_key=api_config.api_key,
        models=_split_models(api_config.model),
    )


def create_client(api_file: Path, timeout: float) -> OpenAIChatClient:
    return OpenAIChatClient(read_chat_config(api_file), timeout=timeout)


def _retry_delay(response: requests.Response | None, attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return max(1.0, float(retry_after))
            except ValueError:
                pass
    return min(30.0, 2.0**attempt)


def _split_models(value: str) -> tuple[str, ...]:
    models = tuple(model.strip() for model in re.split(r"[,，]", value) if model.strip())
    if not models:
        raise QaError("No chat models found in API config")
    return models
