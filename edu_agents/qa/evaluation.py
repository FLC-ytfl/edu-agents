from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .agents import format_question
from .constants import SCORE_DIMENSIONS
from .dataset import load_questions
from .models import ContextSegment, LLMClient, QaError, StudentQuestion
from .persistence import append_jsonl, completed_keys, load_latest_answers, read_jsonl, result_key, write_jsonl
from .prompts import JUDGE_SYSTEM_PROMPT
from .retrieval import format_context, retrieve_context
from .utils import now_iso, parse_json_object, public_error


def run_judge(
    client: LLMClient,
    judge_models: Iterable[str],
    dataset_path: Path,
    baseline_path: Path,
    ours_path: Path,
    output_path: Path,
    summary_path: Path,
    index_path: Path,
    segments_path: Path,
    limit: int | None = None,
    hit_limit: int = 3,
    neighbor_window: int = 1,
) -> dict[str, Any]:
    questions = load_questions(dataset_path, limit)
    answers = load_latest_answers([baseline_path, ours_path])
    completed = completed_keys(output_path, ("question_id", "system", "answer_model", "judge_model"))

    for question in questions:
        reference = retrieve_context(
            index_path,
            segments_path,
            [question.expected_query, question.question],
            hit_limit=hit_limit,
            neighbor_window=neighbor_window,
        )
        for system in ("baseline", "ours"):
            answer = answers.get((question.id, system))
            for judge_model in judge_models:
                answer_model = str(answer.get("model", "")) if answer else ""
                if result_key(question.id, system, answer_model, judge_model) in completed:
                    continue
                if not answer or answer.get("status") == "error":
                    record = _judge_error_record(question, system, answer_model, judge_model, "Missing successful answer")
                else:
                    try:
                        record = _judge_answer(client, judge_model, question, answer, reference)
                    except Exception as exc:
                        record = _judge_error_record(question, system, answer_model, judge_model, str(exc))
                    else:
                        record.update(
                            {
                                "key": result_key(question.id, system, answer_model, judge_model),
                                "question_id": question.id,
                                "system": system,
                                "answer_model": answer_model,
                                "judge_model": judge_model,
                                "created_at": now_iso(),
                            }
                        )
                append_jsonl(output_path, record)

    judgments = _compact_judgments(read_jsonl(output_path))
    write_jsonl(output_path, judgments)
    summary = summarize_judgments(judgments)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _compact_judgments(judgments: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    items = list(judgments)
    answered = {
        (str(item.get("question_id") or ""), str(item.get("system") or ""), str(item.get("judge_model") or ""))
        for item in items
        if item.get("answer_model")
    }
    compacted: dict[str, dict[str, Any]] = {}
    for item in items:
        answer_key = (str(item.get("question_id") or ""), str(item.get("system") or ""), str(item.get("judge_model") or ""))
        if not item.get("answer_model") and answer_key in answered:
            continue
        key = str(item.get("key") or "")
        if not key:
            continue
        previous = compacted.get(key)
        if previous is None or previous.get("status") != "ok" or item.get("status") == "ok":
            compacted[key] = item
    return list(compacted.values())


def summarize_judgments(judgments: Iterable[dict[str, Any]]) -> dict[str, Any]:
    buckets: dict[str, list[dict[str, float]]] = {}
    for item in judgments:
        if item.get("status") != "ok":
            continue
        system = str(item.get("system", ""))
        scores = item.get("scores")
        if not isinstance(scores, dict):
            continue
        normalized = {dimension: float(scores[dimension]) for dimension in SCORE_DIMENSIONS if dimension in scores}
        if len(normalized) != len(SCORE_DIMENSIONS):
            continue
        normalized["overall"] = sum(normalized.values()) / len(SCORE_DIMENSIONS)
        buckets.setdefault(system, []).append(normalized)

    systems: dict[str, Any] = {}
    for system, scores in buckets.items():
        systems[system] = {
            "count": len(scores),
            "averages": {
                dimension: round(sum(item[dimension] for item in scores) / len(scores), 3)
                for dimension in (*SCORE_DIMENSIONS, "overall")
            },
        }
    return {"generated_at": now_iso(), "systems": systems}


def _judge_answer(
    client: LLMClient,
    judge_model: str,
    question: StudentQuestion,
    answer_record: dict[str, Any],
    reference: list[ContextSegment],
) -> dict[str, Any]:
    content = _request_judge_content(client, judge_model, question, answer_record, reference, strict_retry=False)
    result = _parse_judge_result(content)
    if result is None:
        content = _request_judge_content(client, judge_model, question, answer_record, reference, strict_retry=True)
        result = _parse_judge_result(content)
    if result is None:
        raise QaError("Judge response did not include a scores object")
    return result


def _request_judge_content(
    client: LLMClient,
    judge_model: str,
    question: StudentQuestion,
    answer_record: dict[str, Any],
    reference: list[ContextSegment],
    strict_retry: bool,
) -> str:
    system_prompt = JUDGE_SYSTEM_PROMPT
    user_prompt = (
        f"Question:\n{format_question(question)}\n\n"
        f"Reference video context:\n{format_context(reference)}\n\n"
        f"Answer to score:\n{answer_record.get('answer', '')}"
    )
    if strict_retry:
        system_prompt = (
            f"{JUDGE_SYSTEM_PROMPT}\n\n"
            "上一次输出不可解析。现在只能输出一个 JSON 对象；"
            "第一层必须只有 scores 和 reason。"
        )
        user_prompt = f"{user_prompt}\n\n只输出合法 JSON，不要输出 <think>、Markdown 或自然语言解释。"
    return client.chat(
        judge_model,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )


def _parse_judge_result(content: str) -> dict[str, Any] | None:
    parsed = parse_json_object(content)
    raw_scores = _extract_scores(parsed, content)
    if not isinstance(raw_scores, dict):
        return None
    return {
        "status": "ok",
        "scores": {dimension: _score(raw_scores.get(dimension)) for dimension in SCORE_DIMENSIONS},
        "reason": str(parsed.get("reason") or parsed.get("rationale") or ""),
    }


def _extract_scores(parsed: dict[str, Any], content: str) -> dict[str, Any] | None:
    raw_scores = parsed.get("scores")
    if isinstance(raw_scores, dict):
        return raw_scores
    raw_score = parsed.get("score")
    if isinstance(raw_score, dict):
        return raw_score
    if all(dimension in parsed for dimension in SCORE_DIMENSIONS):
        return parsed

    scores: dict[str, float] = {}
    for dimension in SCORE_DIMENSIONS:
        pattern = rf'"?{re.escape(dimension)}"?\s*[:：]\s*([0-9]+(?:\.[0-9]+)?)'
        match = re.search(pattern, content)
        if not match:
            return None
        scores[dimension] = float(match.group(1))
    return scores


def _score(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise QaError(f"Invalid judge score: {value}") from exc
    return max(1.0, min(10.0, number))


def _judge_error_record(
    question: StudentQuestion,
    system: str,
    answer_model: str,
    judge_model: str,
    error: str,
) -> dict[str, Any]:
    return {
        "key": result_key(question.id, system, answer_model, judge_model),
        "question_id": question.id,
        "system": system,
        "answer_model": answer_model,
        "judge_model": judge_model,
        "status": "error",
        "error": public_error(error),
        "created_at": now_iso(),
    }
