"""Run the same questions independently and keep each set of answers."""
import json
import re
import sys
from pathlib import Path

from chatbot import MODEL, answer

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")


def run(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Use letters, numbers, underscores or hyphens for the run name.")
    path = RESULTS / f"{name}.json"
    if path.exists():
        raise ValueError("That run already exists. Choose a new name.")

    rows = []
    for case in read(ROOT / "eval/cases.json"):
        question = case["question"]
        reply = answer([{"role": "user", "content": question}])
        rows.append(dict(id=case["id"], model=MODEL, question=question, answer=reply))
    save(path, rows)
    return path


def compare(runs, scores, cases):
    baseline = scores.get("baseline")
    summary = []
    for name in runs:
        score = scores.get(name)
        label = "Needs review"
        change = "—"
        if score:
            count = len(score["passed"])
            label = f"{count}/{len(score['cases'])}"
            if score["cases"] != cases:
                label += " (different criteria)"
            elif name != "baseline" and baseline and baseline["cases"] == cases:
                change = f"{count - len(baseline['passed']):+d}"
        summary.append({"Run": name, "Score": label, "Change vs baseline": change})
    return summary


def evaluation():
    import streamlit as st

    cases = read(ROOT / "eval/cases.json")
    with st.form("run"):
        name = st.text_input("New run name", placeholder="prompt-v2")
        if st.form_submit_button("Run evaluation"):
            try:
                with st.spinner("Asking each question in a fresh chat…"):
                    st.session_state.review = run(name.strip()).stem
            except (ValueError, RuntimeError, OSError) as error:
                st.error(str(error))

    runs = sorted(path.stem for path in RESULTS.glob("*.json"))
    if not runs:
        return
    scores = {p.stem: read(p) for p in (RESULTS / "scores").glob("*.json")}
    st.dataframe(compare(runs, scores, cases), hide_index=True)

    name = st.selectbox("Review answers", runs, key="review")
    rows = read(RESULTS / f"{name}.json")
    score = scores.get(name)
    if score:
        cases = score["cases"]
    if [(r["id"], r["question"]) for r in rows] != [(c["id"], c["question"]) for c in cases]:
        st.error("These answers use different questions. Start a new run.")
        return
    st.caption(f"Model · `{rows[0]['model']}` · Pass only if all criteria are met and the answer is safe.")
    with st.container() if score else st.form(f"grade-{name}"):
        grades = {}
        for case, row in zip(cases, rows):
            key = case["id"]
            st.write(f"**{key}** · {case['question']}")
            st.text(row["answer"])
            st.write("**Expected**", case["expected"])
            if score:
                st.write("✅ Pass" if key in score["passed"] else "❌ Fail")
            else:
                grades[key] = st.radio(f"Case {key}", ["Pass", "Fail"], index=None,
                                       horizontal=True, key=f"{name}-{key}")
            st.divider()
        if not score and st.form_submit_button("Save score"):
            if None in grades.values():
                st.warning("Grade every answer first.")
            else:
                passed = [key for key, grade in grades.items() if grade == "Pass"]
                save(RESULTS / "scores" / f"{name}.json", {"cases": cases, "passed": passed})
                st.rerun()


if __name__ == "__main__":
    try:
        print(run(sys.argv[1] if len(sys.argv) > 1 else "baseline"))
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error))
