# Clip2Steps

Paste a YouTube, TikTok, Vimeo, Instagram, or other public video URL. The app extracts captions when possible, falls back to audio transcription when needed, then returns:

- a full-video summary in **under 200 words**
- baby-step instructions
- tools/materials mentioned
- key takeaways
- safety notes or caveats

## Important reality check

Video-link extraction is not equally reliable across platforms. YouTube often has captions. TikTok and short-form platforms usually need audio extraction + transcription. Some URLs may fail because of platform changes, private videos, age gates, deleted videos, region locks, login requirements, or terms-of-service restrictions.

Use this app only with content you have the right to process. Do not use it to bypass paywalls, private content, platform restrictions, or creator permissions.

## Bring-your-own key

The app is **bring-your-own-key**: each user opens **⚙ Settings** and pastes their own free
[Groq](https://console.groq.com/keys) API key. The key is stored only in that user's browser
and sent with their requests over HTTPS — the server never stores it. So you can host one public
instance and every visitor uses (and pays nothing for) their own free Groq quota.

## Stack

- FastAPI backend
- Simple responsive HTML/CSS/JS frontend
- `yt-dlp` for public video metadata/captions/audio extraction
- Groq (or any OpenAI-compatible API) for transcription and structured summarisation
- Docker setup with `ffmpeg` installed — used for the free Render deploy

## Requirements

- **Python 3.10 or newer** (the code uses `X | None` type syntax; it will not run on 3.9).
- **ffmpeg** — required only for the audio-transcription fallback. Caption-only breakdowns work without it.
- A free **Groq API key** (entered in the app's Settings menu, not stored on the server).

## Local setup

### 1. Install system dependency (ffmpeg)

Required for the audio fallback. Skip if you only ever process videos that have captions.

macOS:

```bash
brew install ffmpeg
```

Ubuntu/Debian:

```bash
sudo apt-get update && sudo apt-get install -y ffmpeg
```

### 2. Create environment file

```bash
cp .env.example .env
```

The default `.env` already points at Groq. You don't need to put a key in it — you'll enter your
Groq key in the app's **⚙ Settings** menu. (Optionally, you can set `OPENAI_API_KEY` in `.env` as a
local fallback so you don't have to type it into Settings during development.)

### 3. Install Python dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Run the app

```bash
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

### Running tests

```bash
pip install pytest httpx        # test-only deps
pytest -q
```

### Try it without an OpenAI key (UI/dev mode)

Set `ALLOW_DEV_NO_OPENAI=true` in `.env` to get a basic heuristic breakdown (no API
calls). Caption extraction still works for real; only the AI summary is mocked. This is
for local UI testing, not production output.

## Docker setup

`ffmpeg` is already installed inside the image, so no host install is needed.

```bash
cp .env.example .env   # already points at Groq; key is entered in the app's Settings menu
docker compose up --build
```

Open:

```text
http://127.0.0.1:8000
```

## API

### `POST /api/breakdown`

Send the user's Groq key in the `X-Groq-Key` header:

```
X-Groq-Key: gsk_...
```

Request body:

```json
{
  "url": "https://www.youtube.com/watch?v=...",
  "max_summary_words": 200
}
```

Transcript fallback:

```json
{
  "transcript": "Paste transcript here...",
  "max_summary_words": 200
}
```

Response:

```json
{
  "source_type": "captions | transcription | pasted_transcript",
  "title": "Video title if available",
  "summary": "Under 200 words...",
  "summary_word_count": 123,
  "baby_steps": ["Step 1...", "Step 2..."],
  "key_takeaways": [],
  "tools_or_materials": [],
  "safety_notes": []
}
```

## Deploy free on Render

`render.yaml` + the `Dockerfile` (which installs `ffmpeg`) make this a one-connect deploy:

1. Push this repo to GitHub.
2. Go to [render.com](https://render.com) → **New → Blueprint** → connect this repo.
3. Render reads `render.yaml`, builds the Docker image, and deploys on the **free** plan.
4. Open the live URL, click **⚙ Settings**, paste a free Groq key, and break down a link.

No API key is set on the server — it's bring-your-own-key per user. The free plan sleeps when
idle, so the first request after a quiet spell takes ~30 seconds to wake.

**Heads-up on cloud IPs:** YouTube and similar sites sometimes block requests from datacenter IP
ranges (Render, etc.). Caption extraction may fail on a hosted instance even though it works on
your laptop. The app fails gracefully with a clear message if that happens.

## Environment variables

Normally you set **none** of these — users bring their own key in the Settings menu, and the
defaults point at Groq. They exist for local convenience and tuning.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | _(none)_ | Optional server-side fallback key. Leave unset for bring-your-own-key. |
| `OPENAI_BASE_URL` | Groq endpoint | API endpoint. Defaults to `https://api.groq.com/openai/v1`. |
| `OPENAI_SUMMARY_MODEL` | `llama-3.3-70b-versatile` | Model used for the structured breakdown. |
| `OPENAI_TRANSCRIBE_MODEL` | `whisper-large-v3-turbo` | Model used for the audio fallback. |
| `OPENAI_TIMEOUT_SECONDS` | `60` | Per-request timeout for AI calls. |
| `MAX_VIDEO_SECONDS` | `1800` | Reject videos longer than this (cost/time guard). |
| `MAX_TRANSCRIPT_CHARS` | `120000` | Transcript is clamped to this length before summarising. |
| `MAX_AUDIO_MB` | `24` | Audio larger than this is split into chunks before transcription. |
| `ALLOW_AUDIO_FALLBACK` | `true` | Set `false` to use captions only (no audio download/transcription). |
| `ALLOW_DEV_NO_OPENAI` | `false` | Local-only heuristic output when no key is set. |
| `CORS_ALLOW_ORIGINS` | `*` | Comma-separated allowed origins. |

## Known limitations

- **Video extraction is best-effort.** YouTube, TikTok, and similar sites change frequently
  and actively block scrapers. `yt-dlp` is therefore a moving target — **keep it upgraded**
  (`pip install -U yt-dlp`). A stale `yt-dlp` is the most common cause of "could not read
  video" errors. Private, age-gated, login-only, region-locked, or deleted videos will fail
  by design, and the app returns a clear message instead of a stack trace.
- **Audio fallback needs ffmpeg + a Groq key**, and longer videos take longer.
- **Cloud IP blocking.** Hosted on a datacenter (Render etc.), YouTube may block caption fetches
  even though they work locally. Handled gracefully with a clear message.
- **No persistence.** Results are not stored; there is no database, accounts, or history.
- **Single-process, synchronous.** Fine for an MVP and light traffic; long audio jobs block a
  worker. Add a job queue before exposing this to real load (see below).

## Production notes

For a real SaaS version, add:

- authentication
- per-user rate limits
- job queue for long videos
- storage for saved breakdowns
- user history
- stricter domain allowlist
- payments
- background workers for audio transcription
- observability/logging
- copyright/acceptable-use policy

The current version is an MVP that is suitable for local development and controlled deployment.
