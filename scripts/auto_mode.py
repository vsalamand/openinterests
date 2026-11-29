"""The auto mode rules of this project, versioned in `.claude/auto-mode.json`, and their copy in the user's settings.

Claude Code's auto mode classifier reads `autoMode` only from `~/.claude/settings.json`, managed settings or
`--settings` — never from a project's `.claude/settings.json`, so that a repository cannot grant itself approvals
(code.claude.com/docs/en/auto-mode-config, « Where the classifier reads configuration »). The text lives here so that
it is reviewed and merged like any guardrail (`.claude/auto-mode.json` is reserved: the merge script holds it for
Vincent's words). Installing it stays an explicit gesture, behind an `ask` rule, and only ever installs the rules
`origin/main` has — never a branch's or a working copy's, so that no unmerged change grants itself approvals:

    python3 scripts/auto_mode.py check      # one line when the installed rules differ from origin/main's
    python3 scripts/auto_mode.py install    # fetches main, copies its rules, keeps every other key, leaves a backup

The session start hook (`scripts/session_rules.py`) prints the check; it never installs."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / ".claude" / "auto-mode.json"
BLOB = "origin/main:.claude/auto-mode.json"
USER_SETTINGS = Path.home() / ".claude" / "settings.json"


def main_rules(root: Path = ROOT, fetch: bool = False, run=None, ref: str = "origin/main") -> dict:
    """The rules as `origin/main` has them — the only ones ever installed (security review of f9cc9a19)."""
    run = run or subprocess.run
    if fetch:
        got = run(["git", "-C", str(root), "fetch", "-q", "origin", "main"], capture_output=True, text=True,
                  timeout=60)
        if got.returncode != 0:
            raise RuntimeError(f"git fetch origin main failed: {(got.stderr or '').strip()[:200]}")
    blob = BLOB if ref == "origin/main" else f"{ref}:.claude/auto-mode.json"
    got = run(["git", "-C", str(root), "show", blob], capture_output=True, text=True, timeout=20)
    if got.returncode != 0:
        raise RuntimeError(f"{blob} not readable")
    return json.loads(got.stdout)


def check(settings: "Path | None" = None, rules=None) -> str:
    """An empty string when the installed rules are origin/main's; otherwise the line saying what to run."""
    settings, rules = settings or USER_SETTINGS, rules or main_rules
    try:
        installed = json.loads(settings.read_text(encoding="utf-8")).get("autoMode")
    except (OSError, ValueError):
        installed = None
    if installed == rules():
        return ""
    return ("AUTO MODE RULES NOT INSTALLED: ~/.claude/settings.json's autoMode differs from origin/main's "
            ".claude/auto-mode.json — `python3 scripts/auto_mode.py install` copies them.")


def install(settings: "Path | None" = None, rules=None) -> str:
    settings = settings or USER_SETTINGS
    target = rules() if rules else main_rules(fetch=True)
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    if data.get("autoMode") == target:
        return "auto mode rules already installed"
    if settings.exists():
        shutil.copy2(settings, settings.with_name(f"settings.json.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
    data["autoMode"] = target
    settings.parent.mkdir(parents=True, exist_ok=True)
    tmp = settings.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(settings)
    return f"auto mode rules of origin/main installed in {settings}"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["install"]:
        print(install())
        return 0
    if argv[:1] == ["check"]:
        said = check()
        print(said or "auto mode rules installed")
        return 1 if said else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
