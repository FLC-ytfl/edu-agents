from __future__ import annotations

import argparse
import base64
import concurrent.futures
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Protocol

import imageio_ffmpeg
import requests


SUBJECT_BY_TITLE = {
    "数轴": "数学",
    "有理数的概念": "数学",
    "正数与负数": "数学",
    "相反数": "数学",
    "绝对值": "数学",
    "压强的定义、公式、单位、估算": "物理",
    "帕斯卡定律": "物理",
    "摩擦力及其分类": "物理",
    "液体压强大小比较": "物理",
    "连通器的定义及其特点": "物理",
    "催化剂": "化学",
    "加热高锰酸钾制氧气": "化学",
    "化学性质和物理性质": "化学",
    "氧气的化学性质和用途": "化学",
    "简单仪器": "化学",
}


class PipelineError(RuntimeError):
    pass


@dataclass(frozen=True)
class ApiConfig:
    api_base: str
    model: str
    api_key: str


@dataclass(frozen=True)
class VideoInfo:
    video_id: str
    title: str
    subject: str
    path: Path


@dataclass(frozen=True)
class TranscriptSegment:
    index: int
    start: float
    end: float
    text: str


@dataclass
class SegmentRecord:
    segment_id: str
    video_id: str
    subject: str
    title: str
    source_file: str
    start: float
    end: float
    audio_text: str
    corrected_text: str = ""
    visual_text: str = ""
    frame_path: str = ""
    vision_provider: str = "none"
    status: str = "ok"
    error: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def searchable_text(self) -> str:
        return "\n".join(
            value
            for value in [self.title, self.audio_text, self.corrected_text, self.visual_text]
            if value
        )


class Transcriber(Protocol):
    def transcribe(self, video_path: Path) -> list[TranscriptSegment]:
        ...


class FrameExtractor(Protocol):
    def extract(self, video_path: Path, output_path: Path, timestamp: float) -> None:
        ...


class VisionProvider(Protocol):
    def analyze(self, frame_path: Path, audio_text: str) -> dict[str, str]:
        ...


def read_api_config(path: Path) -> ApiConfig | None:
    if not path.exists():
        return None

    text = path.read_text(encoding="utf-8-sig")
    api_base = _find_config_value(text, [r"API接口\s*[:：]\s*(\S+)", r"api_base\s*[:：=]\s*(\S+)"])
    model = _find_config_value(text, [r"model\s*[:：]\s*(\S+)", r"模型\s*[:：]\s*(\S+)"])
    api_key = _find_config_value(text, [r"API-key\s*[:：]\s*(\S+)", r"api_key\s*[:：=]\s*(\S+)"])
    if not (api_base and model and api_key):
        return None
    return ApiConfig(api_base=api_base.rstrip("/"), model=model, api_key=api_key)


def _find_config_value(text: str, patterns: list[str]) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return ""


def discover_videos(video_dir: Path, limit: int | None = None) -> list[VideoInfo]:
    if not video_dir.exists():
        raise PipelineError(f"Video directory does not exist: {video_dir}")

    videos: list[VideoInfo] = []
    for index, path in enumerate(sorted(video_dir.glob("*.mp4")), start=1):
        title = path.stem
        digest = hashlib.sha1(path.name.encode("utf-8")).hexdigest()[:10]
        subject = SUBJECT_BY_TITLE.get(title, "未分类")
        videos.append(VideoInfo(video_id=f"v{index:02d}_{digest}", title=title, subject=subject, path=path))

    if limit is not None:
        videos = videos[:limit]
    if not videos:
        raise PipelineError(f"No .mp4 files found in {video_dir}")
    return videos


class WhisperTranscriber:
    def __init__(self, model_name: str = "small") -> None:
        self.model_name = model_name
        self._model: Any | None = None

    def transcribe(self, video_path: Path) -> list[TranscriptSegment]:
        import whisper

        _install_whisper_ffmpeg_loader()
        if self._model is None:
            self._model = whisper.load_model(self.model_name)

        result = self._model.transcribe(str(video_path), language="zh", verbose=False)
        raw_segments = result.get("segments") or []
        if not raw_segments and result.get("text"):
            raw_segments = [{"start": 0.0, "end": 0.0, "text": result["text"]}]

        segments = []
        for index, item in enumerate(raw_segments, start=1):
            segments.append(
                TranscriptSegment(
                    index=index,
                    start=float(item.get("start", 0.0)),
                    end=float(item.get("end", item.get("start", 0.0))),
                    text=str(item.get("text", "")).strip(),
                )
            )
        return [segment for segment in segments if segment.text]


