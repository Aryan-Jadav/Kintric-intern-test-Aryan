"""Thin OpenAI-compatible client. Any provider with an OpenAI-style endpoint works."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

# Load once from the repo root. Existing environment variables still win.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MAX_TOKENS = 300
TEMPERATURE = 0
TIMEOUT_SECONDS = 60  # local 7B models can be slow on a cold start


class LLMError(RuntimeError):
    """Raised for configuration, transport, or JSON parsing failures."""


def is_configured() -> bool:
    """True when a model name is set. Offline mode is the default otherwise."""
    return bool(os.getenv("LLM_MODEL", "").strip())


def model_name() -> str:
    return os.getenv("LLM_MODEL", "").strip()


def _client():
    from openai import OpenAI

    base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1").strip()
    api_key = os.getenv("LLM_API_KEY", "not-needed").strip() or "not-needed"
    return OpenAI(
        base_url=base_url or "http://localhost:11434/v1",
        api_key=api_key,
        timeout=TIMEOUT_SECONDS,
        max_retries=0,
    )


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_json(text: str) -> dict:
    cleaned = _strip_code_fences(text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Some small models add a sentence before/after the object.
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise
        parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("model output was JSON but not an object")
    return parsed


def _request(system: str, user: str) -> str:
    client = _client()
    model = model_name()
    if not model:
        raise LLMError("LLM_MODEL is not set")

    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }

    try:
        response = client.chat.completions.create(
            **kwargs, response_format={"type": "json_object"}
        )
    except Exception as exc:  # noqa: BLE001 - provider errors vary
        message = str(exc).lower()
        unsupported = (
            "response_format" in message
            or "json_object" in message
            or "unknown parameter" in message
            or "unsupported" in message
        )
        if not unsupported:
            raise LLMError("LLM request failed") from exc
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as retry_exc:  # noqa: BLE001
            raise LLMError("LLM request failed") from retry_exc

    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise LLMError("LLM response had an unexpected shape") from exc
    if not content or not str(content).strip():
        raise LLMError("LLM returned an empty response")
    return str(content)


def complete_json(system: str, user: str) -> dict:
    """Ask for a JSON object, retry once on invalid JSON, then raise LLMError."""
    prompt = user
    last_error: Exception | None = None
    for attempt in range(2):
        content = _request(system, prompt)
        try:
            return _parse_json(content)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                prompt = (
                    f"{user}\n\nYour previous reply was not valid JSON. "
                    "Respond with the JSON object only, no other text."
                )
    raise LLMError("LLM did not return valid JSON") from last_error
