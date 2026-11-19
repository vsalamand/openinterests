#!/usr/bin/env python3
"""THE CAMPAIGN REVIEW (PILOTAGE §4, « Le bilan de campagne » ; Vincent 2026-10-15: « Prépare dès maintenant le
bilan de campagne, puis complète-le jusqu'au 18 octobre ») — per trade, the decision, the orders sent, the fills,
the exit and the net R read on Testnet; per strategy, what it issued and why it did not; the account at each GO;
the incidents and the GO timeline. A family without a signal is counted, never judged failing for that reason.

Two steps, never mixed:

    # 1. TESTNET'S PUBLIC READS (no key, no order): fills, funding, account, portfolio history
    python scripts/machine/campaign_review.py fetch --snapshot SNAP --account 0x…
    # 2. THE REVIEW — PURE and deterministic: it reads SNAP only, never the network nor the clock
    python scripts/machine/campaign_review.py render --snapshot SNAP --campaign strategies-testnet-2026-10-11 \\
        [--draft] --out docs/history/reviews/CAMPAIGN-2026-10-18.md

SNAP mirrors `/var/lib/openinterests` — `approval/`, `momentum-breakout/testnet/`,
`momentum-breakout/recommendations/`, `momentum-breakout/strategies/`, copied read-only — plus `testnet-public/`,
written by `fetch`. The net R is the definition in force (docs/machine/SWING-PRODUCT-MANDATE.md, « La définition du
R »), computed by `testnet.net_result`: never redefined here.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research import activations  # noqa: E402
from openinterests.research import recommendations as recs  # noqa: E402
from openinterests.app import market_page as market, trades  # noqa: E402
from openinterests.research.momentum_breakout import testnet, trader  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.research.strategies import engine  # noqa: E402

PUBLIC = "testnet-public"
MB = "momentum-breakout"
APPROVAL = "approval"
#: AN EXIT AS PLANNED: the stop or the Target. Any other is an incident (a margin close, a close before
#: protection) or Vincent's own close — said, never hidden in a total.
PLANNED_EXITS = ("stop", "target", "trailing stop")
MARGIN_EXITS = ("cross margin", "liquidation too close")
GO_NAME = re.compile(r"^go-(\d{4}-\d{2}-\d{2})-([0-9a-f]{7,40})\.json$")


# -- reading ------------------------------------------------------------------------------------------------

def _jsonl(path: Path) -> list:
    if not path.exists():
        return []
    out = []
    for x in path.read_text().splitlines():
        if x.strip():
            try:
                out.append(json.loads(x))
            except ValueError:
                continue
    return out


def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _ms(text) -> "int | None":
    """An ISO instant (« …Z », with or without its fraction) in milliseconds; None when absent."""
    if not text:
        return None
    t = str(text).replace("Z", "+00:00")
    return int(round(datetime.fromisoformat(t).timestamp() * 1000))


def _at(ms, *, date=True) -> str:
    if ms is None:
        return "—"
    fmt = "%Y-%m-%d %H:%M:%S" if date else "%H:%M:%S"
    return datetime.fromtimestamp(int(ms) / 1000, timezone.utc).strftime(fmt)


def _usd(x, *, sign=True) -> str:
    if x is None:
        return "—"
    x = D(str(x)).quantize(D("0.01"))
    return f"{x:+}" if sign else f"{x}"


def _r(x) -> str:
    return "—" if x is None else f"{D(str(x)).quantize(D('0.01')):+}R"


def _px(x) -> str:
    """A price or a quantity: an average's long tail cut at eight decimals, never a float's."""
    if x is None:
        return "—"
    x = D(str(x))
    if x.as_tuple().exponent < -8:
        x = x.quantize(D("1e-8"))
    return format(x.normalize(), "f")


def _v(version) -> str:
    return "(plan antérieur au moteur commun)" if version is None else f"v{version}"


def _short(addr: str) -> str:
    return f"{addr[:6]}…{addr[-4:]}" if addr and len(addr) > 12 else str(addr)


# -- the model ----------------------------------------------------------------------------------------------

def gos(snap: Path, campaign: str) -> list:
    """THE GOs of the campaign, by their opening instant: the archived ones (`go-<date>-<commit>.json`, the commit
    the GO authorized) and the one in force (`go.json`), once each."""
    d = snap / MB / trader.TESTNET_DIR
    out = {}
    for p in sorted(d.glob("go*.json")) if d.exists() else []:
        g = _json(p, {})
        if g.get("campaign") != campaign:
            continue
        m = GO_NAME.match(p.name)
        at = _ms(g["not_before"])
        row = out.setdefault(at, {"at_ms": at, "not_after_ms": _ms(g["not_after"]), "commit": None,
                                  "in_force": False, "modules": len(g.get("modules_sha256") or {}),
                                  "account": g["account"]})
        if m:
            row["commit"] = m.group(2)
        if p.name == trader.GO:
            row["in_force"] = True
    return [out[k] for k in sorted(out)]


def _portfolio(snap: Path) -> list:
    """Every perp account-value point Testnet served, merged from each saved read (the history rolls off: a week
    read on the 18th no longer holds the 11th)."""
    pts = {}
    for p in sorted((snap / PUBLIC).glob("portfolio*.json")):
        for name, d in _json(p, []) or []:
            if name.startswith("perp"):
                for t, v in d.get("accountValueHistory") or []:
                    pts[int(t)] = D(str(v))
    return sorted(pts.items())


def value_at(points: list, ms: int) -> "tuple | None":
    """The last account-value point at or before `ms`: (its instant, its value), or None."""
    got = [p for p in points if p[0] <= ms]
    return got[-1] if got else None


def _orders(journal: list, number: int) -> list:
    """A trade's own orders, attributed by their journal boundary (`trader.PER_TRADE`), never by resemblance."""
    lo, hi = number * trader.PER_TRADE, (number + 1) * trader.PER_TRADE
    out = {}
    for l in journal:
        if l.get("event") == "target" and (l.get("boundary") == number or lo <= int(l.get("boundary") or -1) < hi):
            out[l["cloid"]] = {"cloid": l["cloid"], "boundary": l["boundary"], "intent": l.get("intent"),
                               "kind": l.get("kind") or l.get("intent"), "qty": l.get("qty"), "side": l.get("side"),
                               "at_ms": int(l["t"]) * 1000, "oid": None, "trigger_px": None, "filled": None,
                               "closed": None}
    for l in journal:
        o = out.get(l.get("cloid"))
        if o is None:
            continue
        if l["event"] == "ack":
            o["oid"] = l.get("oid")
        elif l["event"] == "stop":
            o["trigger_px"] = l.get("trigger_px")
        elif l["event"] == "fill":
            o["filled"] = l.get("total", l.get("qty"))
        elif l["event"] == "closed":
            o["closed"] = l.get("why") or l.get("reason")
    return sorted(out.values(), key=lambda o: (o["at_ms"], o["boundary"]))


