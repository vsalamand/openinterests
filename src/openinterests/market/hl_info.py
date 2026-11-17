"""PUBLIC HYPERLIQUID READS — candles, funding, mid, fees. No key, ever.

Four `info` requests, the same endpoint `scripts/archive_hl.py` reads:
`candleSnapshot` (1h), `fundingHistory`, `allMids`, `userFees`. Nothing here
signs, holds a key, or imports an order transport or a trading SDK.

EVERY READ RETURNS ITS VALUE, ITS HOUR AND ITS SOURCE
------------------------------------------------------
so the caller records it as an input before using it; a replay re-reads the
recorded value and never the network. A read that cannot be trusted raises
`Unavailable` with the reason — an answer that is not understood is missing
data, never a plausible default.

THE SEAM IS `post`
------------------
Tests pass real recorded answers (`tests/fixtures/paper/`); the suite's
network seal stays closed.
"""
from __future__ import annotations

import json
import time
import urllib.request

from openinterests.research.paper.model import COIN, HOUR_S, D

INFO_URL = "https://api.hyperliquid.xyz/info"
#: Enough closed candles for a 200-candle window, with margin for a gap.
LOOKBACK_H = 260


class Unavailable(Exception):
    """A public read that did not produce a trustworthy value."""


def post_json(body: dict, *, timeout: float = 20):
    requete = urllib.request.Request(INFO_URL, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        return json.load(reponse)


def _decimal(texte, quoi):
    try:
        valeur = D(texte)
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"{quoi}: unreadable number {texte!r}") from exc
    if not valeur.is_finite():
        raise Unavailable(f"{quoi}: non-finite {texte!r}")
    return valeur


class Market:
    """The four reads, with an injectable `post` and clock."""

    def __init__(self, *, post=post_json, clock=time.time, coin: str = COIN):
        self._post = post
        self._clock = clock
        #: The instrument read; BTC for the pilot, any listed coin for a
        #: research session's mandate (mandate MVP 2 T3 §7).
        self.coin = coin

    def _read(self, body: dict, quoi: str):
        try:
            return self._post(body)
        except Unavailable:
            raise
        except Exception as exc:                        # noqa: BLE001
            raise Unavailable(f"{quoi}: {type(exc).__name__}") from None

    def candles(self, now_ts: int, lookback_h: int = LOOKBACK_H) -> dict:
        """Closed 1h candles `[t, o, h, l, c, v]` (v in BTC), and the OPEN of
        the candle in progress.

        A candle is closed iff `t + 3600 ≤ now`. The one in progress is never
        returned as a candle: only its opening price, which is fixed once the
        hour has started, for the rule exit of a decision taken now.
        """
        corps = {"type": "candleSnapshot", "req": {
            "coin": self.coin, "interval": "1h",
            "startTime": (now_ts - lookback_h * HOUR_S) * 1000,
            "endTime": now_ts * 1000}}
        brut = self._read(corps, "candleSnapshot")
        if not isinstance(brut, list):
            raise Unavailable("candleSnapshot: answer is not a list")
        closes, en_cours = [], None
        for b in brut:
            if not isinstance(b, dict) or b.get("s") != self.coin or b.get("i") != "1h":
                raise Unavailable(f"candleSnapshot: unexpected candle {b!r}")
            t_ms = b.get("t")
            if isinstance(t_ms, bool) or not isinstance(t_ms, int) or t_ms % (HOUR_S * 1000):
                raise Unavailable(f"candleSnapshot: opening {t_ms!r} not on the hour")
            if b.get("T") != t_ms + HOUR_S * 1000 - 1:
                raise Unavailable(f"candleSnapshot: close stamp {b.get('T')!r} "
                                  f"inconsistent with opening {t_ms}")
            t = t_ms // 1000
            o, h, l, c, v = (_decimal(b.get(k), f"candle {t} {k}") for k in "ohlcv")
            if not (l <= min(o, c) and max(o, c) <= h):
                raise Unavailable(f"candleSnapshot: candle {t} is not a candle")
            if t + HOUR_S <= now_ts:
                closes.append([t, str(o), str(h), str(l), str(c), str(v)])
            elif t <= now_ts:
                en_cours = [t, str(o)]
        closes.sort()
        return {"closed": closes, "current_open": en_cours, "t_read": now_ts,
                "source": "candleSnapshot"}

    def funding(self, start_ts: int) -> dict:
        """Hourly funding rates since `start_ts`, by hour."""
        brut = self._read({"type": "fundingHistory", "coin": self.coin,
                           "startTime": start_ts * 1000}, "fundingHistory")
        if not isinstance(brut, list):
            raise Unavailable("fundingHistory: answer is not a list")
        taux = {}
        for f in brut:
            if not isinstance(f, dict) or f.get("coin") != self.coin:
                raise Unavailable(f"fundingHistory: unexpected row {f!r}")
            instant = f.get("time")
            if isinstance(instant, bool) or not isinstance(instant, int):
                raise Unavailable(f"fundingHistory: time {instant!r}")
            heure = (instant // 1000) - (instant // 1000) % HOUR_S
            taux[heure] = str(_decimal(f.get("fundingRate"), f"funding {heure}"))
        return {"rates": sorted([h, r] for h, r in taux.items()),
                "t_read": int(self._clock()), "source": "fundingHistory"}

    def mid(self) -> dict:
        brut = self._read({"type": "allMids"}, "allMids")
        if not isinstance(brut, dict) or COIN not in brut:
            raise Unavailable(f"allMids: no {COIN}")
        prix = _decimal(brut[COIN], "allMids")
        if prix <= 0:
            raise Unavailable(f"allMids: {COIN} at {prix}")
        return {"price": str(prix), "t_read": int(self._clock()),
                "source": "allMids"}

    def fees(self, address: str) -> dict:
        """The account's taker rate, `userCrossRate`, read publicly.

        No rate in the answer is `Unavailable`: the simulation stays
        incomplete rather than priced with a default.
        """
        brut = self._read({"type": "userFees", "user": address}, "userFees")
        if not isinstance(brut, dict) or "userCrossRate" not in brut:
            raise Unavailable("userFees: no userCrossRate in the answer")
        taux = _decimal(brut["userCrossRate"], "userCrossRate")
        if not 0 <= taux < D("0.01"):
            raise Unavailable(f"userFees: implausible userCrossRate {taux}")
        return {"rate": str(taux), "address": address,
                "t_read": int(self._clock()),
                "source": "userFees.userCrossRate"}
