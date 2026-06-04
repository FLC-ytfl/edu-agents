from pathlib import Path


BASELINE_MODEL = "Qwen3.6-35B-A3B"
JUDGE_MODELS = ("gpt-5.5", "Qwen3.7-Max", "deepseek-v4-pro", "kimi-k2.5")
RESULTS_DIR = Path("qa-results")
DEFAULT_BASELINE_OUTPUT = RESULTS_DIR / "baseline.jsonl"
DEFAULT_OURS_OUTPUT = RESULTS_DIR / "ours.jsonl"
DEFAULT_JUDGMENTS_OUTPUT = RESULTS_DIR / "judgments.jsonl"
DEFAULT_SUMMARY_OUTPUT = RESULTS_DIR / "summary.json"
DEFAULT_INDEX_PATH = Path("knowledge base") / "index.sqlite"
DEFAULT_SEGMENTS_PATH = Path("knowledge base") / "segments.jsonl"
DEFAULT_DATASET_PATH = Path(__file__).resolve().parent.parent / "data" / "student_questions.jsonl"
SCORE_DIMENSIONS = ("context_grounding", "correctness", "socratic_guidance", "difficulty_fit")
