<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<span class="page-icon">:material-record-rec:</span>

# Recording and screenshots

The emulator managers record the game that runs to a video, with its sound. They also save a screenshot of it.
Four keys do it on the KDE desktop, also while the app is closed. An open app window takes memory that the game
needs. Close it before you play.

The keys are the same for every manager:

- PS5 KytyPS5 Manager
- PS5 shadPS4 Manager
- PS5 RPCS3 Manager
- PS5 PCSX2 Manager
- PS5 PPSSPP Manager
- PS5 Vita3K Manager
- PS5 Xenia Manager

A key goes to the manager whose emulator runs the game. **Recording** and **Screenshot** under the installed version
in each manager name the keys. They show on the KDE desktop only.

## Record a game

| Key | What it does |
|---|---|
| **F8** | Starts a recording at 30 frames a second |
| **F9** | Starts a recording at 60 frames a second |
| **F10** | Stops the recording and saves the video |

A desktop notification says that the recording started, and where the video was saved.

The video goes to your **Videos** folder. Its name is the game's title, the date and the time, such as
`ASTRO's PLAYROOM 01-12-2026 01.41.07.mkv`. Each recording gets a file of its own.

Keep these things in mind:

- The video shows the game's window, at the window's size. So it is 1280x720 for a game in that window.
- The mouse pointer is never in the video.
- The sound is everything the board plays, so another program's sound is in the video too.
- The recording stops by itself when the game ends.
- A recording at 60 frames a second takes about twice the processor time.
- A game started before the recording came to its manager cannot be recorded. End it and start it again.
- The keys then belong to the recording on the whole desktop. Another program no longer gets them.
- When memory runs out, the system ends the recording before the game. A notification says that the recording was
  cut off. The video up to that moment is kept.

Start the game from Steam or with **Start game** in its manager. The managers read the game from the emulator's
command line. A game that the emulator opened from its own window is not on it. The keys then say that no game is
running.

