#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Installs PS5 KytyPS5 Manager as a desktop app, from a clone or the extracted release tarball:
#
#   ./install.sh                         # install or update
#   ./install.sh --no-desktop-shortcut   # app menu entry only, no icon on the Desktop
#   ./install.sh --uninstall             # remove the app and the KytyPS5-Native it installed; keeps its settings and log
#   ./install.sh --uninstall --purge     # also remove its settings, covers and log
#
# Run it as your own user; installing needs no root. KytyPS5-Native itself is downloaded by the app (Install), not here.
#  * ~/.local/share/ps5-kytyps5/app: the app, with the bazzite_console_core it was tested with (bundled in the
#    release; taken from the suite checkout when run from there).
#  * ~/.local/share/ps5-kytyps5/emulator: the KytyPS5-Native the app installs.
#  * ~/.local/share/bazzite-console-suite/venv, the Bazzite Console Suite's shared venv with PyQt6 (the wheels bundle
#    Qt; nothing is layered). It is removed with the last suite app that uses it.
#  * ~/.local/bin/ps5-kytyps5 to start it from a terminal, plus an app menu entry and a Desktop icon.
#  * ~/.local/bin/ps5-kytyps5-run, which starts KytyPS5-Native: the Steam shortcuts run it.
#  * ~/.local/bin/ps5-kytyps5-record, which starts and stops a recording of the game that runs, and three hidden
#    menu entries that give it a hotkey on the KDE desktop: F8 starts at 30 frames a second, F9 at 60, F10 stops.
#    A fourth one saves a screenshot of the game that runs, on F11.
#    A key that something else uses is left alone, and a key you changed in KDE's Shortcuts settings stays as you set it.
#  * ~/.local/share/ps5-kytyps5/ps5-kytyps5.log: the app's log.
# KytyPS5-Native's own folders, ~/.local/share/KytyPS5-Native (saves) and ~/.config/Kyty (settings), are never
# removed, nor are the games or the emulator's GPU helper when you installed it; the Steam shortcuts stay in Steam
# (take them out in the app first).
set -euo pipefail

APP_ID="ps5-kytyps5"
APP_NAME="PS5 KytyPS5 Manager"
RUN_NAME="ps5-kytyps5-run"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_DIR="$DATA_DIR/$APP_ID/app"
EMULATOR_DIR="$DATA_DIR/$APP_ID/emulator"
SUITE_DIR="$DATA_DIR/bazzite-console-suite"
VENV="$SUITE_DIR/venv"                       # shared by the suite's apps
VENV_USERS="$SUITE_DIR/venv-users"           # one file per app that uses it
LAUNCHER="$HOME/.local/bin/$APP_ID"
RUN="$HOME/.local/bin/$RUN_NAME"
RECORD="$HOME/.local/bin/$APP_ID-record"
MENU_ENTRY="$DATA_DIR/applications/$APP_ID.desktop"
RECORD_START="$APP_ID-record-start.desktop"          # hidden menu entries: KDE starts them on their hotkey
RECORD_START_60="$APP_ID-record-start-60.desktop"
RECORD_STOP="$APP_ID-record-stop.desktop"
RECORD_SHOT="$APP_ID-record-screenshot.desktop"
KEY_START="F8"; KEY_START_QT=16777271                # Qt's number for the key (Qt::Key_F8), which KDE takes
KEY_START_60="F9"; KEY_START_60_QT=16777272
KEY_STOP="F10"; KEY_STOP_QT=16777273
KEY_SHOT="F11"; KEY_SHOT_QT=16777274
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
DESKTOP_ICON="$DESKTOP_DIR/$APP_ID.desktop"

SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
# bazzite_console_core: bundled next to kytyps5_manager in a release; in the suite checkout it lives in core/.
if [ -d "$SRC/bazzite_console_core" ]; then CORE_SRC="$SRC/bazzite_console_core"; else CORE_SRC="$SRC/../../core/bazzite_console_core"; fi

