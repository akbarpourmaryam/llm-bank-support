"""Langfuse setup and metrics-only tracing of live Groq requests."""
import logging
import os
import tomllib
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from chatbot import MODEL, SECRETS

CONFIG = Path(__file__).with_name("langfuse.local.toml")


def configuration():
    path = CONFIG if CONFIG.exists() else SECRETS
    try:
        local = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (ValueError, OSError):
        raise ValueError(f"Cannot read {path.name}. Check its TOML syntax.") from None
    options = {}
    for field in ("base_url", "public_key", "secret_key"):
        name = "LANGFUSE_" + field.upper()
        value = os.getenv(name) or local.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Set {name} in langfuse.local.toml or the environment.")
        options[field] = value.strip()
    if options["public_key"] == "<your-project-id>":
        raise ValueError("Replace <your-project-id> in LANGFUSE_PUBLIC_KEY with the project ID "
                         "from your Langfuse dashboard URL after /project/.")
    options["base_url"] = options["base_url"].rstrip("/")
    if options["base_url"] not in (
        "https://cloud.langfuse.com", "https://us.cloud.langfuse.com",
        "https://jp.cloud.langfuse.com", "https://hipaa.cloud.langfuse.com",
    ):
        raise ValueError("Use the Langfuse Cloud base URL from your project settings.")
    return options


@lru_cache(maxsize=1)
def _client():
    options = configuration()
    from langfuse import Langfuse
    from opentelemetry.sdk.trace import TracerProvider

    # Isolate live generations from any global auto-instrumentation.
    return Langfuse(
        **options, environment="development" if CONFIG.exists() else "production",
        tracer_provider=TracerProvider(), flush_at=1,
        should_export_span=lambda span: span.name == "bank-chat",
    )


def _details(metrics):
    """Construct only known numeric fields. Never forward arbitrary metadata."""
    metadata = {"provider": "groq"}
    for key in ("http_status", "cached_tokens", "tokens_per_second"):
        value = metrics.get(key)
        if type(value) in (int, float) and value >= 0:
            metadata[key] = value
    usage = {}
    costs = {}
    for key in ("input", "output"):
        count = metrics.get(key + "_tokens")
        if type(count) is int and count >= 0:
            usage[key] = count
    if "input" in usage and "output" in usage:
        usage["total"] = usage["input"] + usage["output"]
        # USD per million tokens. https://console.groq.com/docs/model/openai/gpt-oss-20b
        if MODEL == "openai/gpt-oss-20b":
            cached = min(metadata.get("cached_tokens", 0), usage["input"])
            costs["input"] = ((usage["input"] - cached) * 0.17 + cached * 0.09) / 1e6
            costs["output"] = usage["output"] * 0.36 / 1e6
            costs["total"] = costs["input"] + costs["output"]
    return dict(metadata=metadata, usage_details=usage or None, cost_details=costs or None)


@contextmanager
def chat_metrics():
    """One manual generation per request. Never pass the exception to the SDK."""
    metrics = {}
    try:
        generation = _client().start_observation(name="bank-chat", as_type="generation", model=MODEL)
    except Exception:
        logging.warning("Live metrics unavailable. Check Langfuse settings.")
        generation = None

    failed = True
    try:
        yield metrics
        failed = False
    finally:
        if generation is not None:
            try:
                details = _details(metrics)
                if failed:
                    status = metrics.get("http_status")
                    reason = {429: "rate_limit", 401: "authentication", 403: "access_denied",
                              200: "invalid_reply"}.get(status, "request_failed")
                    details.update(level="ERROR", status_message=reason)
                generation.update(**details)
                generation.end()
            except Exception:
                logging.warning("Could not record live metrics.")
