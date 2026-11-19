#!/usr/bin/env python3
"""THE CONNECT WINDOW ON THIS MAC, IN « SESSION » MODE (plan A5, lot L2, §3.2: the trial with real wallets).

    ~/.cache/openinterests/venv-wallet/bin/python scripts/wallet/serve_local.py [--port 8786]

then http://localhost:8786/ in a browser holding the wallets — `localhost`, never 127.0.0.1: the wallet signs for the
host OI_PUBLIC_ORIGIN names, and the sign-in refuses any other.

What it serves, nothing else: a SYNTHETIC day (the test scene of 2026-11-14: Markets, Ideas, Library rendered for
nobody), in a scratch folder emptied at each start (`--data`, default ~/.cache/openinterests/wallet-session) — no VPS
data, no account folder, no session, no key, no env file of production is read or copied. The decisions service is
the real one's web desk with nothing behind it (no trader, no order possible: every trader's route answers 401/403);
its sign-in routes are the real ones (`openinterests.account.routes`), the signature recovered by `eth_account` — the
Python of this command must have it (`eth-account==0.13.7`, `eth-utils==5.3.1`, as deploy/probe-requirements.txt):

    uv venv --python 3.12 ~/.cache/openinterests/venv-wallet
    VIRTUAL_ENV=~/.cache/openinterests/venv-wallet uv pip install eth-account==0.13.7 eth-utils==5.3.1

The dashboard's server, the shipped one, serves the pages and forwards /api/ to it. Ctrl-C stops both.

`--trading` (trading plan, lot L1, the Testnet scene): « Enable trading » on an asset's page, AVAX. The desk is the
asset page's test scene (`tests/test_asset_page.scene`: its trader a double, never an account of anyone), so that a
wallet signing in is another account: its ticket says « Enable trading ». The signer is served on its own origin
(`--signer`, http://localhost:8785); the approval and the signed actions go to Hyperliquid TESTNET, nothing else
(`OI_TRADING=testnet`). Lot L2: « Place order » and « Close position » on that wallet's account, Testnet's prices read
for the ticket, an entry above `GO_USD` refused. This Python then needs the pinned SDK as well, for the agent's signature
checked at the relay:

    VIRTUAL_ENV=~/.cache/openinterests/venv-wallet uv pip install --no-deps -r deploy/probe-requirements.txt"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(REPO)]
#: THE SERVICE'S TRADER: an address of no one (the bench's kind), so that no account signing in is ever the trader
NOBODY = "0x" + "0" * 39 + "9"
#: AN ENTRY'S VALUE AT MOST, IN THE TRADING SCENE (Vincent's GO of 2026-11-18: $20 an order on Testnet)
GO_USD = 20


#: WHAT A RESTART OF THE TRADING SCENE KEEPS (lot L2 after L1): the sessions, each account's trading state — its agent
#: approved, its nonces, its entries journaled — AND ITS PROFILE (scene S-A rehearsal, 2026-11-19: its risk lost at each
#: restart, « Set my risk » asked again)
KEPT = ("account-sessions.json", "trading.json", "profile.json")


def keep(data: Path) -> dict:
    """`{path: bytes}` of the files a restart keeps (`KEPT`), wherever they are under `data`."""
    return {p: p.read_bytes() for n in KEPT for p in data.rglob(n)}


def refuse_machine() -> None:
    for p in ("/etc/openinterests", "/var/lib/openinterests"):
        if Path(p).exists():
            raise SystemExit(f"serve_local: refused — this machine holds {p}: production, never a trial")


def prepare(data: Path, origin: str) -> Path:
    """The scratch folder, emptied, the synthetic day in it and its pages rendered; returns the site's folder."""
    from openinterests.market import capture
    from openinterests.account import files as account_files
    from openinterests.research.momentum_breakout import columns, network, ui
    from openinterests.research.strategies import pages as spages
    from tests.test_strategies_ideas_page import NOW, real_day
    if data.exists():
        shutil.rmtree(data)
    root, site = data / "momentum", data / "site"
    root.mkdir(parents=True)
    site.mkdir()
    (root / network.current()).mkdir(parents=True, exist_ok=True)
    (root / network.current() / "state.json").write_text(json.dumps({"account": NOBODY}))
    with account_files.account(NOBODY):                     # the scene's files are the service's trader's
        real_day(root)
    cap = capture.latest(root, now_ms=NOW)
    with account_files.common():
        files = ui.pages([], capture=cap, now_ms=NOW, held={}, config=columns.default(), common=True)
    from openinterests.research.momentum_breakout import chart
    files[chart.LIBRARY_FILE] = chart.library()                 # the chart's library, as `common_pages` serves it (#1416)
    with account_files.account(NOBODY):                     # Ideas and Library: the trader no one, nothing personal
        files.update(spages.render(root, now_ms=NOW))
    for rel, text in files.items():
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(text)
    return site


