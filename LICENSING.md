<!-- SPDX-License-Identifier: MIT -->
<!-- SPDX-FileCopyrightText: 2026 git-enjoyer -->
# Repository licensing

**Original standalone** packaging and documentation are licensed under
[`MIT`](standalone-MIT-LICENSE): `PKGBUILD`, `mango-ctm`,
`scrub-unused-rpath.py`, `.gitignore`, `README.md` and this document.
Copyright (c) 2026 git-enjoyer for these original files. The full MIT text
is in `standalone-MIT-LICENSE`.

Modifications to upstream sources retain their respective licenses:

| Patch files | SPDX license identifier | Upstream project |
| --- | --- | --- |
| `mango-saturation.patch`, `mango-tearing.patch`, `private-runpath-mango.patch` | `GPL-3.0-or-later` | MangoWM |
| `wlroots-ctm.patch`, `wlroots-libinput-1.33.patch` | `MIT` | wlroots |
| `private-runpath-scenefx.patch` | `MIT` | SceneFX |

`wlroots-libinput-1.33.patch` reproduces upstream wlroots commit
`34faf7a8f48513729856b505324b9dcefc5247c9`, which is MIT-licensed.

Unreleased maintenance patches, if present on the separate candidate branch:
`mango-maintenance.patch` and `mango-maintenance-stage.patch` are
`GPL-3.0-or-later`; `wlroots-maintenance.patch` is `MIT`.
The original patch bytes are left intact so their checksums and embedded
upstream context are preserved.

The full upstream MangoWM GPL-3.0-or-later, wlroots MIT and SceneFX MIT
license notices in `licenses/` remain unchanged. Downloaded pinned upstream
archives retain file-level copyright notices. The package's existing
`license=(GPL-3.0-or-later MIT)` covers its combined contents; the MIT
license for standalone packaging does **not** change that declaration or
grant rights over upstream code. The published `v0.19.9-1` tag is unchanged.
