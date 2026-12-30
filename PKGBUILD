# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
# Private wlroots/SceneFX ABI: never provide or replace the system packages.
pkgname=mangowm-ctm
pkgver=0.19.23
pkgrel=1
pkgdesc='MangoWM with hardware CRTC saturation and a private graphics stack'
arch=(x86_64)
url='https://github.com/git-enjoyer/mangowm-ctm'
license=(GPL-3.0-or-later MIT)
depends=(
  bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango
  cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors
  libglvnd mesa lcms2 seatd libdisplay-info.so libliftoff systemd-libs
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
  private-runpath-mango.patch
  private-runpath-scenefx.patch
  mango-ctm
  scrub-unused-rpath.py
  standalone-MIT-LICENSE
)
sha256sums=(
  5824878b5fde4092656406ff9aa95057329ad4ab62b8e3b346e7afbe6137379f
  7f595ead422fa12c1aae2af65402d1cf78ac6a8726cfb5a511b208a788981e13
  9de70daf5bf9417eed67ec283571b3f0ace67e44f77ba9ae494bd4b9ed925a1a
  3ee1b6f700850069005cd3ce65d80e529dce7625799dc8be6cd1556ff2825a44
  fcdfd199e2fbce6bf2b36b29f52fb26daad298285a2c2d7af344fd28dbf58ec2
  01ddf53cc467aa8b68c80e6684f97b9172b354d960a67a8e32434ce9d200fac0
  8f625379e4e2bc1f54e725126c0d236bb2f8db058a228165a002f5e8be8a957c
  a15a53fa36a709fdc2a1b547bceac27ed26e5d154e9849fa96f9b2cd9b1b78d3
  1d1a09454de4f3e84ded5b8f1a6753348f47000f2710a5f6848321f7094942a7
  24a44e93c8e0d981184d9a50239bddfc042c51c2e6a39bcda86f5c46660c3c11
  c692f1734567e00ecb49dd6dd16ab5ad98c8ffdec2661d0c38b499ec0aecd411
  d10dbca37a380025236679976141f2ed1b18eec42617e459241c4220d1126868
)

prepare() {
  cd "$srcdir/wlroots-$_wlrver"
  patch -Np1 -i "$srcdir/wlroots-ctm.patch"
  patch -Np1 -i "$srcdir/wlroots-libinput-1.33.patch"

  cd "$srcdir/scenefx-$_scene"
  patch -Np1 -i "$srcdir/private-runpath-scenefx.patch"

  cd "$srcdir/mango-$pkgver"
  patch -Np1 -i "$srcdir/mango-saturation.patch"
  patch -Np1 -i "$srcdir/mango-tearing.patch"
  patch -Np1 -i "$srcdir/private-runpath-mango.patch"
}

build() {
  # Match the validated stack: debug, GLES2 auto (no usable Vulkan here),
  # color management enabled for SceneFX, Xwayland enabled for MangoWM.
  meson setup "$srcdir/build-wlr" "$srcdir/wlroots-$_wlrver" \
    --prefix=/usr --libdir=lib/mangowm-ctm -Dbuildtype=debug \
    -Dexamples=false -Dctm-tests=true -Dcolor-management=auto \
    -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-wlr" -j2

  PKG_CONFIG_PATH="$srcdir/build-wlr/meson-uninstalled" \
    meson setup "$srcdir/build-scene" "$srcdir/scenefx-$_scene" \
      --prefix=/usr --libdir=lib/mangowm-ctm -Dbuildtype=debug \
      -Dexamples=false -Dcolor-management=enabled \
      -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-scene" -j2

  PKG_CONFIG_PATH="$srcdir/build-scene/meson-uninstalled:$srcdir/build-wlr/meson-uninstalled" \
    meson setup "$srcdir/build-mango" "$srcdir/mango-$pkgver" \
      --prefix=/usr --libdir=lib/mangowm-ctm --sysconfdir=/etc \
      -Dbuildtype=debug -Dxwayland=enabled -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-mango" -j2
}

check() {
  meson test -C "$srcdir/build-wlr" --print-errorlogs
  "${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror \
    -I"$srcdir/mango-$pkgver/include" "$srcdir/mango-$pkgver/tests/saturation.c" \
    -lm -o "$srcdir/saturation-test"
  "$srcdir/saturation-test"
}

package() {
  local stage="$srcdir/private-install"
  meson install -C "$srcdir/build-wlr" --destdir "$stage" --no-rebuild
  meson install -C "$srcdir/build-scene" --destdir "$stage" --no-rebuild
  meson install -C "$srcdir/build-mango" --destdir "$stage" --no-rebuild

  # Do not ship the upstream /etc, headers, pkg-config, session, or systemd
  # files from that staging area: those belong to the installed MangoWM.
  local private="$stage/usr/lib/mangowm-ctm"
  install -Dm755 "$private/libwlroots-0.20.so" \
    "$pkgdir/usr/lib/mangowm-ctm/libwlroots-0.20.so"
  install -Dm755 "$private/libscenefx-0.5.so" \
    "$pkgdir/usr/lib/mangowm-ctm/libscenefx-0.5.so"
  install -Dm755 "$stage/usr/bin/mango" "$pkgdir/usr/lib/mangowm-ctm/mango"
  install -Dm755 "$srcdir/mango-ctm" "$pkgdir/usr/bin/mango-ctm"
  # Meson leaves the obsolete build-tree RPATH bytes in an unused .dynstr
  # slot after changing the live RUNPATH. Strip debug paths first, then
  # clear only that verified slot; makepkg's later strip pass is harmless.
  strip --strip-unneeded "$pkgdir/usr/lib/mangowm-ctm/mango"
  strip --strip-unneeded "$pkgdir/usr/lib/mangowm-ctm/libscenefx-0.5.so"
  python "$srcdir/scrub-unused-rpath.py" \
    "$pkgdir/usr/lib/mangowm-ctm/mango" "$srcdir" "$srcdir/old-rpath.dynstr"
  python "$srcdir/scrub-unused-rpath.py" \
    "$pkgdir/usr/lib/mangowm-ctm/libscenefx-0.5.so" \
    "$srcdir" "$srcdir/old-rpath.dynstr"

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
