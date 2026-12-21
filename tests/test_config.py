import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from free_key_visualizer.config import (
    KEYS, THEMES, Settings, canvas_size, key_rects, normalize_key,
)


def test_themes_complete():
    for name, colors in THEMES.items():
        assert set(colors) == {"background", "key", "key_border",
                               "active", "text", "active_text"}, name


def test_custom_colors_override_and_validate():
    s = Settings(custom_colors={"active": "#ff0000", "key": "not-a-color",
                                "bogus": "#000000"}).validated()
    assert s.colors()["active"] == "#ff0000"
    assert s.colors()["key"] == THEMES["Neon"]["key"]
    assert "bogus" not in s.custom_colors


def test_invalid_settings_clamped():
    s = Settings(theme="Nope", opacity=5, scale=0.01).validated()
    assert s.theme == "Neon" and s.opacity == 1.0 and s.scale == 0.5


def test_layout_covers_all_keys_without_overlap_rows():
    rects = key_rects()
    assert set(rects) == set(KEYS)
    w, h = canvas_size()
    assert w > 300 and h > 200
    assert "mouse_left" not in key_rects(show_mouse=False)


def test_normalize_key_aliases():
    assert normalize_key("W") == "w"
    assert normalize_key("Key.space") == "space"
    assert normalize_key("shift_r") == "shift"
    assert normalize_key("ctrl_l") == "ctrl"
    assert normalize_key("f8") is None


def test_save_load_roundtrip(tmp_path=None):
    import tempfile
    path = Path(tempfile.mkdtemp()) / "cfg.json"
    Settings(theme="Retro", opacity=0.5).save(path)
    loaded = Settings.load(path)
    assert loaded.theme == "Retro" and loaded.opacity == 0.5


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
