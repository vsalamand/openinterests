"""LOT 4b OF THE USABILITY MANDATE (§2.3): Undo steps back one change — the draft before
the last edit comes back whole (rules and fingerprint), or no draft when the edit had
made it; with nothing to undo the operation is refused and said."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, store


@pytest.fixture
def editor(tmp_path):
    store.seed(tmp_path)
    return ed.Editor(tmp_path, clock=lambda: 1791460800.0)


def test_undo_restores_the_draft_before_the_last_change(editor):
    first = editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})["draft"]
    editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["60", "75"]})
    back = editor.edit(momentum.ID, {"op": "undo"})["draft"]
    assert doc.rules(back) == doc.rules(first) and doc.fingerprint(back) == doc.fingerprint(first)
    assert store.draft(editor.root, momentum.ID) == back
    with pytest.raises(ed.Refused, match="nothing to undo"):          # one step back, said
        editor.edit(momentum.ID, {"op": "undo"})


def test_undoing_the_first_change_leaves_no_draft(editor):
    editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    out = editor.edit(momentum.ID, {"op": "undo"})
    assert out["draft"] is None and out["base"]["version"] == 6 and store.draft(editor.root, momentum.ID) is None


def test_nothing_to_undo_after_save_discard_or_at_first(editor):
    with pytest.raises(ed.Refused, match="nothing to undo"):
        editor.edit(momentum.ID, {"op": "undo"})
    editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    editor.discard(momentum.ID)
    with pytest.raises(ed.Refused, match="nothing to undo"):
        editor.edit(momentum.ID, {"op": "undo"})
    editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    editor.save(momentum.ID)
    with pytest.raises(ed.Refused, match="nothing to undo"):
        editor.edit(momentum.ID, {"op": "undo"})
    assert [v["version"] for v in store.versions(editor.root, momentum.ID)][-1] == 7   # the saved version kept
