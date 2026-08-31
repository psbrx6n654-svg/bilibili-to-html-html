#!/usr/bin/env python3
"""One-command Bilibili/local-video to a middle-school lesson deck."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
THEME = ROOT / "templates" / "marp" / "theme.css"
HTML_TEMPLATE = ROOT / "templates" / "presentation" / "deck.html"


class PipelineError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="把 B站链接或本地视频生成初中信息技术课堂 PPTX。"
    )
    parser.add_argument("source", nargs="?", help="B站链接或本地视频路径")
    parser.add_argument("--title", help="课题名称；省略时使用视频标题或文件名")
    parser.add_argument("--output", type=Path, help="PPTX 输出路径")
    parser.add_argument(
        "--format",
        choices=("auto", "pptx", "pdf", "html"),
        default="auto",
        help="输出格式；auto 直接选择最快的单文件 HTML",
    )
    parser.add_argument("--slides", type=int, default=12, help="页数，范围 12–18")
    parser.add_argument("--whisper-model", default="small", help="faster-whisper 模型")
    parser.add_argument("--language", default="zh", help="语音识别语言")
    parser.add_argument("--transcript-file", type=Path, help="跳过视频处理，直接读取文字稿")
    parser.add_argument("--keep-work", action="store_true", help="在 work/ 中保留中间文件")
    arguments = sys.argv[1:]
    if arguments[:1] == ["--"]:  # npm removes the separator; pnpm forwards it.
        arguments = arguments[1:]
    args = parser.parse_args(arguments)
    if not 12 <= args.slides <= 18:
        parser.error("--slides 必须在 12 到 18 之间")
    if not args.source and not args.transcript_file:
        parser.error("请提供 B站链接、本地视频路径或 --transcript-file")
    return args


def safe_name(value: str) -> str:
    value = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "-", value).strip(" .-")
    return value[:80] or "教学课件"


def clean_subtitles(path: Path) -> str:
    lines: list[str] = []
    previous = ""
    in_block = False
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if line.startswith(("NOTE", "STYLE", "REGION")):
            in_block = True
            continue
        if in_block:
            if not line:
                in_block = False
            continue
        if (
            not line
            or line == "WEBVTT"
            or line.isdigit()
            or "-->" in line
            or line.startswith(("Kind:", "Language:"))
        ):
            continue
        line = html.unescape(re.sub(r"<[^>]+>", "", line)).strip()
        if line and line != previous:
            lines.append(line)
            previous = line
    return "\n".join(lines).strip()


def download_bilibili(url: str, work: Path) -> tuple[Path, str]:
    host = urlparse(url).netloc.lower()
    if not (host.endswith("bilibili.com") or host.endswith("b23.tv")):
        raise PipelineError("目前链接模式只支持 bilibili.com 或 b23.tv；也可以直接传入本地视频。")
    try:
        import yt_dlp  # type: ignore
    except ImportError as exc:
        raise PipelineError("缺少 yt-dlp，请先运行 pip install -r requirements.txt。") from exc

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(work / "source.%(ext)s"),
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["zh-CN", "zh-Hans", "zh", "en"],
        "subtitlesformat": "vtt/srt/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            title = str(info.get("title") or "B站教学视频")
    except Exception as exc:
        raise PipelineError(
            "无法解析该 B站链接，请下载视频后改用本地文件路径。"
            "程序不会绕过登录、会员、地区或版权限制。"
        ) from exc

    media = next(
        (p for p in work.glob("source.*") if p.suffix.lower() not in {".vtt", ".srt", ".json"}),
        None,
    )
    if media is None:
        raise PipelineError("B站资源已读取，但没有找到可转写的媒体文件，请改用本地视频。")
    return media, title


def get_media(source: str, work: Path) -> tuple[Path, str]:
    if re.match(r"^https?://", source, re.I):
        return download_bilibili(source, work)
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise PipelineError(f"找不到本地视频：{path}")
    target = work / f"source{path.suffix.lower()}"
    shutil.copy2(path, target)
    return target, path.stem


def transcribe(media: Path, work: Path, model_name: str, language: str) -> str:
    captions = sorted([*work.glob("*.vtt"), *work.glob("*.srt")])
    for caption in captions:
        text = clean_subtitles(caption)
        if len(text) >= 20:
            print(f"✓ 使用字幕：{caption.name}")
            return text

    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise PipelineError(
            "视频没有可用字幕，且缺少 faster-whisper。请运行 pip install -r requirements.txt。"
        ) from exc

    print(f"• 没有可用字幕，开始本地语音识别（{model_name}）…")
    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segments, _ = model.transcribe(str(media), language=language, vad_filter=True)
    lines = [segment.text.strip() for segment in segments if segment.text.strip()]
    text = "\n".join(lines).strip()
    if len(text) < 20:
        raise PipelineError("转写结果过短，无法生成可靠课件。请检查视频声音或改用更大的 Whisper 模型。")
    return text


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?；;])\s*|\n+", re.sub(r"\s+", " ", text))
    return [p.strip(" ，,。") for p in parts if len(p.strip()) >= 6]


def short(value: str, limit: int = 46) -> str:
    value = re.sub(r"\s+", " ", value).strip(" ，,。；;")
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def content_chunks(text: str, count: int) -> list[list[str]]:
    items = sentences(text)
    if not items:
        raise PipelineError("文字稿没有足够的有效内容。")
    groups: list[list[str]] = [[] for _ in range(count)]
    for index, item in enumerate(items):
        groups[min(index * count // len(items), count - 1)].append(short(item))
    for index, group in enumerate(groups):
        if not group:
            group.append(short(items[min(index, len(items) - 1)]))
        del group[4:]
    return groups


def make_lesson(title: str, text: str, slide_count: int) -> dict:
    topic_groups = content_chunks(text, slide_count - 8)
    slides: list[dict] = [
        {
            "kind": "title",
            "title": title,
            "bullets": ["初中信息技术 · 视频内容重构课"],
            "teacher_notes": "用一个贴近学生生活的问题导入课题，说明本节课将通过判断、操作和反思完成学习。",
        },
        {
            "title": "本节课，我们要做到",
            "bullets": ["说出核心概念", "依据线索作出判断", "完成一次规范操作", "把方法迁移到真实情境"],
            "teacher_notes": "逐条解释可观察的学习结果；提醒学生不仅要记住知识，还要能在情境中作出正确选择。",
        },
        {
            "title": "先想一想",
            "bullets": ["你在生活中遇到过类似情况吗？", "当时你依据什么作出选择？", "如果重新处理，你会改变哪一步？"],
            "teacher_notes": "邀请两名学生分享经验，不评价对错，记录他们使用过的判断依据，为后续学习制造认知冲突。",
        },
        {
            "title": "重点与难点",
            "bullets": ["重点：理解方法背后的判断依据", "难点：在新情境中选择合适操作", "策略：观察线索 → 分析影响 → 决定行动"],
            "teacher_notes": "明确本课不是记口号，而是学习一套可迁移的判断流程。用一个简单反例说明只记结论为什么不够。",
        },
    ]
    section_names = ["认识关键概念", "发现重要线索", "理解工作方法", "联系真实情境", "比较不同选择", "形成行动规则", "迁移与拓展", "进一步思考", "方法再梳理", "关键点回看"]
    for index, group in enumerate(topic_groups):
        slides.append(
            {
                "title": section_names[index],
                "bullets": group,
                "teacher_notes": f"围绕第 {index + 1} 组内容逐点讲解。每讲完一点都让学生用自己的话复述，并追问其判断依据。",
            }
        )
    slides.extend(
        [
            {
                "title": "教师演示：边做边判断",
                "bullets": ["先读清任务目标", "圈出需要判断的线索", "说明每一步为什么这样做", "完成后检查结果与影响"],
                "teacher_notes": "使用真实软件或准备好的案例演示。操作速度放慢，口头呈现思考过程；在关键步骤暂停，让学生预测下一步。",
            },
            {
                "title": "学生实践：完成挑战",
                "bullets": ["两人一组分析一个新案例", "写出至少两条判断依据", "完成操作或给出处理方案", "与另一组交换检查"],
                "teacher_notes": "给学生 8–10 分钟。巡视时重点观察依据是否充分、操作是否规范；先提问引导，不直接给答案。",
            },
            {
                "title": "一分钟回顾",
                "bullets": ["我学会的一个概念", "我能使用的一种方法", "我还需要确认的一个问题", "下次遇到类似情境，我会先……"],
                "teacher_notes": "请学生先独立写 30 秒，再随机分享。根据回答回扣目标，澄清一个最常见的误解。",
            },
            {
                "title": "课后迁移任务",
                "bullets": ["寻找一个生活中的相关案例", "记录情境、线索、判断和行动", "说明选择该行动的理由", "下节课用 1 分钟分享"],
                "teacher_notes": "说明作业提交形式和评价标准：情境真实、依据清楚、行动安全可行。提醒学生保护个人信息并遵守使用规范。",
            },
        ]
    )
    assert len(slides) == slide_count
    return {
        "title": title,
        "audience": "初中信息技术",
        "duration_minutes": 40,
        "slides": slides,
    }


def md_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("*", "\\*").replace("_", "\\_")


def render_marp(lesson: dict) -> str:
    out = [
        "---",
        "marp: true",
        "theme: classroom",
        "size: 16:9",
        "paginate: true",
        "headingDivider: false",
        "---",
        "",
    ]
    for index, slide in enumerate(lesson["slides"]):
        if index:
            out.extend(["", "---", ""])
        if slide.get("kind") == "title":
            out.extend(["<!-- _class: title -->", "<!-- _paginate: false -->", f"# {md_escape(slide['title'])}"])
        else:
            out.append(f"## {md_escape(slide['title'])}")
        out.append("")
        out.extend(f"- {md_escape(str(item))}" for item in slide["bullets"])
        notes = str(slide["teacher_notes"]).replace("--", "—")
        out.extend(["", "<!--", textwrap.fill(notes, width=90), "-->"])
    return "\n".join(out).rstrip() + "\n"


def render_presentation_html(lesson: dict) -> str:
    template = HTML_TEMPLATE.read_text(encoding="utf-8")
    total = len(lesson["slides"])
    topic_count = total - 8
    semantic_ids = [
        "lesson-opening",
        "learning-goals",
        "prior-knowledge",
        "key-challenge",
        *[f"topic-{index + 1:02d}" for index in range(topic_count)],
        "teacher-demo",
        "student-practice",
        "lesson-review",
        "after-class-transfer",
    ]
    tones = ("yellow", "mint", "coral")
    sections: list[str] = []
    for index, (slide, slide_id) in enumerate(zip(lesson["slides"], semantic_ids)):
        title = str(slide["title"])
        title_text = html.escape(title)
        title_attr = html.escape(title, quote=True)
        number = f"{index + 1:02d}"
        tone = tones[index % len(tones)]
        active = " active visible" if index == 0 else ""
        aria_hidden = "false" if index == 0 else "true"
        notes = html.escape(str(slide["teacher_notes"]))
        if index == 0:
            subtitle = html.escape(str(slide["bullets"][0]))
            body = f"""        <div data-layout-layer class="position-layer">
          <div data-motion-layer class="motion-layer title-composition" data-qa-content>
            <div class="hero-copy">
              <div class="eyebrow">VIDEO TO LESSON</div>
              <h1 data-edit-id="{slide_id}-title" contenteditable="false">{title_text}</h1>
              <p class="subtitle" data-edit-id="{slide_id}-subtitle" contenteditable="false">{subtitle}</p>
            </div>
            <div class="hero-mark" aria-hidden="true" data-qa-ignore>
              <span class="ring one"></span><span class="ring two"></span>
              <span class="glyph">{number}</span>
              <span class="label">从视频知识到课堂行动<br>40 MIN · 课堂演示</span>
            </div>
          </div>
        </div>"""
            layout = "layout-title"
        else:
            bullets = "\n".join(
                f"""                <li><span class="bullet-index">{bullet_index:02d}</span><span data-edit-id="{slide_id}-bullet-{bullet_index:02d}" contenteditable="false">{html.escape(str(item))}</span></li>"""
                for bullet_index, item in enumerate(slide["bullets"], 1)
            )
            caption = (
                "提出问题 · 连接经验" if index == 2 else
                "示范思考 · 规范操作" if slide_id == "teacher-demo" else
                "协作实践 · 依据评价" if slide_id == "student-practice" else
                "回看目标 · 迁移方法" if slide_id in {"lesson-review", "after-class-transfer"} else
                "观察线索 · 理解方法"
            )
            body = f"""        <div data-layout-layer class="position-layer">
          <div data-motion-layer class="motion-layer" data-qa-content>
            <div class="eyebrow">LESSON / {number}</div>
            <div class="content-grid">
              <div>
                <h2 class="slide-title" data-edit-id="{slide_id}-title" contenteditable="false">{title_text}</h2>
                <ol class="bullet-list">
{bullets}
                </ol>
              </div>
              <div class="visual-anchor" aria-hidden="true" data-qa-ignore>
                <span class="visual-number">{number}</span>
                <span class="visual-caption">{caption}</span>
              </div>
            </div>
          </div>
        </div>"""
            if index == 2:
                layout = "layout-question"
            elif slide_id in {"teacher-demo", "student-practice"}:
                layout = "layout-practice"
            elif slide_id in {"lesson-review", "after-class-transfer"}:
                layout = "layout-summary"
            else:
                layout = "layout-content"
        sections.append(
            f"""      <section class="slide{active} {layout}" data-tone="{tone}" data-slide-id="{slide_id}" data-original-number="{number}" data-slide-title="{title_attr}" aria-hidden="{aria_hidden}">
        <span class="deck-label">初中信息技术 · {number}</span>
{body}
        <aside class="speaker-notes" hidden>{notes}</aside>
      </section>"""
        )
    return (
        template.replace("{{DECK_TITLE}}", html.escape(str(lesson["title"])))
        .replace("{{SLIDES}}", "\n".join(sections))
    )


def find_marp() -> Path:
    local = ROOT / "node_modules" / ".bin" / "marp"
    if local.is_file():
        return local
    global_marp = shutil.which("marp")
    if global_marp:
        return Path(global_marp)
    raise PipelineError("找不到 Marp。请在项目目录先运行 npm install。")


def find_browser() -> Path | None:
    candidates = [
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
    ]
    for command in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge"):
        found = shutil.which(command)
        if found:
            candidates.append(Path(found))
    return next((path for path in candidates if path.is_file()), None)


def marp_command(markdown: Path, output: Path, output_format: str) -> list[str]:
    command = [
        str(find_marp()),
        str(markdown),
        "--output",
        str(output),
        "--theme-set",
        str(THEME),
    ]
    if output_format in {"pptx", "pdf"}:
        command.extend([f"--{output_format}", "--allow-local-files"])
        browser = find_browser()
        if browser:
            command.extend(["--browser", "chrome", "--browser-path", str(browser)])
    return command


def validate_pptx(path: Path, expected: int) -> None:
    if not path.is_file() or path.stat().st_size < 1000:
        raise PipelineError("PPTX 文件未生成或内容为空。")
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile as exc:
        raise PipelineError("生成结果不是有效的 PPTX 文件。") from exc
    count = sum(bool(re.fullmatch(r"ppt/slides/slide\d+\.xml", name)) for name in names)
    if "ppt/presentation.xml" not in names or count != expected:
        raise PipelineError(f"PPTX 结构检查失败：预期 {expected} 页，实际 {count} 页。")


def validate_output(path: Path, output_format: str, expected: int) -> None:
    if output_format == "pptx":
        validate_pptx(path, expected)
        return
    if not path.is_file() or path.stat().st_size < 500:
        raise PipelineError(f"{output_format.upper()} 文件未生成或内容为空。")
    if output_format == "pdf":
        if not path.read_bytes().startswith(b"%PDF-"):
            raise PipelineError("生成结果不是有效的 PDF 文件。")
        return
    document = path.read_text(encoding="utf-8", errors="replace")
    count = len(re.findall(r"<section\b", document, re.I))
    if "<html" not in document.lower() or count != expected:
        raise PipelineError(f"HTML 结构检查失败：预期 {expected} 页，实际 {count} 页。")


def export_deck(
    markdown: Path,
    html_document: str,
    base_output: Path,
    requested: str,
    expected: int,
) -> Path:
    formats = ["html"] if requested == "auto" else [requested]
    failures: list[str] = []
    for output_format in formats:
        output = base_output.with_suffix(f".{output_format}")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.unlink(missing_ok=True)
        print(f"• 正在导出 {expected} 页 {output_format.upper()}…", flush=True)
        if output_format == "html":
            output.write_text(html_document, encoding="utf-8")
            validate_output(output, output_format, expected)
            return output
        result = subprocess.run(
            marp_command(markdown, output, output_format), cwd=ROOT, text=True, capture_output=True
        )
        if result.returncode == 0:
            validate_output(output, output_format, expected)
            return output
        detail = (result.stderr or result.stdout).strip()
        failures.append(f"{output_format.upper()}: {detail}")
    raise PipelineError("导出失败：" + "\n".join(failures))


def main() -> int:
    args = parse_args()
    work_root = ROOT / "work"
    work_root.mkdir(exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix="video-to-pptx-", dir=work_root))
    try:
        if args.transcript_file:
            transcript_path = args.transcript_file.expanduser().resolve()
            if not transcript_path.is_file():
                raise PipelineError(f"找不到文字稿：{transcript_path}")
            transcript = transcript_path.read_text(encoding="utf-8").strip()
            inferred_title = transcript_path.stem
        else:
            media, inferred_title = get_media(args.source, temporary)
            transcript = transcribe(media, temporary, args.whisper_model, args.language)
        if len(transcript) < 20:
            raise PipelineError("文字稿过短，无法生成课件。")

        title = args.title or inferred_title
        lesson = make_lesson(title, transcript, args.slides)
        (temporary / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")
        (temporary / "lesson.json").write_text(
            json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        markdown = temporary / "slides.md"
        markdown.write_text(render_marp(lesson), encoding="utf-8")
        html_document = render_presentation_html(lesson)

        default_suffix = "html" if args.format == "auto" else args.format
        output = (
            args.output or ROOT / "output" / f"{safe_name(title)}.{default_suffix}"
        ).expanduser().resolve()
        output = export_deck(markdown, html_document, output, args.format, args.slides)
        print(f"✓ 已生成：{output}")
        if args.keep_work:
            kept = work_root / safe_name(title)
            if kept.exists():
                shutil.rmtree(kept)
            shutil.move(str(temporary), kept)
            print(f"✓ 中间文件：{kept}")
        return 0
    except PipelineError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    finally:
        if temporary.exists() and not args.keep_work:
            shutil.rmtree(temporary)


if __name__ == "__main__":
    raise SystemExit(main())