ROLE = {"open": "entrée", "stop": "stop", "protect": "stop", "take_profit": "Target", "close": "fermeture"}


def _strategy_of(rec, proposal) -> dict:
    if rec:
        s = rec["strategy"]
        return {"id": s["id"], "name": s.get("name") or s["id"], "version": s.get("version"),
                "sha12": (s.get("sha256") or "")[:12]}
    sid = ((proposal or {}).get("strategy_id") or "?").split(":", 1)[-1]
    found = re.search(r" v(\d+) ([0-9a-f]{12})", (proposal or {}).get("objective", ""))
    return {"id": sid, "name": sid, "version": int(found.group(1)) if found else None,
            "sha12": found.group(2) if found else ""}


def _rec_id(proposal) -> "str | None":
    found = re.match(r"recommendation (\S+) ·", (proposal or {}).get("objective", ""))
    return found.group(1) if found else None


def collect(snap, campaign: str) -> dict:
    """Everything the review says, read from the snapshot: pure — no network, no clock."""
    snap = Path(snap)
    root = snap / MB
    tdir = root / trader.TESTNET_DIR
    read = _json(snap / PUBLIC / "read.json", {}) or {}
    as_of = read.get("read_at_ms")
    if as_of is None:
        raise SystemExit("no testnet-public/read.json: run `fetch` first — the review is dated by that read")
    go_rows = gos(snap, campaign)
    if not go_rows:
        raise SystemExit(f"no GO of the campaign {campaign} in the snapshot")
    start, end = go_rows[0]["at_ms"], max(g["not_after_ms"] for g in go_rows)
    account = go_rows[-1]["account"]
    #: THE CAMPAIGN'S WINDOW ENDS AT ITS END, whenever the review is read: a pass or a proposal after it is no one's
    until = min(as_of, end)
    log = _jsonl(tdir / trader.TRADES)
    journal = _jsonl(tdir / trader.JOURNAL)
    fills = _json(snap / PUBLIC / "fills.json", None)
    funding = _json(snap / PUBLIC / "funding.json", None)
    by_oid = {}
    for f in fills or []:
        by_oid.setdefault(f.get("oid"), []).append(f)
    intentions = _jsonl(snap / APPROVAL / trader.INTENTIONS)
    decisions = _jsonl(snap / APPROVAL / trader.DECISIONS)
    quotes = _jsonl(snap / APPROVAL / "quotes.jsonl")
    records = {r["id"]: r for r in recs.read(root)}
    proposals = {l["intention_id"]: l for l in intentions if l.get("event") == "proposée"}
    after = {}
    for l in intentions:
        if l.get("event") != "proposée":
            after.setdefault(l["intention_id"], []).append(l)
    decided = {}
    for l in decisions:
        if l.get("event") in ("approuvée", "refusée"):
            decided[l["intention_id"]] = l["event"]
    quote_at = {}
    for q in quotes:
        quote_at.setdefault((q["intention_id"], q["event"]), q["at_ms"])

    def inside(ms):
        return ms is not None and start <= ms <= until

    def note_of(ident):
        return [l for l in log if l.get("intention_id") == ident]

    def messages_of(ident):
        last = {}
        for l in log:
            if l.get("event") == "message" and str(l.get("key", "")).startswith(ident + ":"):
                last[l["key"]] = l["state"]
        return last

    #: THE ISOLATED MARGIN, FIRST SET BY THE TRADER: a trade sent before it was opened without the rule
    first_margin = min((l["at_ms"] for l in log if l.get("event") == "margin"), default=None)
    first_check = min((l["at_ms"] for l in log if l.get("event") == "margin_checked"), default=None)
    out_trades, no_trades = [], []
    for l in log:
        if l.get("event") not in ("sent", "no_trade") or not inside(l.get("at_ms")):
            continue
        ident = l["intention_id"]
        prop = proposals.get(ident)
        rec = records.get(l.get("plan_id")) or records.get(_rec_id(prop) or "")
        base = {"ident": ident, "coin": l["coin"], "plan_id": l.get("plan_id"),
                "strategy": _strategy_of(rec, prop),
                "side": (rec or {}).get("direction") or ("short" if "short" in (prop or {}).get("exposure_after", "")
                                                         else "long"),
                "issued_ms": _ms((rec or {}).get("issued_at")), "proposed_ms": _ms((prop or {}).get("not_before")),
                "approve_ms": quote_at.get((ident, "shown")), "confirm_ms": quote_at.get((ident, "confirmed")),
                "decision": decided.get(ident), "at_ms": l["at_ms"]}
        if l["event"] == "no_trade":
            no_trades.append(dict(base, number=int(re.search(r"-(\d+)-", ident).group(1)), why=l.get("why")))
            continue
        number = int(l["number"])
        lines = note_of(ident)
        orders = _orders(journal, number)
        mine = [x for o in orders for x in by_oid.get(o["oid"], [])] if fills is not None else None
        short = base["side"] == "short"
        stop = (rec or {}).get("stop")
        closed = next((x for x in lines if x["event"] == "closed"), None)
        entry = next((x for x in lines if x["event"] == "entry"), None)
        res = (testnet.net_result(mine, funding, coin=l["coin"], stop=stop, short=short)
               if mine and stop is not None else None)
        entry_side, exit_side = ("A", "B") if short else ("B", "A")
        ins = [x for x in mine or [] if x["side"] == entry_side]
        outs = [x for x in mine or [] if x["side"] == exit_side]
        t = dict(base, number=number, ask=l.get("ask"), limit=l.get("limit_px"), quantity=l.get("quantity"),
                 orders=orders, stop=stop, target=((rec or {}).get("target") or {}).get("price"),
                 entry_fills=len(ins), exit_fills=len(outs),
                 entry_qty=sum((D(x["sz"]) for x in ins), D(0)) if ins else None,
                 exit_qty=sum((D(x["sz"]) for x in outs), D(0)) if outs else None,
                 entry_avg=trades._avg(ins), exit_avg=trades._avg(outs),
                 entry_ms=min((int(x["time"]) for x in ins), default=None),
                 exit_ms=max((int(x["time"]) for x in outs), default=None),
                 closed_ms=closed["at_ms"] if closed else None, outcome=closed["outcome"] if closed else None,
                 recorded={k: (closed or {}).get(k) for k in ("pnl_usd", "r", "funding_usd", "net_usd", "r_net")},
                 recorded_entry=entry, res=res, lines=lines, messages=messages_of(ident),
                 margin=[x for x in lines if x["event"] in ("margin", "margin_checked")])
        t["anomalies"] = anomalies(t, fills_read=fills is not None, funding_read=funding is not None,
                                   first_margin_ms=first_margin)
        out_trades.append(t)

    strategies = by_strategy(snap, records, proposals, after, decided, out_trades, no_trades,
                             start=start, as_of=until)
    points = _portfolio(snap)
    state = _json(snap / PUBLIC / "clearinghouse.json", None)
    open_orders = _json(snap / PUBLIC / "open-orders.json", None)
    timeline = chronology(go_rows, journal, log, out_trades, no_trades, root, start=start, as_of=until)
    #: EACH CODE PERIOD, from a GO to the next (the last to the end): what Telegram proposed, which orders left
    bounds = [g["at_ms"] for g in go_rows[1:]] + [until + 1]
    for g, hi in zip(go_rows, bounds):
        g["proposed"] = sum(1 for p in proposals.values() if g["at_ms"] <= (_ms(p.get("not_before")) or 0) < hi)
        g["orders"] = [t["number"] for t in sorted(out_trades, key=lambda t: t["at_ms"]) if g["at_ms"] <= t["at_ms"] < hi]
    return {"campaign": campaign, "account": account, "start_ms": start, "end_ms": end, "as_of_ms": as_of,
            "gos": [dict(g, value=value_at(points, g["at_ms"])) for g in go_rows],
            "now": {"value": (D(str(state["marginSummary"]["accountValue"])) if state else None),
                    "positions": (len([p for p in state.get("assetPositions") or []
                                       if D(str(p["position"]["szi"])) != 0]) if state else None),
                    "open_orders": len(open_orders) if open_orders is not None else None},
            "trades": sorted(out_trades, key=lambda t: t["at_ms"]), "no_trades": no_trades,
            "first_margin_ms": first_margin, "first_check_ms": first_check,
            #: THE ACCOUNT'S TRADES BEFORE THE CAMPAIGN (an earlier campaign's): outside this review, never in its totals
            "earlier": sorted(int(l["number"]) for l in log if l.get("event") == "sent" and l["at_ms"] < start
                              and any(x.get("event") == "entry" and x.get("intention_id") == l["intention_id"]
                                      for x in log)),
            "strategies": strategies, "timeline": timeline,
            "data_notes": data_notes(proposals, after, decided, out_trades, root, start=start, as_of=until,
                                     fills=fills, funding=funding)}