def _install_whisper_ffmpeg_loader() -> None:
    import numpy as np
    import whisper.audio as whisper_audio

    if getattr(whisper_audio.load_audio, "_edu_agents_imageio_ffmpeg", False):
        return

    def load_audio(file: str, sr: int = whisper_audio.SAMPLE_RATE):
        command = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-nostdin",
            "-threads",
            "0",
            "-i",
            file,
            "-f",
            "s16le",
            "-ac",
            "1",
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(sr),
            "-",
        ]
        completed = subprocess.run(command, capture_output=True, check=True)
        return np.frombuffer(completed.stdout, np.int16).flatten().astype(np.float32) / 32768.0

    load_audio._edu_agents_imageio_ffmpeg = True  # type: ignore[attr-defined]
    whisper_audio.load_audio = load_audio


class FfmpegFrameExtractor:
    def __init__(self, ffmpeg_path: str | None = None) -> None:
        self.ffmpeg_path = ffmpeg_path or imageio_ffmpeg.get_ffmpeg_exe()

    def extract(self, video_path: Path, output_path: Path, timestamp: float) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            self.ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{max(timestamp, 0.0):.3f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(output_path),
        ]
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if completed.returncode != 0:
            message = (completed.stderr or completed.stdout or "unknown ffmpeg error").strip()
            raise PipelineError(f"Frame extraction failed for {video_path.name}: {message}")


class RapidOcrProvider:
    def __init__(self) -> None:
        self._local = threading.local()

    def analyze(self, frame_path: Path, audio_text: str) -> dict[str, str]:
        from rapidocr_onnxruntime import RapidOCR

        if not hasattr(self._local, "engine"):
            self._local.engine = RapidOCR()

        result, _ = self._local.engine(str(frame_path))
        texts = []
        for item in result or []:
            if len(item) >= 2:
                texts.append(str(item[1]))
        visual_text = "\n".join(texts).strip()
        return {"corrected_text": audio_text, "visual_text": visual_text, "provider": "ocr"}


