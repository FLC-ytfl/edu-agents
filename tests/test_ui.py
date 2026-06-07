import unittest

from edu_agents.qa.models import QaError
from edu_agents.ui import UiConfig, build_ui_answer


class UiTests(unittest.TestCase):
    def test_demo_answer_matches_task4_comparison_shape(self):
        payload = build_ui_answer("为什么光合作用需要光能？")

        self.assertEqual(payload["mode"], "demo")
        self.assertEqual(payload["baseline"]["metrics"][0]["label"], "准确性")
        self.assertEqual(payload["ours"]["agents"][0]["name"], "规划 Agent")
        self.assertEqual(payload["ours"]["elapsed"], "16.8 秒")
        self.assertIn("光合作用需要光能", payload["ours"]["summary"])

    def test_empty_question_is_rejected(self):
        with self.assertRaises(QaError):
            build_ui_answer("  ")

    def test_unfinished_feature_message_is_present(self):
        with open("edu_agents/web/app.js", encoding="utf-8") as handle:
            script = handle.read()

        self.assertIn("系统正在完善，请稍后展示。", script)

    def test_live_qa_is_the_frontend_default(self):
        with open("edu_agents/web/index.html", encoding="utf-8") as handle:
            markup = handle.read()
        with open("edu_agents/web/app.js", encoding="utf-8") as handle:
            script = handle.read()

        self.assertIn('id="liveMode" type="checkbox" checked', markup)
        self.assertIn("shouldUseLiveQa()", script)
        self.assertIn("submitQuestion({ silent: true, live: false })", script)

    def test_live_failure_falls_back_to_demo_payload(self):
        payload = build_ui_answer("压强为什么和受力面积有关？", UiConfig(allow_live=False), live=True)

        self.assertEqual(payload["mode"], "demo_fallback")
        self.assertIn("Live model calls are disabled", payload["error"])


if __name__ == "__main__":
    unittest.main()
