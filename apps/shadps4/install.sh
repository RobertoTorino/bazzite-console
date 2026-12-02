#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Installs PS5 shadPS4 Manager as a desktop app, from a clone or the extracted release tarball:
#
#   ./install.sh                         # install or update
#   ./install.sh --no-desktop-shortcut   # app menu entry only, no icon on the Desktop
#   ./install.sh --uninstall             # remove the app and the shadPS4 it installed; keeps its settings and log
#   ./install.sh --uninstall --purge     # also remove its settings, covers and logs
#
# Run it as your own user; installing needs no root. shadPS4 itself is downloaded by the app (Install), not here.
#  * ~/.local/share/ps5-shadps4-manager/app: the app, with bazzite_console_core (bundled in the
#    release; taken from the suite checkout when run from there).
#  * ~/.local/share/ps5-shadps4-manager/emulator: the shadPS4 the app installs.
#  * ~/.local/share/ps5-shadps4-manager/venv: the app's own Python venv with PyQt6 and cryptography (the wheels
#    bundle Qt and OpenSSL; nothing is layered). An install from before it used the suite's shared venv: it leaves
#    that, which goes with the last suite app that uses it.
#  * ~/.local/share/ps5-shadps4-manager/pkgxtractor.log, .state, .progress: the log, the crash marker and the
#    progress checkpoint of Extract PKG.
#  * ~/.local/bin/ps5-shadps4-manager to start it from a terminal (with a .pkg: in Extract PKG), plus an app menu
#    entry and a Desktop icon; ~/.local/bin/ps5-shadps4-pkg-cli, the terminal package extractor.
#  * ~/.local/bin/ps5-shadps4-run, which starts shadPS4: the Steam shortcuts run it.
#  * ~/.local/bin/ps5-shadps4-manager-record, which starts and stops a recording of the game that runs and saves a
#    screenshot of it. The suite's recording keys on the KDE desktop run it when shadPS4 has the game: F8 starts at
#    30 frames a second, F9 at 60, F10 stops and F11 saves a screenshot (core's record_keys.sh, shared by the
#    emulator managers).
#  * ~/.local/share/ps5-shadps4-manager/ps5-shadps4-manager.log: the app's log.
# shadPS4's own folder, ~/.local/share/shadPS4 (saves, settings, system modules), is never removed, nor are the
# games; the Steam shortcuts stay in Steam (take them out in the app first).
set -euo pipefail

APP_ID="ps5-shadps4-manager"
APP_NAME="PS5 shadPS4 Manager"
RUN_NAME="ps5-shadps4-run"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_HOME="$DATA_DIR/$APP_ID"
APP_DIR="$APP_HOME/app"
EMULATOR_DIR="$APP_HOME/emulator"
VENV="$APP_HOME/venv"                        # the app's own: cryptography is not in the suite's shared venv
SUITE_DIR="$DATA_DIR/bazzite-console-suite"
SHARED_VENV="$SUITE_DIR/venv"                # what an install from before the own venv used
VENV_USERS="$SUITE_DIR/venv-users"           # one file per app that uses the shared venv
PACKAGE="shadps4_manager"
LAUNCHER="$HOME/.local/bin/$APP_ID"
CLI_LAUNCHER="$HOME/.local/bin/ps5-shadps4-pkg-cli"
RUN="$HOME/.local/bin/$RUN_NAME"
RECORD="$HOME/.local/bin/$APP_ID-record"
MENU_ENTRY="$DATA_DIR/applications/$APP_ID.desktop"
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
DESKTOP_ICON="$DESKTOP_DIR/$APP_ID.desktop"

SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
# bazzite_console_core: bundled next to shadps4_manager in a release; in the suite checkout it lives in core/.
if [ -d "$SRC/bazzite_console_core" ]; then CORE_SRC="$SRC/bazzite_console_core"; else CORE_SRC="$SRC/../../core/bazzite_console_core"; fi

info() { printf '\033[1;35m==>\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31mERROR:\033[0m %s\n' "$1" >&2; exit 1; }

usage() { sed -n '3,8p' "$0" | sed 's/^# \{0,1\}//'; }

[ -f "$CORE_SRC/record_keys.sh" ] ||
    die "bazzite_console_core is missing: run install.sh from a clone or the extracted release folder."
# shellcheck source=core/bazzite_console_core/record_keys.sh
. "$CORE_SRC/record_keys.sh"            # the suite's recording keys, shared by the emulator managers

