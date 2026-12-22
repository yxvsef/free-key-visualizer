"""Pure input-processing engine: filters, captions, APM, stats, combos.

No GUI imports here, so every rule is unit-testable and the overlay stays
light: events are processed in O(1) and nothing redraws while idle.
"""
from __future__ import annotations

import time
from collections import Counter, deque
from dataclasses import dataclass, field

MODIFIERS = {"CTRL", "ALT", "SHIFT", "WIN", "CMD", "META"}
MOUSE_KEYS = {"LMB", "RMB", "MMB", "MB4", "MB5", "SCROLL ↑", "SCROLL ↓"}

_ALIASES = {
    "CONTROL": "CTRL", "CTRL_L": "CTRL", "CTRL_R": "CTRL",
    "ALT_L": "ALT", "ALT_R": "ALT", "ALT_GR": "ALT",
    "SHIFT_L": "SHIFT", "SHIFT_R": "SHIFT",
    "SUPER": "WIN", "META_L": "WIN", "META_R": "WIN", "CMD_L": "CMD",
    "ESCAPE": "ESC", "RETURN": "ENTER", "SPACEBAR": "SPACE",
    "BACKSPACE": "⌫", "DELETE": "DEL", "TAB": "TAB",
    "CAPS_LOCK": "CAPS", "PAGE_UP": "PGUP", "PAGE_DOWN": "PGDN",
    "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
}


def normalize(name: str) -> str:
    """Canonical key name: 'ctrl_l' -> 'CTRL', 'a' -> 'A', 'f5' -> 'F5'."""
    n = str(name).strip().upper().replace("KEY.", "").replace(" ", "_")
    if n in _ALIASES:
        return _ALIASES[n]
    return n.replace("_", " ")


@dataclass
class Pill:
    label: str
    caption: str = ""
    born: float = 0.0
    is_mouse: bool = False
    is_modifier: bool = False


@dataclass
class Engine:
    filter_mode: str = "all"            # all | hotkeys | custom
    blacklist: set = field(default_factory=set)
    privacy: bool = False               # letters/digits shown as •
    captions: dict = field(default_factory=dict)   # "CTRL+S" -> "Save"
    max_pills: int = 6
    linger: float = 1.6                 # seconds a pill stays
    history: deque = field(default_factory=lambda: deque(maxlen=12))
    held: set = field(default_factory=set)
    counts: Counter = field(default_factory=Counter)
    total: int = 0
    _stamps: deque = field(default_factory=deque)  # for APM

    # -- filtering ---------------------------------------------------------
    def _visible(self, key: str, combo: bool) -> bool:
        if key in self.blacklist:
            return False
        if self.filter_mode == "hotkeys":
            return combo or key in MODIFIERS or key in MOUSE_KEYS or len(key) > 1
        return True

    def _label(self, key: str) -> str:
        if self.privacy and len(key) == 1 and key.isalnum():
            return "•"
        return key

    # -- events ------------------------------------------------------------
    def press(self, raw: str, now: float | None = None) -> Pill | None:
        now = time.time() if now is None else now
        key = normalize(raw)
        if key in MODIFIERS:
            self.held.add(key)
        combo_keys = sorted(self.held - {key}) + [key] if self.held - {key} else [key]
        combo = len(combo_keys) > 1
        self.total += 1
        self.counts[key] += 1
        self._stamps.append(now)
        self._prune(now)
        if not self._visible(key, combo):
            return None
        combo_name = "+".join(combo_keys)
        caption = self.captions.get(combo_name, "")
        label = "+".join(self._label(k) for k in combo_keys) if combo else self._label(key)
        pill = Pill(label=label, caption=caption, born=now,
                    is_mouse=key in MOUSE_KEYS, is_modifier=key in MODIFIERS)
        self.history.append(pill)
        return pill

    def release(self, raw: str) -> None:
        self.held.discard(normalize(raw))

    def _prune(self, now: float) -> None:
        while self._stamps and now - self._stamps[0] > 60:
            self._stamps.popleft()

    # -- derived -----------------------------------------------------------
    def apm(self, now: float | None = None) -> int:
        now = time.time() if now is None else now
        self._prune(now)
        return len(self._stamps)

    def active_pills(self, now: float | None = None) -> list[Pill]:
        now = time.time() if now is None else now
        live = [p for p in self.history if now - p.born <= self.linger]
        return live[-self.max_pills:]

    def top_keys(self, n: int = 8) -> list[tuple[str, int]]:
        return self.counts.most_common(n)

    def heat(self) -> dict[str, float]:
        """0..1 intensity per key for the heatmap."""
        if not self.counts:
            return {}
        peak = max(self.counts.values())
        return {k: v / peak for k, v in self.counts.items()}

    def state(self, now: float | None = None) -> dict:
        """JSON-serialisable snapshot for the OBS browser source."""
        return {
            "pills": [{"label": p.label, "caption": p.caption,
                       "mouse": p.is_mouse, "modifier": p.is_modifier,
                       "age": round((now or time.time()) - p.born, 3)}
                      for p in self.active_pills(now)],
            "held": sorted(self.held),
            "apm": self.apm(now),
            "total": self.total,
        }
