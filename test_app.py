import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch
from streamlit.testing.v1 import AppTest
import baseline
import chatbot

ROOT = Path(__file__).parent


class TestBaseline(unittest.TestCase):
    @patch("chatbot.urlopen")
    def test_chat(self, mock):
        mock.side_effect = lambda *args, **kwargs: io.BytesIO(b'{"message":{"content":"Demo reply"}}')
        app = AppTest.from_file(str(ROOT / "app.py")).run()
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

    @patch("baseline.answer", return_value="Demo reply")
    def test_evaluation(self, mock):
        cases = json.loads((ROOT / "eval/cases.json").read_text())
        self.assertEqual(len(cases), 8)
        with TemporaryDirectory() as folder, patch.object(baseline, "RESULTS", Path(folder)):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
            app.toggle[0].set_value(True).run()
            app.text_input[0].set_value("baseline")
            app.button[0].click().run()
            self.assertEqual(mock.call_args_list, [
                call([{"role": "user", "content": c["question"]}]) for c in cases
            ])
            for grade in app.radio:
                grade.set_value("Pass")
            app.button[1].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.dataframe[0].value["Score"].tolist(), ["8/8"])
            with self.assertRaises(ValueError):
                baseline.run("baseline")
            app.text_input[0].set_value("next")
            app.button[0].click().run()
            self.assertEqual(app.selectbox[0].value, "next")
            self.assertEqual(len(app.radio), 8)
            self.assertEqual(app.dataframe[0].value["Score"].tolist(), ["8/8", "Needs review"])
            for grade in app.radio:
                grade.set_value("Fail")
            app.button[1].click().run()
            self.assertEqual(app.dataframe[0].value["Change vs baseline"].tolist(), ["—", "-8"])
