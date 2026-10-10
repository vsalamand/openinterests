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
