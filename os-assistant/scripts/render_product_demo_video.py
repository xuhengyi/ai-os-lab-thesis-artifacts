from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FONT = Path("NotoSansCJK-Regular.ttc")
DEFAULT_BOLD_FONT = Path("NotoSansCJK-Bold.ttc")


def load_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        DEFAULT_BOLD_FONT if bold else DEFAULT_FONT,
        DEFAULT_FONT,
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    if not text:
        return 0
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0]


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        paragraph = paragraph.strip()
        if not paragraph:
            lines.append("")
            continue
        current = ""
        # Keep Chinese readable by wrapping character-wise, but preserve ASCII tokens where possible.
        tokens = re.findall(r"[A-Za-z0-9_:/.\-`]+|[\u4e00-\u9fff]|[^\s]", paragraph)
        for token in tokens:
            candidate = current + token
            if current and re.match(r"[A-Za-z0-9_:/.\-`]+$", token) and not current.endswith(("`", "/", "-", "_", ".")):
                candidate = current + " " + token
            if text_width(draw, candidate, font) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = token
        if current:
            lines.append(current)
    return lines


def rounded_rect(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int, fill: str, outline: str | None = None) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline)


def fit_font_for_box(
    draw: ImageDraw.ImageDraw,
    text: str,
    *,
    max_width: int,
    max_height: int,
    start_size: int,
    min_size: int,
    bold: bool = False,
) -> tuple[ImageFont.ImageFont, list[str], int]:
    for size in range(start_size, min_size - 1, -1):
        font = load_font(size, bold=bold)
        lines = wrap_text(draw, text, font, max_width)
        line_h = max(18, int(size * 1.45))
        if len(lines) * line_h <= max_height:
            return font, lines, line_h
    font = load_font(min_size, bold=bold)
    return font, wrap_text(draw, text, font, max_width), max(18, int(min_size * 1.45))


def state_at(events: list[dict], upto: int) -> dict[str, str | list[str]]:
    scenario = ""
    question = ""
    answer = ""
    progress: list[str] = []
    for event in events[: upto + 1]:
        role = str(event.get("role", ""))
        text = str(event.get("text", ""))
        if role == "system" and text in {"实验提示模式", "知识点讲解模式"}:
            scenario = text
            progress = []
            answer = ""
        elif role == "user":
            question = text
            progress = []
            answer = ""
        elif role == "progress" and question and not answer:
            progress.append(text)
        elif role == "assistant" and question:
            answer = text
            progress = []
    return {
        "scenario": scenario,
        "question": question,
        "answer": answer,
        "progress": progress[-3:],
    }


def draw_wrapped_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    *,
    x: int,
    y: int,
    font: ImageFont.ImageFont,
    line_h: int,
    fill: str,
    max_lines: int | None = None,
) -> int:
    visible = lines if max_lines is None else lines[:max_lines]
    for line in visible:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_h
    if max_lines is not None and len(lines) > max_lines:
        draw.text((x, y), "...", font=font, fill=fill)
        y += line_h
    return y


