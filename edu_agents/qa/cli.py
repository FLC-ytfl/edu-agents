from __future__ import annotations

import json
from pathlib import Path

from .client import create_client
from .constants import (
    BASELINE_MODEL,
    DEFAULT_BASELINE_OUTPUT,
    DEFAULT_DATASET_PATH,
    DEFAULT_INDEX_PATH,
    DEFAULT_JUDGMENTS_OUTPUT,
    DEFAULT_OURS_OUTPUT,
    DEFAULT_SEGMENTS_PATH,
    DEFAULT_SUMMARY_OUTPUT,
    JUDGE_MODELS,
    RESULTS_DIR,
)
from .evaluation import run_judge
from .pipeline import run_baseline, run_ours


def add_qa_parsers(subparsers) -> None:
    baseline = subparsers.add_parser("qa-baseline", help="Run the direct-answer baseline.")
    baseline.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    baseline.add_argument("--api-file", type=Path, default=Path("API.md"))
    baseline.add_argument("--output", type=Path, default=DEFAULT_BASELINE_OUTPUT)
    baseline.add_argument("--model", default=BASELINE_MODEL)
    baseline.add_argument("--limit", type=int)
    baseline.add_argument("--timeout", type=float, default=180.0)

    ours = subparsers.add_parser("qa-ours", help="Run the 4-agent video-grounded QA system.")
    ours.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    ours.add_argument("--api-file", type=Path, default=Path("API.md"))
    ours.add_argument("--output", type=Path, default=DEFAULT_OURS_OUTPUT)
    ours.add_argument("--index", type=Path, default=DEFAULT_INDEX_PATH)
    ours.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS_PATH)
    ours.add_argument("--model", default=BASELINE_MODEL)
    ours.add_argument("--limit", type=int)
    ours.add_argument("--timeout", type=float, default=180.0)
    ours.add_argument("--hit-limit", type=int, default=3)
    ours.add_argument("--neighbor-window", type=int, default=1)

    judge = subparsers.add_parser("qa-judge", help="Score baseline and ours with LLM-as-a-Judge.")
    judge.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    judge.add_argument("--api-file", type=Path, default=Path("API.md"))
    judge.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_OUTPUT)
    judge.add_argument("--ours", type=Path, default=DEFAULT_OURS_OUTPUT)
    judge.add_argument("--output", type=Path, default=DEFAULT_JUDGMENTS_OUTPUT)
    judge.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY_OUTPUT)
    judge.add_argument("--index", type=Path, default=DEFAULT_INDEX_PATH)
    judge.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS_PATH)
    judge.add_argument("--judge-models", default=",".join(JUDGE_MODELS))
    judge.add_argument("--limit", type=int)
    judge.add_argument("--timeout", type=float, default=240.0)
    judge.add_argument("--hit-limit", type=int, default=3)
    judge.add_argument("--neighbor-window", type=int, default=1)

    run = subparsers.add_parser("qa-run", help="Run baseline, ours, and judge in sequence.")
    run.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    run.add_argument("--api-file", type=Path, default=Path("API.md"))
    run.add_argument("--output-dir", type=Path, default=RESULTS_DIR)
    run.add_argument("--index", type=Path, default=DEFAULT_INDEX_PATH)
    run.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS_PATH)
    run.add_argument("--answer-model", default=BASELINE_MODEL)
    run.add_argument("--judge-models", default=",".join(JUDGE_MODELS))
    run.add_argument("--limit", type=int)
    run.add_argument("--timeout", type=float, default=240.0)
    run.add_argument("--hit-limit", type=int, default=3)
    run.add_argument("--neighbor-window", type=int, default=1)


def handle_qa_command(args) -> bool:
    if args.command == "qa-baseline":
        client = create_client(args.api_file, args.timeout)
        result = run_baseline(client, args.model, args.dataset, args.output, args.limit)
        _print_json({"written": len(result), "output": str(args.output)})
        return True

    if args.command == "qa-ours":
        client = create_client(args.api_file, args.timeout)
        result = run_ours(
            client,
            args.model,
            args.dataset,
            args.output,
            args.index,
            args.segments,
            args.limit,
            args.hit_limit,
            args.neighbor_window,
        )
        _print_json({"written": len(result), "output": str(args.output)})
        return True

    if args.command == "qa-judge":
        client = create_client(args.api_file, args.timeout)
        summary = run_judge(
            client,
            _split_cli_list(args.judge_models),
            args.dataset,
            args.baseline,
            args.ours,
            args.output,
            args.summary,
            args.index,
            args.segments,
            args.limit,
            args.hit_limit,
            args.neighbor_window,
        )
        _print_json(summary)
        return True

    if args.command == "qa-run":
        client = create_client(args.api_file, args.timeout)
        baseline_path = args.output_dir / "baseline.jsonl"
        ours_path = args.output_dir / "ours.jsonl"
        judgments_path = args.output_dir / "judgments.jsonl"
        summary_path = args.output_dir / "summary.json"
        run_baseline(client, args.answer_model, args.dataset, baseline_path, args.limit)
        run_ours(
            client,
            args.answer_model,
            args.dataset,
            ours_path,
            args.index,
            args.segments,
            args.limit,
            args.hit_limit,
            args.neighbor_window,
        )
        summary = run_judge(
            client,
            _split_cli_list(args.judge_models),
            args.dataset,
            baseline_path,
            ours_path,
            judgments_path,
            summary_path,
            args.index,
            args.segments,
            args.limit,
            args.hit_limit,
            args.neighbor_window,
        )
        _print_json(summary)
        return True

    return False


def _split_cli_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.replace("，", ",").split(",") if item.strip())


def _print_json(value) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))
