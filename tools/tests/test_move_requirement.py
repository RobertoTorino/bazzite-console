# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/move_requirement.py on a fake PyPI and a small copy of the suite, no network: the new cap, a "<=" cap
refused, a move that writes the requirements, the catalog, the copies in requirements-dev.txt and the wiki and the
CHANGELOGs and names what is left, a dry run that writes nothing, and the tests of what changed, run and failing."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import move_requirement  # noqa: E402

FILE = [{"filename": "x.whl", "yanked": False}]
START = "Changelog: 01-12-2026 10:00:00\n\nRelease 0.1.0.\n"
CATALOG = """# SPDX-License-Identifier: GPL-3.0-or-later
[[dependency]]
name = "PyQt6"
description = "Qt."

[[dependency.source]]
owner = "portal"
specifier = ">=6.11,<7"

[[dependency]]
name = "cryptography"
description = "Ciphers."

[[dependency.source]]
owner = "alpha"
specifier = ">=44,<51"

[[dependency.source]]
owner = "beta"
specifier = ">=42,<51"

[[dependency.source]]
owner = "gamma"
specifier = ">=42,<52"
"""


def pypi(*versions: str):
    def get(url: str) -> bytes:
        return json.dumps({"releases": {version: FILE for version in versions}}).encode()
    return get


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def suite(tmp_path: Path) -> Path:
    """The portal, core, three apps with cryptography (gamma already takes 51), Nexus Dependencies with a development
    requirement, a wiki page and a test that still names a cap."""
    write(tmp_path / "CHANGELOG", START)
    write(tmp_path / "portal" / "requirements.txt", "# SPDX-License-Identifier: GPL-3.0-or-later\nPyQt6>=6.11,<7\n")
    write(tmp_path / "portal" / "apps.toml", '[apps.alpha]\nname = "PS5 Alpha"\n\n[apps.beta]\nname = "PS5 Beta"'
                                             '\n\n[apps.gamma]\nname = "PS5 Gamma"\n')
    write(tmp_path / "core" / "pyproject.toml", '[project]\ndependencies = ["PyQt6>=6.11,<7"]\n')
    for key, specifier in (("alpha", ">=44,<51"), ("beta", ">=42,<51"), ("gamma", ">=42,<52")):
        write(tmp_path / "apps" / key / "requirements.txt", f"PyQt6>=6.11,<7\ncryptography{specifier}\n")
        write(tmp_path / "apps" / key / "CHANGELOG", START)
    write(tmp_path / "apps" / "beta" / "tests" / "test_x.py", 'WANTED = ">=42,<51"\n')
    write(tmp_path / move_requirement.CATALOG, CATALOG)
    write(tmp_path / "dev" / "deps" / "CHANGELOG", START)
    write(tmp_path / "dev" / "deps" / "requirements-dev.txt", "-r ../../requirements-dev.txt\ncryptography>=42,<51\n")
    write(tmp_path / "docs" / "apps" / "beta.md", "Beta needs `cryptography>=42,<51`, not `cryptography>=42,<510`.\n")
    return tmp_path


@pytest.mark.parametrize("bound, latest, new", [
    ("51", "51.0.1", "52"), ("7", "7.0", "8"), ("6.12", "6.12.1", "6.13"), ("2", "3.1", "4"), ("1.4", "2", "2.1")])
def test_the_new_cap_is_just_above_the_release(bound, latest, new):
    assert move_requirement.new_cap(bound, latest) == new


def test_a_less_or_equal_cap_is_refused():
    requirement = move_requirement.Requirement("alpha", "cryptography", ">=42,<=51.0", Path("requirements.txt"))
    with pytest.raises(move_requirement.CheckError, match="no plain < cap"):
        move_requirement.raised(requirement, "51.1")


def test_a_copy_is_the_requirement_written_out_whole():
    pattern = move_requirement.written_as("PyQt6>=6.11,<7")
    assert pattern.search("`PyQt6>=6.11,<7` and") and pattern.search("PyQt6>=6.11,<7\n")
    assert not pattern.search("PyQt6-Charts>=6.11,<7") and not pattern.search("PyQt6>=6.11,<70")
    assert not move_requirement.written_as("Charts>=6.11,<7").search("PyQt6-Charts>=6.11,<7")


