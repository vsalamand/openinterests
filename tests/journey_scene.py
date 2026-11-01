"""THE FOUR JOURNEYS' TEST SCENE, SERVED (review of the four journeys relayed by Vincent, 2026-10-29): the real pages
(`pages.render_live`) and the real decision desk (`web_decide`) over the prepared entry's path scene
(`tests/prepared_entry_scene.py`), with an immediate entry added — four journeys walked in a browser, as Vincent walks
them: an immediate entry (COIND), a limit from Confirm (A, COINB), an authorisation then at once (B, COINA), an
authorisation then a limit (C, COINC).

A TEST SCENE, AND SAID SO: the exchange, the Mainnet reads and Telegram are the suite's doubles; every page carries the
label « TEST SCENE »; no network (run under the suite's sealed `urlopen`), no Telegram token, no order, no key. The
market moves only by the scene's own events (`/scene/…`): the trader's pass, the trigger's close, a fill.

    OI_JOURNEY_SCENE_PORT=8930 pytest tests/test_journey_scene.py -k serve -s     # then open http://127.0.0.1:8930/

The Telegram double's messages, in their order, edits applied, with their buttons: /scene/telegram."""
from __future__ import annotations

import html
import http.client
import json
import threading
from decimal import Decimal as D
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

LABEL = ('<div id="oiscene" style="margin:24px 16px 40px;font:600 12px/1.6 system-ui,sans-serif;color:#0b0e13;'
         'background:#F0C541;padding:2px 10px;border-radius:6px;display:inline-block">'
         'TEST SCENE · Testnet doubles · no network</div>')
#: THE FOUR JOURNEYS AND THEIR MARKETS
COINS = {"immediate": "COIND", "A": "COINB", "B": "COINA", "C": "COINC"}


