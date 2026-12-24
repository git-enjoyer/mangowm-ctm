<!-- SPDX-License-Identifier: MIT -->
<!-- SPDX-FileCopyrightText: 2026 git-enjoyer -->
# MangoCTM

MangoCTM is an independent Arch Linux package for [MangoWM](https://github.com/mangowm/mango) that adds per-monitor hardware digital vibrance / vibrancy through DRM/KMS CRTC saturation. It builds a private, ABI-matched [wlroots](https://gitlab.freedesktop.org/wlroots/wlroots) and [SceneFX](https://github.com/wlrfx/scenefx) stack; it does not replace the system compositor, libraries or default configuration. This project is not endorsed by those upstream projects.

MangoCTM is a temporary, independent solution for users who need hardware display saturation while equivalent upstream functionality is unavailable. The project is intended to become redundant once suitable native support is available.

## How it works

`monitor_rule` accepts `saturation:0.0`–`2.0` (1.0 is neutral). MangoWM computes a Rec.709 luminance-based 3×3 saturation matrix; the patched wlroots DRM backend sends it to the atomic KMS CRTC **CTM** property. Neutral removes the CTM blob. This is display hardware color processing, not a per-frame pixel shader. Gamma LUTs remain available for Night Light. A display needs an atomic DRM backend and a CRTC with CTM support; unsupported/non-DRM outputs do not gain saturation. The launcher checks that both private libraries resolve from the package directory before running MangoWM.

Starting with **0.19.20-1**, scene commits stage CTM changes on MangoWM's per-frame copy of the output state. If building a frame fails, the CTM change does not leak into the monitor's pending state. Pending CTM changes can still trigger a commit without scene damage, and a frame carrying a CTM change disables tearing.

## Tested scope and performance

The **0.19.9-1 package** was tested on a system with Intel HD Graphics 4000 (Ivy Bridge, i915), internal 1366×768 60 Hz display, Arch Linux, MangoWM 0.19.9, wlroots 0.20.2 and SceneFX 0.5. Physical readback and visual checks covered grayscale, neutral and 1.5 saturation, Noctalia Night Light, VT returns, a brief monitor toggle and normal exit. The installed 0.19.9-1 package has also been used daily. These are specific observations, not a compatibility guarantee.

The **0.19.18-1 package** passed offline checks on Arch Linux x86_64 with libinput 1.33.1: `makepkg --verifysource` passed all 12 SHA-256 checks, `makepkg --check` passed the wlroots `ctm-blobs` and `ctm-state` tests and the MangoWM saturation test, and the extracted package resolved both private libraries through `$ORIGIN`. An installed-package smoke test on the same Intel hardware covered saturation transitions, private Noctalia Night Light, VT returns and normal exit, with expected visual results and DRM property readbacks. Both private libraries were confirmed loaded. The log recorded two early atomic `EBUSY` failures, pause-time CRTC-disable errors during VT returns, and an input-processing lag warning; the display recovered and the subsequent readbacks matched expectations.

A separate rebuild of **0.19.18-1** against libdisplay-info 0.4.0 passed source verification and the package checks; its installed private-library check passed and a MangoCTM login succeeded on the same hardware. Saturation and Night Light were not separately verified in that login. This is not a runtime test of the later 0.19.19-1 package.

The **0.19.19-1 package** updates MangoWM to the upstream 0.19.19 release used by Arch's `mangowm` package. Offline checks on Arch Linux x86_64 with libinput 1.33.1 and libdisplay-info 0.4.0 passed: `makepkg --verifysource` passed all 12 SHA-256 checks, `makepkg --check` built the private stack, passed the wlroots `ctm-blobs` and `ctm-state` tests and the MangoWM saturation test, and the extracted package resolved both private libraries through `$ORIGIN`. No graphical runtime test of 0.19.19-1 was performed.

The **0.19.20-1 package** passed offline checks on Arch Linux x86_64 with libinput 1.33.1 and libdisplay-info 0.4.0. All 12 SHA-256 checks passed, the three MangoWM patches applied with zero fuzz, and `makepkg --check` built the private stack and passed the wlroots `ctm-blobs` and `ctm-state` tests and the MangoWM saturation test. The extracted package resolved both private libraries through `$ORIGIN` and exported `wlr_output_state_set_ctm` from private wlroots. No graphical runtime test of 0.19.20-1 was performed.

An **earlier MangoWM 0.19.0 checkpoint**, not a packaged release, was measured with three 40-second `pidstat` samples per setting during the same 640×360/24 fps software-decoded `mpv --vo=wlshm` workload: compositor CPU mean **6.34%** at 1.0 vs **6.20%** at 1.5 (percentage of one CPU); RSS ranges **81,300–81,396 KiB** vs **80,856–81,076 KiB**. The difference is within observed variation. GPU use and packaged-release performance were not measured; no zero-overhead or speedup claim is made.

## Before you install: backup and rollback

MangoCTM installs only its own files under `/usr/bin/mango-ctm` and `/usr/lib/mangowm-ctm/`, plus documentation and licenses; it does not replace the stock MangoWM, wlroots or SceneFX packages or edit your configuration. Before trying it:

1. Back up your existing MangoWM configuration. If it is `~/.config/mango/config.conf`:

   ```sh
   cp -- ~/.config/mango/config.conf ~/.config/mango/config.conf.before-mangowm-ctm
   ```

   Adjust the path if your configuration lives elsewhere.

2. Keep the stock Mango session selectable in your display manager or greeter. If you added a session entry or changed a greeter setting for MangoCTM, back up that file too.

3. Record your working package set and keep any earlier package archive you may need for rollback:

   ```sh
   pacman -Q | grep -E '^(mangowm|scenefx|wlroots)' > ~/mangowm-packages.before-mangowm-ctm.txt
   ```

   Package names may differ if you use VCS packages. Keep the built `mangowm-ctm-*.pkg.tar.zst` archive if you may need to reinstall it later.

4. Make sure you can recover if a test session is unusable: switch to another text VT (often `Ctrl+Alt+F2`) or reboot, then select the stock Mango session.

## Beginner install on Arch Linux

These instructions are for Arch Linux x86_64. MangoCTM is built from source with `makepkg`; no prebuilt package is published here. Run the build as your normal user, not as root.

1. Fully update Arch Linux and install the dependencies explicitly. Do **not** pass `-s` to `makepkg`; this guide installs dependencies with `pacman` instead of letting `makepkg` install them automatically.

   ```sh
   sudo pacman -Syu --needed base-devel git \
     bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango \
     cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors \
     libglvnd mesa lcms2 seatd libdisplay-info libliftoff systemd-libs \
     cairo glib2 xorg-xwayland \
     meson ninja pkgconf gcc wayland-protocols python binutils
   ```

2. Clone this repository (or download it and open a terminal in its directory):

   ```sh
   git clone https://github.com/git-enjoyer/mangowm-ctm.git
   cd mangowm-ctm
   ```

3. Download and verify the pinned sources, then build the private stack and package while forcing the CTM and saturation regression tests:

   ```sh
   makepkg --verifysource
   makepkg --check
   ```

   Upstream sources are pinned in `PKGBUILD` and checked by SHA-256; hashes do not constitute upstream signature verification. The build downloads source archives; none are checked into this repository.

4. Inspect the archive, then install it and verify that the private libraries resolve from the package directory:

   ```sh
   pacman -Qlp ./mangowm-ctm-0.19.20-1-x86_64.pkg.tar.zst
   # Installing changes the local package database.
   sudo pacman -U ./mangowm-ctm-0.19.20-1-x86_64.pkg.tar.zst
   mango-ctm --check-private-libs
   ```

5. Copy your configuration to a separate file for testing and add a rule using your monitor's actual output name:

   ```sh
   cp -- ~/.config/mango/config.conf ~/.config/mango/config-ctm.conf
   ```

   ```ini
   monitor_rule=name:^LVDS-1$,scale:1,saturation:1.5
   ```

   Check it offline with `mango-ctm -c ~/.config/mango/config-ctm.conf -p`, then, from a suitable graphical session/VT, launch `mango-ctm -c ~/.config/mango/config-ctm.conf`. Remove obsolete options such as `drag_tile_small` if the config check reports them as unknown. Do not launch a second compositor on the active seat. Other MangoWM options and `mmsg` remain provided by the normal MangoWM installation.

Noctalia can run as usual alongside MangoCTM; its Night Light gamma LUT was observed working at the same time as the vivid CTM. Noctalia Greeter can select a separate MangoCTM session entry, but this repository does **not** install or configure a greeter, a desktop entry, Noctalia settings or a daily config. The earlier greeter preselection was configured locally but its login path was not exercised in the documented deployment test.

## Remove or roll back

To remove the package, first exit its MangoCTM session normally and make sure no session selector or greeter still points to `mango-ctm`, then run:

```sh
sudo pacman -R mangowm-ctm
```

Package removal does not reset display hardware state or edit your configuration. Restore your backed-up configuration if needed and select the stock Mango session to return to your previous setup; reboot if the display remains in an unexpected state.

## Limitations

The historical intermittent DRM atomic `EBUSY` failure is unresolved; the failed request's CTM membership was not traced. Pause-time CRTC-disable diagnostics also occurred with unpatched MangoWM. An active Noctalia Night Light gamma LUT can persist after normal exit; this was reproduced with stock MangoWM and must not be mistaken for a neutral hardware state.

**Source-reviewed risks, carried over from 0.19.9-1 and not demonstrated runtime failures:** CTM restoration cannot be guaranteed if DRM master access is lost or shutdown cleanup fails. An unrelated atomic commit failure can be misclassified as a CTM rejection, disabling saturation until configuration reload or output recreation. Output-management configuration testing does not stage and fully validate the CTM state later applied. Separate unreleased hardening work addresses these paths but is not included in the 0.19.18-1, 0.19.19-1 or 0.19.20-1 packages.

Support for other GPUs, outputs, kernels or rolling-release dependency versions has not been established. If the private ABI or system dependencies change, rebuild and recheck the complete stack.

The package records the `libdisplay-info` shared-library ABI detected at build time. An incompatible upgrade may therefore be blocked by pacman until MangoCTM is rebuilt against the new library; rebuild the complete private stack in a fully updated build environment and check it before installing. This does not track every system-library ABI. Do not work around a missing library by symlinking different SONAME versions or by forcing a partial system upgrade.

## Source, tests and licenses

Pinned sources: MangoWM `0.19.20` (upstream release tag archive, commit `a1b6ffad602decd05ee7b7766db748575df64c5c`), wlroots `4748d7d6088bf598e8f0858f128b9d2c99f3f6e0` (0.20.3), SceneFX `37ccd723bef49e6891156ffafce8f549f01446cc` (0.5). `wlroots-libinput-1.33.patch` backports upstream wlroots `34faf7a8f48513729856b505324b9dcefc5247c9` for libinput 1.33 compatibility. The packaging patches add CTM and saturation behavior; regression tests for CTM state/blob lifecycle and saturation are added by those patches and run by `PKGBUILD`'s `check()`. `scrub-unused-rpath.py` operates only on staged, stripped build output.

**ELF helper assumptions:** Meson installs `$ORIGIN` as the live RUNPATH but can leave an unused build-directory string in `.dynstr`. The scrub helper requires exactly one live `$ORIGIN` RUNPATH, checks that the old path is confined to the expected unused string slot, clears only those bytes after stripping, and aborts on an unexpected layout or a remaining source path. It does not add a global loader path or run against installed binaries. An isolated Meson 1.12.1 probe showed that setting both `build_rpath` and `install_rpath` to `$ORIGIN` still leaves the unused build path; this was **not** a full graphics-stack build or a validation of a replacement, so the helper is retained.

MangoWM is GPL-3.0-or-later; wlroots and SceneFX are MIT-licensed. Their upstream license texts are preserved in `licenses/` and installed under `/usr/share/licenses/mangowm-ctm/`. Upstream archives retain their original file-level copyright notices. See [LICENSING.md](LICENSING.md) for the licenses applying to original repository files and patches; this does not relicense upstream code. Implementation and documentation were AI-assisted; hardware operation, observations and acceptance testing were led by a human.
