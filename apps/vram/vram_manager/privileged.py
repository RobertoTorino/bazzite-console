# SPDX-License-Identifier: GPL-3.0-or-later
"""Running the loader helper (loader.py: vram.txt and cmdline.txt), the swap layout's helper (swap.py) and the memory
guard's (guard.py) as root through polkit, and the report of a read of the loader's files.

A helper runs with the system Python in isolated mode (-I), so nothing from the user's environment or the
current folder is imported into the root process; it needs only the standard library. run_command() runs any
command while the window stays responsive: the password dialog (pkexec's) is another process's, and the window
must keep painting under it."""

from __future__ import annotations

import json
import shutil
import socket
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from . import guard, loader, swap

LOADER_SCRIPT = Path(loader.__file__).resolve()
SWAP_SCRIPT = Path(swap.__file__).resolve()
GUARD_SCRIPT = Path(guard.__file__).resolve()
SYSTEM_PYTHON = Path("/usr/bin/python3")
NOT_INSTALLED = -2                      # run_command: the command is not on this system (kargs.py has the same)
FAILED = -1                             # run_command: it did not start, or did not end in time
TIMEOUT_MS = 600_000                    # the password dialog waits for you


@dataclass(frozen=True)
class Result:
    ok: bool
    data: dict
    error: str


def command(args: list[str], script: Path = LOADER_SCRIPT) -> list[str]:
    python = str(SYSTEM_PYTHON) if SYSTEM_PYTHON.is_file() else sys.executable
    return ["pkexec", python, "-I", str(script), *args]


def parse(code: int, stdout: str) -> Result:
    """The helper prints one JSON object; pkexec exits with 126 or 127 when the password dialog is canceled."""
    if code in (126, 127):
        return Result(False, {}, "Not authorized: the password dialog was canceled or refused.")
    for line in reversed(stdout.strip().splitlines()):
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            return Result(bool(data.get("ok")), data, data.get("error", ""))
    return Result(False, {}, f"The helper stopped with exit code {code} without an answer:\n{stdout.strip()}")


def run_command(cmd: list[str], timeout_ms: int = TIMEOUT_MS) -> tuple[int, str, str]:
    """Runs *cmd* and waits for it, keeping the window responsive: (exit code, stdout, stderr). A command that is
    not installed answers NOT_INSTALLED without starting; one that does not start or end in ten minutes answers
    FAILED, with the reason in stderr."""
    from PyQt6.QtCore import QEventLoop, QProcess, QTimer
    if shutil.which(cmd[0]) is None:
        return NOT_INSTALLED, "", f"{cmd[0]} is not installed."
    process = QProcess()
    loop = QEventLoop()
    process.finished.connect(loop.quit)
    process.errorOccurred.connect(lambda _e: loop.quit())
    process.start(cmd[0], cmd[1:])
    if not process.waitForStarted(5000):
        return FAILED, "", f"Could not start {cmd[0]}: {process.errorString()}"
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    if process.state() != QProcess.ProcessState.NotRunning:
        process.kill()
        process.waitForFinished(5000)
        return FAILED, "", f"{cmd[0]} did not finish in {timeout_ms // 1000} seconds and was stopped."
    out = bytes(process.readAllStandardOutput()).decode("utf-8", "replace")
    err = bytes(process.readAllStandardError()).decode("utf-8", "replace")
    return process.exitCode(), out, err


def run(args: list[str], script: Path = LOADER_SCRIPT) -> Result:
    """Runs a helper and waits for it, keeping the window responsive while the password dialog is up."""
    cmd = command(args, script)
    code, out, err = run_command(cmd)
    if code in (NOT_INSTALLED, FAILED):
        return Result(False, {}, err)
    return parse(code, out + ("\n" + err if err.strip() and not out.strip() else ""))


def run_swap(args: list[str]) -> Result:
    """The swap layout's helper (swap.py)."""
    return run(args, SWAP_SCRIPT)


def run_guard(args: list[str]) -> Result:
    """The memory guard's helper (guard.py)."""
    return run(args, GUARD_SCRIPT)


def report(data: dict, boot: Path = loader.BOOT, now: float | None = None) -> str:
    """A read of the loader's files as text: where they come from, the split vram.txt asks for and both files."""
    mb = data.get("vram_mb")
    lines = [
        f"host       {socket.gethostname()}",
        f"time       {time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(now))}",
        f"folder     {boot}",
        "",
        f"split      {f'{mb} MiB' if mb else 'not set'}",
        f"{loader.VRAM_FILE}:",
        "  " + (data.get("vram", "").strip() or "(not there)"),
        f"{loader.CMDLINE_FILE}:",
        "  " + (data.get("cmdline", "").strip() or "(not there)"),
    ]
    return "\n".join(lines) + "\n"
