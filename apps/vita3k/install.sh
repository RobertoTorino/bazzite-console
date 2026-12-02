#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Installs PS5 Vita3K Manager as a desktop app, from a clone or the extracted release tarball:
#
#   ./install.sh                         # install or update
#   ./install.sh --no-desktop-shortcut   # app menu entry only, no icon on the Desktop
#   ./install.sh --uninstall             # remove the app and the Vita3K it installed; keeps its settings and log
#   ./install.sh --uninstall --purge     # also remove its settings, covers and log
#
# Run it as your own user; installing needs no root. Vita3K itself is downloaded by the app (Install), not here.
#  * ~/.local/share/ps5-vita3k-manager/app: the app, with bazzite_console_core (bundled in the
#    release; taken from the suite checkout when run from there).
#  * ~/.local/share/ps5-vita3k-manager/emulator: the Vita3K the app installs.
#  * ~/.local/share/bazzite-console-suite/venv, the Bazzite Console Suite's shared venv with PyQt6 (the wheels bundle
#    Qt; nothing is layered). It is removed with the last suite app that uses it.
#  * ~/.local/bin/ps5-vita3k-manager to start it from a terminal, plus an app menu entry and a Desktop icon.
#  * ~/.local/bin/ps5-vita3k-run, which starts Vita3K: the Steam shortcuts run it.
#  * ~/.local/bin/ps5-vita3k-manager-record, which starts and stops a recording of the game that runs and saves a
#    screenshot of it. The suite's recording keys on the KDE desktop run it when Vita3K has the game: F8 starts at
#    30 frames a second, F9 at 60, F10 stops and F11 saves a screenshot (core's record_keys.sh, shared by the
#    emulator managers).
#  * ~/.local/share/ps5-vita3k-manager/ps5-vita3k-manager.log: the app's log.
# Vita3K's own folders, ~/.config/Vita3K (settings) and ~/.local/share/Vita3K (firmware, installed games, saves), are
# never removed; the Steam shortcuts stay in Steam (take them out in the app first).
set -euo pipefail

APP_ID="ps5-vita3k-manager"
APP_NAME="PS5 Vita3K Manager"
RUN_NAME="ps5-vita3k-run"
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
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
DESKTOP_ICON="$DESKTOP_DIR/$APP_ID.desktop"

SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
# bazzite_console_core: bundled next to vita3k_manager in a release; in the suite checkout it lives in core/.
if [ -d "$SRC/bazzite_console_core" ]; then CORE_SRC="$SRC/bazzite_console_core"; else CORE_SRC="$SRC/../../core/bazzite_console_core"; fi

info() { printf '\033[1;35m==>\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31mERROR:\033[0m %s\n' "$1" >&2; exit 1; }

usage() { sed -n '3,8p' "$0" | sed 's/^# \{0,1\}//'; }

[ -f "$CORE_SRC/record_keys.sh" ] ||
    die "bazzite_console_core is missing: run install.sh from a clone or the extracted release folder."
# shellcheck source=core/bazzite_console_core/record_keys.sh
. "$CORE_SRC/record_keys.sh"            # the suite's recording keys, shared by the emulator managers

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
    installed_here "$LAUNCHER" "$RUN" "$MENU_ENTRY" "$DESKTOP_ICON" "$APP_DIR" "$EMULATOR_DIR" "$VENV_USERS/$APP_ID" \
        "$RECORD" && found=true
    record_keys_here && found=true
    $PURGE && installed_here "${CONFIG_DIR:?}/$APP_ID" "${DATA_DIR:?}/$APP_ID" && found=true
    if ! $found; then
        info "$APP_NAME is not installed: nothing to remove."
        exit 0
    fi
    info "Removing the launchers, the menu entry, the app and the Vita3K it installed"
    rm -f "$RECORD" "$LAUNCHER" "$RUN" "$MENU_ENTRY" "$DESKTOP_ICON"
    record_keys_remove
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
    info "$APP_NAME is uninstalled. Vita3K's own folders ($CONFIG_DIR/Vita3K, $DATA_DIR/Vita3K) and your games were left as they are."
    exit 0
fi

# --- Checks ------------------------------------------------------------------------------------
[ "$(uname -s)" = Linux ] || die "This app runs on Linux (Bazzite) only."
for f in requirements.txt VERSION vita3k_manager/__main__.py "$RUN_NAME" \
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
# vita3k_manager folder from the current directory, and imports the bazzite_console_core bundled there.
cd "$APP_DIR" || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -m vita3k_manager "\$@"
EOF
chmod 755 "$LAUNCHER"
install -m 755 "$SRC/$RUN_NAME" "$RUN"
cat >"$RECORD" <<EOF
#!/usr/bin/env bash
# $APP_NAME's recording command, written by install.sh: "start" records the game that runs to a video in the
# Videos folder ("start 60" at 60 frames a second), "stop" saves it. "screenshot" saves a picture of the game in
# the Pictures folder. The suite's recording keys run it through ps5-record.
cd "$APP_DIR" || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -m vita3k_manager.record "\$@"
EOF
chmod 755 "$RECORD"

DESKTOP_FILE_CONTENT="[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME
GenericName=PS Vita emulator manager
Comment=Install Vita3K and your PS Vita games and add them to Steam for Game Mode
Exec=$LAUNCHER
Icon=$APP_DIR/images/$APP_ID-128.png
Terminal=false
Categories=Game;Emulator;
Keywords=PlayStation 5;Bazzite;Vita3K;PS Vita;emulator;Game Mode;
StartupNotify=true
StartupWMClass=$APP_ID"

info "Adding the app menu entry"
mkdir -p "$(dirname "$MENU_ENTRY")"
printf '%s\n' "$DESKTOP_FILE_CONTENT" >"$MENU_ENTRY"
chmod 644 "$MENU_ENTRY"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
record_keys_add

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
