# SPDX-License-Identifier: GPL-3.0-or-later

"""KDE's share list for a file (owner, 29-11-2026: a share symbol that opens the ways to share, as on a phone). The
list is KDE's Purpose: Google Drive, email, a phone through KDE Connect, Bluetooth and whatever else the system has.

This app's PyQt6 brings its own Qt, which can't load KDE's libraries. So the list runs in plasmawindowed, Plasma's
window for a widget, from a small widget package this module writes to the cache. Nothing is installed in Plasma:
plasmawindowed finds the package through XDG_DATA_DIRS. When the system has no plasmawindowed or no Purpose, the
window opens the file's folder instead. No Qt here."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from . import APP_NAME
from .results import MIME

WIDGET_ID = "ps5-cores-bisect-share"

MAIN_QML = """\
// SPDX-License-Identifier: GPL-3.0-or-later
// Written by {app} each time it shares a file.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.purpose as Purpose

PlasmoidItem {{
    // As high as its rows, with a margin between them and the window's edge (owner, 29-11-2026).
    fullRepresentation: ColumnLayout {{
        id: page
        spacing: 12
        // plasmawindowed opens the window at 500 x 500 whatever the widget asks, so its height is held here.
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && page.implicitHeight > 0
            property: "minimumHeight"
            value: Math.ceil(page.implicitHeight)
        }}
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && page.implicitHeight > 0
            property: "maximumHeight"
            value: Math.ceil(page.implicitHeight)
        }}
        Label {{
            Layout.fillWidth: true
            Layout.topMargin: 16
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            wrapMode: Text.Wrap
            text: {heading}
        }}
        Purpose.AlternativesView {{
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.bottomMargin: 16
            pluginType: "Export"
            inputData: {{ "urls": [{url}], "mimeType": {mime} }}
            onFinished: (output, error, message) => {{
                if (error === 0)
                    page.Window.window.close()
                else
                    status.text = message
            }}
        }}
        Label {{
            id: status
            Layout.fillWidth: true
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.bottomMargin: 16
            visible: text !== ""
            wrapMode: Text.Wrap
            color: "#e05050"
        }}
    }}
}}
"""


def qml_dir() -> Path | None:
    """The system Qt's QML folder, as its qtpaths says."""
    for tool in ("qtpaths6", "qtpaths"):
        if shutil.which(tool):
            try:
                out = subprocess.run([tool, "--query", "QT_INSTALL_QML"], capture_output=True, text=True,
                                     timeout=5).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                continue
            if out:
                return Path(out)
    return None


def available() -> bool:
    """plasmawindowed and KDE's Purpose for QML are on the system."""
    folder = qml_dir()
    return bool(shutil.which("plasmawindowed")) and folder is not None and (folder / "org/kde/purpose").is_dir()


def write_widget(file: Path, root: Path) -> Path:
    """Writes the widget package that shares *file* under root/plasma/plasmoids and returns root."""
    package = root / "plasma" / "plasmoids" / WIDGET_ID
    (package / "contents" / "ui").mkdir(parents=True, exist_ok=True)
    meta = {"KPlugin": {"Id": WIDGET_ID, "Name": f"{APP_NAME} · Share", "Icon": "emblem-shared-symbolic"},
            "KPackageStructure": "Plasma/Applet", "X-Plasma-API-Minimum-Version": "6.0"}
    (package / "metadata.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    (package / "contents" / "ui" / "main.qml").write_text(MAIN_QML.format(
        app=APP_NAME, heading=json.dumps(f"Share {file.name} with:"), url=json.dumps(file.as_uri()),
        mime=json.dumps(MIME)))
    return root


def command(file: Path, root: Path, env: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    """The command and environment that open the share list for *file*. The package's folder goes first in
    XDG_DATA_DIRS, before the system's own."""
    write_widget(file, root)
    env = dict(os.environ if env is None else env)
    env["XDG_DATA_DIRS"] = os.pathsep.join([str(root), env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"])
    return ["plasmawindowed", WIDGET_ID], env