info() { printf '\033[1;35m==>\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31mERROR:\033[0m %s\n' "$1" >&2; exit 1; }

usage() { sed -n '3,8p' "$0" | sed 's/^# \{0,1\}//'; }

# KDE's global shortcuts (kglobalaccel, on the session's D-Bus), when this is a KDE session. A menu entry is a
# component there by its file name, and "_launch" is the action that starts it.
kde_shortcuts() {
    command -v busctl >/dev/null 2>&1 || return 1
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel "$@" 2>/dev/null
}
# hotkey <menu entry> <its name> <key> <Qt's number for the key>: the key starts the entry from now on, without
# signing in again. Flag 2 marks the shortcut present and keeps a key the user set in KDE's settings. A key that
# another shortcut has stays that one's.
hotkey() {
    local entry=$1 name=$2 key=$3 number=$4 owner
    owner=$(kde_shortcuts action i "$number") || return 0          # no KDE session: the entry's own key line stands
    case $owner in
        "as 0"|*"\"$entry\""*) ;;
        *) info "$key is in use by another shortcut, so it does not $name. Set a key in KDE's Shortcuts settings."
           return 0 ;;
    esac
    kde_shortcuts doRegister as 4 "$entry" _launch "$APP_NAME" "$name" >/dev/null || return 0
    kde_shortcuts setShortcut asaiu 4 "$entry" _launch "$APP_NAME" "$name" 1 "$number" 2 >/dev/null || return 0
    info "$key: $name"
}

DESKTOP_SHORTCUT=true
UNINSTALL=false
PURGE=false
for arg in "$@"; do
    case "$arg" in
        --no-desktop-shortcut) DESKTOP_SHORTCUT=false ;;
        --uninstall) UNINSTALL=true ;;
        --purge) PURGE=true ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; die "Unknown option: $arg" ;;
    esac
done
$PURGE && ! $UNINSTALL && die "--purge only goes with --uninstall."

[ "$(id -u)" -ne 0 ] || die "Run this as your own user, not with sudo: the app, the venv and the launcher belong in your home folder."

# Whether anything the uninstall removes is on this computer (paths and globs): without, it removes nothing, asks
# for no password and says the app is not installed.
installed_here() {
    local path
    for path in "$@"; do
        compgen -G "$path" >/dev/null && return 0
    done
    return 1
}

if $UNINSTALL; then
    found=false
    installed_here "$LAUNCHER" "$RUN" "$RECORD" "$MENU_ENTRY" "$DESKTOP_ICON" "$APP_DIR" "$EMULATOR_DIR" \
        "$VENV_USERS/$APP_ID" "$DATA_DIR/applications/$RECORD_START" "$DATA_DIR/applications/$RECORD_START_60" \
        "$DATA_DIR/applications/$RECORD_STOP" "$DATA_DIR/applications/$RECORD_SHOT" && found=true
    $PURGE && installed_here "${CONFIG_DIR:?}/$APP_ID" "${DATA_DIR:?}/$APP_ID" && found=true
    if ! $found; then
        info "$APP_NAME is not installed: nothing to remove."
        exit 0
    fi
    info "Removing the launchers, the menu entry, the app and the KytyPS5-Native it installed"
    rm -f "$LAUNCHER" "$RUN" "$RECORD" "$MENU_ENTRY" "$DESKTOP_ICON"
    for entry in "$RECORD_START" "$RECORD_START_60" "$RECORD_STOP" "$RECORD_SHOT"; do                # the hotkeys go with their entries
        kde_shortcuts unregister ss "$entry" _launch >/dev/null || true
        rm -f "$DATA_DIR/applications/$entry"
    done
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
    rm -rf "$APP_DIR" "$EMULATOR_DIR"
    rm -f "$VENV_USERS/$APP_ID"
    rmdir "$VENV_USERS" 2>/dev/null || true
    if [ -d "$VENV_USERS" ]; then
        info "Keeping the suite venv: other suite apps still use it"
    else
        info "Removing the suite venv"
        rm -rf "$VENV"
    fi
    if $PURGE; then
        info "Removing the settings, the covers found on SteamGridDB and the log"
        rm -rf "${CONFIG_DIR:?}/$APP_ID" "${DATA_DIR:?}/$APP_ID"
    fi
    rmdir "${DATA_DIR:?}/$APP_ID" 2>/dev/null || true
    info "$APP_NAME is uninstalled. KytyPS5-Native's own folders ($DATA_DIR/KytyPS5-Native, $CONFIG_DIR/Kyty) and your games were left as they are."
    exit 0
