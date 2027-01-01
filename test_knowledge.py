import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from knowledge.prepare import CATEGORIES, ROOT, build, records


class TestKnowledge(unittest.TestCase):
    def setUp(self):
        self.sources = json.loads((ROOT / "chase.json").read_text(encoding="utf-8"))

    def test_sources_and_evaluations_stay_separate(self):
        rows = list(records(self.sources))
        included = {s["id"] for s in self.sources if not s.get("reference_only")}
        self.assertEqual({r["source_id"] for r in rows}, included)
        cases = json.loads((ROOT.parent / "eval/cases.json").read_text(encoding="utf-8"))
        for row in rows:
            self.assertNotIn("expected", row)
            self.assertNotIn("question", row)
            for case in cases:
                for field in ("expected", "question"):
                    self.assertNotIn(case[field].casefold(), row["text"].casefold())

    def test_invalid_input(self):
        source = next(s for s in self.sources if s["id"] == "report")
        for field, value in (("text", "  "), ("expected", "rubric"), ("section", ""),
                             ("category", "other"), ("related_ids", ["unknown"])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                item = dict(source["passages"][0], **{field: value})
                list(records([dict(source, passages=[item])]))
        with self.assertRaisesRegex(ValueError, "Duplicate source"):
            list(records(self.sources * 2))
        with self.assertRaisesRegex(ValueError, "duplicate passage"):
            list(records([dict(source, passages=source["passages"] * 2)]))
        with self.assertRaisesRegex(ValueError, "Reference-only"):
            list(records([dict(source, reference_only=True)]))

    def test_coverage_and_disclosures(self):
        rows = {row["id"]: row for row in records(self.sources)}
        self.assertGreaterEqual(len(rows), 100)
        self.assertEqual({row["category"] for row in rows.values()}, CATEGORIES)
        for key in ("total-monthly", "savings-waiver", "premier-waiver"):
            self.assertIn("new-account-period", rows[key]["related_ids"])
        for key in ("pending-credit", "pending-debit"):
            self.assertIn("suspected-fraud", rows[key]["related_ids"])
        for row in rows.values():
            if row["url"].endswith(".pdf"):
                self.assertRegex(row["section"], r"^p\. \d+, ")
                self.assertLessEqual(row["effective_on"], row["checked_on"])

    def test_invalid_source_details(self):
        source = next(s for s in self.sources if s["id"] == "agreement")
        with self.assertRaisesRegex(ValueError, "PDF page"):
            list(records([dict(source, passages=[dict(source["passages"][0], section="Missing")])]))
        with self.assertRaisesRegex(ValueError, "not in effect"):
            list(records([dict(source, effective_on="2099-01-01")]))
        with self.assertRaisesRegex(ValueError, "Chase URL"):
            list(records([dict(source, url="https://www.chase.com.invalid/example")]))

    def test_snapshot_is_reproducible(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "chase.json"
            path.write_text(json.dumps(self.sources))
            first = build(root)
            original = first.read_bytes()
            path.write_text(json.dumps(self.sources[::-1]))
            self.assertEqual(first, build(root))
            self.sources[0]["passages"][0]["text"] += " Updated."
            path.write_text(json.dumps(self.sources))
            self.assertNotEqual(first, build(root))
            self.assertEqual(first.read_bytes(), original)
