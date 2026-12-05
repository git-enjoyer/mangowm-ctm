<!-- SPDX-License-Identifier: MIT -->
<!-- SPDX-FileCopyrightText: 2026 git-enjoyer -->
# MangoCTM

MangoCTM is an independent Arch Linux package for [MangoWM](https://github.com/mangowm/mango) with per-monitor hardware saturation. It builds a private, ABI-matched [wlroots](https://gitlab.freedesktop.org/wlroots/wlroots) and [SceneFX](https://github.com/wlrfx/scenefx) stack; it does not replace the system compositor, libraries or default configuration. This project is not endorsed by those upstream projects.

MangoCTM is a temporary, independent solution for users who need hardware display saturation while equivalent upstream functionality is unavailable. The project is intended to become redundant once suitable native support is available.

## How it works

`monitor_rule` accepts `saturation:0.0`–`2.0` (1.0 is neutral). MangoWM computes a Rec.709 luminance-based 3×3 saturation matrix; the patched wlroots DRM backend sends it to the atomic KMS CRTC **CTM** property. Neutral removes the CTM blob. This is display hardware color processing, not a per-frame pixel shader. Gamma LUTs remain available for Night Light. A display needs an atomic DRM backend and a CRTC with CTM support; unsupported/non-DRM outputs do not gain saturation. The launcher checks that both private libraries resolve from the package directory before running MangoWM.

## Tested scope and performance

The **0.19.9-1 package** was tested on an Intel HD Graphics 4000 (Ivy Bridge, i915), internal 1366×768 60 Hz display, Arch Linux, MangoWM 0.19.9, wlroots 0.20.2 and SceneFX 0.5. Physical readback and visual checks covered grayscale, neutral and 1.5 saturation, Noctalia Night Light, VT returns, a brief monitor toggle and normal exit. The installed 0.19.9-1 package has also been used daily. These are specific observations, not a compatibility guarantee.

An **earlier MangoWM 0.19.0 checkpoint**, not the packaged 0.19.9-1 release, was measured with three 40-second `pidstat` samples per setting during the same 640×360/24 fps software-decoded `mpv --vo=wlshm` workload: compositor CPU mean **6.34%** at 1.0 vs **6.20%** at 1.5 (percentage of one CPU); RSS ranges **81,300–81,396 KiB** vs **80,856–81,076 KiB**. The difference is within observed variation. GPU use and 0.19.9-1 performance were not measured; no zero-overhead or speedup claim is made.

## Prerequisites

- Arch Linux x86_64. The package is `x86_64` only.
- `base-devel` and `git`. Run `makepkg` as a normal user; it refuses to run as root.
- An atomic DRM driver and a CRTC exposing the KMS `CTM` property. Intel HD Graphics 4000 (i915) is the only tested configuration; other GPUs, outputs and kernels are unverified.
- An existing MangoWM configuration to copy.
- `sudo` access for `pacman -U`.

Install the tools first if they are missing:

```sh
sudo pacman -S --needed base-devel git
```

**Other distributions:** only Arch Linux x86_64 has been tested. The commands below use `pacman`, `makepkg` and the Arch package layout. Other distributions are not supported by these instructions: they require their own dependency names, packaging, private-library paths and launcher/session integration. Do not copy the Arch commands to another distribution.

## Install on Arch Linux

Clone the validated release tag, not a moving branch:

```sh
git clone --branch v0.19.9-1 --depth 1 https://github.com/git-enjoyer/mangowm-ctm.git
cd mangowm-ctm
```

Install the dependencies declared in `PKGBUILD`; all are from the official repositories:

```sh
sudo pacman -S --needed \
  bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango \
  cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors \
  libglvnd mesa lcms2 seatd libdisplay-info libliftoff systemd-libs \
  cairo glib2 xorg-xwayland \
  meson ninja pkgconf gcc wayland-protocols python binutils
```

Build and test. Use `makepkg` **without `-s`**, since the dependencies are installed above:

```sh
makepkg --verifysource
makepkg --check
```

`--check` performs the full build, runs the packaged CTM and saturation regression tests, and writes the package. Upstream sources are pinned to immutable commits in `PKGBUILD` and checked by SHA-256; hashes do not constitute upstream signature verification. The build downloads source archives; none are checked into this repository.

Inspect the archive, then install it. Installing changes the local package database:

```sh
pacman -Qlp ./mangowm-ctm-0.19.9-1-x86_64.pkg.tar.zst
sudo pacman -U ./mangowm-ctm-0.19.9-1-x86_64.pkg.tar.zst
mango-ctm --check-private-libs
```

`mango-ctm --check-private-libs` confirms that the private wlroots and SceneFX libraries resolve from `/usr/lib/mangowm-ctm`, not from the system libraries.

## Configure saturation

Use a separate MangoWM configuration. Do not add saturation to the stock configuration that normal MangoWM uses.

### Find the monitor name

Run this inside a Wayland session:

```sh
wlr-randr
```

The output name is the first field (`LVDS-1`, `eDP-1`, `DP-1`, ...). `mmsg get all-monitors` also reports the name when MangoWM's IPC tool is installed. If `wlr-randr` is missing, install it with `sudo pacman -S --needed wlr-randr`.

### Copy the existing configuration

```sh
mkdir -p ~/.config/mango
cp ~/.config/mango/config.conf ~/.config/mango/config-ctm.conf
```

Adjust the source filename if your configuration is `config.toml`. Keep the original file untouched for normal MangoWM sessions.

### Add saturation to the existing monitor rule

Append `,saturation:<value>` to the `monitor_rule` that already matches the display. Keep the existing options on the same line:

```ini
# Before
monitor_rule=name:^eDP-1$,scale:1.25,hdr:0,icc:/home/you/.config/color/display.icc

# After
monitor_rule=name:^eDP-1$,scale:1.25,hdr:0,icc:/home/you/.config/color/display.icc,saturation:1.5
```

Do not add a second saturation-only rule. A matching rule supplies defaults for scale, transform, VRR, HDR, ICC and related fields, so a second rule can discard the settings from the first. Keep `^` and `$` for an exact monitor-name match. If you have no rule for the display yet, add one:

```ini
monitor_rule=name:^eDP-1$,scale:1,saturation:1.5
```

### Saturation values

| Value | Result |
| :--- | :--- |
| `0.0` | Grayscale |
| `0.5` | 50% saturation |
| `1.0` | Neutral (default; CTM removed) |
| `1.25` | 125% saturation |
| `1.5` | 150% saturation; the documented test value |
| `2.0` | 200% saturation (maximum) |

Values must be numeric and within `0.0`–`2.0`; other values are rejected as configuration errors. Unsupported or non-DRM outputs remain neutral.

### Validate offline

```sh
mango-ctm -c "$HOME/.config/mango/config-ctm.conf" -p
```

Exit status `0` means the file parsed successfully. This check does not start a compositor and does not prove that the GPU or CRTC supports CTM.

## Launch and reload

Exit any compositor on the seat first, switch to an unused text VT (for example `Ctrl+Alt+F3`), log in as your user, and run:

```sh
mango-ctm -c "$HOME/.config/mango/config-ctm.conf"
```

Add `-d` for debug logging:

```sh
mango-ctm -c "$HOME/.config/mango/config-ctm.conf" -d
```

Do not launch a second compositor on the active seat. Exit with your configured quit binding, or run `mmsg dispatch quit` from a terminal inside the session.

Configuration changes reload automatically because `auto_reload_config` defaults to `1`. To reload explicitly, run this from a terminal inside the MangoCTM session:

```sh
mmsg dispatch reload_config
```

Other MangoWM options and `mmsg` remain provided by the normal MangoWM installation.

Noctalia can run as usual alongside MangoCTM; its Night Light gamma LUT was observed working at the same time as the vivid CTM.

## Optional Wayland session entry

Stock MangoWM and `/usr/share/wayland-sessions/mango.desktop` stay unchanged. To add a separate selector entry for MangoCTM:

```sh
sudo mkdir -p /usr/local/share/wayland-sessions
sudo tee /usr/local/share/wayland-sessions/mango-ctm.desktop >/dev/null <<'EOF'
[Desktop Entry]
Name=MangoCTM
Comment=MangoWM with private CTM graphics stack
Exec=/usr/bin/mango-ctm -c /home/YOUR_USER/.config/mango/config-ctm.conf
DesktopNames=mango;wlroots
Icon=mango
Type=Application
EOF
sudo chmod 0644 /usr/local/share/wayland-sessions/mango-ctm.desktop
```

Replace `YOUR_USER` with the account that owns the configuration. Session selectors that scan `/usr/local/share/wayland-sessions` list the entry; Noctalia Greeter listed it in the deployment test. The earlier greeter preselection was configured locally, but logging in through it was not exercised in the documented deployment test. This repository does **not** install or configure a greeter, a desktop entry, Noctalia settings or a daily config.

## Removal and rollback

Exit the MangoCTM session normally and make sure no session selector still points to `mango-ctm`. Remove the optional session entry first, then the package:

```sh
sudo rm -f /usr/local/share/wayland-sessions/mango-ctm.desktop
sudo pacman -R mangowm-ctm
```

Your separate configuration is not removed automatically:

```sh
rm -f ~/.config/mango/config-ctm.conf
```

Any stock MangoWM installation, configuration and session entry remain untouched; if present, selecting the stock Mango session is the rollback. If you kept the built package, reinstall it from the clone directory with:

```sh
sudo pacman -U ./mangowm-ctm-0.19.9-1-x86_64.pkg.tar.zst
```

Package removal does not reset display hardware state or edit your configuration. An active Noctalia Night Light gamma LUT can persist after normal exit; see Limitations.

## Limitations

The historical intermittent DRM atomic `EBUSY` failure is unresolved; the failed request's CTM membership was not traced. Pause-time CRTC-disable diagnostics also occurred with unpatched MangoWM. An active Noctalia Night Light gamma LUT can persist after normal exit; this was reproduced with stock MangoWM and must not be mistaken for a neutral hardware state.

**Source-reviewed 0.19.9-1 risks, not demonstrated runtime failures:** CTM restoration cannot be guaranteed if DRM master access is lost or shutdown cleanup fails. An unrelated atomic commit failure can be misclassified as a CTM rejection, disabling saturation until configuration reload or output recreation. Output-management configuration testing does not stage and fully validate the CTM state later applied. The separate, unreleased **0.19.9-2 maintenance candidate** addresses these paths but has not received graphical acceptance testing; it is not part of the published 0.19.9-1 tag.

Support for other GPUs, outputs, kernels or rolling-release dependency versions has not been established. If the private ABI or system dependencies change, rebuild and recheck the complete stack.

## Source, tests and licenses

Pinned source commits: MangoWM `7489df105e834e80b5a58d3bb90b86ac39d0236d`, wlroots `d783533489e1f75d6886c2ab5c5960090ef268f8`, SceneFX `37ccd723bef49e6891156ffafce8f549f01446cc`. The packaging patches add CTM and saturation behavior; regression tests for CTM state/blob lifecycle and saturation are added by those patches and run by `PKGBUILD`'s `check()`. `scrub-unused-rpath.py` operates only on staged, stripped build output.

**ELF helper assumptions:** Meson installs `$ORIGIN` as the live RUNPATH but can leave an unused build-directory string in `.dynstr`. The scrub helper requires exactly one live `$ORIGIN` RUNPATH, checks that the old path is confined to the expected unused string slot, clears only those bytes after stripping, and aborts on an unexpected layout or a remaining source path. It does not add a global loader path or run against installed binaries. An isolated Meson 1.12.1 probe showed that setting both `build_rpath` and `install_rpath` to `$ORIGIN` still leaves the unused build path; this was **not** a full graphics-stack build or a validation of a replacement, so the helper is retained.

MangoWM is GPL-3.0-or-later; wlroots and SceneFX are MIT-licensed. Their upstream license texts are preserved in `licenses/` and installed under `/usr/share/licenses/mangowm-ctm/`. Upstream archives retain their original file-level copyright notices. See [LICENSING.md](LICENSING.md) for the licenses applying to original repository files and patches; this does not relicense upstream code. Implementation and documentation were AI-assisted; hardware operation, observations and acceptance testing were led by a human.
