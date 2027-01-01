"""Export one graded evaluation to Langfuse. No live chats or model calls."""
import hashlib
import json
import time
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from tracing import configuration


def dataset_for(client, cases):
    """Reuse identical case sets. A changed question or rubric gets a new dataset."""
    from langfuse.api import NotFoundError

    snapshot = json.dumps(cases, sort_keys=True).encode()
    name = "bank-support-" + hashlib.sha256(snapshot).hexdigest()[:12]
    try:
        dataset = client.api.datasets.get(name)
    except NotFoundError:
        dataset = client.create_dataset(name=name, description="Fictional bank support evaluation")
    items = {item.id: item for item in client.get_dataset(name).items}
    for case in cases:
        key = case["id"]
        item_id = str(uuid5(NAMESPACE_URL, f"{dataset.id}/{key}"))
        metadata = {"case_id": key}
        for field in ("split", "category", "type", "passage_ids", "knowledge_revision"):
            if field in case:
                metadata[field] = case[field]
        fields = dict(input=case["question"], expected_output=case["expected"], metadata=metadata)
        existing = items.pop(item_id, None)
        if existing is None:
            client.create_dataset_item(dataset_name=name, id=item_id, **fields)
        elif any(getattr(existing, k) != v for k, v in fields.items()):
            raise ValueError("A Langfuse dataset item was edited. No experiment sent.")
    if items:
        raise ValueError("Unexpected items in the Langfuse dataset. Check it before syncing.")
    return client.get_dataset(name)


def verify_grades(client, experiment_id, since, expected, score_name="manual_pass"):
    """Allow time for Langfuse to index scores. Never resubmit on a timeout."""
    for delay in (0, 1, 2, 4, 8):
        time.sleep(delay)
        grades = []
        cursor = None
        while True:
            page = client.api.experiments.list_items(
                experiment_id=experiment_id, from_start_time=since,
                fields="core,scores", limit=100, cursor=cursor,
            )
            grades.extend((item.experiment_item_id, score.value)
                          for item in page.data for score in item.scores or []
                          if score.name == score_name)
            cursor = page.meta.cursor
            if not cursor:
                break
        if len(grades) == len(expected) and dict(grades) == expected:
            print(f"Verified all {len(expected)} grades in Langfuse.")
            return
    raise RuntimeError("Could not verify all grades yet. Check the experiment before retrying.")


def upload(client, name, rows, score):
    from langfuse import Evaluation

    cases = score["cases"]
    answers = {row["id"]: row for row in rows}
    passed = set(score["passed"])
    if (not rows or len(rows) != len(answers) or not passed <= answers.keys()
            or [(r["id"], r["question"]) for r in rows] != [(c["id"], c["question"]) for c in cases]):
        raise ValueError("The saved answers and grades do not match. Nothing sent.")

    split = cases[0].get("split")
    if any(case.get("split") != split for case in cases):
        raise ValueError("Cannot sync a mixture of question sets.")
    if split:
        name = f"{split}-{name}"
    score_name = "rubric_pass" if split else "manual_pass"
    reviewer = score.get("reviewer", "Manual review")
    dataset = dataset_for(client, cases)
    if len(dataset.items) != len(cases):
        raise RuntimeError("Dataset is incomplete. Please retry once Langfuse has indexed it.")
    since = dataset.created_at - timedelta(minutes=5)
    previous = client.api.experiments.list(
        from_start_time=since, dataset_id=dataset.id, name=name, limit=1
    ).data
    if previous:
        raise ValueError(f"Experiment '{name}' already exists. Skipping duplicate import.")

    def saved_answer(*, item, **kwargs):
        return answers[item.metadata["case_id"]]["answer"]

    def grades(*, metadata, **kwargs):
        key = metadata["case_id"]
        scores = [Evaluation(name=score_name, value=int(key in passed),
                             comment=score.get("reasons", {}).get(key))]
        for metric, value in answers[key].get("metrics", {}).items():
            if metric in ("latency_ms", "input_tokens", "output_tokens"):
                scores.append(Evaluation(name=metric, value=value))
        return scores

    first = rows[0]
    result = dataset.run_experiment(
        name="Bank support", run_name=name, task=saved_answer, evaluators=[grades],
        description=f"{reviewer} Trace duration measures import time.",
        metadata={
            "model": first["model"], "provider": first.get("provider", "ollama"),
            "settings": first.get("settings", {}), "passed": len(passed), "total": len(rows),
            "source": "graded-local-evaluation", "reviewer": reviewer,
            "split": split or "original",
        },
        max_concurrency=1,
    )
    client.flush()
    if len(result.item_results) != len(rows) or any(not r.evaluations for r in result.item_results):
        raise RuntimeError("Incomplete experiment. Check Langfuse before retrying.")
    print(f"Submitted {name} · {len(passed)}/{len(rows)} passed · {dataset.name}")
    if result.experiment_url:
        print(result.experiment_url)
    expected = {item.id: int(item.metadata["case_id"] in passed) for item in dataset.items}
    verify_grades(client, result.experiment_id, since, expected, score_name)


def sync(name, rows, score):
    options = configuration()
    try:
        from langfuse import Langfuse
    except ImportError:
        raise RuntimeError("Install the SDK with python -m pip install -r requirements.txt") from None
    try:
        client = Langfuse(**options)
        try:
            if not client.auth_check():
                raise RuntimeError("Could not authenticate with Langfuse.")
            upload(client, name, rows, score)
        finally:
            client.shutdown()
    except (ValueError, RuntimeError):
        raise
    except Exception as exc:
        raise RuntimeError(f"Langfuse sync failed ({type(exc).__name__}). "
                           "Check the project URL, keys and connection. Local results are safe.") from None
