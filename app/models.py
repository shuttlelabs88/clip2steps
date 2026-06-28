from typing import Literal
from pydantic import BaseModel, Field, model_validator


class BreakdownRequest(BaseModel):
    url: str | None = Field(default=None, description="Public video URL to analyse")
    transcript: str | None = Field(default=None, description="Optional pasted transcript fallback")
    max_summary_words: int = Field(default=200, ge=50, le=200)

    @model_validator(mode="after")
    def has_source(self):
        if not self.url and not self.transcript:
            raise ValueError("Provide either a video URL or a pasted transcript.")
        return self


class BreakdownResponse(BaseModel):
    source_type: Literal["captions", "transcription", "pasted_transcript"]
    title: str | None = None
    summary: str
    summary_word_count: int
    baby_steps: list[str]
    key_takeaways: list[str]
    tools_or_materials: list[str]
    safety_notes: list[str]
    transcript_chars_used: int
