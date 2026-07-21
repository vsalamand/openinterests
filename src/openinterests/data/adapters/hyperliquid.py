from __future__ import annotations

from openinterests.data.http import post_json

HL = "https://api.hyperliquid.xyz/info"


def fetch_perp_ctx(*, coin="BTC", poster=post_json) -> dict:
    data = poster(HL, {"type": "metaAndAssetCtxs"})
    universe = data[0]["universe"]
    ctxs = data[1]
    idx = next(i for i, u in enumerate(universe) if u["name"] == coin)
    ctx = ctxs[idx]
    return {"funding": float(ctx["funding"]),
            "open_interest_btc": float(ctx["openInterest"]),
            "mark_px": float(ctx["markPx"])}
