import json
import tempfile
import unittest
from pathlib import Path

from edu_agents.report.analysis import analyze_results, write_analysis_artifacts


class ReportAnalysisTests(unittest.TestCase):
    def test_analyze_results_tracks_failures_and_missing_judgments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = root / "questions.jsonl"
            baseline = root / "baseline.jsonl"
            ours = root / "ours.jsonl"
            judgments = root / "judgments.jsonl"
            _write_jsonl(
                dataset,
                [
                    _question("q1", "为什么面积小压强大？"),
                    _question("q2", "为什么液面一样高？"),
                ],
            )
            _write_jsonl(baseline, [_answer("q1", "baseline"), _answer("q2", "baseline")])
            _write_jsonl(ours, [_answer("q1", "ours"), _answer("q2", "ours")])
            _write_jsonl(
                judgments,
                [
                    _judgment("q1", "baseline", "judge-a", 8),
                    _judgment("q1", "ours", "judge-a", 6),
                    _judgment("q2", "baseline", "judge-a", 7),
                    _judgment("q2", "ours", "judge-a", 9),
                    {
                        "question_id": "q2",
                        "system": "ours",
                        "judge_model": "judge-b",
                        "status": "error",
                        "error": "timeout",
                    },
                ],
            )

            analysis = analyze_results(dataset, baseline, ours, judgments, ("judge-a", "judge-b"), failure_count=1)

        self.assertEqual(analysis["limitations"]["expected_judgments"], 8)
        self.assertEqual(analysis["limitations"]["successful_judgments"], 4)
        self.assertEqual(analysis["limitations"]["failed_judgments"], 1)
        self.assertEqual(analysis["limitations"]["missing_judgments"], 3)
        self.assertEqual(analysis["failure_cases"][0]["question_id"], "q1")
        self.assertLess(analysis["question_scores"][0]["delta_overall"], 0)

    def test_write_analysis_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            analysis = {
                "system_summary": {
                    "baseline": _stats(8),
                    "ours": _stats(9),
                },
                "question_scores": [
                    {
                        "question_id": "q1",
                        "subject": "物理",
                        "video_title": "压强",
                        "knowledge_point": "压强",
                        "question": "为什么面积小压强大？",
                        "baseline": _stats(8),
                        "ours": _stats(6),
                        "delta_overall": -2,
                        "ours_weakest_dimension": "socratic_guidance",
                        "unresolved_judgments": 0,
                    }
                ],
                "failure_cases": [
                    {
                        "rank": 1,
                        "question_id": "q1",
                        "subject": "物理",
                        "video_title": "压强",
                        "knowledge_point": "压强",
                        "question": "为什么面积小压强大？",
                        "ours_overall": 6,
                        "baseline_overall": 8,
                        "delta_overall": -2,
                        "ours_weakest_dimension": "socratic_guidance",
                        "unresolved_judgments": 0,
                    }
                ],
                "limitations": {
                    "expected_judgments": 2,
                    "successful_judgments": 2,
                    "failed_judgments": 0,
                    "missing_judgments": 0,
                    "unresolved_judgments": 0,
                },
            }

            paths = write_analysis_artifacts(analysis, root)

            self.assertTrue(Path(paths["analysis_json"]).exists())
            self.assertTrue(Path(paths["question_scores_csv"]).exists())
            self.assertTrue(Path(paths["report_data_tex"]).exists())
            self.assertIn("Task3 评测分析摘要", Path(paths["summary_markdown"]).read_text(encoding="utf-8"))
            report_data = Path(paths["report_data_tex"]).read_text(encoding="utf-8")
            self.assertIn(r"\newcommand{\TaskThreeCorrectnessDelta}{1.000}", report_data)
            self.assertIn(r"\newcommand{\TaskThreeFailedJudgments}{0}", report_data)


def _question(question_id, question):
    return {
        "id": question_id,
        "subject": "物理",
        "video_title": "压强",
        "knowledge_point": "压强",
        "question": question,
        "expected_query": "压强",
    }


def _answer(question_id, system):
    return {
        "question_id": question_id,
        "system": system,
        "model": "answer-model",
        "status": "ok",
        "answer": "回答",
    }


def _judgment(question_id, system, judge_model, score):
    return {
        "question_id": question_id,
        "system": system,
        "answer_model": "answer-model",
        "judge_model": judge_model,
        "status": "ok",
        "scores": {
            "context_grounding": score,
            "correctness": score,
            "socratic_guidance": score,
            "difficulty_fit": score,
        },
    }


def _stats(score):
    return {
        "count": 1,
        "context_grounding": score,
        "correctness": score,
        "socratic_guidance": score,
        "difficulty_fit": score,
        "overall": score,
    }


def _write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
