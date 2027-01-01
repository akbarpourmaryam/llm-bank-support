"""Build a local JSONL snapshot from the reviewed Chase notes. No web or model calls."""
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CATEGORIES = {
    "credit-cards", "debit-cards", "checking", "savings", "payments", "transfers",
    "fees-interest", "fraud-security", "disputes-refunds", "account-management",
}


def records(sources):
    """One standalone passage per record, with enough metadata to cite it."""
    ids, urls, texts = set(), set(), set()
    passage_ids = {p["id"] for s in sources for p in s["passages"]}
    for source in sources:
        key = source["id"]
        url = source["url"]
        link = urlsplit(url)
        if (link.scheme != "https" or link.netloc != "www.chase.com"
                or link.query or link.fragment or not link.path.strip("/")):
            raise ValueError(f"Use a canonical public Chase URL for {key}")
        if url in urls or key in ids:
            raise ValueError(f"Duplicate source: {key}")
        urls.add(url)
        ids.add(key)
        checked = date.fromisoformat(source["checked_on"])
        if checked > date.today():
            raise ValueError(f"Review date is in the future: {key}")
        if source.get("reference_only"):
            if source["passages"]:
                raise ValueError(f"Reference-only source has passages: {key}")
            continue
        if not source["passages"]:
            raise ValueError(f"Missing passages for {key}")
        disclosure = link.path.endswith(".pdf")
        if disclosure and date.fromisoformat(source["effective_on"]) > checked:
            raise ValueError(f"Disclosure not in effect when checked: {key}")
        for passage in source["passages"]:
            pid = passage["id"]
            if set(passage) - {"id", "category", "section", "text", "related_ids"}:
                raise ValueError(f"Unexpected fields for {pid}")
            if passage.get("category") not in CATEGORIES:
                raise ValueError(f"Unknown category for {pid}")
            related = passage.get("related_ids", [])
            if (not isinstance(related, list) or pid in related or len(related) != len(set(related))
                    or not set(related) <= passage_ids):
                raise ValueError(f"Invalid related passages for {pid}")
            if disclosure and not re.match(r"p\. [1-9]\d*, .+", passage["section"]):
                raise ValueError(f"Missing PDF page for {pid}")
            text = " ".join(passage["text"].split())
            if not all(field.strip() for field in (pid, text, passage["section"],
                                                   source["product"], source["title"])):
                raise ValueError(f"Missing content for {pid}")
            if not re.fullmatch(r"[a-z0-9-]+", pid) or pid in ids or text.casefold() in texts:
                raise ValueError(f"Invalid or duplicate passage: {pid}")
            ids.add(pid)
            texts.add(text.casefold())
            yield {
                "id": pid, "text": text, "product": source["product"],
                "category": passage["category"], "related_ids": related,
                "source_id": key, "title": source["title"], "url": url,
                "section": passage["section"], "checked_on": source["checked_on"],
                **({"effective_on": source["effective_on"]} if disclosure else {}),
            }


def build(folder=ROOT):
    sources = json.loads((folder / "chase.json").read_text(encoding="utf-8"))
    rows = sorted(records(sources), key=lambda row: row["id"])
    if not rows:
        raise ValueError("No passages to prepare")
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    revision = hashlib.sha256(data).hexdigest()[:16]
    path = folder / "build" / f"chase-{revision}.jsonl"
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing snapshot differs: {path.name}")
    else:
        path.write_bytes(data)
    return path


if __name__ == "__main__":
    try:
        snapshot = build()
        print(f"Prepared {len(snapshot.read_bytes().splitlines())} passages in {snapshot}")
    except (KeyError, OSError, ValueError) as error:
        raise SystemExit(f"Cannot prepare knowledge base: {error}") from None
