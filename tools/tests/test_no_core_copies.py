# SPDX-License-Identifier: GPL-3.0-or-later
"""Every app takes core's modules from bazzite_console_core, bundled at release (owner, 04-12-2026: one template for every app).
Until then five apps carried copies of core's instance.py, upstream.py, theme.py and exit_keys.py. No app carries a
copy again: a file of an app that has the code of a core module fails, and so does a file named as one of those four.
An app's own module of such a name, with code of its own, is named in OWN."""

from __future__ import annotations

from pathlib import Path

import pytest

SUITE = Path(__file__).resolve().parents[2]
CORE = SUITE / "core" / "bazzite_console_core"
COPIED = ("instance.py", "upstream.py", "theme.py", "exit_keys.py")    # the modules the apps carried copies of
OWN = {"apps/gpu/gpu_governor/instance.py": "the governor's own: it hands --profile to the running instance"}
APP_FILES = sorted(p for p in SUITE.glob("apps/*/**/*.py") if "tests" not in p.relative_to(SUITE).parts)


def body(path: Path) -> str:
    """The file without its first line, the license line, which may differ."""
    return path.read_text(encoding="utf-8").partition("\n")[2]


CORE_BODIES = {body(p): p.name for p in CORE.glob("*.py") if p.name != "__init__.py"}


@pytest.mark.parametrize("path", APP_FILES, ids=lambda p: str(p.relative_to(SUITE)))
def test_no_copy_of_a_core_module(path):
    assert body(path) not in CORE_BODIES, \
        f"{path.relative_to(SUITE)} is a copy of core/bazzite_console_core/{CORE_BODIES.get(body(path))}: import it from bazzite_console_core"


def test_no_module_named_as_one_that_was_copied():
    named = [str(p.relative_to(SUITE)) for p in APP_FILES if p.name in COPIED]
    assert sorted(named) == sorted(OWN), "take these from bazzite_console_core, or name an app's own module in OWN"


def test_own_modules_are_not_copies():
    for name in OWN:
        assert body(SUITE / name) != body(CORE / Path(name).name), f"{name} is core's again: take it from bazzite_console_core"
