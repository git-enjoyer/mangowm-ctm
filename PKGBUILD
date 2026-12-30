# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
# Private wlroots/SceneFX ABI: never provide or replace the system packages.
pkgname=mangowm-ctm
pkgver=0.19.23
pkgrel=2
pkgdesc='MangoWM with hardware CRTC saturation and a private graphics stack'
arch=(x86_64)
url='https://github.com/git-enjoyer/mangowm-ctm'
license=(GPL-3.0-or-later MIT)
depends=(
  bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango
  cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors
  libglvnd mesa lcms2 seatd libdisplay-info.so libliftoff.so systemd-libs
  cairo glib2 xorg-xwayland
)
makedepends=(meson ninja pkgconf gcc wayland-protocols python binutils)
options=('!lto' '!debug')

_wlr=4748d7d6088bf598e8f0858f128b9d2c99f3f6e0
_wlrver=0.20.3
_scene=37ccd723bef49e6891156ffafce8f549f01446cc
source=(
  "wlroots-${_wlr}.tar.gz::https://gitlab.freedesktop.org/wlroots/wlroots/-/archive/${_wlr}/wlroots-${_wlr}.tar.gz"
  "scenefx-${_scene}.tar.gz::https://github.com/wlrfx/scenefx/archive/${_scene}.tar.gz"
  "mango-${pkgver}.tar.gz::https://github.com/mangowm/mango/archive/refs/tags/${pkgver}.tar.gz"
  wlroots-ctm.patch
  wlroots-libinput-1.33.patch
  mango-saturation.patch
  mango-tearing.patch
  mango-reliability.patch
  private-runpath-mango.patch
  private-runpath-scenefx.patch
  mango-ctm
  scrub-unused-rpath.py
  check-reliability.py
  standalone-MIT-LICENSE
)
sha256sums=(
  5824878b5fde4092656406ff9aa95057329ad4ab62b8e3b346e7afbe6137379f
  7f595ead422fa12c1aae2af65402d1cf78ac6a8726cfb5a511b208a788981e13
  9de70daf5bf9417eed67ec283571b3f0ace67e44f77ba9ae494bd4b9ed925a1a
  92810aee855c443b825a86dcc39abbb77c1bceb4fdc8f9ec46dc4de8cfca4c79
  fcdfd199e2fbce6bf2b36b29f52fb26daad298285a2c2d7af344fd28dbf58ec2
  01ddf53cc467aa8b68c80e6684f97b9172b354d960a67a8e32434ce9d200fac0
  8f625379e4e2bc1f54e725126c0d236bb2f8db058a228165a002f5e8be8a957c
  a1fb7ad887f868db2ff74533b60d61d6093013a4178bb3496c9728d2637de7a6
  a15a53fa36a709fdc2a1b547bceac27ed26e5d154e9849fa96f9b2cd9b1b78d3
  160b88b1a12e8f1fc1b517c0fb92a881c195651779dd71b0b5bc5f6581ee9c61
  3fcb4f396927bf00d90a2e8db47ef93ae8ca846a77b52f972ce8dacd962fbff7
  a038ab4dd245466296749896a1cfce46b1c3134a923e2cece43f52767838a6a7
  a4910194628e5d276697411617fd361a03e420bf02070249dd5f68bd50b9a758
  d10dbca37a380025236679976141f2ed1b18eec42617e459241c4220d1126868
)

prepare() {
  cd "$srcdir/wlroots-$_wlrver"
  patch -Np1 --fuzz=0 -i "$srcdir/wlroots-ctm.patch"
  patch -Np1 --fuzz=0 -i "$srcdir/wlroots-libinput-1.33.patch"

  cd "$srcdir/scenefx-$_scene"
  patch -Np1 --fuzz=0 -i "$srcdir/private-runpath-scenefx.patch"

  cd "$srcdir/mango-$pkgver"
  patch -Np1 --fuzz=0 -i "$srcdir/mango-saturation.patch"
  patch -Np1 --fuzz=0 -i "$srcdir/mango-tearing.patch"
  patch -Np1 --fuzz=0 -i "$srcdir/mango-reliability.patch"
  patch -Np1 --fuzz=0 -i "$srcdir/private-runpath-mango.patch"
}

build() {
  # Use debugoptimized (-O2 -g, stripped by makepkg) while keeping assertions;
  # override with MANGOWM_CTM_BUILDTYPE=debug or MANGOWM_CTM_JOBS=<n> if needed.
  local buildtype="${MANGOWM_CTM_BUILDTYPE:-debugoptimized}"
  local jobs="${MANGOWM_CTM_JOBS:-2}"

  meson setup "$srcdir/build-wlr" "$srcdir/wlroots-$_wlrver" \
    --prefix=/usr --libdir=lib/mangowm-ctm -Dbuildtype="$buildtype" \
    -Dexamples=false -Dctm-tests=true -Dcolor-management=auto \
    -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-wlr" -j"$jobs"

  PKG_CONFIG_PATH="$srcdir/build-wlr/meson-uninstalled" \
    meson setup "$srcdir/build-scene" "$srcdir/scenefx-$_scene" \
      --prefix=/usr --libdir=lib/mangowm-ctm -Dbuildtype="$buildtype" \
      -Dexamples=false -Dcolor-management=enabled \
      -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-scene" -j"$jobs"

  PKG_CONFIG_PATH="$srcdir/build-scene/meson-uninstalled:$srcdir/build-wlr/meson-uninstalled" \
    meson setup "$srcdir/build-mango" "$srcdir/mango-$pkgver" \
      --prefix=/usr --libdir=lib/mangowm-ctm --sysconfdir=/etc \
      -Dbuildtype="$buildtype" -Dxwayland=enabled -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-mango" -j"$jobs"
}

