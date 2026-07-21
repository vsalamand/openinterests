from __future__ import annotations

from openinterests.data.adapters import hyperliquid


def test_fetch_perp_ctx_finds_btc_by_index():
    universe = [{"name": "ETH"}, {"name": "SOL"}, {"name": "BTC"}]   # BTC not at position 0
    ctxs = [
        {"funding": "0.00001", "openInterest": "1.0", "markPx": "3000"},
        {"funding": "0.00002", "openInterest": "2.0", "markPx": "150"},
        {"funding": "0.0000125", "openInterest": "12000", "markPx": "65000"},
    ]
    payload = [{"universe": universe}, ctxs]

    def poster(url, body, headers=None, timeout=25):
        assert body == {"type": "metaAndAssetCtxs"}
        return payload

    out = hyperliquid.fetch_perp_ctx(poster=poster)
    assert out == {"funding": 1.25e-05, "open_interest_btc": 12000.0, "mark_px": 65000.0}
    assert all(isinstance(v, float) for v in out.values())
