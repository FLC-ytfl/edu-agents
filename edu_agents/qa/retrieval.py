from __future__ import annotations

from ..knowledge_base import PipelineError, SegmentRecord, load_jsonl, search_index
from .models import ContextSegment


def retrieve_context(
    index_path,
    segments_path,
    queries,
    hit_limit: int = 3,
    neighbor_window: int = 1,
    max_segments: int = 12,
) -> list[ContextSegment]:
    hits: list[dict] = []
    seen_hits: set[str] = set()
    for query in queries:
        query = str(query).strip()
        if not query:
            continue
        try:
            for row in search_index(index_path, query, hit_limit):
                segment_id = str(row["segment_id"])
                if segment_id not in seen_hits:
                    hits.append(row)
                    seen_hits.add(segment_id)
        except PipelineError:
            continue

    if not hits:
        return []

    records = load_jsonl(segments_path)
    if not records:
        return [_context_from_row(hit) for hit in hits[:max_segments]]

    records_by_id = {record.segment_id: record for record in records}
    groups: dict[str, list[SegmentRecord]] = {}
    for record in records:
        groups.setdefault(record.video_id, []).append(record)
    for group in groups.values():
        group.sort(key=lambda item: (item.start, item.end, item.segment_id))

    positions = {
        record.segment_id: (group, index)
        for group in groups.values()
        for index, record in enumerate(group)
    }
    score_by_id = {str(hit["segment_id"]): float(hit.get("score") or 0.0) for hit in hits}

    selected: list[ContextSegment] = []
    selected_ids: set[str] = set()
    for hit in hits:
        hit_id = str(hit["segment_id"])
        record = records_by_id.get(hit_id)
        if record is None or hit_id not in positions:
            _append_context(selected, selected_ids, _context_from_row(hit), max_segments)
            continue

        group, index = positions[hit_id]
        start = max(0, index - neighbor_window)
        end = min(len(group), index + neighbor_window + 1)
        for neighbor in group[start:end]:
            _append_context(selected, selected_ids, _context_from_record(neighbor, score_by_id.get(neighbor.segment_id)), max_segments)
            if len(selected) >= max_segments:
                return selected

    return selected


def format_context(segments: list[ContextSegment], max_chars: int = 6000) -> str:
    lines: list[str] = []
    for segment in segments:
        lines.append(
            "\n".join(
                [
                    f"[{segment.segment_id}] {segment.subject}｜{segment.title}｜{segment.start:.1f}-{segment.end:.1f}s",
                    f"audio: {segment.corrected_text or segment.audio_text}",
                    f"visual: {segment.visual_text or '无'}",
                ]
            )
        )
    return "\n\n".join(lines)[:max_chars]


def _append_context(
    selected: list[ContextSegment],
    selected_ids: set[str],
    segment: ContextSegment,
    max_segments: int,
) -> None:
    if segment.segment_id in selected_ids or len(selected) >= max_segments:
        return
    selected.append(segment)
    selected_ids.add(segment.segment_id)


def _context_from_record(record: SegmentRecord, score: float | None = None) -> ContextSegment:
    return ContextSegment(
        segment_id=record.segment_id,
        video_id=record.video_id,
        subject=record.subject,
        title=record.title,
        start=record.start,
        end=record.end,
        audio_text=record.audio_text,
        corrected_text=record.corrected_text,
        visual_text=record.visual_text,
        frame_path=record.frame_path,
        score=score,
    )


def _context_from_row(row: dict) -> ContextSegment:
    return ContextSegment(
        segment_id=str(row["segment_id"]),
        video_id=str(row["video_id"]),
        subject=str(row["subject"]),
        title=str(row["title"]),
        start=float(row["start"]),
        end=float(row["end"]),
        audio_text=str(row["audio_text"]),
        corrected_text=str(row["corrected_text"]),
        visual_text=str(row["visual_text"]),
        frame_path=str(row["frame_path"]),
        score=float(row.get("score") or 0.0),
    )
