"""Offline export checks. No real credentials, model calls or network traffic."""
import io
import os
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import evaluate
import langfuse_sync as lf
import tracing


class TestSync(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(evaluate, "RESULTS", self.folder))
        self.enterContext(patch.object(tracing, "CONFIG", self.folder / "config.toml"))
        self.enterContext(patch.object(tracing, "SECRETS", self.folder / "secrets.toml"))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.rows = [{"id": "01", "question": "Example?", "answer": "Demo", "model": "test"}]
        self.score = {"cases": [{"id": "01", "question": "Example?", "expected": "Demo"}],
                      "passed": ["01"]}

    def test_sync_requires_grades_and_keys(self):
        evaluate.save(self.folder / "demo.json", self.rows)
        with self.assertRaisesRegex(SystemExit, "Grade this run"):
            evaluate.main(["--sync", "demo"])
        evaluate.save(self.folder / "scores/demo.json", self.score)
        with self.assertRaisesRegex(SystemExit, "LANGFUSE_BASE_URL"):
            evaluate.main(["--sync", "demo"])
        with patch("langfuse_sync.sync") as sync, patch("evaluate.answer") as model:
            evaluate.main(["--sync", "demo"])
            sync.assert_called_once_with("demo", self.rows, self.score)
            model.assert_not_called()

    def test_key_safety(self):
        tracing.CONFIG.write_text('LANGFUSE_SECRET_KEY = "fake"\nLANGFUSE_PUBLIC_KEY = "example"')
        os.environ["LANGFUSE_BASE_URL"] = "https://us.cloud.langfuse.com/"
        self.assertEqual(lf.configuration()["secret_key"], "fake")
        with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "<your-project-id>"}):
            with self.assertRaisesRegex(ValueError, "project ID"):
                lf.configuration()
        os.environ["LANGFUSE_BASE_URL"] = "https://cloud.langfuse.com.invalid"
        with self.assertRaises(ValueError):
            lf.configuration()

    @patch("langfuse_sync.time.sleep")
    def test_unverified_grades(self, sleep):
        client = Mock()
        item = SimpleNamespace(experiment_item_id="one",
                               scores=[SimpleNamespace(name="manual_pass", value=0)])
        client.api.experiments.list_items.return_value = SimpleNamespace(
            data=[item], meta=SimpleNamespace(cursor=None))
        with self.assertRaisesRegex(RuntimeError, "Could not verify"):
            lf.verify_grades(client, "demo", datetime.now(timezone.utc), {"one": 1})

    @unittest.skipUnless(find_spec("langfuse"), "optional Langfuse SDK")
    def test_development_experiment(self):
        client = Mock()
        client.api.experiments.list.return_value.data = []
        dataset = Mock(created_at=datetime.now(timezone.utc))
        dataset.items = [SimpleNamespace(id="item1", metadata={"case_id": "01"})]
        self.score["cases"][0]["split"] = "dev"
        self.score.update(reviewer="Assistant review", reasons={"01": "Meets the criteria."})

        def run(**kwargs):
            self.assertEqual(kwargs["run_name"], "dev-groq-baseline")
            self.assertEqual(kwargs["metadata"]["reviewer"], "Assistant review")
            grades = kwargs["evaluators"][0](metadata=dataset.items[0].metadata)
            self.assertEqual(grades[0].name, "rubric_pass")
            self.assertEqual(grades[0].comment, "Meets the criteria.")
            return SimpleNamespace(item_results=[SimpleNamespace(evaluations=grades)],
                                   experiment_id="trial", experiment_url=None)

        dataset.run_experiment.side_effect = run
        with patch.object(lf, "dataset_for", return_value=dataset), \
                patch.object(lf, "verify_grades") as verify, redirect_stdout(io.StringIO()):
            lf.upload(client, "groq-baseline", self.rows, self.score)
        self.assertEqual(verify.call_args.args[-1], "rubric_pass")

    @unittest.skipUnless(find_spec("langfuse"), "optional Langfuse SDK")
    def test_experiment_offline(self):
        from langfuse import Langfuse
        from langfuse.api import NotFoundError
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        exporter = InMemorySpanExporter()
        client = Langfuse(public_key="pk-lf-offline", secret_key="sk-lf-offline",
                          base_url="http://127.0.0.1:1", tracer_provider=TracerProvider(),
                          span_exporter=exporter)
        self.addCleanup(client.shutdown)
        client.api = api = Mock()
        api.projects.get.return_value.data = [SimpleNamespace(id="offline")]
        dataset = Mock(id="dataset", name="dataset")
        dataset.name = "dataset"
        dataset.created_at = datetime.now(timezone.utc)
        api.datasets.get.side_effect = [NotFoundError(body={}), dataset, dataset, dataset, dataset, dataset]
        api.datasets.create.return_value = dataset
        api.experiments.list.return_value.data = []
        items = []
        api.dataset_items.list.return_value = SimpleNamespace(
            data=items, meta=SimpleNamespace(total_pages=1))

        def create(**kwargs):
            items.append(SimpleNamespace(**kwargs, dataset_id="dataset", media_references=[]))
            return items[-1]

        api.dataset_items.create.side_effect = create

        def recorded_grades(**kwargs):
            data = [SimpleNamespace(experiment_item_id=item.id, scores=[
                SimpleNamespace(name="manual_pass", value=int(item.metadata["case_id"] == "01"))
            ]) for item in items]
            return SimpleNamespace(data=data, meta=SimpleNamespace(cursor=None))

        api.experiments.list_items.side_effect = recorded_grades
        self.rows.append(dict(id="02", question="Next?", answer="Other", model="test",
                              metrics={"latency_ms": 352, "input_tokens": 15, "output_tokens": 6}))
        self.score["cases"].append(dict(id="02", question="Next?", expected="Different"))
        with patch.object(client, "create_score") as record, redirect_stdout(io.StringIO()) as log:
            lf.upload(client, "trial", self.rows, self.score)
        self.assertIn("1/2 passed", log.getvalue())
        self.assertIn("Verified all 2 grades", log.getvalue())
        self.assertEqual([item.input for item in items], ["Example?", "Next?"])
        values = [(c.kwargs["name"], c.kwargs["value"]) for c in record.call_args_list]
        self.assertCountEqual(values, [("manual_pass", 1), ("manual_pass", 0),
                                      ("latency_ms", 352), ("input_tokens", 15), ("output_tokens", 6)])
        self.assertTrue(exporter.get_finished_spans())
        api.experiments.list.return_value.data = [Mock()]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            lf.upload(client, "trial", self.rows, self.score)
        self.assertEqual(api.dataset_items.create.call_count, 2)

