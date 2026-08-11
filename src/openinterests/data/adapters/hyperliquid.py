from __future__ import annotations

from openinterests.data.http import get_json, post_json

HL = "https://api.hyperliquid.xyz/info"
#: Public leaderboard dump (account addresses ranked by size/performance) —
#: the address list that makes observed liquidation prices queryable.
LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"


def fetch_perp_ctx(*, coin="BTC", poster=post_json) -> dict:
    data = poster(HL, {"type": "metaAndAssetCtxs"})
    universe = data[0]["universe"]
    ctxs = data[1]
    idx = next(i for i, u in enumerate(universe) if u["name"] == coin)
    ctx = ctxs[idx]
    return {"funding": float(ctx["funding"]),
            "open_interest_btc": float(ctx["openInterest"]),
            "mark_px": float(ctx["markPx"])}


def fetch_candles(interval: str, start_ms: int, end_ms: int, *,
                  coin="BTC", poster=post_json) -> list:
    """5m/1h/1d candles from the venue itself — the archive path for an
    instrument Binance does not list (chantier D, 2026-08-11).

    HYPE is the case that forced this: it is native to Hyperliquid,
    absent from Binance, and the ONLY instrument where this project's
    data advantage already exists — the profitable-cohort watchlist
    archived since 2026-08-09 trades this same book. HL serves 5m only
    about two weeks back, so HYPE can never be backtested; it can only
    accumulate forward, and an archive that starts late starts short.
    That is the shadow-cohort argument exactly: collection cannot be
    backfilled.

    Same row shape as the Binance adapter (`t` in SECONDS, `v` total
    volume) so a caller can archive either venue through one path — two
    shapes for one concept is the twin-drift defect this project keeps
    paying for.
    """
    data = poster(HL, {"type": "candleSnapshot",
                       "req": {"coin": coin, "interval": interval,
                               "startTime": int(start_ms),
                               "endTime": int(end_ms)}})
    out = []
    for c in data or []:
        out.append({"t": int(c["t"]) // 1000, "o": float(c["o"]),
                    "h": float(c["h"]), "l": float(c["l"]),
                    "c": float(c["c"]), "v": float(c.get("v") or 0)})
    out.sort(key=lambda c: c["t"])
    return out


def _account_value(row: dict) -> float:
    try:
        return float(row.get("accountValue") or 0)
    except (TypeError, ValueError):
        return 0.0


def fetch_whale_positions(*, coin="BTC", top_n=30, getter=get_json,
                          poster=post_json, sleeper=None) -> list:
    """OBSERVED liquidation prices for the largest visible HL accounts.

    Hyperliquid positions are on-chain: clearinghouseState serves each
    account's open positions with the exchange's own liquidationPx — real
    engine values, unlike the OI-projected estimate everywhere else. The
    address list comes from the public leaderboard, ranked by account value.
    Returns [{px, szi, value_usd}] for `coin`; any account failure is
    skipped, a top-level failure raises (caller wraps in safe())."""
    data = getter(LEADERBOARD)
    rows = data.get("leaderboardRows") if isinstance(data, dict) else data
    rows = [r for r in (rows or []) if isinstance(r, dict) and r.get("ethAddress")]
    rows.sort(key=_account_value, reverse=True)
    out: list = []
    for row in rows[:top_n]:
        addr = row["ethAddress"]
        try:
            st = poster(HL, {"type": "clearinghouseState", "user": addr})
        except Exception:  # noqa: BLE001 — one account never kills the sweep
            continue
        for ap in (st or {}).get("assetPositions") or []:
            pos = ap.get("position") or {}
            if pos.get("coin") != coin:
                continue
            lpx, szi = pos.get("liquidationPx"), pos.get("szi")
            try:
                lpx, szi = float(lpx), float(szi)
            except (TypeError, ValueError):
                continue
            if not szi or lpx <= 0:
                continue
            out.append({"px": lpx, "szi": szi,
                        "value_usd": abs(float(pos.get("positionValue") or 0))})
        if sleeper:
            sleeper(0.05)
    return out
