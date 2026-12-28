# SPDX-License-Identifier: MIT
"""Offline regression checks for the patched Mango helpers and ELF cleanup."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
mango = Path(sys.argv[1]).resolve()
cc = shlex.split(os.environ.get("CC") or "cc")
source = (mango / "src/manage/monitor.c").read_text()


def helper(signature):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2] + "\n"


# Compile the production functions with a scripted output backend. No DRM master.
program = r"""
#include <assert.h>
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
program = "#include <stdint.h>\n" + program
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
    monitor_stage_ctm(&m, &s, true);
    assert(!s.committed && m.ctm_pending);
    o.drm = true;
    monitor_stage_ctm(&m, &s, true);
    assert(s.ctm_enabled && m.ctm_pending && !m.ctm_failed);
    s.tearing_page_flip = true;
    assert(!monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_failed && m.ctm_pending && !m.ctm_retries && !scheduled);
    allowed = 4;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_pending && !m.ctm_failed && scheduled == 1 && s.committed == 1);
    allowed = 1;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_pending && !m.ctm_retries);
    m.ctm_pending = true;
    allowed = 4;
    for (int i = 0; i < 2; ++i) assert(monitor_commit_ctm_fallback(&m, &s));
    allowed = 0;
    assert(!monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_pending && !m.ctm_failed && s.ctm_enabled);
    allowed = 2;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_failed && !m.ctm_pending && scheduled == 3 && s.ctm_enabled);
    s = (struct wlr_output_state){.committed=WLR_OUTPUT_STATE_ENABLED};
    allowed = 4;
    assert(monitor_commit_ctm_fallback(&m, &s));
    assert(!m.ctm_failed && m.ctm_pending && !m.ctm_retries);
    m.saturation = 1;
    s = (struct wlr_output_state){0};
    monitor_stage_ctm(&m, &s, false);
    assert(s.committed == 1 && !s.ctm_enabled);
    for (int i = 0; i < 3; ++i) assert(monitor_commit_ctm_fallback(&m, &s));
    assert(m.ctm_failed && scheduled == 5);
}
"""


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


with tempfile.TemporaryDirectory() as work:
    os.chdir(work)
    run(*cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", mango / "include",
        "-x", "c", "-", "-lm", "-o", "policy", input=program.encode())
    run("./policy")
    for src in ("/pkg/src", "/tmp/long-package-directory/src"):
        for stale in (False, True):
            path = src + "/build-wlr" if stale else "$ORIGIN"
            run(*cc, "-x", "c", "-", "-Wl,--enable-new-dtags,-rpath," + path,
                "-o", "sample", input=b"int main(void){return 0;}")
            binary = Path("sample")
            if stale:
                binary.write_bytes(binary.read_bytes().replace(
                    path.encode(), b"$ORIGIN\0" + path.encode()[8:]))
            run("objcopy", "--dump-section", ".dynstr=before", "sample")
            run(sys.executable, root / "scrub-unused-rpath.py", "sample", src, "slot")
            run("objcopy", "--dump-section", ".dynstr=after", "sample")
            expected = Path("before").read_bytes()
            if stale:
                tail = path.encode()[8:]
                expected = expected.replace(tail, bytes(len(tail)))
            assert Path("after").read_bytes() == expected
            run("./sample")
print("Monitor policy and ELF cleanup checks passed")