def anomalies(t: dict, *, fills_read: bool, funding_read: bool, first_margin_ms=None) -> list:
    """WHAT DIFFERS FROM THE PLANNED CYCLE, each a fact read in the files — never a judgment of the strategy."""
    out = []
    res, rec = t["res"], t["recorded"]
    if not fills_read:
        out.append("fills de Testnet non lus : résultat inconnu")
    elif not t["entry_fills"]:
        out.append("aucun fill d'entrée trouvé sur Testnet pour les ordres du journal")
    if t["outcome"] in MARGIN_EXITS:
        out.append(f"sortie par la vérification de marge (« {t['outcome']} »), ni stop ni Target")
    elif t["outcome"] and t["outcome"] not in PLANNED_EXITS:
        out.append(f"sortie « {t['outcome']} », ni stop ni Target")
    if t["outcome"] is None:
        out.append("position ouverte à la date des données")
    #: A FAULT IS « holds: false » ONLY — « holds: null » is a margin not read (swing mandate, lot 1a)
    if any(m["event"] == "margin_checked" and m.get("holds") is False for m in t["margin"]):
        why = next(m.get("why") for m in t["margin"] if m["event"] == "margin_checked" and m.get("holds") is False)
        out.append(f"marge relue non conforme : {why}")
    if not any(m["event"] == "margin" for m in t["margin"]):
        if first_margin_ms is None or t["at_ms"] < first_margin_ms:
            out.append("ouvert sans marge isolée : envoyé avant la première ligne `margin` du journal"
                       + (f" ({_at(first_margin_ms)})" if first_margin_ms else ""))
        else:
            out.append("aucune marge isolée posée par le négociant pour cet ordre (aucune ligne `margin`)")
    if t["entry_qty"] is not None and t["quantity"] is not None and t["entry_qty"] < D(str(t["quantity"])):
        out.append(f"fill partiel : {_px(t['entry_qty'])} rempli sur {_px(t['quantity'])} envoyé")
    if t["entry_avg"] is not None and t["limit"] is not None:
        lim = D(str(t["limit"]))
        if (t["entry_avg"] < lim) if t["side"] == "short" else (t["entry_avg"] > lim):
            out.append(f"entrée moyenne {_px(t['entry_avg'])} au-delà de la limite {_px(lim)}")
    stop = D(str(t["stop"])) if t["stop"] is not None else None
    for o in t["orders"]:
        if o["trigger_px"] is not None and stop is not None:
            trig = D(str(o["trigger_px"]))
            if (trig > stop) if t["side"] == "short" else (trig < stop):
                out.append(f"stop posé à {_px(trig)}, plus loin que le stop du plan {_px(stop)}")
    if not any(o["trigger_px"] is not None for o in t["orders"]) and t["entry_fills"]:
        out.append("aucun stop posé n'est lu dans le journal")
    if res and t["outcome"] is not None:
        if rec.get("pnl_usd") is not None and D(str(rec["pnl_usd"])) != res["pnl_usd"]:
            out.append(f"résultat brut enregistré {_usd(rec['pnl_usd'])} $ ≠ recalculé {_usd(res['pnl_usd'])} $")
        if rec.get("r_net") is not None and res.get("r_net") is not None and D(str(rec["r_net"])) != res["r_net"]:
            out.append(f"R net enregistré {_r(rec['r_net'])} ≠ recalculé {_r(res['r_net'])}")
        if rec.get("r_net") is None:
            out.append("le négociant n'a enregistré que le R brut (sortie antérieure au R net) : R net recalculé ici")
        if res.get("r_net") is not None and res["r_net"] < D(-1):
            out.append(f"perte nette au-delà de −1R ({_r(res['r_net'])}) : glissement au stop, frais et funding compris")
    if not funding_read:
        out.append("funding de Testnet non lu : R net inconnu")
    lost = sorted(k.split(":", 1)[1] for k, s in t["messages"].items() if s in ("failed", "sending"))
    if lost:
        out.append("message(s) Telegram à la livraison inconnue ou échouée : " + ", ".join(lost))
    if t["approve_ms"] is None and t["decision"] == "approuvée":
        out.append("heure d'Approve non enregistrée (aucun devis `shown`)")
    if t["confirm_ms"] is None:
        out.append("heure de Confirm non enregistrée (aucun devis `confirmed`)")
    return out