Recording takes no video memory, so the game keeps all of it. It takes processor time and some memory instead, see
[How it works](#how-it-works).

## Take a screenshot

**F11** saves a picture of the game that runs. It works with or without a recording. A desktop notification says
where the picture was saved.

The picture goes to your **Pictures** folder as a PNG file. Its name is the game's title, the date and the time,
such as `ASTRO's PLAYROOM 01-12-2026 01.41.07.png`.

Keep these things in mind:

- The picture shows the game's window, at the window's size.
- The mouse pointer is never in the picture.
- The key then belongs to the screenshot on the whole desktop. Another program no longer gets F11.
- The desktop's own screenshot program takes much more memory. On the BC-250 it started beside TEKKEN 8 during a
  recording. The board ran out of memory 39 seconds later, and the system ended the recording.

## Other keys

To choose other keys, open KDE's **System Settings**, then **Keyboard**, then **Shortcuts**. Look for
**Bazzite Console Suite**. An update of a manager keeps your keys.

The keys stay while one of the managers is installed. They go with the last one you remove. The keys do not work in
Game Mode or on another desktop than KDE. The commands in [How it works](#how-it-works) work there too.

## The controller and other windows

The controller keeps working in the game while another window has the focus. Each manager's run wrapper sets
`SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1` for the emulator. The keyboard still goes to the window that has the
focus. Click the game's window to give it the keyboard again.

## How it works

The keys run `ps5-record`. It asks each installed manager's command whether its emulator runs a game. The first
one with a game gets the key. For **F10** it asks which one records. When none of them has it, the first manager says
what is missing. Each manager's command also works on its own:

```bash
ps5-kytyps5-record start      # record the game that runs, at 30 frames a second (F8)
ps5-kytyps5-record start 60   # the same at 60 frames a second (F9)
ps5-kytyps5-record stop       # stop and save the video (F10)
ps5-kytyps5-record screenshot # save a picture of the game that runs (F11)
```

| Manager | Its command | The game in the emulator's command line | The window's X11 class |
|---|---|---|---|
| KytyPS5 Manager | `ps5-kytyps5-record` | after `--game` | `kyty_emulator` |
| shadPS4 Manager | `ps5-shadps4-manager-record` | after `-g` | `shadps4` |
| RPCS3 Manager | `ps5-rpcs3-manager-record` | the `EBOOT.BIN` at the end | `RPCS3` |
| PCSX2 Manager | `ps5-pcsx2-manager-record` | after `--` | `pcsx2.AppImage` |
| PPSSPP Manager | `ps5-ppsspp-manager-record` | the game at the end | `PPSSPPSDL` |
| Vita3K Manager | `ps5-vita3k-manager-record` | after `-r` | `Vita3K` |
| Xenia Manager | `ps5-xenia-manager-record` | the game at the end | `Xenia.AppImage` |

The title comes from the game itself, as the manager shows it under **Your games**. Without one, it is the name of
the game's file or folder.

KytyPS5-Native uses almost all the board's video memory. So the recording must not take any. The command starts
`ffmpeg` in this way:

- It reads the picture from the game's X11 window (`x11grab`), which it finds by its ID with `xwininfo`.
- It encodes the video on the processor (`libx264`, preset `ultrafast`), with four threads.
- It encodes at quality 18 (`-crf 18`). A lower number gives a sharper and larger video.
- It writes the colors as BT.709 and labels the video with that, so a player shows the game's colors.
- It takes the sound from the default sound output's monitor, through `pactl`.
- It writes a Matroska file (`.mkv`), which stays playable when the recording is cut off.

A grab of the whole Wayland screen is black. So on the Wayland desktop, each run wrapper has the emulator open its
window through XWayland. That goes for every game, started from Steam or with **Start game**. Xenia opens its window
through X11 by itself.

On the BC-250 with ASTRO's PLAYROOM in KytyPS5-Native, the video memory in use stayed the same during a recording.
The game kept 60 frames a second. The figures for `ffmpeg` were these:

| Game window | Frames a second | Memory | Processor |
|---|---|---|---|
| 1280x720 | 30 | about 90 MB | about a third of one core |
| 1280x720 | 60 | about 127 MB | about 0.56 core |
| 1920x1080 | 30 | about 175 MB | about two thirds of one core |
| 1920x1080 | 60 | about 181 MB | about 1.2 cores |

These figures were measured at quality 23. At that quality, a video of TEKKEN 8 in a 1280x720 window took about
104 MB a minute at 30 frames a second, and about 169 MB at 60. Quality 18 gives larger files.

The recording runs by itself, with a small shell beside `ffmpeg`. The shell stops `ffmpeg` when the game ends. When
memory runs out, the system ends `ffmpeg` before the game. What `ffmpeg` said during the last recording is in
`recording.log` beside the manager's log. The manager's log has a line for each start and stop.

A video that was cut off so has no length in it. A video editor then warns that the file has no valid duration.
The shell copies such a video into a new file with `ffmpeg`, without encoding it again. The copy has its length and
takes the video's place. On the BC-250 that took 0.3 seconds for a video of 70 MB.

A screenshot is one frame that `ffmpeg` reads from the same window, saved as a PNG file. On the BC-250 it took
under a second and about 80 MB of memory for that moment.

Without `pactl` or a default sound output, the video has no sound. The notification says so.

Each manager's installer gives the keys to KDE. It writes four hidden menu entries, one for each command, and
registers each with KDE's shortcut service. A key that another shortcut already has is left alone, and the
installer says so. Before, PS5 KytyPS5 Manager had the keys for itself. Its own entries are taken out.

## What goes where

| What | Where |
|---|---|
| Your recordings | Your **Videos** folder, usually `~/Videos` |
| Your screenshots | Your **Pictures** folder, usually `~/Pictures` |
| What `ffmpeg` said during the last recording | `recording.log` beside the manager's log |
| The command the keys run | `~/.local/bin/ps5-record` |
| The keys' menu entries | `~/.local/share/applications/ps5-record-*.desktop` |
| The managers that record | `~/.local/share/bazzite-console-suite/recorders`, a file for each |
