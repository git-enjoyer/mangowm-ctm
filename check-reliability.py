#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 git-enjoyer
"""Offline regression checks for the patched Mango helpers and ELF cleanup."""
import os
from pathlib import Path
import shlex
import struct
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
mango = Path(sys.argv[1]).resolve()
cc = shlex.split(os.environ.get("CC") or "cc")
source = (mango / "src/manage/monitor.c").read_text()


def helper(signature: str) -> str:
    start = source.index(signature)
    return source[start : source.index("\n}", start) + 2] + "\n"


# Verify output_manager_apply_or_test stages CTM before adaptive-sync TEST_ONLY.
om_body = helper("void output_manager_apply_or_test(")
assert om_body.index("monitor_stage_ctm(m, &state, test);") < om_body.index(
    "enable_adaptive_sync(m, &state);"
), "CTM must be staged before adaptive-sync TEST_ONLY"

# Compile the production functions with a scripted output backend. No DRM master.
program = r"""
#include <assert.h>
#include <stdint.h>
#include "mango/manage/saturation.h"
#define WLR_OUTPUT_STATE_CTM 1
#define WLR_OUTPUT_STATE_ENABLED 2
#define mango_error(...) ((void)0)
struct wlr_output_state {
    unsigned committed;
    bool enabled, tearing_page_flip, ctm_enabled;
};
struct output { bool enabled, drm; };
typedef struct {
    struct output *wlr_output;
    bool ctm_pending, ctm_failed;
    unsigned ctm_retries;
    float saturation;
} Monitor;
typedef struct { bool matches; } ConfigMonitorRule;
static struct { int monitor_rules_count; ConfigMonitorRule monitor_rules[3]; } config;
static bool monitor_matches_rule(Monitor *m, const ConfigMonitorRule *r) {
    return m && r->matches;
}
static unsigned scheduled, allowed;
static bool wlr_output_is_drm(struct output *o) { return o->drm; }
static void wlr_output_schedule_frame(struct output *o) { assert(o); scheduled++; }
static void wlr_output_state_set_ctm(struct wlr_output_state *s, const double *matrix) {
    s->committed |= WLR_OUTPUT_STATE_CTM;
    s->ctm_enabled = matrix != NULL;
}
static bool wlr_output_commit_state(struct output *o, struct wlr_output_state *s) {
    assert(o && !s->tearing_page_flip);
    return allowed & (!(s->committed & WLR_OUTPUT_STATE_CTM) ? 4 :
                      s->ctm_enabled ? 1 : 2);
}
"""
program += helper("const ConfigMonitorRule *monitor_last_rule(")
program += helper("static void monitor_stage_ctm(")
program += helper("static bool monitor_commit_ctm_fallback(")
program += r"""
int main(void) {
    struct output o = {.enabled=true};
    Monitor m = {.wlr_output=&o, .ctm_pending=true, .saturation=1.5f};
    assert(!monitor_last_rule(&m));
    config.monitor_rules_count = 3;
    config.monitor_rules[0].matches = config.monitor_rules[1].matches = true;
    assert(monitor_last_rule(&m) == &config.monitor_rules[1]);
    struct wlr_output_state s = {0};
    // TEST_ONLY on non-DRM must not clear ctm_pending.
    monitor_stage_ctm(&m, &s, true);
    assert(!s.committed && m.ctm_pending);
    o.drm = true;
    monitor_stage_ctm(&m, &s, true);
    assert(s.ctm_enabled && m.ctm_pending && !m.ctm_failed);
    // Total commit failure leaves CTM pending and does not burn retries.
    s.tearing_page_flip = true;
    assert(!monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_failed && m.ctm_pending && !m.ctm_retries && !scheduled);
    // Baseline-only commit burns one retry and schedules another frame.
    allowed = 4;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_pending && !m.ctm_failed && scheduled == 1 && s.committed == 1);
    // Subsequent CTM commit succeeds and resets retry counter.
    allowed = 1;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_pending && !m.ctm_retries);
    // Exhaust retry budget -> total failure still does not latch -> neutral fallback latches.
    m.ctm_pending = true;
    allowed = 4;
    for (int i = 0; i < 2; ++i) assert(monitor_commit_ctm_fallback(&m, &s));
    allowed = 0;
    assert(!monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_pending && !m.ctm_failed && s.ctm_enabled);
    allowed = 2;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_failed && !m.ctm_pending && scheduled == 3 && s.ctm_enabled);
    // Output disable resets ctm_failed and re-arms ctm_pending.
    s = (struct wlr_output_state){.committed=WLR_OUTPUT_STATE_ENABLED};
    allowed = 4;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_failed && m.ctm_pending && !m.ctm_retries);
    // Explicit neutral reset (saturation 1.0) retry exhaustion leaves plain commit working.
    m.saturation = 1;
    s = (struct wlr_output_state){0};
    monitor_stage_ctm(&m, &s, false);
    assert(s.committed == 1 && !s.ctm_enabled);
    for (int i = 0; i < 3; ++i) assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_failed && scheduled == 5);
    return 0;
}
"""


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def make_rpath_fixture(rpath: str, out: Path, simulate_meson_rewrite: bool) -> bytes:
    run(
        *cc,
        "-x",
        "c",
        "-",
        "-Wl,--enable-new-dtags,-rpath," + rpath,
        "-o",
        str(out),
        input=b"int main(void){return 0;}\n",
    )
    if simulate_meson_rewrite:
        raw = out.read_bytes()
        raw_rpath = rpath.encode()
        assert raw.count(raw_rpath) == 1
        rewritten = b"$ORIGIN\0" + raw_rpath[8:]
        out.write_bytes(raw.replace(raw_rpath, rewritten, 1))
    return out.read_bytes()


