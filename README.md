# Free Key Visualizer — Key Overlay for Streamers & Gamers

**Free key visualizer overlay in Python** that shows your **WASD, Space, Shift,
Ctrl and mouse buttons** live on stream. Built for **OBS**, Twitch, YouTube and
TikTok LIVE creators who want a clean **key overlay / input overlay** without
paying for one.

No account, no ads, no watermark. Just run it, pick a theme, and play.

## Features

- 🎮 **WASD + Space + Shift + Ctrl** keys, plus **LMB / RMB / MMB** and scroll
- 🎨 **Themes included:** Neon, Minimal, Retro and Streamer Pink
- 🌈 **Custom colors** for background, keys, pressed keys, text and borders
- 🔍 Adjustable **size and opacity**, drag the overlay anywhere on screen
- 🖱️ Optional mouse display, always-on-top transparent overlay (Windows)
- ⌨️ **F8** hide/show overlay · **F9** switch theme
- 💾 Settings saved automatically
- 🐍 Pure Python + tkinter — **zero mandatory dependencies**

## Quick start

```bash
git clone https://github.com/yxvsef/free-key-visualizer.git
cd free-key-visualizer
python main.py
```

For **global key capture while gaming** (recommended for streamers), install
the optional listener:

```bash
pip install pynput
python main.py
```

Without `pynput`, keys register while the control panel has focus — handy for
testing themes and colors.

## Use it in OBS

1. Run the app and position the overlay where you want it.
2. In OBS add a **Window Capture** source and select the overlay window, or
   capture your display and crop to the keys.
3. Match the theme to your stream branding with the custom color pickers.

## Keywords

key visualizer · key overlay · input overlay · WASD overlay · streamer tools ·
OBS overlay · keyboard overlay · mouse overlay · Python gaming tool · free
stream overlay

## Contributing

Issues and pull requests welcome: new themes, extra keys (Q/E/R/F, numbers),
gamepad support and translations are great first contributions.

## License

MIT — free to use, modify and share.
