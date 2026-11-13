#!/usr/bin/env python3
"""THE CODEX REVIEW, LAUNCHED BY CLAUDE (Vincent, 2026-11-13: « il faut que tu puisses effectivement lancer la revue et
récupérer son résultat sans mon intervention »; rule: docs/LIVRAISON.md, « La chaîne de qualité »).

The plugin's slash commands (/codex:review, /codex:adversarial-review) are `disable-model-invocation`: only a human can
type them. They run the plugin's own runtime, `scripts/codex-companion.mjs`; this script runs that same runtime,
read-only, on the folder named, and says whether a result was really obtained.

    python3 scripts/codex_review.py code        --cwd <worktree> --base <ref>            [--out FILE]
    python3 scripts/codex_review.py adversarial --cwd <worktree> --base <ref> --focus "…" [--out FILE]
    python3 scripts/codex_review.py framing     --cwd <repo>     --dir <folder> --brief <file> [--out FILE]

Nothing is pinned to a version: the plugin is found by Claude Code's own record of its installation
(`~/.claude/plugins/installed_plugins.json`), the Codex CLI on the PATH or under nvm. The plugin's files are never
written. Read-only is checked, not assumed: the folder's git state before and after must be the same.

Exit codes — the review counts as done ONLY on 0:
    0 a result obtained          2 plugin or runtime absent      3 Codex CLI or its sign-in unavailable
    4 time out                   5 result unusable (failed run, empty output)
    6 the reviewed folder changed (never read-only)              7 bad arguments (no folder, no brief, no base)
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PLUGIN = "codex@openai-codex"
SETUP_TIMEOUT = 120
DONE, ABSENT, NO_AUTH, TIMEOUT, UNUSABLE, WROTE, ARGS = 0, 2, 3, 4, 5, 6, 7
WHY = {ABSENT: "plugin or runtime absent", NO_AUTH: "Codex CLI or sign-in unavailable", TIMEOUT: "timed out",
       UNUSABLE: "result unusable", WROTE: "the reviewed folder changed", ARGS: "bad arguments"}

FRAMING = """You are an independent, READ-ONLY reviewer of a product framing (a mandate, its assumptions, its journeys).
Do not modify any file. Read the folder {folder} (and the repository around it when it helps) and the brief below.
Review: the user's need and whether the journeys meet it simply; the assumptions and what would falsify them; the
reuse of existing components; scope, budget and proofs; the risks (orders, capital, authorisations, isolation).
Return only findings that could change the decision, each with severity (BLOCKER / IMPORTANT / MINOR), the exact
observation (file and line), the effect and the expected result; then what you could not verify.

