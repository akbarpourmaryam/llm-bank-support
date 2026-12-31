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

## Evaluate from the terminal

The [evaluator](evaluate.py) runs independently of Streamlit. It uses only the Python standard library and reads the same Groq key as chat. From this folder, run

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

The original Ollama run named `baseline` remains available for historical review if present. It never serves as the Groq reference. A second unnamed run receives a timestamped name. Existing results are never overwritten. Answers in `results/<name>.json` and grades in `results/scores/<name>.json` stay local.

This is a small development set. Cases 01–07 use the [Chase dispute guide](https://www.chase.com/personal/credit-cards/dispute). Case 08 checks the account access limitation.

## Host a demo

On [Streamlit Community Cloud](https://share.streamlit.io/), select this repository, branch `main`, entry point `app.py` and Python 3.11 or newer. Add the same TOML entry in [Advanced settings → Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). Run evaluations on your development machine so results remain local. Free hosting can sleep after inactivity. A visitor can wake a sleeping app.

## Run tests

```bash
.venv/bin/python -m unittest -v
```

Tests use simulated Groq responses and temporary evaluation results. They require neither API access nor a running server.
