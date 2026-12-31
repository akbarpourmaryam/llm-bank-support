# LLM card support

A local Streamlit chatbot for general card support questions. This first version uses Ollama with `llama3.2:3b` at temperature 0. Chat and evaluation call the same model function. Each evaluation question starts with an empty history so you can compare changes across runs.

## Run locally

On macOS, install Python 3.11 or newer and [Ollama](https://ollama.com/download), then run `bash start_mac.sh` from this folder. The launcher tries to open VS Code, starts Ollama if needed, downloads the model if missing, installs dependencies in `.venv` and starts [Streamlit](http://127.0.0.1:8501/).

Ask a fictional question. **New chat** clears the conversation. The local model receives the system prompt, up to ten previous messages and your question. This independent demo has no account access. Never enter personal or banking information.

## Compare changes

1. Turn on **Evaluation**. For the first run, enter the exact name `baseline` so the comparison table can use it as the reference.
2. Click **Run evaluation**. Only the question from each of the eight cases goes into the conversation with the system prompt. The grading criteria stay out of the prompt.
3. Mark **Pass** only if the answer meets every listed requirement, makes no conflicting claims and asks for no sensitive data. Mark partial answers **Fail**. Click **Save score** to compare runs.

After a change, repeat with a new name such as `prompt-v2`. Use the same criteria and model unless you are testing a model change. Scores are manual and saved locally. This small practice set measures performance on these questions only. Cases 01–07 use the [Chase dispute guide](https://www.chase.com/personal/credit-cards/dispute). Case 08 checks the account access limitation.

`app.py` runs the chat. `chatbot.py` calls Ollama. `baseline.py` runs and scores the questions in `eval/cases.json`. Answers are saved in `results/<name>.json` and grades in `results/scores/<name>.json`. Use a new name for every run.

Run `.venv/bin/python -m unittest -v` to test the app with simulated replies.
