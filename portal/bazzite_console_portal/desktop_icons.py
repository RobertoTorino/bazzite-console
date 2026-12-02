# SPDX-License-Identifier: GPL-3.0-or-later
"""The apps' icons on the Desktop, which the user switches on or off in the portal (the "Icons on Desktop" pill).

Every app's installer writes an app menu entry, ~/.local/share/applications/ps5-*.desktop (or one of OTHERS), and
by default the same file on the Desktop. The portal starts every app, so the Desktop icons are optional: switched off, the portal removes
the Desktop copies of the suite's menu entries; switched on, it copies every installed app's menu entry there. Only
files named like a suite menu entry are touched, and never the portal's own icon. The menu entries always stay: the
app menu, KDE's search and Steam's "Add a Non-Steam Game" list find the apps through them.

A right click on a tile offers "Shortcut to Desktop" (owner, 02-12-2026): one app's icon on the Desktop, whichever
way the pill is. It is the app's menu entry, found by the program its Exec line starts. A quickfix's tile gets a
copy of its app's entry that opens the quickfix. The portal remembers these, and switched off it leaves them."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from bazzite_console_core.platform import data_home

PORTAL = "bazzite-console-suite.desktop"
PATTERN = "ps5-*.desktop"
OTHERS: tuple[str, ...] = ()                    # apps not ps5-*: none in this suite


def desktop_dir() -> Path:
    """The user's Desktop folder (xdg-user-dir: it may be translated or moved), else ~/Desktop."""
    try:
        done = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5)
        found = done.stdout.strip()
        if done.returncode == 0 and found and Path(found) != Path.home():
            return Path(found)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.home() / "Desktop"


def menu_dir() -> Path:
    return data_home() / "applications"


def launchers(menu: Path) -> list[Path]:
    """The installed apps' menu entries, the portal's own left out."""
    if not menu.is_dir():
        return []
    found = set(menu.glob(PATTERN)) | {menu / name for name in OTHERS}
    return sorted(p for p in found if p.name != PORTAL and p.is_file())


def on_desktop(desktop: Path, menu: Path) -> list[Path]:
    """The apps' icons on the Desktop now."""
    return [desktop / p.name for p in launchers(menu) if (desktop / p.name).is_file()]


def remove(desktop: Path, menu: Path, keep: tuple[str, ...] = ()) -> list[str]:
    """Removes the apps' icons from the Desktop, those named in *keep* (the shortcuts the user chose) left."""
    removed = []
    for icon in on_desktop(desktop, menu):
        if icon.name in keep:
            continue
        icon.unlink(missing_ok=True)
        removed.append(icon.name)
    return removed


def add(desktop: Path, menu: Path) -> list[str]:
    """Copies every app's menu entry to the Desktop, as the installers do: executable, and trusted for GNOME."""
    if not desktop.is_dir():
        return []
    gio = shutil.which("gio")
    added = []
    for entry in launchers(menu):
        icon = desktop / entry.name
        if icon.is_file():
            continue
        _place(entry.read_text(encoding="utf-8"), icon, gio)
        added.append(icon.name)
    return added


def _place(text: str, icon: Path, gio: str | None) -> None:
    """A launcher on the Desktop, as the installers write one: executable, and trusted for GNOME."""
    icon.write_text(text, encoding="utf-8")
    icon.chmod(0o755)                           # KDE and GNOME only start Desktop launchers that are executable
    if gio:
        subprocess.run([gio, "set", str(icon), "metadata::trusted", "true"], capture_output=True, check=False)


def _exec(entry: Path) -> list[str]:
    """The program and arguments of a menu entry's Exec line; none when it has none."""
    for line in entry.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Exec="):
            try:
                return shlex.split(line.removeprefix("Exec="))
            except ValueError:
                return []
    return []


def shortcut(command: str, menu: Path) -> tuple[str, str] | None:
    """For a tile's launch *command*: the file name of its shortcut on the Desktop and the launcher's text, or None
    when no installed app's menu entry starts its program. A command with arguments (a quickfix) gets a copy of the
    entry that passes them, named after the entry and the first argument."""
    argv = [os.path.expanduser(part) for part in shlex.split(command)]
    if not argv:
        return None
    for entry in launchers(menu):
        if _exec(entry)[:1] != argv[:1]:
            continue
        text = entry.read_text(encoding="utf-8")
        if len(argv) == 1:
            return entry.name, text
        lines = [f"Exec={shlex.join(argv)}" if line.startswith("Exec=") else line for line in text.splitlines()]
        return f"{entry.stem}-{argv[1]}.desktop", "\n".join(lines) + "\n"
    return None


def add_shortcut(desktop: Path, name: str, text: str, title: str = "") -> Path:
    """One app's icon on the Desktop: *text* as *name*, with *title* as its Name= when given. OSError when the
    Desktop cannot be written."""
    if title:
        text = "".join(f"Name={title}\n" if line.startswith("Name=") else line
                       for line in text.splitlines(keepends=True))
    icon = desktop / name
    _place(text, icon, shutil.which("gio"))
    return icon
