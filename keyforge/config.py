"""Themes, profiles, settings, share codes and Free/Pro gating."""
from __future__ import annotations

import base64
import json
import os
import time
import zlib
from dataclasses import asdict, dataclass, field

APP_NAME = "KeyForge"
CONFIG_PATH = os.path.expanduser("~/.keyforge.json")
# Pre-rename settings file (Free Key Visualizer). load()
# falls back to it once, so settings/profiles/licence survive the rename;
# save() always writes the new path.
LEGACY_CONFIG_PATH = os.path.expanduser("~/.free-key-visualizer.json")

# --- Polar store (KeyForge Pro licence) ----------------------------------
# Pro costs EUR 4.95, one-time, sold through Polar under the "yxvssef"
# organization (storefront https://polar.sh/yxvssef); direct checkout
# link below.
# There is no free trial: Pro is paid only.
PRO_PRICE_EUR = "4.95"
PRO_PRICE_LABEL = "€4.95 once"
POLAR_ORGANIZATION_SLUG = "yxvssef"
POLAR_CHECKOUT_URL = "https://buy.polar.sh/polar_cl_ggEeELrajDnb9587FBjAtKMaNoPMG0UVMlKxo4ZGw9s"
# Public identifier of the Polar "yxvssef" organization (not a secret):
# the app sends it with the customer's own licence key to Polar's public
# customer-portal endpoints; no access token ships in the app.
POLAR_ORGANIZATION_ID = "14ce795c-5f39-45db-9536-12732840feaa"
# Pro keeps working this long after the last successful online check.
LICENSE_OFFLINE_GRACE_SECONDS = 14 * 86400

# name: (bg, key_bg, key_fg, accent, modifier_bg, border, pro_only)
THEMES = {
    "Neon":         ("#0b1020", "#161d33", "#e8f6ff", "#22d3ee", "#7c3aed", "#22d3ee", False),
    "Minimal Dark": ("#111111", "#1f1f1f", "#f5f5f5", "#ffffff", "#333333", "#444444", False),
    "Minimal Light":("#f4f4f5", "#ffffff", "#18181b", "#18181b", "#e4e4e7", "#d4d4d8", False),
    "Streamer Pink":("#1a0b16", "#2b1230", "#ffe4f1", "#ff4da6", "#ff4da6", "#ff8fc7", False),
    "Retro":        ("#201408", "#3a2410", "#ffe9c4", "#ffb020", "#b45309", "#ffb020", False),
    "Ocean":        ("#04121f", "#0a2740", "#dff4ff", "#38bdf8", "#0369a1", "#38bdf8", False),
    "Cyberpunk":    ("#0d0221", "#1e0a3c", "#f9f002", "#f9f002", "#ff2a6d", "#05d9e8", True),
    "Sunset":       ("#1f0a12", "#3b1226", "#ffe8d6", "#ff7b54", "#c9184a", "#ffb26b", True),
    "Matrix":       ("#020a02", "#062106", "#b6ffb6", "#22ff66", "#14532d", "#22ff66", True),
    "Royal Gold":   ("#14100a", "#26200f", "#fff3d6", "#f5c542", "#92600a", "#f5c542", True),
    "Ice":          ("#eaf6ff", "#ffffff", "#0c4a6e", "#0284c7", "#bae6fd", "#7dd3fc", True),
    "Mono":         ("#000000", "#0a0a0a", "#ffffff", "#ffffff", "#262626", "#525252", True),
    # Realistic keycaps (free taste, then Pro materials/textures)
    "Realistic Black": ("#0a0a0c", "#232326", "#f5f5f7", "#ffffff", "#17171a", "#3a3a40", False),
    "Solid White":     ("#bcd6f5", "#ffffff", "#111111", "#111111", "#ffffff", "#111111", False),
    "Glass Frost":     ("#0b2a6b", "#dbeafe", "#0f172a", "#93c5fd", "#bfdbfe", "#e0f2fe", True),
    "Isometric":       ("#111827", "#f8fafc", "#111827", "#facc15", "#1f2937", "#0b1220", True),
    "Vintage Cream":   ("#2b2118", "#efe3c8", "#4a3825", "#b7791f", "#e2d0aa", "#8a6d3b", True),
    "Old Typewriter":  ("#191410", "#f3ead8", "#2b2118", "#8c2f2f", "#2e2a26", "#111111", True),
    "1984 Beige":      ("#3f3a33", "#d8cfb8", "#3b332a", "#a33b2e", "#c9b995", "#8d7f63", True),
    "Carbon Fiber":    ("#050505", "#171717", "#f5f5f5", "#22d3ee", "#262626", "#404040", True),
    "Brushed Steel":   ("#111827", "#9ca3af", "#111827", "#e5e7eb", "#6b7280", "#d1d5db", True),
    "Walnut Wood":     ("#1c1008", "#7c4a21", "#fff7ed", "#f59e0b", "#5b3413", "#3f240d", True),
    "White Marble":    ("#e5e7eb", "#f9fafb", "#374151", "#9ca3af", "#e5e7eb", "#9ca3af", True),
    "Leather Brown":   ("#1f130c", "#6b3f22", "#ffedd5", "#d97706", "#4a2c17", "#2f1c0e", True),
    "PBT Pastel":      ("#fdf2f8", "#fbcfe8", "#831843", "#38bdf8", "#bae6fd", "#f9a8d4", True),
    "SA Sculpted":     ("#0f172a", "#334155", "#f8fafc", "#f97316", "#1e293b", "#64748b", True),
}
FREE_THEMES = [n for n, t in THEMES.items() if not t[6]]

