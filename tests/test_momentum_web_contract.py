"""THE DASHBOARD'S VALIDATED UX, PINNED (Vincent, 2026-10-04): « tout comme
l'ux telegram, il faudra veiller aussi à enregistrer l'ux web validée du
Dashboard pour éviter les régressions et changements non valides ».

The AAVE journey's pages — the plan before its trade and after its fill, the
Screener, Positions and Performance — rendered from the real plans of
2026-10-03/04 (`fixtures/momentum/web/data/`), each pinned as a reference file
and by its sha256 in `fixtures/momentum/web/VALIDATED.json`. A visible change
fails here until Vincent validates it; docs/LIVRAISON.md keeps the folder out
of any autonomous merge. The vendored chart library is replaced by its own
digest in the references (its version is pinned apart)."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import os
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import chart, market, pages, testnet, trades, ui, web
from openinterests.research.paper import dashboard

HERE = Path(__file__).parent / "fixtures" / "momentum" / "web"
DATA = HERE / "data"
#: 10:00 Paris on 2026-10-04, two hours after the AAVE fill.
NOW = 1791100800000
AAVE_MARK = D("182.565")


def _plan(name):
    return json.loads((DATA / f"{name}.json").read_text())


AAVE = _plan("mbs-AAVE-2026100308-2026100316")
BTC = _plan("mbs-BTC-2026100212-2026100216")
HBAR = _plan("mbs-HBAR-2026093012-2026100120")
LOG = [json.loads(l) for l in (DATA / "trades.jsonl").read_text().splitlines()]
SUMMARY = testnet.by_intention(LOG)
FICHES = [dict(f, testnet_trade=testnet.summary(LOG).get(f["plan_id"])) for f in (AAVE, BTC, HBAR)]
SCAN_04 = json.loads((DATA / "scan-h4-2026-10-04T04.json").read_text())
SCAN_08 = json.loads((DATA / "scan-h4-2026-10-04T08.json").read_text())


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = tmp_path_factory.mktemp("momentum")
    doc = json.loads((DATA / "candles-AAVE.json").read_text())
    chart.save_candles(r, {"AAVE": [{"t": t, "o": o, "h": hi, "l": lo, "c": c}
                                    for t, o, hi, lo, c in doc["candles"]]},
                       close_ms=doc["candles"][-1][0] + chart.H4_MS)
    return r


def _before_the_trade():
    """AAVE #3 as its card was sent at 06:00 Paris: no decision, no fill."""
    f = copy.deepcopy(AAVE)
    f["decision"] = dict(f["decision"], choice="pending", at=None)
    f["execution"] = dict(f["execution"], state="not entered", declared=None,
                          risk_taken_usd=None, risk_taken_pct=None)
    f["entry_window"] = dict(f["entry_window"], state="waiting", triggered_at=None,
                             triggered_price=None)
    from tests.profile_scene import budgeted
    return budgeted(dict(f, testnet_trade=None))


def _valid_again():
    """BOARD 13: AAVE #3 closed by hand on Sunday, its plan still valid, proposed
    anew as #7 — the closed trade in the plan's history, nothing filled since."""
    f = _before_the_trade()
    f.pop("testnet_trade")
    f["trades"] = [{"number": 3, "intention_id": AAVE["approval"]["intention_id"],
                    "execution": AAVE["execution"], "trade_result": AAVE["trade_result"],
                    "closed_at": "2026-10-04T21:20:28.004Z"}]
    f["approval"] = dict(AAVE["approval"], number=7,
                         intention_id=AAVE["approval"]["intention_id"] + "-7")
    return f


def _ctx():
    return {"status": {"system": "online"}}, dashboard.context(rendered=NOW / 1000, driver_sha="",
                                                                screener=True)


