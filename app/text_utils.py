from __future__ import annotations

import html
import json
import re
from typing import Any


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text or ""))


def clamp_text(text: str, max_chars: int) -> str:
    text = normalise_whitespace(text)
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0] + "..."


def normalise_whitespace(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def strip_vtt_or_srt(raw: str) -> str:
    """Convert VTT/SRT captions to readable plain text."""
    if not raw:
        return ""

    raw = raw.replace("\ufeff", "")
    lines = raw.splitlines()
    clean: list[str] = []

    timestamp_re = re.compile(r"(\d{1,2}:)?\d{2}:\d{2}[\.,]\d{3}\s*-->\s*(\d{1,2}:)?\d{2}:\d{2}[\.,]\d{3}")
    cue_number_re = re.compile(r"^\d+$")
    vtt_noise_re = re.compile(r"^(WEBVTT|Kind:|Language:|NOTE|STYLE|REGION)", re.I)

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if timestamp_re.search(line):
            continue
        if cue_number_re.match(line):
            continue
        if vtt_noise_re.match(line):
            continue

        # Remove WebVTT tags and styling fragments.
        line = re.sub(r"<[^>]+>", "", line)
        line = re.sub(r"\{[^}]+\}", "", line)
        line = html.unescape(line)
        line = normalise_whitespace(line)
        if line:
            clean.append(line)

    # De-duplicate adjacent repeated caption lines.
    deduped: list[str] = []
    last = ""
    for line in clean:
        if line != last:
            deduped.append(line)
        last = line

    return normalise_whitespace(" ".join(deduped))


def strip_json3(raw: str) -> str:
    """Extract text from YouTube json3 captions."""
    try:
        data: dict[str, Any] = json.loads(raw)
    except json.JSONDecodeError:
        return strip_vtt_or_srt(raw)

    chunks: list[str] = []
    for event in data.get("events", []):
        for seg in event.get("segs", []) or []:
            text = seg.get("utf8")
            if text:
                chunks.append(text)
    return normalise_whitespace(" ".join(chunks))


def fallback_steps_from_text(text: str, max_steps: int = 10) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", normalise_whitespace(text))
    useful = [s.strip(" -") for s in sentences if len(s.split()) >= 5]
    if not useful:
        return ["Read or watch the source once.", "Identify the main goal.", "Break the task into the smallest safe actions."]
    return [f"Step {i + 1}: {sentence}" for i, sentence in enumerate(useful[:max_steps])]
