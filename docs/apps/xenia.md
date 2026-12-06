<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![PS5 Xenia Manager](../assets/xenia/ps5-xenia-manager.webp){ .app-logo }

# PS5 Xenia Manager

Plays **XBOX 360 games** on the board with [Xenia](https://xenia.jp), an XBOX 360 emulator, in its
[Xenia Canary](https://github.com/xenia-canary/xenia-canary) builds. The app installs the build pinned for this
version of the app, finds your games and adds them to Steam, so they start from **Game Mode** like any other game.

Xenia is an experimental emulator, and its Linux build more so: not every game starts, and a game that runs on
Windows may not run here. Whether a game runs, and how well, is up to Xenia. Its
[compatibility list](https://github.com/xenia-canary/game-compatibility/issues) says what is known. Compatibility
and performance vary by title and are not guaranteed on PlayStation 5 hardware running Bazzite.

## What you need

- **Your games**, from your own discs and console: disc images (`.iso`), discs unpacked to a folder with a
  `default.xex`, Xenia's `.zar` archives, and Games on Demand and Arcade packages as the console keeps them. The app
  never downloads games. Use game files that you are entitled to use.
- **Steam**, started at least once, for Game Mode.
- **fusermount** (FUSE), which Bazzite has. Xenia comes as an AppImage, which mounts itself with it. Without it, it
  unpacks itself to a temporary folder on every start, which takes longer.
- About 16 MB for Xenia itself. Its settings, saves and installed content go in `~/.local/share/Xenia`.
- No BIOS or firmware: Xenia does not need the console's.
- A recording needs `ffmpeg`, `xwininfo` and `pactl`. Bazzite brings all three.

## Install

Install it from the [portal](../portal.md) (the **Gaming** tab), or from a checkout of the repository:

```bash
apps/xenia/install.sh                         # the app, its launcher, a menu entry and a Desktop icon
apps/xenia/install.sh --no-desktop-shortcut   # without the Desktop icon
apps/xenia/install.sh --uninstall             # remove it; --purge removes its settings and log too
```

The launcher is `~/.local/bin/ps5-xenia-manager`; the app runs on the suite's shared Python environment. Installing
needs no root: run it as your own user. Xenia itself is not part of the install: the app downloads it when you press
**Install**.

Removing the app takes out the app and the Xenia it installed; Xenia's own folder (your settings, saves and
installed content) and your games stay. The games in Steam then no longer start: take them out first by unchecking
them and pressing **Update Steam**. With `--uninstall --purge` the app's settings, the pictures found on SteamGridDB
and the log go too.

## Use it

The header has four pills: the **Xenia version**, **Xenia Install**, **Xenia Uninstall** and **Refresh**, which reads everything again.

At the right end of the title row are round symbols. Each one shows a state. A symbol is blue when all is
well, and orange when not. Hold the pointer over a symbol to read its state in full.

- **Installed**, an arrow into a tray, shows the app's own state, such as **Not installed**
- **Controller**, a gamepad, shows **Controller connected**, or **No controller** when none is, checked again every few seconds
- **Steam**, Steam's logo, is blue while Steam runs and is signed in, and orange when it is not
- **Info**, an *i*, shows the app's version and the links to Xenia's release notes and to this wiki on a click

The window is black with silver text, whatever theme you choose in the portal.

When the window opens without a controller, a desktop notification says so too. It asks you to switch the
controller on or wake it.

A game started from Steam reads the controller that is connected when it starts, so switch yours on first. A game
in Steam starts only while Steam is signed in. So start Steam and sign in before you start a game.

Under the header, a second row of two pills follows, each with what it is for on top and what it does under it: **Games Uninstall** and **Available in Steam** (how many of your games are in Steam). Below the pills are two columns. The first says in two lines where each stands (**Xenia:**, **Game folder:**), short, with more in their tooltips. The second shows the **Installed version:** of Xenia. Under it, **Recording** and **Screenshot** name the keys of [Record a game](#record-a-game) and [Take a screenshot](#take-a-screenshot). They show on the KDE desktop only. Then comes a row of six tabs:

- **Your games**
- **Start game**
- **Start in Steam**
- **Memory cards**
- **View logs**
- **Clear logs**

**Start game**, **Start in Steam** and **Clear logs** are buttons.

- **Xenia**: **Not installed.** or **Installed.**, with the button to use under it. The tooltip says which build
  is installed, or what Install takes, and when a newer build is out. **Install** asks first, then downloads Xenia
  from GitHub (about 16 MB) and checks it against the checksum pinned in this version of the app before installing
  it; a file that differs is not installed. When another build is in use, the tooltip and the log say so, and
  **Install** puts the pinned one back in use. **Uninstall** takes it out again; Xenia's own folder, with its settings,
  saves and installed content, stays.
- **Game folder**: where the app looks for games, `~/Games/XBOX360` and a removable drive's `Games/XBOX360` (see
  [Where your games go](#where-your-games-go)); nothing is chosen or browsed to. The **i** beside them says what
  goes there. A game may sit up to six folders deep.

Press Escape or the controller's B/back button to close the active window or dialog.

### Versions

The version box in the header is a pill. A click opens the list of the Xenia builds installed, with a check mark at
the one in use; pick another to put it in use. The games in Steam start whichever build is in use, and every build
shares Xenia's own folder (settings, saves and installed content). **Manage versions…** under the list opens the
version manager:

- **Installed**: every build in the app's folder, the one in use with a check mark and the one pinned in this version
  of the app marked **Tested**. **Use** puts the chosen build in use, **Delete** removes it (not the one in use), and
  **Add** (**Custom build**) takes an AppImage of your own, which is not checked.
- **Download**: **Refresh** asks GitHub which builds there are (the newest Canary builds). **Download** fetches the
  chosen one, checks it against the SHA-256 GitHub publishes for it and puts it beside the others; **Use** then puts
  it in use.

Only the pinned build, marked **Tested**, was tried on the board. To go back to it, pick it in the version pill's list
or press **Xenia Install**, which puts it back in use without a download when it is still there.

### Where your games go

The app has a folder of its own, which it makes when it opens; you never choose or browse to a folder:
`~/Games/XBOX360`. Put your games there, or in folders in it, and they show in the table. On a USB drive or an SD
card, make a folder `Games/XBOX360` on it, and the app looks there too while the drive is mounted (under
`/run/media` or `/media`, as Bazzite mounts it).

### Your games

The table lists every game found, with its kind (ISO, XEX, ZAR, Games on Demand or Arcade) and its file:

- A **disc image** is a game when it is an XBOX 360 disc (the app looks for the disc's mark where Xenia looks for
  it), listed under its file's name.
- An **unpacked disc** is its `default.xex`, listed under its folder's name; the other `.xex` files in that folder
  are its parts. Any other `.xex` is listed under its own name.
- A **.zar** archive is listed under its file's name; the app does not look into it.
- A **Games on Demand** or **Arcade** package is listed under the name in its header. Keep it in the folders the
  console made (`<title ID>/00007000/` or `<title ID>/000D0000/`). Saves, downloadable content and title updates are
  not games and are left out.

The **Title ID** column shows the game's ID (4D5307E6), from the `.xex` or the package, where the app can read it.

The **Screen setting** column sets how each game fills the screen:

- **Keep the shape** keeps the game's picture shape. Bars fill the rest where the screen's shape differs.
- **Fill screen** stretches the picture to fill the screen.

The app writes the choice into the game's own settings file in Xenia. That file is `config/<title ID>.config.toml` in
Xenia's folder. Xenia reads it when the game starts. A game without that file shows **Keep the picture's shape** from
[**More settings**](#more-settings). The box is off for a game whose title ID the app cannot read, such as a disc
image. The app changes nothing while Xenia runs.

**Games Uninstall**, the pill above, deletes the chosen game from the disk. A window first lists what would go, a row each with its
size: the game's file or folder; for a Games on Demand or Arcade title in the console's layout a row per part of its
title ID folder (the game, its title updates, its add-ons), so the add-ons can stay; and its Steam shortcut when it
is in Steam. Every row is checked; uncheck what you want to keep, then **Delete marked**; **Cancel** deletes nothing.
Xenia's content folder, with the saves, stays. A game the app will not delete (one at the top of a drive, or in a
folder that holds another game) is said so under the tabs: delete it by hand.

**Xenia settings**, under the games, opens Xenia's own window. It has Xenia's settings, its profiles and its
installed content. [**More settings**](#more-settings) beside it has the settings Xenia's own window lacks.
[**Start game**](#start-game) starts the chosen game directly. [**Start in Steam**](#start-in-steam) starts it through
Steam.

#### Steam

Check the games you want in Steam and press **Update Steam**. The app adds them to Steam as non-Steam games and
takes out the games you unchecked and games it no longer finds. Steam keeps these files in memory, so it closes for
the change and starts again in the background. The pictures on the tiles are drawn from the app's icon, with the
game's title, and the icon is the logo on the banner. Xenia has to be installed first: the games in Steam start it. The info symbol under the list
says in short what the boxes, the two start tabs and **Screen setting** do. **Steam** in its text opens Steam's
library.

In Steam each game's name starts with its system, for example **[X360] Halo 3**, so it stands apart from the same
title on Steam or on another system in Steam's menus.

The games are in the library under **Non-Steam**, on the desktop, in Big Picture Mode and in Game Mode alike. They
start the game alone in Xenia, full screen. Steam's overlay works over a game started from Steam, in Game Mode and
on the desktop: press **Shift+Tab** or the **Steam button** for the game's page, its controller layout and its
settings, without leaving the game.

Change Steam from Desktop Mode: in Game Mode Steam is the session itself and cannot close for the change. **Update
Steam** is off there, and until Steam has been started once on the board.

##### Covers

With a SteamGridDB API key, the app takes all four pictures from SteamGridDB instead of drawing them: the cover, the
wide picture, the banner and the logo. Press **Steam artwork…** to enter the key; **Update Steam** then looks each
game up on SteamGridDB by its title. A picture SteamGridDB does not have stays drawn. The key is free with a
SteamGridDB account, and it is one key for every app of the suite, kept in
`~/.config/bazzite-console/steamgriddb-key`. Leave the field empty to look nothing up: the pictures already found
stay in use.

**Steam** in the info symbol's text under the table is a link: it opens Steam's library (Steam starts when it does
not run).

#### A game in Steam more than once

The app checks whether a game has more than one shortcut in Steam. When one has, the line under the tabs names
the game and says how often it is there, and the tooltip of its **In Steam** box says the same. **Update Steam** is
on for it: it leaves one shortcut of each game, with the latest play time, and takes the others out. Its question
says how many double shortcuts go.

#### Start game

The tab beside Your games, **Start game**, is a button. Choose a game in the table and click it. The game starts
directly in Xenia, without Steam. It starts full screen, as its shortcut in Steam starts it. The game need not be in
Steam.

The line under the tabs says **Starting…** until Xenia runs. When Xenia does not run within 30 seconds, the line says
so. The emulator's log under **View logs** then says why. While Xenia already runs, the app starts no second game.

#### Start in Steam

The tab beside Start game, **Start in Steam**, is a button. Choose a game in the table and click it: the game starts through Steam,
as its shortcut in Steam starts it. When Steam does not run, the app starts Steam first and waits until it is up,
which takes a while, and then starts the game. The line under the tabs says **Starting…** until Xenia runs, and
says so when Steam did not start the game. While Xenia runs already, no second game is started. The tab you were
on stays open. A
game that is not in Steam yet is not started: the line under the tabs says to check it and press **Update Steam**
first.

#### Exit Xenia

**Exit Xenia** ends Xenia at once, with everything it started. Use it when Xenia is stuck, or when you can't
reach its own window. It is the first button under the table. It turns on only while Xenia runs.

The app asks nothing first. A game that runs ends without saving, so save in the game before you click it. The line
under the tabs then says **Xenia was ended.**

#### Record a game

**F8** and **F9** record the game that runs to a video, with its sound. **F10** stops the recording and saves the
video. The keys work on the KDE desktop, also while the app is closed. Every emulator manager has the same keys.
[Recording and screenshots](recording.md) says what each key does, where the video goes and how to choose other
keys.

Start the game from Steam or with **Start game**. A game that Xenia opened from its own window cannot be recorded.

#### Take a screenshot

**F11** saves a picture of the game that runs in your **Pictures** folder. It works with or without a recording.
[Recording and screenshots](recording.md#take-a-screenshot) has the details.

### More settings

**More settings**, under the games, opens a window with the settings Xenia's own window does not have. The app writes
each one into Xenia's own settings file the moment you change it. That file is `xenia-canary.config.toml` in Xenia's
folder. Xenia reads it when it starts. A game's own settings file in Xenia comes before these. Everything else is in
Xenia's own window, under **Xenia settings** below the games. Xenia sets anti-aliasing and scaling in its
**Post-processing settings** window. Press **F6** in a game to open it.

- **Picture** holds these settings:
    - **Graphics**: Vulkan is the Linux build's, and Automatic picks it.
    - **Resolution scale**: a multiple of the game's own picture, mostly 1280 × 720. A higher one asks much more of
      the GPU, and breaks some games.
    - **Keep the picture's shape**: bars where the screen's shape differs. Off, Xenia stretches the picture. A game's
      own **Screen setting** comes first.
    - **VSync**
- **Speed** holds two settings:
    - **Frame limit**: with VSync on, **As the game** means 60.
    - **Readback resolve**: for a game that shows wrong or missing effects. Fast reads them a frame late. Full reads
      them exactly and slowly.
- **Sound** holds two settings:
    - **Sound output**: SDL is the Linux build's, and Automatic picks it.
    - **Mute**
- **Console** holds three settings:
    - **Arcade license**: for an XBOX Live Arcade game. Full version unlocks the whole game where its package licenses
      only the trial. All licenses also unlocks its other content.
    - **Achievement messages**
    - **Guide button to the game**: the controller's guide button reaches the game. Off, Steam keeps it.

Each setting shows what Xenia's settings file holds. While there is no file or no line for a setting, you see
Xenia's own default. A value set in Xenia that the app does not offer is shown as it is. The app writes nothing
while Xenia runs.

### Memory cards

An XBOX 360 game keeps each saved game as a folder, not on a card file. This tab lists the saved games in Xenia's
content folder (`~/.local/share/Xenia/content/<profile>/<game's code>/00000001`, for every profile): the game, the
save's name, its folder, its size and when it was last written.

- **Export…** writes the selected saved games to one `.zip`, each under its game's code, with what Xenia notes of
  it beside it, to keep or to share.
- **Import…** puts the saved games from such a `.zip` under the first profile. Xenia needs a profile for that: start
  it once with **Xenia settings** and make one. A saved game that is there already is replaced only after the app
  asks.
- **Delete…** deletes the selected saved games after it asks. A deleted one is gone: export it first to keep a copy.

Nothing is imported or deleted while Xenia runs: close it first.

### View logs

Everything the app said and did, with the time: Xenia installed or removed, games deleted, every change to Steam,
and every error. The same lines are in `~/.local/share/ps5-xenia-manager/ps5-xenia-manager.log`, which turns
over at 1 MB (the three older files are kept). **Clear logs**, the tab beside View logs, empties
the file and the View logs tab and removes the three older files. The log holds what the app did, with your home folder written as
`~`, and not your SteamGridDB key. `install.sh --uninstall` keeps it; `--purge` removes it.

Two buttons sit above the log. **PS5 Xenia Manager** shows the app's own log. **Xenia** shows what Xenia
printed while the last games ran. The run wrapper writes it to `~/.local/share/ps5-xenia-manager/emulator.log`.
Every line starts with its time and a level: INFO, WARNING or ERROR. Every line shows your home folder as `~`. This file also turns over at 1 MB, and the app keeps
the three older files. With **Xenia** chosen, **Clear logs** empties that log and removes its three older files.

Each game's part opens with these lines, written before the game starts:

- how the wrapper started Xenia
- the Xenia build
- the board by its name, with its BIOS
- the processor, its threads and the kernel
- the game and where it is
- each controller, or a warning that none is connected
- the session, such as Wayland on KDE
- each connected display with its name and preferred mode
- the desktop's mode, such as 1920x1080 at 120 Hz
- the memory and swap left

It ends with these lines:

- the exit code and the signal that ended it, as an error for a crash
- how long the game ran
- the memory and swap left
- the system log's out-of-memory kills, GPU hangs, resets and faults, and core dumps while the game ran

A line Xenia prints is an ERROR when it starts with error or tells of a crash. It is a WARNING when it starts with
warning or tells of something that failed. A game can be killed together with the wrapper that logs it. The next
start then says so first, with what the system log has from that start on.

## From a terminal

`ps5-xenia-run` starts the installed Xenia with the options you give it. The Steam shortcuts use it, so they keep
working when a newer version of the app brings a newer Xenia. Xenia's options take the form `--name=value`.

```bash
ps5-xenia-run --fullscreen=true "/path/to/game.iso"   # a game full screen (Steam)
ps5-xenia-run "/path/to/game.iso"                     # a game in a window
ps5-xenia-run                                         # Xenia's own window
```

The run wrapper stays while Xenia runs. It passes a stop from Steam on to Xenia, and ends with Xenia's exit
code. What Xenia prints goes to `~/.local/share/ps5-xenia-manager/emulator.log`, not to the terminal. The
View logs tab shows it.

## New Xenia builds

Xenia has no stable releases: Xenia Canary publishes a build for almost every change, named after the change
(`078898c`). Each version of the app pins one build, the one **Install** puts in. When the window opens, the app asks
GitHub for the newest build; when one was published after the app's, the Xenia line's tooltip and the log say so, with
a link to what changed. The app does not install it by itself, but the [version manager](#versions) can. A newer build
comes with a newer version of the app, from the [portal](../portal.md): after updating the app, the tooltip and the
log say so, and **Install** brings it.

## How it works

The Steam shortcuts start `ps5-xenia-run`, which starts Xenia. Started from outside Steam (**Xenia settings**,
or `ps5-xenia-run` in a terminal), Xenia runs as it is.

The app goes online for three things: the download of Xenia from GitHub when you press **Install**, the question to
GitHub for the newest build when the window opens, and, only with a SteamGridDB key, the pictures from SteamGridDB
on **Update Steam**. [Privacy](../privacy.md#what-goes-over-the-network) has the whole suite's list.

### Controllers

When Steam starts a game, it tells the game's controller library (SDL) to ignore the controllers Steam handles
itself, and gives the game Steam's virtual controller in their place (Steam Input). Xenia then sees only that
virtual controller, and on the desktop it follows the layout Steam has active, which may be Steam's desktop layout
(mouse and keys).

So the run wrapper undoes it: while a real controller is connected, Xenia reads that controller itself and leaves
Steam's virtual one (USB ID `28DE:11FF`) out. Without a real controller, where the only controls are Steam's
virtual controller, the wrapper leaves Steam's choice as it is.

### A game renamed, moved or gone

A game renamed or moved after it was put in Steam keeps its mark: the app knows each game in Steam by its code (or,
without one, its file's size), so on **Refresh** it finds the game again under its new name, checked, and says so
under the tabs; **Update Steam** then takes the old shortcut out and puts the game in under its new name. A
shortcut to a game that is no longer there (deleted, or on a drive that is not in) does not start Xenia: a
window says which file is missing and what to do, and closes by itself, so Steam sees the game end.

### Steam's overlay on the desktop

Xenia's window goes through X11 (XWayland on the KDE desktop of Bazzite) by itself, so Steam's overlay sees it on
the desktop too, and the run wrapper has nothing to change for it. A recording reads the game's picture from that
window too.

### Recording

The keys run `ps5-record`, which gives them to `ps5-xenia-manager-record` when Xenia has the game. The command
finds the game at the end of Xenia's command line, and its window by the class `Xenia.AppImage`. [Recording and
screenshots](recording.md#how-it-works) has the details.

## What goes where

| What | Where |
|---|---|
| The app | `~/.local/share/ps5-xenia-manager/app` |
| Xenia | `~/.local/share/ps5-xenia-manager/emulator` |
| Xenia's settings, saves and installed content | `~/.local/share/Xenia` (Xenia's own folder) |
| Your games | `~/Games/XBOX360` (the app's own folder), and `Games/XBOX360` on a removable drive |
| The app's settings | `~/.config/ps5-xenia-manager` |
| The app's log | `~/.local/share/ps5-xenia-manager/ps5-xenia-manager.log` |
| What Xenia printed while a game ran | `~/.local/share/ps5-xenia-manager/emulator.log` |
| Your recordings | Your **Videos** folder, usually `~/Videos` |
| Your screenshots | Your **Pictures** folder, usually `~/Pictures` |
| What `ffmpeg` said during the last recording | `~/.local/share/ps5-xenia-manager/recording.log` |
| The recording and screenshot keys' menu entries | `~/.local/share/applications/ps5-record-*.desktop`, shared by the emulator managers |
| The Steam shortcuts | Steam's `shortcuts.vdf` and `grid` folder, per Steam user |
| The pictures found on SteamGridDB | `~/.local/share/ps5-xenia-manager/covers` |
| The SteamGridDB key, one for the suite | `~/.config/bazzite-console/steamgriddb-key` |
| Launchers | `~/.local/bin/ps5-xenia-manager`, `~/.local/bin/ps5-xenia-run`, `~/.local/bin/ps5-xenia-manager-record` |

## License

GPL-3.0-or-later, see [LICENSE](https://github.com/RobertoTorino/bazzite-console/blob/main/apps/xenia/LICENSE).
Xenia (BSD-3-Clause) is a separate program under its own license, downloaded from its own
releases.
