"""THE MARKET VIEW — the frozen UX of 2026-10-05 (reviews `09-screener-home`, boards 07,
08, 09, 10, 12, 13, 14): one page per market, with its plan or its trade running when
there is one (one position at most per market), the standard view otherwise.

Top to bottom: back; the market as Hyperliquid names it and its price; the position's
state when a trade runs; Hyperliquid's market bar; the chart and its timeframes; the
strategy (a selector, read only on a trade) just above the trade block; the trade
block — its bases written (risk and reward in % of the $500 capital, the leverage on
the Testnet account) and, before the order, its worst case at the buy limit; the
orders; the reasons; the market's order history. A plan ends: the view goes back to
its standard state, the ended plan stays in the history.
"""
from __future__ import annotations

import json
import urllib.request
from decimal import ROUND_HALF_UP, Decimal

from . import capture as cap, chart, ui
from .record import ms

D = Decimal
h, price_text, volume_text, paris = ui.h, ui.price_text, ui.volume_text, ui.paris
TESTNET_INFO = "https://api.hyperliquid-testnet.xyz/info"
BACK = '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"></path></svg>'
CHEV = '<svg class="chev" viewBox="0 0 8 14"><path d="M1 1l6 6-6 6"></path></svg>'

CSS = """
.chev{width:8px;height:14px;fill:none;stroke:#6E6E6A;stroke-width:1.8;flex:none}
.hrow{display:flex;align-items:center;gap:12px;padding:12px 16px 0}
.hrow .mid{flex:1;min-width:0}.hrow .end{text-align:right}
.chartbox{height:300px;margin-top:12px}
.tfbar{display:flex;gap:6px;padding:8px 16px 0}
.tfbar button{min-width:48px;min-height:36px;border-radius:8px;border:1px solid #2A2A2F;background:transparent;
 color:#C8C8C4;font:500 13px 'IBM Plex Sans',system-ui,sans-serif}
.tfbar button.on{background:#F2F2F0;color:#0A0A0B;border-color:#F2F2F0}.tfbar button.off{opacity:.4}
.dock .decide{margin:0;padding:0;border:0;background:none}
.dock .decide h3{margin:0 0 4px;font-size:14px;font-weight:600;text-align:center}
.dock .decide p{margin:0 0 8px;font-size:12.5px;color:#9A9A96;text-align:center}
.dock .decide .ok{color:#4ADE80}
.dock .decide .row2{display:flex;gap:8px}
.dock .decide button{flex:1;min-height:48px;border-radius:12px;font:600 16px 'IBM Plex Sans',system-ui,sans-serif}
.dock .decide .go{background:#4ADE80;border:1px solid #4ADE80;color:#06210F}
.dock .decide .no{background:transparent;border:1px solid #2A2A2F;color:#F2F2F0}
.dock .decide .cl{background:transparent;border:1px solid #2A2A2F;color:#FB7185;font-weight:500}
.dock .decide button:disabled{opacity:.35}.dock .decide.busy{pointer-events:none}
.dock .decide button.doing:disabled{opacity:1}
.dock .decide .lines{font-size:13px;color:#C8C8C4;margin-bottom:8px}
@media(min-width:900px){.page .dock{max-width:976px;margin-left:auto;margin-right:auto}}
"""
#: AFTER the mock's rules: the decision panel's warning is a line, not the « why » card.
#: THE POSITION FIRST AND ONE MARKET FIGURE AT A TIME (Vincent, 2026-10-06).
POSITION_CSS = """
.mkt{margin:14px 16px 0;padding:14px 16px;border-radius:16px;background:#121214;border:1px solid #26262B;display:block}
.mkt h3{margin:0 0 10px;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#8C8C88}
.mkt .mg{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 8px}
.mkt .mg{text-align:left}.mkt .mg div{font-size:12.5px;color:#9A9A96;white-space:nowrap;min-width:0;text-align:left}
.mkt .mg i{display:block;font-style:normal}.mkt .mg b{display:block;font-size:14.5px;font-weight:500;color:#F2F2F0;margin-top:2px;font-variant-numeric:tabular-nums}
.mkt .mg div:nth-child(3n+2){text-align:center}.mkt .mg div:nth-child(3n){text-align:right}
.mkt .mg b.pos{color:#4ADE80}.mkt .mg b.neg{color:#FB7185}
.held{margin:10px 16px 0;padding:16px;border-radius:16px;background:#121214;border:1px solid #26262B}
.held .ph{display:flex;justify-content:space-between;align-items:center;gap:8px}
.held .tag{font-size:13px;font-weight:600;color:#4ADE80;background:#12301D;border-radius:6px;padding:3px 8px}
.held .ph b{font-size:28px;font-weight:600;color:#4ADE80;font-variant-numeric:tabular-nums}
.held.loss .ph b{color:#FB7185}
.held .hrs{margin-top:12px;border-top:1px solid #26262B}
.held .hr{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid #1C1C20;font-size:14.5px}
.held .hr:last-child{border-bottom:0;padding-bottom:0}
.held .hr span{color:#9A9A96}.held .hr b{font-weight:500;color:#F2F2F0;font-variant-numeric:tabular-nums;text-align:right}
.held .hr b.pos{color:#4ADE80}.held .hr b.neg{color:#FB7185}
.olink{display:flex;justify-content:space-between;align-items:center;margin:10px 16px 0;padding:14px 16px;min-height:44px;
 box-sizing:border-box;border-radius:14px;background:#121214;border:1px solid #26262B;color:#F2F2F0;text-decoration:none;font-size:15px}
.olink .sec{display:flex;align-items:center;gap:8px;font-size:13.5px}

.held .ph .pr{text-align:right}.held .ph .pr em{display:block;font-style:normal;font-size:13px;color:#9A9A96;margin-top:2px}
.held .hr b span{font:inherit;color:inherit}
.held details.more{margin-top:4px}.held details.more summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;
 align-items:center;min-height:40px;font-size:13.5px;color:#9A9A96}.held details.more summary::-webkit-details-marker{display:none}
.held details.more .hrs{margin-top:0}
details.fold summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;min-height:44px}
details.fold summary::-webkit-details-marker{display:none}details.fold summary h3{margin:0;flex:1;padding-bottom:12px}details.fold summary .chev{margin-right:14px}details.fold[open] summary h3{padding-bottom:4px}
.wl{display:flex;justify-content:space-between;gap:10px;margin-top:12px;padding-top:10px;border-top:1px dashed #2A2A2F;font-size:13.5px}
.wl span{color:#9A9A96}.wl b{font-weight:500;color:#F2F2F0;text-align:right;font-variant-numeric:tabular-nums}
@media(min-width:900px){.tgrid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start;margin:0 16px}
 .tgrid .tchart .chartbox{margin-top:12px}.tgrid .held,.tgrid .olink{margin-left:0;margin-right:0}.tgrid .tside .fchip{margin-left:0}
 .tgrid .tside{padding-top:2px}}
.mstrip{display:flex;gap:18px;overflow-x:auto;scrollbar-width:none;margin:8px 16px 0;padding:2px 0 4px;-webkit-overflow-scrolling:touch}
.mstrip::-webkit-scrollbar{display:none}.mstrip div{flex:none;font-size:12px;color:#8C8C88;white-space:nowrap}
.mstrip i{display:block;font-style:normal}.mstrip b{display:block;font-size:13.5px;font-weight:500;color:#F2F2F0;font-variant-numeric:tabular-nums;margin-top:1px}
.mstrip b.pos{color:#4ADE80}.mstrip b.neg{color:#FB7185}
@media(min-width:900px){.mstrip{justify-content:space-between}}
.held details.more summary .chev{transform:rotate(90deg);transition:transform .15s}.held details.more[open] summary .chev{transform:rotate(-90deg)}
details.fold summary .chev{transform:rotate(90deg);transition:transform .15s}details.fold[open] summary .chev{transform:rotate(-90deg)}
@media(min-width:900px){.tgrid .tchart .chartbox{height:430px}}
"""
DOCK_LAST = ".dock .decide .why{margin:0 0 8px;padding:0;border:0;background:none;color:#F0A93B;font-size:12.5px;text-align:center}"


