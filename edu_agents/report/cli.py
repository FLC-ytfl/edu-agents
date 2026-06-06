from __future__ import annotations

import json
from pathlib import Path

from edu_agents.qa.constants import (
    DEFAULT_BASELINE_OUTPUT,
    DEFAULT_DATASET_PATH,
    DEFAULT_JUDGMENTS_OUTPUT,
    DEFAULT_OURS_OUTPUT,
    JUDGE_MODELS,
)

from .analysis import analyze_results, write_analysis_artifacts


def add_report_parser(subparsers) -> None:
    report = subparsers.add_parser("report", help="Generate Task3 aggregate report artifacts.")
    report.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    report.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_OUTPUT)
    report.add_argument("--ours", type=Path, default=DEFAULT_OURS_OUTPUT)
    report.add_argument("--judgments", type=Path, default=DEFAULT_JUDGMENTS_OUTPUT)
    report.add_argument("--output-dir", type=Path, default=Path("reports") / "task3" / "generated")
    report.add_argument("--judge-models", default=",".join(JUDGE_MODELS))
    report.add_argument("--failure-count", type=int, default=5)


def handle_report_command(args) -> bool:
    if args.command != "report":
        return False

    analysis = analyze_results(
        args.dataset,
        args.baseline,
        args.ours,
        args.judgments,
        _split_cli_list(args.judge_models),
        args.failure_count,
    )
    paths = write_analysis_artifacts(analysis, args.output_dir)
    print(json.dumps({"written": paths, "limitations": analysis["limitations"]}, ensure_ascii=False, indent=2))
    return True


def _split_cli_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.replace("，", ",").split(",") if item.strip())

