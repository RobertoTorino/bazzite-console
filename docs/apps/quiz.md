<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![PS5 PlayStation Quiz](../assets/quiz/ps5-playstation-quiz.webp){ .app-logo }

# PS5 PlayStation Quiz

PS5 PlayStation Quiz is a PlayStation quiz on **Bazzite**. You play rounds of PlayStation questions against the
clock, in a category you choose. The app keeps your scores and the trophies of perfect rounds.

The app does not change how the console runs. Nothing is installed system-wide and nothing is layered with
`rpm-ostree`.

## What it needs

- Python 3.10 or newer: Bazzite ships `python3`. The installer makes the app's own virtual environment with PyQt6
  in it (the wheel bundles Qt, with Qt Multimedia for the quiz music) and pygame-ce for the controller.
- No network connection. The questions ship with the app.
- For Game Mode: Steam, for the non-Steam game the app adds.

## Install

Install it from the portal (the **Gaming** tab), or from a checkout of the repository:

```bash
apps/quiz/install.sh                         # the app, its launcher, a menu entry and a Desktop icon
apps/quiz/install.sh --no-desktop-shortcut   # without the Desktop icon
apps/quiz/install.sh --uninstall             # remove it; keeps its settings and scores
apps/quiz/install.sh --uninstall --purge     # also remove its settings and scores
```

Run it as your own user, without `sudo`. It installs:

- `~/.local/share/ps5-playstation-quiz/app`: the app, and `venv` next to it with PyQt6.
- `~/.local/bin/ps5-playstation-quiz`: the launcher, which starts the window.
- An app menu entry ("PS5 PlayStation Quiz") and an icon on the Desktop.

Install it again to update.

**Steam Game Mode:** in the app, click the **Menu** tile and choose **Add to Steam (Game Mode)**. It adds the app as a
non-Steam game for every Steam user on the console, with artwork drawn from the app's icon. Steam closes while its
shortcut file changes and starts again afterward, so do this from Desktop Mode. From Game Mode the app asks you to
switch. **Remove from Steam** takes it out again. You can choose it only while the app is in Steam.

## Using it

The window opens with the **PlayStation Quiz** heading on a black background. Under it is a row of four tiles:

- **Quick Quiz** starts a quick round, also from Scores & Trophies.
- **Scores & Trophies** opens your scores.
- **Music On** or **Music Off** turns the music on or off.
- **Menu** holds Add to Steam, Remove from Steam, the project page and About.

Under the tiles the quiz opens on its categories. The tiles stay at the top on every page. You play one quiz at a
time. Quick Quiz is off during a round and on its results. Exit quiz, Change or Escape turn it on again.

Escape, or the controller's B button, leaves a round for the categories and goes back from Scores & Trophies. On
the categories it closes the window. The keys 1 to 4 answer a question.

### PlayStation Quiz

Pick a category (ALL, TRUE/FALSE, PS1 to PS5, PSVITA, PSP, CONTROLLER, GENERAL, DIALOGUE, APPS; the tooltip says
how many questions it has), or the **Quick Quiz** tile: 6 questions, nothing saved.

A round starts with 42 seconds on the clock. A right answer adds 5 seconds and the question's points (10); a
wrong answer or **Skip (-5s)** takes 5 seconds. The clock stops while an answer is shown and while the game is paused
(**Pause**, then **Resume**). The right answer turns green, a wrong choice orange, and for a wrong answer the right
one is named, with an explanation where the question has one.

The round ends when all its questions are answered, or when the clock runs out. The results show the right and
wrong answers, the time left, the total score with the share of right answers and, for a complete round, a review
with a bronze (50 % and more), silver (75 %) or gold (95 %) star. A round with every answer right is a **Perfect
round**: **Next round** then asks five questions more, with the score and the clock kept. Otherwise **Retry**
starts the category again from zero. **Change** picks another category.

Every finished round of a saved game adds a score to Scores & Trophies; a perfect round adds a Perfect trophy. The
quick quiz adds nothing. The music can be turned off with the **Music On / Music Off** tile, and the choice
is kept.

### Scores & Trophies

Open it with the **Scores & Trophies** tile. It shows your best score, the
top ten rounds with their category, round and time, and the trophies. **Clear scores** removes them all, after asking. **Back**
returns to the quiz.

## From the terminal

```bash
ps5-playstation-quiz              # the window
ps5-playstation-quiz --version    # the app's and core's version
```

The window opens once: a second launch (the menu entry, the Desktop icon, the Steam shortcut) brings the open
window to the front.

## Files

- `~/.local/share/ps5-playstation-quiz/scores.json`: the quiz scores and trophies.
- `~/.config/ps5-playstation-quiz/ps5-playstation-quiz.ini`: the window size and the music setting.
- Steam's `userdata/<user>/config/shortcuts.vdf` and `grid/`: the non-Steam game and its artwork, only when you
  choose Add to Steam, and removed again with Remove from Steam.

## Privacy

The app collects no personal data and sends none. It has no accounts, no analytics and no crash reporting. It
makes no network requests of its own. The Menu's project page opens in your browser when you click it. Your scores,
trophies and settings stay in the files above, in your home folder, and go with `--uninstall --purge`. The suite's
[Privacy](../privacy.md) page covers all the apps.

## When something does not work

- **No music:** the music needs an audio output and Qt Multimedia, which the PyQt6 wheel brings. Check that the
  music tile shows **Music On**. The quiz plays the same without music.
- **"The launcher ... does not exist" from Add to Steam:** the app runs from a checkout; run `install.sh` first,
  so Steam has a program to start.
- **"Steam did not close":** Steam was asked to close for the change and did not within 30 seconds; nothing was
  changed. Close Steam yourself and try again.
- **Add to Steam from Game Mode:** the app asks you to switch to Desktop Mode; closing Steam from Game Mode would
  end the session.

## Development

The app is the package `playstation_quiz/` in `apps/quiz/` (the questions in `data/`, the music in `sounds/`), with
`images/` (the icon), `tests/`, `install.sh`, `VERSION`, `CHANGELOG` and `LICENSE`. The window's tiles are in
`tiles.py`. The quiz engine (`quiz.py`) has
no Qt in it, so its tests run without a display.

**Security around the build.**

- The app runs as your own user: `install.sh` refuses to run with sudo and installs only into your home folder.
  Nothing runs as root, nothing is layered, no service is installed.
- Its dependencies are PyQt6 and pygame-ce, each pinned to a major version (`PyQt6>=6.11,<7`,
  `pygame-ce>=2.5,<3`) and installed from PyPI into the app's own venv; the installer upgrades them within that
  range on every install, so a security fix reaches the app with the next install.
- The suite's shared code ships with the app, so it runs on the code it was tested with; the launcher puts the
  app folder first on Python's path, so a module in the folder you start it from cannot shadow the app's own.
- Only the app's own entry in Steam's shortcut file is added or removed, with Steam closed; the other shortcuts
  stay as they are.
- A release of the suite comes with `SHA256SUMS`; the suite's [security page](../SECURITY.md#verifying-a-download)
  describes how a download is checked.

## License

GPL-3.0-or-later.
