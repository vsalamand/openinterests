"""THE COMMON TRADE PATH, RUN END TO END (Vincent, 2026-10-11: « ajoute un test de parcours qui exécute, pour
Momentum et une autre stratégie, Markets → page de trade avec graphique → Approve → Confirm, puis liste
Telegram → Open → carte »), on the strict Testnet double, through the real proposer, approval service, web
desk and trader. Checked for each strategy: the network shown (Testnet on the page, « Testnet order » on the
card), the chart on the trade page the card's link opens — Momentum's frozen trade page, no page of its own —,
the market's row in Markets saying its position and leading to that page once the order fills (manual trade
process mandate, revision 6: Markets lists every market, no plan — A4), a list whose every row has its Open button, no list when nothing is to decide,
Approve then Confirm writing one decision and the trader sending one order. The visible texts are pinned as
references (tests/fixtures/strategies/), validated by Vincent (tests/test_ux_coverage.py)."""
from __future__ import annotations

import hashlib
import json
import os
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import recommendations as recs
from openinterests.notify import recommendations as rt
from openinterests.execution.l4 import registry
from openinterests.market import chart
from openinterests.app import columns
from openinterests.app import pages as mpages, ui
from openinterests.app.web_decide import Desk, Sessions
from tests.test_momentum_notify import CHAT, JETON
from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.profile_scene import allocated_at as _allocated_at

HERE = Path(__file__).parent / "fixtures" / "strategies"
H4 = 4 * 3600 * 1000
STRATEGIES = {"momentum": ("momentum-breakout-swing", "Momentum Breakout Swing", "COINA", 6),
              "other": ("fade", "Divergence fade", "COINB", 1)}


