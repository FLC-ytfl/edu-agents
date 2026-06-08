import json
import tempfile
import unittest
from pathlib import Path

from edu_agents.qa.models import QaError
from edu_agents.ui import UiConfig, UiRequestSettings, build_ui_answer, build_ui_config_payload


class UiTests(unittest.TestCase):
    def test_live_failure_can_fall_back_to_explicit_simulation(self):
        payload = build_ui_answer("什么是牛顿第三定律？", UiConfig(allow_live=False))

        self.assertEqual(payload["mode"], "simulated_fallback")
        self.assertIn("模拟兜底", payload["baseline"]["metrics"][1]["value"])
        self.assertIn("Live model calls are disabled", payload["error"])

    def test_live_failure_can_disable_simulation(self):
        payload = build_ui_answer(
            "什么是牛顿第三定律？",
            UiConfig(allow_live=False),
            UiRequestSettings(fallback_enabled=False),
        )

        self.assertEqual(payload["mode"], "live_error")
        self.assertIn("真实 Baseline 调用失败", payload["baseline"]["answer"])

    def test_empty_question_is_rejected(self):
        with self.assertRaises(QaError):
            build_ui_answer("  ")

    def test_config_payload_uses_api_md_model_without_leaking_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            api_file = Path(tmp) / "API.md"
            api_file.write_text(
                "API接口：https://example.test/v1\nmodel：gpt-5.5,Qwen3\nAPI-key：secret-value\n",
                encoding="utf-8",
            )

            payload = build_ui_config_payload(UiConfig(api_file=api_file))

        serialized = json.dumps(payload, ensure_ascii=False)
        self.assertEqual(payload["apiBase"], "https://example.test/v1")
        self.assertEqual(payload["model"], "gpt-5.5")
        self.assertEqual(payload["models"], ["gpt-5.5", "Qwen3"])
        self.assertTrue(payload["hasApiKey"])
        self.assertNotIn("secret-value", serialized)

    def test_unfinished_feature_message_is_present(self):
        with open("edu_agents/web/app.js", encoding="utf-8") as handle:
            script = handle.read()

        self.assertIn("系统正在完善，请稍后展示。", script)

    def test_frontend_has_ai_settings_and_request_contract(self):
        with open("edu_agents/web/index.html", encoding="utf-8") as handle:
            markup = handle.read()
        with open("edu_agents/web/app.js", encoding="utf-8") as handle:
            script = handle.read()
        with open("edu_agents/ui.py", encoding="utf-8") as handle:
            ui_source = handle.read()

        self.assertIn("AI 配置", markup)
        self.assertIn("apiBaseInput", markup)
        self.assertIn("apiKeyInput", markup)
        self.assertIn("modelInput", markup)
        self.assertIn("fallbackEnabled", markup)
        self.assertIn('placeholder="请输入你的问题..."', markup)
        self.assertIn("<textarea id=\"questionInput\" maxlength=\"2000\" rows=\"3\" placeholder=\"请输入你的问题...\"></textarea>", markup)
        self.assertNotIn("为什么光合作用需要光能", markup)
        self.assertNotIn("什么是牛顿第三定律", markup)
        self.assertNotIn("data-question", markup)
        self.assertNotIn("liveMode", markup)
        self.assertNotIn("localFallback", script)
        self.assertIn('fetch("/api/config")', script)
        self.assertIn('fetch("/api/test"', script)
        self.assertIn("JSON.stringify({ question, settings: state.settings })", script)
        self.assertIn("simulated_fallback", ui_source)
        self.assertNotIn("_build_demo_answer", ui_source)
        self.assertIn("clientErrorPayload(question", script)
        self.assertIn("renderReadyState()", script)
        self.assertEqual(UiConfig().timeout, 180.0)
        self.assertEqual(UiConfig().model, "")


if __name__ == "__main__":
    unittest.main()
