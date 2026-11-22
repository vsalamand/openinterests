"""THE REPLAY — one pass, two versions, reuse only (mandate MVP 2 T2 §4).

A loop, not an engine: the served 1h candles and the Hyperliquid funding are
read ONCE with the existing market reader; for each chosen version, at each
of its family's decision hours, the family's `evaluate()` is asked; for each
setup found while no trade is open (one position at a time, as in the
product), the product's outcome engine (`simulation/engine.simulate`)
follows the plan's levels from the setup close.

Assumptions, the same for every version of a pass: the fee rate is DECLARED
(0.045 % per side, the Hyperliquid taker rate), one read per UTC day;
slippage and exit precedence are the engine's. Not simulated, and said on
the result: the 15-minute decision window and the entry zone.

A pass is stored as one file in the agent store, never rewritten, and writes
nothing to any journal. A failed read stores nothing. Its inputs are kept
once in the store under their hash (mandate T3 §3.4, §5), so every trade it
records — the family's facts at the decision, the plan's levels, the exit
and its cause, the fee and funding amounts — can be re-checked from the
data by `explain`, to the cent.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from decimal import Decimal
from pathlib import Path

from .availability import decide

HOUR, DAY = 3600, 86400
FEE_RATE = "0.00045"
LOOKBACK_H = 5000
ASSUMPTIONS = {
    "fees": "0.045 % per side, declared (Hyperliquid taker), one rate per UTC day",
    "fills": "from the setup close, with the engine's slippage and exit precedence",
    "not_simulated": "the 15-minute decision window and the entry zone",
    "positions": "one at a time, per version",
}


#: What a trade record keeps of the plan and of the engine's result.
PLAN_LEVELS = ("close_ref", "stop", "target", "rule_exit_level", "time_stop_ts")
SIM_FACTS = ("fill", "size", "notional", "exit", "gross", "fees", "funding")


class ReplayFailed(Exception):
    """A read that did not complete: no pass exists."""


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"))
                          .encode()).hexdigest()


def code_revision() -> str:
    """The commit the code runs from, or `unknown` outside a git tree."""
    racine = Path(__file__).resolve().parents[3]
    try:
        return subprocess.run(["git", "-C", str(racine), "rev-parse", "--short=12", "HEAD"],
                              capture_output=True, text=True, timeout=5,
                              check=True).stdout.strip() or "unknown"
    except Exception:                                   # noqa: BLE001
        return os.environ.get("OI_CODE_REV", "unknown")


def funding_since(market, start_ts: int) -> dict:
    """`{hour: rate}` since `start_ts`. Funding comes in pages; the reader is
    asked again from the last hour it returned until it stops moving."""
    from openinterests.market.hl_info import Unavailable
    taux, depuis = {}, start_ts
    try:
        while True:
            page = market.funding(depuis)["rates"]
            nouvelles = [(h, r) for h, r in page if h not in taux]
            for h, r in nouvelles:
                taux[h] = r
            if not nouvelles:
                break
            depuis = max(taux) + 1
    except Unavailable as exc:
        raise ReplayFailed(str(exc)) from None
    return taux


def read_inputs(market, now_ts: int) -> dict:
    """Candles and funding, read once."""
    from openinterests.market.hl_info import Unavailable
    try:
        lu = market.candles(now_ts, LOOKBACK_H)
    except Unavailable as exc:
        raise ReplayFailed(str(exc)) from None
    if not lu["closed"]:
        raise ReplayFailed("no closed candle served")
    taux = funding_since(market, lu["closed"][0][0])
    return {"closed": lu["closed"], "funding": sorted([h, r] for h, r in taux.items())}


def _declared_fees(first_ts: int, last_ts: int) -> list:
    return [{"rate": FEE_RATE, "address": "declared", "t_read": d,
             "source": "declared taker rate"}
            for d in range(first_ts - first_ts % DAY, last_ts + DAY, DAY)]


def run_version(module, params: dict, inputs: dict) -> dict:
    """The trades of ONE version over the inputs of a pass."""
    from openinterests.simulation import engine
    bougies, volumes = {}, {}
    for t, o, h, l, c, v in inputs["closed"]:
        bougies[t] = tuple(Decimal(x) for x in (o, h, l, c))
        volumes[t] = Decimal(v)
    funding = {h: r for h, r in inputs["funding"]}
    premier, dernier = min(bougies), max(bougies) + HOUR
    frais = _declared_fees(premier, dernier)
    pas = module.DECISION_H * HOUR
    trades, libre = [], None
    H = premier + HOUR + (-(premier + HOUR)) % pas
    while H <= dernier:
        if libre is None or H >= libre:
            verdict = decide(module, H, bougies, volumes, params, funding)
            if verdict["status"] == "setup":
                plan = verdict["plan"]
                sim = engine.simulate(side=plan["side"], start_ts=H,
                                      start_price=plan["close_ref"], candles=bougies,
                                      opens={}, exit_decision_ts=None, funding=funding,
                                      fees=frais, horizon_ts=dernier, plan=plan)
                trades.append({"signal_ts": H, "side": plan["side"],
                               "status": sim["status"], "exit_kind": sim["exit_kind"],
                               "exit_ts": sim["exit_ts"], "r": sim.get("r"),
                               "net": sim.get("net"), "incomplete": sim["incomplete"],
                               #: THE FACTS OF THE TRADE, so it is explained
                               #: from the record and re-checked from the data.
                               "facts": verdict["facts"],
                               "plan": {k: plan[k] for k in PLAN_LEVELS if k in plan},
                               **{k: sim.get(k) for k in SIM_FACTS}})
                #: ONE POSITION AT A TIME: the next setup counts from the exit.
                libre = sim["exit_ts"] if sim["status"] == "closed" else float("inf")
        H += pas
    clos = [t for t in trades if t["status"] == "closed" and t["r"] is not None]
    cumul, pic, baisse = Decimal(0), Decimal(0), Decimal(0)
    for t in clos:
        cumul += Decimal(t["r"])
        pic = max(pic, cumul)
        baisse = max(baisse, pic - cumul)
    return {"trades": len(clos), "net_r": str(cumul.quantize(Decimal("0.01"))),
            "worst_drawdown_r": str(baisse.quantize(Decimal("0.01"))),
            "open": sum(1 for t in trades if t["status"] == "open"),
            "incomplete": sum(1 for t in trades if t["status"] == "closed" and t["r"] is None),
            "list": trades}


def passes_dir(root, agent_id) -> Path:
    return Path(root) / agent_id / "passes"


def run_pass(root, agent_id, versions, *, market, now) -> dict:
    """One pass over the chosen versions of one agent, stored once."""
    from . import families, store  # noqa: F401 — lazy: the sandbox copies this module alone
    from openinterests.simulation.model import agent_constants
    inputs = read_inputs(market, int(now))
    ident = store.agent(root, agent_id)
    module = families.get(ident["family"])
    blocs = []
    for n in versions:
        v = store.load(root, agent_id, n)
        if v["family_version"] != module.VERSION:
            raise store.StoreRefusal(
                f"v{n} was built on {v['family']} v{v['family_version']}; the code is "
                f"v{module.VERSION}: an old version is never run under new code")
        blocs.append({"version": v["version"], "sha": v["sha"], "params": v["params"],
                      **run_version(module, v["params"], inputs)})
    closes = [c[0] for c in inputs["closed"]]
    inputs_sha = keep_inputs(root, agent_id, inputs)
    passe = {"agent_id": agent_id, "created_at": int(now), "inputs_sha256": inputs_sha,
             "window": [min(closes), max(closes) + HOUR],
             "candles_sha256": _sha(inputs["closed"]),
             "funding_sha256": _sha(inputs["funding"]),
             "candles": len(closes), "funding_hours": len(inputs["funding"]),
             "assumptions": ASSUMPTIONS, "engine": agent_constants(),
             "code_revision": code_revision(), "family": module.FAMILY,
             "family_version": module.VERSION, "blocks": blocs}
    dossier = passes_dir(root, agent_id)
    pass_id = f"pass-{int(now)}"
    k = 1
    while (dossier / f"{pass_id}.json").exists():
        k += 1
        pass_id = f"pass-{int(now)}-{k}"
    passe["pass_id"] = pass_id
    store._write(dossier / f"{pass_id}.json", passe, new=True)
    return passe


def keep_inputs(root, agent_id, inputs: dict) -> str:
    """The inputs of a pass, kept once under their hash; returns the hash."""
    from . import families, store  # noqa: F401 — lazy: the sandbox copies this module alone
    sha = _sha(inputs)
    chemin = Path(root) / agent_id / "inputs" / f"{sha}.json"
    if not chemin.exists():
        store._write(chemin, inputs, new=True)
    return sha


def load_inputs(root, agent_id, sha: str) -> dict:
    """The kept inputs of a pass, refused if they no longer hash to `sha`."""
    from . import families, store  # noqa: F401 — lazy: the sandbox copies this module alone
    lu = json.loads((Path(root) / agent_id / "inputs" / f"{sha}.json").read_text())
    if _sha(lu) != sha:
        raise store.StoreRefusal(f"the inputs {sha[:12]} were altered")
    return lu


def explain(trade: dict, inputs: dict) -> dict:
    """ONE TRADE RE-CHECKED FROM DATA, PLAN AND COSTS (mandate T3 §5), not
    from the engine: the candles from the decision to the exit, the fill,
    the size, the exit price for its cause, the fees at the declared rate,
    one funding line per hour held, and the net result — which must equal
    the recorded one to the cent (`matches`)."""
    from openinterests.simulation.model import ENTRY_SLIP, RISK_USD, STOP_SLIP, px, size, usd
    side, plan = trade["side"], trade["plan"]
    bougies = {t: (Decimal(o), Decimal(h), Decimal(l), Decimal(c))
               for t, o, h, l, c, _v in inputs["closed"]}
    taux = {h: Decimal(r) for h, r in inputs["funding"]}
    debut, fin = trade["signal_ts"], trade["exit_ts"]
    stop, cible = px(plan["stop"]), px(plan["target"])
    fill = px(Decimal(plan["close_ref"]) * (1 + side * ENTRY_SLIP))
    qte = size(RISK_USD / abs(fill - stop))
    notionnel = usd(qte * fill)
    lignes = [f"entry: setup close {plan['close_ref']} × (1 {'+' if side > 0 else '−'} "
              f"{ENTRY_SLIP}) = {fill}",
              f"size: {RISK_USD} $ / |{fill} − {stop}| = {qte} BTC, notional {notionnel} $"]
    chemin = [[t, *map(str, bougies[t])] for t in range(debut - debut % HOUR, (fin or debut), HOUR)
              if t in bougies]
    if trade["status"] != "closed" or fin is None:
        return {"candles": chemin, "lines": lignes + ["still open at the end of the data"],
                "net": None, "matches": trade.get("net") is None}
    cause = trade["exit_kind"]
    if cause == "stop":
        sortie = px(stop * (1 - side * STOP_SLIP))
        lignes.append(f"exit at the stop {stop} × (1 {'−' if side > 0 else '+'} {STOP_SLIP}) "
                      f"= {sortie}")
    elif cause == "take profit":
        sortie = cible
        lignes.append(f"exit at the target {cible}, a limit fill")
    else:
        ouverture = bougies[fin][0]
        sortie = px(ouverture * (1 - side * ENTRY_SLIP))
        lignes.append(f"exit ({cause}) at the next open {ouverture} × (1 {'−' if side > 0 else '+'}"
                      f" {ENTRY_SLIP}) = {sortie}")
    brut = usd(side * (sortie - fill) * qte)
    frais = usd(Decimal(FEE_RATE) * notionnel + Decimal(FEE_RATE) * sortie * qte)
    heures = [h for h in range(debut - debut % HOUR + HOUR, fin + 1, HOUR) if h in taux]
    funding = usd(sum((side * taux[h] * notionnel for h in heures), Decimal(0)))
    net = usd(brut - frais - funding)
    lignes += [f"gross: {'+' if side > 0 else '−'}({sortie} − {fill}) × {qte} = {brut} $",
               f"fees: {FEE_RATE} × ({notionnel} + {sortie} × {qte}) = {frais} $",
               f"funding: {len(heures)} hourly rate(s) × {notionnel} $ = {funding} $",
               f"net: {brut} − {frais} − {funding} = {net} $"]
    return {"candles": chemin, "funding_hours": [[h, str(taux[h])] for h in heures],
            "lines": lignes, "net": str(net), "matches": trade.get("net") == str(net)}


def passes(root, agent_id) -> list:
    """Every pass of an agent, the latest first."""
    dossier = passes_dir(root, agent_id)
    if not dossier.exists():
        return []
    lus = [json.loads(p.read_text()) for p in dossier.glob("pass-*.json")]
    return sorted(lus, key=lambda p: (p["created_at"], p["pass_id"]), reverse=True)


def load_pass(root, agent_id, pass_id) -> "dict | None":
    chemin = passes_dir(root, agent_id) / f"{pass_id}.json"
    return json.loads(chemin.read_text()) if chemin.exists() else None
