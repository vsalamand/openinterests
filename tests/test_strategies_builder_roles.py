"""THE BUILDER SETS A CRITERION'S ROLE (swing product mandate, lot 6a): in a new version only — the role chosen on one
criterion gives every other its default (an event the trigger, a condition context); a criterion rewritten keeps
its role; one added to a version with roles takes its default; the version saved conforms, a new fingerprint, the
versions before untouched. A draft where no role was chosen saves without any."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import builder_page, document as doc, editor as ed, momentum, store
from tests.test_strategies_criterion_roles import V6_SHA

T = "2026-10-14T10:00:00.000Z"


def _copy(root):
    e = ed.Editor(root)
    e.create("copy", "Copy")
    store.edit(root, "copy", rules=doc.rules(momentum.version(6)), now=T)
    return e


def test_a_role_chosen_gives_the_others_their_default_and_the_saved_version_conforms(tmp_path):
    store.seed(tmp_path)
    e = _copy(tmp_path)
    got = e.edit("copy", {"op": "set", "index": 2, "values": ["23"]})               # no role chosen: none written
    assert not any("role" in c for c in got["draft"]["selection"]["criteria"])
    assert got["roles"][4] == ["trigger"] and got["roles"][5] == ["context", "abstain"] and got["roles"][7] == ["context"]
    assert got["role_words"] == {"context": "Context", "trigger": "Trigger", "abstain": "Abstains when"}
    c5 = got["draft"]["selection"]["criteria"][5]
    got = e.edit("copy", {"op": "replace", "index": 5, "criterion": dict(c5, role="abstain")})
    assert [c["role"] for c in got["draft"]["selection"]["criteria"]] == [
        "context", "context", "context", "context", "trigger", "abstain", "context", "context", "context"]
    c0 = got["draft"]["selection"]["criteria"][0]
    got = e.edit("copy", {"op": "replace", "index": 5, "criterion": {k: c5[k] for k in c5 if k != "role"}})
    assert got["draft"]["selection"]["criteria"][5]["role"] == "abstain"            # rewritten: its role kept
    assert got["abstains"][5] == "> +30 %" and got["abstains"][0] is None          # its card: what makes it abstain
    got = e.edit("copy", {"op": "add", "criterion": {k: c0[k] for k in ("element", "params", "comparison", "values")}})
    assert got["draft"]["selection"]["criteria"][-1]["role"] == "context"
    v = e.save("copy")["version"]
    assert doc.validate({k: v[k] for k in v if k != "sha256"}) == [] and all("role" in c for c in v["selection"]["criteria"])
    assert doc.fingerprint(momentum.version(6)) == V6_SHA


def test_a_role_the_criterion_cannot_take_is_refused_nothing_written(tmp_path):
    store.seed(tmp_path)
    e = _copy(tmp_path)
    c4 = store.draft(tmp_path, "copy")["selection"]["criteria"][4]                  # A-B-C, an event
    e.edit("copy", {"op": "replace", "index": 5, "criterion": dict(
        store.draft(tmp_path, "copy")["selection"]["criteria"][5], role="abstain")})
    with pytest.raises(ed.Refused):
        e.edit("copy", {"op": "replace", "index": 4, "criterion": dict(c4, role="veto")})
    assert store.draft(tmp_path, "copy")["selection"]["criteria"][4]["role"] == "trigger"


def test_the_criterion_sheet_carries_the_role_control():
    page = builder_page.builder_page(momentum.ID, momentum.NAME)
    assert 'field("Role", segH("role", roles' in page and "out.role = r" in page
    assert "S.roleWords[c.role]" in page and "S.abstains[i] ?" in page                                           # the role's tag on its card
