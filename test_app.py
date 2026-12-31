import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch
from streamlit.testing.v1 import AppTest
import chatbot
import evaluate

ROOT = Path(__file__).parent


class TestChat(unittest.TestCase):
    @patch("chatbot.urlopen")
    def test_chat(self, mock):
        mock.side_effect = lambda *args, **kwargs: io.BytesIO(b'{"message":{"content":"Demo reply"}}')
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        self.assertFalse(app.toggle)
        self.assertEqual([b.label for b in app.button], ["New chat"])
        for q in ("What is a dispute?", "How long?"):
            app.chat_input[0].set_value(q).run()
            self.assertFalse(app.exception)
        data = json.loads(mock.call_args.args[0].data)
        self.assertEqual([m["role"] for m in data["messages"]], ["system","user","assistant","user"])
        self.assertEqual(data["messages"][0]["content"], chatbot.SYSTEM)
        self.assertEqual(data["messages"][-1]["content"], "How long?")
        self.assertEqual(len(app.chat_message), 4)
        app.button[0].click().run()
        self.assertEqual(len(app.chat_message), 0)

    @patch("chatbot.urlopen", side_effect=ConnectionRefusedError())
    def test_missing_ollama(self, mock):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        app.chat_input[0].set_value("Hello").run()
        self.assertIn("Ollama", app.error[0].value)
        self.assertEqual(app.session_state["messages"], [])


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
            call([{"role": "user", "content": c["question"]}]) for c in cases
        ])
        baseline = self.results / "baseline.json"
        original = baseline.read_bytes()
        with self.assertRaisesRegex(SystemExit, "already exists"):
            evaluate.main(["baseline"])
        evaluate.main([])
        self.assertEqual(len(list(self.results.glob("run-*.json"))), 1)
        self.assertEqual(baseline.read_bytes(), original)

    def test_review_and_compare(self):
        for name, grade in [("baseline", "p"), ("next", "f")]:
            evaluate.main([name])
            with patch("builtins.input", return_value=grade):
                evaluate.main(["--review", name])
        self.model.reset_mock()
        with patch("builtins.input", side_effect=AssertionError("Already graded")):
            evaluate.main(["--review", "baseline"])
        with redirect_stdout(io.StringIO()) as summary:
            evaluate.main(["--compare"])
        self.assertRegex(summary.getvalue(), r"baseline\s+8/8")
        self.assertRegex(summary.getvalue(), r"next\s+0/8\s+-8")
        self.model.assert_not_called()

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