def states(root) -> dict:
    snap, ctx = _ctx()
    marks = {"AAVE": AAVE_MARK}
    # the plan's page before the trade: the candles closed by 06:00, as sent then
    pre_root_close = 1791086400000
    #: THE MARKET VIEW (frozen UX, boards 07 and 08): AAVE #3 to decide at 06:00:30,
    #: the account worth $99.92; then the trade running at 10:00.
    pre = market.plan_view(_before_the_trade(), candles=[k for k in chart.load_candles(root, "AAVE")
                                                         if k["t"] + chart.H4_MS <= pre_root_close],
                           capture=None, marks={"AAVE": D("182.23")}, account=D("99.92"),
                           now_ms=pre_root_close + 30_000, history=[])
    post = market.running_view(FICHES[0], candles=chart.load_candles(root, "AAVE"), capture=None,
                               marks=marks, account=D("99.92"), now_ms=NOW,
                               orders=[{"title": "Buy 0.5", "kind": "Limit IOC", "status": "Filled $181.57",
                                        "cls": "ok", "when": "Sun 08:04:38"}], history=[])
    #: THE FROZEN UX (2026-10-05): the Screener as the home page, AAVE held — and,
    #: before its fill, AAVE #3 as a candidate at 06:01 (its card's moment).
    capture = {"t_ms": NOW, "ctx": {"AAVE": ["476447.7", "182.3", "182.35", "0.0000010624",
                                             "10488289.26"],
                                    "BTC": ["37787.77", "84409.0", "84438.5", "0.0000125", "2055427596.4"]}}
    screener = ui.shell("Markets", "Markets", ui.screener_body(
        FICHES, scan=SCAN_08, capture=capture, testnet_marks=marks, now_ms=NOW))
    screener_0601 = ui.shell("Markets", "Markets", ui.screener_body(
        [_before_the_trade()], scan=SCAN_04,
        capture=dict(capture, ctx={"AAVE": ["476447.7", "182.23", "182.24", "-0.0000044866",
                                            "11820334.36"]}),
        testnet_marks={"AAVE": D("182.2")}, now_ms=1791086460000))
    search = ui.shell("Search", "Markets", ui.search_body(FICHES, capture=capture, now_ms=NOW))
    scan = pages.shell("Scan", pages.scan_body(
        SCAN_04, latest=False, plans={"AAVE": AAVE["plan_id"]},
        fiches_by_id={AAVE["plan_id"]: FICHES[0]}, root=root, marks=marks), NOW)
    positions = ui.shell("Positions", "Positions", trades.positions_body(FICHES, marks=marks, capture=capture))
    lines = [json.loads(l) for l in (DATA / "trades.jsonl").read_text().splitlines()]
    #: NET SINCE LOT 4 (Vincent, 2026-10-14, « ok sur tout »): AAVE #3 from its real Testnet fills, no funding hour
    #: inside the trade; the plans not taken from their reference follow's net
    fills = json.loads((DATA / "testnet-fills-AAVE.json").read_text())
    nets = {AAVE["approval"]["intention_id"]: testnet.net_result(fills, [], coin="AAVE", stop=AAVE["initial_stop"])}
    journal = ui.shell("Journal", "Journal", trades.journal_body(FICHES, summary=SUMMARY,
                                                                 closes=market.closed_at(lines), nets=nets))
    #: PERFORMANCE IN THE APP'S SHELL (Vincent, 2026-10-13): the Journal's trades, one source; net, two readings
    performance = ui.shell("Performance", "Performance", trades.performance_body(
        FICHES, summary=SUMMARY, closes=market.closed_at(lines), positions=FICHES, nets=nets))
    again = _valid_again()
    monday = 1791196320000                         # Mon 5 Oct 12:32 Paris
    #: AAVE #3's real outcome (−$1.96, −1.07 R at 23:20), here closed by hand: the
    #: one case a plan is traded again (« après un stop, le plan est fini »).
    ident = AAVE["approval"]["intention_id"]
    closed = {**SUMMARY, ident: dict(SUMMARY[ident], closed={"outcome": "closed by you",
                                                             "pnl_usd": "-1.96", "r": "-1.07"})}
    valid_again = market.plan_view(
        again, candles=chart.load_candles(root, "AAVE"), capture=None, marks={"AAVE": D("179.28")},
        account=D("97.96"), now_ms=monday, summary=closed,
        history=market.history_rows([again], "AAVE", summary=closed, closes={ident: 1791148828004},
                                    now_ms=monday))
    #: SUI #17 AS IT RUNS (2026-10-06, Vincent's real trade): its fiche, its orders in
    #: the executor's journal and the account as Hyperliquid Testnet stated it.
    sui = json.loads((DATA / "mbs-SUI-2026100508-2026100516.json").read_text())
    hl = market.parse_account(json.loads((DATA / "clearinghouse-SUI.json").read_text()))["positions"]["SUI"]
    sui_mark = (hl["entry"] + hl["pnl"] / hl["size"]).quantize(D("0.0001"))
    sui_candles = [{"t": t, "o": o, "h": hi, "l": lo, "c": c}
                   for t, o, hi, lo, c in json.loads((DATA / "candles-SUI.json").read_text())["candles"]]
    position = market.running_view(
        sui, candles=sui_candles, capture=json.loads((DATA / "capture-SUI.json").read_text()),
        marks={"SUI": sui_mark}, account=D("99.075026"), now_ms=1791277025012,
        orders=market.orders_of(json.loads((DATA / "journal-SUI.json").read_text()), sui,
                                entry_avg="1.1987"),
        history=[], hl=hl)
    #: AAVE #3 CLOSED AT ITS STOP (2026-10-04 23:20 Paris), its real Testnet fills: the closed
    #: trade in the one template (Vincent, 2026-10-07)
    from tests.test_momentum_trades import JOURNAL, TRADES
    alone = root.parent / f"{root.name}-closed"            # its own journal, never the live render's
    doc = json.loads((DATA / "candles-AAVE.json").read_text())
    chart.save_candles(alone, {"AAVE": [{"t": t, "o": o, "h": hi, "l": lo, "c": c}
                                        for t, o, hi, lo, c in doc["candles"]]},
                       close_ms=doc["candles"][-1][0] + chart.H4_MS)
    tdir = alone / "testnet"
    tdir.mkdir(exist_ok=True)
    (tdir / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in JOURNAL))
    (tdir / "trades.jsonl").write_text("".join(json.dumps(e) + "\n" for e in TRADES))
    fills = json.loads((DATA / "testnet-fills-AAVE.json").read_text())
    closed_trade = trades.pages([AAVE], root=alone, capture=None, marks={}, account=None, address="0xabc",
                                read=lambda a: fills)["trade/3/index.html"]
    return {"plan-before-the-trade": pre, "plan-after-the-fill": post, "plan-valid-again": valid_again,
            "position-sui": position, "trade-closed": closed_trade,
            "screener": screener,
            "screener-0601": screener_0601, "search": search, "journal": journal,
            "scan-0600": scan, "positions": positions, "performance": performance,
            **profile_states(root.parent)}


