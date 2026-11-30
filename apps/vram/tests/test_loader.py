# SPDX-License-Identifier: GPL-3.0-or-later
"""The loader helper on a folder of the test: vram.txt and cmdline.txt as the wiki's boot-partition chapter has
them, a dated backup before each write, and nothing written that the board could not start with."""
import json

import pytest

from vram_manager import loader

LINE = "root=LABEL=bazzite rw rootwait console=tty0 mitigations=off"


@pytest.fixture
def boot(tmp_path):
    folder = tmp_path / "boot/efi"
    folder.mkdir(parents=True)
    (folder / "vram.txt").write_text("0x20000000\n")
    (folder / "cmdline.txt").write_text(LINE + "\n")
    return folder


def backups(boot, name):
    return sorted(p.name for p in boot.glob(f"{name}.bak-*"))


def test_vram_txt():
    assert loader.parse_vram("0x20000000\n") == 512 and loader.parse_vram("0x80000000") == 2048
    assert loader.parse_vram("") is None and loader.parse_vram("none") is None and loader.parse_vram("0x0") is None
    assert loader.vram_text(512) == "0x20000000\n" and loader.vram_text(6144) == "0x180000000\n"
    assert loader.parse_vram(loader.vram_text(10240)) == 10240


def test_set_vram_keeps_a_backup(boot):
    assert loader.read_vram(boot) == 512
    data = loader.do_set_vram(boot, 6144)
    assert data["before_mb"] == 512 and data["after_mb"] == 6144 and loader.read_vram(boot) == 6144
    assert backups(boot, "vram.txt") == [data["backup"]]
    assert (boot / data["backup"]).read_text() == "0x20000000\n"
    assert not (boot / "vram.txt.tmp").exists()


def test_set_vram_refuses_other_sizes(boot):
    for mb in (256, 10256, 1000):
        with pytest.raises(loader.LoaderError, match="not one this app writes"):
            loader.do_set_vram(boot, mb)
    assert loader.read_vram(boot) == 512 and backups(boot, "vram.txt") == []


def test_kargs_changes_only_its_words(boot):
    data = loader.do_kargs(boot, 3014656, None)
    assert data["after"] == LINE + " ttm.pages_limit=3014656"
    assert (boot / "cmdline.txt").read_text() == LINE + " ttm.pages_limit=3014656\n"
    assert len(backups(boot, "cmdline.txt")) == 1
    assert loader.do_kargs(boot, 4194304, True)["after"] == (LINE + " ttm.pages_limit=4194304 "
                                                             + " ".join(loader.DRIVER))
    assert loader.do_kargs(boot, None, False)["after"] == LINE


def test_kargs_with_nothing_to_change_writes_nothing(boot):
    assert loader.do_kargs(boot, None, None) == {"ok": True, "before": LINE, "after": LINE, "backup": ""}
    assert backups(boot, "cmdline.txt") == []


def test_driver_options_in_and_out():
    """In: a key written with another value is replaced. Out: only the profile's own words go."""
    line = "root=LABEL=x amdgpu.cwsr_enable=1 amdgpu.ppfeaturemask=1"
    assert loader.with_kargs(line, None, True) == ("root=LABEL=x amdgpu.ppfeaturemask=1 " + " ".join(loader.DRIVER))
    assert loader.with_kargs(line, None, False) == line                     # cwsr_enable=1 is not ours
    assert loader.with_kargs("root=LABEL=x ttm.pages_limit=1 ttm.pages_limit=2", 3, None) == (
        "root=LABEL=x ttm.pages_limit=3")


def test_a_line_the_board_cannot_start_with_is_never_written(boot):
    (boot / "cmdline.txt").write_text("rw quiet\n")
    with pytest.raises(loader.LoaderError, match="has no root="):
        loader.do_kargs(boot, 3014656, None)
    (boot / "cmdline.txt").write_text(LINE + "\nmore\n")
    with pytest.raises(loader.LoaderError, match="not one line"):
        loader.do_kargs(boot, 3014656, None)
    (boot / "cmdline.txt").unlink()
    with pytest.raises(loader.LoaderError, match="is not there"):
        loader.do_kargs(boot, 3014656, None)
    assert backups(boot, "cmdline.txt") == []


def test_split_problem(boot, tmp_path):
    assert loader.split_problem(boot) == ""
    assert "Is the loader's partition mounted?" in loader.split_problem(tmp_path / "none")


def test_main(boot, capsys):
    assert loader.main(["--read"], boot) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["vram_mb"] == 512 and out["cmdline"].strip() == LINE
    assert loader.main(["--set-vram", "8192"], boot) == 0
    assert json.loads(capsys.readouterr().out)["after_mb"] == 8192
    assert loader.main(["--kargs", "none", "--driver", "on"], boot) == 0
    assert json.loads(capsys.readouterr().out)["after"] == LINE + " " + " ".join(loader.DRIVER)
    assert loader.main(["--kargs", "many"], boot) == 1
    assert "not a number of pages" in json.loads(capsys.readouterr().out)["error"]
    assert loader.main(["--set-vram", "8192"], boot / "none") == 1
    assert "Is the loader's partition mounted?" in json.loads(capsys.readouterr().out)["error"]
