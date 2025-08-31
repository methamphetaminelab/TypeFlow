from __future__ import annotations
import json
import random
import time
from dataclasses import dataclass
from typing import List, Dict
import pathlib

from rich.panel import Panel
from rich.text import Text
from rich.table import Table

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Static, Header, Footer

# ---------- Engine ----------
@dataclass
class TypingEngine:
    text: str
    states: List[str] = None
    cursor: int = 0
    start_time: float | None = None
    keystrokes: int = 0

    def __post_init__(self):
        self.reset(self.text)

    def reset(self, new_text: str | None = None):
        if new_text is not None:
            self.text = new_text
        self.states = ["neutral"] * len(self.text)
        self.cursor = 0
        self.start_time = None
        self.keystrokes = 0

    def process_key(self, key: str):
        if self.start_time is None and (key == "BACKSPACE" or (len(key) == 1 and key.isprintable())):
            self.start_time = time.time()

        if key == "BACKSPACE":
            self._backspace()
            return

        if len(key) != 1:
            return

        if self.cursor >= len(self.text):
            return

        expected = self.text[self.cursor]
        cur_state = self.states[self.cursor]

        if key.isprintable():
            self.keystrokes += 1

        ok = key.lower() == expected.lower()

        if ok:
            self.states[self.cursor] = "correct"
            self.cursor = min(self.cursor + 1, len(self.text))
        else:
            self.states[self.cursor] = "wrong"
            self.cursor = min(self.cursor + 1, len(self.text))

    def _backspace(self):
        if self.cursor < len(self.text) and self.states[self.cursor] == "wrong":
            self.states[self.cursor] = "neutral"
            return
        if self.cursor > 0:
            self.cursor -= 1
            self.states[self.cursor] = "neutral"

    def is_finished(self) -> bool:
        return self.cursor >= len(self.text)

    def get_stats(self) -> Dict[str, float]:
        elapsed = (time.time() - self.start_time) if self.start_time else 0.0
        correct = sum(1 for s in self.states if s == "correct")
        typed_chars = self.keystrokes

        MIN_SECONDS = 0.5
        if elapsed < MIN_SECONDS:
            gross_wpm = 0.0
            gross_cpm = 0.0
            net_wpm = 0.0
            net_cpm = 0.0
        else:
            minutes = max(elapsed / 60.0, 1e-6)
            gross_wpm = (typed_chars / 5.0) / minutes
            gross_cpm = typed_chars / minutes
            net_wpm = (correct / 5.0) / minutes
            net_cpm = correct / minutes

        accuracy = (correct / typed_chars * 100.0) if typed_chars > 0 else 100.0
        progress = correct / max(len(self.text), 1)
        return {
            "gross_wpm": gross_wpm,
            "gross_cpm": gross_cpm,
            "net_wpm": net_wpm,
            "net_cpm": net_cpm,
            "acc": accuracy,
            "elapsed": elapsed,
            "progress": progress,
            "correct": correct,
            "typed": typed_chars,
        }

# ---------- words loader & generator ----------
WORDS_FILE = pathlib.Path("words.json")

def load_words(path: pathlib.Path = WORDS_FILE) -> list[str]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            words = [w for w in data if isinstance(w, str) and w.strip() and w.isalpha()]
            if words:
                return words
        except Exception:
            pass
    return []

def generate_passage(words: list[str], n: int = 30) -> str:
    return " ".join(random.choice(words) for _ in range(n))

DEFAULT_WORDS = load_words()

# ---------- Textual UI ----------
class Passage(Static):
    def render(self) -> Panel:
        engine: TypingEngine = self.app.engine
        t = Text(justify="left")
        for i, ch in enumerate(engine.text):
            st = engine.states[i]
            if st == "neutral":
                style = "bright_black"
            elif st == "correct":
                style = "white bold"
            elif st == "wrong":
                style = "red bold"
            else:
                style = "white"

            if i == engine.cursor and not engine.is_finished():
                t.append(ch, style=f"{style} reverse")
            else:
                t.append(ch, style=style)

        return Panel(t, title="Текст (слова из словаря)", padding=(1, 2), border_style="blue")

