"""Themes, layout and settings for Free Key Visualizer (pure, testable)."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

CONFIG_PATH = Path.home() / ".free-key-visualizer.json"
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# key id -> label shown on screen
KEYS: dict[str, str] = {
    "w": "W", "a": "A", "s": "S", "d": "D",
    "space": "SPACE", "shift": "SHIFT", "ctrl": "CTRL",
    "mouse_left": "LMB", "mouse_right": "RMB", "mouse_middle": "MMB",
    "scroll_up": "▲", "scroll_down": "▼",
}

# (key id, column, row, width in units) — classic streamer layout
LAYOUT: list[tuple[str, float, int, float]] = [
    ("w", 1, 0, 1),
    ("a", 0, 1, 1), ("s", 1, 1, 1), ("d", 2, 1, 1),
    ("shift", 0, 2, 1.5), ("ctrl", 1.5, 2, 1.5),
    ("space", 0, 3, 3),
    ("mouse_left", 3.4, 0, 1), ("mouse_right", 4.5, 0, 1),
    ("mouse_middle", 3.4, 1, 1), ("scroll_up", 4.5, 1, 0.45),
    ("scroll_down", 5.0, 1, 0.45),
    ("mouse_left", 3.4, 2, 2.1),  # placeholder removed below
]
LAYOUT = LAYOUT[:-1]

THEMES: dict[str, dict[str, str]] = {
    "Neon": {
        "background": "#0a0a14", "key": "#16162a", "key_border": "#00e5ff",
        "active": "#00e5ff", "text": "#e6fbff", "active_text": "#04121a",
    },
    "Minimal": {
        "background": "#101010", "key": "#1e1e1e", "key_border": "#3a3a3a",
        "active": "#f5f5f5", "text": "#d9d9d9", "active_text": "#111111",
    },
    "Retro": {
        "background": "#241a12", "key": "#e8dcc3", "key_border": "#8a6d3b",
        "active": "#e32636", "text": "#3a2a18", "active_text": "#fff8ea",
    },
    "Streamer Pink": {
        "background": "#1a0a16", "key": "#2b1024", "key_border": "#ff4fd8",
        "active": "#ff4fd8", "text": "#ffe6f7", "active_text": "#2a061f",
    },
}


@dataclass
class Settings:
    theme: str = "Neon"
    custom_colors: dict[str, str] = field(default_factory=dict)
    opacity: float = 0.92
    scale: float = 1.0
    show_mouse: bool = True
    always_on_top: bool = True

    def colors(self) -> dict[str, str]:
        base = dict(THEMES.get(self.theme, THEMES["Neon"]))
        for name, value in self.custom_colors.items():
            if name in base and _HEX.match(str(value)):
                base[name] = value
        return base

    def validated(self) -> "Settings":
        if self.theme not in THEMES:
            self.theme = "Neon"
        self.opacity = min(1.0, max(0.2, float(self.opacity)))
        self.scale = min(2.0, max(0.5, float(self.scale)))
        self.custom_colors = {
            k: v for k, v in self.custom_colors.items()
            if k in THEMES["Neon"] and _HEX.match(str(v))
        }
        return self

    def save(self, path: Path = CONFIG_PATH) -> None:
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "Settings":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__}).validated()
        except Exception:
            return cls()


def key_rects(scale: float = 1.0, unit: int = 56, gap: int = 6,
              show_mouse: bool = True) -> dict[str, tuple[float, float, float, float]]:
    """Return {key_id: (x1, y1, x2, y2)} for the overlay canvas."""
    rects: dict[str, tuple[float, float, float, float]] = {}
    for key_id, col, row, width in LAYOUT:
        if not show_mouse and key_id.startswith(("mouse", "scroll")):
            continue
        x1 = gap + col * (unit + gap)
        y1 = gap + row * (unit + gap)
        x2 = x1 + width * unit + (width - 1) * gap
        rects[key_id] = (x1 * scale, y1 * scale, x2 * scale, (y1 + unit) * scale)
    return rects


def canvas_size(scale: float = 1.0, show_mouse: bool = True) -> tuple[int, int]:
    rects = key_rects(scale=scale, show_mouse=show_mouse)
    return (int(max(r[2] for r in rects.values()) + 6 * scale),
            int(max(r[3] for r in rects.values()) + 6 * scale))


def normalize_key(name: str) -> str | None:
    """Map pynput/tkinter key names to our key ids."""
    n = name.lower().replace("key.", "")
    aliases = {
        "w": "w", "a": "a", "s": "s", "d": "d",
        "space": "space", " ": "space",
        "shift": "shift", "shift_l": "shift", "shift_r": "shift",
        "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
        "control_l": "ctrl", "control_r": "ctrl",
    }
    return aliases.get(n)
