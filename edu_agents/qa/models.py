from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class QaError(RuntimeError):
    pass


class LLMClient(Protocol):
    def chat(self, model: str, messages: list[dict[str, Any]], temperature: float = 0.0) -> str:
        ...


@dataclass(frozen=True)
class ChatConfig:
    api_base: str
    api_key: str
    models: tuple[str, ...]


@dataclass(frozen=True)
class StudentQuestion:
    id: str
    subject: str
    video_title: str
    knowledge_point: str
    question: str
    expected_query: str


@dataclass(frozen=True)
class ContextSegment:
    segment_id: str
    video_id: str
    subject: str
    title: str
    start: float
    end: float
    audio_text: str
    corrected_text: str
    visual_text: str
    frame_path: str
    score: float | None = None

    @property
    def text(self) -> str:
        parts = [self.corrected_text or self.audio_text, self.visual_text]
        return "\n".join(part for part in parts if part)
