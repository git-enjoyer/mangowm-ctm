#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
"""Clear only stale Meson build-directory bytes left after install_rpath rewriting.

Meson changes the RUNPATH to $ORIGIN but leaves the old, no-longer-referenced
build-tree string in .dynstr. This helper parses ELF64 dynamic string references
(.dynamic, .dynsym, .gnu.version_d, .gnu.version_r) to prove the candidate byte
range is unreferenced, validates on a temporary copy, and replaces the staged
binary atomically without changing any dynamic string offsets.
"""
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
SHT_GNU_VERDEF = 0x6FFFFFFD
SHT_GNU_VERNEED = 0x6FFFFFFE

DT_NULL = 0
DT_NEEDED = 1
DT_SONAME = 14
DT_RPATH = 15
DT_RUNPATH = 29
DT_AUXILIARY = 0x7FFFFFFD
DT_FILTER = 0x7FFFFFFF
DYN_STR_TAGS = {DT_NEEDED, DT_SONAME, DT_RPATH, DT_RUNPATH, DT_AUXILIARY, DT_FILTER}

C_ENV = {**os.environ, "LC_ALL": "C"}


def read_cstr(buf: bytes, off: int) -> bytes:
    end = buf.find(b"\0", off)
    if end < 0:
        raise SystemExit(f"unterminated string at offset {off}")
    return buf[off:end]


def inspect_elf64_dynstr(elf: bytes) -> tuple[bytes, int, set[int]]:
    """Return (.dynstr bytes, DT_RUNPATH offset, set of all live .dynstr offsets)."""
    if len(elf) < 64 or elf[:4] != b"\x7fELF":
        raise SystemExit("not an ELF file")
    if elf[4] != 2 or elf[5] != 1:
        raise SystemExit("expected little-endian ELF64 binary")

    (_, _, _, _, _, _, e_shoff, _, _, _, _, e_shentsize, e_shnum, e_shstrndx) = (
        struct.unpack_from("<16sHHIQQQIHHHHHH", elf, 0)
    )
    if e_shoff == 0 or e_shnum == 0 or e_shentsize < 64 or e_shstrndx >= e_shnum:
        raise SystemExit("missing or invalid ELF section header table")

    sections = []
    for idx in range(e_shnum):
        off = e_shoff + idx * e_shentsize
        if off + 64 > len(elf):
            raise SystemExit("truncated ELF section header table")
        sections.append(struct.unpack_from("<IIQQQQIIQQ", elf, off))

    shstr_off, shstr_size = sections[e_shstrndx][4], sections[e_shstrndx][5]
    shstr = elf[shstr_off : shstr_off + shstr_size]

    named = [
        (idx, read_cstr(shstr, s[0]), s) for idx, s in enumerate(sections)
    ]
    dynstr_matches = [
        (idx, s) for idx, name, s in named if name == b".dynstr" and s[1] == SHT_STRTAB
    ]
    if len(dynstr_matches) != 1:
        raise SystemExit(f"expected exactly one .dynstr section, found {len(dynstr_matches)}")
    dynstr_idx, dynstr_hdr = dynstr_matches[0]
    dynstr = elf[dynstr_hdr[4] : dynstr_hdr[4] + dynstr_hdr[5]]

    live_offsets: set[int] = set()
    runpath_offsets: list[int] = []
    rpath_offsets: list[int] = []

    for idx, name, hdr in named:
        sh_type, _, _, sh_offset, sh_size, sh_link, sh_info, _, sh_entsize = hdr[1:]
        if sh_link != dynstr_idx:
            continue

        sec = elf[sh_offset : sh_offset + sh_size]
        if sh_type == SHT_DYNAMIC:
            stride = sh_entsize or 16
            if stride < 16 or sh_size % stride != 0:
                raise SystemExit(f"invalid .dynamic entry size {stride}")
            for pos in range(0, sh_size, stride):
                d_tag, d_val = struct.unpack_from("<qQ", sec, pos)
                if d_tag == DT_NULL:
                    break
                if d_tag in DYN_STR_TAGS:
                    live_offsets.add(d_val)
                if d_tag == DT_RUNPATH:
                    runpath_offsets.append(d_val)
                elif d_tag == DT_RPATH:
                    rpath_offsets.append(d_val)
        elif sh_type == SHT_DYNSYM:
            stride = sh_entsize or 24
            if stride < 24 or sh_size % stride != 0:
                raise SystemExit(f"invalid .dynsym entry size {stride}")
            for pos in range(0, sh_size, stride):
                (st_name,) = struct.unpack_from("<I", sec, pos)
                if st_name != 0:
                    live_offsets.add(st_name)
        elif sh_type == SHT_GNU_VERDEF:
            pos = 0
            for _ in range(sh_info):
                if pos + 20 > sh_size:
                    raise SystemExit("truncated .gnu.version_d entry")
                _, _, _, vd_cnt, _, vd_aux, vd_next = struct.unpack_from("<HHHHIII", sec, pos)
                aux_pos = pos + vd_aux
                for _ in range(vd_cnt):
                    if aux_pos + 8 > sh_size:
                        raise SystemExit("truncated .gnu.version_d aux entry")
                    vda_name, vda_next = struct.unpack_from("<II", sec, aux_pos)
                    live_offsets.add(vda_name)
                    if vda_next == 0:
                        break
                    aux_pos += vda_next
                if vd_next == 0:
                    break
                pos += vd_next
        elif sh_type == SHT_GNU_VERNEED:
            pos = 0
            for _ in range(sh_info):
                if pos + 16 > sh_size:
                    raise SystemExit("truncated .gnu.version_r entry")
                _, vn_cnt, vn_file, vn_aux, vn_next = struct.unpack_from("<HHIII", sec, pos)
                live_offsets.add(vn_file)
                aux_pos = pos + vn_aux
                for _ in range(vn_cnt):
                    if aux_pos + 16 > sh_size:
                        raise SystemExit("truncated .gnu.version_r aux entry")
                    _, _, _, vna_name, vna_next = struct.unpack_from("<IHHII", sec, aux_pos)
                    live_offsets.add(vna_name)
                    if vna_next == 0:
                        break
                    aux_pos += vna_next
                if vn_next == 0:
                    break
                pos += vn_next
        else:
            raise SystemExit(
                f"unhandled section {name!r} (type 0x{sh_type:x}) references .dynstr; refusing to scrub"
            )

    if rpath_offsets:
        raise SystemExit(f"unexpected legacy DT_RPATH entries: {rpath_offsets}")
    if len(runpath_offsets) != 1:
        raise SystemExit(f"expected exactly one DT_RUNPATH entry, found {len(runpath_offsets)}")

    return dynstr, runpath_offsets[0], live_offsets


