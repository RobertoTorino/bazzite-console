<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![PS5 RPCS3 Manager](../assets/rpcs3/ps5-rpcs3-manager.webp){ .app-logo }

# PS5 RPCS3 Manager

Plays **PS3 games** on the board with [RPCS3](https://rpcs3.net), an open-source PS3 emulator. The app installs
the RPCS3 build pinned for this version of the app, takes the PS3's firmware, finds your games and adds them to
Steam, so a game starts straight away, on the desktop, from Steam's **Big Picture Mode** or in Game Mode. A game
starts directly with [**Start game**](#start-game), or from Steam with [**Start in Steam**](#start-in-steam). The
app sets RPCS3 up for that: its
welcome dialog and its own update check off, player 1 on your controller, each game's screen. RPCS3 installs the
firmware and the packages itself, without opening its window; its own window opens only for
[RPCS3's settings](#rpcs3s-settings). Use firmware and game files that you are entitled to use.

Whether a game runs, and how well, is up to RPCS3. Its [compatibility list](https://rpcs3.net/compatibility) shows
what others found. Game compatibility and performance vary by title and are not guaranteed on PlayStation 5
hardware running Bazzite.

## Install

Install it from the [portal](../portal.md) (the **Gaming** tab), or from a checkout of the repository:

```bash
apps/rpcs3/install.sh                         # the app, its launchers, a menu entry and a Desktop icon
apps/rpcs3/install.sh --no-desktop-shortcut   # without the Desktop icon
apps/rpcs3/install.sh --uninstall             # remove the app and its RPCS3; keeps its settings and log
apps/rpcs3/install.sh --uninstall --purge     # also remove its settings, covers and log
```

The launcher is `~/.local/bin/ps5-rpcs3-manager`; the app runs on the suite's shared Python environment.

Removing the app takes out the app and the RPCS3 it installed; RPCS3's own folder (the firmware, your saves) and
your games stay. The games in Steam then no longer start: take them out first by unchecking them and pressing
**Update Steam**.

## What you need

- **Your games**, from your own discs or installed from your own packages. The app never downloads games.
- **The PS3's firmware** (`PS3UPDAT.PUP`), the PS3's system software. RPCS3 needs it to start any game.
  The app cannot ship it: download the firmware from
  [PlayStation's firmware page](https://www.playstation.com/en-us/support/hardware/ps3/system-software/), then
  put it in `~/Games/PS3/Firmware`: the app gives it to RPCS3.
- **Steam**, started at least once: a game is started from Steam.
- About 80 MB for RPCS3 itself. Its firmware, saves, settings and installed games go in `~/.config/rpcs3`, its
  shader cache in `~/.cache/rpcs3`.
- **fusermount** (FUSE), which Bazzite has. RPCS3 comes as an AppImage, which mounts itself with it. Without it, it
  unpacks itself to a temporary folder on every start, which takes longer.
- A recording needs `ffmpeg`, `xwininfo` and `pactl`. Bazzite brings all three.

## Use it

The header has four pills: the **RPCS3 version**, **RPCS3 Install**, **RPCS3 Uninstall** and **Refresh**, which reads everything again.

At the right end of the title row are round symbols. Each one shows a state. A symbol is blue when all is
well, and orange when not. Hold the pointer over a symbol to read its state in full.

- **Installed**, an arrow into a tray, shows the app's own state, such as **Not installed**
- **Controller**, a gamepad, shows **Controller connected**, or **No controller** when none is, checked again every few seconds
- **Steam**, Steam's logo, is blue while Steam runs and is signed in, and orange when it is not
- **RPCN**, a globe, shows the state of RPCS3's online service, see [RPCN](#rpcn)
- **Info**, an *i*, shows the app's version and the links to RPCS3's release notes and to this wiki on a click

The window is black with silver text, whatever theme you choose in the portal.

When the window opens without a controller, a desktop notification says so too. It asks you to switch the
controller on or wake it.

A game started from Steam reads the controller that is connected when it starts. So switch yours on before you
start a game, or wake it. When Steam starts a game without a controller, the app also says
so in a desktop notification. A game in Steam starts only while Steam is signed in. So start Steam and sign in
before you start a game.

Under the header, a second row of five pills follows, each with what it is for on top and what it does under it: **Games Install** and **Games Uninstall**, **Available in Steam** (how many of your games are in Steam), **RPCN Account** (see [RPCN](#rpcn)) and **Play time**: the time spent in all your games together, as RPCS3 counts it, with each game's time in the tooltip. Your disc games and the firmware go into the app's own folder (see [Where your games
go](#where-your-games-go)); nothing is chosen or browsed to for them. Below the pills are two columns. The first says in five lines where each stands (**RPCS3:**, **Firmware:**, **Disc games:**, **PKG games:**, **RPCN:**), short, with more in their tooltips. The second shows the **Installed version:** of RPCS3. Under it, **Recording** and **Screenshot** name the keys of [Record a game](#record-a-game) and [Take a screenshot](#take-a-screenshot). They show on the KDE desktop only. Then comes a row of six tabs: **Your games**, **Start game**, **Start in Steam**, **Memory cards**, **View logs** and **Clear logs**. Start game, Start in Steam and Clear logs are buttons.

- **RPCS3**: **Not installed.** or **Installed.**, with the button to use after it, on one line; the version box in
  the header shows the version installed. The tooltip says which build is installed, or what Install takes, and when
  a newer RPCS3 is out. When another build than the one pinned for this version of the app is in use, or RPCS3 updated
  itself in its own window, the tooltip says so, and **Install** puts the pinned build back. Another build and a
  newer RPCS3 also go to the log, once. **Install** downloads RPCS3 from GitHub (about 80 MB): the pinned build,
  checked against its checksum before it is installed. **Uninstall** takes it out again; RPCS3's own folder, with
  the firmware, your saves, settings and installed games, stays.
- **Firmware**: **Uninstalled.**, or the version RPCS3 has and nothing else, such as **4.93** (the folder's
  path is in the tooltip; the **i** beside it says where the firmware comes from). Put the `PS3UPDAT.PUP` you
  downloaded in `~/Games/PS3/Firmware`: once RPCS3 is installed, the app gives it to RPCS3 by itself, when the
  window opens and on **Refresh**, and RPCS3 installs it without opening its window. The line under the tabs says
  when it is done, and the Firmware line shows the new version. A file whose version RPCS3 has already is left
  alone, and so is a file RPCS3 refused, until it changes. An older firmware than the one installed is not given
  to RPCS3. The file stays in the folder.
- **Disc games**: where the app looks for disc games, `~/Games/PS3` and a removable drive's `Games/PS3` (the count
  is in the tooltip; the **i** beside it says what goes there), each game in a folder of its own. Games in
  subfolders are found too, up to five folders deep.
- **PKG games**: RPCS3's games folder, `dev_hdd0/game/` within RPCS3's own folder, while a game is installed in
  it, or **—** while none is (the whole path and the count are in the tooltip). **Install** asks for the folder
  with your `.pkg` files and has RPCS3 install them without opening its window: the `.rap` (or `.edat`) license of
  a PSN game that is beside them first, copied into RPCS3's own folder, then each package, a game's update last
  (an update needs its game installed first). RPCS3 is started once per file, and a large package takes minutes;
  the line under the tabs says what came, and the line and the table follow. The files in the folder itself are
  taken, not those in its subfolders. A game's update is a package too: RPCS3 uses it when it starts the game,
  and the table lists the game once.

Press Escape or the controller's B/back button to close the active window or dialog.

### Versions

The version box in the header is a pill. A click opens the list of the RPCS3 builds installed, with a check mark at
the one in use; pick another to put it in use. The games in Steam start whichever build is in use, and every build
shares RPCS3's own folder (firmware, saves, settings and installed games). **Manage versions…** under the list opens
the version manager:

- **Installed**: every build in the app's folder, the one in use with a check mark and the one pinned in this version
  of the app marked **Tested**. **Use** puts the chosen build in use, **Delete** removes it (not the one in use), and
  **Add** (**Custom build**) takes an AppImage of your own, which is not checked.
- **Download**: **Refresh** asks GitHub which builds there are (RPCS3's newest build only: GitHub lists its thousands
  of builds by name, not by date). **Download** fetches the chosen one, checks it against the SHA-256 GitHub publishes
  for it and puts it beside the others; **Use** then puts it in use.

Only the pinned build, marked **Tested**, was tried on the board. To go back to it, pick it in the version pill's list
or press **RPCS3 Install**, which puts it back in use without a download when it is still there.

### Where your games go

The app has folders of its own, which it makes when it opens; you never choose or browse to a folder for them:

- `~/Games/PS3`: put your disc games there, each in a folder of its own, and they show on **Your games**. On a
  USB drive or an SD card, make a folder `Games/PS3` on it, and the app looks there too while the drive is
  mounted (under `/run/media` or `/media`, as Bazzite mounts it).
- `~/Games/PS3/Firmware`: put `PS3UPDAT.PUP` there, and the app gives it to RPCS3.

Packages (`.pkg`, with their `.rap` or `.edat` licenses) are installed from a folder you choose with **Games
Install**; its window opens in `~/Games/PS3`.

### Your games

The table lists every game found: its title and **ID** (BLUS…, NPUB…) from the game's own files, its version and
its **Folder** (the folder's name; the path is in the tooltip), and its **Screen setting**. It has three kinds of
games:

- **Disc games** in the game folders, each in a folder of its own, as copied from the disc: `PS3_DISC.SFB` and the
  `PS3_GAME` folder. RPCS3 does not start a disc game without its `PS3_DISC.SFB`; the table shows its folder in orange.
- **Disc games RPCS3 knows**: those it started before, wherever they are.
- **Installed games**: games installed from a package, in RPCS3's `dev_hdd0/game`.

```
~/Games/PS3/
└── Demon's Souls/
    ├── PS3_DISC.SFB
    └── PS3_GAME/          PARAM.SFO, ICON0.PNG, USRDIR/EBOOT.BIN, ...
```

**Games Uninstall**, the pill above, deletes the chosen game from the disk. A window first lists what would go, a row each with its
size: a disc game's folder and its update in RPCS3's games folder, or a package game's folder there, and its Steam
shortcut when it is in Steam. Every row is checked; uncheck what you want to keep, then **Delete marked**; **Cancel**
deletes nothing. The saves and the licenses stay. A game the app will not delete (one at the top of a drive, or in a
folder that holds another game) is said so under the tabs: delete it by hand.

#### Screen setting

How the game fills the screen, chosen per game and kept in the game's own settings in RPCS3 (the file RPCS3's own
window writes for a game's custom configuration; the app changes its two lines and leaves the rest):

- **16:9**: the PS3's picture for a wide screen, as RPCS3 draws it by default.
- **4:3**: the picture for a 4:3 screen, with borders on a wide one; for a game made for it.
- **Fill screen**: the picture stretched to fill the window, whatever its shape.

The choice is written the moment you change it, while RPCS3 does not run (RPCS3 writes its own settings when it
closes, over any change made meanwhile). Steam and **Start game** start a game full screen; `ps5-rpcs3-run` without
`--fullscreen` starts it in a window (see [From a terminal](#from-a-terminal)).

#### Steam

Check the games you want in Steam and press **Update Steam**. The app adds them to Steam as non-Steam games, with
the game's own icon and background as their pictures and its icon (`ICON0.PNG`) as the logo on the banner, and
takes out the games you unchecked and games it no longer finds. Steam keeps these files in memory, so it closes for
the change and starts again in the background. The info symbol under the list
says in short what the boxes, **Start in Steam** and **Start game** do; **Steam** in its text opens Steam's library.

In Steam each game's name starts with its system, for example **[PS3] Lumines**, so it stands apart from the same
title on Steam or on another system in Steam's menus. A game whose name in Steam differs from its title in the app
is renamed the next time you press **Update Steam**, which is on for it until then. Steam sees the renamed game as
a new one: its play time stays, but a controller layout or collection you set for it in Steam has to be set again.

The games are in the library under **Non-Steam**, on the desktop, in Big Picture Mode and in Game Mode alike. They
start the game alone in RPCS3, full screen. Steam's menu and **Exit game** work as for any game; on the controller,
**Share + Options** together open RPCS3's own menu with **Exit Game** (see [Controllers](#controllers)).

Steam's overlay works over a game started from Steam, in Big Picture Mode and on the desktop: press **Shift+Tab**
or the **PS button** for the game's page, its controller layout and its settings, without leaving the game. In
Big Picture Mode the PS button opens Steam's menu over the game; pressed again there, it opens the power menu,
with **Exit game** and the way out of Big Picture Mode.

A game started from Steam reads your controllers itself. [How it works](#how-it-works) explains both.

Change Steam from Desktop Mode: in Game Mode Steam is the session itself and cannot close for the change.

##### Covers

A PS3 game has no cover in the shape Steam's library uses, so the app draws one: the game's icon with its title on
a dark background. **Steam artwork…** takes a SteamGridDB API key, one for the whole suite. With it, **Update
Steam** takes a cover from SteamGridDB for each game instead; the wide picture, the banner and the logo stay the
game's own.

**Steam** in the info symbol's text under the table is a link: it opens Steam's library (Steam starts when it does
not run).

#### A game in Steam more than once

The app checks whether a game has more than one shortcut in Steam. When one has, the line under the tabs names
the game and says how often it is there, and the tooltip of its **In Steam** box says the same. **Update Steam** is
on for it: it leaves one shortcut of each game, with the latest play time, and takes the others out. Its question
says how many double shortcuts go.

#### Start game

**Start game**, the tab beside Your games, is a button. Choose a game in the table and click it. The game starts
directly, without Steam. The app runs `ps5-rpcs3-run` with what the game's shortcut in Steam passes. So the game
runs full screen, as from Steam. The game need not be in Steam.

- RPCS3 runs in a session of its own, with no terminal as its input.
- The line under the tabs says **Starting…** until RPCS3 runs. It says so when RPCS3 did not start within 30 seconds.
  The emulator log under **View logs** then says why.
- While RPCS3 runs already, the app starts no second game.
- The tab you were on stays open.

A game started this way runs without Steam's overlay. Close it with **Share + Options**, RPCS3's own menu. See
[Controllers](#controllers).

#### Start in Steam

**Start in Steam**, the tab beside Start game, is a button. Choose a game in the table and click it. The game
starts through Steam, as its shortcut in Steam starts it. When Steam does not run, the app starts Steam first and waits until it is up,
which takes a while, and then starts the game. The line under the tabs says **Starting…** until RPCS3 runs, and
says so when Steam did not start the game. While RPCS3 runs already, no second game is started. The tab you were
on stays open. A
game that is not in Steam yet is not started: the line under the tabs says to check it and press **Update Steam**
first.

#### Exit RPCS3

**Exit RPCS3** ends RPCS3 at once, with everything it started. Use it when RPCS3 is stuck, or when you can't
reach its own window. It is the first button under the table. It turns on only while RPCS3 runs.

The app asks nothing first. A game that runs ends without saving, so save in the game before you click it. The line
under the tabs then says **RPCS3 was ended.**

#### Record a game

**F8** and **F9** record the game that runs to a video, with its sound. **F10** stops the recording and saves the
video. The keys work on the KDE desktop, also while the app is closed. Every emulator manager has the same keys.
[Recording and screenshots](recording.md) says what each key does, where the video goes and how to choose other
keys.

Start the game from Steam or with **Start game**. A game that RPCS3 opened from its own window cannot be recorded.

#### Take a screenshot

**F11** saves a picture of the game that runs in your **Pictures** folder. It works with or without a recording.
[Recording and screenshots](recording.md#take-a-screenshot) has the details.

### Bazzite's volume for RPCS3

Bazzite's sound settings remember a volume and a mute per application, also once the application is closed. So a
game plays without sound while RPCS3 is muted there. It is not RPCS3's own volume.

- The line under the tabs says so in orange when RPCS3 is muted or turned down to nothing.
- **Unmute**, in the row under the games, turns a muted RPCS3 on again. It shows only while RPCS3 is muted. Bazzite
  keeps it on from then on.
- To change a volume that is turned down, use the sound applet while a game plays. That is the speaker in the panel,
  under Applications.

### RPCS3's settings

**RPCS3 settings**, under the games, opens RPCS3's own window. You set RPCS3 there:

- its settings, such as the renderer, the resolution scale, the frame limit and the sound
- its controllers beyond player 1 and 2 (**Pads**)
- its online service (RPCN)

What the app sets by itself, before RPCS3's
window first opens: RPCS3's welcome dialog off (it would wait for a check mark in "I have read the Quickstart guide"
first), RPCS3's question before a game's window closes off ("Exit Game?": a game closed from Steam would stop at
it), RPCS3's own update check off (see [New RPCS3 builds](#new-rpcs3-builds)), RPCS3's dark style when the
suite's theme is dark (the welcome dialog would have offered it) and player 1 on your controller (see
[Controllers](#controllers)). What the app set up goes to the log.

When RPCS3's Settings open with a `config.yml` another build of RPCS3 wrote, RPCS3 asks **Remove obsolete
settings?**: the two builds know different settings. That happens after RPCS3 updated itself in its own window;
with its update check off it does not. Answer **Yes** to let RPCS3 tidy its file for the build that runs.

### Memory cards

A PS3 game keeps each save as a folder, not on a card file. This tab lists the saves on RPCS3's hard disk (`~/.config/rpcs3/dev_hdd0/home/00000001/savedata`, and every other user's): the game, the
save's title, its folder, its size and when it was last written. Select a save to see its picture and what the game
says is in it.

- **Export…** writes the selected saves to one `.zip`, each as its folder, to keep or to share.
- **Import…** puts the saves from a `.zip` there. A `.zip` exported here goes back as it is; a `.zip` with a save's
  files at the top is taken in under the `.zip`'s own name. A save that is there already is replaced only after the
  app asks.
- **Delete…** deletes the selected saves after it asks. A deleted save is gone: export it first to keep a copy.

Nothing is imported or deleted while RPCS3 runs: close it first.

### View logs

Everything the app said and did, with the time: RPCS3 installed or removed, what the app set up in RPCS3, the
firmware, the packages (what RPCS3's own log, `~/.cache/rpcs3/RPCS3.log`, says each package came to) and the
folders chosen, every change to Steam, and every error. Each game started from Steam is logged by its folder's name
when it starts, with whether a controller was connected. The same lines are in
`~/.local/share/ps5-rpcs3-manager/ps5-rpcs3-manager.log`, which turns over at 1 MB (the three older files are
kept). **Clear logs**, the tab beside View logs, empties
the file and the View logs tab and removes the three older files. The log holds what the app did, not your SteamGridDB key or anything personal. `install.sh --uninstall`
keeps it; `--purge` removes it.

Two buttons sit above the log. **PS5 RPCS3 Manager** shows the app's own log. **RPCS3** shows what RPCS3
printed while the last games ran. The run wrapper writes it to `~/.local/share/ps5-rpcs3-manager/emulator.log`.
Every line starts with its time and a level: INFO, WARNING or ERROR. Every line shows your home folder as `~`. This file also turns over at 1 MB, and the app keeps
the three older files. With **RPCS3** chosen, **Clear logs** empties that log and removes its three older files.

Each game's part opens with these lines, written before the game starts:

- how the wrapper started RPCS3
- the RPCS3 build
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

A line RPCS3 prints is an ERROR when it starts with error or tells of a crash. It is a WARNING when it starts with
warning or tells of something that failed. A game can be killed together with the wrapper that logs it. The next
start then says so first, with what the system log has from that start on.

## RPCN

RPCN is RPCS3's online service: online play, friends and scores, in the games RPCS3 supports online. RPCS3 signs in
by itself when a game starts, once it knows your account. **RPCN Account** opens a window for it:

- **Server**: the RPCN server, `np.rpcs3.net` (RPCS3's own) unless you use another one.
- **RPCN name** and **Password**: your account. The name has 3 to 16 letters, digits, `-` or `_`, and is
  case-sensitive when you sign in. A password RPCS3 has already is not shown: leave the field empty to keep it.
- **Email**: needed to create an account, and only then.
- **Token**: the 16 characters the server mails you after it creates the account.

**Create account** makes a new account on the server with that name, password and email; the server mails the
token. **Try sign-in** signs in once and out again, to check the name, password and token. **Resend token** has the server
mail the token again, which it does once every 24 hours. **Save** keeps it all in
RPCS3's own files, with **Sign in to RPCN when a game starts** checked to use it, or unchecked to stop. Close RPCS3
before you save.

The **RPCN** line under the pills names the account that signs in, or says **Off**. In the title row, the globe
shows RPCN's state. Its tooltip says the state in full:

- **RPCN Online**, with a blue globe
- **RPCN Offline**, with an orange globe
- **RPCN Off**, with an orange globe

While RPCS3 runs, it shows whether RPCS3 signed in, as its log says. Otherwise, it shows whether the server answers.

The password is kept and sent as RPCS3 does it, scrambled, never as you typed it. The email address is sent to the
server once and is not kept.

## From a terminal

`ps5-rpcs3-run` starts the installed RPCS3 with the options you give it. The Steam shortcuts use it, so they
keep working when a newer version of the app brings a newer RPCS3.

```bash
ps5-rpcs3-run --no-gui --fullscreen "/path/to/PS3_GAME/USRDIR/EBOOT.BIN"   # a game alone, full screen
ps5-rpcs3-run --no-gui "/path/to/PS3_GAME/USRDIR/EBOOT.BIN"                # a game alone, in a window
ps5-rpcs3-run --installfw "/path/to/PS3UPDAT.PUP"                          # install the firmware
ps5-rpcs3-run --headless --installfw "/path/to/PS3UPDAT.PUP"               # the same, without RPCS3's window
ps5-rpcs3-run --installpkg "/path/to/folder"                               # the .pkg (and .rap) files in a folder
ps5-rpcs3-run --headless --installpkg "/path/to/file.pkg"                  # the same, without RPCS3's window
ps5-rpcs3-run                                                              # RPCS3's own window
```

The run wrapper stays while RPCS3 runs. It passes a stop from Steam on to RPCS3, and ends with RPCS3's exit
code. What RPCS3 prints goes to `~/.local/share/ps5-rpcs3-manager/emulator.log`, not to the terminal. The
View logs tab shows it.

## New RPCS3 builds

RPCS3 has no stable releases: it publishes a new build for almost every change, and now and then marks one with a
version number (0.0.43). Each version of the app pins one build, the one **Install** puts in. When the window opens,
the app asks GitHub for RPCS3's newest version number. When that one is newer, the RPCS3 line's tooltip and the log
say so, with a link to what is new; the app does not install it by itself, but the [version manager](#versions) can. A
newer RPCS3 comes with a newer version of the app, from the [portal](../portal.md): after updating the app, the RPCS3
line's tooltip says so, and **Install** brings it.

RPCS3's own window looks for a newer build when it opens and offers to update itself; the app turns that check
off, so the build stays the pinned one (RPCS3's **Help** menu can still update it by hand). If you update it there,
the RPCS3 line's tooltip says that RPCS3 updated itself, and **Install** puts the pinned build back; RPCS3's
Settings then ask once to remove the settings the other build left (see [RPCS3's settings](#rpcs3s-settings)). A
game started from Steam never asks.

## How it works

The Steam shortcuts start `ps5-rpcs3-run`, which starts RPCS3. Two things change because Steam is the one that
starts it.

**Start game** starts `ps5-rpcs3-run` too, but not through Steam. Neither change applies to a game started that way.

### Controllers

When Steam starts a game, it tells the game's controller library (SDL) to ignore the controllers Steam handles
itself, and gives the game Steam's virtual controller in their place (Steam Input). With RPCS3's SDL controller
setting, RPCS3 then sees only that virtual controller: it has no motion sensors, and on the desktop it follows the
layout Steam has active, which may be Steam's desktop layout (mouse and keys).

So the run wrapper undoes it: while a real controller is connected, RPCS3 reads that controller itself and leaves
Steam's virtual one (USB ID `28DE:11FF`) out. The PS button stays Steam's. Without a real controller, the wrapper
leaves Steam's choice as it is.

RPCS3 only reads a controller that its pad settings name; until they name one, it plays with the keyboard. So the
app writes them: player 1 on the controller connected (a second one is player 2), through RPCS3's SDL controller
setting with RPCS3's own button layout for it, so Cross is the bottom face button and **Share + Options**
together (or the Guide button) open RPCS3's own menu in the game, with **Exit Game** in it: RPCS3 has no button
chord that quits a game outright, that menu is its way out on the controller, beside Steam's. RPCS3 knows a
controller by the name SDL gives it, which is not the kernel's: the app asks SDL (Bazzite's SDL3 library, the same
RPCS3 uses) for the names whenever the controllers connected change, and the log says which player went on which
name. Once you save RPCS3's own **Pads** settings in its window, that file is RPCS3's and the app leaves it alone.
On a system without SDL3 the app writes the kernel's name, which RPCS3 may not match; the log says so.

### A game renamed, moved or gone

A game renamed or moved after it was put in Steam keeps its mark: the app knows each game in Steam by its code (or,
without one, its file's size), so on **Refresh** it finds the game again under its new name, checked, and says so
under the tabs; **Update Steam** then takes the old shortcut out and puts the game in under its new name. A
shortcut to a game that is no longer there (deleted, or on a drive that is not in) does not start RPCS3: a
window says which file is missing and what to do, and closes by itself, so Steam sees the game end.

### Steam's overlay on the desktop

The KDE desktop of Bazzite is a Wayland session. RPCS3 opens its windows through Wayland when it can, but Steam on
the desktop only sees windows that go through X11 (XWayland, the X11 server within the Wayland session). A game
window Steam cannot see has no overlay: **Shift+Tab** and the **PS button** do nothing.

So on the Wayland desktop, the run wrapper has RPCS3 open its windows through XWayland (`QT_QPA_PLATFORM=xcb`). That
goes for every game, started from Steam or with **Start game**. A recording reads the game's picture from that
window too. Steam's overlay then works as in any other game. A handheld's Game Mode runs every game through X11
already.

### Recording

The keys run `ps5-record`, which gives them to `ps5-rpcs3-manager-record` when RPCS3 has the game. The command
finds the game as the `EBOOT.BIN` at the end of RPCS3's command line, and its window by the class `RPCS3`.
[Recording and screenshots](recording.md#how-it-works) has the details.

## What goes where

| What | Where |
|---|---|
| The app | `~/.local/share/ps5-rpcs3-manager/app` |
| RPCS3 | `~/.local/share/ps5-rpcs3-manager/emulator` |
| RPCS3's firmware, saves, settings, installed games | `~/.config/rpcs3` (RPCS3's own folder) |
| RPCS3's play time per game | `~/.config/rpcs3/GuiConfigs/persistent_settings.dat`, RPCS3's own |
| RPCS3's settings (**RPCS3 settings**) | `~/.config/rpcs3/config.yml`, RPCS3's own |
| RPCS3's GUI settings (the welcome dialog, the exit question, the update check, the style) | `~/.config/rpcs3/GuiConfigs/CurrentSettings.ini`, RPCS3's own |
| Player 1 and 2 on your controllers | `~/.config/rpcs3/input_configs/global/Default.yml`, RPCS3's own |
| Each game's screen setting | `~/.config/rpcs3/custom_configs/config_<Id>.yml`, RPCS3's own |
| RPCS3's shader cache and its own log (`RPCS3.log`, read for what an install did) | `~/.cache/rpcs3` |
| The volume Bazzite remembers for RPCS3 (read only) | `~/.local/state/wireplumber/stream-properties`, WirePlumber's |
| Your disc games and the firmware file | `~/Games/PS3` and `~/Games/PS3/Firmware` (the app's own folder), and `Games/PS3` on a removable drive |
| The app's settings | `~/.config/ps5-rpcs3-manager` |
| The app's log | `~/.local/share/ps5-rpcs3-manager/ps5-rpcs3-manager.log` |
| What RPCS3 printed while a game ran | `~/.local/share/ps5-rpcs3-manager/emulator.log` |
| Your recordings | Your **Videos** folder, usually `~/Videos` |
| Your screenshots | Your **Pictures** folder, usually `~/Pictures` |
| What `ffmpeg` said during the last recording | `~/.local/share/ps5-rpcs3-manager/recording.log` |
| The recording and screenshot keys' menu entries | `~/.local/share/applications/ps5-record-*.desktop`, shared by the emulator managers |
| The Steam shortcuts | Steam's `shortcuts.vdf` and `grid` folder, per Steam user |
| The covers found on SteamGridDB | `~/.local/share/ps5-rpcs3-manager/covers` |
| Launchers | `~/.local/bin/ps5-rpcs3-manager`, `~/.local/bin/ps5-rpcs3-run`, `~/.local/bin/ps5-rpcs3-manager-record` |

RPCS3 can keep its drives elsewhere (its **Configuration > Virtual File System**); the app reads where they are.

## License

GPL-3.0-or-later, see [LICENSE](https://github.com/RobertoTorino/bazzite-console/blob/main/apps/rpcs3/LICENSE).
RPCS3 is a separate program under its own license (GPL-2.0), downloaded from its own release.
