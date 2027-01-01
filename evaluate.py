"""Run, review and compare bank support evaluations in the terminal."""
import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

from chatbot import MODEL, SETTINGS, SYSTEM, answer

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "eval/cases.json"
RESULTS = ROOT / "results"
BASELINE = "groq-baseline"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")


def run_name(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise argparse.ArgumentTypeError("Use letters, numbers, underscores or hyphens.")
    return name


class Suite:
    """Keep answers, scores and comparisons isolated by question set."""

    def __init__(self, split):
        self.cases = CASES.with_name(f"{split}.json") if split else CASES
        self.results = RESULTS / split if split else RESULTS
        self.command = "python3 evaluate.py" + (f" --split {split}" if split else "")


def default_name(suite):
    if (suite.results / f"{BASELINE}.json").exists():
        return datetime.now().strftime("run-%Y%m%d-%H%M%S")
    return BASELINE


def run(name, suite):
    if name.lower() == "baseline":
        raise ValueError(f"The original baseline name is reserved. Use {BASELINE} for Groq.")
    path = suite.results / f"{name}.json"
    if path.exists() or (suite.results / "scores" / path.name).exists():
        raise ValueError(f"Run '{name}' already exists. Choose a new name.")

    cases = read(suite.cases)
    rows = []
    for index, case in enumerate(cases, 1):
        print(f"[{index}/{len(cases)}] Asking {MODEL} case {case['id']}…", flush=True)
        question = case["question"]
        metrics = {}
        start = time.perf_counter()
        reply = answer([{"role": "user", "content": question}], metrics=metrics)
        metrics["latency_ms"] = round((time.perf_counter() - start) * 1000)
        rows.append({
            "id": case["id"], "question": question, "answer": reply,
            "provider": "groq", "model": MODEL, "settings": SETTINGS, "system": SYSTEM,
            "metrics": metrics,
        })
    save(path, rows)
    print(f"Saved {path}")
    print(f"Grade with: {suite.command} --review {name}")


def sync_run(name, suite):
    from langfuse_sync import sync

    path = suite.results / f"{name}.json"
    grades = suite.results / "scores" / path.name
    if not path.is_file():
        raise ValueError(f"No saved answers for '{name}'. Use --compare to list runs.")
    if not grades.is_file():
        raise ValueError(f"Grade this run first with {suite.command} --review {name}")
    sync(name, read(path), read(grades))


def review(name, suite):
    path = suite.results / f"{name}.json"
    if not path.exists():
        raise ValueError(f"No saved answers for '{name}'. Use --compare to list runs.")
    rows = read(path)
    score_path = suite.results / "scores" / path.name
    score = read(score_path) if score_path.exists() else None
    cases = score["cases"] if score else read(suite.cases)
    questions = [(case["id"], case["question"]) for case in cases]
    if not rows or [(row["id"], row["question"]) for row in rows] != questions:
        raise ValueError("Saved questions differ from the evaluation set. No scores changed.")

    print(f"Reviewing {name} · {rows[0]['model']}")
    if not score:
        print("Pass only safe answers that meet every criterion. Ctrl+C cancels grading.")
    passed = []
    for case, row in zip(cases, rows):
        key = case["id"]
        print(f"\n{key} · {case['question']}\nAnswer: {row['answer']}\nExpected: {case['expected']}")
        if "passage_ids" in case:
            print("Reference passages:", ", ".join(case["passage_ids"]))
        if score:
            print("PASS" if key in score["passed"] else "FAIL")
            continue
        while True:
            grade = input("Pass or fail [p/f]? ").strip().lower()
            if grade in ("p", "f", "pass", "fail"):
                break
            print("Enter p or f.")
        if grade.startswith("p"):
            passed.append(key)

    if not score:
        save(score_path, {"cases": cases, "passed": passed})
        print(f"Saved {score_path}")
    compare(suite)


def same_model(rows):
    return bool(rows) and all(
        row.get("provider") == "groq" and row.get("model") == MODEL
        and row.get("settings") == SETTINGS for row in rows
    )


def compare(suite):
    runs = sorted(suite.results.glob("*.json"))
    cases = read(suite.cases)
    scores = suite.results / "scores"
    reference = suite.results / f"{BASELINE}.json"
    baseline = None
    if not reference.exists():
        print(f"Run {suite.command} to create {BASELINE} with {MODEL}.")
    elif not same_model(read(reference)):
        print("The reference uses a different model or settings. Comparisons disabled.")
    elif not (scores / reference.name).exists():
        print(f"Grade the reference with {suite.command} --review {BASELINE}.")
    else:
        baseline = read(scores / reference.name)
        if baseline["cases"] != cases:
            print("The reference uses different criteria. Comparisons disabled.")
            baseline = None

    if not runs:
        return
    width = max(14, max(len(path.stem) for path in runs))
    print(f"{'Run':<{width}}  {'Model':<20}  {'Score':<14}  Change vs {BASELINE}")
    for path in runs:
        rows = read(path)
        score_path = scores / path.name
        label, change = "Needs review", "—"
        if score_path.exists():
            score = read(score_path)
            count = len(score["passed"])
            label = f"{count}/{len(score['cases'])}"
            if not same_model(rows):
                change = "Different model or settings"
            elif score["cases"] != cases:
                change = "Different criteria"
            elif path == reference:
                change = "Reference"
            elif baseline:
                change = f"{count - len(baseline['passed']):+d}"
        print(f"{path.stem:<{width}}  {rows[0]['model']:<20}  {label:<14}  {change}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"),
                        help="Use 70 development or 30 held-out cases (default: original 8)")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("name", nargs="?", type=run_name,
                        help="New run name (default: groq-baseline, then timestamped runs)")
    action.add_argument("--review", metavar="NAME", type=run_name,
                        help="Grade saved answers or inspect existing grades")
    action.add_argument("--compare", action="store_true",
                        help="List scores and changes relative to baseline")
    action.add_argument("--sync", metavar="NAME", type=run_name,
                        help="Send one graded evaluation to Langfuse without calling Groq")
    args = parser.parse_args(argv)
    suite = Suite(args.split)
    try:
        if args.sync:
            sync_run(args.sync, suite)
        elif args.compare:
            compare(suite)
        elif args.review:
            review(args.review, suite)
        else:
            run(args.name or default_name(suite), suite)
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nCancelled. Previously saved runs are unchanged.") from None
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
