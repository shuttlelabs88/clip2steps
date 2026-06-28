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

## Two ways to run it

This repo ships **two** versions:

| | What it does | Video links? | Hosting |
| --- | --- | --- | --- |
| **A. Browser-only** (`docs/index.html`) | Paste a transcript → AI breakdown. Bring-your-own free Groq key, stored only in the browser. | ❌ Can't download videos (browsers can't run yt-dlp) — paste the transcript instead. | Free static hosting (GitHub Pages). No server, no keys to manage. |
| **B. Full server** (`app/`) | Paste a **link** → captions/audio extracted → AI breakdown. | ✅ Yes (via `yt-dlp` + `ffmpeg`). | Needs a Python host; you hold one API key. |

Most people who just want to share a free, no-server tool want **version A**. See [Browser-only version](#browser-only-version-github-pages) below. The rest of this README covers the full server version.

## Stack (server version)

- FastAPI backend
- Simple responsive HTML/CSS/JS frontend
- `yt-dlp` for public video metadata/captions/audio extraction
- OpenAI- or Groq-compatible API for transcription and structured summarisation
- Optional Docker setup with `ffmpeg` installed

## Requirements

- **Python 3.10 or newer** (the code uses `X | None` type syntax; it will not run on 3.9).
- **ffmpeg** — required only for the audio-transcription fallback. Caption-only breakdowns work without it.
- An **OpenAI API key** for real AI output (a no-key dev mode exists for UI testing, see below).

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

Edit `.env` and set:

```bash
OPENAI_API_KEY=your_key_here
```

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
cp .env.example .env   # set OPENAI_API_KEY
docker compose up --build
```

Open:

```text
http://127.0.0.1:8000
```

## API

### `POST /api/breakdown`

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

## Browser-only version (GitHub Pages)

`docs/index.html` is a single self-contained file (HTML + CSS + JS, no build step). Each user
pastes their **own** free Groq API key, which is stored only in their browser's `localStorage`
and sent only to Groq. There is no server and no shared key.

**Try it locally:** just open `docs/index.html` in a browser.

**Publish it free on GitHub Pages:**

1. Push this repo to GitHub.
2. Repo → **Settings → Pages**.
3. Under "Build and deployment", set **Source: Deploy from a branch**, **Branch: `main` / `/docs`**, Save.
4. Wait ~1 minute. Your app is live at `https://<your-username>.github.io/<repo-name>/`.

Anyone who visits gets a free Groq key from [console.groq.com/keys](https://console.groq.com/keys),
pastes it once, then pastes transcripts to get breakdowns. **Note:** the browser version can't
download videos — users paste the transcript text (on YouTube: ··· → "Show transcript" → copy).

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | _(none)_ | Required for real AI summaries and audio transcription. |
| `OPENAI_SUMMARY_MODEL` | `gpt-4.1-mini` | Model used for the structured breakdown. |
| `OPENAI_TRANSCRIBE_MODEL` | `gpt-4o-mini-transcribe` | Model used for the audio fallback. |
| `OPENAI_TIMEOUT_SECONDS` | `60` | Per-request timeout for OpenAI calls. |
| `MAX_VIDEO_SECONDS` | `1800` | Reject videos longer than this (cost/time guard). |
| `MAX_TRANSCRIPT_CHARS` | `120000` | Transcript is clamped to this length before summarising. |
| `MAX_AUDIO_MB` | `24` | Audio larger than this is split into chunks before transcription. |
| `ALLOW_AUDIO_FALLBACK` | `true` | Set `false` to use captions only (no audio download/transcription). |
| `ALLOW_DEV_NO_OPENAI` | `false` | Local-only heuristic output when no API key is set. |
| `CORS_ALLOW_ORIGINS` | `*` | Comma-separated allowed origins. |

## Known limitations

- **Video extraction is best-effort.** YouTube, TikTok, and similar sites change frequently
  and actively block scrapers. `yt-dlp` is therefore a moving target — **keep it upgraded**
  (`pip install -U yt-dlp`). A stale `yt-dlp` is the most common cause of "could not read
  video" errors. Private, age-gated, login-only, region-locked, or deleted videos will fail
  by design, and the app returns a clear message instead of a stack trace.
- **Audio fallback needs ffmpeg + an OpenAI key**, and longer videos cost more and take longer.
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