def a_rec(ident, name, coin, version, t_s, n=1):
    return {"schema": recs.SCHEMA, "id": f"{ident}--{coin}-{n}", "issued_at": _iso(t_s * 1000 - 30_000 * n),
            "close": _iso((t_s * 1000 // H4) * H4),
            "strategy": {"id": ident, "name": name, "version": version, "sha256": "ab" * 32},
            "network": "mainnet", "instrument": coin, "direction": "long",
            "entry": {"reference_price": "3.45", "worst_entry": "3.5333", "how": "the signal close"},
            "stop": "3.180", "target": {"price": "3.620", "kind": "weekly swing high"},
            "valid_until": _iso(t_s * 1000 + 2 * 86_400_000), "valid_until_ms": t_s * 1000 + 2 * 86_400_000,
            "risk": {"base": "reference", "base_amount": "10000", "base_set_at": "2026-09-01T08:00:00.000Z",
                     "estimate": True, "per_plan": "0.01", "size": "283", "loss": "100.00"},
            "beyond_limits": [], "status": "open", "events": [],
            "verdicts": [{"element": "m.rsi", "label": "RSI", "value": "28.4123456", "at_ms": t_s * 1000 - 60_000}]}


def _capture(root, t_ms, **marks):
    """The capture's full row per market (open interest, mark, oracle, funding, 24h volume), as Momentum's; Hyperliquid's
    categories read, as the service reads them every capture (2026-11-21: the opening's « Crypto » judges by them)."""
    import gzip
    from openinterests.market import capture
    with gzip.open(root / f"{capture.PREFIX}{capture._day(t_ms)}{capture.SUFFIX}", "at") as f:
        f.write(json.dumps({"t_ms": t_ms, "ctx": {c: ["1000000", m, m, "0.0000125", "12000000"]
                                                   for c, m in marks.items()},
                            "categories": {"xyz:GOLD": "commodities"}}) + "\n")


def _iso(ms):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def pinned(name: str, text: str, folder: str) -> None:
    vendor = chart.VENDOR.read_text(encoding="utf-8")
    text = text.replace(vendor, "/* lightweight-charts sha256 " + hashlib.sha256(vendor.encode()).hexdigest() + " */")
    path = HERE / folder / name
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text, encoding="utf-8")
    assert text == path.read_text(encoding="utf-8"), f"« {folder}/{name} » changed — Vincent's validation"


def pinned_part(name: str, part: dict, folder: str) -> None:
    """A COMMON PAGE'S ACCOUNT PART, PINNED BESIDE IT (plan A3, lots 0 and 2): `<stem>.part.json`, its `/api/*` answers as
    its scene gives them — what the proof tool serves the page (`scripts/capture_screens.py refs`)."""
    pinned(name, json.dumps({"/api/account/part": part}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", folder)


class Path_:
    """The scene: Momentum's Testnet scene, the circuit open; a recommendation of Momentum on COINA and one of
    another strategy on COINB; the Mainnet capture and the 4h candles behind the charts."""

    def __init__(self, tmp_path):
        self.tn = TN(tmp_path)
        sc, book = self.tn.sc, self.tn.book
        book.szd["COINB"], book.marks["COINB"] = 0, D("3.45")
        self.tn.main.mids["COINB"] = "3.45"
        _allocated_at(sc.root, "10000", "2026-09-01T08:00:00Z")
        from tests.profile_scene import set_profile
        set_profile(sc.root, "10000")
        _capture(sc.root, sc.t * 1000 - 60_000, COINA="3.45", COINB="3.45")
        close = (sc.t * 1000 // H4) * H4
        bars = [{"t": close - (60 - i) * H4, "o": "3.3", "h": "3.5", "l": "3.2", "c": str(D("3.3") + D(i) / 400)}
                for i in range(60)]
        chart.save_candles(sc.root, {"COINA": bars, "COINB": bars}, close_ms=close)
        self.recs = {k: a_rec(i, nm, c, v, sc.t) for k, (i, nm, c, v) in STRATEGIES.items()}
        (sc.root / recs.DIR).mkdir(parents=True, exist_ok=True)
        for r in self.recs.values():
            self.write(r)
        #: EACH STRATEGY'S VERSION IN SERVICE, as the register must say for any order (Vincent, 2026-10-15)
        from tests.in_service_scene import in_service
        for r in self.recs.values():
            s = r["strategy"]
            #: a readable document, as production has for every strategy that issues: its universe, no criterion
            #: beyond the record's own, its direction (Momentum's own document is seeded already)
            in_service(sc.root, s, document={
                "id": s["id"], "name": s["name"], "version": s["version"],
                "selection": {"universe": {"notional_24h_floor": "0"}, "criteria": []},
                "result": {"kind": "plan:composed", "composition": {"direction": r["direction"]}}})
        self.n = 0

    def write(self, r):
        (self.tn.sc.root / recs.DIR / f"{r['id']}.json").write_text(json.dumps(r))

    def propose(self):
        sc = self.tn.sc
        before = len(sc.double.envoyes)
        self.site_dir = sc.root.parent / "site"

        def render():
            mpages.write_now(sc.root, self.site_dir, now_ms=sc.t * 1000, approval_dir=sc.approval,
                             marks={"COINA": D("3.45"), "COINB": D("3.45")})
        #: EVERY BUTTON ADDED POINTS AT A PAGE THAT EXISTS (Vincent, 2026-10-11: « Plan » opened a 404)
        real = sc.double.edit_message_reply_markup

        def keyboard(jeton, chat, message_id, *, reply_markup=None):
            for row in (reply_markup or {}).get("inline_keyboard", []):
                for b in row:
                    nonce = b["callback_data"].split(":", 1)[1]
                    p = next(l for l in registry.read(sc.approval / "intentions.jsonl")["lines"]
                             if l.get("event") == "proposée" and l.get("nonce") == nonce)
                    page = self.site_dir / ui.file_of(ui.trade_href(p["coin"], int(p["intention_id"].split("-")[2])))
                    assert page.exists(), f"a button before its page: {page}"
            return real(jeton, chat, message_id, reply_markup=reply_markup)
        sc.double.edit_message_reply_markup = keyboard
        out = rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                          now_ms=sc.t * 1000, testnet_info=self.tn.book.http, url="http://dash", render=render).run()
        sc.double.edit_message_reply_markup = real
        return out, list(sc.double.envoyes.items())[before:]

    def proposal(self, rec_id):
        return next(l for l in reversed(registry.read(self.tn.sc.approval / "intentions.jsonl")["lines"])
                    if l.get("event") == "proposée" and rt.rec_id_of(l) == rec_id)

    def tap(self, gesture, message_id, rec_id):
        self.n += 1
        p = self.proposal(rec_id)
        appui = {"id": f"p{self.n}", "from": {"id": CHAT}, "message": {"message_id": message_id, "chat": {"id": CHAT}},
                 "data": f"{gesture}:{p['nonce']}"}
        return self.tn.sc.service.traiter({"update_id": 800 + self.n, "callback_query": appui})

    def site(self):
        sc = self.tn.sc
        #: AS PRODUCTION RENDERS: with Momentum's fiches (scripts/machine/paper.py), former plans included
        from openinterests.ideas.strategies import trade_top
        return mpages.render_live(sc.root, mpages.load_fiches(sc.root), rendered_ms=sc.t * 1000,
                                  marks={"COINA": D("3.45"), "COINB": D("3.45")}, approval_dir=sc.approval,
                                  top=trade_top.tops)

    def desk(self):
        return Desk(self.tn.sc.service, Sessions(self.tn.sc.root / "sessions.json", clock=lambda: self.tn.sc.t))

    def part(self) -> dict:
        """THE TRADER'S PART OF THE COMMON PAGES (plan A3, lot 2), as the desk answers it."""
        from openinterests.account import files as account_files
        with account_files.account(account_files.configured(self.tn.sc.root)):
            return mpages.account_part(self.tn.sc.root, self.tn.sc.approval)

    def markets(self) -> str:
        """MARKETS AS THE TRADER SEES IT once its part is in place (plan A3, lot 2): the board at the account's setting
        with its words — what the page's script draws (`columns.SCRIPT`), proven the same by the proof tool's pixels."""
        from openinterests.market import capture
        sc, t = self.tn.sc, self.tn.sc.t * 1000
        self.site()
        part = self.part()["markets"]
        return columns.board(capture.latest(sc.root, now_ms=t), states=part["states"], hrefs={}, config=part["config"],
                             now_ms=t, extra=mpages._markets_facts(sc.root),
                             bases={w: capture.ctx_at(sc.root, t - ms_) for w, ms_ in columns.WINDOW_MS.items()})


def _lists(sent):
    return [m for _, m in sent if m["text"].startswith("<b>") and "Markets ›" in m["text"]]


def _rows(text):
    #: one line per market under its strategy's subheader (Vincent, 2026-10-16)
    return re.findall(r"^<b>([A-Za-z:]+)</b>(?: ·|$)", text, re.M)


@pytest.mark.parametrize("channel", ["web", "telegram"])
@pytest.mark.parametrize("which", ["momentum", "other"])
def test_the_common_trade_path(tmp_path, sdk_types, which, channel):
    s = Path_(tmp_path)
    ident, name, coin, _ = STRATEGIES[which]
    r = s.recs[which]
    out, sent = s.propose()
    #: TELEGRAM — ONE list per close for every strategy (Vincent, 2026-10-16), every row with its Open button,
    #: « Testnet order » on the card. EXACTLY what the path sends: that list, nothing else (a new message from a known
    #: place fails)
    assert len(sent) == 1 and len(_lists(sent)) == 1, [m["text"][:60] for _, m in sent]
    [lst] = _lists(sent)
    buttons = [b["text"] for row in (s.tn.sc.double.envoyes[[k for k, m in sent if m is lst][0]]["reply_markup"] or
                                     {"inline_keyboard": []})["inline_keyboard"] for b in row]
    assert _rows(lst["text"]) == ["COINB", "COINA"] and buttons == ["Open COINB", "Open COINA"]
    assert f"<b>{name} · Long</b>\n<b>{coin}</b>" in lst["text"]
    assert "no order can be sent" not in lst["text"]
    before = len(s.tn.sc.double.envoyes)
    s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
    assert len(s.tn.sc.double.envoyes) == before + 1                        # Open sends the card, and only it
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    text = s.tn.sc.double.envoyes[card]["text"]
    assert text.splitlines()[0] == f"<b>{name}</b>" and "· Testnet order" in text.splitlines()[1]
    assert [b["text"] for b in s.tn.sc.double.envoyes[card]["reply_markup"]["inline_keyboard"][0]] == ["Review order", "Reject"]
    #: THE CARD'S LINK — the trade's page, Momentum's frozen one (Markets lists no plan any more: A4)
    files = s.site()
    #: no page of its own (2026-10-11): a card's former « Recommendation › » link only leads to the trade's page
    for k in (k for k in files if k.startswith("rec-")):
        assert files[k].startswith("<!doctype html><meta charset=\"utf-8\"><meta http-equiv=\"refresh\"") \
            and 'url=/trade/' in files[k], k
    home = files["markets/index.html"]
    number = s.proposal(r["id"])["intention_id"].split("-")[2]
    href = ui.trade_href(coin, int(number))
    assert f'href="http://dash{href}"' in text
    page = files[ui.file_of(href)]
    assert 'id="oichart"' in page and '"bars": [' in page.replace('"bars":[', '"bars": [')    # the chart
    assert '<b class="anet">Testnet</b>' in page and ">Mainnet<" not in page    # its account menu (framing 61, N3)
    assert f'id="oidecide" data-plan="{r["id"]}"' in page
    #: APPROVE → CONFIRM, on the page or on the card (Vincent: « les tests de parcours valent sur tous les
    #: canaux »): one decision, then the trader sends one order on this market
    d = s.desk()
    assert d.state(r["id"])["panel"] == "to_decide"
    if channel == "web":
        assert d.press(r["id"], "approve")["state"]["panel"] == "confirming"
        assert d.press(r["id"], "confirm", quote_at=d.state(r["id"])["quote"]["id"])["state"]["panel"] == "approved"
    else:
        assert s.tap("a", card, r["id"])["verdict"] == "confirmation_demandee"
        assert "Testnet order" in s.tn.sc.double.envoyes[card]["text"].splitlines()[1]
        s.tap("c", card, r["id"])
        assert s.tn.sc.double.envoyes[card]["reply_markup"] is None            # decided: no button left
        assert d.state(r["id"])["panel"] == "approved"                          # the page says it too
    decided = [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
    assert [x["intention_id"] for x in decided] == [s.proposal(r["id"])["intention_id"]]
    s.tn.cycle(dt=2)
    assert [o["coin"] for o in s.tn.orders(buy=True)] == [coin]
    #: MARKETS — once filled, the market's row says its position and opens its asset's page, where the trade is
    #: followed (arbitrages G and L), in every column — of a view that ranks every market (Overview; Explore opens a
    #: profile that kept nothing, its columns its ideas and its readings, Trade Ideas mandate §4.1)
    columns.save_view(s.tn.sc.root, "overview")
    common, home = s.site()["markets/index.html"], s.markets()
    rows = re.findall(r'<a class="row cr" href="([^"]+)"[^>]*data-coin="' + coin + r'">', home)
    assert rows and {r.split("?")[0] for r in rows} == {ui.asset_href(coin)}
    assert re.search(r'data-coin="' + coin + r'">.*?<span class="pill side">Long</span>', home)
    if which == "other" and channel == "web":
        pinned("rec-list-orders-on.html", lst["text"], "telegram")
        pinned("rec-card-order-possible.html", text, "telegram")
        pinned("rec-markets.html", common, "web")
        pinned_part("rec-markets.part.json", s.part(), "web")
        pinned("rec-trade-page.html", page, "web")


def test_nothing_to_decide_sends_no_list_and_no_row_waits_without_a_button(tmp_path, sdk_types):
    s = Path_(tmp_path)
    _kept_columns(s.tn.sc.root)
    s.propose()
    #: a later pass of the same strategy on the same market, its first proposal still to decide
    later = a_rec("fade", "Divergence fade", "COINB", 1, s.tn.sc.t + 4 * 3600, n=2)
    later["issued_at"] = _iso((s.tn.sc.t + 4 * 3600) * 1000)
    s.write(later)
    s.tn.sc.t += 60
    out, sent = s.propose()
    assert out["lists"] == [] and _lists(sent) == []                       # nothing to decide: no list
    assert [e["kind"] for e in recs.events_of(s.tn.sc.root, later["id"])] == ["not proposed"]
    home = s.markets()                                     # Markets: still ONE row on COINB in a column
    assert len(re.findall(r'data-coin="COINB"', home.split('data-col="1"')[0])) == 1
    for _, m in s.tn.sc.double.envoyes.items():                            # every list row has its button
        if m["text"].startswith("<b>") and "Markets ›" in m["text"]:
            rows = _rows(m["text"])
            keys = [b["text"] for row in (m["reply_markup"] or {"inline_keyboard": []})["inline_keyboard"] for b in row]
            assert keys == [f"Open {c}" for c in rows], (rows, keys)


def test_no_market_page_every_link_opens_the_trade_page(tmp_path, sdk_types):
    """Vincent, 2026-10-16: THE STANDALONE MARKET PAGE IS GONE, with every access to it. Search and the Telegram
    card's link open the concerned Trade page (/trade/N) directly (Markets' row, once the trade holds its market); that same address then shows the position
    once filled. No market page, no former market address is written."""
    s = Path_(tmp_path)
    s.propose()
    files = s.site()
    assert not [k for k in files if k.startswith(("market/", "market-"))]
    assert not [k for k, v in files.items() if isinstance(v, str) and "/market/" in v]
    for which, r in s.recs.items():
        n = int(s.proposal(r["id"])["intention_id"].split("-")[2])
        href = ui.trade_href(r["instrument"], n)
        #: SEARCH OPENS THE ASSET'S PAGE, its trade followed there (revision 6, §0quinquies.7)
        assert re.findall(r'href="([^"]+)"[^>]*data-coin="' + r["instrument"] + '"', files["search.html"]) == [
            ui.asset_href(r["instrument"])]
        s.tap("o", s.proposal(r["id"])["message_id"], r["id"])                 # Telegram → the Trade page
        card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
        assert f'href="http://dash{href}"' in s.tn.sc.double.envoyes[card]["text"], which
    #: the same address, once the order filled: the position (`trade_view.position_page`)
    r = s.recs["other"]
    d = s.desk()
    d.press(r["id"], "approve")
    d.press(r["id"], "confirm", quote_at=d.state(r["id"])["quote"]["id"])
    s.tn.cycle(dt=2)
    n = int(s.proposal(r["id"])["intention_id"].split("-")[2])
    page = s.site()[ui.file_of(ui.trade_href(r["instrument"], n))]
    assert 'data-kind="held"' in page and 'id="oichart"' in page


def test_the_confirmation_screen_names_the_strategy_and_the_testnet_order(tmp_path, sdk_types):
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    s.tap("a", card, r["id"])
    text = s.tn.sc.double.envoyes[card]["text"]
    n = s.proposal(r["id"])["intention_id"].split("-")[2]
    assert text.splitlines()[:2] == ["<b>Divergence fade</b>", f"<b>Confirm #{n} COINB?</b> · Testnet order"]
    pinned("rec-confirmation.html", text, "telegram")


def test_a_former_momentum_plan_on_the_same_market_is_no_second_row(tmp_path, sdk_types):
    """BRENTOIL three times in Markets (Vincent, 2026-10-11): two former Momentum plans and the recommendation
    re-issued for one of their structures. Markets lists markets, not plans (revision 6): ONE row per market in a
    column."""
    s = Path_(tmp_path)
    _kept_columns(s.tn.sc.root)
    s.tn.notify()                                                           # the scene's former plan (COINA), proposed
    s.propose()
    home = s.markets()
    rows = re.findall(r'data-coin="COINA"[^>]*>', home.split('data-col="1"')[0])
    assert len(rows) == 1


def _num(pattern, text):
    m = re.search(pattern, re.sub(r"<[^>]+>", "", text))
    assert m, (pattern, text[:300])
    return D(m.group(1).replace(",", ""))


@pytest.mark.parametrize("channel", ["web", "telegram"])
@pytest.mark.parametrize("which", ["momentum", "other"])
def test_what_is_shown_is_what_is_sent(tmp_path, sdk_types, which, channel):
    """SHOWN = SENT (Vincent, 2026-10-12, TIA #70: the block showed 154.1, the trader sent 146.4). Before Approve, the
    card and the page say the same estimate; from Approve on, the confirmation screen and the page's block show
    ONE order — its exact size and limit — and the order the Testnet double received is exactly that order; its
    protection is placed at the stop shown, for the size sent."""
    s = Path_(tmp_path)
    ident, name, coin, _ = STRATEGIES[which]
    r = s.recs[which]
    s.propose()
    s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    card_text = s.tn.sc.double.envoyes[card]["text"]
    stop = _num(r"Stop loss ([\d.,]+)", card_text)
    assert "· 🟢 Long" in card_text
    d = s.desk()
    if channel == "web":
        d.press(r["id"], "approve")
    else:
        s.tap("a", card, r["id"])
    confirmation = s.tn.sc.double.envoyes[card]["text"]
    order_shown = (_num(r"Size ([\d.,]+) " + coin, confirmation), _num(r"Entry ≤ ([\d.,]+)", confirmation))
    rows = d.state(r["id"])["rows"]
    block_shown = (_num(r"Size([\d.,]+) ", rows), _num(r"Entry≤ \$([\d.,]+)", rows))
    assert order_shown == block_shown, (order_shown, block_shown)
    if channel == "web":
        d.press(r["id"], "confirm", quote_at=d.state(r["id"])["quote"]["id"])
    else:
        s.tap("c", card, r["id"])
    s.tn.cycle(dt=2)
    [order] = s.tn.orders(buy=True)
    sent_qty, sent_px = D(str(order["sz"])), D(str(order["px"]))
    assert order["buy"] is True and order["coin"] == coin and not order["reduce_only"]
    assert (sent_qty, sent_px) == order_shown, ((sent_qty, sent_px), order_shown)
    s.tn.cycle(dt=11)
    [protection] = s.tn.stops().values()
    assert protection["side"] == "A" and protection["trigger"] == stop and protection["sz"] == sent_qty


# -- the card's picture, for every strategy (Vincent, 2026-10-15: « Les charts ne s'affichent plus avec les cards
#    de trade sur Telegram ») ---------------------------------------------------------------------------------------

def _drawer(drawn):
    def render(p, path):
        drawn[Path(path).name] = p
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    return render


@pytest.mark.parametrize("which", ["momentum", "other"])
def test_every_strategy_s_card_opens_as_its_4h_chart(tmp_path, sdk_types, which):
    """Since Momentum recommends through the common path (2026-10-11), every card is a recommendation's: its
    picture is drawn by the cards' pictures run (`momentum_charts.py`) from the candles the engine kept, and
    the card opens as that picture, its caption the card's very text — one rule, whatever the strategy."""
    s = Path_(tmp_path)
    ident, name, coin, _ = STRATEGIES[which]
    r = s.recs[which]
    s.propose()
    drawn = {}
    out = chart.refresh_pictures(s.tn.sc.root, now_ms=s.tn.sc.t * 1000, render=_drawer(drawn))
    assert {x["id"] for x in s.recs.values()} <= set(out["rendered"]), out
    picture = chart.picture_path(s.tn.sc.root, r["id"])
    p = drawn[picture.name]
    assert (p["coin"], p["mode"]) == (coin, "pre") and p["bars"]
    assert p["bars"][-1]["time"] * 1000 + H4 <= s.tn.sc.t * 1000              # closed candles only
    assert (p["stop"], p["target"]) == (float(r["stop"]), float(r["target"]["price"]))
    s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    sent = s.tn.sc.double.envoyes[card]
    assert sent.get("photo") == str(picture), "the card left without its chart"
    assert sent["text"].splitlines()[0] == f"<b>{name}</b>" and "· Testnet order" in sent["text"].splitlines()[1]
    if which == "other":
        #: THE CAPTION IS THE VALIDATED CARD, unchanged: the picture adds no word
        assert sent["text"] == (HERE / "telegram" / "rec-card-order-possible.html").read_text(encoding="utf-8")


def test_a_recommendation_s_picture_goes_once_it_awaits_no_decision(tmp_path, sdk_types):
    """Filled, or past its validity: its picture is removed, like a former plan's."""
    s = Path_(tmp_path)
    root, now = s.tn.sc.root, s.tn.sc.t * 1000
    chart.refresh_pictures(root, now_ms=now, render=_drawer({}))
    filled, expired = s.recs["momentum"], s.recs["other"]
    recs.note(root, filled["id"], {"kind": "filled", "entry_price": "3.46", "size": "10", "at_ms": now})
    out = chart.refresh_pictures(root, now_ms=expired["valid_until_ms"] + 1, render=_drawer({}))
    assert sorted(out["removed"]) == sorted([filled["id"], expired["id"]])
    assert not chart.picture_path(root, filled["id"]).exists() and not chart.picture_path(root, expired["id"]).exists()


def test_the_entry_line_is_named_by_its_side_for_every_strategy(tmp_path, sdk_types):
    """Vincent, 2026-10-15: the worst entry keeps its line in both directions — « Entry ≤ » on a long,
    « Entry ≥ » on a short, with its price — one rule for every strategy, Momentum's former plans included."""
    s = Path_(tmp_path)
    s.tn.notify()                                                           # the scene's former Momentum plan
    short = dict(s.recs["other"], direction="short", stop="3.80", target={"price": "3.10", "kind": "weekly swing low"},
                 entry={"reference_price": "3.45", "worst_entry": "3.40", "how": "the signal close"})
    s.write(short)
    drawn = {}
    chart.refresh_pictures(s.tn.sc.root, now_ms=s.tn.sc.t * 1000, render=_drawer(drawn))
    root = s.tn.sc.root
    p = drawn[chart.picture_path(root, short["id"]).name]
    assert (p["limit"], p["limit_label"]) == (3.40, "Entry ≥") and (p["stop"], p["target"]) == (3.80, 3.10)
    long_ = drawn[chart.picture_path(root, s.recs["momentum"]["id"]).name]
    assert (long_["limit"], long_["limit_label"]) == (3.5333, "Entry ≤")
    [plan] = [p for name, p in drawn.items() if name.startswith("mbs-")]
    assert plan["limit_label"] == "Entry ≤"
    #: the picture names the line by the payload's word, never a fixed one
    assert '"Buy limit"' not in chart.DRAW_JS and "p.limit_label" in chart.DRAW_JS


# -- a card opened at once never leaves without its chart (Vincent, 2026-10-15: the pictures are drawn after the
#    engine, without waiting; a card opened as soon as its list arrives left as text) -----------------------------

def _drawing(s, drawn):
    """The service's drawing of the missing pictures, as production's (`chart.draw_now`) does it: one run of the
    pictures, the same renderer."""
    return lambda: chart.refresh_pictures(s.tn.sc.root, now_ms=s.tn.sc.t * 1000, render=_drawer(drawn))


@pytest.mark.parametrize("which", ["momentum", "other"])
def test_a_card_opened_before_its_picture_is_drawn_waits_for_it(tmp_path, sdk_types, which):
    s = Path_(tmp_path)
    r = s.recs[which]
    s.propose()                                                             # the list: no picture drawn yet
    assert not chart.picture_path(s.tn.sc.root, r["id"]).exists()
    drawn = {}
    s.tn.sc.service.draw = _drawing(s, drawn)
    out = s.tap("o", s.proposal(r["id"])["message_id"], r["id"])            # opened at once
    assert out.get("differee") is True                                     # the press is answered, the card follows
    s.tn.sc.service.attendre_les_cartes()
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    sent = s.tn.sc.double.envoyes[card]
    assert sent.get("photo") == str(chart.picture_path(s.tn.sc.root, r["id"]))
    assert [b["text"] for b in sent["reply_markup"]["inline_keyboard"][0]] == ["Review order", "Reject"]
    assert chart.picture_path(s.tn.sc.root, r["id"]).name in drawn
    #: a second Open while it is drawn opens nothing more: one card
    assert len([l for l in registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"]]) == 1


def test_a_drawing_that_fails_leaves_the_card_as_text_and_says_why(tmp_path, sdk_types, caplog):
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()

    def broken():
        raise RuntimeError("pictures run failed")
    s.tn.sc.service.draw = broken
    with caplog.at_level("ERROR", logger="openinterests.approval"):
        s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
        s.tn.sc.service.attendre_les_cartes()
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    sent = s.tn.sc.double.envoyes[card]
    assert "photo" not in sent and sent["reply_markup"] is not None         # the card went, its buttons too
    assert any(r["id"] in m and "without its chart" in m and "pictures run failed" in m for m in caplog.messages)


def test_a_stalled_drawing_holds_no_other_press(tmp_path, sdk_types):
    """Vincent, 2026-10-15: waiting for a card's chart never holds the other presses. While a drawing is
    stalled, Approve and Confirm on another card (Telegram), then Close position (web), are each answered
    and recorded within a second; a second Open of the card being drawn sends nothing; once the drawing
    ends, its card goes with its chart."""
    import threading
    import time
    s = Path_(tmp_path)
    other, mom = s.recs["other"], s.recs["momentum"]
    s.propose()
    s.tap("o", s.proposal(other["id"])["message_id"], other["id"])          # no drawing: its card at once, as text
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    release, started = threading.Event(), threading.Event()
    drawn = {}

    def stalled():
        started.set()
        assert release.wait(30)
        _drawing(s, drawn)()
    s.tn.sc.service.draw = stalled
    try:
        assert s.tap("o", s.proposal(mom["id"])["message_id"], mom["id"])["differee"] is True
        assert started.wait(5)
        before = len(s.tn.sc.double.envoyes)
        again = s.tap("o", s.proposal(mom["id"])["message_id"], mom["id"])  # pressed again while drawn
        assert "opening" in again["reponse"] and len(s.tn.sc.double.envoyes) == before

        def timed(f):
            t0 = time.monotonic()
            out = f()
            assert time.monotonic() - t0 < 1.0, "a press waited for a drawing"
            return out
        assert timed(lambda: s.tap("a", card, other["id"]))["verdict"] == "confirmation_demandee"
        timed(lambda: s.tap("c", card, other["id"]))
        decided = [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
        assert [x["intention_id"] for x in decided] == [s.proposal(other["id"])["intention_id"]]
        s.tn.cycle(dt=2)
        s.tn.cycle(dt=11)
        d = s.desk()
        assert timed(lambda: d.press(other["id"], "close"))["ok"]
        assert timed(lambda: d.press(other["id"], "close_confirm"))["ok"]
        assert registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"] == card   # not sent yet
    finally:
        release.set()
    s.tn.sc.service.attendre_les_cartes()
    last = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]
    assert last["intention_id"] == s.proposal(mom["id"])["intention_id"]
    assert s.tn.sc.double.envoyes[last["message_id"]].get("photo") == str(chart.picture_path(s.tn.sc.root, mom["id"]))


def test_production_draws_through_the_pictures_unit_within_a_bound():
    """`chart.draw_now`: `systemctl start` of the pictures' unit — it joins a run already going, or starts one
    — never longer than DRAW_WAIT_S; Chromium stays in that unit's memory bound, never in the approval
    service's (MemoryMax=150M). The approval service is given it."""
    import importlib.util
    import subprocess
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    with pytest.raises(subprocess.TimeoutExpired):
        chart.draw_now(run=run)
    assert calls == [(["systemctl", "start", "openinterests-momentum-charts.service"],
                      {"check": True, "timeout": chart.DRAW_WAIT_S, "capture_output": True})]
    assert chart.DRAW_WAIT_S == 60
    spec = importlib.util.spec_from_file_location(
        "approval_script", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "approval.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    seen = {}

    class Fake:
        def __init__(self, config, **kw):
            seen.update(kw)

        def executer(self):
            return 0
    m.S.Service, real = Fake, m.S.Service
    try:
        assert m._service({}, object(), maintenant=lambda: "x") == 0
    finally:
        m.S.Service = real
    assert seen["draw"] is chart.draw_now


def _kept_columns(root):
    """A PROFILE THAT KEPT THE FORMER DEFAULT SET AND NO FILTER (metrics mandate §1.5: one that kept nothing opens on
    Overview with the initial filter): the rows this scene looks for, in « My columns »."""
    from openinterests.app import columns as _cl
    #: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Overview, an empty bar kept since the floor
    _cl.save(root, {"view": "overview", "custom": {"overview": {"columns": [dict(c) for c in _cl.DEFAULT]}}}, at_ms=1)
    _cl.save_scope(root, {"tf": "24h", "types": [], "where": []}, at_ms=_cl.FLOOR_SINCE_MS + 1)
