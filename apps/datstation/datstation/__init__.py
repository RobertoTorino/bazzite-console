# SPDX-License-Identifier: GPL-3.0-or-later
"""PS5 DatStation: the PlayStation knowledge part of the DatStation Android app, on Bazzite. The PlayStation
history, the system version history, the region codes explained, the user guides and the PlayStation news, from a
front page of tiles. The quiz is an app of its own, PS5 PlayStation Quiz. A Python + Qt port of
github.com/RobertoTorino/DatStation, built the way the Bazzite Console Suite builds its apps (bazzite_console_core, the same installer and launcher)."""

APP_NAME = "PS5 DatStation"
APP_ID = "ps5-datstation"
__version__ = "1.15.0"

from pathlib import Path  # noqa: E402  (constants first, as the suite's apps do)

from bazzite_console_core import AppInfo  # noqa: E402

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT = PACKAGE_DIR.parent
LOGO_PATH = ROOT / "images" / f"{APP_ID}.webp"
DATA_DIR = PACKAGE_DIR / "data"                 # the system software versions, as JSON
REPO_URL = "https://github.com/RobertoTorino/bazzite-console"

# Settings in ~/.config/ps5-datstation/ps5-datstation.ini.
INFO = AppInfo(app_id=APP_ID, name=APP_NAME, version=__version__, logo=LOGO_PATH,
               tag_prefix="ps5-datstation-v", settings_ini=True)

__all__ = ["APP_ID", "APP_NAME", "DATA_DIR", "INFO", "LOGO_PATH", "PACKAGE_DIR", "REPO_URL",
           "ROOT", "__version__"]
