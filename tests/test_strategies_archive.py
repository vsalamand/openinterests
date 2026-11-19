"""ARCHIVE AND RESTORE (Strategy Builder v3 mandate §8.1, §4.4): never erased — an archived
strategy leaves the list entirely (Vincent, 2026-10-15), keeps its versions, its preview and its
pages; Restore brings it back; the strategy in service is refused."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import editor as ed, momentum, store
from openinterests.app import strategy_pages as pages
from tests.momentum_register import in_service


def test_the_strategy_in_service_is_never_archived(tmp_path):
    store.seed(tmp_path)
    in_service(tmp_path)                                    # Momentum's v6, as production's register begins
    with pytest.raises(ed.Refused, match="an active strategy cannot be archived"):
        ed.Editor(tmp_path).archive(momentum.ID)
    assert not store.archived(tmp_path, momentum.ID)


def test_an_archived_strategy_leaves_the_list_and_keeps_everything(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.create("ttttt", "ttttt")
    e.save("ttttt")
    e.archive("ttttt")
    files = pages.render(tmp_path)
    #: THE LIST IS THE STRATEGIES LIBRARY SINCE LOT 4 (framing 61 §4), the former strategies after its own
    listing = files["watchlist/library/index.html"]
    assert "ttttt" not in listing                                              # out of the list (Vincent, 2026-10-15)
    assert "watchlist/ttttt/edit/index.html" in files                         # its page kept
    assert [v["version"] for v in store.versions(tmp_path, "ttttt")] == [1]
    assert e.draft("ttttt")["archived"] is True
    e.restore("ttttt")
    listing = pages.render(tmp_path)["watchlist/library/index.html"]
    assert e.draft("ttttt")["archived"] is False
    assert 'data-sid="ttttt"' in listing.split('class="slib" data-list="archived"')[0]          # listed again
