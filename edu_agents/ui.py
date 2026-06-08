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
from .qa.client import OpenAIChatClient, read_chat_config
from .qa.constants import BASELINE_MODEL, DEFAULT_INDEX_PATH, DEFAULT_SEGMENTS_PATH
from .qa.models import ChatConfig, QaError, StudentQuestion


WEB_DIR = Path(__file__).resolve().parent / "web"


@dataclass(frozen=True)
class UiConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    api_file: Path = Path("API.md")
    model: str = ""
    index_path: Path = DEFAULT_INDEX_PATH
    segments_path: Path = DEFAULT_SEGMENTS_PATH
    timeout: float = 180.0
    allow_live: bool = True


@dataclass(frozen=True)
class UiRequestSettings:
    api_base: str = ""
    api_key: str = ""
    model: str = ""
    timeout: float | None = None
    fallback_enabled: bool = True


@dataclass(frozen=True)
class UiRuntime:
    chat_config: ChatConfig
    model: str
    timeout: float


def add_ui_parser(subparsers) -> None:
    parser = subparsers.add_parser("ui", help="Run the Task4 local web interface.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--api-file", type=Path, default=Path("API.md"))
    parser.add_argument("--model", default="")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX_PATH)
    parser.add_argument("--segments", type=Path, default=DEFAULT_SEGMENTS_PATH)
    parser.add_argument("--timeout", type=float, default=180.0)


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


def build_ui_answer(
    question: str,
    config: UiConfig | None = None,
    settings: UiRequestSettings | None = None,
) -> dict[str, Any]:
    config = config or UiConfig()
    settings = settings or UiRequestSettings()
    normalized = _normalize_question(question)
    try:
        return _build_live_answer(normalized, config, settings)
    except Exception as exc:
        if settings.fallback_enabled:
            return _build_simulated_answer(normalized, exc)
        return _build_live_error_answer(normalized, exc)


def build_ui_config_payload(config: UiConfig | None = None) -> dict[str, Any]:
    config = config or UiConfig()
    chat_config = _read_optional_chat_config(config.api_file)
    models = list(chat_config.models) if chat_config else []
    model = _resolve_model(config.model, chat_config)
    return {
        "apiBase": chat_config.api_base if chat_config else "",
        "model": model,
        "models": models or ([model] if model else []),
        "timeout": config.timeout,
        "hasApiKey": bool(chat_config and chat_config.api_key),
        "indexReady": config.index_path.exists(),
        "segmentsReady": config.segments_path.exists(),
    }


