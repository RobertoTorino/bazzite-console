<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# Analysis: PS5 Linux

Every analysis for bazzite-console, so nothing is scattered. It is outside every repository. Work that is done
or settled is left out.

**How to read it (owner, 21-11-2026).** What other projects report is a lead with its own conditions, not a proven
fact. "Not worth it", "parked" and "does not work" are those projects' results, or a look-up's reading of them. None
of it was tested by us, except where it says "measured on our board". A topic is closed for us only after our own
test on our boards. Work that is not suite work becomes a derived project.

Everything from other projects was read on 18-11 and 21-11-2026 from their pages with the GitHub tools. Nothing was
installed or run for it.

---

## Open for the owner

1. **`ps5-hwcon-gui`, `ps5-linux-tools` and `ps5-report` (action list, rows 8 to 10).** The comparisons are below.
   Which of the differences to build.

## Kernel interfaces a userspace app can use

"Upstream" means `ps5-linux/ps5-linux-patches` `linux.patch` at `c8fe83a` [code]. "Deck" means ps5-bazzite-deck's
patches [code]. Our image was at upstream `1496086` (kernel 7.3.1) on 21-11, so rows from #81 and #86 were not in it.

| File or parameter | What it does | Since | Read or write |
|---|---|---|---|
| hwmon `ps5_fan`: `temp1_input`…`temp5_input`, `temp*_label`, `temp*_fault` | MainSoC, Local1–3, and Local4 (the ICC's sensor 18, only when it answers) | Fan driver #25 (04-07); hwmon form #60 (28-10, 7.2.3) | Read |
| hwmon `ps5_fan`: `pwm1` | Fan duty 0–255. There is no `fan1_input`: no RPM. | #60 | Read; write only in manual mode (else EBUSY) |
| hwmon `ps5_fan`: `pwm1_enable` | 0 full speed, 1 manual, 2 kernel curve. Returns EBUSY for manual during the 90 °C emergency. | #60 | Read and write (root) |
| hwmon `ps5_fan`: `pwm1_enable` = 3 | The firmware's own control on Sony's table | Deck only | Read and write |
| hwmon `ps5_fan`: `pwm1_auto_point1..8_temp`, `_pwm`, `pwm1_auto_point1_temp_hyst` | The curve: millidegrees and 0–255; hyst is the stop temperature. Each write is validated: points rise, at most 90 °C, last point 255. | #60 | Read and write (0644) |
| hwmon `ps5_fan`: `curve_reset` | Write `1` to restore the board's default curve | #60 | Write only |
| `fan.restore_table` | Puts the firmware fan table back at suspend and shutdown | #78 (10-11) | Read (0444); set in `cmdline.txt` |
| `/sys/module/ps5_fan/parameters/target`, `curve` | Firmware control target (40 up to Sony's, 0 = Sony's) and start on the curve | Deck only | Read (0444); set in `cmdline.txt` |
| `/sys/bus/platform/devices/ps5-fan/target_temp` | Target temperature of the firmware control | Older kernels only | Read and write where present |
| `/dev/icc`, ioctl `_IOW('I', 1, u8)` | Fan servo pattern: 0 off, 1 on, 3 max | Current patch | Write (root) |
| `/dev/mp1`, ioctls `_IO('M', 1)` and `_IO('M', 2)` | CPU boost enter and exit | Current patch | Write (root) |
| `/sys/devices/system/cpu/cpufreq/boost`, `policy*/` | CPU boost, governor, clock limits | rmux kernel and deck only. Upstream has no cpufreq driver. | Read and write |
| `/sys/class/devfreq/ps5-gpufreq/`: `governor`, `available_governors`, `available_frequencies`, `cur_freq`, `target_freq`, `min_freq`, `max_freq`, `trans_stat` | GPU clock governor, 500–2230 MHz. `cur_freq` is the requested clock. | Current upstream patch | Read; write for governor, min and max (root) |
| `ps5_gpufreq.temp_limit` | Hottest SoC temperature before the GPU clock drops, 50–95, default 85 | Same driver | Read and write live (0644) |
| `<gpu pci device>/gpu_busy_percent`; hwmon `amdgpu` `temp1_*`, `freq1_*` | GPU load, temperature and clock | #78; off with `amdgpu.ps5_sensors=0` | Read |
| `<gpu pci device>/mem_info_vram_total`, `mem_info_vram_used`, `devcoredump/data` | VRAM; GPU crash dump | Stock amdgpu | Read |
| `/sys/class/leds/ps5:<preset>:indicator/brightness` | Light bar: write 1 to select a preset. `zoneb_*` drive the power-button LED. | #21 (28-06) | Write (root) |
| `/sys/class/misc/ps5_buzzer/beep`, `stop` | Beep: 1 short, 2 error, 3 long, 0 silent | #12 (30-05) | Write only |
| CEC adapter `ps5-cec`; `ps5_cec.one_touch_play` | Standard kernel CEC adapter; TV on at boot | #53 (24-10) | CEC API; `cmdline.txt` |
| `ps5_rtc.enable`, `ps5_rtc.write` | RTC driver, and whether setting the time is saved | #81 (14-11) | Read (0444); set in `cmdline.txt` |
| `hdmi.frl_4k120`, `frl_yuv420`, `frl_recovery`, `frl_drop_ms`, `allm`, `allm_avi`, `hdcp_mode` | FRL, 4:2:0, recovery, ALLM, HDCP mode | #63/#67 | Read and write live (0644) |
| `hdmi.frl_failed` | `Y` after FRL failed; write `N` to try again | #67 | Read and write live |
| `hdmi.extended_modes`, `extended_tmds`, `vrr` | Extra modes; FreeSync VRR on FLAVA3 (default 0) | `vrr`: #81 | Read (0444); set in `cmdline.txt` |
| `hdmi.frl_rate`, `frl_rate_max`, `allm_sink`, `allm_valid`, `allm_active`, `recovery_status` | Link status | #67 | Read only |
| `hdmi.verde_infoframes`, `verde_hdcp`, `verde_hotplug_guard`, `verde_hide_hdr` | VERDE switches, default off | #81, #86 | Read and write live (0644) |
| `hdmi.verde_deep_colour`, `verde_frl`, `verde_vrr`, `verde_allm`, `verde_vrr_msa` | VERDE switches, default off | #81, #86 | Read (0444); set in `cmdline.txt` |
| `amdgpu.force_1080p`, `gpu_recovery`, `ps5_sensors`, `ps5_cu_unlock`, `disable_cu` | 1080p only; recovery policy; sensors; CU unlock and mask | Current patch | Read; set in `cmdline.txt` |
| `amdgpu.ps5_viola_fw`, `amdgpu.ps5_smu`, `mp1.ps5_bapm_set` | Pro: firmware choice, SMU sensors, BAPM set | Current patch | Read (0444); set in `cmdline.txt` |
| `usbc_dp.*` | Front USB-C DisplayPort; `learn` and `learned` for a display's vendor | #72 (06-11) | Mostly 0444; `learn` live |
| `btusb.ps5_iw620_le`, `btusb.ps5_iw620_linkkey` | IW620 Bluetooth behavior | #75 (09-11) | Read (0444); set in `cmdline.txt` |
| `/sys/kernel/debug/dri/0/state`; `/sys/class/drm/card*-*/status`, `modes`, `edid` | Active mode and `vrr_enabled`; connectors | Stock | Read (debugfs: root) |
| zram, zswap, swappiness; `ttm.pages_limit` | Memory settings; GTT limit | Stock | Live or `cmdline.txt` |
| `cmdline.txt`, `vram.txt` on the FAT `boot` partition | Kernel options and VRAM size in hex, read by the loader | Loader | Read and write as files |

Deck-only additions an app must not assume: `pwm1_enable=3`, `ps5_fan.target`, `ps5_fan.curve`, `hdmi.rgb_range`,
test switches, `wake_beep`, `sleep_led`. Our image has the upstream fan driver, modes 0 to 2 only.

Reports from others, one board each, none on our hardware and kernel:

- `/dev/icc` fan patterns had no effect on a Slim (CFI-2015, kernel 7.1.3), ps5-linux-tools #7.
- `/dev/mp1` boost fails with EBUSY on a Pro (tools #8, patches #47). Deck v2.16.2 claims it works on its kernel
  once the GPU driver is up.
- RTC: "registry format not recognised" on one board with GPU `1002:13FC` (patches #80).

## 1. ps5-hwcon-gui against PS5 Fan Controller

Read in [NotHavocc/ps5-hwcon-gui](https://github.com/NotHavocc/ps5-hwcon-gui) v2.0.0 (`ps5hwcon/backend.py`,
`telemetry.py`, `common.py`), GPL-3.0, a PyQt6 window that runs as root. Ours: `apps/fan/fan_controller/guard.py`,
`main_window.py`, `privileged.py`.

**How theirs works, per feature [code]**

- **Fan curve:** reads and writes `pwm1_auto_point1..8_temp`, `_pwm` and `pwm1_auto_point1_temp_hyst`, hyst first.
  A write that returns EINVAL is retried after the others. `curve_reset` = 1 for the default.
- **Fan mode:** writes `pwm1_enable` 0, 2 or 3, never mode 1 or `pwm1`. Mode 3 fails on the upstream driver.
- **Target:** `target_temp` on older kernels. On a curve kernel a target becomes a curve: offsets −12, −8, −5, −2,
  0, +2, +4, +6 °C at 10, 15, 22, 32, 45, 60, 80, 100 %, with stop 5 °C below the first point.
- **Presets:** Quiet (the kernel default 50/60/65/70/75/80/85/87 °C), Balanced (stop 45; 50→15 % … 85→100 %),
  Cool (stop 40; 45→15 % … 80→100 %), Full Speed.
- **Thermal guard:** polls every 3 s on the hottest `k10temp`, threshold 80–100 °C (default 95), releases 10 °C
  lower. Engages with `pwm1_enable` = 0. It runs inside the app.
- **Overheat alarm:** `ps5_buzzer/beep` = 2, then 0.
- **Outside the fan:** CPU and GPU governors and clock locks, CPU boost, the GPU thermal limit, CU unlock with
  "Apply Now" (reloads amdgpu), `vram.txt` and `ttm.pages_limit`, zram, zswap, swap file, swappiness, LEDs, HDMI
  link status and boot options, warm reboot through kexec.
- **Dashboard:** samples every 2 s, keeps 10 minutes, exports CSV.
- **Restore on Startup:** fan, governors, clocks, boost and LED, once per boot by `boot_id`.

**What theirs does that ours does not**

1. Editing the fan curve, with presets and a reset to the default.
2. Choosing the fan mode by hand.
3. A target temperature, as a file on old kernels or as a generated curve.
4. Restoring the fan setting at every start.
5. A beep on overheat.
6. A 10-minute history with charts and CSV export.
7. All sensors listed, including NVMe and Local4.
8. Everything outside the fan.

**What ours does that theirs does not:** the guard is a system service that works with no window open. It watches
the hottest of SoC, CPU and GPU. It has three limits, including a clean shutdown. Only a small helper runs as root.

**Points for the owner's decision**

- Items 1 to 3 touch only `ps5_fan` files, last until the next start, and have the kernel's 90 °C emergency above
  them [code]. They change how the board runs.
- Item 8 is mostly Quickfix or Boot Command Line territory, not the fan app.

Other fan designs to compare: [siddharthsaini/ps5-linux-fan-manager](https://github.com/siddharthsaini/ps5-linux-fan-manager)
(a userspace loop on one target), fragtion's `ps5-fan` (a target as a shifted curve) and abrocoma's `quiet-fan.sh`
(55/60/65/70/75/80/85/88 °C → 5/16/31/48/67/120/190/255).

## 2. ps5-linux/ps5-linux-tools

[ps5-linux/ps5-linux-tools](https://github.com/ps5-linux/ps5-linux-tools), no license file [code]:

- `ps5_control --fan on|off|max` sends the `/dev/icc` servo ioctl with 1, 0 or 3. `--boost on|off` sends the
  `/dev/mp1` ioctls. It reads nothing back.
- `ps5fan.service` and `ps5boost.service` are oneshot units that run it at start and stop.

What this means for the fan app:

- The boost needs no sysfs file. Python can send it with `fcntl.ioctl`, as deck's `ps5-perf` does with 0x4d01 and
  0x4d02 [code].
- The `/dev/icc` pattern and the hwmon curve are two controls of the same fan. `ps5fan.service` next to the hwmon
  curve is worth a warning line in Board Test 57.

## 3. ps5-report against Board Test

`ps5-report` is ps5-bazzite-deck's [`tools/ps5-report.sh`](https://github.com/VivaLaVent/ps5-bazzite-deck/blob/main/tools/ps5-report.sh).
Checked against `apps/board/test-board.sh` and `board_test/catalog.py`. Each item is "not found in our script":

1. A one-line summary to paste into a report.
2. The display's name from the EDID, the full mode list per connector, and the EDID itself.
3. The active mode with `vrr_enabled` from `/sys/kernel/debug/dri/0/state`.
4. Cold start or warm reboot.
5. Bluetooth: the adapter address, `btmgmt` settings and a count of command timeouts.
6. Wi-Fi: rfkill state, the radio switch and power saving.
7. What the loader handed over in `/run/ps5`.
8. Every USB device with its recent errors. Test 59 covers storage only.
9. Pro checks: Viola firmware loaded, SMU up, `mp1fw_sendmsg` lines. Theirs finds the model by the GPU's PCI ID
   (`1002:13da`, `13dc`), ours by DMI.
10. "Changed on this board": the kernel taint value, modules from outside the image, kernel options beyond the
    image's own, and changed driver files in `/etc`.
11. The `/dev/icc` services named as a second fan control.

Not portable as they are: the bootc section, `ps5-perf`, `ps5-directmesh`, the `ps5-bt-*` units and the deck-only
HDMI switches.

## Code paths to check

- **lm-sensors (patches #76, one reporter).** On Ubuntu with kernel 7.2.3, `lm-sensors.service` (`sensors -s`, then
  `sensors`) powered the PS5 off about 20 s into every boot. Reading `temp*_input` by hand did not.
  - Test 22 in `apps/board/test-board.sh` still runs plain `sensors` when it is installed.
  - Quickfix still offers `lm_sensors` (`apps/quickfix/quickfix/state.py`). Fedora enables its unit by preset, and
    that runs `sensors -s` at boot.
  - The suggestion given: until it is tried on a PS5, have test 22 skip `sensors`, and have Quickfix leave
    `lm_sensors` out.
- **Bluetooth import loop.** The image has the `ps5-bt-sync` importer: at each boot it merges the PS5 system's
  pairings into Linux's, and a differing key is replaced by the PS5 system's. `apps/bluetooth/ps5_bluetooth/boot.py`
  removes and re-pairs a listed device that refuses its pairing twice. For a controller paired in both systems this
  may loop. Inferred from the code, not tested. A try needs a DualSense paired in both systems.
- **Turing Screen polling.** The `ps5_fan` temperatures and duty are firmware (ICC) requests. Turing Screen reads
  them every second, for hours. Issue #76 and panel-de-control's caching (one read at a time, duty cached 10 s)
  point at ICC reads as a place to be careful.

## The owner's image

Seen on 18-11 and 21-11, for when it is next touched:

- It still bakes the old nexus-console copy with an "Install PS5 apps" icon, which `SETUP.md` says not to use.
- `customizations.md` names the Bluetooth app by its old folder and service name.
- `ps5-cec-tv` owns the power button, which may clash with PS5 CEC Manager.
- VCN works, with HEVC encode on I-frames only (P-frames give corrupt chroma). No playback test is recorded yet.
- A lead for `docs/gpu-clock-after-wake.md`: deck issue #76 reports 150 W in standby (one reporter).

## Leads from other projects

- **ps5-bazzite-deck v3.0** (19-11): Linux 7.3.5, DirectMesh as the default Vulkan driver, VERDE HDR and 4K120 on
  by default (`hdmi.verde_infoframes=1 hdmi.verde_deep_colour=1 hdmi.verde_frl=1`), and Pro CPU boost on by
  default.
- **fitamix/ps5-bazzite-toolbox** `monitor-web.py`: reads the top programs by VRAM from `/proc/<pid>/fdinfo` and
  zram's used memory from `mm_stat`, which ours does not.
- **honkhonk-mi/ps5-quiet**: a GPU minimum-clock nudge against hot idle.
- **fs0ciety404/ps5-linux-tuning**: possible Quickfix ideas, not read.
