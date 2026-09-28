"""THE DEMONSTRATION SCENARIO — a fixed, named, recorded fragment (mandate
MVP 2 T2 §5, addendum 1 §4).

A few kilobytes committed with the family: the 1h candles around one real
setup, its hourly funding, the declared fee rate of each UTC day it spans,
and its historical reference price (the setup close). It supplies the
HISTORICAL DATA only: the chosen version's parameters produce the plan.

SAFETY BOUNDARY
---------------
The reader exists only in the demonstration network: asked from any other
network, it refuses. The product pilot never reads a scenario, and its
derivation refuses a demonstration line that names one. The current price,
today's fees and the recent funding never intervene: the demonstration
takes its candles, its waiting and confirmation price, its fees and its
funding from the scenario alone.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from .availability import decide
from .family import example_candles, example_funding

DEMO = "demo"
_DIR = Path(__file__).resolve().parent / "scenarios"


class ScenarioRefused(Exception):
    """A scenario asked for outside the demonstration, or one the chosen
    version cannot play: the reason is named, nothing falls back."""


def load(name: str, *, network: str) -> dict:
    if network != DEMO:
        raise ScenarioRefused(f"a named scenario is read in the demonstration network "
                              f"only, not in {network!r}")
    chemin = _DIR / f"{name}.json"
    if not name or not chemin.exists():
        raise ScenarioRefused(f"no scenario named {name!r}")
    return json.loads(chemin.read_text())


def last_close(scen: dict) -> int:
    return max(c[0] for c in scen["candles"]) + 3600


def play(module, params: dict, scen: dict) -> dict:
    """The chosen version's verdict at the scenario's hour, or a refusal.

    Refused, with its reason, when the version is silent there, or when its
    time stop would go past the end of the scenario's data."""
    verdict = decide(module, scen["signal_ts"], *example_candles(scen), params,
                     example_funding(scen))
    if verdict["status"] != "setup":
        raise ScenarioRefused(f"this version is silent at the scenario's hour: "
                              f"{verdict['text']}")
    if verdict["plan"]["time_stop_ts"] > last_close(scen):
        raise ScenarioRefused("its time stop goes past the end of the scenario's data")
    if Decimal(verdict["plan"]["close_ref"]) != Decimal(scen["reference_price"]):
        raise ScenarioRefused("the scenario's reference price is not its setup close")
    return verdict


def inputs(scen: dict, now: int) -> list:
    """The journal lines a demonstration records from the scenario, and from
    nothing else: its candles, its funding, one declared fee read per UTC
    day it spans, and the tick that bounds its chronology."""
    source = f"scenario {scen['name']}"
    lignes = [{"event": "candles", "closed": scen["candles"], "current_open": None,
               "t_read": now, "source": source},
              {"event": "funding", "rates": scen["funding"], "t_read": now, "source": source}]
    for jour in scen["fees"]:
        lignes.append({"event": "fees", "rate": jour["rate"], "address": "declared",
                       "t_read": jour["day"], "source": f"declared taker rate · {source}"})
    fin = last_close(scen)
    lignes.append({"event": "tick", "t": fin, "at": fin + 60})
    return lignes
