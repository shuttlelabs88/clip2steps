from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.ai import AIConfigurationError, AIRequestError, create_breakdown
from app.models import BreakdownRequest, BreakdownResponse
from app.text_utils import clamp_text, word_count
from app.video_sources import TranscriptUnavailableError, UnsafeUrlError, extract_transcript_from_url

load_dotenv()

logger = logging.getLogger("clip2steps")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Clip2Steps",
    description="Paste a public video link and get a short summary plus baby-step instructions.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ALLOW_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/breakdown", response_model=BreakdownResponse)
def breakdown(
    payload: BreakdownRequest,
    x_groq_key: str | None = Header(default=None),
) -> BreakdownResponse:
    try:
        if payload.transcript and len(payload.transcript.strip()) >= 50:
            source_type = "pasted_transcript"
            title = None
            transcript = payload.transcript
        else:
            if not payload.url:
                raise HTTPException(status_code=400, detail="Paste a video link.")
            result = extract_transcript_from_url(payload.url, x_groq_key)
            source_type = result.source_type
            title = result.title
            transcript = result.transcript

        transcript = clamp_text(transcript, int(os.getenv("MAX_TRANSCRIPT_CHARS", "120000")))
        data = create_breakdown(transcript, payload.max_summary_words, x_groq_key)

        return BreakdownResponse(
            source_type=source_type,  # type: ignore[arg-type]
            title=title,
            summary=data["summary"],
            summary_word_count=word_count(data["summary"]),
            baby_steps=data.get("baby_steps", []),
            key_takeaways=data.get("key_takeaways", []),
            tools_or_materials=data.get("tools_or_materials", []),
            safety_notes=data.get("safety_notes", []),
            transcript_chars_used=len(transcript),
        )

    except UnsafeUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except TranscriptUnavailableError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AIConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except AIRequestError as exc:
        # AI service was reachable but failed; the message is already user-safe.
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception:
        # Never leak internals/stack traces to the client. Log the real cause.
        logger.exception("Unexpected error while creating breakdown")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong on our side. Please try again in a moment.",
        )
