#!/bin/bash
set -eu
cd "$(dirname "$0")"
if command -v code >/dev/null; then
  code . || echo "Open this folder manually in VS Code."
elif ! open -a "Visual Studio Code" .; then
  echo "VS Code not found. You can still run the app."
fi

if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  echo "Use a virtual environment with Python 3.11 or newer."
  exit 1
fi
.venv/bin/python -m pip install -r requirements.txt
echo "Keep this terminal open. Press Control+C to stop."
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.gatherUsageStats false
