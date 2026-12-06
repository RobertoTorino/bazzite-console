# SPDX-License-Identifier: GPL-3.0-or-later
"""Nexus Improvements for PS5: a window around the improvements table, IMPROVEMENTS.md in the root of the
checkout. Each suite keeps its own table. Choose an app, type its improvements and status, and Save writes them into
that app's row. A Nexus app (dev/), run from the checkout and never released (owner, 06-12-2026)."""

from pathlib import Path

from bazzite_console_core import AppInfo
from bazzite_console_core.nexus import checkout_commit

APP_NAME = "Nexus Improvements for PS5"
APP_ID = "nexus-improvements"

ROOT = Path(__file__).resolve().parent.parent
CHECKOUT = ROOT.parents[1]                  # the repository, dev/improvements/ in it
LOGO_PATH = ROOT / "images" / f"{APP_ID}.webp"
TABLE = CHECKOUT / "IMPROVEMENTS.md"        # the suite's own table

INFO = AppInfo(app_id=APP_ID, name=APP_NAME, version=checkout_commit(CHECKOUT)[0], logo=LOGO_PATH, settings_ini=True)

__all__ = ["APP_ID", "APP_NAME", "CHECKOUT", "INFO", "LOGO_PATH", "ROOT", "TABLE"]
