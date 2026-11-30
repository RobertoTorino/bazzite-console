# SPDX-License-Identifier: GPL-3.0-or-later
"""The PS5 loader's files on its FAT partition, /boot/efi, and the root helper that writes them (owner, 30-11-2026:
the PS5 twin writes vram.txt and cmdline.txt where the BC-250 twin writes CMOS and uses rpm-ostree).

The loader reads both files when it starts Linux; the kernel never reads them (the wiki's boot-partition chapter):

    vram.txt     one hex number, the bytes of the memory the loader sets aside as fixed VRAM: 0x20000000 is 512 MiB,
                 the loader's default
    cmdline.txt  the kernel command line, one line; ttm.pages_limit and the GPU driver options of kargs.DRIVER are
                 the words this app changes in it

A write goes like PS5 Quickfix's Boot Command Line (quickfix/system.py, cmdline save): a dated backup of the file
beside it (<name>.bak-YYYYMMDD-HHMMSS), the new text through a temporary file with fsync, no chmod (FAT), and the
file read back. A command line without root= is never written: the board would not start Linux with it.

Run as root (through pkexec) with the system Python, standard library only:

    python3 -I loader.py --read                     vram.txt and cmdline.txt, as JSON
    python3 -I loader.py --set-vram 6144            vram.txt for a split of 6144 MiB; JSON with before and after
    python3 -I loader.py --kargs PAGES|none [--driver on|off]
                                                    ttm.pages_limit (none: removed) and the driver options in or out
                                                    in cmdline.txt; JSON with the line before and after

Takes effect at the next boot. Nothing else on the partition is written."""

from __future__ import annotations

import datetime
import json
import os
import shutil
import sys
from pathlib import Path

BOOT = Path("/boot/efi")                 # the loader's partition
VRAM_FILE = "vram.txt"
CMDLINE_FILE = "cmdline.txt"
MIB = 1 << 20
DEFAULT_MB = 512                        # 0x20000000, the loader's default (the wiki's boot-partition chapter)
# The splits this app writes, as the BC-250 twin offers them: above 10 GB the system keeps less than 6 GB of RAM.
VRAM_MIN, VRAM_MAX, VRAM_STEP = 512, 10240, 16

KEY = "ttm.pages_limit"
# The PS5 emulator profile's GPU driver options; kargs.DRIVER is the same tuple (this file imports nothing of the app).
DRIVER = ("amdgpu.sched_policy=2", "amdgpu.vm_update_mode=0", "amdgpu.cwsr_enable=0")


class LoaderError(Exception):
    pass


def parse_vram(text: str) -> int | None:
    """The split in MiB that vram.txt's hex number asks for; None when the text is no such number."""
    words = text.split()
    try:
        value = int(words[0], 16) if len(words) == 1 else 0
    except ValueError:
        return None
    return value // MIB or None


def vram_text(mb: int) -> str:
    return f"0x{mb * MIB:08X}\n"


def check_vram(mb: int) -> None:
    if not VRAM_MIN <= mb <= VRAM_MAX or mb % VRAM_STEP:
        raise LoaderError(f"A split of {mb} MiB is not one this app writes: {VRAM_MIN} to {VRAM_MAX} MiB, in steps "
                          f"of {VRAM_STEP} MiB.")


def read_file(path: Path) -> str | None:
    """A file's text; "" when it is not there, None when your user may not read it."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError):
        return None


def read_vram(boot: Path = BOOT) -> int | None:
    """The split vram.txt asks for the next boot, in MiB; None when it is not there, not readable or no number."""
    text = read_file(boot / VRAM_FILE)
    return parse_vram(text) if text else None


def split_problem(boot: Path = BOOT) -> str:
    """Why the split cannot be written ("" when it can): the loader's partition is not mounted."""
    return "" if boot.is_dir() else f"{boot} is not there. Is the loader's partition mounted?"


def line_problem(text: str) -> str:
    """Why *text* cannot be the kernel command line ("" when it can): one line, with the root= of the system."""
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        return f"{CMDLINE_FILE} is not one line, so the app does not change it."
    if not any(word.startswith("root=") for word in lines[0].split()):
        return f"{CMDLINE_FILE} has no root=, so the app does not change it."
    return ""


def with_kargs(line: str, pages: int | None, driver: bool | None) -> str:
    """*line* with ttm.pages_limit set to *pages* (None: removed) and, with *driver*, DRIVER's words in (True) or out
    (False). Every other word stays where it is; a new word goes at the end."""
    words = [w for w in line.split() if not w.startswith(KEY + "=")]
    if pages is not None:
        words.append(f"{KEY}={pages}")
    if driver is not None:
        keys = {w.split("=", 1)[0] for w in DRIVER}
        if driver:
            words = [w for w in words if w.split("=", 1)[0] not in keys] + list(DRIVER)
        else:
            words = [w for w in words if w not in DRIVER]
    return " ".join(words)


# --- The helper ------------------------------------------------------------------------------------------------

def write(path: Path, text: str) -> str:
    """Writes *text* over *path* after a dated backup of it beside it, and reads it back; returns the backup's name
    ("" when there was no file)."""
    if not path.parent.is_dir():
        raise LoaderError(f"{path.parent} is not there. Is the loader's partition mounted?")
    backup = ""
    if path.is_file():
        target = path.with_name(f"{path.name}.bak-{datetime.datetime.now():%Y%m%d-%H%M%S}")
        shutil.copyfile(path, target)
        backup = target.name
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as out:      # no chmod: the loader's partition is FAT
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)
    if path.read_text(encoding="utf-8") != text:
        raise LoaderError(f"{path} did not keep the new text.")
    return backup


def do_read(boot: Path) -> dict:
    vram, line = read_file(boot / VRAM_FILE), read_file(boot / CMDLINE_FILE)
    return {"ok": True, "vram": vram or "", "cmdline": line or "", "vram_mb": parse_vram(vram or "")}


def do_set_vram(boot: Path, mb: int) -> dict:
    check_vram(mb)
    path = boot / VRAM_FILE
    before = read_file(path) or ""
    backup = write(path, vram_text(mb))
    return {"ok": True, "before_mb": parse_vram(before), "after_mb": mb, "backup": backup}


def do_kargs(boot: Path, pages: int | None, driver: bool | None) -> dict:
    path = boot / CMDLINE_FILE
    before = read_file(path)
    if not before:
        raise LoaderError(f"{path} is not there, so the app does not write a new one.")
    problem = line_problem(before)
    if problem:
        raise LoaderError(problem)
    line = before.strip()
    after = with_kargs(line, pages, driver)
    if after == line:
        return {"ok": True, "before": line, "after": line, "backup": ""}
    backup = write(path, after + "\n")
    return {"ok": True, "before": line, "after": after, "backup": backup}


def main(argv: list[str] | None = None, boot: Path = BOOT) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="loader.py", description="The PS5 loader's vram.txt and cmdline.txt "
                                                                   "(root helper)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--read", action="store_true")
    group.add_argument("--set-vram", type=int, metavar="MB")
    group.add_argument("--kargs", metavar="PAGES|none")
    parser.add_argument("--driver", choices=("on", "off"))
    args = parser.parse_args(argv)
    try:
        if args.read:
            result = do_read(boot)
        elif args.set_vram is not None:
            result = do_set_vram(boot, args.set_vram)
        else:
            try:
                pages = None if args.kargs == "none" else int(args.kargs)
            except ValueError:
                raise LoaderError(f"{args.kargs} is not a number of pages.") from None
            driver = None if args.driver is None else args.driver == "on"
            result = do_kargs(boot, pages, driver)
    except (LoaderError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