class TestLiveTracing(unittest.TestCase):
    def test_hosted_config(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            secrets = Path(folder) / "secrets.toml"
            secrets.write_text('GROQ_API_KEY = "private"\nLANGFUSE_PUBLIC_KEY = "demo"\n'
                               'LANGFUSE_SECRET_KEY = "fake"\nLANGFUSE_BASE_URL = "https://us.cloud.langfuse.com"')
            with patch.object(tracing, "CONFIG", Path(folder) / "missing"), patch.object(tracing, "SECRETS", secrets):
                options = tracing.configuration()
                self.assertEqual(options["public_key"], "demo")
                self.assertNotIn("private", options.values())

    def test_sdk_span_privacy(self):
        from langfuse import Langfuse
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        exporter = InMemorySpanExporter()
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("tracing.configuration", return_value={
            "public_key": "pk-lf-local-test", "secret_key": "sk-lf-local-test",
            "base_url": "http://127.0.0.1:1",
        }))
        self.enterContext(patch("langfuse.Langfuse", side_effect=lambda **kw: Langfuse(
            **kw, span_exporter=exporter)))
        tracing._client.cache_clear()
        self.addCleanup(tracing._client.cache_clear)
        client = tracing._client()
        self.addCleanup(client.shutdown)
        with tracing.chat_metrics() as metrics:
            metrics.update(input_tokens=10, output_tokens=5, input="private question",
                           output="private answer", user_id="private id", http_status="private status")
        with self.assertRaises(RuntimeError):
            with tracing.chat_metrics() as metrics:
                metrics["http_status"] = 429
                raise RuntimeError("private error")
        client.flush()
        spans = exporter.get_finished_spans()
        self.assertEqual(len(spans), 2)
        for span in spans:
            self.assertEqual(span.name, "bank-chat")
            self.assertNotIn("private", span.to_json())
            self.assertNotIn("langfuse.observation.input", span.attributes)
            self.assertNotIn("langfuse.observation.output", span.attributes)
            self.assertFalse(span.events)
        self.assertIn("rate_limit", spans[1].to_json())
