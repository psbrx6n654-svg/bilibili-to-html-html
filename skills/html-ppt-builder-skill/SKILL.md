---
name: html-ppt-builder-skill
description: Build a classroom-ready PPTX, PDF, or standalone HTML presentation from structured lesson content with Marp. Use for the final export stage of this project, for converting lesson JSON or Marp Markdown to presentation formats, or when a video-derived lesson must become a directly usable slide deck.
---

# Build the presentation

## Workflow

1. Run `python3 generate.py <B站链接或本地视频> --title "课题名称"` from the repository root.
2. For the default HTML, follow `personal-homepage-skill` Presentation Mode and render `templates/presentation/deck.html` as a fixed 1920×1080 standalone deck.
3. Include stable slide metadata, keyboard/fullscreen navigation, inline editing, local saving, and HTML re-export.
4. For PPTX/PDF, render structured content through `templates/marp/theme.css` into 16:9 Marp Markdown.
5. Store teacher narration as presenter notes, never as audience-facing slide copy.
6. In `auto` mode, choose standalone HTML because it avoids browser rendering and is fastest.
7. Validate the file signature/structure and confirm 12–18 slides.

## Layout rules

- Keep the title slide minimal.
- Use at least 28px-equivalent body text and strong title hierarchy.
- Use flat compositions; avoid dense dashboards and excessive cards.
- Shorten content before reducing type size.
- Keep all essential content inside safe margins.

## Failure handling

If Marp is missing, instruct the user to run `npm install`. Never claim an output exists until format-specific validation passes.
