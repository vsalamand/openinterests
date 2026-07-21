from __future__ import annotations

from openinterests.data.http import get_json

LLAMA_STBL = "https://stablecoins.llama.fi/stablecoincharts/all"


def fetch_stablecoin_history(*, getter=get_json) -> list:
    return getter(LLAMA_STBL)
