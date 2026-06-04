import json
import tempfile
import unittest
from pathlib import Path

from edu_agents.knowledge_base import SegmentRecord, build_index, write_jsonl
from edu_agents.qa.constants import SCORE_DIMENSIONS
from edu_agents.qa.dataset import load_questions
from edu_agents.qa.evaluation import run_judge
from edu_agents.qa.pipeline import run_baseline, run_ours
from edu_agents.qa.retrieval import retrieve_context
from edu_agents.qa.utils import parse_json_object


class FakeLLM:
    def chat(self, model, messages, temperature=0.0):
        system = messages[0]["content"]
        if "问题分析/改写 agent" in system:
            return json.dumps(
                {
                    "subject": "物理",
                    "knowledge_points": ["压强"],
                    "confusion_type": "公式含义",
                    "search_queries": ["受力面积"],
                },
                ensure_ascii=False,
            )
        if "定位器 agent" in system:
            return json.dumps(
                {
                    "selected_segment_ids": ["v1_s0002"],
                    "grounding_summary": "该片段说明压强与受力面积有关。",
                },
                ensure_ascii=False,
            )
        if "苏格拉底式回答 agent" in system:
            return json.dumps(
                {
                    "answer": "先想一想视频里压力不变时，老师让你观察哪个面积？视频里的关键是：压强表示单位面积上受到的压力。压力相同时，受力面积变小，单位面积分到的压力就变大，所以压强变大。",
                    "cited_segment_ids": ["v1_s0002"],
                },
                ensure_ascii=False,
            )
        if "检查员 agent" in system:
            return json.dumps({"passed": True, "issues": [], "revision_instructions": ""}, ensure_ascii=False)
        if "LLM-as-a-Judge" in system and model == "flat-judge":
            return json.dumps(
                {
                    "context_grounding": 8,
                    "correctness": 8,
                    "socratic_guidance": 8,
                    "difficulty_fit": 8,
                    "reason": "回答可以用于评测。",
                },
                ensure_ascii=False,
            )
        if "LLM-as-a-Judge" in system and model == "text-judge":
            return "\n".join(
                [
                    "context_grounding: 8",
                    "correctness: 8",
                    "socratic_guidance: 8",
                    "difficulty_fit: 8",
                    "reason: 回答可以用于评测。",
                ]
            )
        if "LLM-as-a-Judge" in system:
            return json.dumps(
                {
                    "scores": {dimension: 8 for dimension in SCORE_DIMENSIONS},
                    "reason": "回答贴合参考上下文，并保留了启发式引导。",
                },
                ensure_ascii=False,
            )
        return "压强和受力面积有关。"


class QaTests(unittest.TestCase):
    def test_load_fixed_dataset(self):
        questions = load_questions()
        self.assertEqual(len(questions), 24)
        self.assertEqual(sum(1 for item in questions if item.subject == "数学"), 8)
        self.assertEqual(sum(1 for item in questions if item.subject == "物理"), 8)
        self.assertEqual(sum(1 for item in questions if item.subject == "化学"), 8)

    def test_retrieve_context_adds_neighbor_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index_path, segments_path = self._build_kb(root)

            context = retrieve_context(index_path, segments_path, ["受力面积"], hit_limit=1, neighbor_window=1)

        self.assertEqual([segment.segment_id for segment in context], ["v1_s0001", "v1_s0002", "v1_s0003"])

    def test_parse_json_object_ignores_surrounding_text(self):
        parsed = parse_json_object('说明 {not json} ```json\n{"scores": {"correctness": 8}}\n``` 结束')
        self.assertEqual(parsed["scores"]["correctness"], 8)
        self.assertEqual(parse_json_object("null"), {})

    def test_baseline_and_ours_resume_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index_path, segments_path = self._build_kb(root)
            dataset_path = self._dataset(root)
            baseline_path = root / "baseline.jsonl"
            ours_path = root / "ours.jsonl"
            client = FakeLLM()

            self.assertEqual(len(run_baseline(client, "fake", dataset_path, baseline_path)), 1)
            self.assertEqual(len(run_baseline(client, "fake", dataset_path, baseline_path)), 0)
            self.assertEqual(len(run_ours(client, "fake", dataset_path, ours_path, index_path, segments_path)), 1)
            self.assertEqual(len(run_ours(client, "fake", dataset_path, ours_path, index_path, segments_path)), 0)

            ours_record = json.loads(ours_path.read_text(encoding="utf-8").splitlines()[0])

        self.assertEqual(ours_record["status"], "ok")
        self.assertEqual(ours_record["question"], "为什么面积小压强大？")
        self.assertIn("所以压强变大", ours_record["answer"])
        self.assertNotIn("trace", ours_record)

    def test_judge_scores_baseline_and_ours(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index_path, segments_path = self._build_kb(root)
            dataset_path = self._dataset(root)
            baseline_path = root / "baseline.jsonl"
            ours_path = root / "ours.jsonl"
            judgments_path = root / "judgments.jsonl"
            summary_path = root / "summary.json"
            client = FakeLLM()
            run_baseline(client, "fake-answer", dataset_path, baseline_path)
            run_ours(client, "fake-answer", dataset_path, ours_path, index_path, segments_path)

            summary = run_judge(
                client,
                ["fake-judge", "flat-judge", "text-judge"],
                dataset_path,
                baseline_path,
                ours_path,
                judgments_path,
                summary_path,
                index_path,
                segments_path,
            )
            self.assertTrue(summary_path.exists())
            judgment = json.loads(judgments_path.read_text(encoding="utf-8").splitlines()[0])
            self.assertNotIn("raw", judgment)

        self.assertEqual(summary["systems"]["baseline"]["count"], 3)
        self.assertEqual(summary["systems"]["ours"]["averages"]["overall"], 8.0)

    def _build_kb(self, root):
        index_path = root / "index.sqlite"
        segments_path = root / "segments.jsonl"
        records = [
            SegmentRecord(
                segment_id="v1_s0001",
                video_id="v1",
                subject="物理",
                title="压强",
                source_file="video/a.mp4",
                start=0,
                end=1,
                audio_text="先看压力保持不变",
                corrected_text="先看压力保持不变",
                visual_text="",
                frame_path="",
            ),
            SegmentRecord(
                segment_id="v1_s0002",
                video_id="v1",
                subject="物理",
                title="压强",
                source_file="video/a.mp4",
                start=1,
                end=2,
                audio_text="受力面积越小压强越大",
                corrected_text="受力面积越小压强越大",
                visual_text="p = F / S",
                frame_path="",
            ),
            SegmentRecord(
                segment_id="v1_s0003",
                video_id="v1",
                subject="物理",
                title="压强",
                source_file="video/a.mp4",
                start=2,
                end=3,
                audio_text="可以比较单位面积上的压力",
                corrected_text="可以比较单位面积上的压力",
                visual_text="",
                frame_path="",
            ),
        ]
        write_jsonl(segments_path, records)
        build_index(index_path, records)
        return index_path, segments_path

    def _dataset(self, root):
        dataset_path = root / "questions.jsonl"
        dataset_path.write_text(
            json.dumps(
                {
                    "id": "q1",
                    "subject": "物理",
                    "video_title": "压强",
                    "knowledge_point": "压强与受力面积",
                    "question": "为什么面积小压强大？",
                    "expected_query": "受力面积",
                },
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        return dataset_path


if __name__ == "__main__":
    unittest.main()
