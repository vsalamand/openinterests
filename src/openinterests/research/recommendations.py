"""RECOMMENDATIONS, READ (activation mandate §2.3, lot 3): the records the document engine
writes under `<root>/recommendations/`, read here — outside the strategies package — for the
Screener, their pages and their Telegram card. A recommendation is not an order: nothing here
builds one, and its card carries no button."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

DIR = "recommendations"
SENT = "telegram-sent.json"


SCHEMA = "strategy-recommendation/1"


def read(root) -> list:
    """The records only: any other file in the folder (a sent state, a list state) is not one."""
    d = Path(root) / DIR
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            r = json.loads(p.read_text())
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("schema") == SCHEMA:
            out.append(r)
    return out


def open_ones(root, now_ms: int) -> list:
    return sorted((r for r in read(root) if r["status"] == "open" and r["valid_until_ms"] > now_ms),
                  key=lambda r: r["issued_at"], reverse=True)


def page_name(r: dict) -> str:
    return "rec-" + re.sub(r"[^A-Za-z0-9._-]", "-", r["id"]) + ".html"


def rr(r: dict) -> "D | None":
    w, s, t = D(r["entry"]["worst_entry"]), D(r["stop"]), D(r["target"]["price"])
    return None if w == s else (abs(t - w) / abs(w - s)).quantize(D("0.1"))


def risk_text(r: dict) -> str:
    """The risk, as a dated estimate while the base is the reference amount (never Mainnet capital)."""
    k = r["risk"]
    pct = (D(k["per_plan"]) * 100).normalize()
    loss = D(k["loss"]).quantize(D("0.01"))
    if k.get("estimate"):
        return f"{pct:f} % · est. ${loss:f} on ${D(k['base_amount']).normalize():f} ref · set {k['base_set_at'][:10]}"
    return f"{pct:f} % · ${loss:f}"


def card(r: dict, url: "str | None" = None) -> str:
    """The Telegram card (HTML), short: no order button, ever."""
    side = "Long" if r["direction"] == "long" else "Short"
    worst = ("Max buy " if r["direction"] == "long" else "Min sell ") + r["entry"]["worst_entry"]
    lines = [f"<b>{r['instrument'].split(':')[-1]}</b> · {side} · {r['strategy']['name']}",
             f"{worst} · Stop {r['stop']} · Target {r['target']['price']}" + (f" · {rr(r)} R" if rr(r) is not None else ""),
             f"Risk {risk_text(r)}",
             f"Valid until {r['valid_until'][:16].replace('T', ' ')} UTC",
             f"Rules v{r['strategy']['version']} · {r['strategy']['sha256'][:8]}"]
    if url:
        lines.append(f'<a href="{url.rstrip("/")}/{page_name(r)}">Open</a>')
    return "\n".join(lines)


EVENTS = ".events.jsonl"


def note(root, rec_id: str, event: dict) -> None:
    """AN EXECUTION EVENT, appended — never a rewrite of the record (review 2026-10-10): the engine
    alone rewrites `<id>.json`; the circuit writes `<id>.events.jsonl`, one line each."""
    import fcntl
    p = Path(root) / DIR / f"{rec_id}{EVENTS}"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(event, sort_keys=True, default=str) + "\n")
        f.flush()


def events_of(root, rec_id: str) -> list:
    p = Path(root) / DIR / f"{rec_id}{EVENTS}"
    out = []
    for line in p.read_text().splitlines() if p.exists() else []:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def filled(root, rec_id: str) -> bool:
    return any(e.get("kind") == "filled" for e in events_of(root, rec_id))


def as_plan(r: dict, now_ms: "int | None" = None, events=(), attempt: "str | None" = None) -> dict:
    """THE RECOMMENDATION IN THE PLAN SHAPE the proven Testnet circuit reads (execution mandate §3.1,
    plan of lots 2–5): built from the record at each read, never stored — no plan fiche is written
    or read for a recommendation. Its fields mean what the plan's do: the buy limit is the worst
    entry, the reference capital the size base, `risk_fraction` the strategy's risk per plan."""
    open_ = r["status"] == "open" and (now_ms is None or r["valid_until_ms"] > now_ms)
    worst = r["entry"]["worst_entry"]
    ref = r["entry"].get("reference_price") or None            # « » when the engine had none
    fill = next((e for e in reversed(list(events)) if e.get("kind") == "filled"), None)
    return {
        "plan_id": r["id"], "instrument": r["instrument"], "direction": r["direction"],
        "status": "active" if open_ else "closed",
        "entry_window": {"state": "open" if open_ else "expired before entry",
                         "level": ref, "max_price": worst,
                         "max_basis": r["entry"].get("how", "")},
        "initial_stop": r["stop"],
        "target": {"price": r["target"]["price"], "kind": r["target"]["kind"]},
        "reference_capital_usd": str(r["risk"]["base_amount"]),
        "risk_fraction": str(r["risk"]["per_plan"]),
        "signal_expires_at": r["valid_until"], "size_ref": str(r["risk"]["size"]),
        "execution": {"suggested": {"entry_price": ref or worst},
                      "state": "declared" if fill else "pending",
                      "declared": None if fill is None else {"entry_price": fill["entry_price"], "size": fill["size"],
                                                             "at_ms": fill["at_ms"]}},
        "approval": None if attempt is None else {"intention_id": attempt},
        "strategy": r["strategy"],
    }
