"""Shared Groq client for Streamlit chat and terminal evaluations."""
import json
import os
import tomllib
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

SECRETS = Path(__file__).resolve().parent / ".streamlit" / "secrets.toml"
MODEL = "openai/gpt-oss-20b"
SETTINGS = {
    "temperature": 0,
    "reasoning_effort": "low",
    "max_completion_tokens": 1024,
}
SYSTEM = """You are an independent demo assistant for general Chase card support.
Answer briefly in the user's language. If unsure, say so. Ask for clarification
when a missing detail changes the answer. Never request sensitive data or claim
to have accessed an account, checked a source you haven't seen, or taken an action."""


def api_key():
    key = os.getenv("GROQ_API_KEY")
    if not key and SECRETS.is_file():
        try:
            with SECRETS.open("rb") as file:
                key = tomllib.load(file).get("GROQ_API_KEY")
        except (OSError, ValueError):
            raise RuntimeError("Unable to read the server's Groq configuration.") from None
    if not isinstance(key, str) or not key.strip():
        raise RuntimeError("Groq is not configured. The app owner must set GROQ_API_KEY.")
    return key.strip()


def answer(messages, *, metrics=None):
    key = api_key()
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM}, *messages],
        "stream": False,
        "include_reasoning": False,
        **SETTINGS,
    }
    connection = HTTPSConnection("api.groq.com", timeout=60)
    try:
        connection.request(
            "POST", "/openai/v1/chat/completions", json.dumps(payload),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                     "User-Agent": "llm-card-support/1.0"},
        )
        response = connection.getresponse()
        if metrics is not None:
            metrics["http_status"] = response.status
        if response.status == 429:
            raise RuntimeError("Groq usage limit reached. Please try again later.")
        if response.status in (401, 403):
            raise RuntimeError("Groq denied access. The app owner should check the API key and model access.")
        if response.status != 200:
            raise RuntimeError(f"Groq request failed (HTTP {response.status}). Please try again later.")
        data = json.load(response)
        if data["model"] != MODEL:
            raise RuntimeError("Groq returned a different model. Check the configured model before continuing.")
        if metrics is not None and isinstance(data.get("usage"), dict):
            usage = data["usage"]
            for field, metric in (("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens")):
                if type(usage.get(field)) is int and usage[field] >= 0:
                    metrics[metric] = usage[field]
            details = usage.get("prompt_tokens_details")
            if isinstance(details, dict) and type(details.get("cached_tokens")) is int:
                metrics["cached_tokens"] = details["cached_tokens"]
            seconds = usage.get("completion_time")
            if type(seconds) in (int, float) and seconds > 0 and "output_tokens" in metrics:
                metrics["tokens_per_second"] = round(metrics["output_tokens"] / seconds, 2)
        choice = data["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise RuntimeError("Groq returned an incomplete reply. Please try a shorter question.")
        text = choice["message"]["content"].strip()
    except (OSError, HTTPException):
        raise RuntimeError("Could not reach Groq. Check the connection and try again.") from None
    except (ValueError, KeyError, IndexError, AttributeError, TypeError):
        raise RuntimeError("Unexpected response from Groq. Please try again.") from None
    finally:
        connection.close()
    if not text:
        raise RuntimeError("Empty response from Groq. Please retry.")
    return text