MOCK_CSS = '''
.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:0 14px; border-radius:10px;border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;font:inherit;font-weight:500;font-size:15px}
.btn svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.btn.wide{flex:1 1 0}
.btn.go{background:#4ADE80;border-color:#4ADE80;color:#06210F;font-weight:600}
.btn.no{background:transparent}
.btn.ghost{background:transparent;border-color:#2A2A2F;color:#C8C8C4}
.btn[disabled]{opacity:.45}
.backbtn{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;margin:12px 0 0 12px; border-radius:22px;background:#1B1B1F;border:1px solid #2A2A2F;color:#F2F2F0}
.backbtn svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.hrow{border-top:0;padding-top:12px}
.hrow .logo,.hrow .mono{width:52px;height:52px;border-radius:26px}
.hrow .name{font-size:22px}
.hrow .px{font-size:20px;font-weight:600}
.fchip{display:inline-flex;align-self:flex-start;align-items:center;gap:6px;min-height:36px;margin:12px 16px 0;padding:0 12px;border-radius:18px; border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;font-family:inherit;font-size:14px;font-weight:500}
.fchip svg{width:14px;height:14px;stroke:#9A9A96;fill:none;stroke-width:2}
.fchip.ro{border:0;background:transparent;padding:0;min-height:0;margin-top:16px;color:#9A9A96;font-size:13.5px;cursor:default}
.ihead{display:flex;align-items:center;gap:12px;padding:6px 16px 0}
.ihead .logo,.ihead .mono{width:48px;height:48px;border-radius:24px}
.chart{display:block;width:100%;margin-top:10px}
.tf{display:flex;gap:6px;padding:8px 16px 0}
.tf button{min-width:48px;min-height:36px;border-radius:8px;border:1px solid #2A2A2F;background:transparent; color:#9A9A96;font:inherit;font-size:13px;font-weight:500}
.tf button.on{background:#F2F2F0;color:#0A0A0B;border-color:#F2F2F0}
.card{margin:14px 16px 0;border:1px solid #232327;border-radius:12px;background:#111113;overflow:hidden}
.card h3{margin:0;padding:12px 14px 4px;font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9A9A96}
.dock{position:sticky;bottom:0;margin-top:16px;padding:10px 16px 18px;background:#0A0A0B; border-top:1px solid rgba(255,255,255,.09);display:flex;flex-direction:column;gap:8px}
.dock p{margin:0;font-size:12.5px;color:#9A9A96;text-align:center}
.dock .btns{display:flex;gap:8px}
.tc{margin:14px 16px 0;border:1px solid #26262B;border-radius:16px;background:#121214;padding:16px 16px 14px}
.tc .rk{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));align-items:start;margin-top:14px;gap:8px}
.tc .rk i{display:block;font-style:normal;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#8C8C88}
.tc .rk b{display:block;font-size:28px;font-weight:600;line-height:1.1;margin-top:3px;font-variant-numeric:tabular-nums}
.tc .rk span{display:block;font-size:13.5px;color:#9A9A96;margin-top:3px;font-variant-numeric:tabular-nums}
.tc .rk .m{text-align:center}
.tc .rk .e{text-align:right}
.tc .rk .tcrr{color:#4ADE80}
.tc.off .rk b{color:#8C8C88}
.tc .tchead{display:flex;justify-content:space-between;align-items:center;gap:10px}
.tc .size{font-size:13.5px;color:#C8C8C4;font-variant-numeric:tabular-nums}
.tc .big .tcrr{color:#4ADE80}
.tc.off .big .tcrr{color:#8C8C88}
.tc .bases{font-size:12.5px;color:#8C8C88;margin-top:10px;line-height:1.4}
.tc .tag{display:inline-block;font-size:13px;font-weight:600;padding:3px 8px;border-radius:6px;background:#13241A;color:#4ADE80}
.tc .big{display:flex;justify-content:space-between;align-items:flex-end;margin-top:12px;gap:12px}
.tc .big b{display:block;font-size:28px;font-weight:600;letter-spacing:-.01em;font-variant-numeric:tabular-nums;line-height:1.1}
.tc .big span{display:block;font-size:13.5px;color:#9A9A96;margin-top:4px}
.tc .big .r{text-align:right}
.tc .lv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px dashed #2E2E34;margin-top:14px;padding-top:12px;gap:8px}
.tc .lv div{font-size:13px;color:#9A9A96}
.tc .lv b{display:block;font-size:16px;font-weight:500;color:#F2F2F0;margin-top:2px;font-variant-numeric:tabular-nums}
.tc .lv .m{text-align:center}
.tc .lv .e{text-align:right}
.tc.off .tag{background:#1B1B1F;color:#8C8C88}
.timer{padding:10px 16px 0;font-size:14px;color:#C8C8C4}
.trail{margin:14px 16px 0;padding:14px;border-radius:12px;border:1px solid #232327;background:#111113}
.trail .th{display:flex;align-items:center;justify-content:space-between;gap:10px}
.trail h4{margin:0;font-size:16px}
.trail .st{font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:5px;background:#1B1B1F;color:#C8C8C4}
.trail p{margin:8px 0 0;font-size:14px;color:#B8B8B2;line-height:1.45}
.trail .fig{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}
.trail .fig div{font-size:12.5px;color:#9A9A96}
.trail .fig b{display:block;font-size:17px;font-weight:500;color:#F2F2F0;margin-top:2px;font-variant-numeric:tabular-nums}
.btn.close{background:transparent;border-color:#FB7185;color:#FB7185;font-weight:600}
.cmp3{display:grid;grid-template-columns:minmax(0,1fr) auto auto;font-size:14px}
.cmp3>div{padding:8px 14px;border-top:1px solid rgba(255,255,255,.05);font-variant-numeric:tabular-nums}
.cmp3 .hd{border-top:0;font-size:11.5px;letter-spacing:.07em;text-transform:uppercase;color:#7A7A76}
.cmp3 .r{text-align:right;white-space:nowrap}
.cmp3 .was{color:#9A9A96}
.cmp3 .ok::before{content:"✓ ";color:#4ADE80;font-weight:600}
.cmp3 .ko::before{content:"✗ ";color:#FB7185;font-weight:600}
.cmp3 .na::before{content:"· ";color:#6E6E6A}
.note2{padding:2px 14px 12px;font-size:12.5px;color:#7A7A76}
.mkt{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 8px;margin:14px 16px 0;padding:16px; border-radius:16px;background:#121214;border:1px solid #26262B}
.mkt div{font-size:13px;color:#9A9A96;white-space:nowrap}
.mkt b{display:block;font-size:16px;font-weight:500;color:#F2F2F0;margin-top:2px;font-variant-numeric:tabular-nums}
.mkt div:nth-child(3n+2){text-align:center}
.mkt div:nth-child(3n){text-align:right}
.mkt.wide{grid-template-columns:repeat(6,minmax(0,1fr))}
.mkt.wide div{text-align:center}
.mkt.wide div:first-child{text-align:left}
.mkt.wide div:last-child{text-align:right}
.mkt b.pos{color:#4ADE80}
.mkt b.neg{color:#FB7185}
.posblk{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:12px 16px 0;padding:14px 16px; border-radius:14px;background:#0F1A13;border:1px solid #1E3A28}
.posblk i{display:block;font-style:normal;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#4ADE80}
.posblk span{display:block;font-size:13.5px;color:#9A9A96;margin-top:3px}
.posblk b{display:block;font-size:26px;font-weight:600;color:#4ADE80;text-align:right;font-variant-numeric:tabular-nums;line-height:1.1}
.posblk em{display:block;font-style:normal;font-size:14px;color:#4ADE80;text-align:right;margin-top:2px;font-variant-numeric:tabular-nums}
.posblk.loss{background:#1A1012;border-color:#3A1E24}
.posblk.loss i,.posblk.loss b,.posblk.loss em{color:#FB7185}
.ord{padding:11px 14px;border-top:1px solid rgba(255,255,255,.05);display:flex;justify-content:space-between;gap:10px}
.ord b{font-size:15px;font-weight:600}
.ord .k{font-size:13px;color:#9A9A96;margin-top:3px}
.ord .st{text-align:right;font-size:14px;font-variant-numeric:tabular-nums}
.ord .ok{color:#4ADE80}
.ord .x{color:#8C8C88}
.posblk.idle{background:#121214;border-color:#26262B}
.posblk.idle i{color:#9A9A96}
.posblk.idle b{color:#9A9A96;font-size:20px}
.posblk.gain{background:#0F1A13;border-color:#1E3A28}
a.ord{color:inherit}
.ord .go{display:flex;align-items:center;gap:10px}
.why{margin:14px 16px 0;padding:14px;border-radius:12px;border:1px solid #232327;background:#111113}
.why h4{margin:0 0 4px;font-size:16px}
.why p{margin:0;font-size:13.5px;color:#B8B8B2}
.crit{display:grid;grid-template-columns:18px minmax(0,1fr) auto;gap:8px 8px;padding:10px 14px 12px;font-size:14px;align-items:baseline}
.crit .ok{color:#4ADE80;font-weight:600}
.crit .ko{color:#FB7185;font-weight:600}
.crit .val{font-variant-numeric:tabular-nums;text-align:right}
.crit .rule{grid-column:2/4;font-size:12px;color:#6E6E6A;margin-top:-6px}
'''
CSS = CSS + MOCK_CSS + POSITION_CSS + DOCK_LAST


