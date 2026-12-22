"""KeyForge — keystroke & mouse overlay for streamers and gamers.

Themes, animations, mouse viz, filters, captions, profiles, APM, stats,
OBS chroma + Browser Source, share codes. Zero mandatory dependencies:
global capture uses pynput when installed; otherwise keys register while
the panel has focus and Demo mode shows everything. Idle = no redraws,
so RAM/CPU stay tiny next to your game.
"""
from __future__ import annotations

import math
import queue
import random
import sys
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

from . import config as cfg
from . import __version__
from . import license as lic
from . import updates as upd
from .engine import Engine, normalize
from .obs import ObsServer

BG, PANEL, CARD, TEXT, MUTED, ACCENT, GOLD = (
    "#0b1020", "#111830", "#182242", "#eef4ff", "#93a4c7", "#22d3ee", "#f5c542")
KEY_ROWS = ["1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]
WASD = [("W", 1, 0), ("A", 0, 1), ("S", 1, 1), ("D", 2, 1),
        ("SHIFT", 0, 2), ("SPACE", 1, 2), ("CTRL", 2, 2)]
DEMO = ["W", "A", "SPACE", "CTRL+S", "LMB", "Q", "E", "SHIFT", "RMB", "F"]


def mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def rounded(cv, x, y, w, h, r, **kw):
    pts = [x + r, y, x + w - r, y, x + w, y, x + w, y + r, x + w, y + h - r,
           x + w, y + h, x + w - r, y + h, x + r, y + h, x, y + h,
           x, y + h - r, x, y + r, x, y]
    return cv.create_polygon(pts, smooth=True, **kw)

MODIFIERS = {"CTRL", "SHIFT", "ALT", "SPACE", "ENTER", "TAB", "ESC", "WIN",
             "CMD", "OPTION", "BACKSPACE", "CAPS"}
SYMBOLS = {"CTRL": "⌃", "SHIFT": "⇧", "ALT": "⌥", "ENTER": "⏎",
           "TAB": "⇥", "ESC": "⎋", "SPACE": "␣", "BACKSPACE": "⌫",
           "WIN": "⊞", "CMD": "⌘", "OPTION": "⌥", "CAPS": "⇪"}
SERIF = {"vintage", "typewriter"}


def _lum(color: str) -> float:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def contrast_fg(fill: str, preferred: str) -> str:
    """Keep legends readable on modifier/accent caps of any colour."""
    if abs(_lum(fill) - _lum(preferred)) > 0.35:
        return preferred
    return "#111111" if _lum(fill) > 0.55 else "#ffffff"


def _texture(cv, x, y, w, h, material, fill, seed):
    """Procedural surface detail, deterministic so it never flickers."""
    if w < 44 or h < 30:
        return
    rng = random.Random(seed)
    dark, light = mix(fill, "#000000", 0.35), mix(fill, "#ffffff", 0.35)
    ix, iy, iw, ih = x + 6, y + 6, w - 12, h - 12
    if material == "carbon":
        step = 7
        for d in range(-int(ih), int(iw), step):
            cv.create_line(ix + max(d, 0), iy + max(-d, 0),
                           ix + min(d + ih, iw), iy + min(ih, iw - d),
                           fill=dark if (d // step) % 2 else light, width=2)
            cv.create_line(ix + max(d, 0), iy + ih - max(-d, 0),
                           ix + min(d + ih, iw), iy + ih - min(ih, iw - d),
                           fill=light if (d // step) % 2 else dark, width=1)
    elif material == "metal":
        for j in range(0, int(ih), 3):
            cv.create_line(ix, iy + j, ix + iw, iy + j,
                           fill=light if j % 6 else dark)
    elif material == "wood":
        for j in range(4):
            yy = iy + ih * (0.18 + 0.2 * j)
            pts = []
            for k in range(9):
                pts += [ix + iw * k / 8,
                        yy + math.sin(k * 1.3 + j * 2.1 + seed % 5) * 2.2]
            cv.create_line(pts, smooth=True, fill=dark, width=1)
    elif material == "marble":
        for _ in range(3):
            px, py, pts = ix + rng.random() * iw * 0.5, iy, []
            for _ in range(5):
                pts += [px, py]
                px += iw * rng.uniform(0.08, 0.22)
                py += ih * rng.uniform(0.12, 0.3)
            cv.create_line(pts, smooth=True, fill=mix(fill, "#6b7280", 0.55))
    elif material in ("vintage", "leather", "typewriter"):
        for _ in range(26):
            px, py = ix + rng.random() * iw, iy + rng.random() * ih
            cv.create_oval(px, py, px + 1.6, py + 1.6,
                           fill=dark if rng.random() < 0.7 else light, outline="")
        if material == "leather":
            rounded(cv, x + 5, y + 5, w - 10, h - 10, 10, fill="",
                    outline=mix(fill, "#ffffff", 0.45), width=1, dash=(4, 3))


def draw_keycap(cv, x, y, w, h, label, fill, fg, border, accent,
                material="flat", fade=0.0, bg="#000000", font_size=16,
                lit=False):
    """One keycap: body, depth, dish, texture and legend, all procedural."""
    if fade:
        fill, fg, border, accent = (mix(c, bg, fade)
                                    for c in (fill, fg, border, accent))
    fg = contrast_fg(fill, fg)
    seed = sum((i + 1) * ord(c) for i, c in enumerate(label)) + int(w)
    depth = {"isometric": 9, "realistic": 7, "vintage": 6, "typewriter": 6,
             "pastel": 6, "solid": 5, "glass": 4}.get(material, 3)
    r = max(6, min(16, h * 0.24))
    if material == "typewriter" and w < h * 2.3:
        cv.create_oval(x + 2, y + depth, x + w - 2, y + h,
                       fill=mix(fill, "#000000", 0.55), outline="")
        cv.create_oval(x, y, x + w, y + h - depth + 2,
                       fill=mix(fill, "#000000", 0.75), outline=border, width=2)
        cv.create_oval(x + 6, y + 5, x + w - 6, y + h - depth - 3,
                       fill=fill, outline=mix(fill, "#000000", 0.3))
        _texture(cv, x + 8, y + 6, w - 16, h - depth - 10, material, fill, seed)
        _legend(cv, x, y, w, h - depth, label, fg, material, font_size)
        return
    if material == "isometric":
        tw, th = w - depth, h - depth
        cv.create_polygon(x + tw, y + r, x + w, y + r + depth, x + w, y + h - r,
                          x + tw, y + th - r, fill=mix(fill, "#000000", 0.38),
                          outline="")
        cv.create_polygon(x + r, y + th, x + tw - r, y + th, x + w - r, y + h,
                          x + r + depth, y + h,
                          fill=mix(fill, "#000000", 0.55), outline="")
        x, y, w, h = x, y, tw, th
    else:
        base = border if material == "solid" else mix(fill, "#000000", 0.5)
        rounded(cv, x, y + depth, w, h - depth, r, fill=base, outline="")
        h -= depth
    body = mix(fill, bg, 0.35) if material == "glass" else fill
    rounded(cv, x, y, w, h, r, fill=body,
            outline=accent if lit else border, width=3 if lit else 2)
    if material != "flat":
        # Sculpted dish: lighter top, inset face, soft inner edge.
        rounded(cv, x + 3, y + 3, w - 6, h * 0.5, r - 2,
                fill=mix(body, "#ffffff", 0.16), outline="")
        dish = mix(body, "#ffffff" if _lum(body) < 0.6 else "#000000", 0.07)
        rounded(cv, x + w * 0.07, y + h * 0.1, w * 0.86, h * 0.76, r - 3,
                fill=dish, outline=mix(border, body, 0.45), width=1)
        _texture(cv, x, y, w, h, material, body, seed)
        if material == "glass":
            cv.create_polygon(x + w * 0.12, y + h - 4, x + w * 0.45, y + 4,
                              x + w * 0.68, y + 4, x + w * 0.35, y + h - 4,
                              fill=mix(body, "#ffffff", 0.28), outline="")
            rounded(cv, x + 2, y + 2, w - 4, h - 4, r - 1, fill="",
                    outline=mix(border, "#ffffff", 0.5), width=1)
    _legend(cv, x, y, w, h, label, fg, material, font_size)


def _legend(cv, x, y, w, h, label, fg, material, font_size):
    family = "Georgia" if material in SERIF else "Segoe UI"
    fancy = material not in ("flat",)
    if fancy and label in MODIFIERS and w >= 52:
        cv.create_text(x + 9, y + h - 8, anchor="sw",
                       text=label.lower(), fill=fg,
                       font=(family, max(9, int(font_size * 0.62)), "bold"))
        if label in SYMBOLS:
            cv.create_text(x + w - 9, y + 7, anchor="ne", text=SYMBOLS[label],
                           fill=fg, font=(family, max(10, int(font_size * 0.8))))
    elif material == "pastel" and len(label) == 1 and w >= 44:
        cv.create_text(x + 9, y + 7, anchor="nw", text=label, fill=fg,
                       font=(family, int(font_size * 0.85), "bold"))
    else:
        size = font_size if len(label) <= 2 else max(10, int(font_size * 0.72))
        cv.create_text(x + w / 2, y + h / 2, text=label, fill=fg,
                       font=(family, int(size), "bold"))


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.s = cfg.load()
        self.engine = Engine(filter_mode=self.s.filter_mode,
                             blacklist=set(self.s.blacklist),
                             privacy=self.s.privacy, captions=dict(self.s.captions),
                             max_pills=self.s.max_pills, linger=self.s.linger)
        self.overlay = None
        self.ripple = None
        self.obs = ObsServer(self._obs_state)
        self.demo_i = 0
        root.title(f"KeyForge v{__version__}")
        root.geometry("1100x720")
        root.configure(bg=BG)
        self._build()
        self._revalidate_license()
        self._start_capture()
        self._tick()
        root.protocol("WM_DELETE_WINDOW", self._close)

    # ------------------------------------------------------------------ UI
    def _build(self):
        side = tk.Frame(self.root, bg=PANEL, width=190)
        side.pack(side="left", fill="y")
        tk.Label(side, text="⌨ KEY\nFORGE", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 17, "bold"), justify="left").pack(
                     anchor="w", padx=16, pady=(18, 2))
        self.tier_lbl = tk.Label(side, bg=PANEL, font=("Segoe UI", 10, "bold"))
        self.tier_lbl.pack(anchor="w", padx=16, pady=(0, 14))
        self.pages, self.nav = {}, {}
        for name in ("Overlay", "Themes", "Filters", "Profiles", "OBS", "Stats", "Pro", "About"):
            b = tk.Button(side, text=name, anchor="w", relief="flat", bg=PANEL, highlightthickness=0, bd=0,
                          fg=MUTED, font=("Segoe UI", 12, "bold"), padx=16, pady=9,
                          activebackground=CARD, activeforeground=TEXT,
                          command=lambda n=name: self.show(n))
            b.pack(fill="x")
            self.nav[name] = b
            self.pages[name] = tk.Frame(self.root, bg=BG)
        tk.Label(side, text="F8 overlay · F9 profile", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="bottom", padx=16, pady=14)
        self._page_overlay(); self._page_themes(); self._page_filters()
        self._page_profiles(); self._page_obs(); self._page_stats(); self._page_pro()
        self._page_about()
        self.show("Overlay")
        self._refresh_tier()

    def show(self, name):
        for n, f in self.pages.items():
            f.pack_forget()
            self.nav[n].configure(bg=PANEL, fg=MUTED)
        self.pages[name].pack(side="right", fill="both", expand=True)
        self.nav[name].configure(bg=CARD, fg=ACCENT)
        if name == "Stats":
            self._draw_stats()

    def _h(self, parent, text, sub=""):
        tk.Label(parent, text=text, bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=22, pady=(18, 0))
        if sub:
            tk.Label(parent, text=sub, bg=BG, fg=MUTED,
                     font=("Segoe UI", 10)).pack(anchor="w", padx=22, pady=(2, 10))

    def _btn(self, parent, text, cmd, accent=False):
        return tk.Button(parent, text=text, command=cmd, relief="flat", highlightthickness=0, bd=0,
                         bg=ACCENT if accent else CARD,
                         fg="#06202b" if accent else TEXT,
                         font=("Segoe UI", 11, "bold"), padx=14, pady=7,
                         activebackground="#67e8f9" if accent else "#22305e")

    def _check(self, parent, text, var, cmd=None):
        return tk.Checkbutton(parent, text=text, variable=var, bg=BG, fg=TEXT,
                              selectcolor=CARD, activebackground=BG, highlightthickness=0, bd=0,
                              font=("Segoe UI", 11), command=cmd)

    # ------------------------------------------------------------- Overlay
    def _page_overlay(self):
        p = self.pages["Overlay"]
        self._h(p, "Overlay", "Live preview — press keys, or hit Demo. "
                "Global capture needs pynput (optional).")
        self.preview = tk.Canvas(p, height=240, bg="#070b18", highlightthickness=0)
        self.preview.pack(fill="x", padx=22)
        row = tk.Frame(p, bg=BG); row.pack(fill="x", padx=22, pady=12)
        self._btn(row, "▶ Demo", self._demo, accent=True).pack(side="left", padx=(0, 8))
        self.overlay_btn = self._btn(row, "Show overlay window", self._toggle_overlay)
        self.overlay_btn.pack(side="left", padx=(0, 8))
        self._btn(row, "Copy share code", self._copy_code).pack(side="left", padx=(0, 8))
        self.code_entry = tk.Entry(row, width=26, bg=CARD, fg=TEXT, relief="flat")
        self.code_entry.pack(side="left", ipady=6)
        self._btn(row, "Import", self._import_code).pack(side="left", padx=8)

        grid = tk.Frame(p, bg=BG); grid.pack(fill="x", padx=22)
        self.vars = {}
        sliders = [("Opacity", "opacity", 0.3, 1.0), ("Scale", "scale", 0.6, 1.8),
                   ("Linger (s)", "linger", 0.4, 4.0), ("Max pills", "max_pills", 2, 10)]
        for i, (label, key, lo, hi) in enumerate(sliders):
            tk.Label(grid, text=label, bg=BG, fg=MUTED).grid(
                row=i // 2, column=(i % 2) * 2, sticky="w", pady=4)
            v = tk.DoubleVar(value=getattr(self.s, key))
            self.vars[key] = v
            tk.Scale(grid, from_=lo, to=hi, resolution=0.05, orient="horizontal",
                     variable=v, bg=BG, fg=TEXT, troughcolor=CARD, length=210,
                     highlightthickness=0, command=lambda _=None: self._apply()).grid(
                         row=i // 2, column=(i % 2) * 2 + 1, padx=10)
        row2 = tk.Frame(p, bg=BG); row2.pack(fill="x", padx=22, pady=10)
        tk.Label(row2, text="Layout", bg=BG, fg=MUTED).pack(side="left")
        self.layout_var = tk.StringVar(value=self.s.layout)
        for lay in cfg.LAYOUTS:
            label = lay + ("" if lay in cfg.FREE_LAYOUTS else " ★")
            tk.Radiobutton(row2, text=label, value=lay, variable=self.layout_var,
                           bg=BG, fg=TEXT, selectcolor=CARD, activebackground=BG, highlightthickness=0, bd=0,
                           command=self._apply).pack(side="left", padx=6)
        tk.Label(row2, text="  Animation", bg=BG, fg=MUTED).pack(side="left")
        self.anim_var = tk.StringVar(value=self.s.animation)
        ttk.Combobox(row2, textvariable=self.anim_var, values=cfg.ANIMATIONS,
                     width=10, state="readonly").pack(side="left", padx=6)
        self.anim_var.trace_add("write", lambda *a: self._apply())
        tk.Label(row2, text="Position", bg=BG, fg=MUTED).pack(side="left")
        self.pos_var = tk.StringVar(value=self.s.position)
        ttk.Combobox(row2, textvariable=self.pos_var, width=15, state="readonly",
                     values=["bottom-center", "bottom-left", "bottom-right",
                             "top-center", "top-left", "top-right"]).pack(side="left", padx=6)
        self.pos_var.trace_add("write", lambda *a: self._apply())
        row3 = tk.Frame(p, bg=BG); row3.pack(fill="x", padx=22)
        self.mouse_var = tk.BooleanVar(value=self.s.show_mouse)
        self.apm_var = tk.BooleanVar(value=self.s.show_apm)
        self._check(row3, "Mouse actions", self.mouse_var, self._apply).pack(side="left")
        self._check(row3, "APM meter", self.apm_var, self._apply).pack(side="left", padx=14)
        self.status = tk.Label(p, text="", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        self.status.pack(anchor="w", padx=22, pady=8)

    # -------------------------------------------------------------- Themes
    def _page_themes(self):
        p = self.pages["Themes"]
        self._h(p, "Themes", f"{len(cfg.FREE_THEMES)} free · "
                f"{len(cfg.THEMES) - len(cfg.FREE_THEMES)} Pro ★ — realistic, "
                "glass, isometric, vintage & textured keycaps. Click to apply.")
        srow = tk.Frame(p, bg=BG); srow.pack(anchor="w", padx=22, pady=(0, 8))
        tk.Label(srow, text="Keycap finish", bg=BG, fg=MUTED).pack(side="left")
        self.style_var = tk.StringVar(value=self.s.keycap_style)
        ttk.Combobox(srow, textvariable=self.style_var, width=13,
                     state="readonly", values=cfg.KEYCAP_STYLES).pack(
                         side="left", padx=8)
        tk.Label(srow, text="Auto = each theme's own material · "
                 "Glass / Isometric / Realistic ★ Pro",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
        self.style_var.trace_add("write", lambda *a: self._pick_style())
        grid = tk.Frame(p, bg=BG); grid.pack(padx=22, anchor="w")
        self.theme_cards = {}
        for i, name in enumerate(cfg.THEMES):
            card = tk.Frame(grid, bg=CARD, padx=8, pady=6)
            card.grid(row=i // 5, column=i % 5, padx=5, pady=4)
            cv = tk.Canvas(card, width=132, height=46, highlightthickness=0)
            cv.pack()
            bg, kbg, kfg, acc, mod, bord, pro = cfg.THEMES[name]
            cv.configure(bg=bg)
            mat = cfg.THEME_MATERIALS.get(name, "flat")
            draw_keycap(cv, 10, 6, 58, 34, "CTRL", mod, kfg, bord, acc,
                        material=mat, bg=bg, font_size=13)
            draw_keycap(cv, 74, 6, 42, 34, "W", kbg, kfg, bord, acc,
                        material=mat, bg=bg, font_size=15)
            lbl = tk.Label(card, text=name + ("  ★ PRO" if pro else ""), bg=CARD,
                           fg=GOLD if pro else TEXT, font=("Segoe UI", 9, "bold"))
            lbl.pack(pady=(4, 0))
            for w in (card, cv, lbl):
                w.bind("<Button-1>", lambda _e, n=name: self._pick_theme(n))
            self.theme_cards[name] = card
        self._btn(srow, "🎨 Custom theme ★", self._custom_theme).pack(
            side="left", padx=14)

    def _pick_theme(self, name):
        if cfg.THEMES[name][6] and not self.s.is_pro:
            return self._pro_prompt(f"The {name} theme")
        self.s.theme = name
        self._save(); self._mark_theme()

    def _pick_style(self):
        style = self.style_var.get()
        if style not in cfg.FREE_KEYCAP_STYLES and not self.s.can("keycap_styles"):
            self.style_var.set(self.s.keycap_style)
            return self._pro_prompt(f"The {style} keycap finish")
        self.s.keycap_style = style
        self._save()

    def _mark_theme(self):
        for n, card in self.theme_cards.items():
            card.configure(bg=ACCENT if n == self.s.theme else CARD)

    def _custom_theme(self):
        if not self.s.can("custom_theme"):
            return self._pro_prompt("Custom themes")
        colors = {}
        for key, label in [("bg", "Background"), ("key_bg", "Key"),
                           ("key_fg", "Text"), ("accent", "Accent"),
                           ("modifier_bg", "Modifier"), ("border", "Border")]:
            c = colorchooser.askcolor(title=label, parent=self.root)[1]
            if not c:
                return
            colors[key] = c
        self.s.custom_theme, self.s.theme = colors, "Custom"
        self._save()

    # ------------------------------------------------------------- Filters
    def _page_filters(self):
        p = self.pages["Filters"]
        self._h(p, "Filters & captions",
                "Show everything, hotkeys only, or hide specific keys. "
                "Captions explain shortcuts on stream.")
        self.filter_var = tk.StringVar(value=self.s.filter_mode)
        for val, label in [("all", "Show all keys"),
                           ("hotkeys", "Hotkeys & special keys only"),
                           ("custom", "Custom (blacklist below)")]:
            tk.Radiobutton(p, text=label, value=val, variable=self.filter_var,
                           bg=BG, fg=TEXT, selectcolor=CARD, activebackground=BG, highlightthickness=0, bd=0,
                           font=("Segoe UI", 11), command=self._apply).pack(
                               anchor="w", padx=26, pady=2)
        row = tk.Frame(p, bg=BG); row.pack(anchor="w", padx=22, pady=10)
        tk.Label(row, text="Hide keys (comma list):", bg=BG, fg=MUTED).pack(side="left")
        self.black_entry = tk.Entry(row, width=34, bg=CARD, fg=TEXT, relief="flat")
        self.black_entry.insert(0, ", ".join(self.s.blacklist))
        self.black_entry.pack(side="left", padx=8, ipady=5)
        self._btn(row, "Apply", self._apply).pack(side="left")
        self.privacy_var = tk.BooleanVar(value=self.s.privacy)
        self._check(p, "Privacy mode — letters/digits shown as • (passwords)",
                    self.privacy_var, self._apply).pack(anchor="w", padx=22, pady=4)
        tk.Label(p, text="Captions  (free: up to 10 · Pro: unlimited ★)",
                 bg=BG, fg=TEXT, font=("Segoe UI", 13, "bold")).pack(
                     anchor="w", padx=22, pady=(16, 6))
        self.caption_list = tk.Listbox(p, height=7, width=52, bg=CARD, fg=TEXT,
                                       relief="flat", font=("Segoe UI", 11))
        self.caption_list.pack(anchor="w", padx=22)
        row2 = tk.Frame(p, bg=BG); row2.pack(anchor="w", padx=22, pady=10)
        self.cap_combo = tk.Entry(row2, width=16, bg=CARD, fg=TEXT, relief="flat")
        self.cap_combo.insert(0, "CTRL+SHIFT+P")
        self.cap_text = tk.Entry(row2, width=22, bg=CARD, fg=TEXT, relief="flat")
        self.cap_text.insert(0, "Command palette")
        self.cap_combo.pack(side="left", ipady=5)
        self.cap_text.pack(side="left", padx=8, ipady=5)
        self._btn(row2, "Add caption", self._add_caption).pack(side="left")
        self._btn(row2, "Remove selected", self._del_caption).pack(side="left", padx=8)
        self._refresh_captions()

    def _refresh_captions(self):
        self.caption_list.delete(0, "end")
        for k, v in sorted(self.s.captions.items()):
            self.caption_list.insert("end", f"  {k}  →  {v}")

    def _add_caption(self):
        if len(self.s.captions) >= cfg.FREE_LIMITS["captions"] and \
                not self.s.can("unlimited_captions"):
            return self._pro_prompt("Unlimited captions")
        combo = "+".join(normalize(x) for x in self.cap_combo.get().split("+"))
        self.s.captions[combo] = self.cap_text.get().strip()
        self.engine.captions = dict(self.s.captions)
        self._refresh_captions(); self._save()

    def _del_caption(self):
        sel = self.caption_list.curselection()
        if sel:
            key = self.caption_list.get(sel[0]).strip().split("→")[0].strip()
            self.s.captions.pop(key, None)
            self.engine.captions = dict(self.s.captions)
            self._refresh_captions(); self._save()

    # ------------------------------------------------------------ Profiles
    def _page_profiles(self):
        p = self.pages["Profiles"]
        self._h(p, "Profiles", "Free: 2 profiles · Pro: unlimited + auto-switch "
                "by game/window ★. F9 cycles.")
        self.profile_list = tk.Listbox(p, height=8, width=58, bg=CARD, fg=TEXT,
                                       relief="flat", font=("Segoe UI", 11))
        self.profile_list.pack(anchor="w", padx=22)
        row = tk.Frame(p, bg=BG); row.pack(anchor="w", padx=22, pady=10)
        self.prof_name = tk.Entry(row, width=18, bg=CARD, fg=TEXT, relief="flat")
        self.prof_name.insert(0, "Valorant")
        self.prof_match = tk.Entry(row, width=22, bg=CARD, fg=TEXT, relief="flat")
        self.prof_match.insert(0, "window contains…")
        self.prof_name.pack(side="left", ipady=5)
        self.prof_match.pack(side="left", padx=8, ipady=5)
        self._btn(row, "Save current as profile", self._add_profile).pack(side="left")
        row2 = tk.Frame(p, bg=BG); row2.pack(anchor="w", padx=22)
        self._btn(row2, "Apply selected", self._apply_profile, accent=True).pack(side="left")
        self._btn(row2, "Delete selected", self._del_profile).pack(side="left", padx=8)
        self._refresh_profiles()

    def _refresh_profiles(self):
        self.profile_list.delete(0, "end")
        for i, pr in enumerate(self.s.profiles):
            mark = "▶ " if i == self.s.active_profile else "   "
            extra = f"  · auto: {pr['match']}" if pr.get("match") else ""
            self.profile_list.insert(
                "end", f"{mark}{pr['name']} — {pr['theme']} / {pr['layout']}{extra}")

    def _add_profile(self):
        if len(self.s.profiles) >= cfg.FREE_LIMITS["profiles"] and \
                not self.s.can("unlimited_profiles"):
            return self._pro_prompt("Unlimited profiles")
        match = self.prof_match.get().strip()
        self.s.profiles.append({
            "name": self.prof_name.get().strip() or "Profile",
            "theme": self.s.theme, "layout": self.s.layout,
            "animation": self.s.animation, "keycap_style": self.s.keycap_style,
            "match": "" if match == "window contains…" else match})
        self._refresh_profiles(); self._save()

    def _apply_profile(self):
        sel = self.profile_list.curselection()
        if sel:
            self.s.apply_profile(sel[0])
            self.layout_var.set(self.s.layout); self.anim_var.set(self.s.animation)
            self.style_var.set(self.s.keycap_style)
            self._refresh_profiles(); self._mark_theme(); self._save()

    def _del_profile(self):
        sel = self.profile_list.curselection()
        if sel and len(self.s.profiles) > 1:
            self.s.profiles.pop(sel[0])
            self.s.active_profile = 0
            self._refresh_profiles(); self._save()

    # ----------------------------------------------------------------- OBS
    def _page_obs(self):
        p = self.pages["OBS"]
        self._h(p, "OBS & streaming",
                "Chroma key is free. Browser Source (transparent, no window "
                "capture) is Pro ★ — it runs only on your PC.")
        self.chroma_var = tk.BooleanVar(value=self.s.chroma)
        self._check(p, "Chroma-key green background (OBS Chroma Key filter)",
                    self.chroma_var, self._apply).pack(anchor="w", padx=22, pady=6)
        tk.Label(p, text="1. Show overlay window  2. OBS → Window Capture  "
                 "3. Filters → Chroma Key → green", bg=BG, fg=MUTED).pack(
                     anchor="w", padx=22)
        tk.Label(p, text="Browser Source ★", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=22, pady=(22, 6))
        row = tk.Frame(p, bg=BG); row.pack(anchor="w", padx=22)
        self.obs_btn = self._btn(row, "Start Browser Source server", self._toggle_obs,
                                 accent=True)
        self.obs_btn.pack(side="left")
        self.obs_url = tk.Label(row, text="", bg=BG, fg=ACCENT,
                                font=("Consolas", 11, "bold"))
        self.obs_url.pack(side="left", padx=12)
        tk.Label(p, text="OBS → Sources → + → Browser → paste the URL "
                 "(900×260). Keystrokes never leave localhost.",
                 bg=BG, fg=MUTED).pack(anchor="w", padx=22, pady=8)
        self.ripple_var = tk.BooleanVar(value=False)
        self._check(p, "Cursor click ripple ★ (ring where you click)",
                    self.ripple_var, self._ripple_gate).pack(anchor="w", padx=22, pady=6)

    def _toggle_obs(self):
        if not self.s.can("obs_browser_source"):
            return self._pro_prompt("The OBS Browser Source")
        if self.obs.running:
            self.obs.stop(); self.obs_url.configure(text="")
            self.obs_btn.configure(text="Start Browser Source server")
        else:
            self.obs_url.configure(text=self.obs.start())
            self.obs_btn.configure(text="Stop server")

    def _ripple_gate(self):
        if self.ripple_var.get() and not self.s.can("cursor_ripple"):
            self.ripple_var.set(False)
            self._pro_prompt("Cursor click ripple")

    def _obs_state(self):
        st = self.engine.state()
        st["theme"] = list(self.s.theme_colors()[:6])
        st["material"] = self.s.keycap_material()
        st["show_apm"] = self.s.show_apm
        return st

    # --------------------------------------------------------------- Stats
    def _page_stats(self):
        p = self.pages["Stats"]
        self._h(p, "Session stats", "APM, most-pressed keys and (Pro ★) a "
                "keyboard heatmap. Nothing is uploaded, ever.")
        self.stats_lbl = tk.Label(p, text="", bg=BG, fg=TEXT,
                                  font=("Segoe UI", 13, "bold"), justify="left")
        self.stats_lbl.pack(anchor="w", padx=22)
        self.heat_cv = tk.Canvas(p, width=760, height=250, bg="#070b18",
                                 highlightthickness=0)
        self.heat_cv.pack(anchor="w", padx=22, pady=14)

    def _draw_stats(self):
        top = "   ".join(f"{k} ×{v}" for k, v in self.engine.top_keys(6)) or "—"
        self.stats_lbl.configure(
            text=f"Presses: {self.engine.total}    APM now: {self.engine.apm()}\n"
                 f"Top keys: {top}")
        cv = self.heat_cv
        cv.delete("all")
        if not self.s.can("heatmap"):
            cv.create_text(380, 115, text="★ Keyboard heatmap is a Pro feature",
                           fill=GOLD, font=("Segoe UI", 16, "bold"))
            cv.create_text(380, 145, text="Activate a Pro licence on the Pro tab",
                           fill=MUTED, font=("Segoe UI", 11))
            return
        heat = self.engine.heat()
        for r, row in enumerate(KEY_ROWS):
            for c, ch in enumerate(row):
                x, y = 30 + c * 68 + r * 18, 18 + r * 56
                inten = heat.get(ch, 0)
                fill = mix("#182242", "#ff4d4d", inten) if inten else "#182242"
                rounded(cv, x, y, 58, 46, 10, fill=fill, outline="#2b3a6e")
                cv.create_text(x + 29, y + 23, text=ch, fill=TEXT,
                               font=("Segoe UI", 13, "bold"))

    # ----------------------------------------------------------------- Pro
    def _page_pro(self):
        p = self.pages["Pro"]
        self._h(p, "KeyForge Free vs Pro",
                "Free is the real tool. Pro is depth for streamers — "
                f"{cfg.PRO_PRICE_LABEL}, yours forever. No free trial.")
        rows = [("Key + mouse overlay, animations", "✓", "✓"),
                ("Themes & keycap finishes", str(len(cfg.FREE_THEMES)),
                 f"{len(cfg.THEMES)} + custom colors"),
                ("Layouts", "Pill trail, WASD", "+ Keyboard + mouse"),
                ("Captions / profiles", "10 / 2", "Unlimited"),
                ("Auto-switch profile by game", "—", "✓"),
                ("OBS", "Chroma key", "+ Browser Source"),
                ("Cursor ripple · heatmap · APM graph", "—", "✓"),
                ("Price", "Free forever", cfg.PRO_PRICE_LABEL)]
        grid = tk.Frame(p, bg=CARD); grid.pack(anchor="w", padx=22)
        for r, (a, b, c) in enumerate(rows):
            for col, txt in enumerate((a, b, c)):
                tk.Label(grid, text=txt, bg=CARD,
                         fg=TEXT if col == 0 else (ACCENT if col == 1 else GOLD),
                         font=("Segoe UI", 11, "bold" if r == len(rows) - 1 else "normal"),
                         padx=16, pady=6, anchor="w").grid(row=r, column=col, sticky="w")
        buy_row = tk.Frame(p, bg=BG)
        buy_row.pack(anchor="w", padx=22, pady=(16, 6))
        self._btn(buy_row,
                  f"Get KeyForge Pro — {cfg.PRO_PRICE_LABEL}",
                  lambda: webbrowser.open(cfg.POLAR_CHECKOUT_URL),
                  accent=True).pack(side="left")
        tk.Label(buy_row,
                 text="Checkout via Polar "
                      "(Polar) · one-time payment · no subscription · "
                      "no free trial",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(
                     side="left", padx=12)
        row = tk.Frame(p, bg=BG); row.pack(anchor="w", padx=22, pady=(6, 6))
        self.lic_entry = tk.Entry(row, width=34, bg=CARD, fg=TEXT, relief="flat")
        if self.s.license_key:
            self.lic_entry.insert(0, self.s.license_key)
        self.lic_entry.pack(side="left", ipady=6)
        self.activate_btn = self._btn(row, "Activate licence", self._activate,
                                      accent=True)
        self.activate_btn.pack(side="left", padx=12)
        row2 = tk.Frame(p, bg=BG); row2.pack(anchor="w", padx=22, pady=(0, 6))
        self.deactivate_btn = self._btn(
            row2, "Deactivate this device", self._deactivate)
        self.deactivate_btn.pack(side="left")
        self.recheck_btn = self._btn(row2, "Re-check licence", self._recheck)
        self.recheck_btn.pack(side="left", padx=8)
        tk.Label(p, text="Bought KeyForge Pro? Paste the licence key "
                 "from your email and activate — one payment, up to 3 devices. Activation "
                 "needs internet once; after that Pro works offline and "
                 "re-checks itself in the background.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9),
                 wraplength=760, justify="left").pack(anchor="w", padx=22)
        self.pro_status = tk.Label(p, text="", bg=BG, fg=MUTED,
                                   wraplength=760, justify="left")
        self.pro_status.pack(anchor="w", padx=22, pady=6)
        self._refresh_tier()

    def _license_thread(self, work, done):
        """Run a Polar call off the UI thread; ``done`` runs back on it
        (Tkinter is not thread-safe, so hand over through a queue)."""
        results = queue.Queue()
        threading.Thread(target=lambda: results.put(work()),
                         daemon=True).start()

        def poll():
            try:
                done(results.get_nowait())
            except queue.Empty:
                if self.root.winfo_exists():
                    self.root.after(100, poll)
        self.root.after(100, poll)

    def _license_async(self, work, busy_text):
        self.pro_status.configure(text=busy_text)
        for btn in (self.activate_btn, self.deactivate_btn, self.recheck_btn):
            btn.configure(state="disabled")
        self._license_thread(work, self._license_done)

    def _license_done(self, result):
        for btn in (self.activate_btn, self.deactivate_btn, self.recheck_btn):
            btn.configure(state="normal")
        self._save()
        self._refresh_tier()
        self.pro_status.configure(text=result.message)

    def _activate(self):
        key = self.lic_entry.get().strip()
        if self.s.license_activation_id and key == self.s.license_key:
            self.pro_status.configure(
                text="This device is already activated for that key ★")
            return
        self._license_async(lambda: lic.activate(self.s, key),
                            "Activating…")

    def _deactivate(self):
        if not self.s.license_activation_id:
            self.pro_status.configure(
                text="No licence is activated on this device.")
            return
        if messagebox.askyesno(
                "Deactivate this device",
                "Free this device's licence slot? Pro will turn off here "
                "until you activate a key again."):
            self._license_async(lambda: lic.deactivate(self.s),
                                "Deactivating…")

    def _recheck(self):
        if not self.s.license_activation_id:
            self.pro_status.configure(
                text="No licence is activated on this device yet.")
            return
        self._license_async(lambda: lic.validate(self.s), "Checking…")

    def _revalidate_license(self):
        """Background licence check at startup; never blocks launch and
        never punishes a paying user who is offline within the grace."""
        if not lic.needs_revalidation(self.s):
            return
        self._license_thread(lambda: lic.validate(self.s),
                             self._revalidated)

    def _revalidated(self, result):
        self._save()
        self._refresh_tier()
        if result.status == "invalid":
            self.pro_status.configure(text=result.message)
        elif result.status == "offline" and not self.s.is_pro:
            self.pro_status.configure(
                text="Your Pro licence needs an online check — connect "
                     "to the internet and use “Re-check licence” on the "
                     "Pro tab.")

    def _refresh_tier(self):
        pro = self.s.is_pro
        self.tier_lbl.configure(text="★ PRO" if pro else "FREE",
                                fg=GOLD if pro else MUTED)
        if hasattr(self, "pro_status"):
            if self.s.is_licensed:
                text = "Pro is active ★ (licence activated on this device)"
            elif self.s.license_blocked:
                text = ("This licence is no longer valid (revoked, "
                        "disabled or expired).")
            elif self.s.license_activation_id:
                text = ("Your Pro licence needs an online check — "
                        "connect to the internet and use “Re-check "
                        "licence”.")
            elif not cfg.POLAR_ORGANIZATION_ID.strip():
                text = ("You're on Free — everything basic works. "
                        "Licence activation is not available yet: the "
                        "store is not configured in this build.")
            else:
                text = "You're on Free — everything basic works."
            self.pro_status.configure(text=text)

    # --------------------------------------------------------------- About
    def _link(self, parent, text, url):
        lbl = tk.Label(parent, text=text, bg=BG, fg=ACCENT, cursor="hand2",
                       font=("Segoe UI", 11, "underline"))
        lbl.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
        return lbl

    def _about_text(self, parent, text, bold=False, pady=(0, 4)):
        tk.Label(parent, text=text, bg=BG, fg=TEXT if bold else MUTED,
                 font=("Segoe UI", 12 if bold else 11, "bold" if bold else "normal"),
                 wraplength=820, justify="left").pack(
                     anchor="w", padx=22, pady=pady)

    def _page_about(self):
        p = self.pages["About"]
        self._h(p, "About",
                f"KeyForge v{__version__} — by yxvsef")
        links = tk.Frame(p, bg=BG)
        links.pack(anchor="w", padx=22, pady=(0, 12))
        for text, url in (
                ("GitHub profile — github.com/yxvsef",
                 "https://github.com/yxvsef"),
                ("Website — yxvssef.com", "https://yxvssef.com"),
                (f"Get KeyForge Pro ({cfg.PRO_PRICE_LABEL}) — "
                 "Polar checkout",
                 cfg.POLAR_CHECKOUT_URL),
                ("Source code & releases — github.com/yxvsef/free-key-visualizer",
                 "https://github.com/yxvsef/free-key-visualizer")):
            self._link(links, text, url).pack(anchor="w", pady=1)

        self._about_text(p, "How the Pro licence works", bold=True)
        self._about_text(p,
            f"KeyForge Pro is {cfg.PRO_PRICE_LABEL} through Polar "
            "— no subscription, "
            "and no trial version of Pro. After paying, your licence key "
            "arrives by email. Paste it on the Pro tab and activate: that "
            "first activation needs internet, once. One key works on up "
            "to 3 devices; deactivating a device (Pro tab) frees its slot "
            "for another one. After activation Pro also works offline: "
            "it keeps working for 14 days after the last successful "
            "online check, and the app re-checks in the background when "
            "you launch it if the last check was more than a day ago, so "
            "you normally never notice it.")
        if not cfg.POLAR_ORGANIZATION_ID.strip():
            # Fallback only if a future build ships without the id:
            # never pretend a key can be activated in that build.
            self._about_text(p,
                "Heads-up: this build does not yet contain the Polar "
                "organization_id, so licence activation is not "
                "available yet — the Pro tab says so instead of "
                "faking it. The free version is fully usable.")
        self._about_text(p, "Updates", bold=True, pady=(8, 4))
        self._about_text(p,
            "Updates are free for everyone, Pro included — you never pay "
            "again, and your licence key keeps working in the new "
            "version. Your settings, profiles and licence activation "
            "live in ~/.keyforge.json in your home folder (a "
            "pre-rename ~/.free-key-visualizer.json is picked up "
            "automatically), separate from the app files, so updating "
            "the app keeps them. Nothing is downloaded or installed "
            "automatically: "
            "the button below only asks GitHub whether a newer release "
            "exists, and if there is one you can open its page and "
            "download it yourself.")
        row = tk.Frame(p, bg=BG)
        row.pack(anchor="w", padx=22, pady=(8, 4))
        self.update_btn = self._btn(row, "Check for updates",
                                    self._check_updates, accent=True)
        self.update_btn.pack(side="left")
        self.release_btn = self._btn(row, "Open release page",
                                     self._open_release)
        self.release_btn.pack(side="left", padx=8)
        self.release_btn.configure(state="disabled")
        self._release_url = ""
        self.update_status = tk.Label(p, text="", bg=BG, fg=MUTED,
                                      wraplength=820, justify="left")
        self.update_status.pack(anchor="w", padx=22, pady=4)

    def _check_updates(self):
        self.update_btn.configure(state="disabled")
        self.release_btn.configure(state="disabled")
        self.update_status.configure(text="Checking GitHub for a newer release…")
        self._license_thread(lambda: upd.check_for_updates(),
                             self._update_checked)

    def _update_checked(self, result):
        self.update_btn.configure(state="normal")
        self._release_url = result.release_url if result.update_available else ""
        self.release_btn.configure(
            state="normal" if result.update_available else "disabled")
        self.update_status.configure(text=result.message)

    def _open_release(self):
        if self._release_url:
            webbrowser.open(self._release_url)

    def _pro_prompt(self, what):
        if messagebox.askyesno("Pro feature",
                               f"{what} is part of Pro.\n\nOpen the Pro "
                               "tab to activate your licence?"):
            self.show("Pro")

    # -------------------------------------------------------------- actions
    def _apply(self):
        s = self.s
        for k, v in self.vars.items():
            setattr(s, k, int(v.get()) if k == "max_pills" else v.get())
        if self.layout_var.get() == "Keyboard + mouse" and \
                not s.can("keyboard_layout"):
            self.layout_var.set("Pill trail")
            self._pro_prompt("The Keyboard + mouse layout")
        s.layout, s.animation, s.position = (self.layout_var.get(),
                                             self.anim_var.get(), self.pos_var.get())
        s.show_mouse, s.show_apm = self.mouse_var.get(), self.apm_var.get()
        s.filter_mode = self.filter_var.get()
        s.blacklist = [normalize(x) for x in self.black_entry.get().split(",") if x.strip()]
        s.privacy, s.chroma = self.privacy_var.get(), self.chroma_var.get()
        e = self.engine
        e.filter_mode, e.blacklist, e.privacy = s.filter_mode, set(s.blacklist), s.privacy
        e.max_pills, e.linger = s.max_pills, s.linger
        self._save()

    def _save(self):
        try:
            cfg.save(self.s)
        except Exception:
            pass

    def _copy_code(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(cfg.export_code(self.s))
        self.status.configure(text="Share code copied — paste it anywhere.")

    def _import_code(self):
        ok = cfg.import_code(self.code_entry.get(), self.s)
        self.status.configure(text="Style imported ✓" if ok else "Invalid share code.")
        if ok:
            self.layout_var.set(self.s.layout); self.anim_var.set(self.s.animation)
            self.style_var.set(self.s.keycap_style)
            self._mark_theme(); self._save()

    def _demo(self):
        item = DEMO[self.demo_i % len(DEMO)]
        self.demo_i += 1
        for part in item.split("+"):
            self._press(part)
        self.root.after(420, lambda: [self.engine.release(x)
                                      for x in item.split("+")])
        if self.demo_i % len(DEMO) != 0 or self.demo_i == len(DEMO):
            self.root.after(650, self._demo) if self.demo_i < len(DEMO) * 2 else None

    # -------------------------------------------------------------- capture
    def _press(self, name):
        if name in ("F8",):
            self._toggle_overlay(); return
        if name in ("F9",) and self.s.profiles:
            self.s.apply_profile((self.s.active_profile + 1) % len(self.s.profiles))
            self._refresh_profiles(); return
        if not self.s.show_mouse and normalize(name) in (
                "LMB", "RMB", "MMB", "MB4", "MB5", "SCROLL ↑", "SCROLL ↓"):
            return
        self.engine.press(name)
        if normalize(name) in ("LMB", "RMB") and self.ripple_var.get():
            self._show_ripple()

    def _start_capture(self):
        try:
            from pynput import keyboard, mouse

            def kname(k):
                return getattr(k, "char", None) or getattr(k, "name", str(k))

            keyboard.Listener(
                on_press=lambda k: self.root.after(0, self._press, kname(k)),
                on_release=lambda k: self.root.after(
                    0, self.engine.release, kname(k))).start()
            btn = {"left": "LMB", "right": "RMB", "middle": "MMB"}

            def on_click(x, y, b, pressed):
                name = btn.get(getattr(b, "name", ""), "MB4")
                self.root.after(0, self._press if pressed else self.engine.release, name)
            mouse.Listener(
                on_click=on_click,
                on_scroll=lambda x, y, dx, dy: self.root.after(
                    0, self._press, "SCROLL ↑" if dy > 0 else "SCROLL ↓")).start()
            self.status.configure(text="Global capture ON (pynput).")
        except Exception:
            self.root.bind_all("<KeyPress>", lambda e: self._press(e.keysym))
            self.root.bind_all("<KeyRelease>",
                               lambda e: self.engine.release(e.keysym))
            self.status.configure(
                text="Panel-focus capture (install pynput for global capture).")

    # -------------------------------------------------------------- overlay
    def _toggle_overlay(self):
        if self.overlay:
            self.overlay.destroy(); self.overlay = None
            self.overlay_btn.configure(text="Show overlay window")
            return
        win = tk.Toplevel(self.root)
        self.overlay = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        w, h = int(920 * self.s.scale), int(270 * self.s.scale)
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        pos = self.s.position
        x = 30 if "left" in pos else sw - w - 30 if "right" in pos else (sw - w) // 2
        y = 30 if pos.startswith("top") else sh - h - 60
        win.geometry(f"{w}x{h}+{x}+{y}")
        transparent = "#010101"
        bg = "#00ff00" if self.s.chroma else transparent
        win.configure(bg=bg)
        if not self.s.chroma:
            try:
                win.attributes("-alpha", self.s.opacity)
                if sys.platform.startswith("win"):
                    win.attributes("-transparentcolor", transparent)
                    self._click_through(win)
            except Exception:
                pass
        self.overlay_cv = tk.Canvas(win, bg=bg, highlightthickness=0)
        self.overlay_cv.pack(fill="both", expand=True)
        self.overlay_btn.configure(text="Hide overlay window")

    @staticmethod
    def _click_through(win):
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20)
        except Exception:
            pass

    def _show_ripple(self):
        if not self.s.can("cursor_ripple"):
            return
        x, y = self.root.winfo_pointerxy()
        if self.ripple:
            self.ripple.destroy()
        win = tk.Toplevel(self.root)
        self.ripple = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry(f"90x90+{x - 45}+{y - 45}")
        cv = tk.Canvas(win, bg="#010101", highlightthickness=0)
        cv.pack(fill="both", expand=True)
        if sys.platform.startswith("win"):
            try:
                win.attributes("-transparentcolor", "#010101")
                self._click_through(win)
            except Exception:
                pass
        acc = self.s.theme_colors()[3]
        for step in range(1, 7):
            r = step * 7
            self.root.after(step * 55, lambda r=r: (
                cv.delete("all"),
                cv.create_oval(45 - r, 45 - r, 45 + r, 45 + r,
                               outline=acc, width=3)))
        self.root.after(420, lambda: win.destroy() if win.winfo_exists() else None)

    # -------------------------------------------------------------- drawing
    def _draw(self, cv, w, h, scene_bg):
        cv.delete("all")
        bg, kbg, kfg, acc, mod, bord, _ = self.s.theme_colors()
        if scene_bg:
            cv.create_rectangle(0, 0, w, h, fill=scene_bg, outline="")
        now = time.time()
        if self.s.show_apm:
            cv.create_text(w - 16, 20, anchor="e", text=f"APM {self.engine.apm(now)}",
                           fill=acc, font=("Segoe UI", 13, "bold"))
        if self.s.layout == "WASD cluster":
            self._draw_wasd(cv, w, h, kbg, kfg, acc, mod, bord)
        elif self.s.layout == "Keyboard + mouse":
            self._draw_keyboard(cv, w, h, kbg, kfg, acc, bord)
        else:
            self._draw_pills(cv, w, h, now, scene_bg or bg, kbg, kfg, acc, mod, bord)

    def _anim(self, age):
        """(scale, dy, fade) for a pill of this age."""
        anim, linger = self.s.animation, self.s.linger
        fade = 0.0
        if age > linger - 0.3:
            fade = min(1.0, (age - (linger - 0.3)) / 0.3)
        if anim == "None" or age >= 0.22:
            return 1.0, 0, fade
        t = age / 0.22
        if anim == "Pop":
            return 0.6 + 0.4 * t, 0, fade
        if anim == "Slide":
            return 1.0, int(26 * (1 - t)), fade
        if anim == "Bounce":
            return 1.0, -int(14 * math.sin(t * math.pi)), fade
        return 1.0, 0, max(fade, 1 - t)          # Fade

    def _draw_pills(self, cv, w, h, now, bg, kbg, kfg, acc, mod, bord):
        pills = self.engine.active_pills(now)
        if not pills:
            cv.create_text(w / 2, h / 2, text="press some keys…", fill=MUTED,
                           font=("Segoe UI", 13))
            return
        mat = self.s.keycap_material()
        groups = []
        for p in pills:
            parts = p.label.split("+") if "+" in p.label else [p.label]
            widths = [max(54, 34 + len(part) * 14) * self.s.scale
                      for part in parts]
            groups.append((p, parts, widths,
                           sum(widths) + 8 * (len(parts) - 1)))
        total = sum(g[3] for g in groups) + 16 * (len(groups) - 1)
        x = (w - total) / 2
        for p, parts, widths, gw in groups:
            scale, dy, fade = self._anim(now - p.born)
            ph = 58 * self.s.scale * scale
            y = h - 92 * self.s.scale + dy + (58 * self.s.scale - ph) / 2
            cx = x + (gw - gw * scale) / 2
            for part, tw in zip(parts, widths):
                pw = tw * scale
                fill = mod if part in MODIFIERS else kbg
                draw_keycap(cv, cx, y, pw, ph, part, fill, kfg, bord, acc,
                            material=mat, fade=fade, bg=bg,
                            font_size=max(11, 18 * self.s.scale * scale),
                            lit=p.is_modifier)
                cx += pw + 8 * scale
            if p.caption:
                cv.create_text(x + gw / 2, y + ph + 14 * self.s.scale,
                               text=p.caption, fill=mix(acc, bg, fade),
                               font=("Segoe UI", 11, "bold"))
            x += gw + 16

    def _lit(self, key):
        return key in self.engine.held or any(
            key in p.label.split("+") for p in self.engine.active_pills())

    def _draw_wasd(self, cv, w, h, kbg, kfg, acc, mod, bord):
        u = 58 * self.s.scale
        ox, oy = w / 2 - 1.5 * u - 70, h / 2 - 1.5 * u
        mat = self.s.keycap_material()
        for key, cx, cy in WASD:
            x, y = ox + cx * u, oy + cy * u
            lit = self._lit(key)
            draw_keycap(cv, x + 3, y + 3, u - 6, u - 6, key,
                        acc if lit else (mod if key in MODIFIERS else kbg),
                        kfg, bord, acc, material=mat, bg="#070b18",
                        font_size=15, lit=lit)
        mx = ox + 3.4 * u
        rounded(cv, mx, oy, 92, 3 * u - 6, 26, fill=kbg, outline=bord, width=2)
        for i, key in enumerate(("LMB", "MMB", "RMB")):
            lit = self._lit(key)
            rounded(cv, mx + 8 + i * 27, oy + 10, 22, 52, 9,
                    fill=acc if lit else mod, outline="")
            cv.create_text(mx + 19 + i * 27, oy + 76, text=key, fill=kfg,
                           font=("Segoe UI", 7, "bold"))

    def _draw_keyboard(self, cv, w, h, kbg, kfg, acc, bord):
        u = min(52 * self.s.scale, (w - 190) / 10.6)
        ox, oy = 24, h / 2 - 2 * u
        for r, row in enumerate(KEY_ROWS):
            for c, ch in enumerate(row):
                x, y = ox + c * u + r * u * 0.32, oy + r * u
                lit = self._lit(ch)
                draw_keycap(cv, x + 2, y + 2, u - 5, u - 5, ch,
                            acc if lit else kbg, kfg, bord, acc,
                            material=self.s.keycap_material(),
                            bg="#070b18", font_size=12, lit=lit)
        mx = ox + 10.4 * u
        rounded(cv, mx, oy, 84, 4 * u - 6, 24, fill=kbg, outline=bord, width=2)
        for i, key in enumerate(("LMB", "MMB", "RMB")):
            lit = self._lit(key)
            rounded(cv, mx + 8 + i * 24, oy + 10, 19, 48, 8,
                    fill=acc if lit else "#333", outline="")

    # ----------------------------------------------------------------- loop
    def _tick(self):
        w = max(self.preview.winfo_width(), 600)
        self._draw(self.preview, w, 240, "#070b18")
        if self.overlay and self.overlay.winfo_exists():
            self._draw(self.overlay_cv, self.overlay.winfo_width(),
                       self.overlay.winfo_height(),
                       "#00ff00" if self.s.chroma else "#010101")
        busy = bool(self.engine.active_pills()) or self.engine.held
        self.root.after(33 if busy else 400, self._tick)   # idle = no burn

    def _close(self):
        self.obs.stop()
        self._save()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