def test_move_raises_the_caps_that_leave_the_release_out(tmp_path, capsys):
    root = suite(tmp_path)
    before = {path: path.read_text(encoding="utf-8") for path in root.rglob("*") if path.is_file()}
    assert move_requirement.move("cryptography", pypi("50.0.2", "51.0.1"), dry_run=True, suite=root).changed
    assert {path: path.read_text(encoding="utf-8") for path in before} == before      # a dry run writes nothing
    out = capsys.readouterr().out
    assert "would raise the cap to take 51.0.1" in out and "PS5 Alpha: >=44,<51 -> >=44,<52" in out
    assert "the same requirement in docs/apps/beta.md" in out and "Gamma" not in out

    moved = move_requirement.move("cryptography", pypi("51.0.1"), suite=root, stamp="09-12-2026 12:00:00", test=False)
    assert moved.changed and moved.passed
    assert (root / "apps" / "alpha" / "requirements.txt").read_text() == "PyQt6>=6.11,<7\ncryptography>=44,<52\n"
    assert (root / "apps" / "beta" / "requirements.txt").read_text() == "PyQt6>=6.11,<7\ncryptography>=42,<52\n"
    catalog = (root / move_requirement.CATALOG).read_text()
    assert catalog == CATALOG.replace('"alpha"\nspecifier = ">=44,<51"', '"alpha"\nspecifier = ">=44,<52"').replace(
        '"beta"\nspecifier = ">=42,<51"', '"beta"\nspecifier = ">=42,<52"')
    assert (root / "dev" / "deps" / "requirements-dev.txt").read_text() == (
        "-r ../../requirements-dev.txt\ncryptography>=42,<52\n")
    assert (root / "docs" / "apps" / "beta.md").read_text() == (
        "Beta needs `cryptography>=42,<52`, not `cryptography>=42,<510`.\n")
    assert (root / "apps" / "beta" / "CHANGELOG").read_text() == (
        "Changelog: 09-12-2026 12:00:00\n\nAdded. The requirements accept cryptography 51.0.1. The specifier moved "
        "from >=42,<51 to >=42,<52. Not tried on a board yet.\n\n" + START)
    assert (root / "apps" / "gamma" / "CHANGELOG").read_text() == START
    assert (root / "dev" / "deps" / "CHANGELOG").read_text().startswith(
        "Changelog: 09-12-2026 12:00:00\n\nFixed. The catalog accepts cryptography 51.0.1 for PS5 Alpha and "
        "PS5 Beta, as their requirements do. The development requirements accept cryptography's new requirement, "
        "as the apps do.\n\n")
    assert (root / "CHANGELOG").read_text().startswith(
        "Changelog: 09-12-2026 12:00:00\n\nFixed. The wiki names cryptography's new requirement, as the apps do.\n\n")
    out = capsys.readouterr().out
    left = out.split("to look at by hand")[1]
    assert "apps/beta/tests/test_x.py:1:" in left and "requirements" not in left and "beta.md" not in left

    assert not move_requirement.move("cryptography", pypi("51.0.1"), suite=root).changed      # taken now
    assert "every requirement takes it" in capsys.readouterr().out


def test_the_tests_of_what_changed(tmp_path):
    for folder in ("apps/beta", "dev/deps", "core", "tools", "apps/gamma"):
        (tmp_path / folder / "tests").mkdir(parents=True)
    beta = tmp_path / "apps" / "beta" / "requirements.txt"
    assert move_requirement.test_folders(tmp_path, {beta}) == [tmp_path / "apps" / "beta", tmp_path / "dev" / "deps"]
    wiki = tmp_path / "docs" / "apps" / "beta.md"
    core = tmp_path / "core" / "pyproject.toml"
    assert move_requirement.test_folders(tmp_path, {wiki, core}) == [tmp_path / "core", tmp_path / "dev" / "deps",
                                                                     tmp_path / "tools"]


