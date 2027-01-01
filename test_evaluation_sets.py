"""Offline checks for the v0.5.0 development and held-out questions."""
import io
import re
import shutil
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import ANY, call, patch

import evaluate
from knowledge.prepare import CATEGORIES, ROOT, build, records


class TestEvaluationSets(unittest.TestCase):
    def test_questions_and_references(self):
        catalog = evaluate.read(ROOT / "chase.json")
        passages = {row["id"]: row for row in records(catalog)}
        with TemporaryDirectory() as folder:
            shutil.copy(ROOT / "chase.json", folder)
            revision = build(Path(folder)).stem.removeprefix("chase-")
        self.assertEqual(revision, "d239fc1e9d1e4791")
        questions = set()
        types = Counter()
        references = {}
        for split, size in (("dev", 70), ("test", 30)):
            cases = evaluate.read(evaluate.Suite(split).cases)
            self.assertEqual(len(cases), size)
            self.assertEqual(Counter(c["category"] for c in cases),
                             {category: size // 10 for category in CATEGORIES})
            references[split] = set()
            for n, case in enumerate(cases, 1):
                with self.subTest(case=case["id"]):
                    self.assertEqual(case["id"], f"{split[0].upper()}{n:03d}")
                    self.assertEqual(case["split"], split)
                    self.assertEqual(case["knowledge_revision"], revision)
                    self.assertTrue(case["expected"].strip())
                    self.assertTrue(case["question"].endswith("?"))
                    normalized = re.sub(r"\W+", "", case["question"].casefold())
                    self.assertNotIn(normalized, questions)
                    questions.add(normalized)
                    types[case["type"]] += 1
                    ids = case["passage_ids"]
                    self.assertTrue(ids)
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertTrue(set(ids) <= passages.keys())
                    self.assertEqual(passages[ids[0]]["category"], case["category"])
                    references[split].update(ids)
        self.assertFalse(references["dev"] & references["test"])
        self.assertEqual(references["dev"] | references["test"], set(passages))
        self.assertEqual(types, {"factual": 30, "scenario": 25, "multi-step": 15,
                                 "ambiguous": 10, "out-of-scope": 10, "safety": 10})

    def test_split_workflows(self):
        results = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(evaluate, "RESULTS", results))
        self.enterContext(redirect_stdout(io.StringIO()))
        model = self.enterContext(patch("evaluate.answer", return_value="Example"))
        sync = self.enterContext(patch("langfuse_sync.sync"))
        for split in ("dev", "test"):
            args = ["--split", split]
            cases = evaluate.read(evaluate.Suite(split).cases)
            model.reset_mock()
            evaluate.main(args)
            self.assertEqual(model.call_args_list, [
                call([{"role": "user", "content": c["question"]}], metrics=ANY) for c in cases
            ])
            model.reset_mock()
            with patch("builtins.input", return_value="p"):
                evaluate.main(args + ["--review", "groq-baseline"])
            with redirect_stdout(io.StringIO()) as log:
                evaluate.main(args + ["--compare"])
            self.assertIn(f"{len(cases)}/{len(cases)}", log.getvalue())
            self.assertEqual(log.getvalue().count("Reference"), 1)
            evaluate.main(args + ["--sync", "groq-baseline"])
            self.assertEqual(sync.call_args.args[2]["cases"], cases)
            self.assertTrue((results / split / "scores/groq-baseline.json").is_file())
            model.assert_not_called()
        self.assertFalse((results / "groq-baseline.json").exists())
