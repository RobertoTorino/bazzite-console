# SPDX-License-Identifier: GPL-3.0-or-later
"""The improvements table: a Markdown table with the columns Number, App name, Description, Improvements needed and
Status.
A row is read into plain text and written back on its own line, so the rest of the file stays as it is. A line break
in a cell is <br>, and a pipe is \\|."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

COLUMNS = ("Number", "App name", "Description", "Improvements needed", "Status")
_SPLIT = re.compile(r"(?<!\\)\|")


@dataclass
class Row:
    """One app's row: its line in the file and its five cells as plain text."""

    line: int
    number: str
    name: str
    description: str
    improvements: str
    status: str

    @property
    def filled(self) -> bool:
        return bool(self.improvements or self.status)


def to_text(cell: str) -> str:
    """A cell as plain text: <br> becomes a line break and \\| a pipe."""
    return cell.strip().replace("<br>", "\n").replace("\\|", "|")


def to_cell(text: str) -> str:
    """Plain text as a cell on one line: each line stripped, joined with <br>, the pipes escaped."""
    lines = [line.strip() for line in text.strip().splitlines()]
    return "<br>".join(line for line in lines if line).replace("|", "\\|")


def parse(text: str) -> list[Row]:
    """The app rows of the table: the lines with five cells, without the heading and the line under it."""
    rows = []
    for index, line in enumerate(text.split("\n")):
        if not line.startswith("|") or line.startswith("|---"):
            continue
        cells = _SPLIT.split(line.strip())[1:-1]
        if len(cells) != len(COLUMNS) or cells[1].strip() == COLUMNS[1]:
            continue
        rows.append(Row(index, *(to_text(cell) for cell in cells)))
    return rows


def line_of(row: Row) -> str:
    """The row as its line in the table. An empty cell is one space, as the table has it."""
    cells = (row.number, row.name, row.description, row.improvements, row.status)
    return "|" + "|".join(f" {to_cell(cell)} " if cell.strip() else " " for cell in cells) + "|"


def read(path: Path) -> list[Row]:
    return parse(path.read_text(encoding="utf-8"))


def save(path: Path, name: str, improvements: str, status: str) -> Row:
    """Writes one app's improvements and status into *path*. The file is read again first, so a change made
    elsewhere since stays. Raises KeyError when the app has no row anymore."""
    lines = path.read_text(encoding="utf-8").split("\n")
    for row in parse("\n".join(lines)):
        if row.name == name:
            row.improvements, row.status = improvements.strip(), status.strip()
            lines[row.line] = line_of(row)
            path.write_text("\n".join(lines), encoding="utf-8")
            return row
    raise KeyError(name)


__all__ = ["COLUMNS", "Row", "line_of", "parse", "read", "save", "to_cell", "to_text"]