def _reason(text: str, coin: str) -> str:
    """A reason as a category: its market named « <marché> », so that one reason on ten markets counts once."""
    return str(text).replace(f" on {coin} ", " on <marché> ").replace(f" {coin} ", " <marché> ")


def by_strategy(snap, records, proposals, after, decided, out_trades, no_trades, *, start, as_of) -> list:
    """EACH STRATEGY · VERSION: its passes, what it issued, what Telegram proposed and what became of it, and the
    signals not issued by reason. Counted only — a strategy without a signal is never called failing for it."""
    root = Path(snap) / MB
    rows = {}

    def row(sid, version, name=None):
        r = rows.setdefault((sid, version), {"id": sid, "version": version, "name": name or sid, "passes": 0,
                                             "manual": 0, "issued": 0, "proposed": 0, "approved": 0, "declined": 0,
                                             "expired": 0, "replaced": 0, "pending": 0, "sent": 0, "no_trade": 0,
                                             "filled": 0, "not_proposed": {}, "not_issued": {}, "active": []})
        if name and r["name"] == sid:
            r["name"] = name
        return r

    for c in engine.closes(root):
        #: A SCAN NOW is dated by its run, on the last close — which may precede the campaign
        at = (_ms(c.get("at")) or c["close_ms"]) if c.get("status") == "manual" else c["close_ms"]
        if not (start <= at <= as_of):
            continue
        if c.get("status") == "manual":
            if c.get("strategy") and c.get("version") is not None:
                row(c["strategy"], c["version"])["manual"] += 1
            continue
        if c.get("status") != "done":
            continue
        for s in c.get("strategies") or []:
            row(s["id"], s["version"])["passes"] += 1
            r = row(s["id"], s["version"])
            for coin, why in ((c.get("not_issued") or {}).get(s["id"]) or {}).items():
                k = _reason(why, coin)
                r["not_issued"][k] = r["not_issued"].get(k, 0) + 1
    for r in records.values():
        at = _ms(r.get("issued_at"))
        if not (start <= at <= as_of):
            continue
        s = r["strategy"]
        x = row(s["id"], s["version"], s.get("name"))
        x["issued"] += 1
        for e in recs.events_of(root, r["id"]):
            if e.get("kind") == "not proposed" and start <= int(e.get("at_ms") or 0) <= as_of:
                k = _reason(e.get("why", ""), r["instrument"])
                x["not_proposed"][k] = x["not_proposed"].get(k, 0) + 1
    for ident, p in proposals.items():
        at = _ms(p.get("not_before"))
        if not (start <= at <= as_of):
            continue
        rec = records.get(_rec_id(p) or "")
        s = _strategy_of(rec, p)
        x = row(s["id"], s["version"], s["name"] if rec else None)
        x["proposed"] += 1
        evs = [l["event"] for l in after.get(ident, [])]
        verdict = decided.get(ident)
        if verdict == "approuvée":
            x["approved"] += 1
        elif verdict == "refusée":
            x["declined"] += 1
        elif "invalidée" in evs:
            x["replaced"] += 1
        elif "expirée" in evs or (_ms(p.get("not_after")) or 0) <= as_of:
            x["expired"] += 1
        else:
            x["pending"] += 1
    for t in out_trades:
        x = row(t["strategy"]["id"], t["strategy"]["version"])
        x["sent"] += 1
        x["filled"] += 1 if t["entry_fills"] else 0
    for t in no_trades:
        row(t["strategy"]["id"], t["strategy"]["version"])["no_trade"] += 1
    for e in activations.entries(root):
        at = _ms(e.get("at"))
        if at is None or at > as_of or e.get("event") not in ("activate", "deactivate"):
            continue
        rows_of = [r for k, r in rows.items() if k[0] == e["strategy"] and k[1] == e.get("version")]
        target = rows_of[0] if rows_of else row(e["strategy"], e.get("version"))
        target["active"].append((at, e["event"]))
    for (sid, _v), r in rows.items():
        if r["name"] == sid:
            try:
                from openinterests.research.strategies import store
                r["name"] = store.name(root, sid)
            except Exception:                                # noqa: BLE001 — the id stands for an unreadable name
                pass
    #: THE STRATEGIES THAT ACTED FIRST, then the others by their id
    return [rows[k] for k in sorted(rows, key=lambda k: (not (rows[k]["passes"] or rows[k]["proposed"]), k[0],
                                                          k[1] if k[1] is not None else -1))]


