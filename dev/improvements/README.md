<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![Status: Beta](https://img.shields.io/badge/status-Beta-17b6a7)
[![CI](https://github.com/RobertoTorino/bazzite-console/actions/workflows/ci.yml/badge.svg)](https://github.com/RobertoTorino/bazzite-console/actions/workflows/ci.yml)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)

# Nexus Improvements for PS5

Nexus Improvements for PS5 fills in the improvements table, `IMPROVEMENTS.md` in the root of the
checkout. Choose an app, type the improvements it needs and choose its status. **Save** writes them into the app's
row. Nexus Improvements is a development app. It runs from the checkout it lives in and has no releases of its own.
Start it from [Nexus Dashboard for PS5](../dash), or with these commands:

| | Linux |
|---|---|
| Open it | `dev/improvements/run.sh` |
| Menu entry and Desktop icon | `dev/improvements/install.sh` (`--no-desktop-shortcut`, `--uninstall`, `--uninstall --purge`) |

The installer copies nothing. The entry starts the app of the checkout you installed it from.

How to use it: [Improvements in the wiki](https://robertotorino.github.io/bazzite-console/development/dashboard/#improvements).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
