#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
"""Clear only stale Meson build-directory bytes left after install_rpath rewriting.

Meson changes the RUNPATH to $ORIGIN but leaves the old, no-longer-referenced
build-tree string in .dynstr. Do not change any dynamic string offsets.
"""
import os
import pathlib
import subprocess
import sys

binary, srcdir, scratch = map(pathlib.Path, sys.argv[1:])
dynamic = subprocess.check_output(["readelf", "-d", str(binary)], text=True, env={**os.environ, "LC_ALL": "C"})
runpaths = [line for line in dynamic.splitlines() if "(RUNPATH)" in line]
if len(runpaths) != 1 or "[$ORIGIN]" not in runpaths[0]:
    raise SystemExit(f"unexpected RUNPATH in {binary}: {runpaths}")
if str(srcdir) in dynamic:
    raise SystemExit(f"live dynamic entry references build directory in {binary}")

subprocess.run(
    ["objcopy", "--dump-section", f".dynstr={scratch}", str(binary)], check=True
)
data = scratch.read_bytes()
needle = str(srcdir).encode()
origin_end = data.find(b"$ORIGIN\0")
if origin_end < 0:
    raise SystemExit(f"missing $ORIGIN dynamic string in {binary}")
old_start = origin_end + len(b"$ORIGIN\0")
old_end = data.find(b"\0", old_start)
if old_end < 0:
    raise SystemExit(f"unterminated old RPATH in {binary}")
old = data[old_start:old_end]
if needle in data and needle not in old:
    raise SystemExit(f"build path is not confined to stale RPATH in {binary}")
# The new $ORIGIN and its NUL replace the first bytes of the old RPATH.
# Even a single build-tree path can leave a visible truncated suffix here.
# Include the build subdirectory before slicing. A short srcdir on its
# own can yield an empty suffix (which matches every string).
prefix = len(b"$ORIGIN\0")
paths = [os.fsencode(srcdir / name) for name in ("build-wlr", "build-scene")]
suffixes = tuple(path[prefix:] for path in paths)
# Meson can also place relative entries before the absolute build paths.
# Require a complete path component or a truncated first component.
components = old.split(b":")
def matches(component, path):
    return component == path or component.startswith(path + b"/")

stale = any(matches(components[0], suffix) for suffix in suffixes) or any(
    matches(component, path) for component in components for path in paths
)
if stale:
    scratch.write_bytes(data[:old_start] + b"\0" * len(old) + data[old_end:])
    subprocess.run(
        ["objcopy", "--update-section", f".dynstr={scratch}", str(binary)],
        check=True,
    )
result = binary.read_bytes()
if needle in result or any(suffix in result for suffix in suffixes):
    raise SystemExit(f"unexpected live source-directory reference in {binary}")
