# SPDX-License-Identifier: GPL-3.0-or-later

"""The test's results as one file, to share and to load back (owner, 27-11-2026 and 29-11-2026): after a fresh
install the window then needs no new test, only Install and a restart. The file is one plain JSON text file with the
board's name, every result file's text under its name, and the sha256 of all that. Its name carries the board's
computer name, as ps5-cu-unlock-results-ps5-1.json. The files tied to one boot stay out (BOOT_FILES). Loading
checks the sha256 before it writes a file (owner, 29-11-2026). No Qt here."""

from __future__ import annotations

import hashlib
import json
import os
import socket
from pathlib import Path

from . import APP_NAME, progress

FILE_PREFIX = "ps5-cu-unlock-results"
SUFFIX = ".json"
MIME = "application/json"
BOOT_FILES = {"umr-pending", "umr-lastboot", "umr-written"}   # an attempt, a boot: meaningless after a restart


def board_name() -> str:
    """The computer name, which tells the boards apart (owner, 29-11-2026)."""
    return socket.gethostname() or "board"


def file_name() -> str:
    return f"{FILE_PREFIX}-{board_name()}{SUFFIX}"


def shared_files(folder: Path | None = None) -> list[tuple[str, Path]]:
    """(name in the file, path) of every result: the folder's own files and the logs. Other folders and the boot's
    files stay out."""
    folder = folder or progress.state_dir()
    out = []
    for sub, prefix in ((folder, ""), (folder / "logs", "logs/")):
        try:
            entries = sorted(sub.iterdir())
        except OSError:
            continue
        for path in entries:
            if path.is_file() and not path.is_symlink() and not (prefix == "" and path.name in BOOT_FILES):
                out.append((prefix + path.name, path))
    return out


def has_results(folder: Path | None = None) -> bool:
    return bool(shared_files(folder))


def share_dir() -> Path:
    """Where the file to share is made. It stays there until the next share, so a slow upload can still read it."""
    return Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "ps5-cu-bisect" / "share"


def _text(body: bytes) -> str:
    """A result file as JSON text. A byte that is not UTF-8 survives the trip as an escaped surrogate."""
    return body.decode("utf-8", errors="surrogateescape")


def _sha256(board: str, files: dict[str, str]) -> str:
    """The sha256 of the board's name and every file, in one fixed form."""
    plain = json.dumps({"board": board, "files": files}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(plain.encode()).hexdigest()


def pack(folder: Path | None = None, out_dir: Path | None = None) -> Path:
    """Writes the results file and returns its path."""
    out_dir = out_dir or share_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / file_name()
    board = board_name()
    files = {name: _text(src.read_bytes()) for name, src in shared_files(folder)}
    body = {"board": board, "files": files, "sha256": _sha256(board, files)}
    path.write_text(json.dumps(body, indent=2) + "\n")
    return path


def _plain(name: str) -> bool:
    """Only the names pack writes: a file name, or logs/ and a file name."""
    parts = name.split("/")
    if len(parts) == 2 and parts[0] == "logs":
        parts = parts[1:]
    return len(parts) == 1 and parts[0] not in ("", ".", "..") and "\\" not in parts[0] and "\0" not in parts[0]


def unpack(path: Path, folder: Path | None = None) -> int:
    """Puts the results of a file from pack back, and returns how many files. The sha256 must match, or nothing is
    written. ValueError says why it can't."""
    folder = folder or progress.state_dir()
    path = Path(path)
    not_ours = f"{path.name} is not a results file of {APP_NAME}."
    if not path.name.startswith(FILE_PREFIX):
        raise ValueError(not_ours)
    try:
        body = json.loads(path.read_text())
        board, files, digest = body["board"], body["files"], body["sha256"]
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError(not_ours) from None
    if not (isinstance(board, str) and isinstance(files, dict) and isinstance(digest, str)
            and all(isinstance(text, str) for text in files.values())):
        raise ValueError(not_ours)
    if _sha256(board, files) != digest:
        raise ValueError(f"{path.name} is damaged or changed: its sha256 check fails. Nothing was loaded.")
    if not files or not all(_plain(name) for name in files):
        raise ValueError(f"{path.name} holds other files than results. Nothing was loaded.")
    (folder / "logs").mkdir(parents=True, exist_ok=True)
    for directory in (folder, folder / "logs"):
        directory.chmod(0o700)                               # as the script keeps them
    for name, text in files.items():
        (folder / name).write_bytes(text.encode("utf-8", errors="surrogateescape"))
    return len(files)
