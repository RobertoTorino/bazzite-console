<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![Status: Beta](https://img.shields.io/badge/status-Beta-8b4fd8)
[![CI](https://github.com/RobertoTorino/bazzite-console/actions/workflows/ci.yml/badge.svg)](https://github.com/RobertoTorino/bazzite-console/actions/workflows/ci.yml)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)
![Platform: PS5 · Bazzite](https://img.shields.io/badge/platform-PS5%20%C2%B7%20Bazzite-8b4fd8)

# PS5 Memory Manager

PS5 Memory Manager sets the VRAM split of the **PlayStation 5** on **Bazzite** in the loader's `vram.txt`. It also
sets the GTT limit (`ttm.pages_limit`) in the loader's `cmdline.txt`, and the swap layout. The swap layout is zram,
or zswap with a swap file. It also sets the memory guard, which ends a program before the board freezes. The app shows
the GTT, the TTM limit, the system RAM and the swap that go with them. With the suite's guard, it records how much
memory each program needed. Each setting changes only when you apply it. The guard takes effect at once, the others
after a restart.

How to install and use it: [PS5 Memory Manager in the wiki](https://robertotorino.github.io/bazzite-console/apps/vram/).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).