class JourneyScene:
    """The scene, its four recommendations proposed, its site rendered; events move it."""

    def __init__(self, tmp_path):
        from tests.prepared_entry_scene import scene
        s, a, b, c = scene(Path(tmp_path) / "abc")
        self.s, self.sc, self.lock = s, s.tn.sc, threading.RLock()
        self.sc.service._dashboard_url = "http://dash"   # the pages' address its messages link, as production's
        c = self._on_b(c)
        immediate = self._immediate(a)
        self.ids = {"immediate": immediate["id"], "A": a["id"], "B": b["id"], "C": c["id"]}
        self.site = Path(tmp_path) / "site"
        self.arrivals = []                               # the Telegram messages in their order: (who, id)
        self._hook()
        s.propose()
        self.desk = s.desk()
        self.render()

    def _on_b(self, c: dict) -> dict:
        """C, COHERENT FROM ITS WAIT TO ITS FILL (Vincent's review, 2026-10-29): its own version whose entry is a 1H close
        above B — sealed at Confirm at 3.50 — and a limit on that level, so its Why names the threshold it waits for;
        its 1H candles below 3.50 until its trigger's close above it (`hourly`). B keeps the mobile rule (6-candle high)."""
        import json as _json
        from openinterests.research import recommendations as recs
        from openinterests.research.momentum_breakout import trade_view
        from tests.in_service_scene import in_service
        from tests.test_prepared_entry_waiting_engine import b_level_doc
        sc = self.sc
        d = b_level_doc()
        d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
        st = {"id": "pullback-on-b", "name": "Pullback · close above B", "version": 1, "sha256": "cd" * 32}
        d.update(id=st["id"], name=st["name"], version=st["version"])
        (sc.root / "strategies" / st["id"]).mkdir(parents=True, exist_ok=True)
        (sc.root / "strategies" / st["id"] / "v1.json").write_text(_json.dumps(d))
        in_service(sc.root, st, document=d)
        old_id = c["id"]
        w = dict(c, id="pullback-on-b--COINC-cfgC-w", strategy=st,
                 waiting=dict(c["waiting"], words="1H close > B", level="3.50", sealed=True, kind="b", name="B", index=1,
                              origin_ms=sc.t * 1000 - 5 * 86_400_000))
        path = recs.path_of(sc.root, old_id)
        if path.exists():
            path.unlink()
        recs.write_waiting(sc.root, w)
        view = sc.root / recs.DIR / "watching.json"
        rows = _json.loads(view.read_text())["rows"]
        words = trade_view.wait_trigger({"wait": w["waiting"]})
        view.write_text(_json.dumps({"rows": [dict(r, waits=words, strategy=st["name"], strategy_id=st["id"])
                                              if r["coin"] == "COINC" else r for r in rows]}))
        self.triggered_ms, self.c_filled = None, False
        return w

    def hourly(self, coin: str) -> list:
        """THE SCENE'S 1H CANDLES OF `coin`, Hyperliquid's shape, up to the one forming now: C's below 3.50 until the close
        its trigger reads (3.52), then the candle forming around its order and its fills (low 3.50 once filled);
        another market's, none (its 1H chart says it has none)."""
        if coin != "COINC":
            return []
        H, now = 3_600_000, self.sc.t * 1000
        forming = now // H * H
        out = []
        for t in range(forming - 48 * H, forming + H, H):
            if self.triggered_ms is not None and t == self.triggered_ms - H:
                o, h, l, c = "3.47", "3.53", "3.46", "3.52"                       # the close above B: its trigger
            elif t == forming and self.triggered_ms is not None:
                mark = str(self.s.tn.book.marks["COINC"])
                o, h, l, c = "3.52", "3.58", "3.50" if self.c_filled else "3.52", mark
            else:
                k = (t // H) % 6
                o, c = str(D("3.40") + D(k) / 100), str(D("3.41") + D(k) / 100)
                h, l = str(D(c) + D("0.02")), str(D(o) - D("0.02"))
            out.append({"t": t, "T": t + H - 1, "s": coin, "i": "1h", "o": o, "h": h, "l": l, "c": c, "v": "1000", "n": 10})
        return out

    def _immediate(self, a: dict) -> dict:
        """An immediate entry of the same strategy on COIND: no order of its own — Confirm buys at once, within its
        worst price — beside the scene's three prepared ones."""
        from tests.test_parcours_common import _capture
        from openinterests.research.momentum_breakout import chart
        s, sc = self.s, self.sc
        s.tn.book.szd["COIND"], s.tn.book.marks["COIND"] = 0, D("3.45")
        if hasattr(s.tn.book, "max_leverage"):
            s.tn.book.max_leverage.setdefault("COIND", s.tn.book.max_leverage.get("COINB", 10))
        s.tn.main.mids["COIND"] = "3.45"
        _capture(sc.root, sc.t * 1000 - 30_000, COINA="3.45", COINB="3.45", COINC="3.45", COIND="3.45")
        close = (sc.t * 1000 // (4 * 3_600_000)) * (4 * 3_600_000)
        bars = [{"t": close - (60 - i) * 4 * 3_600_000, "o": "3.3", "h": "3.5", "l": "3.2", "c": str(D("3.3") + D(i) / 400)}
                for i in range(60)]
        chart.save_candles(sc.root, {x: bars for x in ("COINA", "COINB", "COINC", "COIND")}, close_ms=close)
        i = {k: v for k, v in a.items() if k != "order"}
        i.update(id=a["id"].replace("COINB", "COIND"), instrument="COIND")
        s.write(i)
        return i

    def _hook(self):
        """Every message in its order — the approval service's (lists, cards) and the trader's (its cycle) alike."""
        double, tn = self.sc.double, self.s.tn
        send, send_photo, trader = double.send_message, double.send_photo, tn._send

        def send_message(*a, **k):
            got = send(*a, **k)
            self.arrivals.append(("service", got["message_id"]))
            return got

        def photo(*a, **k):
            got = send_photo(*a, **k)
            self.arrivals.append(("service", got["message_id"]))
            return got

        def trader_send(text):
            got = trader(text)
            self.arrivals.append(("trader", got))
            return got
        double.send_message, double.send_photo, tn._send = send_message, photo, trader_send
        tn.restart()                                     # the trader sends through the hook from now on
        tn.cycle()                                       # and runs: a Confirm is sent, never « trader not running »

    # -- the scene's events: the market moves only by them ----------------------------------------------------------

    def cycle(self, n: int = 1) -> None:
        """The trader's next pass(es): what was confirmed is sent, an order rests, a fill is read."""
        for _ in range(n):
            self.s.tn.cycle()

    def trigger(self) -> None:
        """B's and C's trigger closes (1H close above their level): the market at 3.58 — B is tried at once within its
        cap, C's limit rests below the price."""
        from openinterests.research import recommendations as recs
        sc, tn = self.sc, self.s.tn
        #: THE NEXT 1H CLOSE IS THE TRIGGER'S (2026-10-29): the clock past it, its candle C's close above B
        self.triggered_ms = (sc.t * 1000 // 3_600_000 + 1) * 3_600_000
        sc.t = self.triggered_ms // 1000 + 60
        tn.book.marks["COINC"] = D("3.58")
        tn.main.mids["COINC"] = "3.58"
        for key in ("B", "C"):
            [w] = [y for y in recs.waiting(sc.root) if y["id"] == self.ids[key]]
            if not any(e.get("kind") == "triggered" for e in w["events"]):
                w["events"].append({"at": "t", "kind": "triggered", "close_ms": self.triggered_ms})
                recs.write_waiting(sc.root, w)
        self.cycle(3)

    def fill(self, key: str, qty: float) -> None:
        """`qty` of `key`'s order resting filled on the book (the double's), then the trader's pass reads it."""
        if key == "C":                                   # the price came back to its limit: the candle says it
            self.c_filled = True
            self.s.tn.book.marks["COINC"] = D("3.50")
            self.s.tn.main.mids["COINC"] = "3.50"
        self.s.tn.book.fill_part(self.s.proposal(self.ids[key])["cloid"], qty)
        self.cycle()

    # -- what the browser reads ---------------------------------------------------------------------------------------

    def render(self) -> None:
        """The site as the minute's render writes it (`scripts/machine/paper.py`): Markets, Positions, the pages."""
        from openinterests.research.momentum_breakout import pages
        from openinterests.research.paper import dashboard
        from openinterests.research.strategies import trade_top
        sc, book = self.sc, self.s.tn.book
        marks = {c: D(str(book.marks[c])) for c in COINS.values() if c in book.marks}
        files = pages.render_live(sc.root, pages.load_fiches(sc.root), rendered_ms=sc.t * 1000, marks=marks,
                                  approval_dir=sc.approval, top=trade_top.tops)
        dashboard.write_site(files, self.site)

    def telegram(self) -> str:
        """The Telegram double's chat, in its order, edits applied, each card's buttons pressable — a test page."""
        rows = []
        for who, mid in self.arrivals:
            if who == "service":
                m = self.sc.double.envoyes[mid]
                text, kb = m["text"], (m.get("reply_markup") or {}).get("inline_keyboard") or []
            else:
                text, kb = self.s.tn.sent[mid], []
            def one(b):
                if b.get("callback_data"):
                    return (f'<form method="post" action="/scene/tap"><input type="hidden" name="mid" value="{mid}">'
                            f'<input type="hidden" name="data" value="{html.escape(b["callback_data"])}">'
                            f'<button>{html.escape(b["text"])}</button></form>')
                #: A LINK BUTTON (« Define Entry »): its address, opened as Telegram opens it
                return f'<form><a class="u" href="{html.escape(b["url"])}">{html.escape(b["text"])} ↗</a></form>'
            #: EACH ROW OF THE KEYBOARD ITS OWN LINE, as Telegram lays it out
            buttons = "".join(f"<div class=k>{''.join(one(b) for b in row if b.get('callback_data') or b.get('url'))}</div>"
                              for row in kb)
            body = text.replace("\n", "<br>")
            rows.append(f'<div class="m{" bot" if who == "trader" else ""}"><div class="b">{body}</div>'
                        f'{buttons}</div>')
        css = ("body{margin:0;background:#0e1621;color:#e9eef3;font:15px/1.45 system-ui,sans-serif}"
               "h1{font-size:13px;color:#F0C541;padding:10px 14px;margin:0;border-bottom:1px solid #22303f}"
               ".c{padding:10px 12px 60px;display:flex;flex-direction:column;gap:10px;max-width:560px}"
               ".b{background:#182533;border-radius:10px;padding:8px 11px}.m.bot .b{background:#1c2b3a}"
               ".k{display:flex;gap:6px;margin-top:4px}.k form{flex:1}.k button,.k a.u{display:block;box-sizing:border-box;"
               "text-align:center;text-decoration:none;width:100%;background:#2b5278;color:#fff;"
               "border:0;border-radius:8px;padding:8px;font:inherit}a{color:#6ab3f3}")
        return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>Telegram · test scene</title><style>{css}</style><h1>TEST SCENE · Telegram double · no token</h1>'
                f'<div class="c">{"".join(rows)}</div>')

    def tap(self, mid: int, data: str) -> dict:
        """A button of a Telegram card pressed, as the approval service receives it."""
        from tests.test_momentum_notify import CHAT
        self.s.n += 1
        return self.sc.service.traiter({"update_id": 900 + self.s.n, "callback_query": {
            "id": f"scene{self.s.n}", "from": {"id": CHAT}, "message": {"message_id": int(mid), "chat": {"id": CHAT}},
            "data": data}})


def serve(scene: JourneyScene, port: int, api_port: int) -> ThreadingHTTPServer:
    """The scene on 127.0.0.1:`port`: its pages (rendered again at each read), `/api/` forwarded to the real desk on
    `api_port`, `/scene/…` its events and its Telegram chat. Returns the server, serving in a daemon thread."""
    from openinterests.research.momentum_breakout import web_decide
    web_decide.serve(scene.desk, api_port)
    events = {"cycle": lambda q: scene.cycle(int(q.get("n", ["1"])[0])), "trigger": lambda q: scene.trigger(),
              "fill": lambda q: scene.fill(q["key"][0], float(q["qty"][0]))}

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(scene.site), **k)

        def log_message(self, fmt, *args):
            return

        def _send(self, code, body: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _forward(self, method):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if 0 < n <= 4096 else None
            c = http.client.HTTPConnection("127.0.0.1", api_port, timeout=20)
            c.request(method, self.path, body=body,
                      headers={k: self.headers[k] for k in ("Cookie", "Content-Type", "X-OI-Decide") if self.headers.get(k)})
            r = c.getresponse()
            self._send(r.status, r.read(), r.getheader("Content-Type") or "application/json")

        def do_GET(self):
            url = urlparse(self.path)
            if url.path.startswith("/api/"):
                return self._forward("GET")
            if url.path == "/scene/candles":
                #: HYPERLIQUID'S candleSnapshot, ANSWERED BY THE SCENE (the driver routes the browser's read here): the
                #: scene's 1H candles; any other unit or market, none
                q = parse_qs(url.query)
                with scene.lock:
                    got = scene.hourly(q["coin"][0]) if q.get("interval", [""])[0] == "1h" else []
                return self._send(200, json.dumps(got).encode())
            if url.path == "/scene/telegram":
                with scene.lock:
                    return self._send(200, scene.telegram().encode(), "text/html; charset=utf-8")
            with scene.lock:
                scene.render()
            path = Path(self.translate_path(url.path))
            if path.is_dir():
                path = path / "index.html"
            if path.suffix == ".html" and path.is_file():
                page = path.read_text(encoding="utf-8").replace("</body>", LABEL + "</body>")
                return self._send(200, page.encode(), "text/html; charset=utf-8")
            return super().do_GET()

        def do_POST(self):
            url = urlparse(self.path)
            if url.path.startswith("/api/"):
                return self._forward("POST")
            n = int(self.headers.get("Content-Length") or 0)
            q = dict(parse_qs(url.query), **parse_qs(self.rfile.read(n).decode() if n else ""))
            name = url.path[len("/scene/"):]
            with scene.lock:
                if name == "tap":
                    scene.tap(int(q["mid"][0]), q["data"][0])
                    scene.render()
                    self.send_response(303)
                    self.send_header("Location", "/scene/telegram")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                if name not in events:
                    return self._send(404, b'{"say": "no such scene event"}')
                events[name](q)
                scene.render()
            return self._send(200, json.dumps({"ok": True, "t": scene.sc.t}).encode())

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, name="journey-scene", daemon=True).start()
    return server
