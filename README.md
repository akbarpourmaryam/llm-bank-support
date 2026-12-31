# LLM card support

A local chatbot for general card support questions. Streamlit handles chat. A separate terminal command runs eight evaluation cases, records manual grades and compares experiments with the original baseline.

Both use the same [Ollama client](chatbot.py) with `llama3.2:3b` at temperature 0 by default. The model has no account access and can give incorrect answers. Use fictional examples only. Never share personal or banking information, even if the model asks.

## Start the chat

Install Python 3.11 or newer and [Ollama](https://ollama.com/download). From the project folder on macOS, run

```bash
bash start_mac.sh
```

The launcher tries to open VS Code, starts Ollama if needed, downloads the model if missing, installs dependencies in `.venv` and opens [Streamlit](http://127.0.0.1:8501/). Keep that terminal open while chatting.

Try asking “What is a card dispute?” The model receives the system prompt, up to ten previous messages and the current question. **New chat** clears the conversation.

## Evaluate from the terminal

You can run [evaluate.py](evaluate.py) independently of Streamlit. Run the following commands from the project folder in a terminal. If the chat is running, use a second terminal.

### Generate answers

For a fresh setup, open the Ollama app or run `ollama serve` in another terminal. Download the model once with `ollama pull llama3.2:3b`. The evaluator uses only the Python standard library.

```bash
python3 evaluate.py
```

The first run creates `results/baseline.json`. If it already exists, the script chooses a timestamped name and prints the review command. To give an experiment a descriptive name, use `python3 evaluate.py prompt-v2`. Existing runs are never overwritten.

Each [evaluation case](eval/cases.json) starts a fresh conversation. The model receives only the system prompt and that question. The evaluator saves the answers after all cases succeed.

### Review and compare

```bash
python3 evaluate.py --review baseline
python3 evaluate.py --compare
```

Replace `baseline` with any saved run name to review it. Reviewing and comparing saved runs works offline.

- Enter `p` for pass or `f` for fail. Pass only if the answer meets every criterion, makes no conflicting claims and asks for no sensitive data. Partial answers fail.
- The evaluator saves grades after the final question. Pressing Ctrl+C during review leaves the answers intact and discards incomplete grades. Reviewing a graded run displays the saved decisions.
- `--compare` shows the number of passes and the change in passes relative to the run named `baseline`. For example, a change from 3/8 to 5/8 appears as `+2`. Runs with different grading criteria are flagged.

Answers live in `results/<name>.json`. Grades and the criteria used for review live in `results/scores/<name>.json`. Git ignores both directories.

Keep the questions, grading criteria and model fixed unless you are testing a specific change. These eight cases are a small development set. Cases 01–07 use the [Chase dispute guide](https://www.chase.com/personal/credit-cards/dispute). Case 08 checks the account access limitation.

## Run tests

After the Mac launcher has installed Streamlit, run

```bash
.venv/bin/python -m unittest -v
```

The tests use simulated replies and a temporary results folder. They cover chat history, resetting the conversation, Ollama errors, independent evaluation calls, grading and score comparisons.