def chronology(go_rows, journal, log, out_trades, no_trades, root, *, start, as_of) -> list:
    """THE GOs AND THE CLOSURES, in order: each GO, each breaker block or unblock (its reason), each start of the
    trader on an open campaign, each order sent and each exit, each activation, each 4h close missed."""
    out = []
    for g in go_rows:
        out.append((g["at_ms"], "GO", f"GO Vincent sur `{g['commit'] or 'commit non archivé'}`"
                                      + (" (en vigueur)" if g["in_force"] else "")
                                      + f", jusqu'au {_at(g['not_after_ms'])} UTC, empreinte de {g['modules']} fichiers"))
    for l in journal:
        if l.get("event") in ("block", "unblock") and start - 3_600_000 <= int(l["t"]) * 1000 <= as_of:
            out.append((int(l["t"]) * 1000, "disjoncteur", ("armé : " if l["event"] == "block" else "désarmé : ")
                        + str(l.get("why", ""))))
    for l in log:
        if l.get("event") == "campaign_open" and start <= l["at_ms"] <= as_of:
            out.append((l["at_ms"], "négociant", "démarrage, campagne ouverte (porte de retrait refusée par permission)"))
    for t in out_trades:
        out.append((t["at_ms"], "ordre", f"#{t['number']} {t['coin']} {t['side']} envoyé ({t['strategy']['name']})"))
        if t["closed_ms"]:
            out.append((t["closed_ms"], "sortie", f"#{t['number']} {t['coin']} fermé : {t['outcome']}"))
    for t in no_trades:
        out.append((t["at_ms"], "sans ordre", f"#{t['number']} {t['coin']} : {t['why']}"))
    for e in activations.entries(root):
        at = _ms(e.get("at"))
        if at is not None and start <= at <= as_of:
            word = {"activate": "activée", "deactivate": "désactivée"}.get(e.get("event"), e.get("event"))
            out.append((at, "stratégie", f"{e['strategy']} v{e.get('version')} {word} ({e.get('by', '?')})"))
    for c in engine.closes(root):
        if c.get("status") == "missed" and start <= c["close_ms"] <= as_of:
            out.append((c["close_ms"], "moteur", f"clôture {_at(c['close_ms'])} manquée (jamais rattrapée)"))
    return sorted(out, key=lambda x: (x[0], x[1], x[2]))


def data_notes(proposals, after, decided, out_trades, root, *, start, as_of, fills, funding) -> list:
    """WHAT THE PRODUCTION FILES DO NOT SAY, or say oddly — so that a figure is never read as more than it is."""
    out = []
    silent = [i for i, p in proposals.items() if start <= (_ms(p.get("not_before")) or 0) <= as_of
              and (_ms(p.get("not_after")) or 0) <= as_of and i not in decided
              and not any(l["event"] in ("expirée", "invalidée") for l in after.get(i, []))]
    if silent:
        out.append(f"{len(silent)} proposition(s) dont la fenêtre est passée sans décision n'ont aucune ligne "
                   "`expirée` dans `intentions.jsonl` : comptées « expirées » par leur fenêtre, pas par un constat.")
    no_quote = [t for t in out_trades if t["confirm_ms"] is None]
    if no_quote:
        out.append(f"{len(no_quote)} trade(s) sans devis enregistré ({', '.join('#' + str(t['number']) for t in no_quote)}) : "
                   "l'heure d'Approve et de Confirm n'existe pas dans les fichiers ; seule celle de l'envoi est sûre.")
    if fills is not None and len(fills) >= 2000:
        out.append("la lecture `userFills` a rendu 2 000 fills, son plafond : des fills anciens peuvent manquer.")
    if funding is None:
        out.append("`userFunding` non lu : aucun R net n'est calculé.")
    late = [r for r in recs.read(root) if r.get("status") == "open" and r.get("valid_until_ms", 0) <= as_of]
    filled = [r for r in late if recs.filled(root, r["id"])]
    if filled:
        out.append(f"{len(filled)} recommandation(s) remplie(s) restent au statut `open` après leur validité, trade "
                   "fermé compris : le moteur n'expire jamais une recommandation remplie (`engine._expire`) et rien ne "
                   "la clôt ensuite. Le statut d'une recommandation ne dit donc pas si son trade est fini.")
    if len(late) > len(filled):
        out.append(f"{len(late) - len(filled)} recommandation(s) non remplie(s) au statut `open` après leur validité : "
                   "le statut n'est réécrit qu'à la passe 4h suivante du moteur.")
    return out


# -- writing ------------------------------------------------------------------------------------------------

def _decision_line(t) -> str:
    parts = [f"émise {_at(t['issued_ms'])}" if t.get("issued_ms") else "émission non lue",
             f"proposée {_at(t['proposed_ms'])}" if t.get("proposed_ms") else "proposition non lue",
             f"Approve {_at(t['approve_ms'])}" if t.get("approve_ms") else (
                 "Approve (heure non enregistrée)" if t.get("decision") == "approuvée" else "Approve non lu"),
             f"Confirm {_at(t['confirm_ms'])}" if t.get("confirm_ms") else "Confirm (heure non enregistrée)"]
    return " → ".join(parts)


