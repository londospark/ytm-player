"""Tests for the Omarchy desktop theme loader and live reload."""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest
from textual.theme import Theme

from ytm_player.app._app import YTMPlayerApp
from ytm_player.ui import omarchy


def _palette(**overrides):
    data = {
        "mode": "dark",
        "accent": "#CD950C",
        "selection": "#703419",
        "muted": "#5B4D3C",
        "background": "#161616",
        "dark_background": "#0C0C0C",
        "darker_background": "#050505",
        "lighter_background": "#262626",
        "foreground": "#A08563",
        "dark_foreground": "#7D7D7D",
        "light_foreground": "#CDAA7D",
        "bright_foreground": "#DAB98F",
        "red": "#C04047",
        "yellow": "#CD950C",
        "orange": "#CC5735",
        "green": "#6B8E23",
        "cyan": "#478980",
        "blue": "#4F7A98",
        "magenta": "#A8508A",
        "brown": "#5B4D3C",
    }
    data.update(overrides)
    return data


def test_maps_omarchy_palette_to_textual_theme():
    theme = omarchy.theme_from_omarchy_colors(_palette())

    assert theme is not None
    assert theme.name == omarchy.OMARCHY_THEME_NAME
    assert theme.primary == "#CD950C"
    assert theme.accent == "#CD950C"
    assert theme.background == "#161616"
    assert theme.foreground == "#A08563"
    assert theme.surface == "#262626"
    assert theme.secondary == "#7D7D7D"
    assert theme.success == "#6B8E23"
    assert theme.warning == "#CD950C"
    assert theme.error == "#C04047"
    assert theme.dark is True
    assert theme.variables["playback-bar-bg"] == "#262626"
    assert theme.variables["selected-item"] == "#703419"
    assert theme.variables["text-muted"] == "#7D7D7D"
    assert theme.variables["border"] == "#5B4D3C"
    assert theme.variables["progress-filled"] == "#CD950C"
    assert theme.variables["lyrics-current"] == "#CD950C"


def test_light_mode_sets_dark_false():
    theme = omarchy.theme_from_omarchy_colors(_palette(mode="light"))

    assert theme is not None
    assert theme.dark is False


def test_missing_optional_colors_fall_back():
    data = {
        "background": "#1e1e2e",
        "foreground": "#cdd6f4",
        "blue": "#89b4fa",
        "green": "#a6e3a1",
        "yellow": "#f9e2af",
        "red": "#f38ba8",
    }

    theme = omarchy.theme_from_omarchy_colors(data)

    assert theme is not None
    assert theme.primary == "#89b4fa"
    assert theme.surface == "#1e1e2e"
    assert theme.secondary == "#cdd6f4"
    assert theme.variables["selected-item"] == "#1e1e2e"
    assert theme.variables["progress-empty"] == "#cdd6f4"


def test_palette_without_required_colors_is_rejected():
    assert omarchy.theme_from_omarchy_colors({"accent": "#ffffff"}) is None
    assert (
        omarchy.theme_from_omarchy_colors(
            {"background": "not-a-color", "foreground": "#ffffff", "accent": "#ffffff"}
        )
        is None
    )


def test_load_omarchy_theme_reads_file(tmp_path):
    path = tmp_path / "colors.toml"
    path.write_text(
        'mode = "dark"\nbackground = "#111111"\nforeground = "#eeeeee"\naccent = "#ff8800"\n',
        encoding="utf-8",
    )

    theme = omarchy.load_omarchy_theme(path)

    assert theme is not None
    assert theme.background == "#111111"
    assert theme.primary == "#ff8800"


def test_load_omarchy_theme_handles_missing_and_corrupt_files(tmp_path):
    assert omarchy.load_omarchy_theme(tmp_path / "missing.toml") is None
    bad = tmp_path / "colors.toml"
    bad.write_text("background = [unterminated", encoding="utf-8")
    assert omarchy.load_omarchy_theme(bad) is None