def render_frame(events: list[dict], upto: int, *, width: int = 1440, height: int = 900) -> Image.Image:
    image = Image.new("RGB", (width, height), "#eef2f7")
    draw = ImageDraw.Draw(image)
    title_font = load_font(30, bold=True)
    subtitle_font = load_font(17)
    label_font = load_font(15, bold=True)
    small_font = load_font(14)
    tiny_font = load_font(13)

    draw.rectangle((0, 0, width, height), fill="#eef2f7")
    rounded_rect(draw, (34, 26, width - 34, height - 26), 24, "#f8fafc", "#dbe4ee")
    draw.text((68, 48), "OS-Assistant 自学助手", font=title_font, fill="#0f172a")
    draw.text((68, 88), "课程 wiki + agent · 答辩产品演示", font=subtitle_font, fill="#475569")
    rounded_rect(draw, (width - 346, 50, width - 68, 88), 18, "#e7f7ef", "#b7e3ca")
    draw.text((width - 322, 59), "学生侧只看自然语言", font=small_font, fill="#176241")

    state = state_at(events, upto)
    scenario = str(state["scenario"] or "演示准备")
    question = str(state["question"] or "正在连接操作系统课程知识库...")
    answer = str(state["answer"])
    progress = list(state["progress"])

    content_x = 68
    content_w = width - 136
    question_y = 132
    question_h = 150
    rounded_rect(draw, (content_x, question_y, content_x + content_w, question_y + question_h), 18, "#e9f2ff", "#c7ddfb")
    draw.text((content_x + 24, question_y + 18), f"问题 · {scenario}", font=label_font, fill="#346195")
    q_font, q_lines, q_line_h = fit_font_for_box(
        draw,
        question,
        max_width=content_w - 48,
        max_height=question_h - 64,
        start_size=22,
        min_size=17,
        bold=False,
    )
    draw_wrapped_lines(draw, q_lines, x=content_x + 24, y=question_y + 50, font=q_font, line_h=q_line_h, fill="#0f172a")

    answer_y = question_y + question_h + 24
    answer_h = height - answer_y - 62
    rounded_rect(draw, (content_x, answer_y, content_x + content_w, answer_y + answer_h), 18, "#ffffff", "#d9e1e8")
    draw.text((content_x + 24, answer_y + 18), "回答", font=label_font, fill="#334155")

    if answer:
        a_font, a_lines, a_line_h = fit_font_for_box(
            draw,
            answer,
            max_width=content_w - 56,
            max_height=answer_h - 76,
            start_size=19,
            min_size=13,
            bold=False,
        )
        draw_wrapped_lines(
            draw,
            a_lines,
            x=content_x + 28,
            y=answer_y + 52,
            font=a_font,
            line_h=a_line_h,
            fill="#0f172a",
        )
    else:
        waiting_font = load_font(20, bold=True)
        draw.text((content_x + 28, answer_y + 58), "正在组织回答...", font=waiting_font, fill="#334155")
        # Progress is intentionally quiet and disappears once the final answer arrives.
        py = answer_y + 104
        for line in progress:
            lines = wrap_text(draw, line, small_font, content_w - 56)
            for wrapped in lines:
                draw.text((content_x + 28, py), wrapped, font=small_font, fill="#94a3b8")
                py += 24

    draw.text((width - 270, height - 48), "Generated demo video", font=tiny_font, fill="#94a3b8")
    return image


def write_gif(frames: Iterable[Image.Image], output_path: Path, *, duration_ms: int) -> None:
    frames = list(frames)
    frames[0].save(output_path, save_all=True, append_images=frames[1:], duration=duration_ms, loop=0)


def write_mp4(frames: list[Image.Image], output_path: Path, *, fps: int) -> bool:
    try:
        import imageio.v2 as imageio  # type: ignore
        import numpy as np
    except Exception:
        return False
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with imageio.get_writer(output_path, fps=fps, codec="libx264", quality=8) as writer:
        for frame in frames:
            writer.append_data(np.asarray(frame))
    return True


def build_video(events_path: Path, output_path: Path, *, fps: int = 2) -> Path:
    payload = json.loads(events_path.read_text(encoding="utf-8"))
    events = payload["events"]
    frames: list[Image.Image] = []
    for idx in range(len(events)):
        frame = render_frame(events, idx)
        repeat = 2 if events[idx]["role"] in {"progress", "system"} else 4
        frames.extend([frame] * repeat)
    # Hold on final state.
    if events:
        frames.extend([render_frame(events, len(events) - 1)] * 6)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() == ".mp4" and write_mp4(frames, output_path, fps=fps):
        return output_path

    gif_path = output_path.with_suffix(".gif")
    duration_ms = int(1000 / max(1, fps))
    write_gif(frames, gif_path, duration_ms=duration_ms)
    return gif_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the product-style demo transcript into a video-like artifact.")
    parser.add_argument("events", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "demo_recordings" / "product_demo_20260530.mp4")
    parser.add_argument("--fps", type=int, default=2)
    args = parser.parse_args()
    path = build_video(args.events, args.output, fps=args.fps)
    print(path)


if __name__ == "__main__":
    main()