class Stats(Static):
    def render(self) -> Panel:
        s = self.app.engine.get_stats()
        table = Table.grid(padding=(0,1))
        table.add_column(justify="left", ratio=2)
        table.add_column(justify="right", ratio=1)
        table.add_row("Gross WPM", f"{s['gross_wpm']:0.1f}")
        table.add_row("Net WPM", f"{s['net_wpm']:0.1f}")
        table.add_row("Gross CPM", f"{s['gross_cpm']:0.0f}")
        table.add_row("Net CPM", f"{s['net_cpm']:0.0f}")
        table.add_row("Accuracy", f"{s['acc']:0.1f}%")
        table.add_row("Time", f"{s['elapsed']:0.1f}s")

        bar_len = 24
        filled = int(s["progress"] * bar_len)
        bar = "[" + ("█" * filled) + (" " * (bar_len - filled)) + "]"
        prog = f"{bar} {int(s['progress']*100):d}%"

        layout = Table.grid(expand=True)
        layout.add_row(table)
        layout.add_row(Text(prog, style="bold cyan"))

        return Panel(layout, title="Статистика", padding=(1,1), border_style="magenta")

class History(Static):
    def render(self) -> Panel:
        attempts = list(reversed(self.app.attempts[-8:]))
        tbl = Table(show_header=True, header_style="bold magenta")
        tbl.add_column("Time", no_wrap=True)
        tbl.add_column("WPM", justify="right")
        tbl.add_column("Acc", justify="right")
        tbl.add_column("Dur", justify="right")
        if not attempts:
            tbl.add_row("-", "-", "-", "-")
        else:
            for a in attempts:
                tbl.add_row(a["time_str"], f"{a['wpm']:0.1f}", f"{a['acc']:0.1f}%", f"{a['dur']:0.1f}s")
        return Panel(tbl, title="Последние попытки", padding=(0,1), border_style="green")

class ControlBar(Static):
    def render(self) -> Panel:
        lines = Text()
        lines.append("Ctrl+R — перезапустить    r — перезапустить после завершения\n", style="dim")
        lines.append("Tab — переключить режим (не используется сейчас)    q — выйти", style="dim")
        lines.append(f"\nСлов в словаре: {len(self.app.words)}", style="bold yellow")
        return Panel(lines, title="Управление", padding=(1,1), border_style="bright_blue")

class TypingApp(App):
    CSS_PATH = None
    BINDINGS = [ ("ctrl+r", "reset", "Restart") ]

    engine: TypingEngine
    attempts: List[Dict] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal():
            with Vertical():
                yield Passage(id="passage")
                yield ControlBar(id="controls")
            with Vertical():
                yield Stats(id="stats")
                yield History(id="history")
        yield Footer()

    def on_mount(self) -> None:
        self.words = DEFAULT_WORDS
        self.current_passage = generate_passage(self.words, 30)
        self.engine = TypingEngine(self.current_passage)
        self.set_interval(1/20, self.refresh_widgets)

    def new_passage_and_reset(self, n: int = 30) -> None:
        """Generate a new random passage and reset the typing engine to it."""
        self.current_passage = generate_passage(self.words, n)
        self.engine.reset(self.current_passage)
        self.refresh_widgets()

    def refresh_widgets(self) -> None:
        self.query_one(Passage).refresh()
        self.query_one(Stats).refresh()
        self.query_one(History).refresh()
        self.query_one(ControlBar).refresh()

    def action_reset(self) -> None:
        self.new_passage_and_reset()
        self.refresh_widgets()

    def record_attempt(self) -> None:
        stats = self.engine.get_stats()
        if stats["elapsed"] > 0:
            self.attempts.append({
                "time_str": time.strftime("%H:%M:%S %d-%m"),
                "wpm": stats["net_wpm"],
                "acc": stats["acc"],
                "dur": stats["elapsed"],
            })

    def on_key(self, event) -> None:
        key = event.key
        if key == "q":
            self.exit()
            return

        if key == "tab":
            self.refresh_widgets()
            return

        if key == "r" and self.engine.is_finished():
            self.new_passage_and_reset()
            return

        if key in ("backspace", "delete"):
            self.engine.process_key("BACKSPACE")
            self.refresh_widgets()
            return

        if key in ("space", " "):
            self.engine.process_key(" ")
            if self.engine.is_finished():
                self.record_attempt()
            self.refresh_widgets()
            return

        if len(key) == 1:
            self.engine.process_key(key)
            if self.engine.is_finished():
                self.record_attempt()
            self.refresh_widgets()
            return

        return

if __name__ == "__main__":
    app = TypingApp()
    app.run()
