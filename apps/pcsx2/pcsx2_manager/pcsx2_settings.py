# SPDX-License-Identifier: GPL-3.0-or-later
"""What the app writes in PCSX2's settings, so a game started from Steam goes straight into the game (owner,
23-10-2026: the emulator only runs the game, the manager does the rest). Never while PCSX2 runs: it keeps its
settings in memory and writes them back when it closes.

PCSX2.ini (inis/ in PCSX2's folder):

* Without one, the app starts from pcsx2_defaults.ini: the file PCSX2 2.8.2 writes at its first start, its own
  defaults (the keyboard's keys, the hotkeys such as Esc for the pause menu), with the window's places, the BIOS and
  the game folders left out. PCSX2 throws away a file without [UI] SettingsVersion and asks to reset, so a file made
  from nothing would not do.
* The app then sets what it owns: the setup wizard done ([UI] SetupWizardIncomplete), PCSX2's own updates off
  ([AutoUpdater] CheckAtStartup: they would replace the build the app installed), the mouse pointer hidden over a
  full-screen game ([UI] HideMouseCursor; owner, 24-10-2026), the BIOS ([Filenames] BIOS, when it names no dump in
  the bios folder), player 1 on the first controller ([Pad1], only while no controller is bound to it: a mapping
  made in PCSX2's window stays) and Select + Start on that controller to quit a game ([Hotkeys] ShutdownVM, with
  PCSX2's question before shutting down off). The first
  controller is SDL-0, whatever its kind; its buttons by position as PCSX2's Automatic Mapping binds them, so Cross
  is the bottom face button. The chord is set only while PCSX2.ini has no ShutdownVM line at all, so a line there
  already stays as it is. Player 2 is left as the file holds it: PCSX2's own controller settings set it.
* The memory card in each slot ([MemoryCards]) is written the same way, from the Memory cards tab. The app's own
  Settings tab went on 29-11-2026 (owner): PCSX2's own window sets the rest.

A game's own settings (gamesettings/<serial>_<CRC>.ini, as PCSX2 names them) hold how it fills the screen, chosen
per game in the app: the PS2's picture as it is, PCSX2's widescreen patch for the game ([EmuCore]
EnableWideScreenPatches; the patch sets 16:9 itself), or stretched to fill the screen ([EmuCore/GS] AspectRatio =
Stretch).

The files are changed line by line: every other line, comment and order stays as PCSX2 wrote it."""

from __future__ import annotations

import os
from pathlib import Path

from . import userdata

DEFAULTS = Path(__file__).resolve().parent / "pcsx2_defaults.ini"

# Player 1 on the first controller, as PCSX2's Automatic Mapping writes it for an SDL controller.
PAD1 = {
    "Up": "SDL-0/DPadUp", "Right": "SDL-0/DPadRight", "Down": "SDL-0/DPadDown", "Left": "SDL-0/DPadLeft",
    "Triangle": "SDL-0/FaceNorth", "Circle": "SDL-0/FaceEast", "Cross": "SDL-0/FaceSouth",
    "Square": "SDL-0/FaceWest", "Select": "SDL-0/Back", "Start": "SDL-0/Start",
    "L1": "SDL-0/LeftShoulder", "L2": "SDL-0/+LeftTrigger", "R1": "SDL-0/RightShoulder", "R2": "SDL-0/+RightTrigger",
    "L3": "SDL-0/LeftStick", "R3": "SDL-0/RightStick",
    "LUp": "SDL-0/-LeftY", "LRight": "SDL-0/+LeftX", "LDown": "SDL-0/+LeftY", "LLeft": "SDL-0/-LeftX",
    "RUp": "SDL-0/-RightY", "RRight": "SDL-0/+RightX", "RDown": "SDL-0/+RightY", "RLeft": "SDL-0/-RightX",
    "Analog": "SDL-0/Guide", "LargeMotor": "SDL-0/LargeMotor", "SmallMotor": "SDL-0/SmallMotor",
}

# Select (Share, Create or View) and Start (Options or Menu) together on the first controller: PCSX2 shuts down.
QUIT_CHORD = "SDL-0/Back & SDL-0/Start"

ORIGINAL, WIDESCREEN, FILL = "original", "widescreen", "fill"
SCREENS = {ORIGINAL: "Original", WIDESCREEN: "Widescreen", FILL: "Fill screen"}


class IniFile:
    """An .ini as PCSX2 writes it ("Key = Value" under [Section]), changed line by line."""

    def __init__(self, text: str = ""):
        self.lines = text.split("\n") if text else []

    def _find(self, section: str, key: str) -> tuple[int, int]:
        """(the section's last line, the key's line), -1 for each that is not there."""
        current, end, at = None, -1, -1
        for n, line in enumerate(self.lines):
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                current = s[1:-1]
                continue
            if current == section:
                if s:
                    end = n
                if at < 0 and "=" in s and s.split("=", 1)[0].strip() == key:
                    at = n
        if end < 0:
            end = next((n for n, line in enumerate(self.lines) if line.strip() == f"[{section}]"), -1)
        return end, at

    def get(self, section: str, key: str) -> str | None:
        _end, at = self._find(section, key)
        return self.lines[at].split("=", 1)[1].strip() if at >= 0 else None

    def keys(self, section: str) -> dict[str, str]:
        current, found = None, {}
        for line in self.lines:
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                current = s[1:-1]
            elif current == section and "=" in s:
                key, value = s.split("=", 1)
                found.setdefault(key.strip(), value.strip())
        return found

    def set(self, section: str, key: str, value: str) -> None:
        end, at = self._find(section, key)
        line = f"{key} = {value}"
        if at >= 0:
            self.lines[at] = line
        elif end >= 0:
            self.lines.insert(end + 1, line)
        else:
            while self.lines and not self.lines[-1].strip():
                self.lines.pop()
            self.lines += ([""] if self.lines else []) + [f"[{section}]", line, "", ""]

    def remove(self, section: str, key: str) -> None:
        _end, at = self._find(section, key)
        if at >= 0:
            del self.lines[at]

    def text(self) -> str:
        return "\n".join(self.lines)


