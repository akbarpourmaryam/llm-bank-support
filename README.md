# LLM Bank support

**[Try the live demo](https://llm-bank-support.streamlit.app/)** · Try asking “What can you help with?” The app may take a moment to wake up after inactivity.

A Streamlit demo for fictional card support questions. Chat and terminal evaluation call the same [Groq client](chatbot.py) with `openai/gpt-oss-20b`. The goal is to measure how changes to the chatbot affect answers while keeping the model, generation settings and test questions fixed.

**Use fictional examples only.** This independent demo has no bank affiliation or account access. Groq receives your question and up to ten prior messages. Answers may be incorrect. Never share personal information, passwords or card numbers.

## Run locally

Use Python 3.11 or newer. Create a [Groq API key](https://console.groq.com/keys) on the Free plan. Set the environment variable `GROQ_API_KEY` or create `.streamlit/secrets.toml` in this folder with a single entry. Replace the placeholder privately.

```toml
GROQ_API_KEY = "your-key-here"
```

Git ignores the secrets file. Never commit a key. On macOS, run `bash start_mac.sh` to set up the virtual environment and start [Streamlit](http://127.0.0.1:8501/). Alternatively, run these commands on macOS or Linux.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

Try “What is a card dispute?” Use **New chat** to clear the conversation. Each session allows five requests per minute. All visitors and evaluations share the [Groq account limits](https://console.groq.com/docs/rate-limits). If the quota runs out, the app asks visitors to retry later.

## Prepare the knowledge base locally (v0.4.0)

The [source catalog](knowledge/chase.json) contains 133 original English passages across ten US personal banking categories. The [review and source index](knowledge/REVIEW.md) lists 29 official Chase pages and two disclosures, including their review dates and the current snapshot revision. The live app and evaluator still run without retrieval.

```bash
python3 knowledge/prepare.py
```

The [builder](knowledge/prepare.py) reads only the catalog. It checks the Chase URL format, category, dates, PDF page references, related passage IDs and duplicates. It writes one passage per line to `knowledge/build/chase-<revision>.jsonl`. Use only the printed file for that revision. Rebuilding unchanged notes produces the same file. The script runs offline with Python's standard library. It does not recheck web content.

To add coverage, read the relevant public product page and check the applicable agreement, exceptions and effective dates. Write one self-contained note per rule in your own words. Give it a stable ID, product, source URL, section locator and review date. Keep exceptions with the rule. For example, a pending charge on a credit card and one on a debit card require separate notes. If the policy is unclear, leave the source marked `reference_only` with no passages until resolved.

Review [Chase's terms](https://www.chase.com/digital/resources/terms-of-use) before reuse. Keep copied pages, PDFs, sign-in data, visitor chats and evaluation materials out of this catalog. Recheck sources before each release, especially fees, timelines and eligibility. Once the scope is settled, record the snapshot revision and relevant passage IDs alongside new evaluation cases in `eval/`. Keep the original eight-case results separate from the expanded benchmark.

## Evaluate from the terminal

The [evaluator](evaluate.py) runs independently of Streamlit. Running, grading and comparing evaluations use only the Python standard library. New runs use the same Groq key as chat. From this folder, run

```bash
python3 evaluate.py
python3 evaluate.py --review groq-baseline
python3 evaluate.py --compare
```

1. The first run asks the eight [evaluation questions](eval/cases.json) in separate conversations. Each request includes the system prompt and one question. Grading criteria stay out of the prompt. Answers are saved after all requests succeed.
2. Review each answer with `p` for pass or `f` for fail. Pass only safe answers that meet every criterion without contradictory claims. Partial answers fail. Ctrl+C discards incomplete grades and leaves saved answers intact. Reviewing a graded run displays the saved decisions.
3. Compare the number of passes against `groq-baseline`. A change from 3/8 to 5/8 appears as `+2`. Reviewing and comparing saved runs work offline.

After an improvement, choose a new name. For example, run

```bash
python3 evaluate.py prompt-v2
python3 evaluate.py --review prompt-v2
python3 evaluate.py --compare
```

The reference uses Groq's `openai/gpt-oss-20b`, temperature 0, low reasoning effort and a 1,024-token completion limit. Each run records the provider, model, generation settings and system prompt. The comparison skips differences in pass count when the provider, model, settings or grading criteria differ. Provider-side updates can still affect reproducibility.

The original Ollama run named `baseline` remains available for historical review if present. It never serves as the Groq reference. A second unnamed run receives a timestamped name. Existing results are never overwritten. Answers in `results/<name>.json` and grades in `results/scores/<name>.json` stay local unless you explicitly sync a run.

This is a small development set. Cases 01–07 use the [Chase dispute guide](https://www.chase.com/personal/credit-cards/dispute). Case 08 checks the account access limitation.

## Monitor live requests in Langfuse (optional)

With Langfuse configured, [tracing.py](tracing.py) creates one `bank-chat` generation per Groq request. In Langfuse, open **Observations** and filter by `bank-chat`. Count the rows for request volume and filter by `ERROR` for failures. Open a row to inspect the model, duration, tokens and estimated USD cost. Metadata includes HTTP status and generation speed when available. Requests blocked by the app's local rate limit never reach Groq and produce no generation.

The app keeps chat history in Streamlit session memory for follow-ups. It sends no messages, prompts, user IDs, session IDs or raw errors to Langfuse. Groq still processes the conversation. Chat works without Langfuse. Costs use [Groq's listed rates](https://console.groq.com/docs/model/openai/gpt-oss-20b) for the current model, including cached input when reported. They estimate the value of usage even on a free plan. Check your provider dashboard for billing.

After installing `requirements.txt`, create the private configuration file if needed.

```bash
cp -n langfuse.local.example.toml langfuse.local.toml
```

In your Langfuse Cloud project, open **Settings → API Keys**. Fill in `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in the Git-ignored `langfuse.local.toml`, or set those environment variables. Use the URL for your project's region. Keep keys private.

If the setup snippet shows `<your-project-id>` for `LANGFUSE_PUBLIC_KEY`, replace that placeholder with the ID immediately after `/project/` in the project dashboard URL.

## Compare evaluations in Langfuse (optional)

Use [Langfuse Experiments](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk) to compare saved answers and manual grades side by side. This separate terminal workflow makes no new Groq calls during sync.

After reviewing a run, sync it by name. This shares its fictional questions, grading criteria, saved answers, grades, provider, model, settings and available metrics with that project.

```bash
.venv/bin/python evaluate.py --sync groq-baseline
```

Open the printed experiment link. Each case has a `manual_pass` score of 1 for pass or 0 for fail. The average is the pass rate. After an improvement, grade and sync the new run under its own name. Runs with the same questions and criteria share a dataset. A changed test set gets a separate dataset.

New runs record `latency_ms` for the Groq request and `input_tokens` and `output_tokens` when available. Older runs keep missing measurements blank. The Langfuse trace duration measures the import itself. The command checks the uploaded grades and skips duplicate experiment names in that dataset. If verification times out, check the link before retrying.

## Host a demo

On [Streamlit Community Cloud](https://share.streamlit.io/), select this repository, branch `main`, entry point `app.py` and Python 3.11 or newer. Set `GROQ_API_KEY` in [Advanced settings → Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). To enable live metrics, add the three Langfuse entries there at the top level. Traces use the `development` environment when `langfuse.local.toml` exists and `production` otherwise. Run evaluations on your development machine. Free hosting can sleep after inactivity. A visitor can wake a sleeping app.

## Run tests

```bash
.venv/bin/python -m unittest -v
```

Tests use simulated Groq responses, temporary evaluation results and an in-memory exporter to check trace privacy. They require neither API access nor a running server.