def render(m: dict, *, draft: bool) -> str:
    L = []
    w = L.append
    trades_ = m["trades"]
    closed = [t for t in trades_ if t["outcome"] is not None]
    nets = [t["res"]["net_usd"] for t in closed if t["res"] and t["res"].get("net_usd") is not None]
    rs = [t["res"]["r_net"] for t in closed if t["res"] and t["res"].get("r_net") is not None]
    incidents = [t for t in trades_ if t["outcome"] in MARGIN_EXITS
                 or any(x["event"] == "margin_checked" and x.get("holds") is False for x in t["margin"])]
    w(f"# Bilan de campagne Testnet — `{m['campaign']}`")
    w("")
    if draft:
        w(f"> **BROUILLON** — données lues le {_at(m['as_of_ms'])} UTC ; la campagne court jusqu'au "
          f"{_at(m['end_ms'])} UTC. À régénérer à son terme (commande en fin de document).")
    else:
        w(f"> Données lues le {_at(m['as_of_ms'])} UTC ; fin de la campagne {_at(m['end_ms'])} UTC.")
    w("")
    w("Généré par `scripts/machine/campaign_review.py` à partir des fichiers de production copiés en lecture seule "
      "et des lectures publiques de Testnet (aucune clé). Aucun chiffre n'est saisi à la main. Heures en UTC.")
    w("")
    w("## En bref")
    w("")
    first = m["gos"][0]["value"]
    now = m["now"]
    w(f"- **Compte Testnet** `{_short(m['account'])}` : {_usd(first[1], sign=False) if first else '—'} USDC au "
      f"premier GO ({_at(m['gos'][0]['at_ms'])}) ; {_usd(now['value'], sign=False)} USDC à la lecture"
      + (f" ({_usd(now['value'] - first[1])} $)" if first and now["value"] is not None else "")
      + f" ; {now['positions'] if now['positions'] is not None else '—'} position(s), "
      f"{now['open_orders'] if now['open_orders'] is not None else '—'} ordre(s) ouvert(s).")
    w(f"- **Trades** : {len(trades_)} ordre(s) d'entrée envoyé(s), {sum(1 for t in trades_ if t['entry_fills'])} "
      f"rempli(s), {len(closed)} fermé(s), {len(trades_) - len(closed)} ouvert(s) ; "
      f"{len(m['no_trades'])} Confirm sans ordre.")
    w(f"- **Résultat net des trades fermés** : {_usd(sum(nets, D(0)))} $ ; somme des R nets {_r(sum(rs, D(0)))} "
      f"sur {len(rs)} trade(s) (chacun sur son propre risque initial ; "
      f"{sum(1 for r in rs if r > 0)} gagnant(s), {sum(1 for r in rs if r <= 0)} perdant(s)).")
    if first and now["value"] is not None and len(nets) == len(closed) and len(closed) == len(trades_):
        gap = now["value"] - first[1] - sum(nets, D(0))
        w(f"- **Contrôle** : variation du compte moins somme des nets des trades = {_usd(gap)} $ "
          "(arrondis, et tout mouvement hors trade : dépôt, retrait, funding d'une position antérieure).")
    if m.get("earlier"):
        w(f"- **Hors de ce bilan** : {len(m['earlier'])} trade(s) rempli(s) du même compte avant le premier GO de la "
          f"campagne ({', '.join('#' + str(n) for n in m['earlier'])}). La page Performance du tableau de bord compte "
          "tous les trades du compte : ses totaux les incluent, ceux-ci non.")
    w(f"- **Incidents** : {len(incidents)}"
      + (" — " + ", ".join(f"{t['coin']} #{t['number']}" for t in incidents) if incidents else "") + ".")
    silent = [s for s in m["strategies"] if s["passes"] and not s["issued"]]
    waiting = [s for s in m["strategies"] if not s["passes"] and not s["proposed"]
               and s["active"] and s["active"][-1][1] == "activate"]
    w(f"- **Stratégies** : {len(m['strategies'])} stratégie·version(s) lue(s) ; {len(silent)} active(s) sans "
      f"aucune recommandation sur ses passes ; {len(waiting)} activée(s) sans passe encore jugée. Une famille sans "
      "signal n'est pas déclarée défaillante pour cette seule raison (Vincent, 2026-10-15) : réglages inchangés "
      "pendant la campagne.")
    w("")
    w("## La définition du R")
    w("")
    w("Celle en vigueur, citée de `docs/machine/SWING-PRODUCT-MANDATE.md` (« La définition du R »), calculée par "
      "`testnet.net_result` sur les fills et le funding lus sur Testnet :")
    w("")
    w("> R net = (produit des sorties − coût des entrées − frais des fills + funding réellement payé ou reçu entre "
      "le premier fill d'entrée et le dernier fill de sortie) ÷ (quantité remplie × |prix moyen de remplissage − "
      "stop initial du plan|).")
    w("")
    w("Un trade fermé avant que le négociant n'enregistre le R net n'a que son R brut dans `trades.jsonl` : le bilan "
      "recalcule son R net avec la même fonction, et chaque écart avec le chiffre enregistré est une anomalie.")
    w("")
    w("## 1. Les trades")
    w("")
    w("| # | Stratégie | Marché | Sens | Entrée | Sortie | Motif | Frais $ | Funding $ | Net $ | R net |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for t in trades_:
        res = t["res"] or {}
        w(f"| {t['number']} | {t['strategy']['name']} {_v(t['strategy']['version'])} | {t['coin']} | {t['side']} | "
          f"{_px(t['entry_avg'])} | {_px(t['exit_avg'])} | {t['outcome'] or 'ouvert'} | "
          f"{_usd(-res['fees_usd']) if res.get('fees_usd') is not None else '—'} | {_usd(res.get('funding_usd'))} | "
          f"{_usd(res.get('net_usd')) if t['outcome'] else '—'} | {_r(res.get('r_net')) if t['outcome'] else '—'} |")
    w("")
    for t in trades_:
        res = t["res"] or {}
        s = t["strategy"]
        w(f"### #{t['number']} {t['coin']} · {t['side']} · {s['name']} {_v(s['version'])}")
        w("")
        w(f"- **Recommandation** : `{t['plan_id']}` (règles `{s['sha12'] or '—'}`)")
        w(f"- **Décision** : {_decision_line(t)} → ordre envoyé {_at(t['at_ms'])}")
        w(f"- **Ordre d'entrée** : {t['quantity']} au prix lu {t['ask']}, limite {t['limit']} ; "
          f"rempli {_px(t['entry_qty'])} en {t['entry_fills']} fill(s) à {_px(t['entry_avg'])} "
          f"({_at(t['entry_ms'])})")
        w(f"- **Plan** : stop initial {_px(t['stop'])} · Target {_px(t['target'])}")
        w("- **Ordres du journal** :")
        for o in t["orders"]:
            px = f", déclencheur {_px(o['trigger_px'])}" if o["trigger_px"] is not None else ""
            fl = f", rempli {_px(o['filled'])}" if o["filled"] is not None else ""
            cl = f", fermé : {o['closed']}" if o["closed"] else ""
            w(f"  - {_at(o['at_ms'])} {ROLE.get(o['kind'], o['kind'])} {_px(o['qty'])} (oid {o['oid'] or '—'}{px}{fl}{cl})")
        if t["outcome"]:
            w(f"- **Sortie** : {t['outcome']} — {_px(t['exit_qty'])} en {t['exit_fills']} fill(s) à "
              f"{_px(t['exit_avg'])} ({_at(t['exit_ms'])}) ; fermeture notée {_at(t['closed_ms'])}")
            risk = res.get("risk_usd")
            w(f"- **Résultat** : brut {_usd(res.get('pnl_usd'))} $ (frais {_usd(res.get('fees_usd'), sign=False)} $ "
              f"inclus) · funding {_usd(res.get('funding_usd'))} $ · **net {_usd(res.get('net_usd'))} $** · risque "
              f"initial {_usd(risk, sign=False)} $ · **R net {_r(res.get('r_net'))}**")
            rec = t["recorded"]
            w(f"- **Enregistré par le négociant** : brut {_usd(rec['pnl_usd'])} $, R brut {_r(rec['r'])}, net "
              f"{_usd(rec['net_usd'])} $, R net {_r(rec['r_net'])}")
        else:
            w("- **Sortie** : position ouverte à la date des données")
        w("- **Anomalies** : " + ("; ".join(t["anomalies"]) if t["anomalies"] else "aucune"))
        w("")
    w("## 2. Confirm sans ordre")
    w("")
    if not m["no_trades"]:
        w("Aucun.")
    for t in m["no_trades"]:
        w(f"- **#{t['number']} {t['coin']}** ({t['strategy']['name']} {_v(t['strategy']['version'])}, {t['side']}) : "
          f"{_decision_line(t)} → aucun ordre ({_at(t['at_ms'])}) : {t['why']}")
    w("")
    w("## 3. Par stratégie")
    w("")
    w("Passes : clôtures 4h jugées par le moteur pendant la campagne. « Expirées » : fenêtre passée sans décision. "
      "« Remplacées » : une nouvelle proposition du même signal a pris sa place.")
    w("")
    w("| Stratégie · version | Passes | Émises | Proposées | Approuvées | Refusées | Expirées | Remplacées | "
      "En attente | Envoyées | Sans ordre | Remplies |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in m["strategies"]:
        w(f"| {s['name']} {_v(s['version'])} | {s['passes']} | {s['issued']} | {s['proposed']} | {s['approved']} | "
          f"{s['declined']} | {s['expired']} | {s['replaced']} | {s['pending']} | {s['sent']} | {s['no_trade']} | "
          f"{s['filled']} |")
    w("")
    for s in m["strategies"]:
        notes = []
        for at, ev in s["active"]:
            notes.append(f"{'activée' if ev == 'activate' else 'désactivée'} le {_at(at)}")
        if s["manual"]:
            notes.append(f"{s['manual']} scan(s) manuel(s)")
        if s["passes"] and not s["issued"]:
            notes.append(f"aucune recommandation sur {s['passes']} passe(s) — compté, pas jugé : une famille sans "
                         "signal n'est pas défaillante pour cette seule raison")
        for k, n in sorted(s["not_proposed"].items(), key=lambda x: (-x[1], x[0])):
            notes.append(f"non proposée ×{n} : {k}")
        for k, n in sorted(s["not_issued"].items(), key=lambda x: (-x[1], x[0])):
            notes.append(f"signal non émis ×{n} (marché × passe) : {k}")
        if notes:
            w(f"- **{s['name']} {_v(s['version'])}** : " + " ; ".join(notes) + ".")
    w("")
    w("Les signaux non émis ne comptent que les marchés que le moteur nomme dans `closes.jsonl` (critère "
      "indécidable, plan impossible) ; un marché qui ne remplit simplement pas une règle n'y figure pas.")
    w("")
    w("## 4. Le compte à chaque GO")
    w("")
    w("Valeur du compte perp lue dans l'historique public de Testnet (`portfolio`) : le dernier point à ou avant le "
      "GO, dont l'heure est donnée.")
    w("")
    w("Propositions et ordres : ceux de la période de code qui va de ce GO au suivant, le dernier jusqu'à la fin.")
    w("")
    w("| GO | Commit | Valeur USDC | Point lu | Propositions | Ordres |")
    w("|---|---|---|---|---|---|")
    for g in m["gos"]:
        v = g["value"]
        w(f"| {_at(g['at_ms'])} | `{g['commit'] or '—'}`{' (en vigueur)' if g['in_force'] else ''} | "
          f"{_usd(v[1], sign=False) if v else '—'} | {_at(v[0]) if v else 'hors historique'} | {g['proposed']} | "
          f"{', '.join(f'#{n}' for n in g['orders']) or '—'} |")
    w(f"| **lecture** {_at(m['as_of_ms'])} | — | {_usd(now['value'], sign=False)} | `clearinghouseState` | | |")
    w("")
    if any(g["commit"] is None for g in m["gos"]):
        w("Le GO en vigueur (`go.json`) n'inscrit pas son commit : seul le nom d'un GO archivé le porte. Son "
          "empreinte se compare à `campaign.modules_digest()` du commit supposé.")
        w("")
    w("## 5. Incidents")
    w("")
    if not incidents:
        w("Aucun.")
    for t in incidents:
        w(f"### {t['coin']} #{t['number']} — {t['outcome'] or 'marge non conforme'}")
        w("")
        events = [(x["at_ms"], x) for x in t["lines"] if x["event"] != "message"]
        for at, x in sorted(events, key=lambda e: e[0]):
            detail = {k: v for k, v in x.items() if k not in ("at_ms", "event", "seq", "sha", "prev_sha256",
                                                              "intention_id", "base")}
            w(f"- {_at(at)} · `{x['event']}` · " + ", ".join(f"{k}={v}" for k, v in sorted(detail.items())))
        w("")
        check = next((x["at_ms"] for x in t["margin"] if x["event"] == "margin_checked" and x.get("holds") is False), None)
        before = [g for g in m["gos"] if g["at_ms"] <= (check or t["closed_ms"] or 0)]
        after_ = [g for g in m["gos"] if g["at_ms"] > (check or t["closed_ms"] or 0)]
        facts = []
        if check is not None and check == m.get("first_check_ms"):
            facts.append(f"c'est la première vérification de marge (`margin_checked`) du journal du négociant "
                         f"({_at(check)}) : elle est entrée en service sur une position déjà ouverte")
        if m.get("first_margin_ms") and t["at_ms"] < m["first_margin_ms"]:
            facts.append(f"l'ordre est parti le {_at(t['at_ms'])}, avant la première marge isolée posée par le "
                         f"négociant ({_at(m['first_margin_ms'])})")
        if before:
            facts.append(f"dernier GO avant : {_at(before[-1]['at_ms'])} sur `{before[-1]['commit'] or '—'}`")
        if after_:
            facts.append(f"GO suivant : {_at(after_[0]['at_ms'])} sur `{after_[0]['commit'] or '—'}`")
        for f in facts:
            w(f"- {f}.")
        w("")
        w("Anomalies : " + "; ".join(t["anomalies"]) + ".")
        w("")
    w("## 6. Chronologie des GO et fermetures")
    w("")
    w("| Heure | Source | Fait |")
    w("|---|---|---|")
    for at, src, text in m["timeline"]:
        w(f"| {_at(at)} | {src} | {text.replace('|', '/')} |")
    w("")
    w("## 7. Ce que les données ne disent pas")
    w("")
    for n in m["data_notes"] or ["Rien à signaler."]:
        w(f"- {n}")
    w("")
    if draft:
        w(f"## À compléter au {_at(m['end_ms'])} UTC")
        w("")
        for x in ("Copier à nouveau les fichiers de production (lecture seule) et relire Testnet (`fetch`), puis "
                  "régénérer ce document sans `--draft`.",
                  "Constater le compte à la fin : aucune position, aucun ordre ouvert, valeur finale.",
                  "Relire chaque trade ouvert ou fermé depuis la dernière lecture : envoi, protection, sortie, R net.",
                  "Relire les stratégies activées le 2026-10-15 : passes, recommandations, propositions — comptées, "
                  "jamais jugées défaillantes faute de signal.",
                  "Confirmer le récit de chaque incident avec Vincent et dire ce qui a été corrigé, par quelle PR.",
                  "Ajouter la conclusion de Vincent : ce que la campagne prouve pour la décision Mainnet, et ce "
                  "qu'elle ne prouve pas."):
            w(f"- [ ] {x}")
        w("")
    w("## Régénérer")
    w("")
    w("Lecture seule : quelques fichiers de production copiés (jamais `.env`, aucun secret), les lectures publiques de "
      "Testnet, puis le rendu sur le Mac. Les historiques du compte (`portfolio-*.json`) se gardent dans "
      "`~/.cache/openinterests/campaign-review/`, qui survit à un redémarrage : l'historique d'une semaine lu à la "
      "fin ne contient plus le début de la campagne. `vps.sh` y lit l'adresse du VPS dans `known_hosts` sans "
      "l'afficher.")
    w("")
    w("```")
    w("KEEP=~/.cache/openinterests/campaign-review")
    w("SNAP=$(mktemp -d)/campaign && mkdir -p \"$SNAP/testnet-public\"")
    w("bash $KEEP/vps.sh 'cd /var/lib/openinterests && nice -n 19 tar czf - approval/decisions.jsonl \\")
    w("  approval/intentions.jsonl approval/quotes.jsonl momentum-breakout/testnet \\")
    w("  momentum-breakout/recommendations momentum-breakout/strategies' | tar xzf - -C \"$SNAP\"")
    w("cp $KEEP/portfolio-*.json \"$SNAP/testnet-public/\"")
    w(f"python scripts/machine/campaign_review.py fetch --snapshot \"$SNAP\" --account {m['account']}")
    w("cp \"$SNAP\"/testnet-public/portfolio-*.json $KEEP/")
    w(f"python scripts/machine/campaign_review.py render --snapshot \"$SNAP\" --campaign {m['campaign']} \\")
    w("  --out docs/history/reviews/CAMPAIGN-2026-10-18.md")
    w("```")
    w("")
    return "\n".join(L)


# -- Testnet's public reads -----------------------------------------------------------------------------------

def fetch(snap: Path, account: str, *, now_ms: int, post=None) -> dict:
    """THE PUBLIC READS the review needs, written under `testnet-public/` (no key, no order): the account's fills
    (`userFills`), its funding (`userFunding`, every page), its state and open orders now, and its portfolio
    history — kept beside the earlier ones, since that history rolls off."""
    post = post or _post
    d = Path(snap) / PUBLIC
    d.mkdir(parents=True, exist_ok=True)
    got_fills = post({"type": "userFills", "user": account})
    got_funding = trades.funding(None, account, until_ms=now_ms, now_ms=now_ms,
                                 read=lambda a, s: post({"type": "userFunding", "user": a, "startTime": int(s)}))
    state = post({"type": "clearinghouseState", "user": account})
    orders = post({"type": "frontendOpenOrders", "user": account})
    portfolio = post({"type": "portfolio", "user": account})
    stamp = datetime.fromtimestamp(now_ms / 1000, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    files = {"fills.json": got_fills, "funding.json": got_funding, "clearinghouse.json": state,
             "open-orders.json": orders, f"portfolio-{stamp}.json": portfolio,
             "read.json": {"read_at_ms": now_ms, "account": account}}
    for name, body in files.items():
        if body is None:
            continue
        (d / name).write_text(json.dumps(body, sort_keys=True, indent=1) + "\n")
    return {k: (len(v) if isinstance(v, list) else "ok") for k, v in files.items() if v is not None}


def _post(body: dict, *, timeout=15):
    import urllib.request
    req = urllib.request.Request(market.TESTNET_INFO, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--snapshot", required=True)
    f.add_argument("--account", required=True)
    r = sub.add_parser("render")
    r.add_argument("--snapshot", required=True)
    r.add_argument("--campaign", required=True)
    r.add_argument("--draft", action="store_true")
    r.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        import time
        print(json.dumps(fetch(Path(a.snapshot), a.account, now_ms=int(time.time() * 1000))))
        return 0
    from openinterests.account import files as account_files
    #: THE SNAPSHOT'S EVENTS ARE ITS TRADER'S ACCOUNT'S (plan A2, lot L2)
    with account_files.acting(Path(a.snapshot) / MB):
        text = render(collect(Path(a.snapshot), a.campaign), draft=a.draft)
    if a.out:
        Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
