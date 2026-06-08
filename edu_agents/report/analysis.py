from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from edu_agents.qa.constants import JUDGE_MODELS, SCORE_DIMENSIONS
from edu_agents.qa.dataset import load_questions
from edu_agents.qa.persistence import read_jsonl
from edu_agents.qa.utils import now_iso


SYSTEMS = ("baseline", "ours")


def analyze_results(
    dataset_path: Path,
    baseline_path: Path,
    ours_path: Path,
    judgments_path: Path,
    judge_models: Iterable[str] = JUDGE_MODELS,
    failure_count: int = 5,
) -> dict[str, Any]:
    questions = load_questions(dataset_path)
    question_by_id = {item.id: item for item in questions}
    judge_model_list = tuple(judge_models)
    answer_status = _answer_status_by_slot(baseline_path, ours_path)
    judgment_by_slot = _compact_judgments_by_slot(read_jsonl(judgments_path))

    scores_by_slot: dict[tuple[str, str], list[dict[str, float]]] = defaultdict(list)
    coverage = {
        model: {"ok": 0, "error": 0, "missing": 0}
        for model in judge_model_list
    }
    errors = []

    for question in questions:
        for system in SYSTEMS:
            for judge_model in judge_model_list:
                slot = (question.id, system, judge_model)
                record = judgment_by_slot.get(slot)
                if record is None:
                    coverage[judge_model]["missing"] += 1
                    errors.append(_missing_record(question.id, system, judge_model, answer_status))
                    continue

                parsed = _parse_scores(record)
                if parsed is None:
                    coverage[judge_model]["error"] += 1
                    errors.append(_error_record(record))
                    continue

                coverage[judge_model]["ok"] += 1
                scores_by_slot[(question.id, system)].append(parsed)

    question_scores = [
        _question_score_row(question.id, question_by_id[question.id], scores_by_slot, errors)
        for question in questions
    ]
    system_summary = _system_summary(scores_by_slot)
    failure_cases = _failure_cases(question_scores, failure_count)
    regressions = [
        item for item in question_scores
        if item.get("delta_overall") is not None and item["delta_overall"] < 0
    ]

    successful = sum(model["ok"] for model in coverage.values())
    failed = sum(model["error"] for model in coverage.values())
    missing = sum(model["missing"] for model in coverage.values())

    return {
        "metadata": {
            "generated_at": now_iso(),
            "question_count": len(questions),
            "systems": list(SYSTEMS),
            "judge_models": list(judge_model_list),
            "score_dimensions": list(SCORE_DIMENSIONS),
            "failure_count": failure_count,
        },
        "system_summary": system_summary,
        "judge_coverage": coverage,
        "question_scores": question_scores,
        "failure_cases": failure_cases,
        "comparative_regressions": regressions,
        "limitations": {
            "expected_judgments": len(questions) * len(SYSTEMS) * len(judge_model_list),
            "successful_judgments": successful,
            "failed_judgments": failed,
            "missing_judgments": missing,
            "unresolved_judgments": failed + missing,
        },
    }


def write_analysis_artifacts(analysis: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "analysis_json": output_dir / "analysis.json",
        "question_scores_csv": output_dir / "question_scores.csv",
        "failure_cases_csv": output_dir / "failure_cases.csv",
        "summary_markdown": output_dir / "summary.md",
        "report_data_tex": output_dir / "report-data.tex",
    }
    paths["analysis_json"].write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_question_scores_csv(paths["question_scores_csv"], analysis["question_scores"])
    _write_failure_cases_csv(paths["failure_cases_csv"], analysis["failure_cases"])
    paths["summary_markdown"].write_text(_summary_markdown(analysis), encoding="utf-8")
    paths["report_data_tex"].write_text(_report_data_tex(analysis), encoding="utf-8")
    return {key: str(path) for key, path in paths.items()}


def _answer_status_by_slot(baseline_path: Path, ours_path: Path) -> dict[tuple[str, str], str]:
    slots: dict[tuple[str, str], str] = {}
    for system, path in (("baseline", baseline_path), ("ours", ours_path)):
        for item in read_jsonl(path):
            question_id = str(item.get("question_id") or "")
            if question_id:
                slots[(question_id, system)] = str(item.get("status") or "")
    return slots


