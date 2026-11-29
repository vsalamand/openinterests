"""The auto mode rules of this project, versioned in `.claude/auto-mode.json`, and their copy in the user's settings.

Claude Code's auto mode classifier reads `autoMode` only from `~/.claude/settings.json`, managed settings or
`--settings` — never from a project's `.claude/settings.json`, so that a repository cannot grant itself approvals
(code.claude.com/docs/en/auto-mode-config, « Where the classifier reads configuration »). The text lives here so that
it is reviewed and merged like any guardrail; installing it in the user's settings stays an explicit gesture:

    python3 scripts/auto_mode.py check      # one line when the installed rules differ from this checkout's
    python3 scripts/auto_mode.py install    # copies them, keeping every other key, a backup next to the file

The session start hook (`scripts/session_rules.py`) prints the check; it never installs."""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / ".claude" / "auto-mode.json"
USER_SETTINGS = Path.home() / ".claude" / "settings.json"


def wanted(rules: Path = RULES) -> dict:
    return json.loads(rules.read_text(encoding="utf-8"))


def check(rules: Path = RULES, settings: Path = USER_SETTINGS) -> str:
    """An empty string when the installed rules are this checkout's; otherwise the line saying what to run."""
    try:
        installed = json.loads(settings.read_text(encoding="utf-8")).get("autoMode")
    except (OSError, ValueError):
        installed = None
    if installed == wanted(rules):
        return ""
    return ("AUTO MODE RULES NOT INSTALLED: ~/.claude/settings.json's autoMode differs from .claude/auto-mode.json — "
            "`python3 scripts/auto_mode.py install` copies them (prompts for Bash it should not ask for come from there).")


def install(rules: Path = RULES, settings: Path = USER_SETTINGS) -> str:
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    if data.get("autoMode") == wanted(rules):
        return "auto mode rules already installed"
    if settings.exists():
        shutil.copy2(settings, settings.with_name(f"settings.json.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
    data["autoMode"] = wanted(rules)
    settings.parent.mkdir(parents=True, exist_ok=True)
    tmp = settings.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(settings)
    return f"auto mode rules installed in {settings}"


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
