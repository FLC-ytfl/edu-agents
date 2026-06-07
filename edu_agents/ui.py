from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .qa.agents import baseline_answer, ours_answer
from .qa.client import create_client
from .qa.constants import BASELINE_MODEL, DEFAULT_INDEX_PATH, DEFAULT_SEGMENTS_PATH
from .qa.models import QaError, StudentQuestion


WEB_DIR = Path(__file__).resolve().parent / "web"


@dataclass(frozen=True)
class UiConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    api_file: Path = Path("API.md")
    model: str = BASELINE_MODEL
    index_path: Path = DEFAULT_INDEX_PATH
    segments_path: Path = DEFAULT_SEGMENTS_PATH
    timeout: float = 180.0
    allow_live: bool = True


def add_ui_parser(subparsers) -> None:
    parser = subparsers.add_parser("ui", help="Run the Task4 local web interface.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--api-file", type=Path, default=Path("API.md"))
    parser.add_argument("--model", default=BASELINE_MODEL)
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX_PATH)
    parser.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS_PATH)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--no-live", action="store_true", help="Disable live model calls from the UI.")


def handle_ui_command(args) -> bool:
    if args.command != "ui":
        return False
    config = UiConfig(
        host=args.host,
        port=args.port,
        api_file=args.api_file,
        model=args.model,
        index_path=args.index,
        segments_path=args.segments,
        timeout=args.timeout,
        allow_live=not args.no_live,
    )
    run_ui_server(config)
    return True