# Procedural keycap material per theme (drawn in code, no image assets).
THEME_MATERIALS = {
    "Neon": "flat", "Minimal Dark": "solid", "Minimal Light": "solid",
    "Streamer Pink": "flat", "Retro": "vintage", "Ocean": "glass",
    "Cyberpunk": "isometric", "Sunset": "solid", "Matrix": "carbon",
    "Royal Gold": "metal", "Ice": "glass", "Mono": "solid",
    "Realistic Black": "realistic", "Solid White": "solid",
    "Glass Frost": "glass", "Isometric": "isometric",
    "Vintage Cream": "vintage", "Old Typewriter": "typewriter",
    "1984 Beige": "vintage", "Carbon Fiber": "carbon",
    "Brushed Steel": "metal", "Walnut Wood": "wood",
    "White Marble": "marble", "Leather Brown": "leather",
    "PBT Pastel": "pastel", "SA Sculpted": "realistic",
}
MATERIALS = sorted(set(THEME_MATERIALS.values()))
# Finish override on top of any theme's colours (like Keyviz's
# default / solid / isometric switch, but with more finishes).
KEYCAP_STYLES = ["Auto", "Flat", "Solid", "Glass", "Isometric", "Realistic"]
FREE_KEYCAP_STYLES = ["Auto", "Flat", "Solid"]

LAYOUTS = ["Pill trail", "WASD cluster", "Keyboard + mouse"]
FREE_LAYOUTS = LAYOUTS[:2]
ANIMATIONS = ["Pop", "Slide", "Fade", "Bounce", "None"]

# Free stays genuinely useful (that is the funnel); Pro sells depth for
# streamers, never basic visibility.
PRO_FEATURES = {
    "all_themes", "custom_theme", "keycap_styles", "keyboard_layout", "cursor_ripple",
    "unlimited_captions", "unlimited_profiles", "auto_profile_switch",
    "obs_browser_source", "heatmap", "apm_graph",
}
FREE_LIMITS = {"captions": 10, "profiles": 2}


@dataclass
class Profile:
    name: str = "Default"
    theme: str = "Neon"
    layout: str = "Pill trail"
    animation: str = "Pop"
    keycap_style: str = "Auto"
    match: str = ""          # foreground-window substring for auto-switch (Pro)