BRIEF
{brief}"""


class Failed(Exception):
    def __init__(self, code: int, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def companion() -> Path:
    """The plugin's runtime, from Claude Code's record of the plugin's installation — never a cached version's path."""
    forced = os.environ.get("OI_CODEX_COMPANION")
    if forced:
        p = Path(forced)
    else:
        record = Path(os.environ.get("OI_CLAUDE_PLUGINS", Path.home() / ".claude" / "plugins")) / "installed_plugins.json"
        try:
            got = json.loads(record.read_text())
            p = Path((got.get("plugins") or got)[PLUGIN][0]["installPath"]) / "scripts" / "codex-companion.mjs"
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            raise Failed(ABSENT, f"{PLUGIN} is not installed (no record in {record})")
    if not p.is_file():
        raise Failed(ABSENT, f"the plugin's runtime is missing: {p}")
    return p


def environment() -> dict:
    """The PATH with the Codex CLI on it: as is, or nvm's bin that holds `codex` (Claude Code's shell lacks it)."""
    env = dict(os.environ)
    if subprocess.run(["sh", "-c", "command -v codex"], env=env, capture_output=True).returncode != 0:
        bins = sorted(glob.glob(str(Path.home() / ".nvm" / "versions" / "node" / "*" / "bin" / "codex")))
        if bins:
            env["PATH"] = str(Path(bins[-1]).parent) + os.pathsep + env.get("PATH", "")
    return env


def runner(env) -> list:
    forced = os.environ.get("OI_CODEX_NODE")
    if forced:
        return [forced]
    found = subprocess.run(["sh", "-c", "command -v node"], env=env, capture_output=True, text=True)
    if found.returncode != 0:
        raise Failed(ABSENT, "node is not on the PATH")
    return [found.stdout.strip()]


def ready(cmd, env, cwd) -> None:
    #: A HUNG SETUP IS A TIME OUT, said as every failure (Codex's review of 87a10454)
    try:
        got = subprocess.run(cmd + ["setup", "--json"], env=env, cwd=cwd, capture_output=True, text=True,
                             timeout=SETUP_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Failed(TIMEOUT, f"the runtime's setup gave no answer within {SETUP_TIMEOUT} s")
    try:
        s = json.loads(got.stdout)
    except ValueError:
        raise Failed(NO_AUTH, f"setup unreadable: {(got.stderr or got.stdout)[-300:]}")
    if not (s.get("codex") or {}).get("available"):
        raise Failed(NO_AUTH, f"Codex CLI: {(s.get('codex') or {}).get('detail')}")
    if not (s.get("auth") or {}).get("loggedIn"):
        raise Failed(NO_AUTH, f"sign-in: {(s.get('auth') or {}).get('detail')}")


def state(folder: Path) -> tuple:
    """The folder as it stands — its git HEAD, and every file but `.git`'s by path, size and modification time,
    tracked or not, in git or not (Codex's review of 87a10454: an untracked draft or a folder outside git rewritten
    during the review went unseen)."""
    head = subprocess.run(["git", "-C", str(folder), "rev-parse", "HEAD"], capture_output=True, text=True)
    files = []
    for top, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            p = os.path.join(top, n)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            files.append((p, st.st_size, st.st_mtime_ns))
    return head.stdout.strip(), tuple(sorted(files))


def review(a) -> tuple:
    cwd = Path(a.cwd).resolve()
    if not cwd.is_dir():
        raise Failed(ARGS, f"no folder {cwd}")
    if a.mode in ("code", "adversarial") and not a.base:
        raise Failed(ARGS, "a code review names its base (--base)")
    if a.mode == "framing":
        if not a.dir or not Path(a.dir).is_dir():
            raise Failed(ARGS, "a framing review names the folder it reviews (--dir): no diff is not « nothing to review »")
        if not a.brief or not Path(a.brief).is_file():
            raise Failed(ARGS, "a framing review is given its brief (--brief)")
    env = environment()
    cmd = runner(env) + [str(companion())]
    ready(cmd, env, cwd)
    if a.mode == "code":
        args = ["review", "--wait", "--base", a.base, "--scope", "branch"]
    elif a.mode == "adversarial":
        args = ["adversarial-review", "--wait", "--base", a.base, "--scope", "branch"] + ([a.focus] if a.focus else [])
    else:
        folder = Path(a.dir).resolve()
        args = ["task", FRAMING.format(folder=folder, brief=Path(a.brief).read_text())]   # no --write: read-only sandbox
    watched = [cwd] + ([Path(a.dir).resolve()] if a.mode == "framing" else [])
    before = [state(f) for f in watched]
    try:
        got = subprocess.run(cmd + args, env=env, cwd=cwd, capture_output=True, text=True, timeout=a.timeout)
    except subprocess.TimeoutExpired:
        raise Failed(TIMEOUT, f"no result within {a.timeout} s")
    if [state(f) for f in watched] != before:
        raise Failed(WROTE, "the reviewed folder's git state changed during the review")
    out = (got.stdout or "").strip()
    if got.returncode != 0 or not out:
        raise Failed(UNUSABLE, f"exit {got.returncode}: {(got.stderr or got.stdout or '')[-500:]}")
    head = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return out, head.stdout.strip() or "—"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("mode", choices=("code", "adversarial", "framing"))
    p.add_argument("--cwd", required=True, help="the worktree or repository the review runs in")
    p.add_argument("--base", help="the base the branch is reviewed against (code, adversarial)")
    p.add_argument("--focus", default="", help="the guarantees an adversarial review challenges")
    p.add_argument("--dir", help="the framing folder reviewed (framing)")
    p.add_argument("--brief", help="a file: what the framing review is about (framing)")
    p.add_argument("--out", help="the file the result is written to (stdout otherwise)")
    p.add_argument("--timeout", type=int, default=1800)
    a = p.parse_args(argv)
    t0 = time.time()
    try:
        out, head = review(a)
        code, verdict = DONE, "CODEX REVIEW: OK"
    except Failed as f:
        out, head, code = f.detail, "—", f.code
        verdict = f"CODEX REVIEW: FAILED ({WHY[f.code]}) — not a review"
    text = (f"tool: Codex ({PLUGIN}, its runtime), mode: {a.mode}, folder: {Path(a.cwd).resolve()}, head: {head}"
            + (f", base: {a.base}" if a.base else "") + (f", reviewed: {a.dir}" if a.dir else "")
            + f", {int(time.time() - t0)} s\n\n{out}\n\n{verdict}\n")
    if a.out:
        Path(a.out).write_text(text)
    sys.stdout.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
