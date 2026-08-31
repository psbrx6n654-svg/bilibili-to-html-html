---
name: transcript-to-lesson-slides-skill
description: Convert a video transcript into a 12–18 slide lesson structure for middle-school information-technology classes. Use when a transcript must become teaching objectives, key points, difficulties, slide copy, teacher notes, classroom questions, student practice, review, and homework.
---

# Transcript to lesson slides

## Workflow

1. Read the entire transcript before selecting content.
2. Reorganize ideas into a classroom arc: situation hook, goals, explanation, demonstration, guided practice, independent practice, review, and homework.
3. Create 12–18 slides. Default to 12 for a 40-minute lesson.
4. Give every slide `title`, `bullets`, and non-empty `teacher_notes`.
5. Add a genuine classroom question or student task wherever it advances learning.
6. Keep visible text concise: at most 5 bullets per slide and one idea per bullet.
7. Rewrite in original teaching language; do not reproduce long passages from the source.

## Required content

- Learning objectives that can be observed or assessed.
- Key point and learning difficulty.
- At least one teacher demonstration.
- At least one student practice task.
- A summary and a transferable after-class task.

## Output contract

Produce the lesson JSON consumed by `generate.py`. Before building, verify the page count, teacher notes, and age-appropriate language. Then continue to `$teaching-slide-polisher-skill`.