check() {
  meson test -C "$srcdir/build-wlr" --print-errorlogs
  "${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror \
    -I"$srcdir/mango-$pkgver/include" "$srcdir/mango-$pkgver/tests/saturation.c" \
    -lm -o "$srcdir/saturation-test"
  "$srcdir/saturation-test"
  python "$srcdir/check-reliability.py" "$srcdir/mango-$pkgver"
}

package() {
  local stage="$srcdir/private-install"
  meson install -C "$srcdir/build-wlr" --destdir "$stage" --no-rebuild
  meson install -C "$srcdir/build-scene" --destdir "$stage" --no-rebuild
  meson install -C "$srcdir/build-mango" --destdir "$stage" --no-rebuild

  # Do not ship the upstream /etc, headers, pkg-config, session, or systemd
  # files from that staging area: those belong to the installed MangoWM.
  local private="$stage/usr/lib/mangowm-ctm"
  local out="$pkgdir/usr/lib/mangowm-ctm"
  install -Dm755 "$private/libwlroots-0.20.so" "$out/libwlroots-0.20.so"
  install -Dm755 "$private/libscenefx-0.5.so" "$out/libscenefx-0.5.so"
  install -Dm755 "$stage/usr/bin/mango" "$out/mango"
  install -Dm755 "$srcdir/mango-ctm" "$pkgdir/usr/bin/mango-ctm"

  # Meson leaves obsolete build-tree RPATH bytes in an unused .dynstr slot
  # after changing the live RUNPATH. Strip debug paths first, then scrub
  # only verified unreferenced .dynstr bytes.
  strip --strip-unneeded "$out/libwlroots-0.20.so" "$out/libscenefx-0.5.so" "$out/mango"
  python "$srcdir/scrub-unused-rpath.py" "$out/mango" "$srcdir"
  python "$srcdir/scrub-unused-rpath.py" "$out/libscenefx-0.5.so" "$srcdir"

  # Validate staged private stack ELF metadata and loader resolution (CTM-05).
  local dyn_wlr dyn_scene dyn_mango resolved actual_wlr actual_scene
  dyn_wlr=$(LC_ALL=C readelf -d "$out/libwlroots-0.20.so")
  dyn_scene=$(LC_ALL=C readelf -d "$out/libscenefx-0.5.so")
  dyn_mango=$(LC_ALL=C readelf -d "$out/mango")
  grep -Eq '\(SONAME\).*\[libwlroots-0\.20\.so\]' <<< "$dyn_wlr"
  ! grep -Eq '\((RPATH|RUNPATH)\)' <<< "$dyn_wlr"
  grep -Eq '\(SONAME\).*\[libscenefx-0\.5\.so\]' <<< "$dyn_scene"
  grep -Eq '\(RUNPATH\).*\[\$ORIGIN\]' <<< "$dyn_scene"
  grep -Eq '\(NEEDED\).*\[libwlroots-0\.20\.so\]' <<< "$dyn_scene"
  grep -Eq '\(RUNPATH\).*\[\$ORIGIN\]' <<< "$dyn_mango"
  grep -Eq '\(NEEDED\).*\[libwlroots-0\.20\.so\]' <<< "$dyn_mango"
  grep -Eq '\(NEEDED\).*\[libscenefx-0\.5\.so\]' <<< "$dyn_mango"
  python - "$srcdir" "$out/libwlroots-0.20.so" "$out/libscenefx-0.5.so" "$out/mango" <<'PYEOF'
import os, pathlib, sys
needle = os.fsencode(sys.argv[1])
for p in sys.argv[2:]:
    if needle in pathlib.Path(p).read_bytes():
        raise SystemExit(f"stale build directory reference in {p}")
PYEOF
  resolved=$(env -u LD_LIBRARY_PATH -u LD_PRELOAD LC_ALL=C /lib64/ld-linux-x86-64.so.2 --list "$out/mango")
  ! grep -Fq '=> not found' <<< "$resolved"
  actual_wlr=$(awk '$1 == "libwlroots-0.20.so" && $2 == "=>" {print $3}' <<< "$resolved")
  actual_scene=$(awk '$1 == "libscenefx-0.5.so" && $2 == "=>" {print $3}' <<< "$resolved")
  [[ $actual_wlr == "$out/libwlroots-0.20.so" && $actual_scene == "$out/libscenefx-0.5.so" ]]

  install -Dm644 "$srcdir/wlroots-$_wlrver/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/wlroots-LICENSE"
  install -Dm644 "$srcdir/scenefx-$_scene/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/scenefx-LICENSE"
  install -Dm644 "$srcdir/mango-$pkgver/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/mango-LICENSE"
  install -Dm644 "$srcdir/standalone-MIT-LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/standalone-MIT-LICENSE"
  install -Dm644 "$srcdir/mango-$pkgver/docs/configuration/monitors.md" \
    "$pkgdir/usr/share/doc/$pkgname/monitors.md"
}
