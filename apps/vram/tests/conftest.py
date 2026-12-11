# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared fixtures: an offscreen QApplication, settings and data in a temp folder, a fake /sys and /proc with the
figures of the BC-250 twin's tests, a 6 GB split (as on the owner's BC-250 boards) with the live figures of one of
them: 924 MiB of VRAM and 280 MiB of GTT in use, 3 GiB of RAM available and zram holding 2.2 GiB in 663 MiB of RAM, and a fake loader partition
with vram.txt and cmdline.txt for that split and the kernel arguments of that boot."""

from __future__ import annotations

import contextlib
import importlib
import io
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# The PyQt6 modules the app and its tests import later, imported before a widget exists: Python crashed when
# the garbage collector destroyed a leftover widget inside such an import (tools/tests/test_qt_imports.py).
for module in ("QtNetwork",):
    try:
        importlib.import_module(f"PyQt6.{module}")
    except ImportError:                 # not in this environment: the code that imports it says so
        pass
CORE = Path(__file__).resolve().parents[3] / "core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))           # ps5_core from the checkout, as the installer bundles it
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vram_manager import loader  # noqa: E402 (after the path)

MIB = 1024 * 1024


@pytest.fixture(scope="session")
def qapp():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture(autouse=True)
def settings_dir(tmp_path, monkeypatch):
    """The app keeps an .ini (AppInfo.settings_ini), so this also keeps the tests out of the Windows registry."""
    from PyQt6.QtCore import QSettings
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config-home"))    # the resume entry (resume.py)
    return tmp_path / "settings"


@pytest.fixture(autouse=True)
def no_notifications_or_kills(monkeypatch):
    """No test shows a desktop notification or ends a real unit."""
    from vram_manager import watch
    monkeypatch.setattr(watch, "_notify", lambda *a, **k: None)
    monkeypatch.setattr(watch, "_kill", lambda unit: 1)


@pytest.fixture(autouse=True)
def no_real_managers(monkeypatch):
    """The window lists no emulator manager of the machine that runs the tests: its Steam and ~/.local/bin stay out."""
    from vram_manager import main_window
    monkeypatch.setattr(main_window.MainWindow, "game_managers", lambda self: {})


@pytest.fixture(autouse=True)
def roomy_disk(monkeypatch):
    """The swap file's disk has 100 GiB free, whatever the temp folder's file system has."""
    from vram_manager import swap
    monkeypatch.setattr(swap, "free_mib", lambda _var=None: 100 * 1024)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")


@pytest.fixture
def sys_root(tmp_path) -> Path:
    root = tmp_path / "sys"
    write(root / "class/dmi/id/bios_vendor", "American Megatrends Inc.")
    write(root / "class/dmi/id/bios_version", "P5.00")
    write(root / "class/dmi/id/bios_date", "05/03/2022")
    write(root / "kernel/security/lockdown", "[none] integrity confidentiality")
    dev = root / "class/drm/card1/device"
    write(dev / "mem_info_vram_total", str(6144 * MIB))
    write(dev / "mem_info_gtt_total", str(9650 * MIB))
    write(dev / "mem_info_vram_used", str(924 * MIB))
    write(dev / "mem_info_gtt_used", str(280 * MIB))
    write(root / "module/ttm/parameters/pages_limit", "3014656")
    write(root / "module/zswap/parameters/enabled", "N")
    write(root / "module/zswap/parameters/max_pool_percent", "20")
    write(root / "module/zswap/parameters/compressor", "zstd")
    write(root / "block/zram0/mm_stat", "2377252864 671759750 694964224        0 832544768     5198    50004    37212    61443")
    write(root / "block/zram0/comp_algorithm", "lzo-rle lzo lz4 lz4hc [zstd] deflate 842")
    return root


@pytest.fixture
def proc_root(tmp_path) -> Path:
    root = tmp_path / "proc"
    write(root / "meminfo", "MemTotal:        9882080 kB\nMemFree:  1000 kB\nMemAvailable:    3094976 kB\n"
                            "Zswap:                 0 kB\nZswapped:              0 kB")
    write(root / "swaps", "Filename\tType\tSize\tUsed\tPriority\n/dev/zram0  partition\t4940796\t2498340\t100")
    write(root / "cmdline", "BOOT_IMAGE=x rw mitigations=off ttm.pages_limit=3014656 zswap.enabled=0")
    write(root / "sys/vm/swappiness", "10")
    write(root / "sys/kernel/random/boot_id", "boot-1")
    return root


CMDLINE = "root=LABEL=bazzite rw mitigations=off ttm.pages_limit=3014656 zswap.enabled=0"


class FakeLoader:
    """The PS5 loader's partition as the window sees it: vram.txt and cmdline.txt in a folder of the test, which the
    helper's own code (loader.py) changes, as pkexec would run it. bind() makes the folder; *arguments* and
    *vram_mb* are what it holds at the start (vram_mb 0: no vram.txt). error: what every helper call answers instead."""

    def __init__(self, arguments: str = CMDLINE, vram_mb: int = 6144):
        self.start = (arguments, vram_mb)
        self.boot: Path | None = None
        self.calls: list[list[str]] = []
        self.error = ""

    def bind(self, boot: Path) -> Path:
        if self.boot is None:
            self.boot = boot
            boot.mkdir(parents=True, exist_ok=True)
            arguments, vram_mb = self.start
            (boot / loader.CMDLINE_FILE).write_text(arguments + "\n")
            if vram_mb:
                (boot / loader.VRAM_FILE).write_text(loader.vram_text(vram_mb))
        return self.boot

    def __call__(self, args: list[str]):
        from vram_manager import privileged
        self.calls.append(args)
        if self.error:
            return privileged.Result(False, {}, self.error)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            loader.main(args, self.boot)
        return privileged.parse(0, out.getvalue())

    @property
    def arguments(self) -> str:
        return (self.boot / loader.CMDLINE_FILE).read_text().strip()

    @arguments.setter
    def arguments(self, text: str) -> None:
        (self.boot / loader.CMDLINE_FILE).write_text(text + "\n")

    @property
    def uma(self) -> int | None:
        return loader.read_vram(self.boot)

    def writes(self) -> list[list[str]]:
        """The helper calls that change a file."""
        return [c for c in self.calls if c[0] != "--read"]
