import io
import json
import os
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import ANY, call, patch
from streamlit.testing.v1 import AppTest
import chatbot
import evaluate

ROOT = Path(__file__).parent


class TestChat(unittest.TestCase):
    def setUp(self):
        self.tracer = self.enterContext(patch("tracing._client")).return_value
        self.enterContext(patch.dict(os.environ, {"GROQ_API_KEY": "test-only"}))
        self.client = self.enterContext(patch("chatbot.HTTPSConnection"))
        self.connection = self.client.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = json.dumps({
            "model": chatbot.MODEL,
            "usage": {"prompt_tokens": 42, "completion_tokens": 7},
            "choices": [{"finish_reason": "stop", "message": {"content": "Demo reply"}}],
        }).encode()

    def test_usage(self):
        metrics = {}
        chatbot.answer([{"role": "user", "content": "Hi"}], metrics=metrics)
        self.assertEqual(metrics, {"http_status": 200, "input_tokens": 42, "output_tokens": 7})

    def test_chat(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        self.assertFalse(app.toggle)
        self.assertEqual(len(app.info), 1)
        self.assertIn("under development", app.info[0].value)
        self.assertIn("financial decisions", app.info[0].value)
        self.assertTrue(any("Groq receives" in item.value for item in app.caption))
        self.assertEqual([b.label for b in app.button], ["New chat"])
        for q in ("What is a dispute?", "How long?"):
            app.chat_input[0].set_value(q).run()
            self.assertFalse(app.exception)
        self.client.assert_called_with("api.groq.com", timeout=60)
        request = self.connection.request.call_args
        self.assertEqual(request.args[:2], ("POST", "/openai/v1/chat/completions"))
        self.assertEqual(request.kwargs["headers"]["Authorization"], "Bearer test-only")
        data = json.loads(request.args[2])
        self.assertEqual(data["model"], "openai/gpt-oss-20b")
        for k, value in chatbot.SETTINGS.items():
            self.assertEqual(data[k], value)
        self.assertEqual([m["role"] for m in data["messages"]], ["system", "user", "assistant", "user"])
        self.assertEqual(data["messages"][0]["content"], chatbot.SYSTEM)
        self.assertEqual(data["messages"][-1]["content"], "How long?")
        self.assertEqual(len(app.chat_message), 4)
        self.assertEqual(self.tracer.start_observation.call_count, 2)
        generation = self.tracer.start_observation.return_value
        self.assertEqual(generation.end.call_count, 2)
        self.assertEqual(generation.update.call_args.kwargs["usage_details"],
                         {"input": 42, "output": 7, "total": 49})
        for private in ("What is a dispute?", "How long?", "Demo reply", chatbot.SYSTEM, "test-only"):
            self.assertNotIn(private, str(self.tracer.mock_calls))
        app.button[0].click().run()
        self.assertEqual(len(app.chat_message), 0)
        self.assertEqual(self.tracer.start_observation.call_count, 2)

    def test_trace_failure_does_not_break_chat(self):
        self.tracer.start_observation.side_effect = RuntimeError("telemetry offline")
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        with self.assertLogs(level="WARNING"):
            app.chat_input[0].set_value("Question").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["groq_messages"][-1]["content"], "Demo reply")

    def test_cached_tokens_and_speed(self):
        data = json.loads(self.response.read.return_value)
        data["usage"].update(prompt_tokens_details={"cached_tokens": 10}, completion_time=0.25)
        self.response.read.return_value = json.dumps(data).encode()
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        app.chat_input[0].set_value("Question").run()
        details = self.tracer.start_observation.return_value.update.call_args.kwargs
        self.assertEqual(details["metadata"]["tokens_per_second"], 28)
        self.assertAlmostEqual(details["cost_details"]["total"], (32*.17 + 10*.09 + 7*.36)/1e6, places=12)

    def test_missing_key_and_local_secrets(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            secrets = Path(folder) / "secrets.toml"
            with patch.object(chatbot, "SECRETS", secrets):
                with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
                    chatbot.answer([])
                self.client.assert_not_called()
                secrets.write_text('GROQ_API_KEY = "file-only"')
                self.assertEqual(chatbot.api_key(), "file-only")

    def test_session_limit_survives_new_chat(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        for _ in range(5):
            app.chat_input[0].set_value("What is a dispute?").run()
        app.button[0].click().run()
        app.chat_input[0].set_value("Another question").run()
        self.assertIn("five questions", app.warning[0].value)
        self.assertEqual(self.connection.request.call_count, 5)
        self.assertEqual(self.tracer.start_observation.call_count, 5)

    def test_rate_limit(self):
        self.response.status = 429
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        app.chat_input[0].set_value("Hello").run()
        self.assertIn("limit", app.error[0].value)
        self.assertEqual(app.session_state["groq_messages"], [])
        self.connection.request.assert_called_once()
        details = self.tracer.start_observation.return_value.update.call_args.kwargs
        self.assertEqual(details["level"], "ERROR")
        self.assertEqual(details["status_message"], "rate_limit")
        self.assertIsNone(details["usage_details"])
        self.assertIsNone(details["cost_details"])

    def test_reject_unusable_replies(self):
        for status, reply in [
            (401, {"error": "test-only"}),
            (503, {}),
            (200, {"model": "other"}),
            (200, {"model": chatbot.MODEL, "choices": [{"finish_reason": "length"}]}),
            (200, {"model": chatbot.MODEL, "choices": []}),
        ]:
            self.response.status = status
            self.response.read.return_value = json.dumps(reply).encode()
            with self.assertRaises(RuntimeError) as error:
                chatbot.answer([])
            self.assertNotIn("test-only", str(error.exception))


class TestEvaluation(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.results = Path(folder.name)
        self.enterContext(patch.object(evaluate, "RESULTS", self.results))
        self.model = self.enterContext(patch("evaluate.answer", return_value="Demo reply"))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def test_run(self):
        cases = evaluate.read(evaluate.CASES)
        evaluate.main([])
        self.assertEqual(self.model.call_args_list, [
            call([{"role": "user", "content": c["question"]}], metrics=ANY) for c in cases
        ])
        baseline = self.results / "groq-baseline.json"
        self.assertIn("latency_ms", evaluate.read(baseline)[0]["metrics"])
        original = baseline.read_bytes()
        with self.assertRaisesRegex(SystemExit, "already exists"):
            evaluate.main(["groq-baseline"])
        evaluate.main([])
        self.assertEqual(len(list(self.results.glob("run-*.json"))), 1)
        self.assertEqual(baseline.read_bytes(), original)

    def test_review_and_compare(self):
        for name, grade in [("groq-baseline", "p"), ("next", "f")]:
            evaluate.main([name])
            with patch("builtins.input", return_value=grade):
                evaluate.main(["--review", name])
        self.model.reset_mock()
        with patch("builtins.input", side_effect=AssertionError("Already graded")):
            evaluate.main(["--review", "groq-baseline"])
        with redirect_stdout(io.StringIO()) as summary:
            evaluate.main(["--compare"])
        self.assertRegex(summary.getvalue(), r"groq-baseline\s+openai/gpt-oss-20b\s+8/8")
        self.assertRegex(summary.getvalue(), r"next\s+openai/gpt-oss-20b\s+0/8\s+-8")
        self.model.assert_not_called()

    def test_legacy_baseline_is_preserved(self):
        legacy = self.results / "baseline.json"
        evaluate.save(legacy, [{"model": "llama3.2:3b"}])
        original = legacy.read_bytes()
        cases = evaluate.read(evaluate.CASES)
        score = {"passed": ["08"], "cases": cases}
        evaluate.save(self.results / "scores/baseline.json", score)
        evaluate.main([])
        evaluate.save(self.results / "scores/groq-baseline.json", score)
        evaluate.main(["--compare"])
        self.assertEqual(legacy.read_bytes(), original)
        self.assertIn("Different model or settings", self.output.getvalue())
        self.assertIn("Reference", self.output.getvalue())
        self.assertFalse(evaluate.same_model([{
            "model": chatbot.MODEL, "provider": "groq",
            "settings": dict(chatbot.SETTINGS, temperature=1),
        }]))

    def test_cancel_review(self):
        evaluate.main(["trial"])
        with patch("builtins.input", side_effect=["p", EOFError()]):
            with self.assertRaisesRegex(SystemExit, "Cancelled"):
                evaluate.main(["--review", "trial"])
        self.assertTrue((self.results / "trial.json").exists())
        self.assertFalse((self.results / "scores/trial.json").exists())
        evaluate.main(["--compare"])
        self.assertIn("Needs review", self.output.getvalue())

    def test_model_failure(self):
        self.model.side_effect = ["first answer", RuntimeError("offline")]
        with self.assertRaisesRegex(SystemExit, "offline"):
            evaluate.main(["trial"])
        self.assertFalse((self.results / "trial.json").exists())
