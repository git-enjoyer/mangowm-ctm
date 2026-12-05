# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
# Private wlroots/SceneFX ABI: never provide or replace the system packages.
pkgname=mangowm-ctm
pkgver=0.19.9
pkgrel=2
pkgdesc='MangoWM with hardware CRTC saturation and a private graphics stack'
arch=(x86_64)
url='https://github.com/git-enjoyer/mangowm-ctm'
license=(GPL-3.0-or-later MIT)
depends=(
  bash gawk grep glibc wayland libinput libdrm pixman libxkbcommon pcre2 pango
  cjson libxcb xcb-util-wm xcb-util-renderutil xcb-util-errors
  libglvnd mesa lcms2 seatd libdisplay-info libliftoff systemd-libs
  cairo glib2 xorg-xwayland
)
makedepends=(meson ninja pkgconf gcc wayland-protocols python binutils)
options=('!lto' '!debug')

_wlr=d783533489e1f75d6886c2ab5c5960090ef268f8
_scene=37ccd723bef49e6891156ffafce8f549f01446cc
_mango=7489df105e834e80b5a58d3bb90b86ac39d0236d
source=(
  "wlroots-${_wlr}.tar.gz::https://gitlab.freedesktop.org/wlroots/wlroots/-/archive/${_wlr}/wlroots-${_wlr}.tar.gz"
  "scenefx-${_scene}.tar.gz::https://github.com/wlrfx/scenefx/archive/${_scene}.tar.gz"
  "mango-${_mango}.tar.gz::https://github.com/mangowm/mango/archive/${_mango}.tar.gz"
  wlroots-ctm.patch
  wlroots-maintenance.patch
  mango-saturation.patch
  mango-tearing.patch
  mango-maintenance.patch
  mango-maintenance-stage.patch
  private-runpath-mango.patch
  private-runpath-scenefx.patch
  mango-ctm
  scrub-unused-rpath.py
  standalone-MIT-LICENSE
)
sha256sums=(
  d4d7c5f4ff5729d5eff33859b58ab7ced812aca54367b75ecbdaf9aae448fff6
  7f595ead422fa12c1aae2af65402d1cf78ac6a8726cfb5a511b208a788981e13
  1aea54c5ee5c72ea2ba0dc056bf2f21dbe23df049b53495de98ffb8038216487
  3ee1b6f700850069005cd3ce65d80e529dce7625799dc8be6cd1556ff2825a44
  ba48e04947f92e1e8ee29860252d2dbb7a07d1786e7be68d2a34cf753768f9b3
  232c3c3a53014ca4ae47d57171f52ce4da1690989bc90adcafb8a055336be890
  e3e1506c9158a7bd83491925db7addf6e0c523fe9ac771a68563062a31b3a523
  e5fa9189fad49c92034d612726af5e10d5ee109947f10469533714bd7d0fafcf
  98a3da0bbc5aed8ce78700ac39df5f1b522206e7910a99444d409ff21e5b1e47
  605cfa7cd3c2914215cf93ca5be2d76279c40342458f36f0b184baff49240b74
  1d1a09454de4f3e84ded5b8f1a6753348f47000f2710a5f6848321f7094942a7
  24a44e93c8e0d981184d9a50239bddfc042c51c2e6a39bcda86f5c46660c3c11
  c692f1734567e00ecb49dd6dd16ab5ad98c8ffdec2661d0c38b499ec0aecd411
  d10dbca37a380025236679976141f2ed1b18eec42617e459241c4220d1126868
)

prepare() {
  cd "$srcdir/wlroots-$_wlr"
  patch -Np1 -i "$srcdir/wlroots-ctm.patch"
  patch -Np1 -i "$srcdir/wlroots-maintenance.patch"

  cd "$srcdir/scenefx-$_scene"
  patch -Np1 -i "$srcdir/private-runpath-scenefx.patch"

  cd "$srcdir/mango-$_mango"
  patch -Np1 -i "$srcdir/mango-saturation.patch"
  patch -Np1 -i "$srcdir/mango-tearing.patch"
  patch -Np1 -i "$srcdir/mango-maintenance.patch"
  patch -Np1 -i "$srcdir/mango-maintenance-stage.patch"
  patch -Np1 -i "$srcdir/private-runpath-mango.patch"
}

build() {
  # Match the validated stack: debug, GLES2 auto (no usable Vulkan here),
  # color management enabled for SceneFX, Xwayland enabled for MangoWM.
  meson setup "$srcdir/build-wlr" "$srcdir/wlroots-$_wlr" \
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
    meson setup "$srcdir/build-mango" "$srcdir/mango-$_mango" \
      --prefix=/usr --libdir=lib/mangowm-ctm --sysconfdir=/etc \
      -Dbuildtype=debug -Dxwayland=enabled -Dwrap_mode=nodownload -Db_lto=false
  ninja -C "$srcdir/build-mango" -j2
}

check() {
  meson test -C "$srcdir/build-wlr" --print-errorlogs
  "${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Werror \
    -I"$srcdir/mango-$_mango/include" "$srcdir/mango-$_mango/tests/saturation.c" \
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

  install -Dm644 "$srcdir/wlroots-$_wlr/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/wlroots-LICENSE"
  install -Dm644 "$srcdir/scenefx-$_scene/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/scenefx-LICENSE"
  install -Dm644 "$srcdir/mango-$_mango/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/mango-LICENSE"
  install -Dm644 "$srcdir/standalone-MIT-LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/standalone-MIT-LICENSE"
  install -Dm644 "$srcdir/mango-$_mango/docs/configuration/monitors.md" \
    "$pkgdir/usr/share/doc/$pkgname/monitors.md"
}
