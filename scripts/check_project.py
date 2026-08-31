#!/usr/bin/env python3
"""Small dependency-light structural checks for the project and generated PPTX."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = [
    "video-to-transcript-skill",
    "transcript-to-lesson-slides-skill",
    "html-ppt-builder-skill",
    "teaching-slide-polisher-skill",
]


class DeckParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.slides = []
        self.edit_ids = []
        self.has_stage = False
        self.has_export = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = set(attributes.get("class", "").split())
        if "stage" in classes:
            self.has_stage = True
        if tag == "section" and "slide" in classes:
            self.slides.append({**attributes, "classes": classes})
        if "data-edit-id" in attributes:
            self.edit_ids.append(attributes["data-edit-id"])
        if attributes.get("id") == "exportHtml":
            self.has_export = True


def load_generator():
    spec = importlib.util.spec_from_file_location("deck_generator", ROOT / "generate.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    for name in SKILLS:
        path = ROOT / ".agents" / "skills" / name / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\n")
        assert f"name: {name}\n" in text
        assert "description:" in text
        assert (path.parent / "agents" / "openai.yaml").is_file()

    module = load_generator()
    transcript = (ROOT / "examples" / "sample_transcript.txt").read_text(encoding="utf-8")
    lesson = module.make_lesson("自检课题", transcript, 12)
    assert len(lesson["slides"]) == 12
    assert all(slide["teacher_notes"].strip() for slide in lesson["slides"])
    assert all(len(slide["bullets"]) <= 5 for slide in lesson["slides"])
    markdown = module.render_marp(lesson)
    assert markdown.count("\n---\n") == 12
    assert "<!--" in markdown and "teacher_notes" not in markdown
    html_deck = module.render_presentation_html(lesson)
    parser = DeckParser()
    parser.feed(html_deck)
    assert len(parser.slides) == 12
    assert parser.has_stage and parser.has_export
    assert sum("active" in slide["classes"] for slide in parser.slides) == 1
    assert all(slide.get("data-slide-id") for slide in parser.slides)
    assert all(slide.get("data-original-number") for slide in parser.slides)
    assert all(slide.get("data-slide-title") for slide in parser.slides)
    assert len({slide["data-slide-id"] for slide in parser.slides}) == 12
    assert parser.slides[0]["data-slide-id"] == "lesson-opening"
    assert parser.slides[-1]["data-slide-id"] == "after-class-transfer"
    assert parser.edit_ids and len(parser.edit_ids) == len(set(parser.edit_ids))
    assert 'edit-toggle' in html_deck
    assert 'data-edit-version="source"' in html_deck
    for shortcut in ("ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Home", "End", "Space"):
        assert shortcut in html_deck
    assert "requestFullscreen" in html_deck
    assert "localStorage.setItem" in html_deck
    assert "export-${Date.now()}" in html_deck

    generated = sorted(
        path for path in (ROOT / "output").iterdir() if path.suffix.lower() in {".pptx", ".pdf", ".html"}
    )
    for artifact in generated:
        if artifact.suffix.lower() == ".pptx":
            with zipfile.ZipFile(artifact) as archive:
                names = archive.namelist()
            slide_count = sum(bool(re.fullmatch(r"ppt/slides/slide\d+\.xml", n)) for n in names)
            assert 12 <= slide_count <= 18, f"{artifact.name}: {slide_count} pages"
        elif artifact.suffix.lower() == ".pdf":
            assert artifact.read_bytes().startswith(b"%PDF-")
        else:
            document = artifact.read_text(encoding="utf-8")
            slide_count = len(re.findall(r"<section\b", document, re.I))
            assert 12 <= slide_count <= 18, f"{artifact.name}: {slide_count} pages"

    print(json.dumps({"skills": 4, "draft_slides": 12, "outputs_checked": len(generated)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
