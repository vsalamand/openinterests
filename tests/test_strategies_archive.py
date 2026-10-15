"""ARCHIVE AND RESTORE (Strategy Builder v3 mandate §8.1, §4.4): never erased — an archived
strategy leaves the list for an « Archived » group, keeps its versions, its preview and its
pages; Restore brings it back; the strategy in service is refused."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import editor as ed, momentum, pages, store


def test_the_strategy_in_service_is_never_archived(tmp_path):
    store.seed(tmp_path)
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
    listing = files["strategies/index.html"]
    head, _, shelf = listing.partition('<div class="sgroup">Archived</div>')
    assert "ttttt" not in head and "ttttt" in shelf and 'href="strategies/ttttt/edit/"' in shelf
    assert "strategies/ttttt/edit/index.html" in files                         # its page kept
    assert [v["version"] for v in store.versions(tmp_path, "ttttt")] == [1]
    assert e.draft("ttttt")["archived"] is True
    e.restore("ttttt")
    listing = pages.render(tmp_path)["strategies/index.html"]
    assert "Archived" not in listing and e.draft("ttttt")["archived"] is False
    assert "ttttt" in listing.partition("+ New strategy")[2]             # listed again, under « + New strategy » (2026-10-15)
