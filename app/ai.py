from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI

from app.text_utils import clamp_text, fallback_steps_from_text, normalise_whitespace, word_count


class AIConfigurationError(RuntimeError):
    """Raised when the AI service is misconfigured (e.g. missing API key)."""


class AIRequestError(RuntimeError):
    """Raised when the AI service is reachable but fails to return a usable result."""


def make_client() -> OpenAI:
    """Create an OpenAI-compatible client.

    Works with OpenAI or any OpenAI-compatible provider (e.g. Groq) by setting
    OPENAI_BASE_URL. Uses a configurable request timeout.
    """
    timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "60"))
    base_url = os.getenv("OPENAI_BASE_URL") or None
    return OpenAI(timeout=timeout, base_url=base_url)


_LIST_KEYS = ("baby_steps", "key_takeaways", "tools_or_materials", "safety_notes")


def _coerce_breakdown(data: Any) -> dict[str, Any]:
    """Normalise the model's JSON into the shape the API promises.

    JSON-object mode does not enforce a schema, so guard against missing keys,
    wrong types, and stray non-string list items.
    """
    if not isinstance(data, dict):
        raise AIRequestError("The AI service returned an unexpected response shape.")

    result: dict[str, Any] = {"summary": str(data.get("summary") or "").strip()}
    for key in _LIST_KEYS:
        value = data.get(key)
        if isinstance(value, list):
            result[key] = [str(item).strip() for item in value if str(item).strip()]
        else:
            result[key] = []
    return result


def create_breakdown(transcript: str, max_summary_words: int = 200) -> dict[str, Any]:
    transcript = clamp_text(transcript, int(os.getenv("MAX_TRANSCRIPT_CHARS", "120000")))

    if not os.getenv("OPENAI_API_KEY"):
        if os.getenv("ALLOW_DEV_NO_OPENAI", "false").lower() == "true":
            return local_dev_breakdown(transcript, max_summary_words)
        raise AIConfigurationError("OPENAI_API_KEY is not set. Add it to .env or set ALLOW_DEV_NO_OPENAI=true for local testing.")

    client = make_client()
    model = os.getenv("OPENAI_SUMMARY_MODEL", "llama-3.3-70b-versatile")

    system_prompt = (
        "You convert video transcripts into calm, practical instructions. "
        "Do not invent details not present in the transcript. "
        "Do not copy large chunks of transcript. "
        "Use plain English. "
        "The summary must cover the full video, not just the beginning. "
        "Baby steps must be concrete and sequential. "
        "If the transcript is vague, say what is unclear inside safety_notes. "
        "Always reply with a single JSON object and nothing else."
    )

    user_prompt = f"""
Create a video breakdown from this transcript.

Reply with ONLY a JSON object using exactly these keys:
- "summary": string, {max_summary_words} words or fewer, covering the whole video.
- "baby_steps": array of short strings, concrete and in order, small enough for a total beginner.
- "key_takeaways": array of short strings (may be empty).
- "tools_or_materials": array of short strings; empty array if none are mentioned.
- "safety_notes": array of short strings; add notes for risks, missing measurements,
  unsafe actions, medical/legal/financial claims, or unclear steps. May be empty.

Rules:
- If this is a recipe, DIY task, workout, repair, code tutorial, or routine, preserve the action order.

Transcript:
{transcript}
""".strip()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        output_text = response.choices[0].message.content if response.choices else ""
        if not output_text:
            raise AIRequestError("The AI service returned an empty response.")
        data = _coerce_breakdown(json.loads(output_text))
    except AIRequestError:
        raise
    except json.JSONDecodeError as exc:
        raise AIRequestError("The AI service returned a response we could not read.") from exc
    except Exception as exc:  # network errors, timeouts, API errors, etc.
        raise AIRequestError(f"The AI service could not complete this request ({type(exc).__name__}).") from exc

    data["summary"] = _enforce_word_limit(data.get("summary", ""), max_summary_words)
    return data


def _enforce_word_limit(summary: str, max_words: int) -> str:
    summary = normalise_whitespace(summary)
    words = summary.split()
    if len(words) <= max_words:
        return summary
    return " ".join(words[:max_words]).rstrip(" ,;:") + "..."


def local_dev_breakdown(transcript: str, max_summary_words: int = 200) -> dict[str, Any]:
    """Cheap offline fallback for UI testing only. Not production-quality."""
    text = normalise_whitespace(transcript)
    words = text.split()
    summary = " ".join(words[:max_summary_words])
    if len(words) > max_summary_words:
        summary += "..."

    return {
        "summary": summary,
        "baby_steps": fallback_steps_from_text(text),
        "key_takeaways": [],
        "tools_or_materials": [],
        "safety_notes": ["Development fallback used. Add OPENAI_API_KEY for proper AI output."],
    }
