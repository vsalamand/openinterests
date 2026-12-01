"""THE LEFT PANE'S COLUMN DESCRIPTION IS READ WHOLE (framing 83, independent UX review: « Spot buyers minus sellers ·
Binance, … » cut at 1 280 px, the venues lost): in the asset page's narrow Markets column, a description wraps rather than
ending in an ellipsis; Markets' own wide columns keep their one line."""
from __future__ import annotations

from openinterests.app import asset_page, columns


def test_the_pane_s_description_wraps_markets_keeps_one_line():
    assert ".lp .cdsc{white-space:normal}" in asset_page.CSS
    assert "white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" in columns.CSS
