#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later

# Self-install for Bazzite (and any other immutable/rpm-ostree-based desktop): sets up
# cu_bisect, the one window for the bisect and the unlock, in a private venv under ~/.local, with a
# launcher, .desktop entry and icon. Nothing here touches rpm-ostree or needs root - the window starts
# ps5-cu-bisect.sh in a terminal, and only its Install/Uninstall run ps5-cu-unlock.sh through sudo.
# The separate unlock window of before (ps5-unlock-cu-gui) is removed: this window has it now.
#
# Usage: run from inside a clone of this repo:
#   bash packaging/bazzite/install-bisect-gui.sh                         # menu entry and Desktop icon
#   bash packaging/bazzite/install-bisect-gui.sh --no-desktop-shortcut   # menu entry only
set -euo pipefail

DESKTOP_SHORTCUT=true
for arg in "$@"; do
  case "$arg" in
    --no-desktop-shortcut) DESKTOP_SHORTCUT=false ;;
    *) echo "error: unknown option: $arg" >&2; exit 1 ;;
  esac
done

if [ "$(id -u)" -eq 0 ]; then
  echo "error: run this as your own user, not with sudo: the venv and the launcher belong in your home folder" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# bazzite_console_core: bundled next to cu_bisect in a release; in the suite checkout it lives in core/.
if [ -d "$REPO_ROOT/bazzite_console_core" ]; then CORE_SRC="$REPO_ROOT/bazzite_console_core"; else CORE_SRC="$REPO_ROOT/../../core/bazzite_console_core"; fi

for f in cu_bisect/__main__.py ps5-cu-bisect.sh ps5-cu-unlock.sh \
         images/ps5-cu-bisect.webp images/ps5-cu-bisect-128.png requirements.txt; do
  if [ ! -e "$REPO_ROOT/$f" ]; then
    echo "error: $f not found under $REPO_ROOT - run this from a clone of ps5-cu-bisect" >&2
    exit 1
  fi
done
if [ ! -f "$CORE_SRC/__init__.py" ]; then
  echo "error: bazzite_console_core is missing - run install.sh from a clone or the extracted release folder" >&2
  exit 1
fi

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_HOME="${XDG_BIN_HOME:-$HOME/.local/bin}"
APP_DIR="$DATA_HOME/ps5-bisect-gui"
APP_SRC="$APP_DIR/app"
VENV_DIR="$APP_DIR/venv"
LAUNCHER="$BIN_HOME/ps5-bisect-gui"
DESKTOP_FILE="$DATA_HOME/applications/ps5-cu-bisect.desktop"
DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
DESKTOP_ICON="$DESKTOP_DIR/ps5-cu-bisect.desktop"
ICON_DIR="$DATA_HOME/icons/hicolor/128x128/apps"
ICON_FILE="$ICON_DIR/ps5-cu-bisect.png"

echo "==> Copying app files to $APP_SRC"
mkdir -p "$APP_SRC"
rsync -a --delete \
  "$REPO_ROOT/cu_bisect/" "$APP_SRC/cu_bisect/" \
  2>/dev/null || cp -R "$REPO_ROOT/cu_bisect" "$APP_SRC/"
rm -rf "$APP_SRC/cu_bisect/__pycache__" "$APP_SRC/ps5_bisect_gui"   # and the package before its rename
rsync -a --delete "$CORE_SRC/" "$APP_SRC/bazzite_console_core/" 2>/dev/null ||
  { rm -rf "$APP_SRC/bazzite_console_core"; cp -R "$CORE_SRC" "$APP_SRC/bazzite_console_core"; }
find "$APP_SRC/bazzite_console_core" -name __pycache__ -type d -prune -exec rm -rf {} +
cp "$REPO_ROOT/ps5-cu-bisect.sh" "$REPO_ROOT/ps5-cu-unlock.sh" "$APP_SRC/"
chmod +x "$APP_SRC/ps5-cu-bisect.sh" "$APP_SRC/ps5-cu-unlock.sh"
cp "$REPO_ROOT/requirements.txt" "$APP_SRC/requirements.txt"
mkdir -p "$APP_SRC/images"
cp "$REPO_ROOT/images/ps5-cu-bisect.webp" "$REPO_ROOT/images/ps5-cu-bisect-128.png" "$APP_SRC/images/"