class MultimodalProvider:
    def __init__(self, api_config: ApiConfig, timeout: float = 90.0) -> None:
        self.api_config = api_config
        self.timeout = timeout

    def analyze(self, frame_path: Path, audio_text: str) -> dict[str, str]:
        encoded = base64.b64encode(frame_path.read_bytes()).decode("ascii")
        payload = {
            "model": self.api_config.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You extract teaching-video context. Return compact JSON with keys "
                        "corrected_text and visual_text. Correct transcription only when the image "
                        "makes the correction clear."
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Audio transcript:\n{audio_text}"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}},
                    ],
                },
            ],
            "temperature": 0,
        }
        response = requests.post(
            f"{self.api_config.api_base}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_config.api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        parsed = _parse_json_object(content)
        corrected_text = str(parsed.get("corrected_text") or audio_text).strip()
        visual_text = str(parsed.get("visual_text") or content).strip()
        return {"corrected_text": corrected_text, "visual_text": visual_text, "provider": "api"}


class CombinedVisionProvider:
    def __init__(self, api_provider: VisionProvider | None, ocr_provider: VisionProvider | None, mode: str) -> None:
        self.api_provider = api_provider
        self.ocr_provider = ocr_provider
        self.mode = mode

    def analyze(self, frame_path: Path, audio_text: str) -> dict[str, str]:
        if self.mode == "none":
            return {"corrected_text": audio_text, "visual_text": "", "provider": "none"}

        if self.mode == "both":
            return self._analyze_both(frame_path, audio_text)

        if self.mode in {"api", "auto"} and self.api_provider is not None:
            try:
                return self.api_provider.analyze(frame_path, audio_text)
            except Exception as exc:
                if self.mode == "api" or self.ocr_provider is None:
                    raise PipelineError(f"Multimodal API failed: {exc}") from exc

        if self.mode in {"ocr", "auto"} and self.ocr_provider is not None:
            return self.ocr_provider.analyze(frame_path, audio_text)

        return {"corrected_text": audio_text, "visual_text": "", "provider": "none"}

    def _analyze_both(self, frame_path: Path, audio_text: str) -> dict[str, str]:
        api_result: dict[str, str] | None = None
        ocr_result: dict[str, str] | None = None
        errors: list[str] = []

        if self.api_provider is not None:
            try:
                api_result = self.api_provider.analyze(frame_path, audio_text)
            except Exception as exc:
                errors.append(f"api: {exc}")
        if self.ocr_provider is not None:
            try:
                ocr_result = self.ocr_provider.analyze(frame_path, audio_text)
            except Exception as exc:
                errors.append(f"ocr: {exc}")

        if not api_result and not ocr_result:
            raise PipelineError("; ".join(errors) or "No vision provider configured")

        visual_parts = []
        if api_result and api_result.get("visual_text"):
            visual_parts.append(f"[api]\n{api_result['visual_text']}")
        if ocr_result and ocr_result.get("visual_text"):
            visual_parts.append(f"[ocr]\n{ocr_result['visual_text']}")

        providers = []
        if api_result:
            providers.append("api")
        if ocr_result:
            providers.append("ocr")

        return {
            "corrected_text": (api_result or ocr_result or {}).get("corrected_text") or audio_text,
            "visual_text": "\n\n".join(visual_parts),
            "provider": "+".join(providers),
        }


def _parse_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return {}


@dataclass(frozen=True)
class BuildConfig:
    video_dir: Path = Path("video")
    output_dir: Path = Path("knowledge base")
    api_file: Path = Path("API.md")
    whisper_model: str = "small"
    vision_provider: str = "auto"
    max_workers: int = 4
    limit: int | None = None
    dry_run: bool = False


@dataclass(frozen=True)
class BuildResult:
    videos_seen: int
    segments_written: int
    manifest_path: Path
    segments_path: Path
    index_path: Path
    failures: list[dict[str, str]]


def build_knowledge_base(
    config: BuildConfig,
    transcriber: Transcriber | None = None,
    frame_extractor: FrameExtractor | None = None,
    vision_provider: VisionProvider | None = None,
) -> BuildResult:
    output_dir = config.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = output_dir / "frames"
    segments_path = output_dir / "segments.jsonl"
    manifest_path = output_dir / "manifest.json"
    index_path = output_dir / "index.sqlite"

    videos = discover_videos(config.video_dir, config.limit)
    failures: list[dict[str, str]] = []
    records: list[SegmentRecord] = []

    if not config.dry_run:
        transcriber = transcriber or WhisperTranscriber(config.whisper_model)
        frame_extractor = frame_extractor or FfmpegFrameExtractor()
        vision_provider = vision_provider or _create_vision_provider(config)

        for video in videos:
            try:
                transcript = transcriber.transcribe(video.path)
            except Exception as exc:
                failures.append(_failure(video, "transcribe", exc))
                continue

            for segment in transcript:
                record = _create_record(video, segment, config.video_dir)
                frame_path = frames_dir / video.video_id / f"{record.segment_id}.jpg"
                try:
                    timestamp = segment.start + max(segment.end - segment.start, 0.0) / 2
                    frame_extractor.extract(video.path, frame_path, timestamp)
                    record.frame_path = _relative_to(frame_path, output_dir)
                except Exception as exc:
                    record.status = "frame_failed"
                    record.error = str(exc)
                records.append(record)

        _apply_vision(records, output_dir, vision_provider, config.max_workers)

    write_jsonl(segments_path, records)
    build_index(index_path, records)
    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dry_run": config.dry_run,
        "video_dir": str(config.video_dir),
        "output_dir": str(config.output_dir),
        "whisper_model": config.whisper_model,
        "vision_provider": config.vision_provider,
        "max_workers": config.max_workers,
        "videos": [asdict(video) | {"path": str(video.path)} for video in videos],
        "segments": len(records),
        "failures": failures,
        "files": {
            "segments": str(segments_path),
            "index": str(index_path),
            "frames": str(frames_dir),
        },
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return BuildResult(len(videos), len(records), manifest_path, segments_path, index_path, failures)


def _create_vision_provider(config: BuildConfig) -> VisionProvider:
    api_config = read_api_config(config.api_file)
    api_provider = MultimodalProvider(api_config) if api_config and config.vision_provider in {"api", "auto", "both"} else None
    ocr_provider = RapidOcrProvider() if config.vision_provider in {"ocr", "auto", "both"} else None
    return CombinedVisionProvider(api_provider, ocr_provider, config.vision_provider)


def _create_record(video: VideoInfo, segment: TranscriptSegment, video_dir: Path) -> SegmentRecord:
    segment_id = f"{video.video_id}_s{segment.index:04d}"
    return SegmentRecord(
        segment_id=segment_id,
        video_id=video.video_id,
        subject=video.subject,
        title=video.title,
        source_file=_relative_to(video.path, video_dir.parent),
        start=round(segment.start, 3),
        end=round(segment.end, 3),
        audio_text=segment.text,
        corrected_text=segment.text,
        metadata={"transcript_index": segment.index},
    )


def _apply_vision(records: list[SegmentRecord], output_dir: Path, provider: VisionProvider, max_workers: int) -> None:
    candidates = [record for record in records if record.frame_path and record.status == "ok"]
    if not candidates:
        return

    workers = max(1, max_workers)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        future_by_record = {
            executor.submit(provider.analyze, output_dir / record.frame_path, record.audio_text): record
            for record in candidates
        }
        for future in concurrent.futures.as_completed(future_by_record):
            record = future_by_record[future]
            try:
                result = future.result()
                record.corrected_text = result.get("corrected_text") or record.audio_text
                record.visual_text = result.get("visual_text") or ""
                record.vision_provider = result.get("provider") or "none"
            except Exception as exc:
                record.status = "vision_failed"
                record.error = str(exc)


def _failure(video: VideoInfo, stage: str, exc: Exception) -> dict[str, str]:
    return {"video_id": video.video_id, "title": video.title, "stage": stage, "error": str(exc)}


def _relative_to(path: Path, base: Path) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve()))
    except ValueError:
        return str(path)