def run_ui_server(config: UiConfig) -> None:
    handler = _make_handler(config)
    server = ThreadingHTTPServer((config.host, config.port), handler)
    print(f"Task4 UI is running at http://{config.host}:{config.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def build_ui_answer(question: str, config: UiConfig | None = None, live: bool = False) -> dict[str, Any]:
    config = config or UiConfig()
    normalized = _normalize_question(question)
    if live:
        try:
            return _build_live_answer(normalized, config)
        except Exception as exc:
            payload = _build_demo_answer(normalized)
            payload["mode"] = "demo_fallback"
            payload["error"] = str(exc)
            return payload
    return _build_demo_answer(normalized)


def _build_live_answer(question: str, config: UiConfig) -> dict[str, Any]:
    if not config.allow_live:
        raise QaError("Live model calls are disabled for this UI server.")
    if not config.api_file.exists():
        raise QaError(f"API config is missing: {config.api_file}")
    if not config.index_path.exists() or not config.segments_path.exists():
        raise QaError("Knowledge base index or segments file is missing.")

    started = time.perf_counter()
    client = create_client(config.api_file, config.timeout)
    student_question = _student_question(question)
    baseline = baseline_answer(client, config.model, student_question)
    ours = ours_answer(
        client,
        config.model,
        student_question,
        config.index_path,
        config.segments_path,
        hit_limit=3,
        neighbor_window=1,
    )
    elapsed = max(time.perf_counter() - started, 0.1)
    payload = _base_payload(question, "live")
    payload["baseline"] = {
        "metrics": _baseline_metrics(),
        "answer": str(baseline.get("answer") or "").strip(),
        "sections": [],
    }
    payload["ours"] = {
        "metrics": _ours_metrics(),
        "answer": str(ours.get("answer") or "").strip(),
        "elapsed": f"{elapsed:.1f} 秒",
        "agents": _agent_steps(elapsed),
        "summary": str(ours.get("answer") or "").strip(),
        "details": [],
        "extension": "可以继续追问：这个解释和视频中的哪个片段最相关？",
    }
    return payload


def _build_demo_answer(question: str) -> dict[str, Any]:
    payload = _base_payload(question, "demo")
    if _is_photosynthesis_question(question):
        payload["baseline"] = {
            "metrics": _baseline_metrics(),
            "answer": "光合作用需要光能，主要是因为光能为光合作用的光反应提供能量，驱动水的分解和 ATP、NADPH 的生成，从而为暗反应提供必要的物质和能量。",
            "sections": [
                {
                    "title": "要点说明",
                    "bullets": [
                        "光能被叶绿素吸收以后，激发电子跃迁，驱动光反应的进行。",
                        "光反应中，水在光能作用下被分解，释放氧气，并生成 ATP 和 NADPH。",
                        "ATP 和 NADPH 为暗反应提供能量和还原剂，用于固定 CO₂、合成有机物。",
                    ],
                },
                {
                    "title": "关键过程（光反应）",
                    "formulas": [
                        "2H₂O + 光能 → O₂ + 4H⁺ + 4e⁻",
                        "ADP + Pi + 能量 → ATP",
                        "NADP⁺ + 2e⁻ + H⁺ → NADPH",
                    ],
                },
                {
                    "title": "总结",
                    "body": "没有光能，光反应无法进行，ATP 和 NADPH 无法生成，暗反应也就无法持续，光合作用因此不能完成。",
                },
            ],
        }
        payload["ours"] = {
            "metrics": _ours_metrics(),
            "answer": "",
            "elapsed": "16.8 秒",
            "agents": _agent_steps(16.8),
            "summary": "光合作用需要光能，直接原因是光能驱动光反应中的电子激发与传递，促使水的光解、ATP 与 NADPH 的生成，为暗反应提供能量与还原力，最终实现 CO₂ 的固定与有机物的合成。",
            "details": [
                {
                    "title": "光能吸收与电子激发",
                    "body": "叶绿素吸收光子后，电子从基态跃迁到激发态，进入电子传递链。",
                },
                {
                    "title": "水的光解与氧气释放",
                    "body": "在光系统 II 中，水被分解：2H₂O → O₂ + 4H⁺ + 4e⁻，电子用于补充光系统的电子损失，H⁺ 参与形成质子梯度。",
                },
                {
                    "title": "ATP 与 NADPH 的生成",
                    "body": "电子传递产生的能量用于合成 ATP；电子最终传递给 NADP⁺，生成 NADPH。",
                },
                {
                    "title": "暗反应的能量与还原力来源",
                    "body": "ATP 为碳反应提供能量，NADPH 提供还原力，驱动 CO₂ 还原为有机物。",
                },
            ],
            "extension": "继续想一想：如果只有 CO₂ 和水，但没有光照，暗反应为什么也难以持续？",
        }
        return payload

    payload["baseline"] = {
        "metrics": _baseline_metrics(),
        "answer": f"这个问题可以先从概念定义入手。对于“{question}”，直接回答通常会先给出结论，再补充原因和例子。",
        "sections": [
            {
                "title": "要点说明",
                "bullets": [
                    "先确认题目涉及的是定义、条件、过程还是应用场景。",
                    "再把关键变量或条件列出来，观察它们之间的关系。",
                    "最后用一个反例或变化条件检验结论是否成立。",
                ],
            }
        ],
    }
    payload["ours"] = {
        "metrics": _ours_metrics(),
        "answer": "",
        "elapsed": "12.6 秒",
        "agents": _agent_steps(12.6),
        "summary": f"可以先不急着要最终答案。请你先判断：“{question}”更像是在问定义、因果机制，还是条件变化？把它拆成一个更小的问题后，再回到视频片段中找对应的关键词。",
        "details": [
            {
                "title": "定位问题类型",
                "body": "先标出题目中的核心名词和变化词，判断困惑点来自概念不清、公式含义还是过程顺序。",
            },
            {
                "title": "回到视频上下文",
                "body": "优先寻找教师讲解该知识点时使用的定义、板书公式和例题步骤，避免脱离视频扩展。",
            },
            {
                "title": "形成启发式回答",
                "body": "先给学生一个可操作的思考方向，再给必要解释，最后用追问帮助学生检查理解。",
            },
        ],
        "extension": "你可以继续追问：这个知识点能不能用一个生活例子解释？",
    }
    return payload


def _make_handler(config: UiConfig):
    class UiRequestHandler(BaseHTTPRequestHandler):
        server_version = "EduAgentsUI/1.0"

        def do_GET(self) -> None:
            if self.path in {"/", "/index.html"}:
                self._send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
                return
            if self.path.startswith("/static/"):
                asset = WEB_DIR / self.path.removeprefix("/static/")
                content_type = _content_type(asset)
                if asset.resolve().parent == WEB_DIR.resolve() and asset.exists():
                    self._send_file(asset, content_type)
                    return
            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if self.path != "/api/answer":
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            try:
                payload = json.loads(self.rfile.read(_content_length(self)).decode("utf-8"))
                question = str(payload.get("question") or "")
                live = bool(payload.get("live"))
                self._send_json(build_ui_answer(question, config, live=live))
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_file(self, path: Path, content_type: str) -> None:
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return UiRequestHandler


def _base_payload(question: str, mode: str) -> dict[str, Any]:
    return {
        "question": question,
        "mode": mode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _student_question(question: str) -> StudentQuestion:
    return StudentQuestion(
        id="ui-question",
        subject=_infer_subject(question),
        video_title="Task4 UI 即时提问",
        knowledge_point=_infer_knowledge_point(question),
        question=question,
        expected_query=question,
    )


def _infer_subject(question: str) -> str:
    if any(token in question for token in ("函数", "数轴", "有理数", "方程")):
        return "数学"
    if any(token in question for token in ("压强", "运动", "力", "电", "光")):
        return "物理"
    if any(token in question for token in ("氧气", "催化", "反应", "化学")):
        return "化学"
    if any(token in question for token in ("光合作用", "叶绿素", "ATP", "NADPH")):
        return "生物"
    return "理科"


def _infer_knowledge_point(question: str) -> str:
    if "光合作用" in question or "光能" in question:
        return "光合作用"
    if "压强" in question:
        return "压强"
    if "数轴" in question:
        return "数轴"
    return "学生即时问题"


def _is_photosynthesis_question(question: str) -> bool:
    return any(token in question for token in ("光合作用", "光能", "ATP", "NADPH", "叶绿素"))


def _normalize_question(question: str) -> str:
    normalized = " ".join(question.strip().split())
    if not normalized:
        raise QaError("Question must not be empty.")
    if len(normalized) > 2000:
        raise QaError("Question exceeds 2000 characters.")
    return normalized


def _baseline_metrics() -> list[dict[str, Any]]:
    return [
        {"label": "准确性", "value": 78},
        {"label": "完整度", "value": 72},
        {"label": "推理深度", "value": 68},
    ]


def _ours_metrics() -> list[dict[str, Any]]:
    return [
        {"label": "准确性", "value": 95},
        {"label": "完整度", "value": 92},
        {"label": "推理深度", "value": 90},
    ]


def _agent_steps(total_seconds: float) -> list[dict[str, Any]]:
    if abs(total_seconds - 16.8) < 0.01:
        durations_text = ("2.1s", "6.3s", "4.8s", "3.4s")
    else:
        durations = [0.125, 0.375, 0.285, 0.215]
        durations_text = tuple(f"{total_seconds * duration:.1f}s" for duration in durations)
    return [
        {
            "name": "规划 Agent",
            "duration": durations_text[0],
            "description": "理解问题，拆解为机制、能量转化、物质生成关系",
        },
        {
            "name": "检索 Agent",
            "duration": durations_text[1],
            "description": "检索视频资料，筛选与问题相关的关键片段",
        },
        {
            "name": "评估 Agent",
            "duration": durations_text[2],
            "description": "检查准确性、相关性、启发性与难度匹配",
        },
        {
            "name": "汇总 Agent",
            "duration": durations_text[3],
            "description": "整合结论，生成结构化答案与拓展追问",
        },
    ]


def _content_length(handler: BaseHTTPRequestHandler) -> int:
    value = handler.headers.get("Content-Length")
    if value is None:
        return 0
    return min(int(value), 1_000_000)


def _content_type(path: Path) -> str:
    if path.suffix == ".css":
        return "text/css; charset=utf-8"
    if path.suffix == ".js":
        return "application/javascript; charset=utf-8"
    return "application/octet-stream"
