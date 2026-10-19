"""MAINNET IS NEVER NAMED (Vincent, 2026-10-19, a global rule): « Testnet » says a trade is not real; on Mainnet no page,
button, message or menu names the network. The whole Mainnet journey on the double — the Telegram list, card and
confirm, the desk at every step, every page rendered (the account's book read as production reads it), Approve,
Confirm, the fill, a stop moved, Close — is read as the trader sees it: no « Mainnet ». Nothing reaches a network."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def visible(html: str) -> str:
    """The text a page shows: scripts, styles and comments out, then the tags; attributes are not read."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


def said(desk_state) -> str:
    """The desk's answer as the page writes it: its text fields, the position's card shown as HTML."""
    st = dict(desk_state or {})
    out = [visible(str(st.pop(k, ""))) for k in ("position", "head", "rows")]
    return " ".join(out) + json.dumps(st, ensure_ascii=False)


def test_the_whole_mainnet_journey_never_names_mainnet(tmp_path, sdk_types, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    from openinterests.research.momentum_breakout import pages as mpages, web
    from openinterests.research.strategies import trade_top
    from tests.test_parcours_common import Path_
    from tests.test_swing_move_stop import ask
    s = Path_(tmp_path)
    sc = s.tn.sc
    r = s.recs["other"]
    _out, sent = s.propose()
    seen = [("telegram", m["text"]) for _k, m in sent]
    d = s.desk()

    def site():
        return mpages.render_live(sc.root, mpages.load_fiches(sc.root), rendered_ms=sc.t * 1000,
                                  marks={"COINA": D("3.45"), "COINB": D("3.45")}, approval_dir=sc.approval,
                                  top=trade_top.tops, read_book=s.tn.book.http)
    seen += [(f"page {k} before", visible(v)) for k, v in site().items() if k.endswith(".html")]
    seen.append(("desk to decide", said(d.state(r["id"]))))
    st = d.press(r["id"], "approve")["state"]
    seen.append(("desk approved", said(st)))
    seen.append(("desk confirmed", said(d.press(r["id"], "confirm", quote_at=st["quote"]["id"])["state"])))
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    seen.append(("desk filled", said(d.state(r["id"]))))
    seen += [(f"page {k} open", visible(v)) for k, v in site().items() if k.endswith(".html")]
    ask(s.tn, "3.30")
    s.tn.cycle(dt=11)
    seen.append(("desk move", said(d.press(r["id"], "move_stop", value="3.35")["state"])))
    d.press(r["id"], "move_keep")
    seen.append(("desk close", said(d.press(r["id"], "close")["state"])))
    d.press(r["id"], "close_confirm")
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    seen += [("trader", t) for t in s.tn.sent] + [("telegram card", m["text"]) for m in sc.double.envoyes.values()]
    seen += [(f"page {k} closed", visible(v)) for k, v in site().items() if k.endswith(".html")]
    seen.append(("decision script", " ".join(re.findall(r'"[^"\n]*"', web.decide_js("Hyperliquid")))))
    named = sorted({w for w, text in seen if re.search(r"\bMainnet\b", text)})
    assert named == [], [(w, re.findall(r".{0,60}\bMainnet\b.{0,30}", t)[:2]) for w, t in seen if w in named][:8]