def corrupt_dynsym_into_stale_slot(binary: Path, stale_tail: bytes) -> None:
    """Point a live .dynsym st_name at the stale bytes after $ORIGIN\\0."""
    elf = bytearray(binary.read_bytes())
    (_, _, _, _, _, _, e_shoff, _, _, _, _, e_shentsize, e_shnum, e_shstrndx) = (
        struct.unpack_from("<16sHHIQQQIHHHHHH", elf, 0)
    )
    sections = [
        struct.unpack_from("<IIQQQQIIQQ", elf, e_shoff + i * e_shentsize)
        for i in range(e_shnum)
    ]
    shstr_off, shstr_size = sections[e_shstrndx][4], sections[e_shstrndx][5]
    shstr = bytes(elf[shstr_off : shstr_off + shstr_size])
    by_name = {}
    for s in sections:
        end = shstr.find(b"\0", s[0])
        by_name[shstr[s[0] : end]] = s
    dynstr_off, dynstr_size = by_name[b".dynstr"][4], by_name[b".dynstr"][5]
    dynstr = bytes(elf[dynstr_off : dynstr_off + dynstr_size])
    tail_off = dynstr.index(b"$ORIGIN\0" + stale_tail) + len(b"$ORIGIN\0")
    dynsym_off, dynsym_size = by_name[b".dynsym"][4], by_name[b".dynsym"][5]
    # Overwrite the first non-null symbol's st_name (entry 1, offset +24) with tail_off.
    assert dynsym_size >= 48
    struct.pack_into("<I", elf, dynsym_off + 24, tail_off)
    binary.write_bytes(bytes(elf))


with tempfile.TemporaryDirectory() as work:
    work_path = Path(work)
    policy = work_path / "policy"
    run(
        *cc,
        "-std=c11",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-I",
        str(mango / "include"),
        "-x",
        "c",
        "-",
        "-lm",
        "-o",
        str(policy),
        input=program.encode(),
    )
    run(str(policy))

    # 1. Clean and stale ELF fixtures across short, ultra-short, long, and multi-entry RPATHs.
    cases = [
        ("/pkg/src", "$ORIGIN", False),
        ("/p/src", "/p/src/build-wlr", True),
        ("/pkg/src", "/pkg/src/build-wlr", True),
        ("/tmp/long-package-directory/src", "$ORIGIN", False),
        ("/tmp/long-package-directory/src", "/tmp/long-package-directory/src/build-wlr", True),
        (
            "/tmp/long-package-directory/src",
            "relative/dir:/tmp/long-package-directory/src/build-scene:/tmp/long-package-directory/src/build-wlr",
            True,
        ),
    ]
    for idx, (src, rpath, stale) in enumerate(cases):
        sample = work_path / f"sample_{idx}"
        before_sec = work_path / f"before_{idx}"
        after_sec = work_path / f"after_{idx}"
        make_rpath_fixture(rpath, sample, simulate_meson_rewrite=stale)
        run("objcopy", "--dump-section", f".dynstr={before_sec}", str(sample))
        run(sys.executable, str(root / "scrub-unused-rpath.py"), str(sample), src)
        run("objcopy", "--dump-section", f".dynstr={after_sec}", str(sample))
        expected = before_sec.read_bytes()
        if stale:
            tail = rpath.encode()[8:]
            assert expected.count(tail) == 1
            expected = expected.replace(tail, bytes(len(tail)), 1)
        assert after_sec.read_bytes() == expected, f"mismatch on case {idx}"
        run(str(sample))

    # 2. Fail-closed refusal when a live .dynsym entry references the candidate bytes.
    collision = work_path / "collision"
    rpath = "/tmp/long-package-directory/src/build-wlr"
    make_rpath_fixture(rpath, collision, simulate_meson_rewrite=True)
    corrupt_dynsym_into_stale_slot(collision, rpath.encode()[8:])
    original_bytes = collision.read_bytes()
    proc = subprocess.run(
        [sys.executable, str(root / "scrub-unused-rpath.py"), str(collision), "/tmp/long-package-directory/src"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0, "expected refusal on live .dynsym overlap"
    assert "referenced by live ELF string" in proc.stderr
    assert collision.read_bytes() == original_bytes, "binary must remain unmodified on refusal"

    # 3. Fail-closed refusal on unexpected RUNPATH.
    bad_rp = work_path / "bad_runpath"
    make_rpath_fixture("/usr/local/lib", bad_rp, simulate_meson_rewrite=False)
    bad_bytes = bad_rp.read_bytes()
    proc = subprocess.run(
        [sys.executable, str(root / "scrub-unused-rpath.py"), str(bad_rp), "/pkg/src"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0, "expected refusal on unexpected RUNPATH"
    assert bad_rp.read_bytes() == bad_bytes, "binary must remain unmodified on bad RUNPATH"

print("Monitor policy and ELF cleanup checks passed")
