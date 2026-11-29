# SPDX-License-Identifier: GPL-3.0-or-later
"""Entry point: python -m datstation"""

from __future__ import annotations

import argparse
import sys

from PyQt6.QtCore import QTimer

from bazzite_console_core import __version__ as CORE_VERSION, instance
from bazzite_console_core.app import create_app, exec_app
from bazzite_console_core import exit_keys

from . import APP_ID, APP_NAME, INFO, __version__
from .front_page import KEYS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP_ID, description=f"{APP_NAME} {__version__}")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__} (core {CORE_VERSION})")
    # The page to open instead of the tiles: the portal's PlayStation News symbol opens news (owner, 29-11-2026).
    parser.add_argument("--page", choices=KEYS, help="open this page (news: PS News) instead of the tiles")
    return parser


def open_pages(window, keys: list[str]) -> None:
    """The page a launch named, in the open window too; a key DatStation does not know is ignored."""
    for key in keys:
        if key in KEYS:
            window.open(key)


def main() -> int:
    args, qt_args = build_parser().parse_known_args()
    pages = [args.page] if args.page else []

    app = create_app(INFO, qt_args)
    exit_keys.install(app)                  # Escape and a controller's B close the window
    # A second launch (the menu entry, the Desktop icon, the Steam shortcut) shows the open window, on the page it
    # names.
    if instance.already_running(INFO.app_id, pages):
        return 0

    # DatStation's own PlayStation blue look (owner's decision), over core's start-up.
    from .style import apply_theme
    apply_theme(app)

    from .main_window import MainWindow
    window = MainWindow()
    window.show()
    if pages:
        QTimer.singleShot(0, lambda: open_pages(window, pages))
    server = instance.serve(INFO.app_id, window,  # noqa: F841  (kept alive while the app runs)
                            on_args=lambda forwarded: open_pages(window, forwarded))
    # Logout or SIGTERM/SIGINT quit the app cleanly (settings saved) instead of killing it mid-event.
    return exec_app(app)


if __name__ == "__main__":
    sys.exit(main())
