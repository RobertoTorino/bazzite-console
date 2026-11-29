# SPDX-License-Identifier: GPL-3.0-or-later
"""The changelog window's text (owner, 29-11-2026): the Added, Fixed and Breaking entries of the portal's CHANGELOG
and of each installed app's, from the release folder the portal kept for it. Also the date and time of the portal's
release, for the "i" beside the title, and what the portal and its apps were when the changelog was last opened:
a portal or app update since then makes the changelog's symbol orange. Nothing here is Qt."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

KINDS = ("Added.", "Fixed.", "Breaking.")       # what the window shows; "Release x.y.z. Pins ..." is left out
_STAMP = re.compile(r"^Changelog: (\d\d-\d\d-\d{4} \d\d:\d\d:\d\d)\s*$", re.M)


@dataclass(frozen=True)
class Entry:
    stamp: str                                  # "29-11-2026 18:13:20", Europe/Amsterdam time as written
    text: str                                   # the entry's paragraphs, each on one line, a blank line between

    @property
    def when(self) -> datetime:
        return datetime.strptime(self.stamp, "%d-%m-%Y %H:%M:%S")


def read(path: Path) -> str:
    """A CHANGELOG's text; "" when it cannot be read."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def entries(text: str) -> list[Entry]:
    """Every entry of a CHANGELOG, newest first as written. A paragraph's wrapped lines are joined into one."""
    found = []
    marks = list(_STAMP.finditer(text))
    for mark, after in zip(marks, marks[1:] + [None]):
        body = text[mark.end():after.start() if after else len(text)]
        paragraphs = [" ".join(line.strip() for line in part.splitlines() if line.strip())
                      for part in re.split(r"\n\s*\n", body)]
        found.append(Entry(mark[1], "\n\n".join(part for part in paragraphs if part)))
    return found


def changes(text: str) -> list[Entry]:
    """The Added, Fixed and Breaking entries: what changed for the person using it."""
    return [entry for entry in entries(text) if entry.text.startswith(KINDS)]


def release_stamp(text: str, version: str) -> str:
    """The date and time of *version*'s release entry ("Release 6.0.0. Pins ..."); "" when it has none (a portal run
    from a checkout before its release)."""
    return next((entry.stamp for entry in entries(text) if entry.text.startswith(f"Release {version}.")), "")


def fingerprint(version: str, records: dict[str, str]) -> str:
    """The portal's version and each app's installed release, in one line: it changes with every portal or app
    update the portal installs."""
    return " ".join([f"portal={version}", *(f"{key}={tag}" for key, tag in sorted(records.items()))])
