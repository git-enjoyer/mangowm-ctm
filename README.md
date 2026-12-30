<!-- SPDX-License-Identifier: MIT -->
<!-- SPDX-FileCopyrightText: 2026 git-enjoyer -->
# MangoCTM

Per-monitor hardware **saturation / digital vibrance (vibrancy)** for [MangoWM](https://github.com/mangowm/mango) on Arch Linux (`x86_64`), using atomic DRM CRTC **CTM** and an isolated, ABI-matched [wlroots](https://gitlab.freedesktop.org/wlroots/wlroots) + [SceneFX](https://github.com/wlrfx/scenefx) stack.

> **Temporary independent solution:** Built for personal use while equivalent upstream CTM / vibrancy support is unavailable. It is an unofficial package and does **not** replace your system `mangowm`, `wlroots`, `scenefx`, or default configuration. It is not endorsed by those upstream projects and can be retired once they support saturation natively.

## Visual Preview

![MangoCTM saturation slider demo: 1.0 neutral vs 2.0 max](docs/demo-slider.gif)

<details>
<summary>Static 4-level comparison (<code>0.0</code> · <code>1.0</code> · <code>1.5</code> · <code>2.0</code>)</summary>

![MangoCTM 4-level comparison grid](docs/demo-grid.jpg)

</details>

*Simulated preview of the exact Rec.709 3×3 matrix (`s·I + (1−s)·Y`) applied by `mango-saturation.patch`. Real hardware CRTC CTM runs post-compositor during display scanout and cannot be captured by software screenshots.*

---

## How It Works

- `monitor_rule` adds `saturation:0.0`–`2.0` (`0.0` grayscale, `1.0` neutral/default, `1.5` vibrant, `2.0` max), parsed with a strict locale-independent ASCII decimal parser.
- MangoWM computes a Rec.709 luminance-based 3×3 matrix; the patched private wlroots DRM backend programs the atomic KMS CRTC **CTM** property (`1.0` clears the blob).
- **Hardware display processing**, not a per-frame pixel shader—so **Gamma LUTs remain free for Night Light** (e.g., Noctalia / `wlsunset`).
- Requires an atomic DRM backend and a CRTC exposing `CTM` (unsupported/non-DRM outputs stay neutral).
- Before launching MangoWM, `mango-ctm` verifies that both private libraries resolve from `/usr/lib/mangowm-ctm` with no missing system dependencies, then executes `/usr/lib/mangowm-ctm/mango` directly.
- Starting with **0.19.23-2**:
  - The **last matching complete `monitor_rule`** wins consistently at startup, hotplug, and reload (place broad rules before specific ones and repeat any settings you want to keep).
  - Scene and direct commits stage CTM on per-attempt state without mutating `m->pending`, disable tearing on frames carrying a CTM change, and use a bounded 2-frame retry budget before neutral fallback.
  - Output-management `TEST_ONLY` stages pending CTM before adaptive-sync probing without mutating monitor/layout state.
  - DRM shutdown cleanup normalizes libdrm error codes, retries transient `EBUSY`/`EINTR` up to 2 times while DRM master is held, and verifies neutral CRTC readback.
  - Builds use Meson `debugoptimized` (`-O2`, stripped by `makepkg`); pass `MANGOWM_CTM_JOBS=<n>` to adjust build parallelism (default `2`) or `MANGOWM_CTM_BUILDTYPE=debug` for baseline A/B comparisons.

---

## Build, Install & Backup

### 1. Build and install (Arch Linux `x86_64`)

Run `makepkg` as your normal user, not root. Fully update Arch Linux and install the dependencies explicitly with `pacman` (do not use `makepkg -s`):

```sh
sudo pacman -Syu --needed base-devel git \
  bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango \
  cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors \
  libglvnd mesa lcms2 seatd libdisplay-info libliftoff systemd-libs \
  cairo glib2 xorg-xwayland \
  meson ninja pkgconf gcc wayland-protocols python binutils

git clone https://github.com/git-enjoyer/mangowm-ctm.git
cd mangowm-ctm

makepkg --verifysource
makepkg --check             # runs wlroots ctm-blobs/ctm-state, MangoWM saturation, policy & ELF tests
pacman -Qlp ./mangowm-ctm-0.19.23-2-x86_64.pkg.tar.zst
sudo pacman -U ./mangowm-ctm-0.19.23-2-x86_64.pkg.tar.zst
mango-ctm --check-private-libs
```

Upstream sources are pinned in `PKGBUILD` and checked by SHA-256; hashes do not constitute upstream signature verification. Inspecting the archive and installing changes the local package database.

### 2. Configure and launch

Copy your configuration to a separate file for testing and add a rule using your monitor's actual output name (`wlr-randr`):

```sh
cp -- ~/.config/mango/config.conf ~/.config/mango/config-ctm.conf
```

```ini
monitor_rule=name:^LVDS-1$,scale:1,saturation:1.5
```

Validate offline, then launch from a VT/greeter (never launch a second compositor on an active seat):

```sh
mango-ctm -c ~/.config/mango/config-ctm.conf -p
mango-ctm -c ~/.config/mango/config-ctm.conf
```

Remove obsolete options such as `drag_tile_small` if the config check reports them as unknown. Other MangoWM options and `mmsg` remain provided by the normal MangoWM installation. Noctalia runs alongside MangoCTM; its Night Light gamma LUT works at the same time as CTM saturation. Noctalia Greeter can select a separate MangoCTM session entry, but this repository does **not** install or configure a greeter, desktop entry, Noctalia settings or daily config.

### 3. Backup, rollback & removal

MangoCTM installs only `/usr/bin/mango-ctm`, the private stack under `/usr/lib/mangowm-ctm/`, and its documentation and licenses; the stock MangoWM, wlroots and SceneFX packages are never overwritten. Before installing:

1. Back up your existing MangoWM configuration:
   ```sh
   cp -- ~/.config/mango/config.conf ~/.config/mango/config.conf.before-mangowm-ctm
   ```
2. Keep the stock Mango session selectable in your display manager or greeter. If you added a session entry or changed a greeter setting for MangoCTM, back up that file too.
3. Record your current packages:
   ```sh
   pacman -Q | grep -E '^(mangowm|scenefx|wlroots)' > ~/mangowm-packages.before-mangowm-ctm.txt
   ```
4. Make sure you can recover if a test session is unusable: switch to another text VT (often `Ctrl+Alt+F2`) or reboot, then select the stock Mango session.

Keep a known-good package snapshot and know how to roll back or remove:

```sh
mkdir -p ~/.local/share/mangowm-ctm-backups
cp -f ./mangowm-ctm-*.pkg.tar.zst ~/.local/share/mangowm-ctm-backups/

sudo pacman -U ~/.local/share/mangowm-ctm-backups/mangowm-ctm-<version>-x86_64.pkg.tar.zst

# Exit the MangoCTM session first and clear any greeter entry pointing to mango-ctm
sudo pacman -R mangowm-ctm
```

Package removal does not reset display hardware state or edit your configuration. Restore your backup if needed and select the stock Mango session to return to your previous setup; reboot if the display remains in an unexpected state.

---

## Tested Scope

| Package | Upstream Stack | Verified |
| --- | --- | --- |
| **0.19.23-2** | MangoWM `0.19.23`, wlroots `0.20.3`, SceneFX `0.5` | Offline Arch `x86_64` build (`libinput 1.33.1-1`, `libdisplay-info 0.4.0-1`, `libliftoff 0.5.0-1`), 14 SHA-256 checks, zero-fuzz patches, `makepkg -C --check`, staged ELF validation, and package manifest inspection. Physical Intel HD 4000 graphical acceptance pending. |
| **0.19.23-1** | MangoWM `0.19.23`, wlroots `0.20.3`, SceneFX `0.5` | Offline Arch `x86_64` build (`libinput 1.33.1`, `libdisplay-info 0.4.0`), 12 SHA-256 checks, zero-fuzz patches, `makepkg --check`, `$ORIGIN` private-lib check. No graphical runtime test. |
| **0.19.22-1** | MangoWM `0.19.22`, wlroots `0.20.3`, SceneFX `0.5` | Offline Arch `x86_64` build (`libinput 1.33.1`, `libdisplay-info 0.4.0`), 12 SHA-256 checks, zero-fuzz patches, `makepkg --check`, `$ORIGIN` private-lib check. No graphical runtime test. |
| **0.19.20-1** | MangoWM `0.19.20`, wlroots `0.20.3`, SceneFX `0.5` | Offline Arch `x86_64` build (`libinput 1.33.1`, `libdisplay-info 0.4.0`), 12 SHA-256 checks, zero-fuzz patches, `makepkg --check`, `$ORIGIN` private-lib check. No graphical runtime test. |
| **0.19.19-1** | MangoWM `0.19.19`, wlroots `0.20.3`, SceneFX `0.5` | Same offline build/checksum/`makepkg --check`/`$ORIGIN` verification. No graphical runtime test. |
| **0.19.18-1** | MangoWM `0.19.18`, wlroots `0.20.3`, SceneFX `0.5` | Offline checks + Intel HD 4000 (`i915`, 1366×768) smoke test covering saturation transitions, Noctalia Night Light, VT returns, DRM readbacks, and normal exit. A separate rebuild against `libdisplay-info 0.4.0` passed checks and login, without separate saturation/Night Light verification. |
| **0.19.9-1** | MangoWM `0.19.9`, wlroots `0.20.2`, SceneFX `0.5` | Daily-driven on Intel HD 4000 (`i915`) with physical DRM readbacks (`0.0` / `1.0` / `1.5`), Night Light, VT returns, and monitor toggle. |

An earlier `0.19.0` checkpoint (not packaged) measured 3×40 s `pidstat` samples per setting during the same 640×360/24 fps software-decoded `mpv --vo=wlshm` workload: mean compositor CPU **6.34%** (`1.0`) vs **6.20%** (`1.5`) of one CPU; RSS **81,300–81,396 KiB** vs **80,856–81,076 KiB** (within observed variation). GPU use and packaged-release performance were not measured; no zero-overhead or speedup claim is made.

---

## Limitations

- **Hardware/OS scope:** Tested only on Intel HD Graphics 4000 (`i915`) on Arch Linux `x86_64`. Other GPUs, outputs, kernels, distros and rolling-release dependency versions are untested.
- **Display caveats:** Pause-time CRTC-disable diagnostics occurred with unpatched MangoWM. An active Noctalia Night Light gamma LUT can persist after normal exit (also reproduced with stock MangoWM), so the display must not be assumed neutral.
- **CTM retry & fallback behavior (`0.19.23-2`):** If a combined commit fails while a plain commit without the CTM change succeeds, MangoCTM schedules up to two retry frames. On exhaustion, it attempts an explicit neutral reset for non-neutral requests; if only a plain commit succeeds, the hardware CTM state is logged as `UNKNOWN`. Reloading config or disabling/re-enabling the output resets the retry budget. A completely failed commit leaves the CTM request pending. Repeated transient errors can still exhaust the budget.
- **Output management & shutdown:** `TEST_ONLY` validates the requested pending CTM directly (before adaptive-sync probing), while apply may recover via fallback; a successful apply alone does not prove hardware saturation. Shutdown CTM restoration verifies neutral readback while DRM master is held, but cannot guarantee restoration after `SIGKILL`, crashes, or loss of DRM master.
- **Rolling ABI note:** The package records the `libdisplay-info` and `libliftoff` shared-library ABIs found at build time. Pacman may block an incompatible upgrade until MangoCTM is rebuilt against the new libraries; rebuild the full private stack in a fully updated environment and check it before installing. Other system-library ABIs are not tracked. Do not work around missing libraries by symlinking different SONAME versions or forcing a partial upgrade. Path checks in `mango-ctm` verify resolved locations and missing libs, but cannot guarantee ABI integrity after arbitrary manual binary replacement.

---

## Pinned Sources & Licensing

- **Sources:** MangoWM `0.19.23` (upstream release tag archive, commit `7386c59c0a14f4ac99d63163263d23076126632f`), wlroots `0.20.3` (`4748d7d6088bf598e8f0858f128b9d2c99f3f6e0`), SceneFX `0.5` (`37ccd723bef49e6891156ffafce8f549f01446cc`). `wlroots-libinput-1.33.patch` backports upstream wlroots `34faf7a8f48513729856b505324b9dcefc5247c9` for libinput 1.33 compatibility.
- **Tests:** `PKGBUILD`'s `check()` runs wlroots `ctm-blobs`/`ctm-state`, MangoWM `tests/saturation.c`, and `check-reliability.py` (monitor CTM policy state machine + live ELF64 `.dynstr` safety fixtures). `package()` verifies staged ELF `SONAME`, `RUNPATH`, `DT_NEEDED`, private-library resolution, and absence of `$srcdir` leaks across all three packaged binaries.
- **Private RUNPATH:** `scrub-unused-rpath.py` parses ELF64 `.dynamic`, `.dynsym`, `.gnu.version_d`, and `.gnu.version_r` references to prove Meson's leftover build-tree string slot in `.dynstr` is unreferenced, validates on a temporary copy, and replaces the staged binary atomically—keeping `$ORIGIN` as the sole live `RUNPATH` without adding a global loader path or touching installed binaries.
- **Licenses:** MangoWM is `GPL-3.0-or-later`; wlroots and SceneFX are `MIT`. Their upstream license texts are preserved in `licenses/` and installed under `/usr/share/licenses/mangowm-ctm/`. See [LICENSING.md](LICENSING.md) for the licenses applying to original MangoCTM files and patches; this does not relicense upstream code.
- **AI disclosure:** Implementation and documentation were AI-assisted; hardware operation, observations, and acceptance testing were led by a human.