def trading_desk(data: Path, coin: "str | None" = None):
    """THE DESK OF THE TRADING SCENE: the asset page's test scene, AVAX at 10.5, its trader a double. `coin` (lot H3, a
    builder's market only Testnet lists, `scpe:SHAU`): added to the scene's markets as Testnet states it now — its page
    served beside AVAX's (Markets' capture is Mainnet's: no HIP-3 market of both networks has a book on Testnet)."""
    from openinterests.market import capture
    from openinterests.orders import relay
    from openinterests.account import files as account_files
    from tests.momentum_testnet_double import ACCOUNT
    from tests.test_asset_page import scene
    with account_files.account(ACCOUNT):
        s = scene(data / "asset")
    cap = capture.latest(s.root, now_ms=s.now_ms())
    #: THE SCENE ON THIS MAC'S CLOCK (scene S-A rehearsal, 2026-11-19: its clock stood at the scene's instant — the
    #: account's fills read once a minute by that clock were never read again, a HIP-3 close never journaled; the
    #: journal's funding never read past an exit of today): its markets' capture taken again now, its clock following
    #: the Mac's — as the product's one clock
    real_time(s)
    if coin:
        meta, ctxs = relay.Hyperliquid("testnet").info({"type": "metaAndAssetCtxs", "dex": relay.dex_of(coin)})
        c = next(c for m, c in zip(meta["universe"], ctxs) if m["name"] == coin)
        cap = dict(cap, ctx=dict(cap["ctx"], **{coin: [str(c[k]) for k in capture.FIELDS]}),
                   prev_day=dict(cap.get("prev_day") or {}, **{coin: str(c["prevDayPx"])}))
    capture.append(s.root, dict(cap, t_ms=s.now_ms()))
    return s.desk


def real_time(s) -> None:
    """THE SCENE'S CLOCK, THE MAC'S: set now, then every half second, by a thread of its own."""
    import threading
    sc = s.tn.sc

    def follow():
        while True:
            sc.t = int(time.time())
            time.sleep(0.5)
    sc.t = int(time.time())
    threading.Thread(target=follow, name="scene-clock", daemon=True).start()


def proposed_prices(root, port: int) -> int:
    """THE PROPOSED PRICES OF THE TICKET'S AND THE POSITION'S WINDOWS (scene S-A rehearsal, 2026-11-19: Stop and Target
    said « Not read » under their price — no strategy editor behind `/api/strategies/`): the editor's own route
    (`manual_assist.assisted`, the product's), on the scene's files and Testnet's public reads, in a thread; its port."""
    import threading
    from http.server import ThreadingHTTPServer
    from openinterests.orders import relay
    from openinterests.research.strategies import editor as ed, manual_assist
    editor = ed.handler(ed.Editor(Path(root)), assisted=manual_assist.assisted(Path(root),
                                                                           post=relay.Hyperliquid("testnet").info))

    class Assisted(editor):
        """THAT ROUTE ALONE (Codex code review of f4a1bb54): every other answered as without an editor — 502, the
        dashboard then serving the scene's own Strategies pages, rendered at start (`prepare`)."""
        def do_GET(self):
            self._send(502, {"say": "The strategy editor is not running."})

        def do_POST(self):
            if self.path.split("?")[0] != "/api/strategies/assisted":
                return self.do_GET()
            return super().do_POST()
    server = ThreadingHTTPServer(("127.0.0.1", port), Assisted)
    threading.Thread(target=server.serve_forever, name="proposed-prices", daemon=True).start()
    return port


