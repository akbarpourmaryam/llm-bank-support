#!/bin/bash
set -eu
cd "$(dirname "$0")"
if command -v code >/dev/null; then
  code . || echo "Open this folder manually in VS Code."
elif ! open -a "Visual Studio Code" .; then
  echo "VS Code not found. You can still run the app."
fi

if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3,10))'; then
  echo "Install Python 3.11 or 3.12 from https://www.python.org/downloads/macos/ then rerun this script."
  exit 1
fi
export PATH="$PATH:/Applications/Ollama.app/Contents/Resources:$HOME/Applications/Ollama.app/Contents/Resources"
if ! command -v ollama >/dev/null; then
  echo "Install and open Ollama from https://ollama.com/download/mac then rerun this script."
  exit 1
fi
export OLLAMA_HOST=127.0.0.1:11434
ready() { curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; }
if ! ready; then
  ollama serve &
  server_pid=$!
  trap 'kill "$server_pid" 2>/dev/null || true' EXIT
  for i in {1..20}; do ready && break; sleep 1; done
  ready || { echo "Ollama could not start. Open the Ollama app and retry."; exit 1; }
fi
export OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2:3b}"
ollama show "$OLLAMA_MODEL" >/dev/null 2>&1 || ollama pull "$OLLAMA_MODEL"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
echo "Keep this terminal open. Press Control+C to stop."
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.gatherUsageStats false