def write_jsonl(path: Path, records: Iterable[SegmentRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(asdict(record), ensure_ascii=False, sort_keys=True))
            handle.write("\n")


def load_jsonl(path: Path) -> list[SegmentRecord]:
    records = []
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                records.append(SegmentRecord(**json.loads(line)))
    return records


def build_index(index_path: Path, records: Iterable[SegmentRecord]) -> None:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(index_path)
    try:
        connection.execute("DROP TABLE IF EXISTS segments")
        connection.execute("DROP TABLE IF EXISTS segments_fts")
        connection.execute(
            """
            CREATE TABLE segments (
                rowid INTEGER PRIMARY KEY,
                segment_id TEXT NOT NULL UNIQUE,
                video_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                title TEXT NOT NULL,
                source_file TEXT NOT NULL,
                start REAL NOT NULL,
                end REAL NOT NULL,
                audio_text TEXT NOT NULL,
                corrected_text TEXT NOT NULL,
                visual_text TEXT NOT NULL,
                frame_path TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE VIRTUAL TABLE segments_fts USING fts5(
                title,
                audio_text,
                corrected_text,
                visual_text,
                content='segments',
                content_rowid='rowid'
            )
            """
        )
        for record in records:
            cursor = connection.execute(
                """
                INSERT INTO segments (
                    segment_id, video_id, subject, title, source_file, start, end,
                    audio_text, corrected_text, visual_text, frame_path, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.segment_id,
                    record.video_id,
                    record.subject,
                    record.title,
                    record.source_file,
                    record.start,
                    record.end,
                    record.audio_text,
                    record.corrected_text,
                    record.visual_text,
                    record.frame_path,
                    record.status,
                ),
            )
            connection.execute(
                "INSERT INTO segments_fts(rowid, title, audio_text, corrected_text, visual_text) VALUES (?, ?, ?, ?, ?)",
                (cursor.lastrowid, record.title, record.audio_text, record.corrected_text, record.visual_text),
            )
        connection.commit()
    finally:
        connection.close()


def search_index(index_path: Path, query: str, limit: int = 5) -> list[dict[str, Any]]:
    if not index_path.exists():
        raise PipelineError(f"Index does not exist: {index_path}")

    fts_query = _fts_query(query)
    connection = sqlite3.connect(index_path)
    try:
        connection.row_factory = sqlite3.Row
        try:
            rows = connection.execute(
                """
                SELECT
                    s.segment_id, s.video_id, s.subject, s.title, s.source_file,
                    s.start, s.end, s.audio_text, s.corrected_text, s.visual_text,
                    s.frame_path, s.status, bm25(segments_fts) AS score
                FROM segments_fts
                JOIN segments s ON s.rowid = segments_fts.rowid
                WHERE segments_fts MATCH ?
                ORDER BY score
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []

        if not rows:
            like = f"%{query}%"
            rows = connection.execute(
                """
                SELECT segment_id, video_id, subject, title, source_file, start, end,
                       audio_text, corrected_text, visual_text, frame_path, status,
                       0.0 AS score
                FROM segments
                WHERE title LIKE ? OR audio_text LIKE ? OR corrected_text LIKE ? OR visual_text LIKE ?
                LIMIT ?
                """,
                (like, like, like, like, limit),
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _fts_query(query: str) -> str:
    cleaned = query.strip().replace('"', '""')
    if not cleaned:
        raise PipelineError("Search query must not be empty")
    terms = [term for term in re.split(r"\s+", cleaned) if term]
    return " OR ".join(f'"{term}"' for term in terms)


def run_doctor(video_dir: Path, api_file: Path) -> dict[str, Any]:
    checks: dict[str, Any] = {
        "python": sys.version.split()[0],
        "videos": len(list(video_dir.glob("*.mp4"))) if video_dir.exists() else 0,
        "ffmpeg": Path(imageio_ffmpeg.get_ffmpeg_exe()).exists(),
        "sqlite_fts5": _sqlite_has_fts5(),
        "api_config_present": read_api_config(api_file) is not None,
    }
    try:
        import whisper  # noqa: F401

        checks["whisper_import"] = True
    except Exception as exc:
        checks["whisper_import"] = str(exc)
    try:
        from rapidocr_onnxruntime import RapidOCR  # noqa: F401

        checks["rapidocr_import"] = True
    except Exception as exc:
        checks["rapidocr_import"] = str(exc)
    return checks


def _sqlite_has_fts5() -> bool:
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE docs USING fts5(text)")
        return True
    except sqlite3.Error:
        return False
    finally:
        connection.close()


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Build and query the teaching-video knowledge base.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="Process videos into structured knowledge files.")
    build_parser.add_argument("--video-dir", type=Path, default=Path("video"))
    build_parser.add_argument("--output-dir", type=Path, default=Path("knowledge base"))
    build_parser.add_argument("--api-file", type=Path, default=Path("API.md"))
    build_parser.add_argument("--whisper-model", default="small")
    build_parser.add_argument("--vision-provider", choices=["auto", "api", "ocr", "both", "none"], default="auto")
    build_parser.add_argument("--max-workers", type=int, default=4)
    build_parser.add_argument("--limit", type=int)
    build_parser.add_argument("--dry-run", action="store_true")

    search_parser = subparsers.add_parser("search", help="Search the SQLite FTS5 index.")
    search_parser.add_argument("query")
    search_parser.add_argument("--index", type=Path, default=Path("knowledge base") / "index.sqlite")
    search_parser.add_argument("--limit", type=int, default=5)

    doctor_parser = subparsers.add_parser("doctor", help="Check local runtime prerequisites.")
    doctor_parser.add_argument("--video-dir", type=Path, default=Path("video"))
    doctor_parser.add_argument("--api-file", type=Path, default=Path("API.md"))

    from .qa.cli import add_qa_parsers, handle_qa_command
    from .report.cli import add_report_parser, handle_report_command
    from .ui import add_ui_parser, handle_ui_command

    add_qa_parsers(subparsers)
    add_report_parser(subparsers)
    add_ui_parser(subparsers)

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_knowledge_base(
                BuildConfig(
                    video_dir=args.video_dir,
                    output_dir=args.output_dir,
                    api_file=args.api_file,
                    whisper_model=args.whisper_model,
                    vision_provider=args.vision_provider,
                    max_workers=args.max_workers,
                    limit=args.limit,
                    dry_run=args.dry_run,
                )
            )
            print(json.dumps(asdict(result) | {
                "manifest_path": str(result.manifest_path),
                "segments_path": str(result.segments_path),
                "index_path": str(result.index_path),
            }, ensure_ascii=False, indent=2))
        elif args.command == "search":
            print(json.dumps(search_index(args.index, args.query, args.limit), ensure_ascii=False, indent=2))
        elif args.command == "doctor":
            print(json.dumps(run_doctor(args.video_dir, args.api_file), ensure_ascii=False, indent=2))
        elif handle_qa_command(args):
            pass
        elif handle_report_command(args):
            pass
        elif handle_ui_command(args):
            pass
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
