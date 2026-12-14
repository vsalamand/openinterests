"""THE MINUTE'S RENDER WITH NO ACCOUNT NAMED (Mainnet's first install, 2026-11-25, after #1532): on a fresh root, no
trader (OI_NO_TRADER), no `<root>/mainnet/state.json` — `account_files.acting` names no account (`configured` None),
and three personal reads of the render raised `NoAccount` (pages.py `rec_fiches` -> `manual.read`, `_write_states`,
market_page -> `trades.fills`): the whole render aborted, Markets, the style and the script never written. With no
account named, those personal parts are none — each account's own is served at its request (`pages.account_part`).

`real_account`: the scenes' seam (an account always named) removed, as production runs."""
from __future__ import annotations

import pytest

from openinterests.account import files as account_files
from openinterests.app import pages as mpages
from openinterests.market import capture as cap

NOW_MS = 1_795_600_000_000


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    root = tmp_path / "momentum-breakout"
    root.mkdir()
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    monkeypatch.setenv("OI_NO_TRADER", "1")
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(root))
    assert account_files.configured(root) is None           # no trader's state: nothing names an account
    return root


def _render(root):
    from scripts.machine import paper
    with paper.render_account(root):                        # the account paper.py's render names
        return mpages.render_live(root, [], rendered_ms=NOW_MS, marks={})


@pytest.mark.real_account
def test_a_fresh_root_with_no_account_named_renders_markets_the_style_and_the_script(fresh):
    files = _render(fresh)
    for name in ("markets/index.html", "oi.js", "oi.css"):
        assert name in files, name
    assert not list((fresh / "mainnet").glob("accounts/*")) if (fresh / "mainnet").exists() else True


@pytest.mark.real_account
def test_with_a_capture_written_its_markets_have_rows_opening_their_asset_pages(fresh):
    from tests.test_momentum_capture import first_market_only
    capture = cap.read(post=first_market_only(), clock=lambda: (NOW_MS - 60_000) / 1000)
    cap.append(fresh, capture)
    files = _render(fresh)
    coins = sorted(capture["ctx"])
    html = files["markets/index.html"]
    html = html.decode() if isinstance(html, bytes) else html
    assert 'id="oitape"' in html and "Levels" in html
    #: ITS ROWS, EACH OPENING ITS ASSET'S PAGE (served by the desk at its request, `web_decide`, not a render's file): the
    #: minute's market file every page reads (Search, the banner); Markets opens on Levels (framing 93), whose columns
    #: wait for the facts pass's levels, none on a fresh root
    import json
    rows = json.loads(files["search.json"])["rows"]
    assert coins and sorted(r["c"] for r in rows) == coins
    assert all(r["h"].endswith(f"asset/{r['c'].lower()}/") for r in rows), rows