fi

# --- Checks ------------------------------------------------------------------------------------
[ "$(uname -s)" = Linux ] || die "This app runs on Linux (Bazzite) only."
for f in requirements.txt VERSION kytyps5_manager/__main__.py "$RUN_NAME" \
         "images/$APP_ID.webp" "images/$APP_ID-128.png"; do
    [ -f "$SRC/$f" ] || die "$f is missing: run install.sh from a clone or the extracted release folder."
done
[ -f "$CORE_SRC/__init__.py" ] || die "bazzite_console_core is missing: run install.sh from a clone or the extracted release folder."
CORE_SRC=$(cd "$CORE_SRC" && pwd -P)
VERSION=$(tr -d '[:space:]' <"$SRC/VERSION")
command -v python3 >/dev/null 2>&1 || die "python3 is not installed."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10 or newer is needed."
python3 -c 'import venv, ensurepip' 2>/dev/null || die "python3 has no venv/ensurepip module."

info "Installing $APP_NAME $VERSION"

# --- 1. The app and its bazzite_console_core --------------------------------------------------------------
info "Copying the app to $APP_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR"
(cd "$SRC" && tar --exclude='./.git' --exclude='./.idea' --exclude='./tests' --exclude='__pycache__' -cf - .) |
    tar -xf - -C "$APP_DIR"
if [ "$CORE_SRC" != "$SRC/bazzite_console_core" ]; then         # from the checkout: bundle core like a release
    mkdir -p "$APP_DIR/bazzite_console_core"
    (cd "$CORE_SRC" && tar --exclude='__pycache__' -cf - .) | tar -xf - -C "$APP_DIR/bazzite_console_core"
fi

# --- 2. Shared suite venv with PyQt6 ------------------------------------------------------------
# A venv made by an older Python has no site-packages for the one that runs it now (a Bazzite update moves
# /usr/bin/python3 to the next version, and the venv's python links to it): make it again.
VENV_FITS='import os, sysconfig; raise SystemExit(not os.path.isdir(sysconfig.get_path("purelib")))'
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c "$VENV_FITS" 2>/dev/null; then
    info "Creating the suite venv in $VENV"
    rm -rf "$VENV"
    mkdir -p "$SUITE_DIR"
    python3 -m venv "$VENV"
fi
mkdir -p "$VENV_USERS"
touch "$VENV_USERS/$APP_ID"
info "Installing PyQt6 into the venv (downloads ~100 MB the first time)"
"$VENV/bin/python" -m pip install -q --disable-pip-version-check --upgrade pip
"$VENV/bin/python" -m pip install -q --disable-pip-version-check --upgrade -r "$APP_DIR/requirements.txt"
"$VENV/bin/python" -c 'import PyQt6.QtWidgets' || die "PyQt6 does not load from the venv."

