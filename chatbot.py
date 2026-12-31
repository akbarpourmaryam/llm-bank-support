"""Phase 1. No knowledge base, search, or tools."""
import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
URL = "http://127.0.0.1:11434/api/chat"
SYSTEM = """You are an independent demo assistant for general Chase card support.
Answer briefly in the user's language. If unsure, say so. Ask for clarification
when a missing detail changes the answer. Never request sensitive data or claim
to have accessed an account, checked a source you haven't seen, or taken an action."""


def answer(messages):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM}, *messages],
        "stream": False,
        "options": {"temperature": 0},
    }
    request = Request(URL, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=120) as response:
            text = json.load(response)["message"]["content"].strip()
    except (URLError, OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
        raise RuntimeError(f"Check that Ollama is running and run: ollama pull {MODEL}") from exc
    if not text:
        raise RuntimeError("Empty response. Please retry.")
    return text
