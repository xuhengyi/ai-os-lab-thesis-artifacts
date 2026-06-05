from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import asdict
from datetime import datetime
import json
import sys
import time
from pathlib import Path
from typing import Callable, TypeVar

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from scripts.product_demo_record import DEMO_QUESTIONS, PROGRESS_LINES, DemoEvent, product_answer
from scripts.render_product_demo_video import build_video
from src.errors import RAGError
from src.pipeline import _run_turn
from src.schemas import TeachingAnswer


T = TypeVar("T")
DEFAULT_EVENTS = PROJECT_DIR / "demo_recordings" / "product_demo_20260530_events.json"
DEFAULT_VIDEO = PROJECT_DIR / "demo_recordings" / "product_demo_20260530.mp4"


class ProductConsole:
    def __init__(
        self,
        *,
        no_color: bool = False,
        no_progress: bool = False,
        keep_progress: bool = False,
    ) -> None:
        self.no_color = no_color
        self.no_progress = no_progress
        self.keep_progress = keep_progress
        self.stream = sys.stdout
        self._progress_active = False

    @property
    def _ansi_enabled(self) -> bool:
        return self.stream.isatty() and not self.no_color

    @property
    def _transient_progress_enabled(self) -> bool:
        return self.stream.isatty() and not self.keep_progress

    def _gray(self, text: str) -> str:
        if not self._ansi_enabled:
            return text
        return f"\033[90m{text}\033[0m"

    def _clear_progress(self) -> None:
        if self._progress_active and self.stream.isatty():
            self.stream.write("\r\033[2K")
            self.stream.flush()
        self._progress_active = False

    def header(self) -> None:
        print("OS-Assistant 自学助手", flush=True)
        print("学生侧产品模式：只显示问题、必要进度和自然语言回答。", flush=True)

    def system(self, text: str) -> None:
        self._clear_progress()
        print(f"\n{text}", flush=True)

    def question(self, text: str) -> None:
        self._clear_progress()
        print(f"\n你：{text}", flush=True)

    def progress(self, text: str) -> None:
        if self.no_progress:
            return
        line = self._gray(f"助手正在处理：{text}")
        if self._transient_progress_enabled:
            self.stream.write("\r\033[2K" + line)
            self.stream.flush()
            self._progress_active = True
            return
        if self.keep_progress:
            print(line, flush=True)

    def answer(self, text: str) -> None:
        self._clear_progress()
        print(f"\n助手：\n{text.strip()}\n", flush=True)

    def footer(self) -> None:
        self._clear_progress()
        print("演示结束：学生看到的是自然语言讲解；检索和证据整理都在后台完成。", flush=True)


def append_event(events: list[DemoEvent], started: float, role: str, text: str) -> None:
    events.append(DemoEvent(role=role, text=text, at_seconds=round(time.perf_counter() - started, 2)))


