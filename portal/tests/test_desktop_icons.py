# SPDX-License-Identifier: GPL-3.0-or-later
import re
from pathlib import Path

from bazzite_console_portal import desktop_icons

APPS = Path(__file__).resolve().parents[2] / "apps"


def menu_with(tmp_path, *names):
    menu = tmp_path / "applications"
    menu.mkdir()
    for name in names:
        (menu / name).write_text(f"[Desktop Entry]\nName={name}\n")
    return menu


def test_add_and_remove_only_the_apps_icons(tmp_path, desktop):
    menu = menu_with(tmp_path, "bazzite-console-suite.desktop", "ps5-hdmi-cec.desktop", "ps5-cu-unlock.desktop",
                     "firefox.desktop")
    (desktop / "bazzite-console-suite.desktop").write_text("portal")
    (desktop / "notes.desktop").write_text("mine")
    assert desktop_icons.add(desktop, menu) == ["ps5-cu-unlock.desktop", "ps5-hdmi-cec.desktop"]
    icon = desktop / "ps5-hdmi-cec.desktop"
    assert icon.read_text() == (menu / "ps5-hdmi-cec.desktop").read_text() and icon.stat().st_mode & 0o111
    assert desktop_icons.add(desktop, menu) == []                                   # already there
    assert desktop_icons.remove(desktop, menu) == ["ps5-cu-unlock.desktop", "ps5-hdmi-cec.desktop"]
    assert sorted(p.name for p in desktop.iterdir()) == ["bazzite-console-suite.desktop", "notes.desktop"]


def test_an_icon_without_a_menu_entry_is_not_the_suites(tmp_path, desktop):
    menu = menu_with(tmp_path)
    (desktop / "ps5-something-else.desktop").write_text("not installed by the suite")
    assert desktop_icons.remove(desktop, menu) == [] and (desktop / "ps5-something-else.desktop").exists()


def test_no_menu_or_desktop_folder(tmp_path):
    assert desktop_icons.launchers(tmp_path / "none") == []
    assert desktop_icons.add(tmp_path / "no-desktop", menu_with(tmp_path, "ps5-hdmi-cec.desktop")) == []


def test_remove_leaves_the_shortcuts_the_user_chose(tmp_path, desktop):
    menu = menu_with(tmp_path, "ps5-cec-manager.desktop", "ps5-cu-unlock.desktop")
    desktop_icons.add(desktop, menu)
    assert desktop_icons.remove(desktop, menu, ("ps5-cec-manager.desktop",)) == ["ps5-cu-unlock.desktop"]
    assert [p.name for p in desktop.iterdir()] == ["ps5-cec-manager.desktop"]


def test_a_shortcut_is_the_menu_entry_that_starts_the_tiles_program(tmp_path, desktop, monkeypatch):
    """Found by the Exec line, as the entry's name may differ from the launcher's (owner, 02-12-2026). A quickfix's
    tile gets a copy that passes its argument, under its own name."""
    monkeypatch.setattr(desktop_icons.shutil, "which", lambda name: None)
    menu = tmp_path / "applications"
    menu.mkdir()
    home = Path.home()
    (menu / "ps5-cu-bisect.desktop").write_text(
        f"[Desktop Entry]\nName=PS5 CU Unlock\nExec={home}/.local/bin/ps5-bisect-gui\n")
    (menu / "ps5-quickfix.desktop").write_text(
        f"[Desktop Entry]\nName=PS5 Quickfix\nGenericName=PS5 Quickfix\nExec={home}/.local/bin/ps5-quickfix\n")
    name, text = desktop_icons.shortcut("~/.local/bin/ps5-bisect-gui", menu)
    assert name == "ps5-cu-bisect.desktop" and text == (menu / name).read_text()
    name, text = desktop_icons.shortcut("~/.local/bin/ps5-quickfix mangohud", menu)
    assert name == "ps5-quickfix-mangohud.desktop"
    assert f"Exec={home}/.local/bin/ps5-quickfix mangohud" in text
    icon = desktop_icons.add_shortcut(desktop, name, text, "MangoHud Config")
    assert icon == desktop / name and icon.stat().st_mode & 0o111
    lines = icon.read_text().splitlines()
    assert "Name=MangoHud Config" in lines and "GenericName=PS5 Quickfix" in lines
    assert desktop_icons.shortcut("~/.local/bin/ps5-not-installed", menu) is None


def test_every_installers_menu_entry_is_known():
    """A new app whose menu entry is not ps5-*.desktop needs adding to OTHERS, or its Desktop icon stays."""
    for installer in sorted(APPS.glob("*/install.sh")):
        app_id = re.search(r'^APP_ID="([^"]+)"', installer.read_text(encoding="utf-8"), re.M)
        if app_id is None:
            continue
        name = f"{app_id[1]}.desktop"
        assert Path(name).match(desktop_icons.PATTERN) or name in desktop_icons.OTHERS, installer
