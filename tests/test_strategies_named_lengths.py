"""THE BUILDER OFFERS THE RECOGNISED LENGTHS, NAMED, NEVER A NUMBER TO TYPE (Builder cadrage 42, § 3; Vincent
2026-10-31: « supprimer les paramètres arbitraires à choisir par l'utilisateur », a recognised convention instead):
- an EMA: 20 · 50 · 200 (StockCharts) — 21 becomes 20, 9 and the free field leave;
- a breakout / breakdown: the 20- and 55-candle high or low (Faith, Original Turtle Trading Rules) — 10 leaves;
- a range's width: Donchian's 20 candles, no field.
A version saved with another length keeps it: its document still validates and is judged as before."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import catalogue
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum


def _metric(e: str) -> dict:
    return next(x for f in catalogue.payload()["families"] for x in f["metrics"] if x["id"] == e)


@pytest.mark.parametrize("e, key, named", [("m.close_vs_ema", "n", ["20", "50", "200"]),
                                           ("m.breakout_high", "n", ["20", "55"]),
                                           ("m.breakdown_low", "n", ["20", "55"]),
                                           ("m.range_width", "n", ["20"])])
def test_the_builder_offers_named_lengths_and_no_field_to_type(e, key, named):
    m = _metric(e)
    assert m["params"][key] == named and key not in m["free"]
    assert m["defaults"]["params"][key] in named
    for p in m["presets"]:
        assert p["params"].get(key, named[0]) in named, p


def test_a_version_saved_with_another_length_still_validates():
    v = momentum.version(4)
    for c in ({"element": "m.close_vs_ema", "params": {"n": "21", "window": "1D"}, "comparison": "closes_above", "values": []},
              {"element": "m.breakout_high", "params": {"n": "10", "window": "1D"}, "comparison": "closes_above", "values": []},
              {"element": "m.range_width", "params": {"n": "30", "window": "1D"}, "comparison": "below", "values": ["0.1"]}):
        assert doc.validate(dict(v, selection=dict(v["selection"], criteria=v["selection"]["criteria"] + [c]))) == [], c
