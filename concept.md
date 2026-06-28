# App Concept: Clip2Steps

## One-line concept

Clip2Steps turns public video links into a short explanation and clear baby-step instructions.

## User problem

People save useful TikToks, YouTube tutorials, recipe clips, gym tips, productivity videos, and repair videos, but the actual instructions are scattered across the full video. They want the answer without rewatching.

## Target users

- ADHD users who need reduced cognitive load
- students converting lectures or explainer videos into study notes
- DIY users converting tutorials into checklists
- busy professionals extracting action steps from talks/webinars
- creators/researchers reviewing lots of short-form content

## Core user flow

1. User pastes a video link.
2. App checks for captions/transcript.
3. If captions exist, it uses them.
4. If captions are missing, it extracts audio and transcribes it.
5. AI returns:
   - summary under 200 words
   - baby-step checklist
   - tools/materials
   - key takeaways
   - safety notes
6. User copies or saves the result.

## MVP features

- URL input
- transcript fallback box
- caption extraction
- audio fallback transcription
- under-200-word summary
- baby steps
- copy result button
- error messages explaining why a link failed

## Future features

- browser extension
- mobile share-sheet integration
- saved library
- folders/tags
- exports to Notion/Google Docs
- “make this ADHD-friendly” mode
- recipe mode
- workout mode
- study notes mode
- auto-detect tutorial vs recipe vs lecture
- queue for long videos
- Stripe subscriptions

## Monetisation

- Free: 5 breakdowns/month, captions only
- Plus: paid monthly, audio fallback, saved history
- Pro: long videos, exports, batch processing

## Main risk

The hard part is not summarisation. The hard part is reliable and compliant video access across platforms. Build the app with clear fallbacks and honest errors instead of pretending every TikTok/YouTube URL will always work.
