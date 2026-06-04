from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def append_jsonl(path: Path, item: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True))
        handle.write("\n")


def write_jsonl(path: Path, items: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for item in items:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True))
            handle.write("\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    items = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                items.append(json.loads(line))
    return items


def result_key(*parts: str) -> str:
    return "|".join(parts)


def completed_keys(path: Path, fields: tuple[str, ...]) -> set[str]:
    completed: set[str] = set()
    for item in read_jsonl(path):
        if item.get("status") == "error":
            continue
        values = [str(item.get(field, "")) for field in fields]
        if all(values):
            completed.add(result_key(*values))
    return completed


def load_latest_answers(paths: list[Path]) -> dict[tuple[str, str], dict[str, Any]]:
    answers: dict[tuple[str, str], dict[str, Any]] = {}
    for path in paths:
        for item in read_jsonl(path):
            if item.get("status") == "error":
                continue
            answers[(str(item.get("question_id")), str(item.get("system")))] = item
    return answers