#: PROFILE › CAPITAL AND RISK (Vincent, 2026-10-12/13): the page's four states, on the Testnet account as the
#: test doubles answer it ($81.03 on the main perp dex, xyz empty): allocated above, within, not set; a read cut
PROFILE_STATES = ("profile-capital-above", "profile-capital-within", "profile-capital-not-set",
                  "profile-capital-unknown")


def profile_states(base) -> dict:
    from openinterests.research.momentum_breakout import profile, profile_page
    from tests.test_momentum_profile import ADDR, NOW as P_NOW, fake_info
    out = {}
    for name, allocated, post in (("above", "400", fake_info()), ("within", "50", fake_info()),
                                  ("not-set", None, fake_info()), ("unknown", "400", None)):
        r = base / f"profile-{name}"
        r.mkdir(exist_ok=True)
        if allocated:
            profile.write_profile(r, allocated, at_ms=P_NOW - 60_000)
        profile.write_risk(r, "pct", "1", at_ms=P_NOW - 60_000)
        if post is None:                                       # a good read at 16:20, then a cut one
            profile.account(r, ADDR, dexes={"xyz"}, now_ms=P_NOW - 10 * 60_000, post=fake_info())
            post = fake_info(fail="clearinghouseState")
        acct = profile.account(r, ADDR, dexes={"xyz"}, now_ms=P_NOW, post=post)
        with ui.account(ADDR):
            out[f"profile-capital-{name}"] = profile_page.capital_page(
                profile=profile.read_profile(r), risk=profile.read_risk(r), account=acct, strategy_dexes={"xyz"})
    return out


def _pinned(text: str) -> str:
    vendor = chart.VENDOR.read_text(encoding="utf-8")
    return text.replace(vendor, "/* lightweight-charts sha256 "
                        + hashlib.sha256(vendor.encode()).hexdigest() + " */")


@pytest.mark.parametrize("state", ["plan-before-the-trade", "plan-after-the-fill", "plan-valid-again",
                                   "position-sui", "trade-closed",
                                   "screener",
                                   "screener-0601", "search", "journal",
                                   "scan-0600", "positions", "performance", *PROFILE_STATES])
