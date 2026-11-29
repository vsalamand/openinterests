"""Ask Vincent only for what is his on the Mainnet machine, and once per ratified merge — never for a decided gesture.

Vincent, 2026-11-29: « je ne veux plus avoir à valider des commandes bash à tout bout de champs ». An `ask` rule prompts
on every matching command, even in auto mode (code.claude.com/docs/en/auto-mode-config); the Mainnet SSH rules asked
192 times in a week for reads and the installation he delegated. This hook reads the whole command text, as the docs
advise for full-text checks, and answers `ask` only when the command:
- reaches the Mainnet machine while the user's auto mode rules are not origin/main's (`scripts/auto_mode.py`): the
  classifier would judge it without this project's rules;
- names a gesture of his there (CLAUDE.md, « Ce qui revient à Vincent »): the trading switch, writing a GO file, a
  secret, deleting, stopping a service, copying the access kit;
- installs, or deposits the proof of, a commit that is not on origin/main;
- merges on his words (`merge_when_green.sh --ratified`) for a PR and head he has not yet confirmed in a click — the
  click is recorded after the call ran (PostToolUse), so a retry of the same PR and head asks nothing.
Everything else passes to auto mode. Adversarial review of f9cc9a19 (findings 2, 3, 5, 6).

    python3 scripts/mainnet_guard.py pre     # PreToolUse on Bash: event JSON on stdin
    python3 scripts/mainnet_guard.py post    # PostToolUse on Bash: records a confirmed ratified merge"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIRMED = Path.home() / ".cache" / "openinterests" / "ratified-confirmed.json"

MAINNET = re.compile(r"104\.223\.114\.59|vps-mainnet|mainnet-gestes|\bmnew\b")
#: VINCENT'S GESTURES ON THE MACHINE, AS COMMAND TEXT — each with what the prompt says
RESERVED = [
    (re.compile(r"trading\.env"), "the trading switch"),
    (re.compile(r"\bgo[\w.-]*\.json\b[^|;&]*(>|\btee\b)|\b(tee|mv|cp|sed\s+-i|rm)\b[^|;&]*\bgo[\w.-]*\.json"
                r"|json\.dump[^;]*\bgo[\w.-]*\.json|open\([^)]*go[\w.-]*\.json[^)]*['\"][wa]"), "writing a GO file"),
    (re.compile(r"\.env\b|secret|private.?key|\b\w*_KEY\b|printenv|/environ\b|-p\s+Environment|\bkeys?/"
                r"|\bid_(ed25519|rsa|ecdsa)\b"), "a secret"),
    (re.compile(r"\b(rm|shred|truncate|rmdir|unlink)\b|-delete\b|git\s+clean"), "deleting"),
    (re.compile(r"systemctl\s+(stop|disable|mask|kill)\b"), "stopping a service"),
    (re.compile(r"\b(cp|mv|tar|zip|base64|xxd|rsync)\b[^|;&]*mainnet-gestes"
                r"|\bcat\b[^|;&]*mainnet-gestes/acces/(?!ssh_config\b)"), "copying the access kit"),
]
#: A COMMIT INSTALLED OR ITS PROOF DEPOSITED: the SHA after the script, or in the proof record's name
INSTALLED = re.compile(r"mainnet-(?:swap|env)\.sh\s+(?:\w+\s+)?([0-9a-f]{7,40})\b|proofs/([0-9a-f]{7,40})\.json")
RATIFIED = re.compile(r"merge_when_green\.sh\b(?P<args>.*?--ratified\b.*)")


def _on_main(sha: str, run=subprocess.run) -> bool:
    got = run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", sha, "origin/main"], capture_output=True,
              timeout=10)
    return got.returncode == 0


def _rules_installed() -> bool:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import auto_mode
        return auto_mode.check() == ""
    except Exception:                                   # noqa: BLE001 — unreadable counts as not installed
        return False


def _ratified_key(command: str) -> "str | None":
    m = RATIFIED.search(command)
    if not m:
        return None
    args = m.group("args")
    pr = re.search(r"(?:^|\s)(\d{2,6})(?=\s|$)", args)
    head = re.search(r"--ratified-head[=\s]+([0-9a-f]{7,40})", args)
    return f"{pr.group(1) if pr else '?'}@{head.group(1) if head else '?'}"


def _confirmed(path: Path) -> set:
    try:
        return set(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def reason(command: str, on_main=_on_main, installed=_rules_installed, confirmed: Path = None) -> "str | None":
    """Why this command asks Vincent, or None when it passes to auto mode."""
    key = _ratified_key(command)
    if key and key not in _confirmed(confirmed or CONFIRMED):
        return f"a merge on Vincent's words ({key.replace('@', ' at head ')}): his click confirms this PR and head once"
    if not MAINNET.search(command):
        return None
    for pattern, what in RESERVED:
        if pattern.search(command):
            return f"Mainnet: {what} is Vincent's gesture"
    for m in INSTALLED.finditer(command):
        sha = m.group(1) or m.group(2)
        if not on_main(sha):
            return f"Mainnet: {sha} is not a commit of origin/main"
    if not installed():
        return "Mainnet: the auto mode rules installed are not origin/main's (`python3 scripts/auto_mode.py install`)"
    return None


def pre(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
        said = reason(command)
    except Exception:                                   # noqa: BLE001 — a broken event never blocks the session
        return 0
    if said:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                 "permissionDecisionReason": said}}))
    return 0


def post(stdin, path: Path = None) -> int:
    """The ratified merge ran, so Vincent confirmed it (or no prompt was due): its PR and head ask nothing again."""
    path = path or CONFIRMED
    try:
        ev = json.loads(stdin.read())
        key = _ratified_key((ev.get("tool_input") or {}).get("command") or "")
        if key:
            seen = _confirmed(path) | {key}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    except Exception:                                   # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(pre(sys.stdin) if mode == "pre" else post(sys.stdin) if mode == "post" else 2)
