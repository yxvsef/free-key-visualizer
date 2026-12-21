"""Free Key Visualizer — streamer key overlay (WASD + mouse) in tkinter.

Global key/mouse capture uses pynput when installed (optional). Without it,
keys register while the control panel has focus, so the app still runs with
zero mandatory dependencies.
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import colorchooser, ttk

from .config import KEYS, THEMES, Settings, canvas_size, key_rects, normalize_key

TRANSPARENT = "#010203"  # Windows transparentcolor key


class KeyVisualizer:
    def __init__(self) -> None:
        self.settings = Settings.load()
        self.pressed: set[str] = set()
        self.root = tk.Tk()
        self.root.title("Free Key Visualizer")
        self._build_panel()
        self._build_overlay()
        self._bind_local_keys()
        self._start_global_listener()
        self.redraw()

    # -- windows ---------------------------------------------------------
    def _build_overlay(self) -> None:
        self.overlay = tk.Toplevel(self.root)
        self.overlay.overrideredirect(True)
        if self.settings.always_on_top:
            self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", self.settings.opacity)
        if sys.platform.startswith("win"):
            self.overlay.configure(bg=TRANSPARENT)
            self.overlay.attributes("-transparentcolor", TRANSPARENT)
            self._click_through()
        w, h = canvas_size(self.settings.scale, self.settings.show_mouse)
        self.canvas = tk.Canvas(self.overlay, width=w, height=h,
                                highlightthickness=0,
                                bg=TRANSPARENT if sys.platform.startswith("win")
                                else self.settings.colors()["background"])
        self.canvas.pack()
        # drag the overlay with the left mouse button on empty areas
        self.canvas.bind("<ButtonPress-1>", self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag_move)

    def _click_through(self) -> None:
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.overlay.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20)
        except Exception:
            pass

    def _drag_start(self, event: tk.Event) -> None:
        self._drag = (event.x_root - self.overlay.winfo_x(),
                      event.y_root - self.overlay.winfo_y())

    def _drag_move(self, event: tk.Event) -> None:
        dx, dy = self._drag
        self.overlay.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _build_panel(self) -> None:
        s = self.settings
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Free Key Visualizer",
                  font=("Segoe UI", 14, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text="Theme").grid(row=1, column=0, sticky="w", pady=4)
        self.theme_var = tk.StringVar(value=s.theme)
        box = ttk.Combobox(frame, textvariable=self.theme_var,
                           values=list(THEMES), state="readonly", width=18)
        box.grid(row=1, column=1, sticky="e")
        box.bind("<<ComboboxSelected>>", lambda _e: self._apply(theme=self.theme_var.get()))

        ttk.Label(frame, text="Opacity").grid(row=2, column=0, sticky="w")
        self.opacity_var = tk.DoubleVar(value=s.opacity)
        ttk.Scale(frame, from_=0.2, to=1.0, variable=self.opacity_var,
                  command=lambda _v: self._apply(opacity=self.opacity_var.get())
                  ).grid(row=2, column=1, sticky="ew")
        ttk.Label(frame, text="Size").grid(row=3, column=0, sticky="w")
        self.scale_var = tk.DoubleVar(value=s.scale)
        ttk.Scale(frame, from_=0.5, to=2.0, variable=self.scale_var,
                  command=lambda _v: self._apply(scale=self.scale_var.get(), resize=True)
                  ).grid(row=3, column=1, sticky="ew")

        self.mouse_var = tk.BooleanVar(value=s.show_mouse)
        ttk.Checkbutton(frame, text="Show mouse buttons", variable=self.mouse_var,
                        command=lambda: self._apply(show_mouse=self.mouse_var.get(), resize=True)
                        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=4)

        ttk.Label(frame, text="Custom colors").grid(row=5, column=0, sticky="w", pady=(8, 2))
        labels = {"background": "Background", "key": "Key", "active": "Pressed",
                  "text": "Text", "key_border": "Border"}
        for i, (name, label) in enumerate(labels.items()):
            ttk.Button(frame, text=label,
                       command=lambda n=name: self._pick_color(n)
                       ).grid(row=6 + i // 3, column=i % 3, padx=2, pady=2, sticky="ew")
        ttk.Button(frame, text="Reset colors",
                   command=lambda: self._apply(custom_colors={})
                   ).grid(row=8, column=0, columnspan=2, pady=6, sticky="ew")
        ttk.Label(frame, text="F8 hide/show overlay · F9 next theme\n"
                              "Install pynput for global capture in-game.",
                  foreground="#666").grid(row=9, column=0, columnspan=2, sticky="w")

    # -- settings --------------------------------------------------------
    def _apply(self, resize: bool = False, **changes) -> None:
        for name, value in changes.items():
            setattr(self.settings, name, value)
        self.settings.validated().save()
        self.overlay.attributes("-alpha", self.settings.opacity)
        if resize:
            w, h = canvas_size(self.settings.scale, self.settings.show_mouse)
            self.canvas.configure(width=w, height=h)
        self.redraw()

    def _pick_color(self, name: str) -> None:
        current = self.settings.colors()[name]
        _rgb, chosen = colorchooser.askcolor(color=current, title=f"Pick {name} color")
        if chosen:
            colors = dict(self.settings.custom_colors)
            colors[name] = chosen
            self._apply(custom_colors=colors)

    def _next_theme(self) -> None:
        names = list(THEMES)
        nxt = names[(names.index(self.settings.theme) + 1) % len(names)]
        self.theme_var.set(nxt)
        self._apply(theme=nxt)

    # -- drawing ---------------------------------------------------------
    def redraw(self) -> None:
        colors = self.settings.colors()
        self.canvas.delete("all")
        if not sys.platform.startswith("win"):
            self.canvas.configure(bg=colors["background"])
        font_size = max(9, int(15 * self.settings.scale))
        for key_id, (x1, y1, x2, y2) in key_rects(
                self.settings.scale, show_mouse=self.settings.show_mouse).items():
            active = key_id in self.pressed
            self.canvas.create_rectangle(
                x1, y1, x2, y2, width=2,
                fill=colors["active"] if active else colors["key"],
                outline=colors["key_border"])
            self.canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2, text=KEYS[key_id],
                fill=colors["active_text"] if active else colors["text"],
                font=("Segoe UI", font_size, "bold"))

    # -- input -----------------------------------------------------------
    def _set_pressed(self, key_id: str | None, down: bool) -> None:
        if not key_id:
            return
        if down:
            self.pressed.add(key_id)
        else:
            self.pressed.discard(key_id)
        self.root.after(0, self.redraw)

    def _flash(self, key_id: str) -> None:
        self._set_pressed(key_id, True)
        self.root.after(140, lambda: self._set_pressed(key_id, False))

    def _bind_local_keys(self) -> None:
        self.root.bind("<KeyPress>", lambda e: self._local(e, True))
        self.root.bind("<KeyRelease>", lambda e: self._local(e, False))

    def _local(self, event: tk.Event, down: bool) -> None:
        if down and event.keysym == "F8":
            self._toggle_overlay()
        elif down and event.keysym == "F9":
            self._next_theme()
        else:
            self._set_pressed(normalize_key(event.keysym), down)

    def _toggle_overlay(self) -> None:
        if self.overlay.state() == "withdrawn":
            self.overlay.deiconify()
        else:
            self.overlay.withdraw()

    def _start_global_listener(self) -> None:
        try:
            from pynput import keyboard, mouse
        except ImportError:
            return  # local-focus mode; README explains the optional install

        def on_press(key):
            name = getattr(key, "char", None) or getattr(key, "name", "")
            if name == "f8":
                self.root.after(0, self._toggle_overlay)
            elif name == "f9":
                self.root.after(0, self._next_theme)
            else:
                self._set_pressed(normalize_key(str(name)), True)

        def on_release(key):
            name = getattr(key, "char", None) or getattr(key, "name", "")
            self._set_pressed(normalize_key(str(name)), False)

        def on_click(_x, _y, button, pressed):
            mapping = {"left": "mouse_left", "right": "mouse_right",
                       "middle": "mouse_middle"}
            self._set_pressed(mapping.get(button.name), pressed)

        def on_scroll(_x, _y, _dx, dy):
            self.root.after(0, lambda: self._flash("scroll_up" if dy > 0 else "scroll_down"))

        keyboard.Listener(on_press=on_press, on_release=on_release, daemon=True).start()
        mouse.Listener(on_click=on_click, on_scroll=on_scroll, daemon=True).start()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    KeyVisualizer().run()


if __name__ == "__main__":
    main()
