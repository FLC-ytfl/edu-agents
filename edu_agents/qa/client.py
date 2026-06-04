from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import requests

from ..knowledge_base import read_api_config
from .models import ChatConfig, QaError


class OpenAIChatClient:
    def __init__(self, config: ChatConfig, timeout: float = 180.0) -> None:
        self.config = config
        self.timeout = timeout

    def chat(self, model: str, messages: list[dict[str, Any]], temperature: float = 0.0) -> str:
        response = requests.post(
            f"{self.config.api_base}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            json={"model": model, "messages": messages, "temperature": temperature},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return str(response.json()["choices"][0]["message"]["content"])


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


def _split_models(value: str) -> tuple[str, ...]:
    models = tuple(model.strip() for model in re.split(r"[,，]", value) if model.strip())
    if not models:
        raise QaError("No chat models found in API config")
    return models
