from __future__ import annotations

import json
from pathlib import Path

from .constants import DEFAULT_DATASET_PATH
from .models import QaError, StudentQuestion


def load_questions(path: Path = DEFAULT_DATASET_PATH, limit: int | None = None) -> list[StudentQuestion]:
    if not path.exists():
        raise QaError(f"Question dataset does not exist: {path}")

    questions: list[StudentQuestion] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            questions.append(
                StudentQuestion(
                    id=str(item["id"]),
                    subject=str(item["subject"]),
                    video_title=str(item["video_title"]),
                    knowledge_point=str(item["knowledge_point"]),
                    question=str(item["question"]),
                    expected_query=str(item["expected_query"]),
                )
            )
    return questions[:limit] if limit is not None else questions
