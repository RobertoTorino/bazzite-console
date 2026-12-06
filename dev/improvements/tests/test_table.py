# SPDX-License-Identifier: GPL-3.0-or-later
"""The improvements table: reading the app rows and writing one row back, with the rest of the file as it was."""

from __future__ import annotations

import pytest

from nexus_improvements import table

TABLE = """<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Improvements per app

| Number | App name | Description | Improvements needed | Status |
|---|---|---|---|---|
| 1 | PS5 Board Test | Read-only diagnostics, stress test and benchmarks. | | |
| 2 | PS5 Fan Control | The fans. | Quieter at idle<br>A curve for \\| pipes | Open |
"""


def test_the_rows_are_the_apps_without_the_heading():
    rows = table.parse(TABLE)

    assert [row.name for row in rows] == ["PS5 Board Test", "PS5 Fan Control"]
    assert (rows[0].line, rows[0].number, rows[1].number) == (5, "1", "2")
    assert rows[0].description == "Read-only diagnostics, stress test and benchmarks."
    assert (rows[0].improvements, rows[0].status, rows[0].filled) == ("", "", False)
    assert rows[1].improvements == "Quieter at idle\nA curve for | pipes"
    assert (rows[1].status, rows[1].filled) == ("Open", True)


@pytest.mark.parametrize("text, cell", [
    ("One", "One"),
    ("  One \n\n Two  ", "One<br>Two"),
    ("a | b", "a \\| b"),
])
def test_text_becomes_a_cell_on_one_line_and_back(text, cell):
    assert table.to_cell(text) == cell
    assert table.to_text(cell) == "\n".join(line.strip() for line in text.strip().splitlines() if line.strip())


def test_an_empty_row_is_written_as_the_table_has_it():
    row = table.parse(TABLE)[0]

    assert table.line_of(row) == TABLE.split("\n")[row.line]


def test_save_changes_only_the_apps_row(tmp_path):
    path = tmp_path / "IMPROVEMENTS.md"
    path.write_text(TABLE, encoding="utf-8")

    saved = table.save(path, "PS5 Board Test", "Faster start\nA | in a line\n", " Done ")

    lines, before = path.read_text(encoding="utf-8").split("\n"), TABLE.split("\n")
    assert [i for i, (a, b) in enumerate(zip(lines, before)) if a != b] == [5]
    assert lines[5] == ("| 1 | PS5 Board Test | Read-only diagnostics, stress test and benchmarks. "
                        "| Faster start<br>A \\| in a line | Done |")
    assert len(lines) == len(before)
    assert (saved.improvements, saved.status) == ("Faster start\nA | in a line", "Done")
    assert table.read(path)[0] == saved


def test_save_reads_the_file_again_so_other_changes_stay(tmp_path):
    path = tmp_path / "IMPROVEMENTS.md"
    path.write_text(TABLE, encoding="utf-8")
    path.write_text(TABLE.replace("| Open |", "| Done |"), encoding="utf-8")   # changed elsewhere

    table.save(path, "PS5 Board Test", "Faster start", "")

    rows = table.read(path)
    assert rows[1].status == "Done"
    assert rows[0].improvements == "Faster start"


def test_save_of_an_app_without_a_row_changes_nothing(tmp_path):
    path = tmp_path / "IMPROVEMENTS.md"
    path.write_text(TABLE, encoding="utf-8")

    with pytest.raises(KeyError):
        table.save(path, "PS5 Gone", "x", "")
    assert path.read_text(encoding="utf-8") == TABLE