def _compact_judgments_by_slot(records: list[dict[str, Any]]) -> dict[tuple[str, str, str], dict[str, Any]]:
    compacted: dict[tuple[str, str, str], dict[str, Any]] = {}
    for item in records:
        slot = (
            str(item.get("question_id") or ""),
            str(item.get("system") or ""),
            str(item.get("judge_model") or ""),
        )
        if not all(slot):
            continue
        previous = compacted.get(slot)
        if previous is None or previous.get("status") != "ok" or item.get("status") == "ok":
            compacted[slot] = item
    return compacted


def _parse_scores(record: dict[str, Any]) -> dict[str, float] | None:
    if record.get("status") != "ok":
        return None
    scores = record.get("scores")
    if not isinstance(scores, dict):
        return None
    parsed: dict[str, float] = {}
    for dimension in SCORE_DIMENSIONS:
        if dimension not in scores:
            return None
        try:
            parsed[dimension] = float(scores[dimension])
        except (TypeError, ValueError):
            return None
    parsed["overall"] = sum(parsed[dimension] for dimension in SCORE_DIMENSIONS) / len(SCORE_DIMENSIONS)
    return parsed


def _question_score_row(
    question_id: str,
    question: Any,
    scores_by_slot: dict[tuple[str, str], list[dict[str, float]]],
    errors: list[dict[str, Any]],
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "question_id": question_id,
        "subject": question.subject,
        "video_title": question.video_title,
        "knowledge_point": question.knowledge_point,
        "question": question.question,
    }
    for system in SYSTEMS:
        stats = _average_scores(scores_by_slot.get((question_id, system), []))
        row[system] = stats
        row[f"{system}_judge_count"] = stats["count"]
    baseline = row["baseline"].get("overall")
    ours = row["ours"].get("overall")
    row["delta_overall"] = round(ours - baseline, 3) if baseline is not None and ours is not None else None
    row["unresolved_judgments"] = sum(1 for item in errors if item["question_id"] == question_id)
    row["ours_weakest_dimension"] = _weakest_dimension(row["ours"])
    return row


