"""Thin wrapper around any OpenAI-compatible chat completion API.

This is the only module that talks to the language model. Switching providers
only requires changing LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in `.env`.
"""

import json
import re
import time
from typing import TypeVar

import httpx
from openai import APIError, OpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings

T = TypeVar("T", bound=BaseModel)

# Replies are streamed, so a slow but working model is never cut off: the read timeout is the
# longest silence allowed between two chunks, not the length of the whole reply. A connection
# that goes silent fails and is retried; a reply that keeps going is capped at MAX_REPLY_S.
SILENCE_TIMEOUT_S = 180
MAX_REPLY_S = 900
NETWORK_ATTEMPTS = 3

_client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
    timeout=httpx.Timeout(SILENCE_TIMEOUT_S, connect=20),
    max_retries=2,
)

# Reasoning models may put their chain of thought in <think> tags before the answer.
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
# Matches the outermost JSON object, even if the model wraps it in prose or a code fence.
_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


class LLMError(RuntimeError):
    """Raised when the model API fails or does not return valid JSON for the requested schema."""


def _stream_text(model: str, messages: list[dict]) -> str:
    """Stream one completion and return its text, retrying network failures."""
    for attempt in range(1, NETWORK_ATTEMPTS + 1):
        try:
            started = time.monotonic()
            parts: list[str] = []
            stream = _client.chat.completions.create(
                model=model, messages=messages, temperature=0, stream=True
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    parts.append(chunk.choices[0].delta.content)
                if time.monotonic() - started > MAX_REPLY_S:
                    stream.close()
                    raise LLMError(f"Model reply took longer than {MAX_REPLY_S} s")
            return "".join(parts)
        # API errors (HTTP status, connection, timeout before the stream) and network errors
        # while reading the stream, which the SDK does not wrap.
        except (APIError, httpx.HTTPError) as err:
            if attempt == NETWORK_ATTEMPTS:
                raise LLMError(f"Model API error after {attempt} attempts: {err}") from err
    raise LLMError("Unreachable")


def _extract_json(text: str) -> str:
    match = _JSON_OBJECT.search(_THINK_BLOCK.sub("", text))
    if match is None:
        raise ValueError("No JSON object found in the model reply")
    return match.group(0)


def complete_json(
    system: str, user: str, schema: type[T], retries: int = 1, model: str | None = None
) -> T:
    """Call the model with temperature 0 and validate its JSON reply against `schema`.

    On invalid output the model gets the validation error and one more attempt.
    The schema must describe a JSON object; wrap lists in a model field.
    `model` overrides the configured model (the benchmark uses it for the judge and simulator).
    """
    schema_hint = json.dumps(schema.model_json_schema(), indent=2)
    messages = [
        {
            "role": "system",
            "content": (
                f"{system}\n\nReply with a single JSON object that matches this JSON schema. "
                f"No prose, no markdown.\n{schema_hint}"
            ),
        },
        {"role": "user", "content": user},
    ]

    for attempt in range(retries + 1):
        text = _stream_text(model or settings.llm_model, messages)
        try:
            return schema.model_validate_json(_extract_json(text))
        except (ValueError, ValidationError) as err:
            if attempt == retries:
                raise LLMError(f"Invalid model output after {retries + 1} attempts: {err}") from err
            messages += [
                {"role": "assistant", "content": text},
                {
                    "role": "user",
                    "content": f"Your reply was invalid: {err}. "
                    "Reply again with only the corrected JSON object.",
                },
            ]

    raise LLMError("Unreachable")


if __name__ == "__main__":
    # Smoke test for the configured endpoint: uv run python -m app.llm.client

    class Ping(BaseModel):
        answer: str
        confidence: float

    result = complete_json(
        system="You are a concise medical assistant.",
        user="What is a common side effect of ACE inhibitors? One short phrase.",
        schema=Ping,
    )
    print(f"model={settings.llm_model}\n{result.model_dump_json(indent=2)}")