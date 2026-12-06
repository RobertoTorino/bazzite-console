<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![PS5 PPSSPP Manager](../assets/ppsspp/ps5-ppsspp-manager.webp){ .app-logo }

# PS5 PPSSPP Manager

Plays **PSP games** on the board with [PPSSPP](https://www.ppsspp.org), an open-source PSP emulator. The app
installs the PPSSPP release pinned for this version of the app, finds your games and adds them to Steam, so they
start from **Game Mode** like any other game. It also sets PPSSPP's common picture, sound, controller and display
settings, and can rename ISO and CSO files after their game metadata.

Whether a game runs, and how well, is up to PPSSPP. Its [compatibility list](https://report.ppsspp.org) shows what
others found. PSP game compatibility and performance vary by title and are not guaranteed on PlayStation 5 hardware
running Bazzite.

## What you need

- **Your games**, dumped from your own discs: ISO, CSO or CHD images, or (for homebrew and games bought digitally)
  a folder with an `EBOOT.PBP`. The app never downloads games. Use game files you are entitled to use.
- **Steam**, started at least once, for Game Mode.
- About 50 MB for PPSSPP itself. Its saves, settings and memory stick games go in `~/.config/ppsspp`, the PSP's
  memory stick.
- **fusermount** (FUSE), which Bazzite has. PPSSPP comes as an AppImage, which mounts itself with it. Without it,
  it unpacks itself to a temporary folder on every start, which takes longer.
- A recording needs `ffmpeg`, `xwininfo` and `pactl`. Bazzite brings all three.

No firmware is needed: PPSSPP plays the PSP's system software itself.

## Install

Install it from the [portal](../portal.md) (the **Gaming** tab), or from a checkout of the repository:

```bash
apps/ppsspp/install.sh                         # the app, its launcher, a menu entry and a Desktop icon
apps/ppsspp/install.sh --no-desktop-shortcut   # without the Desktop icon
apps/ppsspp/install.sh --uninstall             # remove it; --purge removes its settings and log too
```

The launcher is `~/.local/bin/ps5-ppsspp-manager`; the app runs on the suite's shared Python environment. Installing
needs no root: run it as your own user. PPSSPP itself is not part of the install: the app downloads it when you
press **Install**.

Removing the app takes out the app and the PPSSPP it installed; PPSSPP's own folder (your saves, settings and memory
stick games) and your games stay. The games in Steam then no longer start: take them out first by unchecking them and
pressing **Update Steam**. With `--uninstall --purge` the app's settings, the covers found on SteamGridDB and the
log go too.

## Use it

The header has four pills: the **PPSSPP version**, **PPSSPP Install**, **PPSSPP Uninstall** and **Refresh**, which reads everything again.

At the right end of the title row are round symbols. Each one shows a state. A symbol is blue when all is
well, and orange when not. Hold the pointer over a symbol to read its state in full.

- **Installed**, an arrow into a tray, shows the app's own state, such as **Not installed**
- **Controller**, a gamepad, shows **Controller connected**, or **No controller** when none is, checked again every few seconds
- **Steam**, Steam's logo, is blue while Steam runs and is signed in, and orange when it is not
- **Info**, an *i*, shows the app's version and the links to PPSSPP's release notes and to this wiki on a click

The window is black with silver text, whatever theme you choose in the portal.

When the window opens without a controller, a desktop notification says so too. It asks you to switch the
controller on or wake it.

A game started from Steam reads the controller that is connected when it starts, so switch yours on first. A game
in Steam starts only while Steam is signed in. So start Steam and sign in before you start a game.

Under the header, a second row of four pills follows, each with what it is for on top and what it does under it: **Games Rename** and **Games Uninstall**, **Available in Steam** (how many of your games are in Steam) and **Play time**: the time spent in all your games together, as PPSSPP counts it, with each game's time in the tooltip. Below the pills are two columns. The first says in two lines where each stands (**PPSSPP:**, **Game folder:**), short, with more in their tooltips. The second shows the **Installed version:** of PPSSPP. Under it, **Recording** and **Screenshot** name the keys of [Record a game](#record-a-game) and [Take a screenshot](#take-a-screenshot). They show on the KDE desktop only. Then comes a row of six tabs: **Your games**, **Start game**, **Start in Steam**, **Memory cards**, **View logs** and **Clear logs**. Start game, Start in Steam and Clear logs are buttons. PPSSPP's own window holds its settings. Open it with **PPSSPP settings** under the games.

- **PPSSPP**: **Not installed.** or **Installed.**, with the button to use after it, on one line. The tooltip says
  which release is installed, or what Install takes, and when a newer PPSSPP is out. **Install** asks first, then
  downloads PPSSPP from its GitHub release (about 48 MB) and checks it against the checksum pinned in this version of
  the app before installing it; a file that differs is not installed. When another release is in use, the tooltip and
  the log say so, and **Install** puts the pinned one back in use. **Uninstall** takes it out again; PPSSPP's own
  folder, with your saves, settings and memory stick games, stays.
- **Game folder**: where the app looks for games, `~/Games/PSP` and a removable drive's `Games/PSP` (see [Where
  your games go](#where-your-games-go)); nothing is chosen or browsed to. The **i** beside them says what goes
  there, and the tooltip how many games are on PPSSPP's memory stick. A game may sit up to five folders deep.
- **Games Rename** renames the ISO and CSO images after their `PARAM.SFO`: see [Renaming the
  files](#renaming-the-files).

Press Escape or the controller's B/back button to close the active window or dialog.

### Versions

The version box in the header is a pill. A click opens the list of the PPSSPP builds installed, with a check mark at
the one in use; pick another to put it in use. The games in Steam start whichever build is in use, and every build
shares PPSSPP's own folder (saves and settings). **Manage versions…** under the list opens the version manager:

- **Installed**: every build in the app's folder, the one in use with a check mark and the one pinned in this version
  of the app marked **Tested**. **Use** puts the chosen build in use, **Delete** removes it (not the one in use), and
  **Add** (**Custom build**) takes an AppImage of your own, which is not checked.
- **Download**: **Refresh** asks GitHub which builds there are (its releases that have a Linux AppImage). **Download**
  fetches the chosen one, checks it against the SHA-256 GitHub publishes for it and puts it beside the others; **Use**
  then puts it in use.

Only the pinned build, marked **Tested**, was tried on the board. To go back to it, pick it in the version pill's list
or press **PPSSPP Install**, which puts it back in use without a download when it is still there.

### Where your games go

The app has a folder of its own, which it makes when it opens; you never choose or browse to a folder:
`~/Games/PSP`. Put your disc images and your `EBOOT.PBP` folders there, or in folders in it, and they show in the
table. On a USB drive or an SD card, make a folder `Games/PSP` on it, and the app looks there too while the drive is
mounted (under `/run/media` or `/media`, as Bazzite mounts it).

### Your games

The table lists every game found: its title and ID (ULUS…, UCES…) from the `PARAM.SFO` inside the image, its kind,
its file and its [screen setting](#screen-setting). It has two kinds of games:

- **Disc images** in the game folders: ISO and CSO are read for their title, ID and pictures. A **CHD** is listed
  under its file name: the app does not look into that archive format, so Steam gets no pictures from it, but
  PPSSPP plays it the same. An image without a PSP game in it, such as a UMD video, is not listed.
- **Memory stick games**: folders with an `EBOOT.PBP`, in the game folders and on PPSSPP's own memory stick
  (`~/.config/ppsspp/PSP/GAME`), where PPSSPP keeps homebrew and installed games. A game's update there (its
  `PARAM.SFO` says category PG) is not a game to start: PPSSPP lays it over the disc game by itself.

**Games Uninstall**, the pill above, deletes the chosen game from the disk. A window first lists what would go, a row each with its
size: the disc image, or a memory stick game's own folder, and its Steam shortcut when it is in Steam. Every row is
checked; uncheck what you want to keep, then **Delete marked**; **Cancel** deletes nothing. The saves on the memory
stick stay. A game the app will not delete (one at the top of a drive, or in a folder that holds another game) is
said so under the tabs: delete it by hand. Close PPSSPP first: nothing is removed while it runs.

**PPSSPP settings** opens PPSSPP's own window. It has PPSSPP's settings, its controller settings and its game list.
[**Start game**](#start-game) starts the chosen game directly. [**Start in Steam**](#start-in-steam) starts it
through Steam.

#### Steam

Check the games you want in Steam and press **Update Steam**. The app adds them to Steam as non-Steam games, with
the game's own icon and background (from inside the image) as their pictures and its icon (`ICON0.PNG`) as the
logo on the banner, and takes out the games you unchecked and games it no longer finds. Steam keeps these files in
memory, so it closes for the change and starts again in the background. PPSSPP has to be installed first: the games
in Steam start it. The info symbol under the list
says in short what the boxes, the two start tabs and **Screen setting** do. **Steam** in its text opens Steam's
library.

In Steam each game's name starts with its system, for example **[PSP] Lumines**, so it stands apart from the same
title on Steam or on another system in Steam's menus. Two games with the same title get their ID after the name.

The games are in the library under **Non-Steam**, on the desktop, in Big Picture Mode and in Game Mode alike. They
start the game full screen in PPSSPP, with an **Exit** entry in PPSSPP's pause menu. Steam's menu and **Exit game**
work as for any game.

Steam's overlay works over a game started from Steam, in Game Mode and on the desktop: press **Shift+Tab** or the
**PS button** for the game's page, its controller layout and its settings, without leaving the game.

A game started from Steam reads your controllers itself. [How it works](#how-it-works) explains both.

Change Steam from Desktop Mode: in Game Mode Steam is the session itself and cannot close for the change. **Update
Steam** is off there, and until Steam has been started once on the board.

##### Covers

A PSP game has no cover in the shape Steam's library uses, so the app draws one: the game's icon with its title on a
dark background. With a SteamGridDB API key, entered under **Steam artwork…**, **Update Steam** looks each game up
on SteamGridDB by its title and takes a cover from there instead; the background and the logo on the game's page
stay the game's own. The key is free with a SteamGridDB account, and it is one key for every app of the suite, kept
in `~/.config/bazzite-console/steamgriddb-key`. Leave the field empty to look nothing up: the covers already found
stay in use.

**Steam** in the info symbol's text under the table is a link: it opens Steam's library (Steam starts when it does
not run).

#### A game in Steam more than once

The app checks whether a game has more than one shortcut in Steam. When one has, the line under the tabs names
the game and says how often it is there, and the tooltip of its **In Steam** box says the same. **Update Steam** is
on for it: it leaves one shortcut of each game, with the latest play time, and takes the others out. Its question
says how many double shortcuts go.

#### Screen setting

The **Screen setting** column sets how each game fills the screen:

- **Original** shows the PSP's picture in its own shape. This is PPSSPP's default.
- **Fill screen** stretches the picture to fill the window.

The app keeps the choice in the game's own settings in PPSSPP. That is the file `<ID>_ppsspp.ini` beside
`ppsspp.ini`, for example `ULUS10041_ppsspp.ini`. A game without its own file starts with PPSSPP's own setting.
The column then shows that setting.

PPSSPP's own settings for a game also live in that file. A game's file holds a copy of your controller mapping and
your post-processing shaders. PPSSPP needs that copy, or it uses its own mapping for the game. The app makes the copy
when it makes the file. A later change to these in PPSSPP's main settings does not reach the game's file.

A game without a disc ID has no box to change. That can be a CHD or a homebrew game. The app writes nothing while
PPSSPP runs.

#### Start game

The tab beside Your games, **Start game**, is a button. Choose a game in the table and click it. The game starts
directly in PPSSPP, without Steam. PPSSPP opens full screen, as from the game's shortcut in Steam. The game need not
be in Steam. The line under the tabs says **Starting…** until PPSSPP runs. While PPSSPP already runs, the app starts
no second game.

#### Start in Steam

The tab beside Start game, **Start in Steam**, is a button. Choose a game in the table and click it: the game starts through Steam,
as its shortcut in Steam starts it. When Steam does not run, the app starts Steam first and waits until it is up,
which takes a while, and then starts the game. The line under the tabs says **Starting…** until PPSSPP runs, and
says so when Steam did not start the game. While PPSSPP runs already, no second game is started. The tab you were
on stays open. A
game that is not in Steam yet is not started: the line under the tabs says to check it and press **Update Steam**
first.

#### Exit PPSSPP

**Exit PPSSPP** ends PPSSPP at once, with everything it started. Use it when PPSSPP is stuck, or when you can't
reach its own window. It is the first button under the table. It turns on only while PPSSPP runs.

The app asks nothing first. A game that runs ends without saving, so save in the game before you click it. The line
under the tabs then says **PPSSPP was ended.**

#### Record a game

**F8** and **F9** record the game that runs to a video, with its sound. **F10** stops the recording and saves the
video. The keys work on the KDE desktop, also while the app is closed. Every emulator manager has the same keys.
[Recording and screenshots](recording.md) says what each key does, where the video goes and how to choose other
keys.

Start the game from Steam or with **Start game**. A game that PPSSPP opened from its own window cannot be recorded.

#### Take a screenshot

**F11** saves a picture of the game that runs in your **Pictures** folder. It works with or without a recording.
[Recording and screenshots](recording.md#take-a-screenshot) has the details.

### Memory cards

A PSP game keeps each save as a folder on the memory stick, not on a card file. This tab lists the saves on
PPSSPP's memory stick (`~/.config/ppsspp/PSP/SAVEDATA`): the game, the save's title, its folder, its size and when
it was last written. Select a save to see its picture and what the game says is in it.

- **Export…** writes the selected saves to one `.zip`, each as its folder, to keep or to share.
- **Import…** puts the saves from a `.zip` on the memory stick. A `.zip` exported here goes back as it is; a `.zip`
  with a save's files at the top is taken in under the `.zip`'s own name. A save that is there already is replaced
  only after the app asks.
- **Delete…** deletes the selected saves after it asks. A deleted save is gone: export it first to keep a copy.

Nothing is imported or deleted while PPSSPP runs: close it first.

### View logs

Everything the app said and did, with the time: PPSSPP installed or removed, what the app set up in PPSSPP, files
renamed, games deleted, every change to Steam, and every error. The same lines are in
`~/.local/share/ps5-ppsspp-manager/ps5-ppsspp-manager.log`, which turns over at 1 MB (the three older files are
kept). **Clear logs**, the tab beside View logs, empties
the file and the View logs tab and removes the three older files. The log holds what the app did, with your home folder written as `~`, and not your SteamGridDB key.
`install.sh --uninstall` keeps it; `--purge` removes it.

Two buttons sit above the log. **PS5 PPSSPP Manager** shows the app's own log. **PPSSPP** shows what PPSSPP
printed while the last games ran. The run wrapper writes it to `~/.local/share/ps5-ppsspp-manager/emulator.log`.
Every line starts with its time and a level: INFO, WARNING or ERROR. Every line shows your home folder as `~`. This file also turns over at 1 MB, and the app keeps
the three older files. With **PPSSPP** chosen, **Clear logs** empties that log and removes its three older files.

Each game's part opens with these lines, written before the game starts:

- how the wrapper started PPSSPP
- the PPSSPP build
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

A line PPSSPP prints is an ERROR when it starts with error or tells of a crash. It is a WARNING when it starts with
warning or tells of something that failed. A game can be killed together with the wrapper that logs it. The next
start then says so first, with what the system log has from that start on.

## Renaming the files

A dumped disc often gets a meaningless file name. **Games Rename** opens the **Rename files** window with the ISO
and CSO images the app found and the name each would get from its own `PARAM.SFO`: pick one of eight naming
templates under **Naming**, and press **Rename all**. The window shows the selected game's pictures (a click cycles
ICON0, PIC0 and PIC1), and for a title in another language you can type a **translation**, used as the title in
that file's new name (**Translate** opens the title in Google Translate, in your browser). A name another file
already has is never taken over; characters that are illegal in file names are removed. The app remembers the
template you chose.

| Naming | Example |
|---|---|
| ID - Title | `ULJM05437 - Ever17.iso` |
| ID Title | `ULJM05437 Ever17.iso` |
| ID - Title - Version | `ULJM05437 - Ever17 - v1.01.iso` |
| Title - ID | `Ever17 - ULJM05437.iso` |
| Title ID | `Ever17 ULJM05437.iso` |
| Title only | `Ever17.iso` |
| Title [ID] | `Ever17 [ULJM05437].iso` |
| Title [ID] [Version] | `Ever17 [ULJM05437] [v1.01].iso` |

A memory stick game is never renamed (its file must stay `EBOOT.PBP`), and a CHD is not read; with no ISO or CSO
image found, **Games Rename** is off. A renamed game that is in Steam needs **Update Steam** afterward: its
shortcut names the file.

## From a terminal

`ps5-ppsspp-run` starts the installed PPSSPP with the options you give it. The Steam shortcuts use it, so
they keep working when a newer version of the app brings a newer PPSSPP.

```bash
ps5-ppsspp-run --fullscreen --pause-menu-exit "/path/to/game.iso"   # a game full screen (Steam)
ps5-ppsspp-run "/path/to/game.iso"                                  # a game, as PPSSPP is set up
ps5-ppsspp-run                                                      # PPSSPP's own window
```

The run wrapper stays while PPSSPP runs. It passes a stop from Steam on to PPSSPP, and ends with PPSSPP's exit
code. What PPSSPP prints goes to `~/.local/share/ps5-ppsspp-manager/emulator.log`, not to the terminal. The
View logs tab shows it.

## New PPSSPP releases

Each version of the app pins one PPSSPP release, the one **Install** puts in. When the window opens, the app asks
GitHub for PPSSPP's newest release. When that one is newer, the PPSSPP line's tooltip and the log say so, with a link
to what is new; the app does not install it by itself, but the [version manager](#versions) can. A newer PPSSPP comes
with a newer version of the app, from the [portal](../portal.md): after updating the app, the tooltip and the log say
so, and **Install** brings it. PPSSPP's own notice of a new release is turned off by the app (see below); on Linux
PPSSPP does not update itself.

## How it works

The Steam shortcuts start `ps5-ppsspp-run`, which starts PPSSPP. Two things change when Steam is the one that
starts it. Started from outside Steam, PPSSPP runs as it is. That is the case with **Start game**, with **PPSSPP
settings** and with `ps5-ppsspp-run` in a terminal. **Start game** runs the wrapper in a session of its own
(`systemd-run --user --scope`), with nothing as its input.

Once PPSSPP is installed, each time the window opens and while PPSSPP does not run, the app turns off PPSSPP's
notice of a newer release in its settings (`PSP/SYSTEM/ppsspp.ini` on its memory stick): a newer PPSSPP comes with
the app. Everything else in the file stays as PPSSPP wrote it, and what changed goes to the log.

The app goes online for three things: the download of PPSSPP from GitHub when you press **Install**, the question
to GitHub for PPSSPP's newest release when the window opens, and, only with a SteamGridDB key, the covers from
SteamGridDB on **Update Steam**. [Privacy](../privacy.md#what-goes-over-the-network) has the whole suite's list.

### Controllers

When Steam starts a game, it tells the game's controller library (SDL) to ignore the controllers Steam handles
itself, and gives the game Steam's virtual controller in their place (Steam Input). PPSSPP then sees only that
virtual controller, and on the desktop it follows the layout Steam has active, which may be Steam's desktop layout
(mouse and keys).

So the run wrapper undoes it: while a real controller is connected, PPSSPP reads that controller itself and leaves
Steam's virtual one (USB ID `28DE:11FF`) out. The PS button stays Steam's. Without a real controller, where the
only controls are Steam's virtual controller, the wrapper leaves Steam's choice as it is. Controls are mapped in
PPSSPP's own window (**PPSSPP settings**, then **Settings > Controls**).

### A game renamed, moved or gone

A game renamed or moved after it was put in Steam keeps its mark: the app knows each game in Steam by its code (or,
without one, its file's size), so on **Refresh** it finds the game again under its new name, checked, and says so
under the tabs; **Update Steam** then takes the old shortcut out and puts the game in under its new name. A
shortcut to a game that is no longer there (deleted, or on a drive that is not in) does not start PPSSPP: a
window says which file is missing and what to do, and closes by itself, so Steam sees the game end.

### Steam's overlay on the desktop

The KDE desktop of Bazzite is a Wayland session. PPSSPP (an SDL program) may open its window through Wayland, but
Steam on the desktop only sees windows that go through X11 (XWayland, the X11 server within the Wayland session).
A game window Steam cannot see has no overlay: **Shift+Tab** and the **PS button** do nothing.

So on the Wayland desktop, the run wrapper has PPSSPP open its window through XWayland (`SDL_VIDEODRIVER=x11`). That
goes for every game, started from Steam or with **Start game**. A recording reads the game's picture from that
window too. Steam's overlay then works as in any other game. Game Mode runs every game through X11 already.

### Recording

The keys run `ps5-record`, which gives them to `ps5-ppsspp-manager-record` when PPSSPP has the game. The command
finds the game at the end of PPSSPP's command line, and its window by the class `PPSSPPSDL`. [Recording and
screenshots](recording.md#how-it-works) has the details.

## What goes where

| What | Where |
|---|---|
| The app | `~/.local/share/ps5-ppsspp-manager/app` |
| PPSSPP | `~/.local/share/ps5-ppsspp-manager/emulator` |
| PPSSPP's saves, settings, memory stick games | `~/.config/ppsspp` (the PSP's memory stick) |
| Your games | `~/Games/PSP` (the app's own folder), and `Games/PSP` on a removable drive |
| The app's settings | `~/.config/ps5-ppsspp-manager` |
| The app's log | `~/.local/share/ps5-ppsspp-manager/ps5-ppsspp-manager.log` |
| What PPSSPP printed while a game ran | `~/.local/share/ps5-ppsspp-manager/emulator.log` |
| Your recordings | Your **Videos** folder, usually `~/Videos` |
| Your screenshots | Your **Pictures** folder, usually `~/Pictures` |
| What `ffmpeg` said during the last recording | `~/.local/share/ps5-ppsspp-manager/recording.log` |
| The recording and screenshot keys' menu entries | `~/.local/share/applications/ps5-record-*.desktop`, shared by the emulator managers |
| The Steam shortcuts | Steam's `shortcuts.vdf` and `grid` folder, per Steam user |
| The covers found on SteamGridDB | `~/.local/share/ps5-ppsspp-manager/covers` |
| The SteamGridDB key, one for the suite | `~/.config/bazzite-console/steamgriddb-key` |
| Launchers | `~/.local/bin/ps5-ppsspp-manager`, `~/.local/bin/ps5-ppsspp-run`, `~/.local/bin/ps5-ppsspp-manager-record` |

PPSSPP can keep its memory stick elsewhere (its `--root` option and settings); the app reads the standard place.

## License

GPL-3.0-or-later, see [LICENSE](https://github.com/RobertoTorino/bazzite-console/blob/main/apps/ppsspp/LICENSE).
PPSSPP is a separate program under its own license (GPL-2.0-or-later), downloaded from its own
release.