def write_events(path: Path, events: list[DemoEvent], *, title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "title": title,
        "events": [asdict(event) for event in events],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_with_progress(
    action: Callable[[], T],
    *,
    console: ProductConsole,
    events: list[DemoEvent],
    global_started: float,
) -> T:
    turn_started = time.perf_counter()
    next_line = 0
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(action)
        while True:
            elapsed = time.perf_counter() - turn_started
            while next_line < len(PROGRESS_LINES) and elapsed >= PROGRESS_LINES[next_line][0]:
                line = PROGRESS_LINES[next_line][1]
                append_event(events, global_started, "progress", line)
                console.progress(line)
                next_line += 1
            try:
                return future.result(timeout=0.5)
            except FutureTimeoutError:
                continue


class LiveProductSession:
    def __init__(
        self,
        *,
        variant: str = "optimized",
        user_id: str | None = None,
        session_id: str | None = None,
        api_base_url: str | None = None,
    ) -> None:
        self.variant = variant
        self.user_id = user_id
        self.session_id = session_id
        self.api_base_url = api_base_url

    def ask(self, question: str) -> TeachingAnswer:
        turn = _run_turn(
            question,
            session_id=self.session_id,
            api_base_url=self.api_base_url,
            user_id=self.user_id,
            variant=self.variant,
        )
        self.session_id = turn.session_id
        return turn.assistant_answer


def run_live_questions(
    questions: list[tuple[str, str]],
    *,
    console: ProductConsole,
    events_output: Path | None,
    render_video: Path | None,
    variant: str,
    user_id: str | None,
    session_id: str | None,
    api_base_url: str | None,
) -> list[DemoEvent]:
    events: list[DemoEvent] = []
    started = time.perf_counter()
    session = LiveProductSession(variant=variant, user_id=user_id, session_id=session_id, api_base_url=api_base_url)
    console.header()
    append_event(events, started, "system", "已连接操作系统课程知识库。下面演示的是学生侧体验：只显示进度和自然语言回答。")

    for scenario, question in questions:
        append_event(events, started, "system", scenario)
        console.system(f"--- {scenario} ---")
        append_event(events, started, "user", question)
        console.question(question)
        answer = run_with_progress(lambda q=question: session.ask(q), console=console, events=events, global_started=started)
        text = product_answer(answer, question=question)
        append_event(events, started, "assistant", text)
        console.answer(text)

    console.footer()
    append_event(events, started, "system", "演示结束：学生看到的是自然语言讲解；检索和证据整理都在后台完成。")
    persist_outputs(events, events_output=events_output, render_video=render_video)
    return events


def run_interactive(
    *,
    console: ProductConsole,
    events_output: Path | None,
    render_video: Path | None,
    variant: str,
    user_id: str | None,
    session_id: str | None,
    api_base_url: str | None,
) -> list[DemoEvent]:
    events: list[DemoEvent] = []
    started = time.perf_counter()
    session = LiveProductSession(variant=variant, user_id=user_id, session_id=session_id, api_base_url=api_base_url)
    console.header()
    append_event(events, started, "system", "已连接操作系统课程知识库。下面演示的是学生侧交互模式。")
    print("输入问题后回车，输入 /exit 退出。", flush=True)

    while True:
        try:
            question = input("\n你> ").strip()
        except EOFError:
            print()
            break
        if not question or question in {"/exit", "exit", "quit"}:
            break
        append_event(events, started, "system", "现场交互模式")
        append_event(events, started, "user", question)
        answer = run_with_progress(lambda q=question: session.ask(q), console=console, events=events, global_started=started)
        text = product_answer(answer, question=question)
        append_event(events, started, "assistant", text)
        console.answer(text)

    console.footer()
    append_event(events, started, "system", "演示结束：学生看到的是自然语言讲解；检索和证据整理都在后台完成。")
    persist_outputs(events, events_output=events_output, render_video=render_video)
    return events


def replay_events(
    events_path: Path,
    *,
    console: ProductConsole,
    replay_delay: float,
    render_video: Path | None,
) -> None:
    payload = json.loads(events_path.read_text(encoding="utf-8"))
    events = payload.get("events", [])
    console.header()
    for event in events:
        role = str(event.get("role", ""))
        text = str(event.get("text", ""))
        if role == "system":
            if text in {"实验提示模式", "知识点讲解模式", "现场交互模式"}:
                console.system(f"--- {text} ---")
            elif text.startswith("演示结束"):
                console.footer()
            continue
        if role == "user":
            console.question(text)
        elif role == "progress":
            console.progress(text)
            if replay_delay > 0:
                time.sleep(replay_delay)
        elif role == "assistant":
            console.answer(text)
    if render_video:
        output = build_video(events_path, render_video)
        print(f"视频已生成：{output}", flush=True)


def persist_outputs(
    events: list[DemoEvent],
    *,
    events_output: Path | None,
    render_video: Path | None,
) -> None:
    if not events_output and not render_video:
        return
    event_path = events_output or (PROJECT_DIR / "demo_recordings" / "product_demo_cli_events.json")
    write_events(event_path, events, title="OS-Assistant product CLI demo")
    if events_output:
        print(f"事件已保存：{events_output}", flush=True)
    if render_video:
        output = build_video(event_path, render_video)
        print(f"视频已生成：{output}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Product-style OS-Assistant demo CLI")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", nargs="?", const=str(DEFAULT_EVENTS), type=Path, help="Replay an existing demo events file without calling the model")
    mode.add_argument("--question", type=str, help="Ask one live question using the same product output format")
    mode.add_argument("--interactive", action="store_true", help="Start a live multi-turn product-style CLI")
    mode.add_argument("--demo", action="store_true", help="Run the two-question defense demo live")
    parser.add_argument("--events-output", type=Path, help="Write product events for later video rendering")
    parser.add_argument("--render-video", nargs="?", const=str(DEFAULT_VIDEO), type=Path, help="Render events into the same one-screen video format")
    parser.add_argument("--replay-delay", type=float, default=0.45, help="Seconds to hold each transient replay progress line")
    parser.add_argument("--variant", choices=["baseline", "optimized"], default="optimized")
    parser.add_argument("--user-id", default="product-demo-cli")
    parser.add_argument("--session-id")
    parser.add_argument("--api-base-url", help="Use a running OS-Assistant API instead of in-process execution")
    parser.add_argument("--no-progress", action="store_true", help="Do not show progress while waiting")
    parser.add_argument("--keep-progress", action="store_true", help="Print progress as persistent lines instead of hiding it before the answer")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI gray progress text")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    console = ProductConsole(no_color=args.no_color, no_progress=args.no_progress, keep_progress=args.keep_progress)

    try:
        if args.replay:
            replay_events(args.replay, console=console, replay_delay=args.replay_delay, render_video=args.render_video)
            return

        if args.question:
            run_live_questions(
                [("现场单问模式", args.question)],
                console=console,
                events_output=args.events_output,
                render_video=args.render_video,
                variant=args.variant,
                user_id=args.user_id,
                session_id=args.session_id,
                api_base_url=args.api_base_url,
            )
            return

        if args.demo:
            run_live_questions(
                DEMO_QUESTIONS,
                console=console,
                events_output=args.events_output,
                render_video=args.render_video,
                variant=args.variant,
                user_id=args.user_id,
                session_id=args.session_id,
                api_base_url=args.api_base_url,
            )
            return

        run_interactive(
            console=console,
            events_output=args.events_output,
            render_video=args.render_video,
            variant=args.variant,
            user_id=args.user_id,
            session_id=args.session_id,
            api_base_url=args.api_base_url,
        )
    except RAGError as exc:
        console._clear_progress()
        print(f"演示失败：{exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