def desk(data: Path):
    """THE DESK OF THE TRIAL: the real one's web desk over nothing (no trader, no order possible), its approval folder
    made, and the clock its pages read (« Set my risk », 2026-11-17 session: the double had none) — this Mac's."""
    from openinterests.research.momentum_breakout import web_decide as W
    d = W.Desk.__new__(W.Desk)
    d.service = types.SimpleNamespace(_momentum=data / "momentum", _approval_dir=data / "approval")
    d.clock = time.time
    (data / "approval").mkdir(parents=True, exist_ok=True)
    return d


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    #: NEVER 8787, 8788: the SSH tunnel to the VPS listens there
    a.add_argument("--port", type=int, default=8786)
    a.add_argument("--api", type=int, default=8796)
    a.add_argument("--data", default=str(Path.home() / ".cache/openinterests/wallet-session"))
    a.add_argument("--trading", action="store_true", help="the trading scene, Testnet (lot L1)")
    a.add_argument("--signer", type=int, default=8785)
    a.add_argument("--coin", help="a builder's market added to the trading scene, e.g. scpe:SHAU (lot H3)")
    o = a.parse_args(argv)
    refuse_machine()
    origin = f"http://localhost:{o.port}"
    data = Path(o.data).expanduser()
    #: THE BETA'S NETWORK FOR THE PAGES (no network line in the account menu, mockup 18): public prices read, nothing else;
    #: THE TRADING SCENE'S, TESTNET: its pages say so, its signed actions go there and nowhere else
    os.environ.update({"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin,
                       "OI_NETWORK": "testnet" if o.trading else "mainnet",
                       "OI_SESSION_STORE": str(data / "account-sessions.json")})
    if o.trading:
        os.environ.update({"OI_TRADING": "testnet", "OI_SIGNER_ORIGIN": f"http://localhost:{o.signer}"})
    #: THE TRADING SCENES FOLLOW ONE ANOTHER (`KEPT`, as the product keeps them); everything else of the day made anew
    kept = keep(data) if o.trading and data.exists() else {}
    site = prepare(data, origin)
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    from openinterests.research.momentum_breakout import web_decide as W
    if o.trading:
        from openinterests.orders import signer
        signer.serve(o.signer, origin)
    d = trading_desk(data, o.coin) if o.trading else desk(data)
    if o.trading:
        from openinterests.orders import relay
        #: LOT L2 ORDERS ON TESTNET FOR REAL: the ticket's price, book and margin read there, never the scene's (AVAX at
        #: 10.5) — Markets and the chart stay the synthetic day
        d.service._reader = relay.Hyperliquid("testnet").info
        for p, b in kept.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
    server = W.serve(d, o.api)                                  # no start without its origins, eth_account
    strategies = 9                                              # nothing listens there: none of the editor's routes
    if o.trading:
        d.trading.cap_usd = GO_USD
        strategies = proposed_prices(d.service._momentum, o.api + 1)
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(o.port), "--api", str(o.api), "--strategies", str(strategies)],
                            env=os.environ.copy())
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    time.sleep(1)
    print(f"\nready: {origin}/   (Ctrl-C to stop)\n", flush=True)
    try:
        dash.wait()
    except KeyboardInterrupt:
        pass
    finally:
        dash.terminate()
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
