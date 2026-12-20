"""THE MAINNET READS A SESSION MAKES, JUDGED THEN RUN, AND NOTHING ELSE (adversarial and security reviews of #1750).

The guardrails of the agent's own work (`pr_says.BY_FRAMING`: the session's message, the day's digest…) run at each
session's start, where no hook judges what they run. They reach Mainnet only through this module, held in the core
(`pr_says.GATE`): one `cat` of exact files under the folders below, judged by the Mainnet guard first
(`mainnet_guard.reason`, the Bash hook's own classifier), refused otherwise. `tests/test_harness_rules.py` holds that
no `BY_FRAMING` file names the machine or builds an ssh command itself.

    import mainnet_reads
    got = mainnet_reads.cat([path, ...], quiet=True, connect=4, timeout=8)   # a CompletedProcess, or Refused raised
"""
from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path

#: THE DELIVERIES' ACCESS KIT ON THIS MAC (`scripts/deliver.py`'s own)
SSH_CONFIG = Path.home() / ".cache" / "openinterests" / "mainnet-gestes" / "acces" / "ssh_config"
#: THE ONLY FOLDERS A SESSION READS ON MAINNET: spotting's run lines, each account's month ends, the pre-order review's
#: week and month files (the night's, AD-81)
ALLOWED = ("/var/lib/openinterests-mainnet/momentum-breakout/spotting/",
           "/var/lib/openinterests-mainnet/momentum-breakout/mainnet/accounts/",
           "/var/lib/openinterests-mainnet/momentum-breakout/mainnet/coach/")
#: AN EXACT PATH: no glob, no space, no quote, no variable, no `..`
EXACT = re.compile(r"/[A-Za-z0-9_./-]+")


class Refused(Exception):
    """A read outside the allowed folders, or one the Mainnet guard would ask Vincent for: never run."""


def argv(paths: list, quiet: bool = False, connect: int = 4, config: Path = SSH_CONFIG) -> list:
    """The ssh command of one `cat` of `paths`, each exact and under ALLOWED; `quiet` keeps a missing file silent."""
    if not paths:
        raise Refused("no path to read")
    for p in paths:
        if not (EXACT.fullmatch(p) and p.startswith(ALLOWED) and "/../" not in p and not p.endswith("/..")):
            raise Refused(f"{p!r} is not an exact file under the folders a session reads")
    #: QUIET: one remote line whose missing files say nothing; otherwise `cat` and each path, its errors on stderr
    remote = ["cat " + " ".join(paths) + " 2>/dev/null; true"] if quiet else ["cat", *paths]
    return ["ssh", "-F", str(config), "-o", "BatchMode=yes", "-o", f"ConnectTimeout={int(connect)}", "mnew", *remote]


def command(paths: list, quiet: bool = False, connect: int = 4, config: Path = SSH_CONFIG) -> str:
    """The same command as one line, as the guard reads it."""
    return " ".join(shlex.quote(a) for a in argv(paths, quiet, connect, config))


def judge(line: str) -> "str | None":
    """The Mainnet guard's reason to ask Vincent, or None; a guard that cannot judge asks (fails closed)."""
    try:
        import mainnet_guard
        return mainnet_guard.reason(line)
    except Exception as exc:                                # noqa: BLE001 — fails closed, as the hook does
        return f"the Mainnet guard could not judge this command ({type(exc).__name__})"


def cat(paths: list, *, quiet: bool = False, connect: int = 4, timeout: float = 8, config: Path = SSH_CONFIG,
        run=None, judged=None) -> subprocess.CompletedProcess:
    """One `cat` of `paths` on Mainnet, judged first (`judged`, the guard by default), then run (`run`, subprocess.run
    by default; the tests give both). Refused raised when the paths or the guard refuse it; subprocess's own errors
    (TimeoutExpired, OSError) pass through."""
    if run is None and judged is not None:
        raise Refused("a judge other than the Mainnet guard is given only with a runner (the tests)")
    args = argv(paths, quiet, connect, config)
    why = (judged or judge)(" ".join(shlex.quote(a) for a in args))
    if why:
        raise Refused(f"the Mainnet guard asks: {why}")
    return (run or subprocess.run)(args, capture_output=True, text=True, timeout=timeout)