echo "==> Creating venv in $VENV_DIR"
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet --upgrade -r "$APP_SRC/requirements.txt"

echo "==> Checking PyQt6 can actually be imported in this venv"
if ! "$VENV_DIR/bin/python" -c "from PyQt6.QtWidgets import QApplication" 2>"$APP_DIR/import-check.log"; then
  echo "error: PyQt6 installed but failed to import - see $APP_DIR/import-check.log" >&2
  echo "       This is usually a missing system Qt/X11 library, for example libxcb-cursor0." >&2
  echo "       Installing the GUI from a terminal would have failed the same way." >&2
  cat "$APP_DIR/import-check.log" >&2
  exit 1
fi
rm -f "$APP_DIR/import-check.log"

echo "==> Installing launcher: $LAUNCHER"
mkdir -p "$BIN_HOME"
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
# Launched from a menu/launcher there is no terminal to see a crash on, so stdout/stderr always go
# to a log file too - check it first if the app ever fails to start (e.g. a bouncing launcher icon
# that never shows a window). cd into the app dir first.
LOG="$APP_DIR/launch.log"
cd "$APP_SRC" && exec "$VENV_DIR/bin/python" -m cu_bisect --script "$APP_SRC/ps5-cu-bisect.sh" \
  --unlock-script "$APP_SRC/ps5-cu-unlock.sh" "\$@" >"\$LOG" 2>&1
EOF
chmod +x "$LAUNCHER"

echo "==> Installing desktop entry, icon and Desktop icon"
mkdir -p "$(dirname "$DESKTOP_FILE")" "$ICON_DIR"
cp "$REPO_ROOT/images/ps5-cu-bisect-128.png" "$ICON_FILE"
rm -f "$DATA_HOME/icons/hicolor/512x512/apps/ps5-cu-bisect.png"   # the 512 px icon of before
# Use the icon's absolute path rather than the bare theme name: Bazzite's gamescope/Big Picture
# session (and some freshly-logged-in desktop sessions) look up app icons before the hicolor
# icon cache is rebuilt, which otherwise leaves a blank placeholder in the launcher.
sed -e "s#^Exec=.*#Exec=$LAUNCHER#" -e "s#^Icon=.*#Icon=$ICON_FILE#" \
  "$REPO_ROOT/packaging/common/ps5-cu-bisect.desktop" > "$DESKTOP_FILE"
if $DESKTOP_SHORTCUT && [ -d "$DESKTOP_DIR" ]; then
  cp "$DESKTOP_FILE" "$DESKTOP_ICON"
  # KDE and GNOME only start Desktop launchers that are executable (GNOME also wants them trusted).
  chmod 755 "$DESKTOP_ICON"
  command -v gio >/dev/null 2>&1 && gio set "$DESKTOP_ICON" metadata::trusted true 2>/dev/null || true
else
  rm -f "$DESKTOP_ICON"
fi

# The separate unlock window of before: this window has it now.
if [ -e "$BIN_HOME/ps5-unlock-cu-gui" ] || [ -e "$DATA_HOME/ps5-unlock-cu-gui" ]; then
  echo "==> Removing the separate unlock window of before. This window has it now."
  bash "$SCRIPT_DIR/uninstall-gui.sh" >/dev/null
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
command -v kbuildsycoca5 >/dev/null 2>&1 && kbuildsycoca5 --noincremental >/dev/null 2>&1 || true

cat <<EOF

Done. PS5 CU Unlock is installed for your user account only:
  - app + venv: $APP_DIR
  - launcher:   $LAUNCHER
  - menu entry: $DESKTOP_FILE
$($DESKTOP_SHORTCUT && echo "  - Desktop:    $DESKTOP_ICON")

Launch it from your app menu, or run: $LAUNCHER
If it ever fails to open, for example a launcher icon that bounces and never shows a window, check:
  $APP_DIR/launch.log
To remove it again: bash "$SCRIPT_DIR/uninstall-bisect-gui.sh"
EOF
