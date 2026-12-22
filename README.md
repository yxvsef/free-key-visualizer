# KeyForge — Keystroke & Mouse Overlay for Streamers and Gamers

**KeyForge is a free key visualizer and input overlay for streamers:**
show your keys and mouse live on stream — WASD, combos, clicks and
scroll — with animated keycap pills, 26 themes, an APM meter and OBS
support. Built for Twitch, YouTube and TikTok LIVE creators who want a
clean **keystroke overlay** that uses almost no RAM next to the game.

![KeyForge keystroke and mouse overlay](preview.png)

> KeyForge v2.3.0 — formerly *Free Key Visualizer*. Same app, new name:
> your settings, profiles and licence carry over automatically.

## Download (Windows, no Python needed)

**[⬇ Download KeyForge.exe](https://github.com/yxvsef/free-key-visualizer/releases/latest)**
— one file, double-click and it runs. No Python, no installer, global
key/mouse capture included. Windows may show a SmartScreen warning the
first time (the .exe is not code-signed yet): click **More info → Run
anyway**.

Prefer the source? See [Run it](#run-it) below.

## Features

- **Animated key pills** — Pop, Slide, Fade or Bounce entry, smooth fade-out,
  shortcut captions (`Ctrl+S` → “Save”)
- **Mouse visualization** — LMB / RMB / MMB / side buttons and scroll
- **3 layouts** — pill trail, WASD cluster with mouse, full keyboard + mouse
- **26 themes with real keycap materials** — Realistic Black, Solid White,
  Glass Frost, Isometric, Vintage Cream, Old Typewriter, 1984 Beige,
  Carbon Fiber, Brushed Steel, Walnut Wood, White Marble, Leather Brown,
  PBT Pastel, SA Sculpted… every texture drawn in code, zero image assets,
  plus fully custom colors
- **Keycap finish switch** — Auto / Flat / Solid / Glass / Isometric /
  Realistic on top of any theme's colours, modifier legends with symbols
  (`ctrl ⌃`, `shift ⇧`) like a real keyboard
- **APM meter + session stats** — actions per minute, top keys, heatmap
- **Filters & privacy** — hotkeys-only mode, per-key blacklist, privacy mode
  that masks letters/digits while typing passwords
- **Profiles per game** — theme/layout per profile, F9 to cycle,
  auto-switch by foreground window
- **OBS ready** — chroma-key green background, or a transparent
  **Browser Source** served locally (`http://127.0.0.1:8766/`)
- **Share codes** — export/import a whole style as one short code
- **Featherweight** — zero mandatory dependencies, no redraws while idle,
  keystrokes never leave your PC

## KeyForge Free vs Pro

Free is the real tool, forever: overlay, mouse, animations, 8 themes
(including Realistic Black and Solid White),
WASD layout, captions, profiles and OBS chroma key. **KeyForge Pro**
(**€4.95 once**, one-time payment, no subscription) adds all 26 themes
+ custom colors + Glass/Isometric/Realistic finishes, the keyboard
layout, unlimited captions/profiles, auto-switching profiles, the OBS
Browser Source, cursor ripple and the heatmap.

**Get KeyForge Pro: [Polar checkout](https://buy.polar.sh/polar_cl_ggEeELrajDnb9587FBjAtKMaNoPMG0UVMlKxo4ZGw9s)**
(checkout via Polar). There is no free trial: Pro is paid only.
Pro is activated with the licence key you get by email after buying:
one payment, up to 3 devices, works offline between background checks,
and you can deactivate a device from the Pro tab.

> **Status (v2.3.0, not yet published):** Polar checkout and licence
> activation are configured for the `yxvssef` organization. The free
> version is fully usable without buying anything.

## Licences & updates

The **About** tab in the app explains this too, with links to the
author ([yxvsef](https://github.com/yxvsef) ·
[yxvssef.com](https://yxvssef.com)), to the
[Polar checkout](https://buy.polar.sh/polar_cl_ggEeELrajDnb9587FBjAtKMaNoPMG0UVMlKxo4ZGw9s) and to the source repository.

- **Licence:** €4.95 one-time payment via Polar
  ([Polar checkout](https://buy.polar.sh/polar_cl_ggEeELrajDnb9587FBjAtKMaNoPMG0UVMlKxo4ZGw9s)), key delivered by
  email. Paste it on the Pro tab and activate — the first activation
  needs internet, once. One key covers up to 3 devices; deactivating a
  device frees its slot. After activation Pro works offline for
  14 days after the last successful online check, and the app
  re-checks in the background at launch when the last check is more
  than a day old. There is no trial version of Pro.
- **Updates are free for everyone, Pro included.** You never pay
  again and your licence key keeps working in the new version.
  Settings, profiles and licence activation live in
  `~/.keyforge.json` in your home folder, separate from the app files,
  so updating keeps them (a pre-rename `~/.free-key-visualizer.json`
  is picked up automatically). **About → Check for updates** asks
  GitHub whether a newer release exists; nothing is downloaded or
  installed automatically — you open the release page and download it
  yourself.

## Run it

```bash
python main.py            # zero dependencies
pip install pynput        # optional: global key/mouse capture
python main.py
# or, installed as a package:
pip install .
keyforge
```

Without `pynput`, keys register while the panel has focus — hit **Demo**
to see everything move. **F8** toggles the overlay window, **F9** cycles
profiles.

## OBS setup

- **Chroma key (free):** enable it in the OBS tab → show overlay →
  OBS Window Capture → Chroma Key filter (green).
- **Browser Source (Pro):** start the server in the OBS tab → OBS
  Sources → Browser → paste the local URL (900×260, transparent).

## Privacy

Keystrokes are processed locally — no telemetry, no uploads, and the
Browser Source binds to `127.0.0.1` only. The app makes network calls
only for the Pro licence check (when you activate, and then in the
background at launch when the last check is over a day old, it sends
your licence key and a device label to Polar) and when you click
**Check for updates** on the About tab (a read-only request to
GitHub's public releases API). Otherwise it stays offline.

MIT licensed. Not affiliated with any game or platform.

---

*KeyForge — free key visualizer, keystroke overlay, WASD overlay and
input overlay for Twitch, YouTube, TikTok LIVE and OBS streamers and
gamers, with animated keycaps, mouse visualization, APM meter,
per-game profiles and an OBS Browser Source. By
[yxvsef](https://github.com/yxvsef) · [yxvssef.com](https://yxvssef.com).*

## Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

- **Authors / committers:** [yxvsef](https://github.com/yxvsef) (maintainer)
- **Reviewers:** [yxvsef](https://github.com/yxvsef) (maintainer)
- **Approvers:** [yxvsef](https://github.com/yxvsef) (maintainer)

**Privacy policy:** This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. Keystrokes are processed locally; the app only makes network calls for the Pro licence check and when the user clicks **Check for updates**, as described in the Privacy section above.
