from __future__ import annotations

import glob
import ipaddress
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yt_dlp

from app.ai import make_client, resolve_api_key
from app.text_utils import normalise_whitespace, strip_json3, strip_vtt_or_srt


class VideoSourceError(RuntimeError):
    pass


class UnsafeUrlError(VideoSourceError):
    pass


class TranscriptUnavailableError(VideoSourceError):
    pass


@dataclass
class TranscriptResult:
    source_type: str
    transcript: str
    title: str | None = None
    duration: int | None = None


USER_AGENT = "Mozilla/5.0 Clip2Steps/1.0"
MIN_TRANSCRIPT_CHARS = 120


def extract_transcript_from_url(url: str, api_key: str | None = None) -> TranscriptResult:
    validate_public_url(url)

    info = _extract_info(url)
    title = info.get("title")
    duration = info.get("duration")
    max_duration = int(os.getenv("MAX_VIDEO_SECONDS", "1800"))

    if duration and duration > max_duration:
        raise TranscriptUnavailableError(
            f"Video is too long for this MVP ({duration}s). Limit is {max_duration}s. Increase MAX_VIDEO_SECONDS if you accept the cost."
        )

    caption_text = _try_caption_text(info)
    if len(caption_text) >= MIN_TRANSCRIPT_CHARS:
        return TranscriptResult(source_type="captions", transcript=caption_text, title=title, duration=duration)

    if os.getenv("ALLOW_AUDIO_FALLBACK", "true").lower() != "true":
        raise TranscriptUnavailableError("No captions were found and audio fallback is disabled.")

    transcript = _download_audio_and_transcribe(url, api_key)
    if len(transcript) < MIN_TRANSCRIPT_CHARS:
        raise TranscriptUnavailableError("Could not produce a useful transcript from this video.")

    return TranscriptResult(source_type="transcription", transcript=transcript, title=title, duration=duration)


def validate_public_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeUrlError("Only http and https video links are supported.")
    if not parsed.hostname:
        raise UnsafeUrlError("The URL does not contain a hostname.")

    host = parsed.hostname.lower()
    if host in {"localhost", "0.0.0.0"} or host.endswith(".local"):
        raise UnsafeUrlError("Local/private URLs are not allowed.")

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return

    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        raise UnsafeUrlError("Private network URLs are not allowed.")


def _extract_info(url: str) -> dict[str, Any]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "http_headers": {"User-Agent": USER_AGENT},
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(url, download=False) or {}
    except Exception as exc:  # yt-dlp raises many extractor-specific exception classes
        raise TranscriptUnavailableError(f"Could not read video metadata/captions: {exc}") from exc


def _try_caption_text(info: dict[str, Any]) -> str:
    tracks = []
    subtitles = info.get("subtitles") or {}
    automatic = info.get("automatic_captions") or {}

    for container in (subtitles, automatic):
        tracks.extend(_prioritised_tracks(container))

    for track in tracks:
        url = track.get("url")
        ext = (track.get("ext") or "").lower()
        if not url:
            continue
        try:
            raw = _fetch_text(url)
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue

        if ext == "json3" or "json3" in url:
            text = strip_json3(raw)
        else:
            text = strip_vtt_or_srt(raw)

        text = normalise_whitespace(text)
        if len(text) >= MIN_TRANSCRIPT_CHARS:
            return text

    return ""


def _prioritised_tracks(container: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    if not container:
        return []

    language_priority = [
        "en",
        "en-US",
        "en-GB",
        "a.en",
        "en-orig",
    ]
    extension_priority = {"vtt": 0, "srt": 1, "json3": 2, "srv3": 3, "ttml": 4}

    ordered: list[dict[str, Any]] = []

    def sort_key(item: tuple[str, dict[str, Any]]) -> tuple[int, int]:
        lang, track = item
        lang_rank = language_priority.index(lang) if lang in language_priority else 99
        ext_rank = extension_priority.get((track.get("ext") or "").lower(), 50)
        return (lang_rank, ext_rank)

    flattened: list[tuple[str, dict[str, Any]]] = []
    for lang, lang_tracks in container.items():
        for track in lang_tracks or []:
            flattened.append((lang, track))

    for _, track in sorted(flattened, key=sort_key):
        ordered.append(track)
    return ordered


def _fetch_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _download_audio_and_transcribe(url: str, api_key: str | None = None) -> str:
    if not resolve_api_key(api_key) and os.getenv("ALLOW_DEV_NO_OPENAI", "false").lower() != "true":
        raise TranscriptUnavailableError("This video has no captions, so it needs audio transcription — add your Groq API key in Settings.")

    if shutil.which("ffmpeg") is None:
        raise TranscriptUnavailableError("Audio fallback requires ffmpeg. Install ffmpeg or use a video with captions.")

    with tempfile.TemporaryDirectory(prefix="clip2steps_") as tmp:
        tmp_path = Path(tmp)
        outtmpl = str(tmp_path / "source.%(ext)s")
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "socket_timeout": 30,
            "http_headers": {"User-Agent": USER_AGENT},
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "64",
                }
            ],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as exc:
            raise TranscriptUnavailableError(f"Audio download failed: {exc}") from exc

        audio_files = sorted(tmp_path.glob("*.mp3"))
        if not audio_files:
            raise TranscriptUnavailableError("Audio extraction did not produce an MP3 file.")

        chunks = _ensure_audio_chunks(audio_files[0], tmp_path)
        return normalise_whitespace(" ".join(_transcribe_audio_file(chunk, api_key) for chunk in chunks))


def _ensure_audio_chunks(audio_file: Path, tmp_path: Path) -> list[Path]:
    max_mb = int(os.getenv("MAX_AUDIO_MB", "24"))
    if audio_file.stat().st_size <= max_mb * 1024 * 1024:
        return [audio_file]

    chunk_dir = tmp_path / "chunks"
    chunk_dir.mkdir(exist_ok=True)
    pattern = str(chunk_dir / "chunk_%03d.mp3")

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(audio_file),
        "-f",
        "segment",
        "-segment_time",
        "600",
        "-acodec",
        "libmp3lame",
        "-b:a",
        "48k",
        pattern,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    chunks = [Path(p) for p in sorted(glob.glob(str(chunk_dir / "*.mp3")))]
    if not chunks:
        raise TranscriptUnavailableError("Could not split audio into transcription chunks.")
    return chunks


def _transcribe_audio_file(path: Path, api_key: str | None = None) -> str:
    key = resolve_api_key(api_key)
    if os.getenv("ALLOW_DEV_NO_OPENAI", "false").lower() == "true" and not key:
        return "Development transcript placeholder. Add a Groq API key to transcribe real audio."

    client = make_client(key)
    model = os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-large-v3-turbo")
    with path.open("rb") as audio:
        result = client.audio.transcriptions.create(
            model=model,
            file=audio,
            response_format="text",
        )
    return result if isinstance(result, str) else getattr(result, "text", "")