def verify_readelf_runpath(binary: pathlib.Path, srcdir: pathlib.Path) -> None:
    dynamic = subprocess.check_output(
        ["readelf", "-d", str(binary)], text=True, env=C_ENV
    )
    runpaths = [line for line in dynamic.splitlines() if "(RUNPATH)" in line]
    if len(runpaths) != 1 or "[$ORIGIN]" not in runpaths[0]:
        raise SystemExit(f"unexpected RUNPATH in {binary}: {runpaths}")
    if str(srcdir) in dynamic:
        raise SystemExit(f"live dynamic entry references build directory in {binary}")


def matches_component(component: bytes, path: bytes) -> bool:
    return bool(path) and (component == path or component.startswith(path + b"/"))


def main() -> None:
    if len(sys.argv) not in (3, 4):
        raise SystemExit("usage: scrub-unused-rpath.py <binary> <srcdir> [scratch]")

    binary = pathlib.Path(sys.argv[1])
    srcdir = pathlib.Path(sys.argv[2])

    verify_readelf_runpath(binary, srcdir)

    elf_bytes = binary.read_bytes()
    dynstr, origin_start, live_offsets = inspect_elf64_dynstr(elf_bytes)

    origin_token = b"$ORIGIN\0"
    if dynstr[origin_start : origin_start + len(origin_token)] != origin_token:
        raise SystemExit(f"DT_RUNPATH does not point to $ORIGIN\\0 in {binary}")

    old_start = origin_start + len(origin_token)
    old_end = dynstr.find(b"\0", old_start)
    if old_end < 0:
        raise SystemExit(f"unterminated .dynstr slot after $ORIGIN in {binary}")
    old = dynstr[old_start:old_end]

    needle = os.fsencode(srcdir)
    # Include the build subdirectory before slicing. A short srcdir on its
    # own can be <= len("$ORIGIN\0") and yield an empty suffix.
    prefix = len(origin_token)
    build_paths = [os.fsencode(srcdir / name) for name in ("build-wlr", "build-scene")]
    suffixes = tuple(p[prefix:] for p in build_paths if len(p) > prefix)

    if needle in dynstr and needle not in old:
        raise SystemExit(f"build path is not confined to stale RPATH in {binary}")

    components = old.split(b":") if old else []
    stale = bool(components) and (
        any(matches_component(components[0], suffix) for suffix in suffixes)
        or any(
            matches_component(component, path)
            for component in components
            for path in build_paths
        )
    )

    if stale:
        # Prove no live .dynamic / .dynsym / version string starts inside or spans [old_start, old_end].
        for off in live_offsets:
            if off >= len(dynstr):
                raise SystemExit(f"out-of-range .dynstr offset {off} in {binary}")
            end = dynstr.find(b"\0", off)
            if end < 0:
                raise SystemExit(f"unterminated live .dynstr string at {off} in {binary}")
            if not (end < old_start or off > old_end):
                raise SystemExit(
                    f"refusing to scrub .dynstr[{old_start}:{old_end}] in {binary}: "
                    f"referenced by live ELF string at offset {off} ({dynstr[off:end]!r})"
                )

        new_dynstr = dynstr[:old_start] + b"\0" * len(old) + dynstr[old_end:]
        assert len(new_dynstr) == len(dynstr)

        with tempfile.TemporaryDirectory(dir=binary.parent) as td:
            td_path = pathlib.Path(td)
            tmp_bin = td_path / binary.name
            tmp_dynstr = td_path / "dynstr.bin"
            shutil.copy2(binary, tmp_bin)
            tmp_dynstr.write_bytes(new_dynstr)
            subprocess.run(
                ["objcopy", "--update-section", f".dynstr={tmp_dynstr}", str(tmp_bin)],
                check=True,
                env=C_ENV,
            )
            verify_readelf_runpath(tmp_bin, srcdir)
            result = tmp_bin.read_bytes()
            if needle in result or any(suffix in result for suffix in suffixes):
                raise SystemExit(f"unexpected live source-directory reference in {binary}")
            os.replace(tmp_bin, binary)
    else:
        if needle in elf_bytes or any(suffix in elf_bytes for suffix in suffixes):
            raise SystemExit(f"unexpected live source-directory reference in {binary}")


if __name__ == "__main__":
    main()