def test_finds_colors_under_xdg_state_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    colors = tmp_path / "omarchy" / "current" / "theme" / "colors.toml"
    colors.parent.mkdir(parents=True)
    colors.write_text("[broken", encoding="utf-8")

    assert omarchy.omarchy_colors_file() == colors
    token = omarchy.omarchy_theme_token()
    assert token is not None and token[0] == str(colors)

    bumped = colors.stat().st_mtime_ns + 10_000_000
    os.utime(colors, ns=(bumped, bumped))
    assert omarchy.omarchy_theme_token() != token


def test_theme_token_is_none_without_omarchy(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    assert omarchy.omarchy_colors_file() is None
    assert omarchy.omarchy_theme_token() is None


def _configured_app(monkeypatch, theme_name: str, loaded: Theme | None):
    from ytm_player.config.settings import Settings

    settings = Settings()
    settings.ui.theme = theme_name
    monkeypatch.setattr("ytm_player.app._app.get_settings", lambda: settings)
    monkeypatch.setattr("ytm_player.app._app.get_keymap", MagicMock())
    monkeypatch.setattr("ytm_player.app._app.get_theme", MagicMock())
    monkeypatch.setattr("ytm_player.app._app.load_omarchy_theme", lambda: loaded)
    monkeypatch.setattr("ytm_player.app._app.omarchy_theme_token", lambda: ("token", 1, 2))
    return YTMPlayerApp()


def test_app_registers_and_selects_omarchy_theme(monkeypatch):
    fake = Theme(
        name=omarchy.OMARCHY_THEME_NAME,
        primary="#112233",
        background="#000000",
        foreground="#ffffff",
    )

    app = _configured_app(monkeypatch, omarchy.OMARCHY_THEME_NAME, fake)

    assert app.theme == omarchy.OMARCHY_THEME_NAME
    registered = app.get_theme(omarchy.OMARCHY_THEME_NAME)
    assert registered is not None
    assert registered.primary == "#112233"


def test_app_falls_back_when_omarchy_palette_is_absent(monkeypatch):
    app = _configured_app(monkeypatch, omarchy.OMARCHY_THEME_NAME, None)

    assert app.theme == "ytm-dark"


def test_check_omarchy_theme_reloads_and_refreshes(monkeypatch):
    old = Theme(name=omarchy.OMARCHY_THEME_NAME, primary="#111111")
    new = Theme(name=omarchy.OMARCHY_THEME_NAME, primary="#222222")
    monkeypatch.setattr("ytm_player.app._app.omarchy_theme_token", lambda: ("token", 2, 3))
    monkeypatch.setattr("ytm_player.app._app.load_omarchy_theme", lambda: new)
    host = MagicMock(theme=omarchy.OMARCHY_THEME_NAME, _omarchy_theme_token=("token", 1, 3))

    YTMPlayerApp._check_omarchy_theme(host)

    host.register_theme.assert_called_once_with(new)
    host._watch_theme.assert_called_once_with(omarchy.OMARCHY_THEME_NAME)
    host.watch_theme.assert_called_once_with(omarchy.OMARCHY_THEME_NAME)
    assert host._omarchy_theme_token == ("token", 2, 3)
    assert old.primary != new.primary


def test_check_omarchy_theme_ignores_unchanged_palette(monkeypatch):
    monkeypatch.setattr("ytm_player.app._app.omarchy_theme_token", lambda: ("token", 1, 3))
    monkeypatch.setattr(
        "ytm_player.app._app.load_omarchy_theme",
        lambda: pytest.fail("should not reload an unchanged palette"),
    )
    host = MagicMock(theme=omarchy.OMARCHY_THEME_NAME, _omarchy_theme_token=("token", 1, 3))

    YTMPlayerApp._check_omarchy_theme(host)

    host.register_theme.assert_not_called()
    host.watch_theme.assert_not_called()
