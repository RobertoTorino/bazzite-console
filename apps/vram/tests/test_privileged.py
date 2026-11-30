# SPDX-License-Identifier: GPL-3.0-or-later
import json

from vram_manager import loader, privileged


def test_command_runs_the_helper_isolated():
    cmd = privileged.command(["--read"])
    assert cmd[0] == "pkexec" and cmd[2] == "-I"
    assert privileged.run_command(["no-such-command-ps5"])[0] == privileged.NOT_INSTALLED
    assert cmd[3].endswith("vram_manager/loader.py") and cmd[4:] == ["--read"]


def test_parse():
    assert privileged.parse(126, "").error.startswith("Not authorized")
    ok = privileged.parse(0, 'noise\n{"ok": true, "block": {}}\n')
    assert ok.ok and ok.data == {"ok": True, "block": {}}
    bad = privileged.parse(1, '{"ok": false, "error": "no"}')
    assert not bad.ok and bad.error == "no"
    assert "exit code 2" in privileged.parse(2, "Traceback").error


def test_report(tmp_path):
    boot = tmp_path / "boot/efi"
    boot.mkdir(parents=True)
    (boot / "vram.txt").write_text("0x20000000\n")
    (boot / "cmdline.txt").write_text("root=LABEL=bazzite rw\n")
    text = privileged.report(json.loads(json.dumps(loader.do_read(boot))), boot, now=0)
    assert f"folder     {boot}" in text and "split      512 MiB" in text
    assert "vram.txt:\n  0x20000000\n" in text and "cmdline.txt:\n  root=LABEL=bazzite rw\n" in text
    (boot / "vram.txt").unlink()
    text = privileged.report(json.loads(json.dumps(loader.do_read(boot))), boot, now=0)
    assert "split      not set" in text and "vram.txt:\n  (not there)" in text
