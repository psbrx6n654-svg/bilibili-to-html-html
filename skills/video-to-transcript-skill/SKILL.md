---
name: video-to-transcript-skill
description: Download captions from Bilibili links or read local video files, then transcribe audio when captions are unavailable. Use for Bilibili-to-text, local-video transcription, subtitle extraction, timestamped transcripts, or the ingestion stage of a video-to-lesson workflow.
---

# Video to transcript

## Workflow

1. Run the project entry point from the repository root:

   `python3 generate.py <B站链接或本地视频> --title "课题名称"`

2. Prefer creator-provided Chinese subtitles, then automatic Chinese subtitles.
3. If no subtitle exists, transcribe the downloaded or local media with `faster-whisper`.
4. Preserve a plain UTF-8 transcript in the run workspace for the next skill.
5. Never invent missing speech. Mark uncertain recognition text for review.

## Failure handling

- If Bilibili rejects the request, stop with: `无法解析该 B站链接，请下载视频后改用本地文件路径。`
- Do not bypass login, membership, paywall, region, or copyright controls.
- For long media, suggest `--whisper-model small` first; use a larger model only when accuracy requires it.

## Output contract

Produce non-empty `transcript.txt`. Keep time-aligned segments when transcription provides them. Continue to `$transcript-to-lesson-slides-skill` only after confirming the transcript contains meaningful Chinese text.