def _system_summary(scores_by_slot: dict[tuple[str, str], list[dict[str, float]]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for system in SYSTEMS:
        values = [
            score
            for (question_id, slot_system), records in scores_by_slot.items()
            if slot_system == system
            for score in records
        ]
        summary[system] = _average_scores(values)
    return summary


def _average_scores(scores: list[dict[str, float]]) -> dict[str, Any]:
    if not scores:
        return {"count": 0, **{dimension: None for dimension in (*SCORE_DIMENSIONS, "overall")}}
    return {
        "count": len(scores),
        **{
            dimension: round(sum(item[dimension] for item in scores) / len(scores), 3)
            for dimension in (*SCORE_DIMENSIONS, "overall")
        },
    }


def _failure_cases(question_scores: list[dict[str, Any]], failure_count: int) -> list[dict[str, Any]]:
    candidates = [item for item in question_scores if item["ours"].get("overall") is not None]
    ranked = sorted(candidates, key=lambda item: (item["ours"]["overall"], item["delta_overall"] or 0))
    return [
        {
            "rank": index,
            "question_id": item["question_id"],
            "subject": item["subject"],
            "video_title": item["video_title"],
            "knowledge_point": item["knowledge_point"],
            "question": item["question"],
            "ours_overall": item["ours"]["overall"],
            "baseline_overall": item["baseline"]["overall"],
            "delta_overall": item["delta_overall"],
            "ours_weakest_dimension": item["ours_weakest_dimension"],
            "unresolved_judgments": item["unresolved_judgments"],
        }
        for index, item in enumerate(ranked[:failure_count], start=1)
    ]


def _weakest_dimension(stats: dict[str, Any]) -> str:
    values = {
        dimension: stats.get(dimension)
        for dimension in SCORE_DIMENSIONS
        if stats.get(dimension) is not None
    }
    if not values:
        return ""
    return min(values, key=lambda dimension: values[dimension])


def _missing_record(
    question_id: str,
    system: str,
    judge_model: str,
    answer_status: dict[tuple[str, str], str],
) -> dict[str, Any]:
    return {
        "question_id": question_id,
        "system": system,
        "judge_model": judge_model,
        "status": "missing",
        "answer_status": answer_status.get((question_id, system), ""),
        "error": "Missing judgment record",
    }


def _error_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "question_id": str(record.get("question_id") or ""),
        "system": str(record.get("system") or ""),
        "judge_model": str(record.get("judge_model") or ""),
        "status": str(record.get("status") or "error"),
        "answer_status": "",
        "error": str(record.get("error") or "Invalid or failed judgment"),
    }


def _write_question_scores_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "question_id",
        "subject",
        "video_title",
        "knowledge_point",
        "baseline_overall",
        "ours_overall",
        "delta_overall",
        "ours_weakest_dimension",
        "unresolved_judgments",
        "question",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in rows:
            writer.writerow({
                "question_id": item["question_id"],
                "subject": item["subject"],
                "video_title": item["video_title"],
                "knowledge_point": item["knowledge_point"],
                "baseline_overall": item["baseline"]["overall"],
                "ours_overall": item["ours"]["overall"],
                "delta_overall": item["delta_overall"],
                "ours_weakest_dimension": item["ours_weakest_dimension"],
                "unresolved_judgments": item["unresolved_judgments"],
                "question": item["question"],
            })


def _write_failure_cases_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "rank",
        "question_id",
        "subject",
        "video_title",
        "knowledge_point",
        "ours_overall",
        "baseline_overall",
        "delta_overall",
        "ours_weakest_dimension",
        "unresolved_judgments",
        "question",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _summary_markdown(analysis: dict[str, Any]) -> str:
    summary = analysis["system_summary"]
    limitations = analysis["limitations"]
    lines = [
        "# Task3 评测分析摘要",
        "",
        "## 系统均分",
        "",
        "| 系统 | 有效评分数 | 上下文贴合 | 正确性 | 启发性 | 难度适配 | Overall |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for system in SYSTEMS:
        stats = summary[system]
        lines.append(
            "| {system} | {count} | {context} | {correctness} | {guidance} | {difficulty} | {overall} |".format(
                system=system,
                count=stats["count"],
                context=_fmt(stats["context_grounding"]),
                correctness=_fmt(stats["correctness"]),
                guidance=_fmt(stats["socratic_guidance"]),
                difficulty=_fmt(stats["difficulty_fit"]),
                overall=_fmt(stats["overall"]),
            )
        )
    lines.extend([
        "",
        "## 失败案例池",
        "",
        "| 排名 | 问题ID | 学科 | ours | baseline | 差值 | 最弱维度 |",
        "|---:|---|---|---:|---:|---:|---|",
    ])
    for item in analysis["failure_cases"]:
        lines.append(
            f"| {item['rank']} | {item['question_id']} | {item['subject']} | "
            f"{_fmt(item['ours_overall'])} | {_fmt(item['baseline_overall'])} | "
            f"{_fmt(item['delta_overall'])} | {item['ours_weakest_dimension']} |"
        )
    lines.extend([
        "",
        "## 评测覆盖",
        "",
        f"* 预期评分数：{limitations['expected_judgments']}",
        f"* 成功评分数：{limitations['successful_judgments']}",
        f"* 失败评分数：{limitations['failed_judgments']}",
        f"* 缺失评分数：{limitations['missing_judgments']}",
    ])
    return "\n".join(lines) + "\n"


def _report_data_tex(analysis: dict[str, Any]) -> str:
    baseline = analysis["system_summary"]["baseline"]
    ours = analysis["system_summary"]["ours"]
    metadata = analysis.get("metadata", {})
    limitations = analysis["limitations"]
    regressions = analysis.get("comparative_regressions", [])
    question_count = metadata.get("question_count", len(analysis.get("question_scores", [])))
    judge_model_count = len(metadata.get("judge_models", []))
    rows = []
    short_rows = []
    for item in analysis["failure_cases"]:
        rows.append(
            " & ".join(
                [
                    str(item["rank"]),
                    _tex_escape(item["question_id"]),
                    _tex_escape(item["subject"]),
                    _tex_escape(item["knowledge_point"]),
                    _fmt(item["ours_overall"]),
                    _fmt(item["baseline_overall"]),
                    _fmt(item["delta_overall"]),
                    _tex_escape(item["ours_weakest_dimension"]),
                ]
            )
            + r" \\"
        )
        short_rows.append(
            " & ".join(
                [
                    str(item["rank"]),
                    _tex_escape(item["question_id"]),
                    _tex_escape(item["knowledge_point"]),
                    _fmt(item["ours_overall"]),
                    _fmt(item["delta_overall"]),
                ]
            )
            + r" \\"
        )
    return "\n".join(
        [
            r"% Auto-generated by `python -m edu_agents report`; do not edit manually.",
            rf"\newcommand{{\TaskThreeQuestionCount}}{{{question_count}}}",
            rf"\newcommand{{\TaskThreeJudgeModelCount}}{{{judge_model_count}}}",
            rf"\newcommand{{\TaskThreeBaselineOverall}}{{{_fmt(baseline['overall'])}}}",
            rf"\newcommand{{\TaskThreeOursOverall}}{{{_fmt(ours['overall'])}}}",
            rf"\newcommand{{\TaskThreeOverallDelta}}{{{_fmt(_delta(ours['overall'], baseline['overall']))}}}",
            rf"\newcommand{{\TaskThreeBaselineGrounding}}{{{_fmt(baseline['context_grounding'])}}}",
            rf"\newcommand{{\TaskThreeOursGrounding}}{{{_fmt(ours['context_grounding'])}}}",
            rf"\newcommand{{\TaskThreeGroundingDelta}}{{{_fmt(_delta(ours['context_grounding'], baseline['context_grounding']))}}}",
            rf"\newcommand{{\TaskThreeBaselineCorrectness}}{{{_fmt(baseline['correctness'])}}}",
            rf"\newcommand{{\TaskThreeOursCorrectness}}{{{_fmt(ours['correctness'])}}}",
            rf"\newcommand{{\TaskThreeCorrectnessDelta}}{{{_fmt(_delta(ours['correctness'], baseline['correctness']))}}}",
            rf"\newcommand{{\TaskThreeBaselineGuidance}}{{{_fmt(baseline['socratic_guidance'])}}}",
            rf"\newcommand{{\TaskThreeOursGuidance}}{{{_fmt(ours['socratic_guidance'])}}}",
            rf"\newcommand{{\TaskThreeGuidanceDelta}}{{{_fmt(_delta(ours['socratic_guidance'], baseline['socratic_guidance']))}}}",
            rf"\newcommand{{\TaskThreeBaselineDifficulty}}{{{_fmt(baseline['difficulty_fit'])}}}",
            rf"\newcommand{{\TaskThreeOursDifficulty}}{{{_fmt(ours['difficulty_fit'])}}}",
            rf"\newcommand{{\TaskThreeDifficultyDelta}}{{{_fmt(_delta(ours['difficulty_fit'], baseline['difficulty_fit']))}}}",
            rf"\newcommand{{\TaskThreeExpectedJudgments}}{{{limitations['expected_judgments']}}}",
            rf"\newcommand{{\TaskThreeSuccessfulJudgments}}{{{limitations['successful_judgments']}}}",
            rf"\newcommand{{\TaskThreeFailedJudgments}}{{{limitations['failed_judgments']}}}",
            rf"\newcommand{{\TaskThreeMissingJudgments}}{{{limitations['missing_judgments']}}}",
            rf"\newcommand{{\TaskThreeUnresolvedJudgments}}{{{limitations['unresolved_judgments']}}}",
            rf"\newcommand{{\TaskThreeRegressionCount}}{{{len(regressions)}}}",
            r"\newcommand{\TaskThreeFailureRows}{%",
            *rows,
            r"}",
            r"\newcommand{\TaskThreeFailureShortRows}{%",
            *short_rows,
            r"}",
            "",
        ]
    )


def _delta(current: Any, baseline: Any) -> float | None:
    if current is None or baseline is None:
        return None
    return round(float(current) - float(baseline), 3)


def _tex_escape(value: Any) -> str:
    text = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)