def test_a_failing_test_fails_the_move(tmp_path, monkeypatch, capsys):
    root = suite(tmp_path)
    (root / "apps" / "beta" / "tests").mkdir(exist_ok=True)
    write(root / ".venv-linux" / "bin" / "python", "")
    ran = []

    def pytest_run(command, cwd, **_how):
        ran.append(Path(cwd).relative_to(root).as_posix())
        failing = ran[-1] == "apps/beta"
        return subprocess.CompletedProcess(command, int(failing), "FAILED tests/test_x.py::test_cap - assert\n" *
                                           failing, "")
    monkeypatch.setattr(move_requirement.subprocess, "run", pytest_run)
    moved = move_requirement.move("cryptography", pypi("51.0.1"), suite=root, stamp="09-12-2026 12:00:00")
    assert moved.changed and not moved.passed and ran == ["apps/beta"]          # the others have no tests here
    out = capsys.readouterr().out
    assert "FAILED tests/test_x.py::test_cap" in out and "The tests of apps/beta fail." in out

    monkeypatch.setattr(move_requirement, "move", lambda name, dry_run: move_requirement.Moved(True, False))
    assert move_requirement.main(["cryptography"]) == 2


def test_without_a_venv_the_tests_do_not_pass(tmp_path):
    assert move_requirement.run_tests(tmp_path, [tmp_path]) == [
        "the tests did not run: no venv in the checkout (see ./test.sh)"]


def test_a_cap_that_cannot_be_rewritten_changes_no_file(tmp_path):
    root = suite(tmp_path)
    write(root / move_requirement.CATALOG, CATALOG.replace('"beta"\nspecifier = ">=42,<51"', '"beta"\nspecifier = "x"'))
    with pytest.raises(move_requirement.CheckError, match="the catalog has no cryptography >=42,<51 for beta"):
        move_requirement.move("cryptography", pypi("51.0.1"), suite=root)
    assert (root / "apps" / "alpha" / "requirements.txt").read_text() == "PyQt6>=6.11,<7\ncryptography>=44,<51\n"


def test_main_needs_a_package_the_apps_require(monkeypatch, capsys):
    assert move_requirement.main([]) == 2 and "Name the Python packages" in capsys.readouterr().err
    monkeypatch.setattr(move_requirement, "move", lambda name, dry_run: (_ for _ in ()).throw(
        move_requirement.CheckError(f"no app requires {name}")))
    assert move_requirement.main(["leftpad"]) == 2
    assert "leftpad could not be moved: no app requires leftpad" in capsys.readouterr().err


# --- What the suite requires, and PyPI's latest release --------------------------------------------------------------------------------------

def pypi_releases(releases: dict[str, list[dict]]):
    """PyPI's JSON for every package: its releases and their files."""
    def get(url: str) -> bytes:
        assert url.startswith("https://pypi.org/pypi/") and url.endswith("/json")
        return json.dumps({"info": {}, "releases": releases}).encode()
    return get


def test_the_requirements_are_read_from_the_portal_core_and_the_apps():
    found = move_requirement.requirements()
    owners = {(r.owner, r.name) for r in found}
    assert {("portal", "PyQt6"), ("core", "PyQt6"), ("remoteplay", "cryptography"), ("sftp", "paramiko")} <= owners
    consoles = next(r for r in found if r.owner == "remoteplay" and r.name == "cryptography")
    assert consoles.path == move_requirement.SUITE / "apps" / "remoteplay" / "requirements.txt"
    assert consoles.written == "cryptography" + consoles.specifier


@pytest.mark.parametrize("version, specifier, left_out", [
    ("51.0.1", ">=42,<51", True), ("50.0.2", ">=42,<51", False), ("51", ">=42,<51", True),
    ("6.12.1", ">=6.11,<6.12", True), ("6.12.0", "<=6.12", False), ("6.12.1", "<=6.12", True),
    ("99.0", ">=1.0", False)])
def test_a_cap_leaves_out_what_is_above_it(version, specifier, left_out):
    assert move_requirement.above_cap(version, specifier) is left_out


def test_pypi_latest_skips_pre_releases_and_yanked_files():
    get = pypi_releases({"50.0.2": FILE, "51.0.1": FILE, "52.0.0rc1": FILE, "52.0.0": [{"yanked": True}], "49.0": []})
    assert move_requirement.pypi_latest("cryptography", get) == "51.0.1"
    with pytest.raises(move_requirement.CheckError, match="no release of cryptography"):
        move_requirement.pypi_latest("cryptography", pypi_releases({"1.0b1": FILE}))
