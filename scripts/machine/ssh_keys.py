#!/usr/bin/env python3
"""THE SSH KEYS MAINNET ACCEPTS, PINNED AT INSTALL AND COMPARED EVERY FIVE MINUTES.

    python scripts/machine/ssh_keys.py pin   /etc/openinterests-mainnet/ssh-keys.pin
    python scripts/machine/ssh_keys.py check /etc/openinterests-mainnet/ssh-keys.pin

The 2026-11-26 incident: between 12:42 and 13:38 UTC, Mainnet's sshd stopped accepting root's key — root's
authorized_keys had changed underneath us and nothing said it. `pin` writes the fingerprint of every file by which sshd
accepts a key or reads its settings (`deploy/mainnet-env.sh` at install, and its `keys` verb after a deliberate
change); `check` compares them. A difference — a file changed, added, removed or unread — names the file and exits 1:
its unit fails, Mainnet's own alert records it, and the heartbeat, which pings `<url>/fail` for any failed
`openinterests-*` unit, says it outside the machine. No pin, or a pin unread: exit 1 (UNKNOWN is never unchanged).

It never prints a key nor a line of a file: only paths and counts. A file's fingerprint is the SHA-256 of its non-blank
lines, each stripped — the same keys rewritten without their final newline (as Dedibox does) are the same file.
NOT WATCHED, said: the keys of an account whose home is outside /root and /home (system users such as `oi-mainnet`,
whose home is Mainnet's data, out of this check's reach), and /etc/passwd — writing either already takes root.
`OI_SSH_ROOT` (tests only) puts the machine's files under another root. Standard library only, no network.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys

#: THE FILES sshd ACCEPTS A KEY BY (its default AuthorizedKeysFile: .ssh/authorized_keys and .ssh/authorized_keys2), for
#: root and the second door (oi-rescue) by name — absent is a state, so that a file created is a change — and for every
#: home by pattern (an account added with a key); its settings, which could point it elsewhere or open passwords
NAMED = ("/root/.ssh/authorized_keys", "/root/.ssh/authorized_keys2",
         "/home/oi-rescue/.ssh/authorized_keys", "/home/oi-rescue/.ssh/authorized_keys2", "/etc/ssh/sshd_config")
PATTERNS = ("/home/*/.ssh/authorized_keys", "/home/*/.ssh/authorized_keys2", "/etc/ssh/sshd_config.d/*")
ABSENT, UNREAD = "absent", "unread"


def _root() -> str:
    return os.environ.get("OI_SSH_ROOT", "").rstrip("/")


def fingerprint(path: str) -> str:
    """sha256:<hex> of the file's non-blank stripped lines; `absent`; `unread` (any other failure to read it)."""
    try:
        with open(path, "rb") as f:
            lines = [x.strip() for x in f.read().splitlines()]
    except FileNotFoundError:
        return ABSENT
    except OSError:
        return UNREAD
    return "sha256:" + hashlib.sha256(b"\n".join(x for x in lines if x)).hexdigest()


def watched() -> dict:
    """{path as the machine names it: fingerprint} of every file watched now."""
    root = _root()
    paths = set(NAMED)
    for pattern in PATTERNS:
        paths.update(p[len(root):] for p in glob.glob(root + pattern))
    return {p: fingerprint(root + p) for p in sorted(paths)}


def differences(pinned: dict, now: dict) -> list:
    """The paths whose fingerprint differs, a file absent on one side read as `absent`."""
    return [p for p in sorted(set(pinned) | set(now)) if pinned.get(p, ABSENT) != now.get(p, ABSENT)]


def pin(target: str) -> int:
    now = watched()
    unread = [p for p, f in now.items() if f == UNREAD]
    if unread:
        for p in unread:
            print(f"keys unread: {p}", file=sys.stderr)
        print("not pinned: a file watched is unread", file=sys.stderr)
        return 1
    tmp = f"{target}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(now, f, indent=1, sort_keys=True)
        f.write("\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, target)
    print(f"keys pinned: {sum(f != ABSENT for f in now.values())} file(s) present of {len(now)} watched", flush=True)
    return 0


def check(target: str) -> int:
    try:
        with open(target) as f:
            pinned = json.load(f)
        if not isinstance(pinned, dict):
            raise ValueError("not a mapping")
    except (OSError, ValueError) as exc:
        print(f"keys unread: no pin readable at {target} ({type(exc).__name__})", file=sys.stderr)
        return 1
    changed = differences(pinned, watched())
    if changed:
        for p in changed:
            print(f"keys changed: {p}", file=sys.stderr)
        print(f"keys changed: {len(changed)} file(s) differ from the pin — once understood, "
              "`deploy/mainnet-env.sh keys` pins them again", file=sys.stderr)
        return 1
    print(f"keys unchanged: {len(pinned)} file(s) watched", flush=True)
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] not in ("pin", "check"):
        print("usage: ssh_keys.py pin|check <pin file>", file=sys.stderr)
        return 2
    return pin(argv[1]) if argv[0] == "pin" else check(argv[1])


if __name__ == "__main__":
    raise SystemExit(main())