@dataclass
class Settings:
    theme: str = "Neon"
    layout: str = "Pill trail"
    animation: str = "Pop"
    keycap_style: str = "Auto"   # Auto = the theme's own material
    opacity: float = 0.92
    scale: float = 1.0
    linger: float = 1.6
    max_pills: int = 6
    position: str = "bottom-center"
    filter_mode: str = "all"
    blacklist: list = field(default_factory=list)
    privacy: bool = False
    show_mouse: bool = True
    show_apm: bool = True
    chroma: bool = False               # green-screen background for OBS
    captions: dict = field(default_factory=lambda: {
        "CTRL+C": "Copy", "CTRL+V": "Paste", "CTRL+S": "Save",
        "CTRL+Z": "Undo", "ALT+TAB": "Switch window"})
    profiles: list = field(default_factory=lambda: [asdict(Profile())])
    active_profile: int = 0
    custom_theme: dict = field(default_factory=dict)
    # Polar licence state. A key on its own never unlocks Pro: Polar must
    # have activated this device and validated it (see license.py).
    # There is no free trial/preview: Pro is paid only. (Old configs may
    # still carry a legacy "pro_until" field; load() ignores it.)
    license_key: str = ""
    license_activation_id: str = ""
    license_last_validated: float = 0.0
    license_blocked: bool = False      # Polar said revoked/disabled/expired

    @property
    def is_licensed(self) -> bool:
        if not POLAR_ORGANIZATION_ID.strip():
            return False               # store not configured: no fake Pro
        if self.license_blocked or not self.license_key \
                or not self.license_activation_id:
            return False
        age = time.time() - self.license_last_validated
        return -3600 <= age <= LICENSE_OFFLINE_GRACE_SECONDS

    @property
    def is_pro(self) -> bool:
        return self.is_licensed

    def can(self, feature: str) -> bool:
        return feature not in PRO_FEATURES or self.is_pro

    def theme_colors(self) -> tuple:
        if self.theme == "Custom" and self.custom_theme:
            c = self.custom_theme
            return (c.get("bg", "#0b1020"), c.get("key_bg", "#161d33"),
                    c.get("key_fg", "#ffffff"), c.get("accent", "#22d3ee"),
                    c.get("modifier_bg", "#7c3aed"), c.get("border", "#22d3ee"), True)
        return THEMES.get(self.theme, THEMES["Neon"])

    def keycap_material(self) -> str:
        """Resolved material: style override wins, else the theme's own."""
        if self.keycap_style and self.keycap_style != "Auto":
            return self.keycap_style.lower()
        return THEME_MATERIALS.get(self.theme, "flat")

    def apply_profile(self, idx: int) -> None:
        if 0 <= idx < len(self.profiles):
            p = self.profiles[idx]
            self.active_profile = idx
            self.theme, self.layout, self.animation = p["theme"], p["layout"], p["animation"]
            self.keycap_style = p.get("keycap_style", "Auto")

    def profile_for_window(self, title: str) -> int | None:
        """Pro auto-switch: first profile whose match appears in the title."""
        if not self.can("auto_profile_switch") or not title:
            return None
        low = title.lower()
        for i, p in enumerate(self.profiles):
            if p.get("match") and p["match"].lower() in low:
                return i
        return None


def export_code(s: Settings) -> str:
    data = {k: getattr(s, k) for k in
            ("theme", "layout", "animation", "keycap_style", "opacity", "scale",
             "linger", "max_pills", "position", "filter_mode", "show_mouse",
             "show_apm")}
    raw = zlib.compress(json.dumps(data).encode(), 9)
    return "KF1." + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def import_code(code: str, s: Settings) -> bool:
    try:
        prefix, body = code.strip().split(".", 1)
        if prefix not in ("KF1", "KV1"):   # KV1 = pre-rename share codes
            return False
        raw = zlib.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        for k, v in json.loads(raw).items():
            if hasattr(s, k):
                setattr(s, k, v)
        return (s.theme in THEMES and s.layout in LAYOUTS
                and s.keycap_style in KEYCAP_STYLES)
    except Exception:
        return False


def load(path: str | None = None) -> Settings:
    # One-time migration: no KeyForge config yet, but a pre-rename one
    # exists -> read that (settings, profiles and licence carry over).
    if path is None:
        path = CONFIG_PATH
        if not os.path.exists(path) and os.path.exists(LEGACY_CONFIG_PATH):
            path = LEGACY_CONFIG_PATH
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        known = set(Settings.__dataclass_fields__)
        return Settings(**{k: v for k, v in data.items() if k in known})
    except Exception:
        return Settings()


def save(s: Settings, path: str | None = None) -> None:
    with open(path or CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump(asdict(s), fh, indent=1)
