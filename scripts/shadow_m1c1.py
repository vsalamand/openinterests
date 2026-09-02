"""M1-C1 shadow collector — stage C of Experiment #3 (frozen candidate).

Runs on the VPS 5 minutes after each 4h boundary (cron). Each cycle:
  1. fetches fresh features for the 20 declared symbols: Binance 1h klines
     (price/volume/taker -> CVD) and OI (fapi openInterestHist, 1h period,
     30d rolling — ARCHIVED append-only because the window slides), plus
     HL hourly funding (public API);
  2. rebuilds 4h bars in the exact m1data shape and evaluates the FROZEN
     candidate signals (m1candidate — the one implementation, invariant 2);
  3. journals signals and hypothetical executions append-only to
     data/shadow_m1c1.jsonl (entry at the just-opened bar's first price);
  4. first fully-completed cycle journals T_SHADOW (stage-C activation).
NO performance is computed here — looks happen only at the preregistered
thresholds, from this journal. No LLM, no order, no key.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from openinterests.research.exp1.m1candidate import HOLD_BARS, signal  # noqa: E402
from openinterests.research.exp1.m1data import SYMBOLS  # noqa: E402
from openinterests.research.exp1 import data as D  # noqa: E402
from openinterests.research.exp1.universe import membership_table, WEEK  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JOURNAL = ROOT / "data" / "shadow_m1c1.jsonl"
OI_LOG = ROOT / "data" / "shadow_oi_binance.jsonl"
H4, DAY = 4 * 3600, 86400


def _get(url):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(url, timeout=20))
        except Exception:
            time.sleep(30 if i else 2)
    raise RuntimeError(url)


def fetch_bars(sym: str, coin: str, funding: dict, now: int) -> list:
    """~35 days of 4h bars ending at the last CLOSED boundary."""
    end = now - now % H4                      # open of the running bar
    kl = _get(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}"
              f"&interval=1h&limit=900&endTime={end*1000-1}")
    oi = _get(f"https://fapi.binance.com/futures/data/openInterestHist"
              f"?symbol={sym}&period=1h&limit=500")
    oi += _get(f"https://fapi.binance.com/futures/data/openInterestHist"
               f"?symbol={sym}&period=1h&limit=500"
               f"&endTime={(int(oi[0]['timestamp'])-1) if oi else end*1000}")
    with open(OI_LOG, "a") as fh:              # the window slides: archive it
        for r in oi:
            fh.write(json.dumps({"sym": sym, "t": int(r["timestamp"]) // 1000,
                                 "oi": float(r["sumOpenInterest"])},
                                sort_keys=True) + "\n")
    buckets: dict = {}
    for r in kl:
        t = int(r[0]) // 1000
        b = t - t % H4
        cur = buckets.setdefault(b, {"t": b, "o": float(r[1]), "h": float(r[2]),
                                     "l": float(r[3]), "c": float(r[4]),
                                     "v": 0.0, "cvd": 0.0})
        cur["h"] = max(cur["h"], float(r[2]))
        cur["l"] = min(cur["l"], float(r[3]))
        cur["c"] = float(r[4])
        cur["v"] += float(r[5])
        cur["cvd"] += 2 * float(r[9]) - float(r[5])
    for r in oi:
        t = int(r["timestamp"]) // 1000
        b = t - t % H4
        if b in buckets and t >= buckets[b].get("_oit", -1):
            buckets[b]["oi"], buckets[b]["_oit"] = float(r["sumOpenInterest"]), t
    fh_ = funding.get(coin, {})
    out = []
    for b in sorted(buckets):
        bar = buckets[b]
        bar.pop("_oit", None)
        bar["fund"] = sum(fh_.get(b + i * 3600, 0.0) for i in range(4))
        out.append(bar)
    return [x for x in out if x["t"] < end] + [buckets.get(end)] if end in buckets else out


def hl_funding_recent(coins, now) -> dict:
    out = {}
    for coin in coins:
        try:
            body = json.dumps({"type": "fundingHistory", "coin": coin,
                               "startTime": (now - 32 * DAY) * 1000}).encode()
            req = urllib.request.Request("https://api.hyperliquid.xyz/info",
                                         data=body,
                                         headers={"Content-Type": "application/json"})
            rows = json.load(urllib.request.urlopen(req, timeout=20))
            out[coin] = {int(r["time"]) // 1000: float(r["fundingRate"]) for r in rows}
        except Exception:
            out[coin] = {}
        time.sleep(0.2)
    return out


def journal_lines():
    if not JOURNAL.exists():
        return []
    return [json.loads(l) for l in JOURNAL.read_text().splitlines()]


def append(obj):
    with open(JOURNAL, "a") as fh:
        fh.write(json.dumps(obj, sort_keys=True) + "\n")


#: MISE EN QUARANTAINE — decision Vincent, 2026-09-02.
#:
#: Ce collecteur porte le meme defaut que celui qui a fait invalider le
#: crash-test historique : il demande 32 jours de funding (768 points
#: horaires) a une API plafonnee a 500 lignes, recoit une serie TRONQUEE
#: sans erreur, et remplace 11,2 jours de funding manquant par 0.0
#: (ligne `fh_.get(b + i * 3600, 0.0)`).
#:
#: La branche A des regles gelees se declenche sur `funding <= 0`. Le
#: defaut ne degrade pas le signal : il en FABRIQUE. Ses sorties depuis le
#: 2026-09-01 sont suspectes et ne doivent alimenter aucun compteur, aucun
#: rapport decisionnel et aucune selection future.
#:
#: IL REFUSE DE TOURNER PLUTOT QUE DE CHANGER DE COMPORTEMENT EN SILENCE.
#: Le corriger ici reviendrait a modifier la Strategie Positionnement, ce
#: que le mandat interdit — et un collecteur qu'on repare discretement
#: laisserait croire que les lignes d'avant et d'apres sont comparables.
#: Le journal existant est CONSERVE, jamais efface : il faut pouvoir
#: relire ce qui a ete emis, precisement parce que c'etait faux.
QUARANTINED = (
    "collecteur EN QUARANTAINE (Vincent, 2026-09-02) : funding tronque par "
    "le plafond de 500 lignes de l'API, ~11,2 jours remplaces par 0.0, et "
    "la branche A se declenche sur funding<=0 — ce collecteur FABRIQUE des "
    "signaux. Ses sorties n'alimentent aucun compteur ni aucune selection. "
    "Voir docs/programs/M1/CONTAMINATION-FUNDING-2026-09-02.md. La levee "
    "de quarantaine est une decision de Vincent, pas un correctif.")


def main():
    print(f"REFUS — {QUARANTINED}", flush=True)
    raise SystemExit(2)


def _main_quarantined():
    now = int(time.time())
    boundary = now - now % H4                  # bar that just OPENED
    closed = boundary - H4                     # bar whose close we evaluate
    lines = journal_lines()
    # position state replay
    open_pos = {}
    for l in lines:
        if l.get("event") == "enter":
            open_pos[l["coin"]] = l
        elif l.get("event") == "exit":
            open_pos.pop(l["coin"], None)
    coins = list(SYMBOLS)
    c1d = D.load_candles("1d")
    members = membership_table(c1d, boundary - 8 * DAY, boundary + WEEK)
    w = boundary - ((boundary - 4 * DAY) % WEEK)
    universe = set(members.get(w, [])) & set(coins)
    funding = hl_funding_recent(coins, now)
    n_sig = 0
    for coin in coins:
        try:
            cs = fetch_bars(SYMBOLS[coin], coin, funding, now)
        except Exception as e:
            append({"event": "fetch_error", "coin": coin, "t": now, "err": str(e)[:80]})
            continue
        idx = {b["t"]: k for k, b in enumerate(cs)}
        if closed not in idx:
            append({"event": "bar_missing", "coin": coin, "t": closed})
            continue
        i = idx[closed]
        entry_px = cs[idx[boundary]]["o"] if boundary in idx else cs[i]["c"]
        pos = open_pos.get(coin)
        if pos and boundary >= pos["exit_due"]:
            append({"event": "exit", "coin": coin, "t": boundary, "px": entry_px,
                    "entered": pos["t"]})
            pos = None
        if pos is None and coin in universe:
            side = signal(cs, i)
            if side:
                n_sig += 1
                append({"event": "enter", "coin": coin, "t": boundary,
                        "side": side, "px": entry_px,
                        "exit_due": boundary + HOLD_BARS * H4,
                        "atr_bar": closed})
    if not any(l.get("event") == "t_shadow" for l in lines):
        append({"event": "t_shadow", "t": now,
                "note": "stage-C activation — first complete cycle"})
    append({"event": "cycle", "t": now, "boundary": boundary,
            "universe": sorted(universe), "signals": n_sig})
    print(f"{time.strftime('%FT%TZ', time.gmtime(now))} shadow_m1c1: "
          f"cycle ok, univers={len(universe)}, signaux={n_sig}", flush=True)


if __name__ == "__main__":
    main()
