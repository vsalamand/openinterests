#!/usr/bin/env python3
"""THE SERVICE UNDER TEST OF THE SIMULATED LOAD (beta Mainnet mandate §11.3.4): the decisions service's web desk as the
trading scene serves it on this Mac (`scripts/wallet/serve_local.py --trading`) — the real `web_decide` server in
« session » mode, the real sign-in routes, the real relay (`orders.relay.Trading`) and the asset page's desk —, its
Hyperliquid the fake (`hlsim.py`) and nothing else: the bench's guard (`guard.py`) is installed FIRST, so that every
request to an outside host goes to the fake and no connection leaves loopback.

    python3 scripts/load/serve.py --data <dir> --api 8796 --fake 8799 [--crypto real|table] [--keep]

`--keep` starts again on the data a former start left (a restart: nothing made anew). `--crypto table`: the three
recoveries (sign-in, approval, agent) are the bench's stand-in (`hlsim.Signatures`), for a Python without the pinned
Ethereum libraries — never the product's. The trader of the scene is a test double, an address of no one."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def guard(data: Path, fake_port: int) -> None:
    """The bench's guard, before anything else is imported: loopback only, the outside sent to the fake."""
    (data / "registry").mkdir(parents=True, exist_ok=True)
    os.environ.update({"OI_BENCH_ROOT": str(data), "OI_BENCH_UNIT": "service", "OI_BENCH_FAKE_PORT": str(fake_port)})
    sys.path.insert(0, str(HERE))
    import guard  # noqa: F401 — installs itself on import, OI_BENCH_ROOT set


def table_crypto(desk) -> None:
    """The bench's recoveries (`hlsim.Signatures`, mode `table`), set on this process's objects only."""
    import hlsim
    from openinterests.account import siwe

    def recover_message(message, signature):
        if not isinstance(signature, str) or len(signature) != 132:
            raise siwe.Refused("signature")
        raw = bytes.fromhex(signature[2:])
        r, s = int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:64], "big")
        address = "0x" + f"{s:040x}"
        digest = hashlib.sha256(message.encode()).digest()
        if r != hlsim.Signatures.table_r(digest, address):
            raise siwe.Refused("signature")
        return address
    desk.signin._recover = recover_message
    desk.signin._checksum = lambda address: address
    sig = hlsim.Signatures("table")
    desk.trading._recover_typed = lambda typed, s: sig._table(hlsim.Signatures.typed_digest(typed), s) or ""
    desk.trading._recover_l1 = lambda p, s: sig._table(hlsim.Signatures.l1_digest(p["action"], p["nonce"], p["end"]),
                                                       s) or ""


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--data", required=True)
    a.add_argument("--api", type=int, default=8796)
    a.add_argument("--fake", type=int, default=8799)
    a.add_argument("--signer", type=int, default=8785)
    a.add_argument("--crypto", default="real", choices=("real", "table"))
    a.add_argument("--keep", action="store_true")
    a.add_argument("--read-minute", type=int, default=0,
                   help="the service's read budget's minute (`orders.budget.MINUTE`), lifted while the bench sets up")
    o = a.parse_args(argv)
    data = Path(o.data).resolve()
    data.mkdir(parents=True, exist_ok=True)
    guard(data, o.fake)
    sys.path[:0] = [str(REPO / "src"), str(REPO), str(REPO / "scripts" / "wallet")]
    origin = f"http://localhost:{o.api}"
    os.environ.update({"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin, "OI_NETWORK": "testnet",
                       "OI_SESSION_STORE": str(data / "account-sessions.json"), "OI_TRADING": "testnet",
                       "OI_SIGNER_ORIGIN": f"http://localhost:{o.signer}"})
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s",
                        filename=str(data / "service.log"))
    import serve_local as SL
    from openinterests.app import web_decide as W
    if o.read_minute:
        from openinterests.orders import budget
        budget.MINUTE = o.read_minute
    from openinterests.orders import relay
    SL.refuse_machine()
    t0 = time.perf_counter()
    #: A RESTART KEEPS THE DISK (`--keep`): the scene's own files are made anew beside the former ones — its test
    #: double cannot be built twice in one folder —, and every simulated account's folder (its trading state, sequence,
    #: nonces, Profile, preparations) moved into the new root as it was: what a restart of the product finds on its disk
    former = json.loads((data / "service.json").read_text())["root"] if o.keep else None
    d = SL.trading_desk(data / f"start-{int(time.time() * 1000)}")
    if former:
        import shutil
        old, new = Path(former) / "testnet" / "accounts", Path(d.service._momentum) / "testnet" / "accounts"
        new.mkdir(parents=True, exist_ok=True)
        for acc in old.iterdir() if old.is_dir() else ():
            if not (new / acc.name).exists():
                shutil.move(str(acc), str(new / acc.name))
    #: THE TICKET'S PRICE, BOOK AND MARGIN READ AT « HYPERLIQUID » — the fake, through the guard
    d.service._reader = relay.Hyperliquid("testnet").info
    if o.crypto == "table":
        from openinterests.account import routes, siwe
        d.signin = siwe.SignIn(domain=origin.split("://", 1)[1], uri=origin, chain_ids=routes.CHAINS,
                               nonces=siwe.Nonces())
    server = W.serve(d, o.api)
    if o.crypto == "table":
        table_crypto(d)
    (data / "service.json").write_text(json.dumps({"pid": os.getpid(), "api": o.api, "origin": origin,
                                                   "signer": f"http://localhost:{o.signer}",
                                                   "ready_s": round(time.perf_counter() - t0, 2),
                                                   "root": str(d.service._momentum)}))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    import resource
    import threading

    def memory():
        """THE PROCESS'S PEAK RESIDENT MEMORY, by itself (`ru_maxrss`: bytes on macOS, KiB on Linux) and its threads,
        every second — macOS's `ps` RSS falls when its compressor takes pages, never a peak."""
        unit = 1 if sys.platform == "darwin" else 1024
        while True:
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
            try:
                (data / "memory.json").write_text(json.dumps({"maxrss_mb": round(peak / 2 ** 20, 1),
                                                              "threads": threading.active_count(), "t": time.time()}))
            except OSError:
                pass                                        # the disk full: the measure waits, the service goes on
            time.sleep(1)
    threading.Thread(target=memory, name="load-memory", daemon=True).start()
    print(f"ready {origin}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
