# bilibili-to-html-ppt

把 B站视频链接或本地视频自动整理成适合初中信息技术课堂使用的演示文稿。生成流程优先使用原字幕；没有字幕时使用本地 Whisper 转写；最终输出 12–18 页课件，并把每页教师讲解词写入演讲者备注。

默认直接生成速度最快的单文件 HTML。HTML 采用 `shengjidaguai-china/personal-homepage-skill` 的 Presentation Mode：固定 1920×1080 舞台、全屏键盘翻页、稳定页面元数据、教师备注和内联编辑。HTML 不需要浏览器渲染或 Office 封装；需要其他格式时可以显式指定。

设计与交互契约来源：[shengjidaguai-china/personal-homepage-skill](https://github.com/shengjidaguai-china/personal-homepage-skill)。项目保留独立实现，不复制该仓库的主页模板或示例内容。

## 安装

需要 Python 3.10+、Node.js 18+。PPTX/PDF 导出还需要 Chrome、Edge 或 Chromium；HTML 不需要浏览器。首次使用执行：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install
```

## 一个命令生成演示文稿（默认最快 HTML）

```bash
npm run generate -- "https://www.bilibili.com/video/BV..." --title "人工智能初体验"
```

或使用本地视频：

```bash
npm run generate -- "/绝对路径/课堂视频.mp4" --title "认识计算机网络"
```

完成后打开 `output/课题名称.html`。默认生成 12 页，适合约 40 分钟课堂；可用 `--slides 14` 调整为 12–18 页，用 `--whisper-model medium` 提高无字幕视频的转写精度。

HTML 操作：方向键、空格、PageUp/PageDown 翻页，`Home/End` 跳到首尾页，`F` 全屏，`E` 进入编辑，`Cmd/Ctrl+S` 保存。鼠标移到左上角可点击“编辑”和“导出 HTML”。

需要 PPTX 或 PDF 时可以强制格式：

```bash
npm run generate -- "/绝对路径/课堂视频.mp4" --format pptx
```

## 快速验证（无需视频）

```bash
npm run generate -- --transcript-file examples/sample_transcript.txt --title "网络安全第一课"
npm run check
```

## 失败与兜底

- B站会员、登录、地区或版权限制可能导致下载失败。程序不会绕过限制，会提示下载视频后改用本地文件。
- 首次 Whisper 转写会下载模型；不希望下载模型时，请优先使用带字幕的视频。
- 如果提示找不到 Marp，先运行 `npm install`。PPTX/PDF 依赖 Chrome、Edge 或 Chromium；最快的默认 HTML 不需要浏览器。
- 转写和自动课件结构是可编辑初稿。正式授课前建议用 `.agents/skills/teaching-slide-polisher-skill` 的清单复核。

## 项目结构

```text
bilibili-to-html-ppt/
├── .agents/skills/                 # 四个可复用 Codex Skills
├── examples/sample_transcript.txt  # 无视频快速演示
├── output/                         # 最终 PPTX、PDF 或 HTML
├── scripts/check_project.py        # 项目与输出文件自检
├── templates/marp/theme.css        # 16:9 课堂主题
├── templates/presentation/deck.html # personal-homepage-skill 演示模板
├── generate.py                     # 唯一生成入口
├── package.json                    # Marp CLI 与单命令入口
└── requirements.txt                # 视频下载和本地转写依赖
```

## 常用参数

```text
--title TEXT             课题名称
--output PATH            输出路径（后缀按实际格式调整）
--format auto|pptx|pdf|html
                          默认 auto，直接选择最快的 HTML
--slides 12..18          幻灯片数量，默认 12
--whisper-model NAME     Whisper 模型，默认 small
--language zh|en|...     转写语言，默认 zh
--transcript-file PATH   跳过视频阶段，用现有文字稿生成
--keep-work              保留中间文字稿、JSON 和 Markdown
```

仅处理你有权使用的内容。课件应提炼和改写知识结构，不应公开复制他人的完整字幕或课程。