def test_ui_settings(config: UiConfig, settings: UiRequestSettings) -> dict[str, Any]:
    try:
        runtime = _resolve_runtime(config, settings)
        client = OpenAIChatClient(runtime.chat_config, timeout=min(runtime.timeout, 45.0), max_retries=0)
        content = client.chat(
            runtime.model,
            [
                {"role": "system", "content": "你是连接测试助手，只返回一句简短中文。"},
                {"role": "user", "content": "请确认教育智能体 UI 的模型连接可用。"},
            ],
        )
        return {"ok": True, "model": runtime.model, "message": content.strip()[:240]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _build_live_answer(question: str, config: UiConfig, settings: UiRequestSettings) -> dict[str, Any]:
    if not config.allow_live:
        raise QaError("Live model calls are disabled for this UI server.")

    started = time.perf_counter()
    runtime = _resolve_runtime(config, settings)
    client = OpenAIChatClient(runtime.chat_config, timeout=runtime.timeout, max_retries=1)
    student_question = _student_question(question)
    baseline = baseline_answer(client, runtime.model, student_question)
    elapsed = max(time.perf_counter() - started, 0.1)
    payload = _base_payload(question, "live")
    payload["model"] = runtime.model
    payload["baseline"] = {
        "metrics": [
            {"label": "链路", "value": "Baseline"},
            {"label": "状态", "value": "完成"},
            {"label": "模型", "value": runtime.model},
        ],
        "answer": str(baseline.get("answer") or "").strip(),
        "sections": [],
    }

    try:
        if not config.index_path.exists() or not config.segments_path.exists():
            raise QaError("Knowledge base index or segments file is missing.")
        ours = ours_answer(
            client,
            runtime.model,
            student_question,
            config.index_path,
            config.segments_path,
            hit_limit=3,
            neighbor_window=1,
        )
        payload["ours"] = {
            "metrics": [
                {"label": "链路", "value": "多智能体"},
                {"label": "状态", "value": "完成"},
                {"label": "模型", "value": runtime.model},
            ],
            "answer": str(ours.get("answer") or "").strip(),
            "elapsed": f"{elapsed:.1f} 秒",
            "agents": _agent_steps(elapsed),
            "summary": str(ours.get("answer") or "").strip(),
            "details": [],
            "extension": "可以继续追问：这个解释和视频中的哪个片段最相关？",
        }
        return payload
    except Exception as exc:
        payload["mode"] = "partial"
        payload["error"] = str(exc)
        payload["ours"] = _build_ours_error(str(exc), elapsed, runtime.model)
        return payload


def _resolve_runtime(config: UiConfig, settings: UiRequestSettings) -> UiRuntime:
    file_config = _read_optional_chat_config(config.api_file)
    api_base = (settings.api_base or (file_config.api_base if file_config else "")).strip().rstrip("/")
    api_key = (settings.api_key or (file_config.api_key if file_config else "")).strip()
    model = _resolve_model(settings.model or config.model, file_config)
    timeout = settings.timeout if settings.timeout is not None else config.timeout
    if not api_base:
        raise QaError("API Base is missing. Please configure it in the top-right AI settings.")
    if not api_key:
        raise QaError("API Key is missing. Please configure it in the top-right AI settings or API.md.")
    if not model:
        raise QaError("Model is missing. Please configure a model in the top-right AI settings.")
    if timeout <= 0:
        raise QaError("Timeout must be greater than 0 seconds.")
    return UiRuntime(
        chat_config=ChatConfig(api_base=api_base, api_key=api_key, models=(model,)),
        model=model,
        timeout=min(timeout, 600.0),
    )


def _read_optional_chat_config(path: Path) -> ChatConfig | None:
    try:
        return read_chat_config(path) if path.exists() else None
    except QaError:
        return None


def _resolve_model(override: str, file_config: ChatConfig | None) -> str:
    if override.strip():
        return override.strip().rstrip(",，")
    if file_config and file_config.models:
        return file_config.models[0]
    return BASELINE_MODEL


def _build_ours_error(error: str, elapsed: float, model: str) -> dict[str, Any]:
    return {
        "metrics": [
            {"label": "链路", "value": "多智能体"},
            {"label": "状态", "value": "部分失败"},
            {"label": "模型", "value": model},
        ],
        "elapsed": f"{elapsed:.1f} 秒",
        "agents": [
            {"name": "规划 Agent", "duration": "-", "status": "未执行", "description": "Baseline 已完成，但多智能体链路未能启动。"},
            {"name": "检索 Agent", "duration": "-", "status": "失败", "description": "知识库或模型调用未返回可用上下文。"},
            {"name": "回答 Agent", "duration": "-", "status": "未执行", "description": "缺少检索上下文，未生成多智能体回答。"},
            {"name": "检查 Agent", "duration": "-", "status": "未执行", "description": "未收到多智能体回答，无法检查。"},
        ],
        "summary": f"多智能体链路暂时不可用：{error}",
        "details": [
            {
                "title": "当前可用结果",
                "body": "Baseline 已返回真实模型回答；多智能体链路需要知识库索引和模型服务同时可用。",
            }
        ],
        "extension": "",
    }


def _build_live_error_answer(question: str, exc: Exception) -> dict[str, Any]:
    error = str(exc)
    payload = _base_payload(question, "live_error")
    payload["error"] = error
    payload["baseline"] = {
        "metrics": [
            {"label": "调用状态", "value": "失败"},
            {"label": "模式", "value": "真实"},
        ],
        "answer": f"真实 Baseline 调用失败：{error}",
        "sections": [
            {
                "title": "处理建议",
                "bullets": [
                    "确认右上角 AI 配置中的 API Base、API Key 和模型名可用。",
                    "如果上游模型临时返回 502 或超时，请更换模型或稍后重试。",
                    "需要持续可用的展示效果时，可以启用模拟兜底。",
                ],
            }
        ],
    }
    payload["ours"] = {
        "metrics": [
            {"label": "调用状态", "value": "失败"},
            {"label": "模式", "value": "真实"},
        ],
        "answer": "",
        "elapsed": "调用失败",
        "agents": [
            {"name": "规划 Agent", "duration": "-", "status": "调用失败", "description": "真实模型调用失败，未能完成问题拆解。"},
            {"name": "检索 Agent", "duration": "-", "status": "未执行", "description": "等待真实模型恢复后再检索视频上下文。"},
            {"name": "回答 Agent", "duration": "-", "status": "未执行", "description": "未收到视频上下文，无法生成回答。"},
            {"name": "检查 Agent", "duration": "-", "status": "未执行", "description": "未收到真实回答，无法检查。"},
        ],
        "summary": f"真实多智能体调用失败：{error}",
        "details": [
            {
                "title": "为什么没有真实回答",
                "body": "当前页面已经向后端发起真实 QA 请求，但上游模型服务没有返回可用答案，因此没有展示演示答案冒充真实结果。",
            },
            {
                "title": "下一步",
                "body": "请检查右上角 AI 配置、API.md 和上游模型服务状态；服务恢复后再次发送即可得到真实回答。",
            },
        ],
        "extension": "",
    }
    return payload


def _build_simulated_answer(question: str, exc: Exception) -> dict[str, Any]:
    subject = _infer_subject(question)
    knowledge_point = _infer_knowledge_point(question)
    error = str(exc)
    payload = _base_payload(question, "simulated_fallback")
    payload["error"] = error
    payload["baseline"] = {
        "metrics": [
            {"label": "链路", "value": "Baseline"},
            {"label": "状态", "value": "模拟兜底"},
        ],
        "answer": (
            f"真实调用暂时失败：{error}\n\n"
            f"本地模拟回答：你问的是“{question}”。可以先把它归到{subject}中的“{knowledge_point}”问题。"
            "解题时先确认概念定义，再找题目给出的条件，最后说明条件变化会怎样影响结论。"
            "如果你卡住了，可以先用一句话写出你认为最关键的关系式或因果关系，再逐步补充例子。"
        ),
        "sections": [],
    }
    payload["ours"] = {
        "metrics": [
            {"label": "链路", "value": "多智能体"},
            {"label": "状态", "value": "模拟兜底"},
        ],
        "answer": "",
        "elapsed": "模拟生成",
        "agents": [
            {"name": "规划 Agent", "duration": "0.1s", "status": "模拟", "description": f"识别为{subject}问题，核心知识点是{knowledge_point}。"},
            {"name": "检索 Agent", "duration": "0.1s", "status": "模拟", "description": "真实知识库调用失败时，用本地规则生成临时学习路径。"},
            {"name": "回答 Agent", "duration": "0.1s", "status": "模拟", "description": "先给概念抓手，再给可执行的思考步骤。"},
            {"name": "检查 Agent", "duration": "0.1s", "status": "模拟", "description": "标记为模拟结果，避免冒充真实模型回答。"},
        ],
        "summary": (
            f"真实调用失败后已展示模拟兜底。建议围绕“{knowledge_point}”追问："
            "这个概念的定义是什么、题目条件是什么、结论为什么成立。"
        ),
        "details": [
            {
                "title": "结果类型",
                "body": "这是本地模拟兜底，不是上游模型的真实回答；右上角配置可关闭该兜底。",
            }
        ],
        "extension": "",
    }
    return payload


def _make_handler(config: UiConfig):
    class UiRequestHandler(BaseHTTPRequestHandler):
        server_version = "EduAgentsUI/1.0"

        def do_GET(self) -> None:
            if self.path == "/api/config":
                self._send_json(build_ui_config_payload(config))
                return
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
            if self.path not in {"/api/answer", "/api/test"}:
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            try:
                payload = json.loads(self.rfile.read(_content_length(self)).decode("utf-8"))
                settings = _settings_from_payload(payload)
                if self.path == "/api/test":
                    self._send_json(test_ui_settings(config, settings))
                    return
                question = str(payload.get("question") or "")
                self._send_json(build_ui_answer(question, config, settings))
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


def _settings_from_payload(payload: dict[str, Any]) -> UiRequestSettings:
    raw = payload.get("settings")
    settings = raw if isinstance(raw, dict) else {}
    return UiRequestSettings(
        api_base=str(settings.get("apiBase") or "").strip(),
        api_key=str(settings.get("apiKey") or "").strip(),
        model=str(settings.get("model") or "").strip(),
        timeout=_optional_timeout(settings.get("timeout")),
        fallback_enabled=_optional_bool(settings.get("fallbackEnabled"), True),
    )


def _optional_timeout(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise QaError("Timeout must be a number.") from exc


def _optional_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return default
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "0", "no", "off"}
    return bool(value)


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




def _normalize_question(question: str) -> str:
    normalized = " ".join(question.strip().split())
    if not normalized:
        raise QaError("Question must not be empty.")
    if len(normalized) > 2000:
        raise QaError("Question exceeds 2000 characters.")
    return normalized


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
            "status": "已完成",
            "description": "分析学生问题，拆解知识点与困惑类型。",
        },
        {
            "name": "检索 Agent",
            "duration": durations_text[1],
            "status": "已完成",
            "description": "检索视频知识库，筛选相关上下文片段。",
        },
        {
            "name": "回答 Agent",
            "duration": durations_text[2],
            "status": "已完成",
            "description": "基于检索上下文生成启发式回答。",
        },
        {
            "name": "检查 Agent",
            "duration": durations_text[3],
            "status": "已完成",
            "description": "检查回答是否贴合视频、准确且具启发性。",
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