def test_each_page_reads_exactly_as_the_reference(root, state):
    text = _pinned(states(root)[state])
    path = HERE / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text, encoding="utf-8")
    assert text == path.read_text(encoding="utf-8"), (
        f"the dashboard page « {state} » changed — Vincent's decision")


def test_no_visible_page_changes_without_vincent_s_validation():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    #: the CANDIDATES awaiting Vincent's grouped decision (the four journeys, 2026-10-29), listed state by state — never
    #: a validation: validated, they move into « states »
    expected = dict(manifest["states"], **(manifest.get("candidate") or {}).get("states", {}))
    assert got == expected, "a dashboard page changed without Vincent's validation"
    vendor = hashlib.sha256(chart.VENDOR.read_bytes()).hexdigest()
    assert manifest["chart_library_sha256"] == vendor, "the chart library changed"


def test_the_journey_holds_one_story_across_the_pages(root):
    """The same AAVE trade on every page: RR 7.2 from the fill, +0.3R at
    182.565, the plan's RR 5.9 before it, never a future candle before it."""
    s = states(root)
    pre = s["plan-before-the-trade"]
    assert "1.15 AAVE · $210" in pre and "−$4.97" in pre and "At the buy limit" not in pre and "2.1×" not in pre
    assert "181.57" not in pre.split("oiTimeframes(document")[1]
    assert "+0.3R" in s["plan-after-the-fill"]
    assert "+0.55 %" in s["positions"] and "● Open" in s["positions"]
    #: the Screener (frozen UX): AAVE held is on Positions only (Vincent, 2026-10-13),
    #: and at 06:01 AAVE #3 to decide at RR 5.9 from 182.23 — the card's own figures
    assert "● Open" not in s["screener"] and 'data-coin="AAVE"' not in s["screener"]
    assert "RR 5.9" in s["screener-0601"] and "$182.23" in s["screener-0601"]
    #: Performance counts the position Positions shows (one source, 2026-10-13); the plans' reference list is gone
    perf = " ".join(re.sub(r"<[^>]+>", " ", s["performance"]).split())
    #: the position is counted in the executed net's summary (UX 1, 2026-10-18)
    assert "· 1 open" in perf and "rejected by you" not in perf


def _snap():
    """The retired EMA pilot's snapshot: no signal open, nothing pending."""
    return {"status": {"system": "online", "data": "up to date"}, "signals": [],
            "market": {}, "strategy": {},
            "performance": {"all": {"taken": {"n": 0, "wins": 0, "losses": 0, "net_usd": "0",
                                              "cum_r": "0"}, "open": {"n": 0}, "skipped": {"n": 0}}}}


def test_positions_and_performance_become_momentum_s_in_the_live_render(root):
    live = {"root": root, "fiches": FICHES, "summary": testnet.summary(LOG), "marks": {"AAVE": AAVE_MARK}}
    ctx = dashboard.context(rendered=NOW / 1000, driver_sha="", screener=True,
                            momentum=FICHES, momentum_live=live)
    home = dashboard.page_home(_snap(), ctx)
    assert "1 open · Testnet" in home and "+0.3R" in home and "EMA" not in home
    perf = dashboard.page_performance(_snap(), ctx)
    assert "Your trades · Hyperliquid Testnet" in perf and "Plans' reference" in perf
    #: without Momentum, the pilot's pages are as before
    plain = dashboard.context(rendered=NOW / 1000, driver_sha="")
    assert "Your trades" not in dashboard.page_performance(_snap(), plain)


def test_the_live_render_keeps_the_testnet_trade_on_the_plan_page(root, monkeypatch):
    """Before 2026-10-04 the every-minute render dropped the Testnet rows."""
    import shutil
    (root / "plans").mkdir(exist_ok=True)
    for f in (AAVE, BTC, HBAR):
        (root / "plans" / f"{f['plan_id']}.json").write_text(json.dumps(f))
    (root / "scans").mkdir(exist_ok=True)
    shutil.copy(DATA / "scan-h4-2026-10-04T04.json", root / "scans")
    files = pages.render_live(root, FICHES, rendered_ms=NOW, marks={"AAVE": AAVE_MARK})
    page = files["trade/3/index.html"]
    assert 'class="held' in page and "+0.3R" in page
    #: TELEGRAM'S FORMER « View position » (the reference follow's page) leads to the trade
    assert 'url=/trade/3"' in files[f"fiche-{AAVE['plan_id']}.html"]
    assert "screener.html" in files
