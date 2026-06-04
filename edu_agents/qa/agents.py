from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import ContextSegment, LLMClient, StudentQuestion
from .prompts import ANALYST_SYSTEM_PROMPT, BASELINE_SYSTEM_PROMPT, INSPECTOR_SYSTEM_PROMPT, LOCATOR_SYSTEM_PROMPT, TUTOR_SYSTEM_PROMPT
from .retrieval import format_context, retrieve_context
from .utils import ensure_list, parse_json_object


def baseline_answer(client: LLMClient, model: str, question: StudentQuestion) -> dict[str, Any]:
    content = client.chat(
        model,
        [
            {"role": "system", "content": BASELINE_SYSTEM_PROMPT},
            {"role": "user", "content": format_question(question)},
        ],
        temperature=0.2,
    )
    return {"status": "ok", "answer": content, "trace": {"prompt": "baseline_direct"}}


def ours_answer(
    client: LLMClient,
    model: str,
    question: StudentQuestion,
    index_path: Path,
    segments_path: Path,
    hit_limit: int,
    neighbor_window: int,
) -> dict[str, Any]:
    analysis = analyze_question(client, model, question)
    candidates = retrieve_context(
        index_path,
        segments_path,
        analysis_queries(question, analysis),
        hit_limit=hit_limit,
        neighbor_window=neighbor_window,
    )
    locator = locate_segments(client, model, question, analysis, candidates)
    selected = select_context(candidates, locator)
    draft = tutor_answer(client, model, question, selected)
    inspection = inspect_answer(client, model, question, selected, draft["answer"])
    final_answer = draft["answer"]
    revision: dict[str, Any] | None = None
    final_inspection = inspection
    status = "ok"

    if not inspection.get("passed", False):
        revision = tutor_answer(client, model, question, selected, inspection.get("revision_instructions", ""))
        final_answer = revision["answer"]
        final_inspection = inspect_answer(client, model, question, selected, final_answer)
        if not final_inspection.get("passed", False):
            final_answer = conservative_answer(question, selected)
            status = "conservative"

    return {
        "status": status,
        "answer": final_answer,
        "trace": {
            "analysis": analysis,
            "retrieval": [asdict(segment) for segment in candidates],
            "locator": locator,
            "draft": draft,
            "inspection": inspection,
            "revision": revision,
            "final_inspection": final_inspection,
        },
    }


def analyze_question(client: LLMClient, model: str, question: StudentQuestion) -> dict[str, Any]:
    content = client.chat(
        model,
        [
            {"role": "system", "content": ANALYST_SYSTEM_PROMPT},
            {"role": "user", "content": format_question(question)},
        ],
        temperature=0.0,
    )
    parsed = parse_json_object(content)
    return {
        "raw": content,
        "subject": str(parsed.get("subject") or question.subject),
        "knowledge_points": ensure_list(parsed.get("knowledge_points")) or [question.knowledge_point],
        "confusion_type": str(parsed.get("confusion_type") or "概念理解"),
        "search_queries": ensure_list(parsed.get("search_queries")),
    }


def locate_segments(
    client: LLMClient,
    model: str,
    question: StudentQuestion,
    analysis: dict[str, Any],
    candidates: list[ContextSegment],
) -> dict[str, Any]:
    if not candidates:
        return {"selected_segment_ids": [], "grounding_summary": "未检索到可用片段。", "raw": ""}
    content = client.chat(
        model,
        [
            {"role": "system", "content": LOCATOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Question:\n{format_question(question)}\n\n"
                    f"Analysis:\n{json.dumps(analysis, ensure_ascii=False)}\n\n"
                    f"Candidate segments:\n{format_context(candidates)}"
                ),
            },
        ],
        temperature=0.0,
    )
    parsed = parse_json_object(content)
    selected_ids = [value for value in ensure_list(parsed.get("selected_segment_ids")) if isinstance(value, str)]
    if not selected_ids:
        selected_ids = [segment.segment_id for segment in candidates[: min(5, len(candidates))]]
    return {
        "raw": content,
        "selected_segment_ids": selected_ids,
        "grounding_summary": str(parsed.get("grounding_summary") or ""),
    }


def tutor_answer(
    client: LLMClient,
    model: str,
    question: StudentQuestion,
    context: list[ContextSegment],
    revision_instructions: str = "",
) -> dict[str, Any]:
    content = client.chat(
        model,
        [
            {"role": "system", "content": TUTOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Question:\n{format_question(question)}\n\n"
                    f"Video context:\n{format_context(context)}\n\n"
                    f"Revision instructions:\n{revision_instructions or '无'}"
                ),
            },
        ],
        temperature=0.2,
    )
    parsed = parse_json_object(content)
    return {
        "raw": content,
        "answer": str(parsed.get("answer") or content).strip(),
        "cited_segment_ids": ensure_list(parsed.get("cited_segment_ids")),
    }


def inspect_answer(
    client: LLMClient,
    model: str,
    question: StudentQuestion,
    context: list[ContextSegment],
    answer: str,
) -> dict[str, Any]:
    content = client.chat(
        model,
        [
            {"role": "system", "content": INSPECTOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Question:\n{format_question(question)}\n\n"
                    f"Video context:\n{format_context(context)}\n\n"
                    f"Answer:\n{answer}"
                ),
            },
        ],
        temperature=0.0,
    )
    parsed = parse_json_object(content)
    return {
        "raw": content,
        "passed": bool(parsed.get("passed")),
        "issues": ensure_list(parsed.get("issues")),
        "revision_instructions": str(parsed.get("revision_instructions") or ""),
    }


def analysis_queries(question: StudentQuestion, analysis: dict[str, Any]) -> list[str]:
    queries = [str(query) for query in analysis.get("search_queries", []) if str(query).strip()]
    queries.extend([question.expected_query, question.knowledge_point, question.question])
    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        if query not in seen:
            deduped.append(query)
            seen.add(query)
    return deduped


def select_context(candidates: list[ContextSegment], locator: dict[str, Any]) -> list[ContextSegment]:
    selected_ids = set(locator.get("selected_segment_ids") or [])
    if not selected_ids:
        return candidates[:8]
    selected = [segment for segment in candidates if segment.segment_id in selected_ids]
    return selected or candidates[:8]


def conservative_answer(question: StudentQuestion, context: list[ContextSegment]) -> str:
    if not context:
        return (
            "我没有从视频知识库中找到足够可靠的片段。你可以先把问题拆成一个更小的判断："
            f"它在问“{question.knowledge_point}”的定义、条件，还是例子？"
        )
    first = context[0]
    return (
        "我只能依据当前检索到的视频片段给你一个保守提示。"
        f"请先回到《{first.title}》约 {first.start:.1f}-{first.end:.1f} 秒的位置，"
        "观察老师先强调了哪个条件；再想一想：如果这个条件改变，结论还会成立吗？"
    )


def format_question(question: StudentQuestion) -> str:
    return (
        f"id: {question.id}\n"
        f"subject: {question.subject}\n"
        f"video_title: {question.video_title}\n"
        f"knowledge_point: {question.knowledge_point}\n"
        f"question: {question.question}"
    )
