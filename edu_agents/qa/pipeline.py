from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from .agents import baseline_answer, ours_answer
from .dataset import load_questions
from .models import LLMClient, StudentQuestion
from .persistence import append_jsonl, completed_keys, result_key
from .utils import now_iso, safe_call


def run_baseline(
    client: LLMClient,
    model: str,
    dataset_path: Path,
    output_path: Path,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    questions = load_questions(dataset_path, limit)
    completed = completed_keys(output_path, ("question_id", "system", "model"))
    results = []
    for question in questions:
        if result_key(question.id, "baseline", model) in completed:
            continue
        record = safe_call(lambda question=question: baseline_answer(client, model, question))
        record.update(_base_answer_record(question, "baseline", model))
        append_jsonl(output_path, record)
        results.append(record)
    return results


def run_ours(
    client: LLMClient,
    model: str,
    dataset_path: Path,
    output_path: Path,
    index_path: Path,
    segments_path: Path,
    limit: int | None = None,
    hit_limit: int = 3,
    neighbor_window: int = 1,
) -> list[dict[str, Any]]:
    questions = load_questions(dataset_path, limit)
    completed = completed_keys(output_path, ("question_id", "system", "model"))
    results = []
    for question in questions:
        if result_key(question.id, "ours", model) in completed:
            continue
        record = safe_call(
            lambda question=question: ours_answer(
                client,
                model,
                question,
                index_path,
                segments_path,
                hit_limit,
                neighbor_window,
            )
        )
        record.update(_base_answer_record(question, "ours", model))
        append_jsonl(output_path, record)
        results.append(record)
    return results


def _base_answer_record(question: StudentQuestion, system: str, model: str) -> dict[str, Any]:
    return {
        "key": result_key(question.id, system, model),
        "question_id": question.id,
        "system": system,
        "model": model,
        "question": asdict(question),
        "created_at": now_iso(),
    }
