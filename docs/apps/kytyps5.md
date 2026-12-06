<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

![PS5 KytyPS5 Manager](../assets/kytyps5/ps5-kytyps5.webp){ .app-logo }

# PS5 KytyPS5 Manager

PS5 KytyPS5 Manager plays **PS5 games** on the board with
[KytyPS5-Native](https://github.com/superkeka/KytyPS5-Native), an open-source PS5 emulator. The app does these
things for you:

- It installs the KytyPS5-Native release it was tried with.
- It checks whether the board has the memory settings the emulator asks for.
- It finds the games in your game folders.
- It adds them to Steam.
- It records a game to a video, with its sound, on a key.
- It saves a screenshot of a game on a key.

A game then starts from Steam like any other. KytyPS5-Native decides whether a game runs, and how well.

KytyPS5-Native is written for the AMD BC-250. Its README says it "will likely run on a PS5 under Linux too".

The app changes nothing on the board by itself. It only reads the memory settings. The emulator's GPU helper is an
option that you install yourself, see [The GPU helper](#the-gpu-helper).

## What you need

- **Your games**, from your own PS5. Each game sits in a folder of its own, with its `eboot.bin` and its `sce_sys`
  folder. The app never downloads games.
- **Steam**, started at least once.
- About 110 MB for KytyPS5-Native itself. The download is about 41 MB.
- **The memory settings the emulator asks for**, see [Board settings](#board-settings).
- A recording needs `ffmpeg`, `xwininfo` and `pactl`. Bazzite brings all three.
- A screenshot needs `ffmpeg` and `xwininfo`.

## Using it

The header has four pills:

- **KytyPS5 version**, the date of the installed release
- **KytyPS5 Install**
- **KytyPS5 Uninstall**
- **Refresh**, which reads everything again

At the right end of the title row are round symbols. Each one shows a state. A symbol is blue when all is
well, and orange when not. Hold the pointer over a symbol to read its state in full.

- **Installed**, an arrow into a tray, shows the app's own state, such as **Not installed** or **Check the board**
- **Controller**, a gamepad, shows **Controller connected**, or **No controller** when none is, checked again every few seconds
- **Steam**, Steam's logo, is blue while Steam runs and is signed in, and orange when it is not
- **Info**, an *i*, shows the app's version and the links to KytyPS5-Native's release notes and to this wiki on a click

The window is black with silver text, whatever theme you choose in the portal.

When the window opens without a controller, a desktop notification says so too. It asks you to switch the
controller on or wake it.

A game started from Steam reads the controller that is connected when it starts. So switch yours on before you
start a game, or wake it. A game in Steam starts only while Steam is signed in.

Under the header is a second row of five pills:

- **Games Install**, which is off
- **Games Uninstall**
- **Available in Steam**, how many of your games are in Steam
- **Board settings**, **Ok** or how many settings differ
- **GPU helper**, **Install** or **Uninstall**

Under the pills, four lines give the state of KytyPS5-Native, the board, the game folders and the GPU helper. The
installed version is beside them. Under it, **Recording** and **Screenshot** name the keys of
[Record a game](#record-a-game) and [Take a screenshot](#take-a-screenshot). They show on the KDE desktop only.

### Install KytyPS5-Native

Click **KytyPS5 Install**. The app asks first, then downloads the release from GitHub. It checks the file against
the SHA-256 this version of the app was tried with. A file that differs is not installed.

**KytyPS5 Uninstall** removes the installed emulator. Your saves, the emulator's settings and your games stay. The
GPU helper also stays, so uninstall it first with its own pill.

### Board settings

KytyPS5-Native's README asks three things of an AMD BC-250:

| Setting | What it asks |
|---|---|
| VRAM split | 512 MB, for big games |
| GTT limit | 14 GiB (`ttm.pages_limit=3670016`) |
| GPU driver options | `sched_policy=2 vm_update_mode=0 cwsr_enable=0` |

The app reads what the board has and shows **Ok** in green, or **Not as KytyPS5-Native asks** in orange. Click the info
symbol beside it for each figure next to what is asked. The app sets none of them.

This suite has no app that sets the VRAM split or the GTT limit. The GPU driver options are kernel arguments on
Bazzite. Set them in a terminal, then restart:

```bash
rpm-ostree kargs --append-if-missing=amdgpu.sched_policy=2 --append-if-missing=amdgpu.vm_update_mode=0 --append-if-missing=amdgpu.cwsr_enable=0
```

These three options change the GPU driver for every program, not only for the emulator. Remove them the same way,
with `--delete-if-present=` in place of `--append-if-missing=`.

### Where your games go

Put your games in `~/Games/PS5`, each in a folder of its own. The app makes that folder when it opens. A USB drive
or an SD card with a `Games/PS5` folder is checked too. The app looks up to five folders deep. **Games Install** is
off, because KytyPS5-Native has no installer for a game.

### Your games

The **Your games** tab lists every game found, with its title, ID, version and folder. The title, ID and version
come from the game's own `sce_sys/param.json`. A game without that file is listed under its folder's name.

**Games Uninstall** deletes the chosen game from the disk. A window first lists what would go, with its size. You
choose what to keep. Nothing is deleted before you confirm, and your saves stay.

#### Steam

Check the box before a game and click **Update Steam**. The app adds the game to Steam as a non-Steam game, named
**[PS5]** and its title. Uncheck a game and click **Update Steam** to take it out again. Steam closes for the change
and starts again.

The shortcut starts the game in a window or full screen, as KytyPS5-Native's own settings say. It gets the game's
own pictures as its artwork in Steam. A shortcut made by an earlier version of the app always starts full screen.
**Update Steam** is then on and brings it up to date.

**Steam artwork…** takes a SteamGridDB API key, one for the whole suite. With a key, **Update Steam** gives each
game its cover from SteamGridDB.

#### Start game

Choose a game under **Your games** and click the **Start game** tab. The game starts directly, without Steam. It does
not need to be in Steam, and Steam does not start for it. The line under the tabs says when KytyPS5-Native runs.

#### Start in Steam

Click the **Start in Steam** tab to start the chosen game through Steam, as its shortcut there does. The game must be
in Steam first. Steam starts first when it does not run.

#### Memory cards

**Memory cards** opens the folder with KytyPS5-Native's saves in the file manager. That is
`~/.local/share/KytyPS5-Native/data/_SaveData`, with a folder for each game by its ID, such as `PPSA01325`.

#### Quit a game

**Exit KytyPS5** ends the emulator at once, with no question. A game that is running ends without saving.

#### Record a game

**F8** and **F9** record the game that runs to a video, with its sound. **F10** stops the recording and saves the
video. The keys work on the KDE desktop, also while the app is closed. Every emulator manager has the same keys.
[Recording and screenshots](recording.md) says what each key does, where the video goes and how to choose other
keys.

**Recording** under the installed version names the keys. It shows on the KDE desktop only.

Recording takes no video memory, so KytyPS5-Native keeps all of it. It takes processor time and some memory
instead, see [Recording](#recording).

#### Take a screenshot

**F11** saves a picture of the game that runs in your **Pictures** folder. It works with or without a recording.
**Screenshot** under the installed version names the key. [Recording and screenshots](recording.md#take-a-screenshot)
has the details.

#### The controller and other windows

The controller keeps working in the game while another window has the focus. The run wrapper sets
`SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1` for the emulator. The keyboard still goes to the window that has the
focus. Click the game's window to give it the keyboard again.

### KytyPS5 settings

**KytyPS5 settings** opens KytyPS5-Native's own window. Set there what the app does not set. That is the
controller, the screen and a game's own settings.

Its settings also apply to a game started with **Start game**, **Start in Steam** or from Steam. That is the
screen too:

- With full screen off, the game opens in a window at the resolution set there.
- With full screen on, the game fills the screen.
- Until these settings are first saved, a game starts full screen.

The game also gets the other settings of that window, such as the username, the present mode and the shader
cache. Only the general settings count here, not a game's own settings.

### The GPU helper

The GPU helper is a part of KytyPS5-Native named `kyty-lodhw`. It runs as a system service, from every start of the
board. For a game, it writes PS5 values to the GPU's registers and puts the old ones back afterward. The emulator
runs without it.

The helper is an option. Click **GPU helper Install** to install it. The app asks first and then asks for your
password. It runs the emulator's own `install-helper.sh`. Click **GPU helper Uninstall** to stop and remove the
service again.

Installing the helper changes how the board runs. To check that it is gone, run `systemctl status kyty-lodhw`.

### View logs

The **View logs** tab shows what the app said and did, newest last. A box above it switches to what KytyPS5-Native
printed while a game ran. **Clear logs** empties the log that is shown.

Every line of the emulator log starts with its time and a level: INFO, WARNING or ERROR. A line KytyPS5-Native
prints is an ERROR when it starts with error or tells of a crash. It is a WARNING when it starts with warning or
tells of something that failed.

KytyPS5-Native reports an error in a block that starts with `--- Error ---`. That line, the error and the source line
after it, such as `in .../runtimeLinker.cpp:815`, are all ERROR.

The emulator log also has lines of its own around each game. Before the game starts it gives:

- the KytyPS5-Native build
- the board by its name, with its BIOS
- the processor, its threads and the kernel
- the game, with its title ID and version
- each controller, or a warning that none is connected
- the session, such as Wayland on KDE
- each connected display with its name and preferred mode
- the desktop's mode, such as 1920x1080 at 120 Hz
- the size the game gets
- the memory and swap left
- whether the GPU helper runs

KytyPS5-Native's own settings set the game's size, unless the start line gives one. The log then gives
`screen_resolution` and `fullscreen_enabled` from its `Kyty.ini`.

After the game it gives:

- the exit code and the signal that ended it, such as SIGPIPE, as an error for a crash
- how long the game ran
- the memory and swap left
- the system log's out-of-memory kills, GPU hangs, resets and faults, and core dumps while the game ran

A game can be killed together with the wrapper that logs it. The next start then says so first, with what the system
log has from that start on.

## New KytyPS5-Native releases

Each version of the app was tried with one KytyPS5-Native release, the one **Install** puts in. When the window
opens, the app asks GitHub for the newest release. When that one is newer, the KytyPS5-Native line's tooltip and the
log say so, with a link. **Install** does not install it. A newer release comes with a newer version of the app,
from the [portal](../portal.md). The version manager can download it now.

### The version manager

Click the version pill, such as **2026-12-02**, for a menu of the builds installed. Choose one to put it in use.
**Manage versions…** opens the version manager:

- On the left, the builds installed, with **Use**, **Delete** and **Add**.
- On the right, the builds on GitHub, the releases and the nightly builds, with **Refresh** and **Download**.

The build the app was tried with is marked **Tested**. Every other build is not tried on the board, and the window
says so before it downloads one. A download is checked against the SHA-256 GitHub publishes. **Add** takes your own
KytyPS5-Native archive, a `.tar.gz` as the releases come. The app does not check it.

The pill shows a release's date. A nightly build shows **nightly**, and your own build shows **custom**. Its tooltip
gives the full name.

## How it works

The Steam shortcuts start `ps5-kytyps5-run`, which starts KytyPS5-Native:

```bash
ps5-kytyps5-run --game /path/to/game                # a game, as KytyPS5-Native's settings say (the Steam shortcuts)
ps5-kytyps5-run --fullscreen --game /path/to/game   # a game, full screen
ps5-kytyps5-run --launcher                          # KytyPS5-Native's own window
```

With `--game` alone, the wrapper reads the `[GlobalConfiguration]` part of `~/.config/Kyty/Kyty.ini`. It adds
`--screen-width` and `--screen-height` from `screen_resolution`, such as `1280x720`. It adds `--fullscreen` unless
`fullscreen_enabled` is `false`. A size or `--fullscreen` on the line stands.

It also adds the other settings KytyPS5-Native's own window passes to a game, from the same part:

| Setting | Option |
|---|---|
| `user_name`, `user_id` | `--user-name`, `--user-id` |
| `controller_speaker_volume`, `controller_vibration_intensity` | `--controller-volume`, `--controller-vibration` |
| `controller_keyboard_player` | `--keyboard-player` |
| `present_mode`, `flush_draws`, `vblank_frequency` | `--present-mode`, `--flush-draws`, `--vblank-frequency` |
| `trophy_duration_seconds`, `console_language` | `--trophy-duration`, `--console-language` |
| `shader_log_direction`, `shader_log_folder` | `--shader-log-direction`, `--shader-log-folder` |
| `command_buffer_dump_folder` | `--command-buffer-dump-folder` |
| `printf_direction`, `printf_output_file` | `--printf-direction`, `--printf-output-file` |
| `shader_cache_enabled=true` | `--shader-cache` |

An empty setting, or an option already on the line, is left out. The emulator log names the options it added, not
their values.

**Start game** runs `ps5-kytyps5-run --game <folder>` in a session of its own, with `systemd-run --user --scope`.
The game gets nothing as its input, as a game Steam starts.

KytyPS5-Native keeps its saves in the folder it is started from. The run wrapper always starts it from
`~/.local/share/KytyPS5-Native/data`. A game started from Steam or from the app keeps its saves there. **Uninstall**
never takes them.

A game started inside KytyPS5-Native's own window keeps its saves in the emulator's own folder,
`~/.local/share/ps5-kytyps5/emulator/current`. These saves are not the ones a game from Steam reads.
**Uninstall** takes that folder with the emulator.

### Controllers

When Steam starts a game, it tells the game's controller library (SDL) to ignore the controllers Steam handles
itself. It gives the game Steam's virtual controller in their place. While a real controller is connected, the run
wrapper undoes that. KytyPS5-Native then reads the real controller and leaves Steam's virtual one (USB ID
`28DE:11FF`) out. Without a real controller, the wrapper leaves Steam's choice as it is.

### A game that is gone

A game may be no longer there, because it was deleted or is on a drive that is not in. Its shortcut then does not
start KytyPS5-Native. A window says which game is missing and what to do.

### Steam's overlay on the desktop

On the Wayland desktop, the run wrapper has the emulator open its window through XWayland
(`SDL_VIDEO_DRIVER=x11`). That goes for every game, started from Steam or with **Start game**. Steam on the desktop
only sees windows that go through X11. A recording reads the game's picture from that window too.

### Recording

KytyPS5-Native uses almost all the board's video memory. So the recording must not take any. The keys run
`ps5-record`, which gives them to `ps5-kytyps5-record` when KytyPS5-Native has the game. The command finds the
game after `--game` in the emulator's command line, and its window by the class `kyty_emulator`.
[Recording and screenshots](recording.md#how-it-works) has the details, with the figures measured with
KytyPS5-Native.

## What goes where

| What | Where |
|---|---|
| The app | `~/.local/share/ps5-kytyps5/app` |
| KytyPS5-Native | `~/.local/share/ps5-kytyps5/emulator` |
| Your games | `~/Games/PS5`, and `Games/PS5` on a removable drive |
| KytyPS5-Native's saves | `~/.local/share/KytyPS5-Native/data`, the emulator's own folder |
| KytyPS5-Native's settings | `~/.config/Kyty`, the emulator's own folder |
| The app's log | `~/.local/share/ps5-kytyps5/ps5-kytyps5.log` |
| What KytyPS5-Native printed while a game ran | `~/.local/share/ps5-kytyps5/emulator.log` |
| Your recordings | Your **Videos** folder, usually `~/Videos` |
| Your screenshots | Your **Pictures** folder, usually `~/Pictures` |
| What `ffmpeg` said during the last recording | `~/.local/share/ps5-kytyps5/recording.log` |
| The app's settings | `~/.config/ps5-kytyps5` |
| The Steam shortcuts | Steam's `shortcuts.vdf` and `grid` folder, per Steam user |
| The covers found on SteamGridDB | `~/.local/share/ps5-kytyps5/covers` |
| Launchers | `~/.local/bin/ps5-kytyps5`, `~/.local/bin/ps5-kytyps5-run`, `~/.local/bin/ps5-kytyps5-record` |
| The recording and screenshot keys' menu entries | `~/.local/share/applications/ps5-record-*.desktop`, shared by the emulator managers |
| The GPU helper, when you installed it | `/etc/systemd/system/kyty-lodhw.service` and the `kyty-lodhw` program |

## Install and remove

Install the app from the [portal](../portal.md), where it is under Gaming. Removing it takes out the app and the
KytyPS5-Native it installed. The emulator's own folders, with your saves, stay, and so do your games. The games in
Steam then no longer start. So take them out first. Uncheck them and press **Update Steam**.

Removing the app does not remove the GPU helper. Uninstall the helper in the app first.

```bash
./install.sh                         # install or update
./install.sh --no-desktop-shortcut   # app menu entry only, no icon on the Desktop
./install.sh --uninstall             # remove the app and the KytyPS5-Native it installed; keeps its settings and log
./install.sh --uninstall --purge     # also remove its settings, covers and log
```

## License

GPL-3.0-or-later, see [LICENSE](https://github.com/RobertoTorino/bazzite-console/blob/main/apps/kytyps5/LICENSE).
KytyPS5-Native is a separate program under its own license (GPL-2.0-only), downloaded from its own release.