def settings_path(home: Path) -> Path:
    return home / "inis" / "PCSX2.ini"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    work = path.with_name(f".{path.name}.{os.getpid()}")
    work.write_text(text, encoding="utf-8")
    work.replace(path)


def _controller_bound(pad: dict[str, str]) -> bool:
    """Whether any of player 1's buttons is bound to something other than the keyboard."""
    return any(value and not value.startswith("Keyboard/") for key, value in pad.items() if key in PAD1)


def prepare(home: Path) -> list[str]:
    """Brings PCSX2.ini to what the app owns (see above); returns what changed, [] when nothing did. OSError is the
    caller's. The caller makes sure PCSX2 does not run."""
    path = settings_path(home)
    fresh = not path.is_file()
    before = DEFAULTS.read_text(encoding="utf-8") if fresh else path.read_text(encoding="utf-8")
    ini = IniFile(before)
    done = ["PCSX2's settings made from its own defaults"] if fresh else []
    if ini.get("UI", "SetupWizardIncomplete") != "false":
        ini.set("UI", "SetupWizardIncomplete", "false")
        done.append("its setup wizard skipped")
    if ini.get("AutoUpdater", "CheckAtStartup") != "false":
        ini.set("AutoUpdater", "CheckAtStartup", "false")
        done.append("its own updates off")
    if ini.get("UI", "HideMouseCursor") != "true":
        ini.set("UI", "HideMouseCursor", "true")
        done.append("the mouse pointer hidden in a game")
    dumps = userdata.bios_files(userdata.bios_dir(home))
    if dumps and ini.get("Filenames", "BIOS") not in {d.name for d in dumps}:
        ini.set("Filenames", "BIOS", dumps[0].name)
        done.append(f"the BIOS {dumps[0].name}")
    if not _controller_bound(ini.keys("Pad1")):
        if not ini.get("Pad1", "Type"):
            ini.set("Pad1", "Type", "DualShock2")
        for key, value in PAD1.items():
            ini.set("Pad1", key, value)
        done.append("player 1 on the first controller")
    if ini.get("Hotkeys", "ShutdownVM") is None:
        ini.set("Hotkeys", "ShutdownVM", QUIT_CHORD)
        ini.set("UI", "ConfirmShutdown", "false")
        done.append("Select + Start quits a game")
    if ini.text() != before:
        _write(path, ini.text())
    return done


def choose_bios(home: Path, name: str) -> None:
    """Makes the dump *name* in the bios folder the one PCSX2 uses."""
    path = settings_path(home)
    ini = IniFile(path.read_text(encoding="utf-8") if path.is_file() else DEFAULTS.read_text(encoding="utf-8"))
    ini.set("Filenames", "BIOS", name)
    _write(path, ini.text())


def chosen_bios(home: Path) -> str:
    return userdata.ini_value(home, "Filenames", "BIOS")


def _read(home: Path) -> IniFile:
    path = settings_path(home)
    return IniFile(path.read_text(encoding="utf-8") if path.is_file() else DEFAULTS.read_text(encoding="utf-8"))


# --- The memory card slots --------------------------------------------------------------------------------------

def set_slot(home: Path, slot: int, name: str) -> None:
    """The card file *name* in PCSX2's slot 1 or 2; "" leaves the slot empty (PCSX2 then has no card there). A card
    moved into a slot leaves the other one, as a card can be in one slot only."""
    ini = _read(home)
    for other in (1, 2):
        if other != slot and name and ini.get("MemoryCards", f"Slot{other}_Filename") == name:
            ini.set("MemoryCards", f"Slot{other}_Enable", "false")
    ini.set("MemoryCards", f"Slot{slot}_Enable", "true" if name else "false")
    if name:
        ini.set("MemoryCards", f"Slot{slot}_Filename", name)
    _write(settings_path(home), ini.text())


# --- A game's screen --------------------------------------------------------------------------------------------

def game_settings(home: Path, serial: str, crc: int) -> Path:
    """The game's own settings file, as PCSX2 names it ([Folders] GameSettings, gamesettings when not set)."""
    folder = userdata.ini_value(home, "Folders", "GameSettings") or "gamesettings"
    path = Path(os.path.expanduser(folder))
    name = f"{serial}_{crc:08X}.ini" if serial else f"{crc:08X}.ini"
    return (path if path.is_absolute() else home / path) / name


def read_screen(path: Path) -> str:
    try:
        ini = IniFile(path.read_text(encoding="utf-8"))
    except OSError:
        return ORIGINAL
    if ini.get("EmuCore/GS", "AspectRatio") == "Stretch":
        return FILL
    if ini.get("EmuCore", "EnableWideScreenPatches") == "true":
        return WIDESCREEN
    return ORIGINAL


def write_screen(path: Path, screen: str) -> None:
    """Sets how the game fills the screen; the game's other settings stay. A file left with no setting goes."""
    ini = IniFile(path.read_text(encoding="utf-8") if path.is_file() else "")
    ini.remove("EmuCore/GS", "AspectRatio")
    ini.remove("EmuCore", "EnableWideScreenPatches")
    if screen == FILL:
        ini.set("EmuCore/GS", "AspectRatio", "Stretch")
    elif screen == WIDESCREEN:
        ini.set("EmuCore", "EnableWideScreenPatches", "true")
    if any("=" in line for line in ini.lines):
        _write(path, ini.text())
    else:
        path.unlink(missing_ok=True)
