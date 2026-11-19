#!/usr/bin/env python3
"""THE TESTNET SWITCH'S PREFLIGHT — `57-beta-mainnet-cadrage/BASCULE-TESTNET.md` §3, « Préalables »: it refuses unless
every precondition of the switch holds, read now. Run by `deploy/switch-to-session.sh` before `apply`, as root on the VPS:

    .venv/bin/python scripts/machine/switch_preflight.py --backup FILE

What it reads, nothing else: Hyperliquid Testnet's public `/info` for the operator's address (no key, no signature),
the trader's state file for the account it names, the operator file if one is there, the backup archive (restored into a
scratch folder, every digest checked, then removed), the committed settings and units. It writes nothing outside that
scratch folder and sends nothing.

The preconditions, each said `ok` or `REFUSED`:
  1. operator   the address deploy/session/operator.json names is the trader's account (its history is his, lot P2), and
                an operator file already on the VPS names the same one;
  2. flat       no position and no open order on any perp dex of Hyperliquid Testnet (Hyperliquid's own and HIP-3);
  3. mode       the account's mode (`userAbstraction`) one the relay's free margin reads: unified (« unifiedAccount »,
                its spot USDC) or standard (« disabled », « default », its perps `withdrawable`). His existing account is
                served as it is, never switched (Vincent, 2026-11-19); portfolio margin, DEX abstraction or a mode
                unread or unknown is refused;
  4. agent      a named agent slot for `openinterests`: ours already listed (an approval under the same name replaces
                it), or fewer named agents alive than Hyperliquid's limit;
  5. backup     an archive of the state (`state_backup.py archive`), made within the last two hours, that restores;
  6. desk       the decisions service's own Python imports eth_account, eth_utils and the pinned SDK's signing;
  7. settings   the switch's settings pass the code's own checks: one account mode, the public origin, the signer's
                origin apart from it on the port its unit serves (M3), trading on the units' network (I4).

Exit 0 every precondition holds, 1 at least one refused, 2 bad arguments."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(Path(__file__).resolve().parent)]

ROOT = Path("/var/lib/openinterests/momentum-breakout")
NET = "testnet"
#: HYPERLIQUID'S LIMIT OF NAMED AGENTS PER MAIN ACCOUNT (its API page: one unnamed and three named) — not stated in the
#: developer documentation read on 2026-11-19; the approval's own answer stays the last word, this check only warns early
NAMED_MAX = 3
#: A BACKUP OLDER THAN THIS IS NOT THE SWITCH'S
BACKUP_MAX_S = 2 * 3600
#: WHAT THE DECISIONS SERVICE MUST IMPORT in « session » mode with trading (routes.signin, agent.recover, relay)
DESK_IMPORTS = "import eth_account, eth_utils, hyperliquid.utils.signing"
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")


def public_info(body: dict, *, pause_s: float = 0.2):
    """One read of Hyperliquid Testnet's public `/info` — paced: the flat check reads every dex."""
    from openinterests.research.machine.hl_transport import ENDPOINTS
    time.sleep(pause_s)
    req = urllib.request.Request(ENDPOINTS[NET] + "/info", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as answer:
        return json.load(answer)


def read_settings(path: Path) -> dict:
    """`KEY=VALUE` lines of an environment file, as systemd reads this one (no quotes, no expansion)."""
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, sep, value = line.partition("=")
            if not sep:
                raise ValueError(f"{path}: {line!r} is not KEY=VALUE")
            out[key.strip()] = value.strip()
    return out


def unit_setting(unit: Path, pattern: str) -> "str | None":
    m = re.search(pattern, unit.read_text(), re.M)
    return m.group(1) if m else None


def check_operator(address: str, root: Path) -> str:
    from openinterests.research.momentum_breakout import account_files
    if not _ADDRESS.fullmatch(address):
        raise Refused(f"{address!r} is not an address in lower case")
    trader = (account_files.configured(root, NET) or "").lower()
    if trader != address:
        raise Refused(f"the trader's account is {trader or 'unread'}, not {address}: his history would not be his")
    there = root / account_files.OPERATOR
    if there.exists():
        try:
            named = json.loads(there.read_text()).get("address", "")
        except (OSError, ValueError, AttributeError):
            raise Refused(f"{there} is there and unreadable") from None
        if str(named).lower() != address:
            raise Refused(f"{there} names {named}, not {address}")
        return f"{address}, the trader's account; {there.name} already names it"
    return f"{address}, the trader's account; {there.name} to be written"


def _listed(got, what: str) -> list:
    """A list as Hyperliquid answers it — anything else unread: UNKNOWN IS NEVER FLAT (Codex review of a10e4ef7)."""
    if not isinstance(got, list):
        raise Refused(f"{what} unread ({type(got).__name__}): the account is not known to be flat")
    return got


def check_flat(address: str, info) -> str:
    dexes = [""] + [d["name"] for d in _listed(info({"type": "perpDexs"}), "perpDexs")
                    if isinstance(d, dict) and d.get("name")]
    held, resting = [], []
    for dex in dexes:
        state = info({"type": "clearinghouseState", "user": address, "dex": dex})
        rows = _listed(state.get("assetPositions") if isinstance(state, dict) else None, f"clearinghouseState {dex!r}")
        held += [p["position"]["coin"] for p in rows if float(p["position"]["szi"]) != 0]
        resting += [o.get("coin") for o in _listed(info({"type": "frontendOpenOrders", "user": address, "dex": dex}),
                                                   f"frontendOpenOrders {dex!r}")]
    if held or resting:
        raise Refused(f"positions {sorted(held)}, open orders {sorted(set(resting))} — close them first")
    return f"no position, no open order on {len(dexes)} perp dex(es)"


#: THE ACCOUNT MODES SERVED, AS `userAbstraction` NAMES THEM: those `orders/relay.py` `free()` reads its free margin in
#: (unified: the spot USDC; standard: the perps `withdrawable`). Any other — portfolio margin, DEX abstraction, a value
#: unknown — is refused: an unknown mode is never accepted. The relay's own list (`margin.SERVED_MODES`), never a copy.
from openinterests.research.momentum_breakout.margin import SERVED_MODES  # noqa: E402


def check_mode(address: str, info) -> str:
    mode = info({"type": "userAbstraction", "user": address})
    if not isinstance(mode, str) or mode not in SERVED_MODES:
        raise Refused(f"the account's mode reads {mode!r}: only unified or standard is served "
                      "(portfolio margin, DEX abstraction or an unknown mode is not); nothing changes it automatically")
    return f"{SERVED_MODES[mode]} ({mode}), served as it is"


def check_agent(address: str, info, now_ms: int) -> str:
    from openinterests.account import agent as A
    alive = [a for a in _listed(info({"type": "extraAgents", "user": address}), "extraAgents")
             if isinstance(a, dict) and (not isinstance(a.get("validUntil"), int) or a["validUntil"] > now_ms)]
    names = [str(a.get("name") or "").split(" valid_until ", 1)[0] for a in alive]
    if A.NAME in names:
        return f"`{A.NAME}` already listed: its approval will replace it"
    named = [n for n in names if n]
    if len(named) >= NAMED_MAX:
        raise Refused(f"{len(named)} named agents alive ({', '.join(named)}): Vincent removes one in Hyperliquid "
                      "Testnet's app, page API, before « Enable trading »")
    return f"{len(named)} named agent(s) alive ({', '.join(named) or 'none'}): a slot is free for `{A.NAME}`"


def check_backup(archive: "Path | None", now_s: float) -> str:
    import state_backup
    if archive is None or not archive.is_file():
        raise Refused(f"no backup archive at {archive}")
    age = now_s - archive.stat().st_mtime
    if age > BACKUP_MAX_S:
        raise Refused(f"{archive} is {age / 3600:.1f} h old: make it again")
    scratch = Path(tempfile.mkdtemp(prefix="oi-switch-restore-"))
    try:
        manifest = state_backup.restore_archive(archive, scratch / "state")
    except Exception as exc:                                         # noqa: BLE001 — a damaged archive, in any form
        raise Refused(f"{archive} does not restore: {type(exc).__name__}: {exc}") from None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    state = f"momentum-breakout/{NET}/state.json"
    if state not in manifest["files"]:
        raise Refused(f"{archive} holds no {state}: not the production state")
    return f"{archive.name}, {len(manifest['files'])} files, restored and every digest checked"


def check_desk(python: str) -> str:
    try:
        done = subprocess.run([python, "-c", DESK_IMPORTS], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"{python} does not run: {type(exc).__name__}") from None
    if done.returncode:
        raise Refused(f"{python} cannot {DESK_IMPORTS!r}: {(done.stderr.strip().splitlines() or ['?'])[-1]} — "
                      "`deploy/switch-to-session.sh prepare` installs deploy/desk-requirements.txt")
    return f"{python} imports eth_account, eth_utils and the SDK's signing"


@contextmanager
def _environ(env: dict):
    kept = dict(os.environ)
    os.environ.clear()
    os.environ.update(env)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(kept)


def check_settings(settings: dict, network: "str | None", port: "str | None") -> str:
    import signer_server
    from openinterests.account import request
    env = {**settings, "OI_NETWORK": network or ""}
    try:
        with _environ(env):
            if request.mode() != request.SESSION or not request.no_trader():
                raise Refused("the settings do not say « session » mode without a trader")
            app, own = signer_server.settings(int(port or 0), env)
    except ValueError as exc:
        raise Refused(str(exc)) from None
    return f"session, no trader; app {app}, signer {own} on 127.0.0.1:{port}; trading on {network}"


CHECKS = ("operator", "flat", "mode", "agent", "backup", "desk", "settings")


class Refused(Exception):
    """A precondition that does not hold, said in its words."""


def run(checks) -> int:
    refused = 0
    for name, check in checks:
        try:
            print(f"ok       {name}: {check()}", flush=True)
        except Refused as exc:
            refused += 1
            print(f"REFUSED  {name}: {exc}", flush=True)
        except Exception as exc:                                     # noqa: BLE001 — unread is never « holds »
            refused += 1
            print(f"REFUSED  {name}: unread ({type(exc).__name__}: {exc})", flush=True)
    print("preflight: every precondition holds" if not refused else f"preflight: {refused} refused — no switch")
    return 1 if refused else 0


def main(argv=None, *, info=public_info, clock=time.time) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--backup", type=Path, help="the archive state_backup.py made for the switch")
    a.add_argument("--root", type=Path, default=ROOT)
    a.add_argument("--deploy", type=Path, default=REPO / "deploy")
    #: ONE CHECK AGAIN (`apply` reads « flat » once more after the trader stopped)
    a.add_argument("--only", choices=CHECKS)
    o = a.parse_args(argv)
    session = o.deploy / "session"
    approval, signer_unit = o.deploy / "openinterests-approval.service", o.deploy / "openinterests-signer.service"
    try:
        address = str(json.loads((session / "operator.json").read_text())["address"])
        settings = read_settings(session / "session.env")
        network = unit_setting(approval, r"^Environment=OI_NETWORK=(\S+)$")
        python = unit_setting(approval, r"^ExecStart=(\S+)")
        port = unit_setting(signer_unit, r"^ExecStart=.*--port (\d+)$")
    except (OSError, ValueError, KeyError) as exc:
        print(f"preflight: the committed switch is unreadable ({exc})")
        return 2
    return run([(name, check) for name, check in [
        ("operator", lambda: check_operator(address, o.root)),
        ("flat", lambda: check_flat(address, info)),
        ("mode", lambda: check_mode(address, info)),
        ("agent", lambda: check_agent(address, info, int(clock() * 1000))),
        ("backup", lambda: check_backup(o.backup, clock())),
        ("desk", lambda: check_desk(python)),
        ("settings", lambda: check_settings(settings, network, port)),
    ] if o.only in (None, name)])


if __name__ == "__main__":
    raise SystemExit(main())
