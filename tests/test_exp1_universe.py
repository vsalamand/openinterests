"""The three blocking universe tests + feature prefix invariance (V5.2 §7.2,
étape D). They run against the real archive when present (the substrate is
immutable, so they are deterministic); skipped on boxes without it."""
import random

import pytest

from openinterests.research.exp1 import data as D
from openinterests.research.exp1.engine import atr, donchian, sma_close
from openinterests.research.exp1.signals import daily_context
from openinterests.research.exp1.universe import weekly_membership

pytestmark = pytest.mark.skipif(
    not (D.HL / "candles_1d.jsonl.gz").exists(), reason="archive absent")


@pytest.fixture(scope="module")
def daily():
    return D.load_candles("1d")


def test_universe_uses_no_future_information(daily):
    # membership at t computed on the FULL dataset must equal membership
    # computed on the dataset truncated at t — byte-for-byte.
    t = 1746403200  # 2025-05-05, a Monday
    full = weekly_membership(daily, t)
    trunc = {c: [r for r in rows if r["t"] < t] for c, rows in daily.items()}
    assert full == weekly_membership(trunc, t)


def test_universe_uses_no_missing_past(daily):
    # BTC listed 2022: its 1d depth at research start must far exceed the
    # 4h retention window — proof that depth comes from 1d, not 4h.
    t = 1716163200  # research start
    closed = [r for r in daily["BTC"] if r["t"] < t]
    assert len(closed) > 500
    assert "BTC" in weekly_membership(daily, 1716163200 + 86400 * 7)


def test_universe_is_stable_under_replay(daily):
    t = 1730678400  # 2024-11-04, a Monday
    assert weekly_membership(daily, t) == weekly_membership(daily, t)


def test_features_are_prefix_invariant(daily):
    c4 = D.load_candles("4h")
    rng = random.Random(42)
    coins = [c for c in ("BTC", "ETH", "SOL") if c in c4]
    for coin in coins:
        cs = c4[coin]
        dly = daily[coin]
        for _ in range(40):
            i = rng.randrange(200, len(cs) - 2)
            t = cs[i]["t"]
            pre4 = cs[:i + 1]
            pred = [r for r in dly if r["t"] + 86400 <= t]
            assert atr(cs, i) == atr(pre4, i)
            assert donchian(cs, i, 55, True) == donchian(pre4, i, 55, True)
            assert sma_close(cs, i, 20) == sma_close(pre4, i, 20)
            assert daily_context(dly, t) == daily_context(pred, t)