# --- 3. Launchers, menu entry, Desktop icon -----------------------------------------------------
info "Creating the launchers $LAUNCHER and $RUN"
mkdir -p "$(dirname "$LAUNCHER")"
cat >"$LAUNCHER" <<EOF
#!/usr/bin/env bash
# $APP_NAME launcher, written by install.sh. Starts from the app folder, so python -m never picks up a
# kytyps5_manager folder from the current directory, and imports the bazzite_console_core bundled there.
cd "$APP_DIR" || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -m kytyps5_manager "\$@"
EOF
chmod 755 "$LAUNCHER"
install -m 755 "$SRC/$RUN_NAME" "$RUN"
cat >"$RECORD" <<EOF
#!/usr/bin/env bash
# $APP_NAME's recording command, written by install.sh: "start" records the game that runs to a video in the
# Videos folder ("start 60" at 60 frames a second), "stop" saves it. "screenshot" saves a picture of the game in
# the Pictures folder. The hotkeys $KEY_START, $KEY_START_60, $KEY_STOP and $KEY_SHOT run it.
cd "$APP_DIR" || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -m kytyps5_manager.record "\$@"
EOF
chmod 755 "$RECORD"

DESKTOP_FILE_CONTENT="[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME
GenericName=PS5 emulator manager
Comment=Install KytyPS5-Native, find your PS5 games and add them to Steam
Exec=$LAUNCHER
Icon=$APP_DIR/images/$APP_ID-128.png
Terminal=false
Categories=Game;Emulator;
Keywords=PlayStation 5;Bazzite;KytyPS5;Kyty;PS5;emulator;
StartupNotify=true
StartupWMClass=$APP_ID"

info "Adding the app menu entry"
mkdir -p "$(dirname "$MENU_ENTRY")"
printf '%s\n' "$DESKTOP_FILE_CONTENT" >"$MENU_ENTRY"
chmod 644 "$MENU_ENTRY"
# The recording's four entries, hidden from the menu: KDE starts one on its hotkey (X-KDE-Shortcuts, read when the
# session starts; hotkey() below sets it for the session that runs).
record_entry() {        # <file> <name> <start|"start 60"|stop|screenshot> <key>
    printf '%s\n' "[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME: $2
Comment=Recording and screenshots of the game that runs in KytyPS5-Native
Exec=$RECORD $3
Icon=$APP_DIR/images/$APP_ID-128.png
Terminal=false
NoDisplay=true
StartupNotify=false
X-KDE-Shortcuts=$4" >"$DATA_DIR/applications/$1"
    chmod 644 "$DATA_DIR/applications/$1"
}
info "Adding the recording hotkeys"
record_entry "$RECORD_START" "start recording" start "$KEY_START"
record_entry "$RECORD_START_60" "start recording at 60 frames a second" "start 60" "$KEY_START_60"
record_entry "$RECORD_STOP" "stop recording" stop "$KEY_STOP"
record_entry "$RECORD_SHOT" "take a screenshot" screenshot "$KEY_SHOT"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
hotkey "$RECORD_START" "start recording" "$KEY_START" "$KEY_START_QT"
hotkey "$RECORD_START_60" "start recording at 60 frames a second" "$KEY_START_60" "$KEY_START_60_QT"
hotkey "$RECORD_STOP" "stop recording" "$KEY_STOP" "$KEY_STOP_QT"
hotkey "$RECORD_SHOT" "take a screenshot" "$KEY_SHOT" "$KEY_SHOT_QT"

if $DESKTOP_SHORTCUT && [ -d "$DESKTOP_DIR" ]; then
    info "Adding the Desktop icon"
    printf '%s\n' "$DESKTOP_FILE_CONTENT" >"$DESKTOP_ICON"
    # KDE and GNOME only start Desktop launchers that are executable (GNOME also wants them trusted).
    chmod 755 "$DESKTOP_ICON"
    command -v gio >/dev/null 2>&1 && gio set "$DESKTOP_ICON" metadata::trusted true 2>/dev/null || true
elif ! $DESKTOP_SHORTCUT; then
    rm -f "$DESKTOP_ICON"
fi

info "Done. Start \"$APP_NAME\" from the app menu$($DESKTOP_SHORTCUT && echo ' or the Desktop'), or run: $APP_ID"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) info "Note: ~/.local/bin is not on your PATH, so the terminal command needs the full path: $LAUNCHER" ;; esac
