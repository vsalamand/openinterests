"""A TRADE SIGNAL ON AVAX, AS THE BREAK / BOUNCE PASS WRITES IT (`ideas/hypotheses_pass.py`): its registry lines — birth,
Ready, signal — in the registry's format (`ideas/registry.py`, `hypotheses.judge`'s lines) and the views of the last
close (`VIEWS`), at the asset scene's prices (`tests/test_asset_page.scene`: AVAX at 10.5). The engine's own output on
its built series is read by `tests/test_signal_card.py` too (`test_the_reader_reads_the_engines_own_output`).

THE READY: a long Break of the level 10.0, born four closes ago, confirmed at the close before the last (so that every hour of the last block is its life): its zone 10.40 (the
event's close) to 10.60 (its worst price), stop 9.8, target 11.6, its net RR the engine's (1.2), six 4h candles of validity. Its candles
since: every closed hour and 4h block inside the zone, none touching its stop, its far edge or its target."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.ideas import registry

H, H4 = hx.H, hx.H4
COIN = "AVAX"
PLAN = {"close": "10.4", "worst": "10.6", "stop": "9.8", "target": "11.6"}
#: THE FIRST DEX'S TAKER FEE (`hypotheses_pass.BASE_TAKER`): the plan's net RR is the engine's (`hypotheses.net_rr`)
FEE = hp.BASE_TAKER


def identity(now_ms: int, side="long", scenario="break") -> str:
    return f"{COIN}:{side}:{scenario}:{now_ms // H4 * H4 - 12 * H4}"


def _sha() -> str:
    return hp.rules_in_force()["sha256"]


def _line(ident, event, close_ms, side, scenario, **more):
    head = {"system_id": hx.SYSTEM, "version": 1, "sha256": _sha(), "mode": None, "close_ms": close_ms, "coin": COIN}
    body = dict(head, kind=hx.KIND, event=event, hypothesis=ident, setup_id=scenario, scenario=scenario, side=side,
                **more)
    body["id"] = f"{hx.SYSTEM}/v1/{ident}/{event}"
    return body


def write(root, now_ms: int, *, state="ready", side="long", scenario="break", universe="Crypto", ended=None,
          publishable=True, plan=None, born_ago=3, level="10.0", invalidation="9.5", objective=None, tolerance=None):
    """The registry's lines and the views of the last close for one AVAX hypothesis; `ended` its end's reason, written
    by a pass. Returns its identity."""
    root = Path(root)
    last = now_ms // H4 * H4
    close = last - H4
    ident = identity(now_ms, side, scenario)
    born = close - born_ago * H4
    lines = [_line(ident, hx.BORN, born, side, scenario, level=level, first_contact_ms=born - 9 * H4,
                   contacts=[born - 9 * H4, born - 5 * H4], invalidation=invalidation, floor=invalidation,
                   tolerance=tolerance, objective=objective, objective_kind="the range's other edge" if objective else None,
                   aligned=False, configuration=hx.NAMES[(scenario, False)], born_ms=born)]
    pl = dict(PLAN, **(plan or {}))
    s = hx.SIDES[side]
    pl.setdefault("net_rr", str(hx.net_rr(s=s, worst=D(pl["worst"]), stop=D(pl["stop"]), target=D(pl["target"]),
                                          fee_rate=FEE)))
    if state == "ready":
        pl = dict(pl, valid_until_ms=str(close + 6 * H4), target_kind="next strong level")
        lines.append(_line(ident, hx.CONFIRMED, close, side, scenario, published_ms=close + 15 * 60_000,
                           at_confirmation={"participation": "usual", "positioning": "steady"}, plan=pl,
                           publishable=publishable, held=None if publishable else "held"))
        sig = {"system_id": hx.SYSTEM, "version": 1, "sha256": _sha(), "mode": None, "close_ms": close, "coin": COIN,
               "kind": "signal", "event": "signal", "hypothesis": ident, "setup_id": scenario, "side": side,
               "signal_ms": close, "published_ms": close + 15 * 60_000, "E": pl["worst"], "P": pl["stop"],
               "C": pl["target"], "universe": universe, "id": f"{hx.SYSTEM}/v1/{ident}/signal"}
        lines.append(sig)
    if ended:
        lines.append(_line(ident, hx.END, close, side, scenario, reason=ended, state=state, ended_ms=close))
    registry.append(root, lines)
    view = {"coin": COIN, "identity": ident, "state": state, "side": side, "scenario": scenario, "level": level,
            "invalidation": invalidation, "configuration": hx.NAMES[(scenario, False)], "distance_atr_daily": "0.1",
            "execution": None, "plan": pl if state == "ready" else None, "universe": universe, "elements": {},
            "publishable": publishable, "held": None}
    hp.write_views(root, {"system_id": hx.SYSTEM, "version": 1, "close_ms": last, "at_ms": last + 15 * 60_000,
                          "views": [view]})
    return ident


def candles(now_ms: int, *, low="10.45", high="10.55", touch_at=None, touch=None, missing=()) -> dict:
    """The market's closed 1h and 4h candles over the last 26 hours, every one inside the zone — `touch` `{h|l: price}`
    on the hour starting `touch_at`; the hours in `missing` left out (their 4h block too)."""
    out = {"1h": [], "4h": []}
    for iv, step in (("1h", H), ("4h", H4)):
        t = (now_ms - 26 * H) // step * step
        while t + step <= now_ms:
            k = {"t": t, "o": D("10.5"), "h": D(high), "l": D(low), "c": D("10.5"), "v": D(1)}
            if touch and touch_at is not None and t <= touch_at < t + step:
                k.update({x: D(v) for x, v in touch.items()})
            if not any(t <= m < t + step for m in missing):
                out[iv].append(k)
            t += step
    return out


def minutes(now_ms: int, *, touch=None, missing=()) -> list:
    """The 1m candles closed since the hour under way began, inside the zone — `touch` `{h|l: price}` on the first."""
    out, t = [], now_ms // H * H
    while t + 60_000 <= now_ms:
        k = {"t": t, "o": D("10.5"), "h": D("10.52"), "l": D("10.48"), "c": D("10.5"), "v": D(1)}
        if touch and t == now_ms // H * H:
            k.update({x: D(v) for x, v in touch.items()})
        if t not in missing:
            out.append(k)
        t += 60_000
    return out


def reads(monkeypatch, desk, now_ms, *, mark="10.5", fail=False, minute_touch=None, minute_missing=(), **kw):
    """THE SERVER'S OWN READS OF THE SIGNAL'S PRICES (`Desk._signal_reads`, Mainnet's in the product), replaced by the
    scene's: its mark, its closed candles and the minutes of the hour under way; `fail`, a read that fails. Returns the
    calls seen."""
    seen = []
    got = candles(now_ms, **kw)
    mins = minutes(now_ms, touch=minute_touch, missing=minute_missing)

    def read(coin, at_ms):
        seen.append((coin, at_ms))
        if fail:
            raise TimeoutError("the signal's prices are late")
        return (None if mark is None else D(mark)), (lambda c, iv, _n: got[iv] if c == coin else []), mins
    monkeypatch.setattr(type(desk), "_signal_reads", lambda self, coin, at_ms: read(coin, at_ms))
    return seen


def registry_bytes(root) -> bytes:
    p = registry.path(root, hx.SYSTEM)
    return p.read_bytes() if p.exists() else b""


def views_json(root) -> dict:
    return json.loads((Path(root) / hp.VIEWS).read_text())


def chart(root, now_ms: int, *, broke: bool = True, close=None) -> None:
    """THE MARKET'S KEPT 4h CANDLES (`chart.save_candles`, what the page's chart opens on): a range under the level 10.0,
    its highs at the level on its two contacts, then — `broke` — the break above it and the price in the zone."""
    from openinterests.market import chart as ch
    last = now_ms // H4 * H4
    born = last - H4 - 3 * H4
    contacts = {born - 9 * H4, born - 5 * H4}
    out = []
    for i in range(60, 0, -1):
        t = last - i * H4
        wave = D(str((i % 7) * 0.04))
        if broke and t >= last - 2 * H4:
            o, c = (D("9.95"), D("10.45")) if t == last - 2 * H4 else (D("10.45"), D("10.5"))
            lo, hi = o - D("0.05"), c + D("0.05")
        else:
            o, c = D("9.7") + wave, D("9.75") + wave / 2
            lo, hi = min(o, c) - D("0.08"), max(o, c) + D("0.06")
        if t in contacts:
            hi = D("10.0")
        out.append({"t": t, "o": o, "h": max(hi, o, c), "l": min(lo, o, c), "c": c, "v": D(1000)})
    if close is not None:
        #: THE LAST CANDLE CLOSES AT THE SCENE'S PRICE (UX review of e033eb34, finding 1): the chart says what the header
        #: says
        k = out[-1]
        c = D(close)
        out[-1] = dict(k, c=c, h=max(k["h"], c), l=min(k["l"], c))
    ch.save_candles(root, {COIN: out}, close_ms=last)


def bounce_chart(root, now_ms: int) -> None:
    """A BOUNCE'S MARKET: a range above the support 10.0, its lows at the level on its two contacts, none since the
    hypothesis's birth within the contact band."""
    from openinterests.market import chart as ch
    last = now_ms // H4 * H4
    born = last - H4 - 3 * H4
    contacts = {born - 9 * H4, born - 5 * H4}
    out = []
    for i in range(60, 0, -1):
        t = last - i * H4
        wave = D(str((i % 7) * 0.05))
        o, c = D("10.4") + wave, D("10.45") + wave / 2
        lo, hi = min(o, c) - D("0.08"), max(o, c) + D("0.08")
        if t in contacts:
            lo = D("10.0")
        out.append({"t": t, "o": o, "h": hi, "l": lo, "c": c, "v": D(1000)})
    ch.save_candles(root, {COIN: out}, close_ms=last)