def _q(x, places="0.01") -> Decimal:
    return D(str(x)).quantize(D(places), rounding=ROUND_HALF_UP)


def money(x) -> str:
    x = _q(x)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}${abs(x):,.2f}'


def r_text(x) -> str:
    x = _q(x, "0.1")
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}R'


def pct_text(x, places="0.1") -> str:
    x = _q(x, places)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)} %'


def market_name(coin: str) -> str:
    """The market as Hyperliquid names it: quoted in USD (USDC collateral)."""
    return f"{ui.short(coin)}-USD"


def parse_account(doc: dict) -> dict:
    """`clearinghouseState` as the pages read it: `{"value", "positions": {coin:
    {size, entry, value, pnl, roe, liq, margin, leverage, cross, funding}}}`."""
    positions = {}
    for row in doc.get("assetPositions") or ():
        p = row["position"]
        lev = p.get("leverage") or {}
        positions[p["coin"]] = {
            "size": D(p["szi"]), "entry": D(p["entryPx"]), "value": D(p["positionValue"]),
            "pnl": D(p["unrealizedPnl"]), "roe": D(p["returnOnEquity"]),
            "liq": D(p["liquidationPx"]) if p.get("liquidationPx") else None,
            "margin": D(p["marginUsed"]), "leverage": lev.get("value"),
            "cross": lev.get("type") == "cross",
            "funding": -D(str((p.get("cumFunding") or {}).get("sinceOpen", "0")))}
    return {"value": D(doc["marginSummary"]["accountValue"]), "positions": positions}


