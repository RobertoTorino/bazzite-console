# SPDX-License-Identifier: GPL-3.0-or-later
"""results.py writes the test's results into one JSON file and loads them back: the boot's files stay out, and a file
whose sha256 check fails loads nothing."""

from __future__ import annotations

import json

import pytest

from cu_bisect import progress, results, share


def make_results(folder):
    (folder / "logs").mkdir(parents=True)
    (folder / "umr-config").write_text("BASE=0x07,0x07,0x07,0x0b\nROUNDS=3\nTIME=180\n")
    (folder / "umr-runs.tsv").write_text("2026-11-23 21:00:00\tabcd\t1\tcontrol\t0x07\tPASS\n")
    (folder / "tools-wizard").write_text("phase=combined\nlevel=32\n")
    (folder / "logs" / "r1-control.log").write_text("passed\n")
    for name in results.BOOT_FILES:
        (folder / name).write_text("boot\n")
    (folder / "work").mkdir()
    (folder / "work" / "big.bin").write_bytes(b"x")
    return folder


def rewrite(path, change, sha=True):
    """The file again, after change(body) on its JSON. sha=True writes a matching sha256, as a deliberate edit could."""
    body = json.loads(path.read_text())
    change(body)
    if sha:
        body["sha256"] = results._sha256(body["board"], body["files"])
    path.write_text(json.dumps(body))


def test_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(results, "board_name", lambda: "ps5-1")
    folder = make_results(tmp_path / "a")
    (folder / "odd").write_bytes(b"\xff\xfe not utf-8\n")
    path = results.pack(folder, tmp_path / "out")
    assert path.name == "ps5-cu-unlock-results-ps5-1.json"
    body = json.loads(path.read_text())
    assert body["board"] == "ps5-1"
    assert sorted(body["files"]) == ["odd", "tools-wizard", "umr-config", "umr-runs.tsv"]
    assert body["files"]["umr-config"].startswith("BASE=0x07,0x07,0x07,0x0b\n")
    target = tmp_path / "b"
    assert results.unpack(path, target) == 4
    assert (target / "umr-config").read_text().startswith("BASE=0x07")
    assert (target / "odd").read_bytes() == b"\xff\xfe not utf-8\n"
    assert progress.load(target).base == "0x07,0x07,0x07,0x0b"


def test_older_file_with_logs_loads(tmp_path):
    """A file shared before 02-12-2026 also holds the logs. It still loads, logs included."""
    path = results.pack(make_results(tmp_path / "a"), tmp_path / "out")
    rewrite(path, lambda body: body["files"].update({"logs/r1-control.log": "passed\n"}))
    target = tmp_path / "b"
    assert results.unpack(path, target) == 4
    assert (target / "logs" / "r1-control.log").read_text() == "passed\n"


def test_boot_files_and_folders_stay_out(tmp_path):
    names = [name for name, _ in results.shared_files(make_results(tmp_path / "a"))]
    assert not set(names) & results.BOOT_FILES
    assert not [name for name in names if name.startswith("logs")]           # only the results (owner, 02-12-2026)
    assert "work/big.bin" not in names
    assert not results.has_results(tmp_path / "empty")


@pytest.mark.parametrize("change", [
    lambda body: body["files"].update({"umr-config": "BASE=0x1f,0x1f,0x1f,0x1f\n"}),    # a changed result
    lambda body: body["files"].pop("tools-wizard"),                                    # a result missing
    lambda body: body.update(board="ps5-2"),                                         # another board's name
])
def test_changed_file_loads_nothing(tmp_path, change):
    path = results.pack(make_results(tmp_path / "a"), tmp_path / "out")
    rewrite(path, change, sha=False)
    with pytest.raises(ValueError, match="sha256"):
        results.unpack(path, tmp_path / "b")
    assert not (tmp_path / "b").exists()


@pytest.mark.parametrize("name", ["../outside", "/tmp/outside", "work/big.bin", "logs/../../outside"])
def test_path_outside_the_folder_loads_nothing(tmp_path, name):
    path = results.pack(make_results(tmp_path / "a"), tmp_path / "out")
    rewrite(path, lambda body: body["files"].update({name: "evil\n"}))
    with pytest.raises(ValueError, match="other files"):
        results.unpack(path, tmp_path / "b")
    assert not (tmp_path / "b").exists() and not (tmp_path / "outside").exists()


def test_other_file_is_refused(tmp_path):
    other = tmp_path / "holiday.json"
    other.write_text("{}")
    with pytest.raises(ValueError, match="not a results file"):
        results.unpack(other, tmp_path / "b")
    for text in ("not json", "[]", '{"board": "x"}', '{"board": "x", "files": {"a": 1}, "sha256": ""}'):
        broken = tmp_path / "ps5-cu-unlock-results-x.json"
        broken.write_text(text)
        with pytest.raises(ValueError, match="not a results file"):
            results.unpack(broken, tmp_path / "b")


def test_share_widget(tmp_path):
    file = tmp_path / "ps5-cu-unlock-results-ps5-1.json"
    argv, env = share.command(file, tmp_path / "list", {"XDG_DATA_DIRS": "/usr/share"})
    assert argv == ["plasmawindowed", share.WIDGET_ID]
    assert env["XDG_DATA_DIRS"] == f"{tmp_path / 'list'}:/usr/share"
    package = tmp_path / "list" / "plasma" / "plasmoids" / share.WIDGET_ID
    qml = (package / "contents" / "ui" / "main.qml").read_text()
    assert qml.startswith("// SPDX-License-Identifier: GPL-3.0-or-later")
    assert f'"urls": ["{file.as_uri()}"]' in qml
    assert '"mimeType": "application/json"' in qml
    # Google Drive opens in the browser, without KDE's own upload (owner, 02-12-2026).
    assert f'Qt.openUrlExternally("{share.DRIVE_URL}")' in qml
    # The window says what was done and closes a few seconds later: by then the browser has Google Drive's address
    # (owner, 02-12-2026: nothing opened, and a window that just vanished left you guessing).
    assert f"page.finish({json.dumps(share.DRIVE_DONE)})" in qml and f"page.finish({json.dumps(share.COPIED)})" in qml
    assert "interval: 5000" in qml
    assert 'if (error === 0 && page.chosen === "bluetoothplugin")' in qml      # Bluetooth's own window says it
    assert f'disabledPlugins: ["saveasplugin", "{share.DRIVE_PLUGIN}"]' in qml
    # Only Copy to clipboard and Bluetooth of KDE's list, and the app's icon in the title bar (owner, 02-12-2026).
    assert 'shown: ["clipboardplugin", "bluetoothplugin"].includes(pluginId)' in qml
    meta = json.loads((package / "metadata.json").read_text())
    assert meta["KPlugin"]["Id"] == share.WIDGET_ID
    assert meta["KPlugin"]["Icon"] == str(share.ICON_PATH) and share.ICON_PATH.is_file()