# Off the suite's shared venv (an install from before the own venv): it goes when no other suite app uses it.
leave_shared_venv() {
    [ -e "$VENV_USERS/$APP_ID" ] || return 0
    rm -f "$VENV_USERS/$APP_ID"
    rmdir "$VENV_USERS" 2>/dev/null || true
    if [ -d "$VENV_USERS" ]; then
        info "Leaving the suite venv: other suite apps still use it"
    else
        info "Removing the suite venv: no other suite app uses it"
        rm -rf "$SHARED_VENV"
    fi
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
    installed_here "$LAUNCHER" "$CLI_LAUNCHER" "$RUN" "$MENU_ENTRY" "$DESKTOP_ICON" "$APP_DIR" "$EMULATOR_DIR" "$VENV" \
        "$RECORD" "$VENV_USERS/$APP_ID" && found=true
    record_keys_here && found=true
    $PURGE && installed_here "${CONFIG_DIR:?}/$APP_ID" "${APP_HOME:?}" && found=true
    if ! $found; then
        info "$APP_NAME is not installed: nothing to remove."
        exit 0
    fi
    info "Removing the launchers, the menu entry, the app, its venv and the shadPS4 it installed"
    rm -f "$RECORD" "$LAUNCHER" "$CLI_LAUNCHER" "$RUN" "$MENU_ENTRY" "$DESKTOP_ICON"
    record_keys_remove
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
    rm -rf "$APP_DIR" "$EMULATOR_DIR" "$VENV"
    leave_shared_venv
    if $PURGE; then
        info "Removing the settings and the logs"
        rm -rf "${CONFIG_DIR:?}/$APP_ID" "${APP_HOME:?}"
    fi
    rmdir "$APP_HOME" 2>/dev/null || true
    info "$APP_NAME is uninstalled. shadPS4's own folder ($DATA_DIR/shadPS4) and your games were left as they are."
    exit 0
fi

# --- Checks ------------------------------------------------------------------------------------
[ "$(uname -s)" = Linux ] || die "This app runs on Linux (Bazzite) only."
for f in requirements.txt VERSION "$PACKAGE/__main__.py" "$PACKAGE/pkgxtractor/cli.py" "$RUN_NAME" \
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

# --- 2. The app's own venv with PyQt6 and cryptography ------------------------------------------
# A venv made by an older Python has no site-packages for the one that runs it now (a Bazzite update moves
# /usr/bin/python3 to the next version, and the venv's python links to it): make it again.
VENV_FITS='import os, sysconfig; raise SystemExit(not os.path.isdir(sysconfig.get_path("purelib")))'
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c "$VENV_FITS" 2>/dev/null; then
    info "Creating the venv in $VENV"
    rm -rf "$VENV"
    python3 -m venv "$VENV"
fi
info "Installing PyQt6 and cryptography into the venv (downloads ~100 MB the first time)"
"$VENV/bin/python" -m pip install -q --disable-pip-version-check --upgrade pip
"$VENV/bin/python" -m pip install -q --disable-pip-version-check --upgrade -r "$APP_DIR/requirements.txt"
"$VENV/bin/python" -c 'import PyQt6.QtWidgets, cryptography' || die "PyQt6 or cryptography does not load from the venv."
leave_shared_venv

# --- 3. Launchers, menu entry, Desktop icon -----------------------------------------------------
# The launchers run python in the folder they are started from, so a relative path on the command line means what
# it says. python -m would put that folder first on sys.path; this puts the app folder there instead, so $PACKAGE
# and the bazzite_console_core bundled with it always come from the app.
RUN_MODULE='import runpy, sys; sys.path[0] = sys.argv.pop(1); runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)'
info "Creating the launchers $LAUNCHER, $CLI_LAUNCHER and $RUN"
mkdir -p "$(dirname "$LAUNCHER")"
cat >"$LAUNCHER" <<EOF
#!/usr/bin/env bash
# $APP_NAME launcher, written by install.sh: python runs $PACKAGE from the app folder, with the
# bazzite_console_core bundled there, in the folder this is started from.
#   $APP_ID [file.pkg]
[ -d "$APP_DIR" ] || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -c '$RUN_MODULE' "$APP_DIR" $PACKAGE "\$@"
EOF
chmod 755 "$LAUNCHER"
cat >"$CLI_LAUNCHER" <<EOF
#!/usr/bin/env bash
# $APP_NAME terminal package extractor, written by install.sh:
#   $(basename "$CLI_LAUNCHER") <file.pkg> [output folder] [--salvage] [--preview-only] [--no-subfolder]
[ -d "$APP_DIR" ] || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -c '$RUN_MODULE' "$APP_DIR" $PACKAGE.pkgxtractor.cli "\$@"
EOF
chmod 755 "$CLI_LAUNCHER"
install -m 755 "$SRC/$RUN_NAME" "$RUN"
cat >"$RECORD" <<EOF
#!/usr/bin/env bash
# $APP_NAME's recording command, written by install.sh: "start" records the game that runs to a video in the
# Videos folder ("start 60" at 60 frames a second), "stop" saves it. "screenshot" saves a picture of the game in
# the Pictures folder. The suite's recording keys run it through ps5-record.
[ -d "$APP_DIR" ] || { echo "$APP_NAME is not installed in $APP_DIR; run install.sh again." >&2; exit 1; }
exec "$VENV/bin/python" -c '$RUN_MODULE' "$APP_DIR" $PACKAGE.record "\$@"
EOF
chmod 755 "$RECORD"

DESKTOP_FILE_CONTENT="[Desktop Entry]
Type=Application
Version=1.0
Name=$APP_NAME
GenericName=PS4 emulator manager
Comment=Install shadPS4, find your PS4 games and add them to Steam
Exec=$LAUNCHER %F
Icon=$APP_DIR/images/$APP_ID-128.png
Terminal=false
Categories=Game;Emulator;
Keywords=PlayStation 5;Bazzite;shadPS4;PS4;emulator;Steam;pkg;extract;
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