def account_state(address: "str | None", *, timeout=5) -> "dict | None":
    """The Testnet account as Hyperliquid states it (`clearinghouseState`, weight 2,
    `parse_account`); None when unread — nothing is then guessed."""
    if not address:
        return None
    try:
        req = urllib.request.Request(TESTNET_INFO, data=json.dumps(
            {"type": "clearinghouseState", "user": address}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return parse_account(json.loads(r.read()))
    except Exception:                                   # noqa: BLE001
        return None


def account_value(address: "str | None", *, timeout=5) -> "Decimal | None":
    """The Testnet account's value; None when unread."""
    state = account_state(address, timeout=timeout)
    return None if state is None else state["value"]


# -- the blocks --------------------------------------------------------------------------

def head(coin: str, price, *, back: str, chip: str = "") -> str:
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return (f'<a class="backbtn" href="{h(back)}" aria-label="Back">{BACK}</a>'
            f'<div class="hrow">{ui.logo(coin)}<div class="mid"><div class="name">{h(market_name(coin))}{dex}</div>'
            f'<div class="sub">Hyperliquid perp</div></div><div class="end"><div class="px" data-px>'
            f'{h(price_text(price)) if price is not None else "—"}</div>{chip}</div></div>')


def stats(coin: str, capture: "dict | None", *, now_ms: int) -> str:
    """Hyperliquid's market bar, from the latest capture (5 minutes): oracle, 24h
    change, 24h volume, open interest in dollars, funding per hour, time to the
    next funding. Nothing captured: no bar."""
    values = (capture or {}).get("ctx", {}).get(coin)
    if values is None:
        return ""
    oi, mark, oracle, funding, ntl = (D(v) for v in values)
    change = cap.day_change(capture, coin)
    fund = (funding * 100).quantize(D("0.0001"))
    left = 3_600_000 - now_ms % 3_600_000
    cells = (("Oracle", price_text(oracle)[1:], ""),
             ("24h change", pct_text(change * 100, "0.01") if change is not None else "—",
              "" if change is None else "pos" if change > 0 else "neg" if change < 0 else ""),
             ("24h volume", volume_text(ntl).replace(" Vol", ""), ""),
             ("Open interest", volume_text(oi * mark).replace(" Vol", ""), ""),
             ("Funding", f"{fund} %", "pos" if fund >= 0 else "neg"),
             ("Countdown", f"{left // 3_600_000:02d}:{left // 60_000 % 60:02d}:{left // 1000 % 60:02d}", ""))
    #: THE MARKET IN ONE STRIP UNDER ITS NAME (Vincent, 2026-10-06: « le bloc marché n'est
    #: pas au niveau ou mal placé »), as Hyperliquid's bar: one line, scrolled sideways
    #: on a phone. The countdown runs in the browser.
    return ('<div class="mstrip">' + "".join(
        f'<div><i>{k}</i><b class="{c}"{" data-funding" if k == "Countdown" else ""}>{h(v)}</b></div>'
        for k, v, c in cells) + "</div>")


def strategy(*, readonly: bool) -> str:
    if readonly:
        return f'<span class="fchip ro">{ui.STRATEGY}</span>'
    return f'<button class="fchip" type="button">{ui.STRATEGY}{ui.ICON_DOWN}</button>'


def trade_card(f, *, size, ref, stop, entry_text, tag, account=None, worst=None, rr=None,
               off=False, exit_=None) -> str:
    """THE TRADE IN ONE CARD: Risk, RR, Reward — each in % of the capital and in
    dollars —, the levels, then the bases written (risk and reward on the
    capital, the leverage on the Testnet account) and, before the order, the
    worst case at the buy limit."""
    capital = D(f["reference_capital_usd"])
    size, ref, stop, target = D(str(size)), D(str(ref)), D(str(stop)), D(f["target"]["price"])
    risk, reward = size * (ref - stop), size * (target - ref)
    rr = rr if rr is not None else (_q(reward / risk, "0.1") if risk > 0 else None)
    pct = lambda x: f"{_q(x / capital * 100, '0.1')} %"
    #: NO EXPOSURE CALLED LEVERAGE (Vincent, 2026-10-06: « x10 sur HL, x2 sur notre UI »):
    #: the leverage is Hyperliquid's setting, shown on a position as Hyperliquid states it.
    #: NO SENTENCE (Vincent, 2026-10-06): the worst case at the buy limit is one row of figures
    note = (f'<div class="wl"><span>At the buy limit</span><b>{h(worst)}</b></div>' if worst else "")
    middle = (f'<div class="m">Exit · {h(exit_[1])}<b>{h(price_text(exit_[0]))}</b></div>' if exit_
              else f'<div class="m">Stop<b>{h(price_text(stop))}</b></div>')
    head_tag = f"{tag} · closed" if exit_ else tag
    return (f'<div class="tc{" off" if off or exit_ else ""}"><div class="tchead"><span class="tag">{h(head_tag)}</span>'
            f'<span class="size">Position size ${_q(size * ref, "1"):,} · {size.normalize():f} {h(ui.short(f["instrument"]))}</span></div>'
            f'<div class="rk"><div><i>Risk</i><b class="{"" if exit_ or off else "neg"}">{pct(risk)}</b><span>−${_q(risk):,}</span></div>'
            f'<div class="m"><i>RR</i><b class="tcrr">{h(rr if rr is not None else "—")}</b>'
            f'<span>{"at the entry" if exit_ else "to the Target"}</span></div>'
            f'<div class="e"><i>Reward</i><b class="{"" if exit_ or off else "pos"}">{pct(reward)}</b><span>+${_q(reward):,}</span></div></div>'
            f'<div class="lv"><div>Entry<b>{h(entry_text)}</b></div>{middle}'
            f'<div class="e">Target<b>{h(price_text(target))}</b></div></div>{note}</div>')


def leverage_tag(notional, account) -> str:
    """The side only: the notional over the account is an exposure, not the
    leverage Hyperliquid sets (2026-10-06)."""
    return "Long"


def criteria(f, *, folded: bool = False) -> str:
    """WHY THIS PLAN: each criterion, its value and its rule, on one line — folded to its
    title once the position is open (2026-10-06: the trade is read first)."""
    rows = []
    for c in f["filters"]:
        n, v = c["name"], str(c["value"])
        try:
            if n == "24 h volume":
                rows.append(("24h volume", volume_text(v).replace(" Vol", ""), "over $5M"))
            elif n == "trend":
                a, b = v.replace("close ", "").split(" > EMA 50 ")
                rows.append(("Trend", f"{price_text(a)[1:]} > {float(b):.4g}", "Daily close above the 50 EMA"))
            elif n == "RSI":
                rows.append(("RSI", f"{float(v):.1f}", "Daily, 55 to 75"))
            elif n == "ADX":
                rows.append(("ADX", f"{float(v):.1f}", "Daily, over 22"))
            elif n == "relative strength":
                who, x = v.split("beats ")[1].split(" by ")
                rows.append(("Strength", f"{float(x.split()[0]) * 100:+.1f} % vs {who}",
                             "outperforms BTC or ETH over 7 days"))
            elif n == "structure":
                rows.append(("4h structure", "confirmed", v.replace(" then ", " → ").replace(" between", "")))
            elif n == "24 h change":
                rows.append(("24h change", f"{float(v) * 100:+.1f} %", "at most +30 %"))
            elif n == "7-day change":
                rows.append(("7-day change", f"{float(v) * 100:+.1f} %", "at most +60 %"))
            elif n == "open interest":
                a, b = v.split(" vs ")
                rows.append(("Open interest", f"{float(a) / float(b.split()[0]) * 100 - 100:+.1f} %",
                             "higher than 72 h before"))
            elif n == "funding":
                rows.append(("Funding", f"{float(v) * 100:.4f} %/h", "under 0.01 %/h"))
            else:
                rows.append((n, v, c.get("rule", "")))
        except (ValueError, IndexError):
            rows.append((n, v, c.get("rule", "")))
    title = f"Why this plan · {len(rows)} of {len(rows)} criteria"
    inner = '<div class="crit">' + "".join(
        f'<span class="ok">✓</span><span>{h(k)}</span><span class="val">{h(v)}</span>'
        f'<span class="rule">{h(rule)}</span>' for k, v, rule in rows) + "</div>"
    if folded:
        return f'<details class="card fold"><summary><h3>{h(title)}</h3>{CHEV}</summary>{inner}</details>'
    return f'<div class="card"><h3>{h(title)}</h3>{inner}</div>'


def orders_card(orders, *, coin, number) -> str:
    """A TRADE'S ORDERS: each opens its own receipt, at an address it keeps from
    open to filled (Vincent, 2026-10-06); an order the exchange never named has none."""
    if not orders:
        return ""
    out = '<div class="card"><h3>Orders</h3>'
    for o in orders:
        href = ui.order_href(coin, number, o["oid"]) if o.get("oid") else None
        inner = (f'<div><b>{h(o["title"])}</b><div class="k">{h(o["kind"])}</div></div>'
                 f'<div class="go"><div class="st"><span class="{h(o["cls"])}">{h(o["status"])}</span>'
                 f'<div class="k">{h(o["when"])}</div></div>{CHEV if href else ""}</div>')
        out += f'<a class="ord" href="{h(href)}">{inner}</a>' if href else f'<div class="ord">{inner}</div>'
    return out + "</div>"


def history_card(rows) -> str:
    """THE MARKET'S ORDER HISTORY (Vincent, 2026-10-05): its closed trades and its
    plans not taken, newest first; a closed trade opens its page."""
    if not rows:
        return ""
    out = '<div class="card"><h3>Order history</h3>'
    for r in rows:
        inner = (f'<div><b>{h(r["title"])}</b><div class="k">{h(r["when"])}</div></div>'
                 f'<div class="go"><div class="st"><span class="{h(r["cls"])}">{h(r["result"])}</span>'
                 f'<div class="k">{h(r["r"])}</div></div>{CHEV if r.get("href") else ""}</div>')
        out += (f'<a class="ord" href="{h(r["href"])}">{inner}</a>' if r.get("href")
                else f'<div class="ord">{inner}</div>')
    return out + "</div>"


def dock_decision(f) -> str:
    from . import web
    return (f'<div class="grow"></div><div class="dock">{web.decision_panel(f)}</div>')


def chart_html(p) -> str:
    return ('<div class="chartbox" id="oichart"></div>' + chart.switch_bar("oitf")
            + chart.web_script("oichart", "oitf", p, library_src="lwc.js"))


# -- what the trader's journals say ---------------------------------------------------------

def _clock(ms_: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%a %H:%M:%S")


def _day(ms_: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%a %-d %b %H:%M")


def read_lines(path) -> list:
    """A journal's lines as written; [] when absent or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    except (OSError, ValueError):
        return []


def orders_of(journal: list, f, *, entry_avg=None) -> list:
    """The trade's orders from the executor's journal — by the plan's number: the
    entry (n), the stop (n·1000+…), the Target sale (n·1000+500…) — each with what
    the exchange said: sent, open, filled, cancelled at the exit. A price the
    journal does not hold is not shown."""
    n = (f.get("approval") or {}).get("number")
    if n is None:
        return []
    by_cloid, order = {}, []
    for e in journal:
        if e.get("coin") != f["instrument"]:
            continue
        c = e.get("cloid")
        if e.get("event") == "target" and (e.get("boundary") == n or e.get("boundary", 0) // 1000 == n):
            by_cloid[c] = {"intent": e.get("intent"), "qty": D(str(e["qty"])), "t": e["t"], "ack": False, "oid": None,
                           "filled": D(0), "fill_t": None, "done": False, "trigger": None}
            order.append(c)
        elif c in by_cloid:
            o = by_cloid[c]
            if e["event"] == "ack":
                o["ack"], o["oid"] = True, e.get("oid")
            elif e["event"] == "fill":
                o["filled"], o["fill_t"] = D(str(e.get("total", e.get("qty")))), e["t"]
            elif e["event"] == "stop":
                o["trigger"] = D(str(e["trigger_px"]))
            elif e["event"] == "reconciled" and o["intent"] != "open":
                o["done"] = True
    out = []
    for c in order:
        o = by_cloid[c]
        q = f"{o['qty'].normalize():f}"
        if o["filled"] >= o["qty"] > 0:
            status, cls, when = "Filled", "ok", _clock(o["fill_t"] * 1000)
        elif o["done"]:
            status, cls, when = "Cancelled", "x", ""
        elif o["ack"]:
            status, cls, when = "Open", "", f"since {_clock(o['t'] * 1000)}"
        else:
            status, cls, when = "Sent", "", _clock(o["t"] * 1000)
        if o["intent"] == "open":
            title, kind = f"Buy {q}", "Limit IOC"
            if status == "Filled" and entry_avg is not None:
                status = f"Filled {price_text(entry_avg)}"
        elif o["intent"] == "protect":
            title = f"Stop · sell {q}"
            kind = "Stop market" + (f" · trigger {price_text(o['trigger'])}" if o["trigger"] else "")
        elif o["intent"] == "take_profit":
            title, kind = f"Take profit · sell {q}", f"Limit · {price_text(f['target']['price'])}"
        else:
            title, kind = f"{o['intent'].capitalize()} · {q}", "Reduce only"
        out.append({"title": title, "kind": kind, "status": status, "cls": cls, "when": when,
                    "oid": o["oid"], "intent": o["intent"], "qty": o["qty"], "sent_t": o["t"],
                    "trigger": o["trigger"], "open": status == "Open"})
    return out


def closed_at(trades: list) -> dict:
    """{intention: close instant} from the trader's log."""
    return {l["intention_id"]: l["at_ms"] for l in trades if l.get("event") == "closed"}


def reference_outcome(f) -> "tuple | None":
    """(P&L in dollars, R, incomplete) of a plan not taken, from its reference
    follow: its size at the reference entry, out at the follow's exit — gross,
    marked incomplete when the follow says so. None without an exit."""
    res, w = f.get("result") or {}, f.get("entry_window") or {}
    exit_ = (res.get("exit") or {}).get("price")
    entry = w.get("triggered_price")
    if exit_ is None or entry is None:
        return None
    entry, exit_, stop = D(str(entry)), D(str(exit_)), D(f["initial_stop"])
    pnl = D(f["size_ref"]) * (exit_ - entry)
    r = _q((exit_ - entry) / (entry - stop), "0.1") if entry > stop else None
    return pnl, r, res.get("state") == "incomplete"


def trade_views(f) -> list:
    """EACH TRADE OF THE PLAN as a fiche of its own (2026-10-05: one plan may be
    traded again after a trade closed by hand): those moved to its history,
    then the one in `execution` once declared — each with its own number and
    intention in `approval`, and its page (`file`). A fiche written before has
    one trade at most: its execution."""
    out = []
    for t in f.get("trades") or []:
        out.append(dict(f, approval=dict(f["approval"] or {}, number=t["number"],
                                         intention_id=t["intention_id"]),
                        execution=t["execution"], trade_result=t["trade_result"], trades=[],
                        href=ui.trade_href(f["instrument"], t["number"])))
    if f["execution"]["state"] == "declared" and f.get("approval"):
        out.append(dict(f, href=ui.trade_href(f["instrument"], f["approval"]["number"])))
    return out


def history_rows(fiches, coin, *, summary, closes, now_ms) -> list:
    """`summary`: the trader's log by intention (`testnet.by_intention`)."""
    rows = []
    for f in fiches:
        if f["instrument"] != coin:
            continue
        for v in trade_views(f):
            intention = v["approval"]["intention_id"]
            t = summary.get(intention) or {}
            if t.get("closed"):
                pnl, r = D(t["closed"]["pnl_usd"]), t["closed"].get("r")
                at = closes.get(intention)
                rows.append({"t": at or 0, "title": f"#{v['approval']['number']} · Close long",
                             "when": _day(at) if at else "", "result": money(pnl),
                             "r": r_text(r) if r is not None else "",
                             "cls": "neg" if pnl < 0 else "ok", "href": v["href"]})
        number = (f.get("approval") or {}).get("number") or f["rank"]
        if f["status"] == "closed" and f["execution"]["state"] == "not entered" \
                and not f.get("trades"):
            ref = reference_outcome(f)
            end = ((f.get("result") or {}).get("exit") or {}).get("at") or f["signal_expires_at"]
            rows.append({"t": ms(end), "title": f"#{number} · Not taken", "when": _day(ms(end)),
                         "result": money(ref[0]) if ref else "—",
                         "r": (r_text(ref[1]) if ref and ref[1] is not None else "")
                              + (" · incomplete" if ref and ref[2] else ""),
                         "cls": "x"})
    return sorted(rows, key=lambda x: -x["t"])


# -- the pages ---------------------------------------------------------------------------

def market_file(coin: str) -> str:
    """The market page's FORMER address, now sent on to `ui.market_href`."""
    return f"market-{coin.replace(':', '_').replace('/', '_')}.html"


def _price_now(coin, capture, marks):
    """(price, network) shown: Testnet's when it lists the contract, else Mainnet's."""
    if ":" not in coin and coin in marks:
        return D(str(marks[coin])), "test"
    values = (capture or {}).get("ctx", {}).get(coin)
    return (D(values[1]), "main") if values else (None, "main")


def _live(body: str, coin: str, net: str) -> str:
    """The page's price follows the live stream of its network."""
    return f'<div data-net="{net}" data-coin="{h(coin)}" data-kind="market">{body}</div>'


def again_block(f, n, summary) -> str:
    """BOARD 13 — A PLAN TRADED AGAIN: its validity and its trades closed, then
    what a stop on the new trade would make with them, before Approve."""
    past = f.get("trades") or []
    if not past:
        return ""
    from datetime import datetime, timezone
    first = past[0]["number"]
    until = datetime.fromtimestamp(ms(f["signal_expires_at"]) / 1000, timezone.utc) \
        .astimezone(ui.PARIS).strftime("%a %H:%M")
    k = len(past)
    title = f"Plan #{first} is valid until {until} · {k} trade{'s' if k != 1 else ''} closed"
    said = "A new trade is a new risk."
    known = [((summary or {}).get(t["intention_id"]) or {}).get("closed") for t in past]
    if all(c is not None for c in known):
        done = sum((D(c["pnl_usd"]) for c in known), D(0))
        total = done - n["qty"] * (n["basis"] - n["stop"])
        capital = D(f["reference_capital_usd"])
        said += (f" With the {'closed trade' if k == 1 else f'{k} closed trades'} ({money(done)}), a stop "
                 f"on this one would make {money(total)} on plan #{first}, "
                 f"{_q(abs(total) / capital * 100, '0.1')} % of the ${capital.normalize():f} capital.")
    #: A SUM IS NEVER CUT after its sign: the word joiner keeps « −$1.96 » whole.
    return (f'<div class="why again"><h4>{h(title)}</h4>'
            f'<p>{h(said).replace("−$", "−&#8288;$")}</p></div>')


def plan_view(f, *, candles, capture, marks, account, now_ms, history, summary=None) -> str:
    from . import telegram as tg
    coin = f["instrument"]
    price, net = _price_now(coin, capture, marks)
    n = tg.numbers(f, price=None if price is None else (price, now_ms))
    at_limit = tg.numbers(f, price=(n["limit"], now_ms))
    grey = not ui.executable(f, marks)
    rr = ui.rr_now(f, n["basis"])
    rr_limit = ui.rr_now(f, n["limit"])
    p = chart.payload(f, candles, mode="pre", until_ms=now_ms) if candles else None
    if p:
        #: ONE PRICE PER PAGE: the chart reads the network its header reads (2026-10-06)
        p = dict(p, net=net)
    body = (head(coin, price, back="index.html") + stats(coin, capture, now_ms=now_ms)
            + (chart_html(p) if p else "")
            + again_block(f, n, summary) + strategy(readonly=False)
            + trade_card(f, size=n["qty"], ref=n["basis"], stop=n["stop"], entry_text=price_text(n["basis"]),
                         tag=leverage_tag(n["qty"] * n["basis"], account), account=account, rr=rr, off=grey,
                         worst=(f"{price_text(n['limit'])} · {at_limit['qty'].normalize():f} {ui.short(coin)}"
                                f" · RR {rr_limit}"))
            + f'<div class="timer">{ui.left_text(ms(f["signal_expires_at"]) - now_ms)} left</div>'
            + criteria(f) + history_card(history) + dock_decision(f))
    return ui.shell(f"{ui.short(coin)} plan", "Screener", _live(body, coin, net), tabs=False)


def held_lines(pos, orders, f) -> list:
    """The lines of a position held, from what rests on Testnet: the filled entry,
    the stop now resting (the trailing one once raised), the Target sale."""
    stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
    sale = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
    out = [{"price": float(pos["entry"]), "title": "Entry", "color": "#58a6ff"}]
    if stops:
        out.append({"price": float(stops[-1]["trigger"]), "title": "Stop", "color": "#ef5350"})
    if sale:
        out.append({"price": float(f["target"]["price"]), "title": "Target", "color": "#26a69a"})
    return out


def position_block(f, pos, hl, orders, *, coin) -> str:
    """THE POSITION IN FIVE LINES (Vincent, 2026-10-06: « trop d'infos »): the side and
    Hyperliquid's leverage, the PnL dominant with its R; then one idea per line —
    the size, the entry and the mark, the stop and what it costs, the Target and what
    sells there, the liquidation and the margin — and the rest folded in Details."""
    capital = D(f["reference_capital_usd"])
    size = hl["size"] if hl else pos["size"]
    entry = hl["entry"] if hl else pos["entry"]
    pnl = hl["pnl"] if hl else pos["pnl"]
    stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
    stop = D(str(stops[-1]["trigger"])) if stops else pos["stop"]
    sale = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
    target = D(f["target"]["price"])
    risk = size * (entry - stop)
    r = None if pnl is None or pos["risk"] <= 0 else _q(pnl / pos["risk"], "0.1")
    lev = (f'{hl["leverage"]}× {"cross" if hl["cross"] else "isolated"}' if hl and hl.get("leverage")
           else "")
    trailing = (f.get("trailing") or {}).get("active")
    row = lambda k, v, attr="": f'<div class="hr"><span>{h(k)}</span><b{attr}>{v}</b></div>'
    value = hl["value"] if hl else size * entry
    rows = (row("Size", f"{h(abs(size).normalize())} {h(ui.short(coin))} · ${_q(value, '1'):,}")
            + row("Entry → Mark", f'{h(price_text(entry))} → <span data-px>'
                  f'{h(price_text(pos["mark"])) if pos["mark"] is not None else "—"}</span>')
            + row("Trailing stop" if trailing else "Stop",
                  (f"{h(price_text(stop))} · −${_q(risk):,}" if stops else "being placed"))
            + row("Target", h(price_text(target)) + f" · +${_q(size * (target - entry)):,}"
                  + f" · RR {h(pos['rr'])}")
            + row("Liq. · Margin", (f"{h(price_text(hl['liq']))} · ${_q(hl['margin']):,}"
                                    + (" cross" if hl["cross"] else "")) if hl and hl["liq"] is not None else "—"))
    more = ((row("ROE", h(pct_text(hl["roe"] * 100, "0.1"))) if hl else "")
            + (row("Funding", h(money(hl["funding"]))) if hl else "")
            + row("Risk at the stop", f"{_q(risk / capital * 100, '0.1')} % of ${capital:,.0f}"))
    loss = pnl is not None and pnl < 0
    return (f'<div class="held{" loss" if loss else ""}" data-net="test" data-coin="{h(coin)}" data-kind="held" '
            f'data-entry="{entry}" data-size="{size}" data-risk="{pos["risk"]}">'
            f'<div class="ph"><span class="tag">Long{" · " + h(lev) if lev else ""}</span>'
            f'<div class="pr"><b data-pnl>{h(money(pnl)) if pnl is not None else "—"}</b>'
            f'<em data-r>{h(r_text(r)) if r is not None else ""}</em></div></div>'
            f'<div class="hrs">{rows}</div>'
            f'<details class="more"><summary>Details {CHEV}</summary><div class="hrs">{more}</div></details></div>')


def orders_link(orders, *, coin, number) -> str:
    """THE TRADE'S ORDERS, ONE LINK (Vincent, 2026-10-06: « le bloc Orders n'apporte
    rien, un lien suffit »), under the position: how many rest now."""
    if not orders:
        return ""
    live = sum(1 for o in orders if o.get("open"))
    return (f'<a class="olink" href="{h(ui.trade_href(coin, number))}/orders"><span>Orders</span>'
            f'<span class="sec">{live} open · {len(orders)} in all {CHEV}</span></a>')


def orders_page(f, orders, *, coin, number) -> str:
    """A trade's orders, each opening its receipt."""
    body = (head(coin, None, back=ui.trade_href(coin, number)).replace(
                '<div class="end"><div class="px" data-px>—</div></div>', "")
            + f'<div class="ptitle">#{number} · Orders</div>' + orders_card(orders, coin=coin, number=number))
    return ui.shell(f"{ui.short(coin)} orders", "Positions", body, tabs=False)


def running_view(f, *, candles, capture, marks, account, now_ms, orders, history, hl=None) -> str:
    """A TRADE RUNNING (Vincent, 2026-10-06): the chart first — Testnet's candles, as the
    position —, then the strategy, the position in five lines and the link to its orders;
    on a desktop, the chart on the left and the position on the right, as on
    Hyperliquid. Then the market, the plan's reasons folded, the market's history;
    Close position held at the bottom."""
    from . import web
    coin = f["instrument"]
    mark = marks.get(coin)
    pos = web.position(f, mark)
    p = chart.payload(f, candles, mode="post") if candles else None
    if p:
        p = dict(p, held=held_lines(pos, orders, f), net="test")
    number = f["approval"]["number"]
    body = (head(coin, mark, back="index.html") + stats(coin, capture, now_ms=now_ms)
            + '<div class="tgrid"><div class="tchart">' + (chart_html(p) if p else "") + "</div>"
            + '<div class="tside">' + strategy(readonly=True) + position_block(f, pos, hl, orders, coin=coin)
            + orders_link(orders, coin=coin, number=number) + "</div></div>"
            + criteria(f, folded=True) + history_card(history) + dock_decision(f))
    return ui.shell(f"{ui.short(coin)} position", "Positions", _live(body, coin, "test"), tabs=False)


def standard_view(coin, *, candles, capture, scan, now_ms, history) -> str:
    """A MARKET WITHOUT A PLAN NOW: its bar, its chart with the previous week's
    high and low, what the last scan said of it, its order history."""
    price, net = _price_now(coin, capture, {})
    levels = chart.previous_week(candles, now_ms=now_ms) if candles else ()
    p = chart.market_payload(coin, candles, levels=levels)
    said = ""
    if scan:
        when = paris(scan.get("signal_close_ms") or scan["decision_ms"])
        if coin in (scan.get("without_structure") or []):
            said = f"Daily criteria met at the {when} scan · no 4h structure yet."
        elif coin in (scan.get("excluded") or {}):
            said = f"At the {when} scan: {scan['excluded'][coin]}."
    body = (head(coin, price, back="index.html") + stats(coin, capture, now_ms=now_ms) + chart_html(p)
            + strategy(readonly=False)
            + f'<div class="why"><h4>No plan now</h4>' + (f"<p>{h(said)}</p>" if said else "") + "</div>"
            + history_card(history))
    return ui.shell(market_name(coin), "Screener", _live(body, coin, net), tabs=False)


def pages(fiches, *, root, capture, marks, scan, now_ms, account=None, numbers=None, held=None) -> dict:
    """Every market page, at its address (`ui.market_href`): a plan to decide, a trade
    running, or the standard view — for each plan's market and each captured market
    (reached from the search). A plan with a number is also at its trade's address
    (`ui.trade_href`), the same page. `numbers`: `{card number: plan_id}` of every
    proposal — a number re-proposed since leads to its plan's page now. The former
    addresses (`plan-<id>.html`, `market-<coin>.html`) lead to the new ones."""
    from . import testnet, trader
    files = {chart.LIBRARY_FILE: chart.library()}
    journal = read_lines(trader.paths(root)["journal"]) if root else []
    trades = read_lines(trader.paths(root)["trades"]) if root else []
    summary, closes = testnet.by_intention(trades), closed_at(trades)
    candles_of = (lambda c: chart.load_candles(root, c)) if root else (lambda c: [])
    hist = lambda c: history_rows(fiches, c, summary=summary, closes=closes, now_ms=now_ms)
    current, by_id = {}, {f["plan_id"]: f for f in fiches}
    for f in fiches:
        coin = f["instrument"]
        if ui.is_open(f):
            entry = (summary.get(f["approval"]["intention_id"]) or {}).get("entry") or {}
            page = running_view(f, candles=candles_of(coin), capture=capture, marks=marks, account=account,
                                now_ms=now_ms, orders=orders_of(journal, f, entry_avg=entry.get("avg")),
                                history=hist(coin), hl=(held or {}).get(coin))
            current[coin] = page
        elif f.get("status") == "active" and f.get("entry_window") and f.get("target") \
                and f["execution"]["state"] == "not entered" and now_ms < ms(f["signal_expires_at"]):
            page = plan_view(f, candles=candles_of(coin), capture=capture, marks=marks, account=account,
                             now_ms=now_ms, history=hist(coin), summary=summary)
            current.setdefault(coin, page)
        else:
            continue
        if (f.get("approval") or {}).get("number"):
            files[ui.file_of(ui.page_href(f))] = page
    coins = set((capture or {}).get("ctx", {})) | {f["instrument"] for f in fiches}
    for coin in coins:
        page = current.get(coin) or standard_view(coin, candles=candles_of(coin), capture=capture, scan=scan,
                                                  now_ms=now_ms, history=hist(coin))
        files[ui.file_of(ui.market_href(coin))] = page
        files[market_file(coin)] = ui.redirect(ui.market_href(coin))
    #: A NUMBER WITHOUT ITS OWN PAGE — re-proposed since, or a plan not taken —
    #: leads to its plan's page now (a closed trade's page is `trades.pages`').
    known = {(f["instrument"], (f.get("approval") or {}).get("number")) for f in fiches}
    for n, pid in sorted((numbers or {}).items()):
        f = by_id.get(pid)
        if f is not None and (f["instrument"], n) not in known:
            files.setdefault(ui.file_of(ui.trade_href(f["instrument"], n)), ui.redirect(ui.page_href(f)))
    for f in fiches:
        files[f"plan-{f['plan_id']}.html"] = ui.redirect(ui.page_href(f))
        target = ui.file_of(ui.page_href(f))
        files.setdefault(target, ui.redirect(ui.market_href(f["instrument"])))
    return files
