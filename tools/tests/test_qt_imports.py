# SPDX-License-Identifier: GPL-3.0-or-later
"""Every tests/conftest.py imports, before a widget exists, each PyQt6 module its folder imports later.

A PyQt6 module imported for the first time while widgets exist can crash Python: the garbage collector runs inside the
import and destroys a leftover widget, the widget's last event goes to a Python event filter on the application (the
portal's window, core's tooltip), and sip looks through its modules with the new one half set up (SIGSEGV in
convertPass, the portal's tests, 11-12-2026). With the module imported first, that import is long done."""

from __future__ import annotations

import ast
import re
from pathlib import Path

SUITE = Path(__file__).resolve().parents[2]         # the checkout
FIRST = {"QtCore", "QtGui", "QtWidgets", "sip"}     # imported before any widget can exist
SKIP = {"__pycache__", ".pytest_cache", "target", "node_modules"}
CORE = next(path for path in (SUITE / "core").iterdir() if (path / "__init__.py").is_file())    # core's package
EARLY = re.compile(r"^for module in \(([^)]*)\):", re.M)        # the conftest's loop over the modules it imports


def _folders() -> list[Path]:
    """The folders ./test.sh runs: each with a tests/ folder."""
    found = [SUITE / "core", SUITE / "tools", SUITE / "portal", *(SUITE / "dev").iterdir(), *(SUITE / "apps").iterdir()]
    return sorted(folder for folder in found if (folder / "tests").is_dir())


def _sources(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*.py") if path.name != "conftest.py"
            and not (set(path.relative_to(folder).parts) & SKIP)
            and not any(part.startswith(".venv") for part in path.relative_to(folder).parts)]


def _imports(path: Path) -> tuple[set[str], set[Path]]:
    """The PyQt6 modules *path* names beyond the first three, and the modules of core it imports."""
    qt, core = set(), set()

    def of_core(name: str) -> None:
        for candidate in (CORE / f"{name}.py", CORE / name / "__init__.py"):
            if candidate.is_file():
                core.add(candidate)

    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
            qt.update(name.split(".")[1] for name in names if name.startswith("PyQt6.") and name.count("."))
            for name in names:
                if name.startswith(CORE.name + "."):
                    of_core(name.split(".")[1])
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.startswith("PyQt6."):
                qt.add(module.split(".")[1])
            elif module == "PyQt6":
                qt.update(alias.name for alias in node.names)
            own = node.level == 1 and path.parent == CORE                  # from . import x, in core itself
            if module == CORE.name or (own and not module):
                for alias in node.names:
                    of_core(alias.name)
            elif module.startswith(CORE.name + "."):
                of_core(module.split(".")[1])
            elif own:
                of_core(module.split(".")[0])
    return qt - FIRST, core


def later_modules(folder: Path) -> set[str]:
    """The PyQt6 modules the folder's code and tests can import: their own, and those of the core modules they use."""
    qt, todo, seen = set(), list(_sources(folder)), set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        found, core = _imports(path)
        qt |= found
        todo += core
    return qt


def early_modules(conftest: Path) -> set[str]:
    found = EARLY.search(conftest.read_text(encoding="utf-8"))
    return set(re.findall(r'"(Qt\w+)"', found.group(1))) if found else set()


def test_core_is_found_and_its_instance_module_wants_qtnetwork():
    """The check reads something: core's single-instance module imports QtNetwork, and every app starts through it."""
    assert _imports(CORE / "instance.py")[0] == {"QtNetwork"}
    assert "QtNetwork" in later_modules(SUITE / "portal")


def test_every_conftest_imports_its_folders_pyqt6_modules_first():
    missing = []
    for folder in _folders():
        wanted = later_modules(folder)
        conftest = folder / "tests" / "conftest.py"
        have = early_modules(conftest) if conftest.is_file() else set()
        if wanted - have:
            missing.append(f"{folder.relative_to(SUITE)}: {', '.join(sorted(wanted - have))}")
    assert not missing, "tests/conftest.py imports these PyQt6 modules too late:\n" + "\n".join(missing)


def test_no_conftest_imports_a_module_its_folder_never_uses():
    extra = []
    for folder in _folders():
        conftest = folder / "tests" / "conftest.py"
        if conftest.is_file() and early_modules(conftest) - later_modules(folder):
            extra.append(f"{folder.relative_to(SUITE)}: {', '.join(sorted(early_modules(conftest) - later_modules(folder)))}")
    assert not extra, "tests/conftest.py imports PyQt6 modules its folder does not use:\n" + "\n".join(extra)
