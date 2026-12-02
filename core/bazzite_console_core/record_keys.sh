# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
# The suite's recording keys on the KDE desktop, one set for every emulator manager (owner, 02-12-2026): F8 starts
# a recording of the game that runs at 30 frames a second, F9 at 60, F10 stops it and F11 saves a screenshot. An
# app's install.sh sources this file from its core and calls record_keys_add after it wrote ~/.local/bin/<app>-record
# (core's recorder), and record_keys_remove when it is uninstalled. The installer sets APP_ID, DATA_DIR and
# SUITE_DIR before, and has info(). What it adds:
#  * ~/.local/bin/ps5-record, which the keys run: it asks each recording app's command which one has the game
#    (for a stop: which one records) and gives the key to that one. When none has it, the first one says what is
#    missing.
#  * four hidden menu entries, ps5-record-*.desktop: KDE starts one on its key.
#  * $SUITE_DIR/recorders/<app>, one file per app that records. The keys and ps5-record go with the last one.
# A key that something else uses is left alone, and a key you changed in KDE's Shortcuts settings stays as you set
# it. Before, PS5 KytyPS5 Manager had the keys for itself: its own four entries are taken out.

RECORD_KEYS_COMMAND="$HOME/.local/bin/ps5-record"
RECORD_KEYS_USERS="$SUITE_DIR/recorders"
RECORD_KEYS_SUITE="Bazzite Console Suite"
RECORD_KEYS_OLD="ps5-kytyps5-record-start.desktop ps5-kytyps5-record-start-60.desktop
ps5-kytyps5-record-stop.desktop ps5-kytyps5-record-screenshot.desktop"
# Each key: its entry, what it does, the command's words, the key and Qt's number for it (Qt::Key_F8), which KDE takes
RECORD_KEYS_ALL="ps5-record-start.desktop|start recording|start|F8|16777271
ps5-record-start-60.desktop|start recording at 60 frames a second|start 60|F9|16777272
ps5-record-stop.desktop|stop recording|stop|F10|16777273
ps5-record-screenshot.desktop|take a screenshot|screenshot|F11|16777274"

# KDE's global shortcuts (kglobalaccel, on the session's D-Bus), when this is a KDE session. A menu entry is a
# component there by its file name, and "_launch" is the action that starts it.
record_keys_kde() {
    command -v busctl >/dev/null 2>&1 || return 1
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel "$@" 2>/dev/null
}

# record_keys_hotkey <menu entry> <its name> <key> <Qt's number for the key>: the key starts the entry from now on,
# without signing in again. Flag 2 marks the shortcut present and keeps a key the user set in KDE's settings. A key
# that another shortcut has stays that one's.
record_keys_hotkey() {
    local entry=$1 name=$2 key=$3 number=$4 owner
    owner=$(record_keys_kde action i "$number") || return 0     # no KDE session: the entry's own key line stands
    case $owner in
        "as 0"|*"\"$entry\""*) ;;
        *) info "$key is in use by another shortcut, so it does not $name. Set a key in KDE's Shortcuts settings."
           return 0 ;;
    esac
    record_keys_kde doRegister as 4 "$entry" _launch "$RECORD_KEYS_SUITE" "$name" >/dev/null || return 0
    record_keys_kde setShortcut asaiu 4 "$entry" _launch "$RECORD_KEYS_SUITE" "$name" 1 "$number" 2 >/dev/null ||
        return 0
    info "$key: $name"
}

# record_keys_drop <menu entry>...: the entries and their keys go.
record_keys_drop() {
    local entry
    for entry in "$@"; do
        [ -e "$DATA_DIR/applications/$entry" ] || continue
        record_keys_kde unregister ss "$entry" _launch >/dev/null || true
        rm -f "$DATA_DIR/applications/$entry"
    done
}

record_keys_add() {
    local entry name words key number
    # shellcheck disable=SC2086  # the old entries' names hold no spaces
    record_keys_drop $RECORD_KEYS_OLD
    mkdir -p "$RECORD_KEYS_USERS" "$(dirname "$RECORD_KEYS_COMMAND")" "$DATA_DIR/applications"
    touch "$RECORD_KEYS_USERS/$APP_ID"
    cat >"$RECORD_KEYS_COMMAND" <<EOF
#!/usr/bin/env bash
# The $RECORD_KEYS_SUITE's recording command, written by an emulator manager's install.sh: F8, F9, F10 and F11 run
# it. It gives "start", "start 60", "stop" and "screenshot" to the manager whose emulator runs the game (for "stop":
# whose recording runs). When none has it, the first one says what is missing.
first=""
case "\${1:-}" in stop) question=recording ;; *) question=running ;; esac
for user in "$RECORD_KEYS_USERS"/*; do
    command="$HOME/.local/bin/\${user##*/}-record"
    [ -x "\$command" ] || continue
    first=\${first:-\$command}
    "\$command" "\$question" && exec "\$command" "\$@"
done
[ -n "\$first" ] || { echo "No emulator manager that records is installed." >&2; exit 1; }
exec "\$first" "\$@"
EOF
    chmod 755 "$RECORD_KEYS_COMMAND"
    info "Adding the recording keys"
    while IFS='|' read -r entry name words key number; do
        # Hidden from the menu: KDE starts it on its key (X-KDE-Shortcuts, read when the session starts;
        # record_keys_hotkey sets it for the session that runs).
        printf '%s\n' "[Desktop Entry]
Type=Application
Version=1.0
Name=$RECORD_KEYS_SUITE: $name
Comment=Recording and screenshots of the game that runs in an emulator
Exec=$RECORD_KEYS_COMMAND $words
Icon=media-record
Terminal=false
NoDisplay=true
StartupNotify=false
X-KDE-Shortcuts=$key" >"$DATA_DIR/applications/$entry"
        chmod 644 "$DATA_DIR/applications/$entry"
    done <<<"$RECORD_KEYS_ALL"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
    while IFS='|' read -r entry name words key number; do
        record_keys_hotkey "$entry" "$name" "$key" "$number"
    done <<<"$RECORD_KEYS_ALL"
}

# Whether anything of the keys is there, for the uninstall's question whether the app is installed.
record_keys_here() {
    [ -e "$RECORD_KEYS_USERS/$APP_ID" ]
}

record_keys_remove() {
    local entry rest
    rm -f "$RECORD_KEYS_USERS/$APP_ID"
    rmdir "$RECORD_KEYS_USERS" 2>/dev/null || true
    if [ -d "$RECORD_KEYS_USERS" ]; then
        info "Keeping the recording keys: other emulator managers still use them"
        return 0
    fi
    info "Removing the recording keys"
    rm -f "$RECORD_KEYS_COMMAND"
    while IFS='|' read -r entry rest; do
        record_keys_drop "$entry"
    done <<<"$RECORD_KEYS_ALL"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATA_DIR/applications" || true
}
