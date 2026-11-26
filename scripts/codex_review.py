#!/usr/bin/env python3
"""THE CODEX REVIEW, LAUNCHED BY CLAUDE (Vincent, 2026-11-13: « il faut que tu puisses effectivement lancer la revue et
récupérer son résultat sans mon intervention »; rule: docs/LIVRAISON.md, « La chaîne de qualité »).

The plugin's slash commands (/codex:review, /codex:adversarial-review) are `disable-model-invocation`: only a human can
type them. They run the plugin's own runtime, `scripts/codex-companion.mjs`; this script runs that same runtime,
read-only, on the folder named, and says whether a result was really obtained.

    python3 scripts/codex_review.py code        --cwd <worktree> --base <ref>            [--out FILE]
    python3 scripts/codex_review.py adversarial --cwd <worktree> --base <ref> --focus "…" [--framing CADRAGE.md] [--out FILE]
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
import re
import subprocess
import sys
import time
from pathlib import Path

PLUGIN = "codex@openai-codex"
SETUP_TIMEOUT = 120
DONE, ABSENT, NO_AUTH, TIMEOUT, UNUSABLE, WROTE, ARGS = 0, 2, 3, 4, 5, 6, 7
WHY = {ABSENT: "plugin or runtime absent", NO_AUTH: "Codex CLI or sign-in unavailable", TIMEOUT: "timed out",
       UNUSABLE: "result unusable", WROTE: "the reviewed folder changed", ARGS: "bad arguments"}
#: EACH REVIEW AND ITS OUTCOME, READ BY THE STOP HOOK (`scripts/message_rules.py`, rule `codex`): a Codex verdict reported
#: to Vincent with no review obtained in the last day is refused (docs/LIVRAISON.md, « La chaîne de qualité »: « jamais un
#: avis Codex écrit sans sortie obtenue »)
RECORD = Path(os.environ.get("OI_CODEX_RECORD") or Path.home() / ".cache/openinterests/codex-ran.json")
KEPT = 50


def record(mode: str, cwd: str, head: str, code: int, path: "Path | None" = None) -> None:
    """This review's outcome, appended to `RECORD` (its last `KEPT`); never the review's own failure."""
    path = path or RECORD
    try:
        try:
            runs = json.loads(path.read_text(encoding="utf-8")).get("runs") or []
        except (OSError, ValueError, AttributeError):
            runs = []
        runs = (runs + [{"mode": mode, "cwd": cwd, "head": head, "exit": code, "epoch": time.time()}])[-KEPT:]
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"runs": runs}, indent=1), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass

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


#: THE FRAMING GIVEN WITH THE GUARANTEES: the reviewer checks the code against the model, and the model itself
FRAMED = ("\n\nCheck the code against this framing — its states, transitions and guarantees; say where the code departs "
          "from it, and where the framing itself is wrong or silent:\n{framing}")
#: A FINDING AS A CODEX OUTPUT LISTS IT: « - [high] title (path:12-34) »
FINDING = re.compile(r"^- \[(\w+)\] .+? \(([^()\s:]+):(\d+)(?:-(\d+))?\)\s*$", re.M)
NEAR = 60


def history(a, include: bool = False) -> "tuple[str, bool]":
    """THE PASSES ALREADY IN THE REVIEW FOLDER, SAID AT THE MOMENT A PASS'S RESULT IS DECIDED ON (Vincent, 2026-11-23:
    the rule « at the second finding on one mechanism, redesign » lived in memory, read at a session's start; seven
    passes later it had been applied twice, late): `(the line said, whether to return to the framing)` — the third pass,
    or a finding again near one of an earlier pass. Never a gate: said, and the review runs."""
    if not a.out:
        return "", False
    folder, me = Path(a.out).resolve().parent, Path(a.out).name
    #: THE MODEL'S OWN PASSES are those after the framing was last written; PLACES FOUND AGAIN count across every pass of
    #: the folder (reviews 65-seance-23: a row added to the framing restarted the count, and a finding six lines from an
    #: earlier one went unsaid)
    since = Path(a.framing).stat().st_mtime if a.framing and Path(a.framing).is_file() else 0
    every = []
    for f in sorted(folder.glob("*.md"), key=lambda x: x.stat().st_mtime):
        text = f.read_text(errors="replace") if (f.name != me or include) and (
            "adversarial" in f.name or "review" in f.name) else ""
        if text and "CODEX REVIEW: FAILED" not in text:
            every.append((f.stat().st_mtime > since,
                          [(m.group(2), int(m.group(3)), int(m.group(4) or m.group(3))) for m in FINDING.finditer(text)]))
    passes = [found for new, found in every if new]
    if include and passes:
        passes = passes[:-1]                            # this pass: counted as « pass N », its findings in the places
    if not every:
        return "", False
    places = [(path, lo, hi, i + 1) for i, (_, found) in enumerate(every) for path, lo, hi in found]
    fresh = {i + 1 for i, (new, _) in enumerate(every) if new}
    #: A PLACE FOUND AGAIN: a finding of this model's passes near one of any earlier pass
    again = sorted({f"{q}:{lo2}" for p, lo, hi, i in places for q, lo2, hi2, j in places
                    if i < j and j in fresh and p == q and lo2 <= hi + NEAR and lo <= hi2 + NEAR})
    back = len(passes) + 1 >= 3 or bool(again)
    said = (f"Review history: pass {len(passes) + 1} in {folder} since the framing was last written "
            f"({len(every)} in all) — earlier findings: "
            + (", ".join(f"{p}:{lo} (pass {i})" for p, lo, hi, i in places) or "none listed")
            + (f"; found again near: {', '.join(again)}" if again else "")
            + f"; framing: {a.framing or 'no framing given'}.")
    if back:
        said += ("\nRETURN TO THE FRAMING before any fix — third pass, or a finding again on one place: redesign the "
                 "model and update the framing, never a patch on a patch: "
                 + (str(a.framing) if a.framing else "no framing given — write it in this folder (CADRAGE.md) first") + ".")
    return said, back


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
        focus = a.focus + (FRAMED.format(framing=Path(a.framing).read_text()) if a.framing else "")
        args = ["adversarial-review", "--wait", "--base", a.base, "--scope", "branch"] + ([focus] if focus else [])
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
    p.add_argument("--framing", help="the chantier's framing file (adversarial): the model the code is checked against")
    p.add_argument("--timeout", type=int, default=1800)
    a = p.parse_args(argv)
    t0 = time.time()
    said, _back = history(a)
    if said:
        sys.stdout.write(said + "\n\n")
        sys.stdout.flush()
    try:
        out, head = review(a)
        code, verdict = DONE, "CODEX REVIEW: OK"
    except Failed as f:
        out, head, code = f.detail, "—", f.code
        verdict = f"CODEX REVIEW: FAILED ({WHY[f.code]}) — not a review"
    record(a.mode, str(Path(a.cwd).resolve()), head, code)
    text =(f"tool: Codex ({PLUGIN}, its runtime), mode: {a.mode}, folder: {Path(a.cwd).resolve()}, head: {head}"
            + (f", base: {a.base}" if a.base else "") + (f", reviewed: {a.dir}" if a.dir else "")
            + f", {int(time.time() - t0)} s\n\n{out}\n\n{verdict}\n")
    if a.out:
        Path(a.out).write_text(text)
        #: THE HISTORY AGAIN, THIS PASS COUNTED (reviews 65-seance-23, a2eaeca9: the decision is taken on this pass's
        #: findings, which the line said before the review could not hold)
        said, _back = history(a, include=True)
    text += f"\n{said}\n" if said else ""
    sys.stdout.write(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
