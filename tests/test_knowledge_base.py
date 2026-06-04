import tempfile
import unittest
from pathlib import Path

from edu_agents.knowledge_base import (
    BuildConfig,
    SegmentRecord,
    TranscriptSegment,
    build_index,
    build_knowledge_base,
    discover_videos,
    read_api_config,
    search_index,
)


class FakeTranscriber:
    def transcribe(self, video_path):
        return [TranscriptSegment(index=1, start=0.0, end=2.0, text="压强等于压力除以受力面积")]


class FakeFrameExtractor:
    def extract(self, video_path, output_path, timestamp):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake-frame")


class FakeVision:
    def analyze(self, frame_path, audio_text):
        return {
            "corrected_text": audio_text,
            "visual_text": "公式 p = F / S",
            "provider": "fake",
        }


class KnowledgeBaseTests(unittest.TestCase):
    def test_read_api_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "API.md"
            path.write_text("API接口：https://example.test/v1\nmodel：demo\nAPI-key：secret\n", encoding="utf-8")
            config = read_api_config(path)

        self.assertIsNotNone(config)
        self.assertEqual(config.api_base, "https://example.test/v1")
        self.assertEqual(config.model, "demo")
        self.assertEqual(config.api_key, "secret")

    def test_discover_videos_maps_subject(self):
        with tempfile.TemporaryDirectory() as tmp:
            video_dir = Path(tmp)
            (video_dir / "数轴.mp4").write_bytes(b"")
            videos = discover_videos(video_dir)

        self.assertEqual(len(videos), 1)
        self.assertEqual(videos[0].subject, "数学")
        self.assertTrue(videos[0].video_id.startswith("v01_"))

    def test_index_search_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            index_path = Path(tmp) / "index.sqlite"
            record = SegmentRecord(
                segment_id="s1",
                video_id="v1",
                subject="物理",
                title="压强",
                source_file="video/a.mp4",
                start=0,
                end=2,
                audio_text="压力和受力面积决定压强",
                corrected_text="压力和受力面积决定压强",
                visual_text="p = F / S",
                frame_path="frames/a.jpg",
            )
            build_index(index_path, [record])
            results = search_index(index_path, "压强")

        self.assertEqual(results[0]["segment_id"], "s1")
        self.assertEqual(results[0]["subject"], "物理")

    def test_build_pipeline_with_fakes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video_dir = root / "video"
            output_dir = root / "knowledge base"
            video_dir.mkdir()
            (video_dir / "压强的定义、公式、单位、估算.mp4").write_bytes(b"fake")

            result = build_knowledge_base(
                BuildConfig(video_dir=video_dir, output_dir=output_dir, vision_provider="none"),
                transcriber=FakeTranscriber(),
                frame_extractor=FakeFrameExtractor(),
                vision_provider=FakeVision(),
            )

            self.assertEqual(result.videos_seen, 1)
            self.assertEqual(result.segments_written, 1)
            self.assertTrue((output_dir / "segments.jsonl").exists())
            self.assertTrue((output_dir / "manifest.json").exists())
            self.assertTrue((output_dir / "index.sqlite").exists())
            self.assertEqual(search_index(output_dir / "index.sqlite", "公式")[0]["title"], "压强的定义、公式、单位、估算")


if __name__ == "__main__":
    unittest.main()

