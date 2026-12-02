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

WIDGET_ID = "ps5-cu-bisect-share"
DRIVE_PLUGIN = "purpose_gdrive"                 # Google Drive in KDE's share list (kio-gdrive)
DRIVE_URL = "https://drive.google.com/drive/my-drive"
# The trial design's colors (owner, 02-12-2026: black, silver text), here so the share window needs no Qt import.
# design.py builds the window's theme from them.
WINDOW, TEXT, EDGE, BUTTON, BUTTON_DOWN = "#000000", "#c0c0c0", "#3a3a3a", "#1a1a1a", "#0a0a0a"

MAIN_QML = """\
// SPDX-License-Identifier: GPL-3.0-or-later
// Written by {app} each time it shares a file.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasmoid
import org.kde.purpose as Purpose

PlasmoidItem {{
    // As high and as wide as its rows, with a margin between them and the window's edge (owner, 29-11-2026 and
    // 02-12-2026). The app's black and silver on an opaque background, with buttons drawn here: the desktop style's
    // buttons lost their background and text under the mouse in plasmawindowed (owner, 02-12-2026).
    fullRepresentation: Rectangle {{
        id: page
        property real rows: 0                           // the widest row: its name, a gap and its button
        readonly property int wide: Math.ceil(Math.max(heading.implicitWidth, rows,
                                                       list.currentItem ? list.currentItem.implicitWidth : 0) + 32)
        readonly property int high: Math.ceil(column.implicitHeight + 32)
        implicitWidth: wide
        implicitHeight: high
        Kirigami.Theme.colorSet: Kirigami.Theme.Window
        Kirigami.Theme.inherit: false
        color: {window}
        // A name and its Use button.
        component ShareRow: RowLayout {{
            property alias name: name.text
            signal used()
            width: list.width
            height: implicitHeight + 8                          // a small gap between the buttons
            spacing: 24
            Component.onCompleted: page.rows = Math.max(page.rows, name.implicitWidth + spacing
                                                         + use.Layout.preferredWidth)
            PlasmaComponents.Label {{
                id: name
                Layout.fillWidth: true
                color: {text}
            }}
            Rectangle {{
                id: use
                Layout.preferredWidth: Math.max(useText.implicitWidth + 28, Kirigami.Units.gridUnit * 5)
                Layout.preferredHeight: useText.implicitHeight + 16
                radius: 5
                color: area.pressed ? {button_down} : {button}
                border.width: 1
                border.color: area.containsMouse ? {text} : {edge}      // silver under the mouse, as in the app
                PlasmaComponents.Label {{
                    id: useText
                    anchors.centerIn: parent
                    text: "Use"
                    color: {text}
                }}
                MouseArea {{
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: use.parent.used()
                }}
            }}
        }}
        // plasmawindowed opens the window at 500 x 500 whatever the widget asks, so its size is held here.
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && page.rows > 0
            property: "minimumWidth"
            value: page.wide
        }}
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && page.rows > 0
            property: "maximumWidth"
            value: page.wide
        }}
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && column.implicitHeight > 0
            property: "minimumHeight"
            value: page.high
        }}
        Binding {{
            target: page.Window.window
            when: page.Window.window !== null && column.implicitHeight > 0
            property: "maximumHeight"
            value: page.high
        }}
        ColumnLayout {{
            id: column
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12
            PlasmaComponents.Label {{
                id: heading
                color: {text}
                text: {heading}
            }}
            Purpose.AlternativesView {{
                id: list
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                pluginType: "Export"
                inputData: {{ "urls": [{url}], "mimeType": {mime} }}
                // Google Drive opens in the browser, where the file is uploaded and shared. KDE's own Google
                // Drive upload stays out (owner, 02-12-2026). Save as stays out, as Purpose leaves it out itself.
                disabledPlugins: ["saveasplugin", {drive}]
                header: ShareRow {{
                    name: "Google Drive"
                    onUsed: {{
                        Qt.openUrlExternally({drive_url})
                        page.Window.window.close()
                    }}
                }}
                delegate: ShareRow {{
                    required property string display
                    required property int index
                    name: display
                    onUsed: list.createJob(index)
                }}
                onFinished: (output, error, message) => {{
                    if (error === 0)
                        page.Window.window.close()
                    else
                        status.text = message
                }}
            }}
            PlasmaComponents.Label {{
                id: status
                Layout.fillWidth: true
                visible: text !== ""
                wrapMode: Text.Wrap
                color: Kirigami.Theme.negativeTextColor
            }}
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
        mime=json.dumps(MIME), drive=json.dumps(DRIVE_PLUGIN), drive_url=json.dumps(DRIVE_URL),
        window=json.dumps(WINDOW), text=json.dumps(TEXT), edge=json.dumps(EDGE), button=json.dumps(BUTTON),
        button_down=json.dumps(BUTTON_DOWN)))
    return root


def command(file: Path, root: Path, env: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    """The command and environment that open the share list for *file*. The package's folder goes first in
    XDG_DATA_DIRS, before the system's own."""
    write_widget(file, root)
    env = dict(os.environ if env is None else env)
    env["XDG_DATA_DIRS"] = os.pathsep.join([str(root), env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"])
    return ["plasmawindowed", WIDGET_ID], env
