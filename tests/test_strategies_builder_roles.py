"""THE BUILDER SETS A CRITERION'S ROLE (swing product mandate, lot 6a): in a new version only — the role chosen on one
criterion gives every other its default (an event the trigger, a condition context); a criterion rewritten keeps
its role; one added to a version with roles takes its default; the version saved conforms, a new fingerprint, the
versions before untouched. SINCE THE TIMEFRAME MANDATE every draft is on its units' closes (§6): its criteria take
their roles — Setup, Entry, Context, Abstains when — at its first edit."""
from __future__ import annotations

import pytest

from openinterests.app import builder_page
from openinterests.ideas.strategies import document as doc, editor as ed, momentum, store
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
    got = e.edit("copy", {"op": "set", "index": 2, "values": ["23"]})               # the first edit: every role
    assert [c["role"] for c in got["draft"]["selection"]["criteria"]] == ["context"] * 4 + ["setup"] + ["context"] * 4
    assert got["roles"][4] == ["setup", "entry"] and got["roles"][5] == ["context", "entry", "abstain"]
    assert got["roles"][7] == ["context"]
    assert got["role_words"] == {"context": "Context", "setup": "Setup", "entry": "Entry", "abstain": "Abstains when"}
    c5 = got["draft"]["selection"]["criteria"][5]                                   # 24h change at most +30 %
    #: THE AUTHOR SETS THE ABSTENTION ITSELF (Vincent, 2026-10-14): « abstains when 24h change above 30 % »
    said = dict(c5, comparison="above", values=["0.30"], role="abstain")
    got = e.edit("copy", {"op": "replace", "index": 5, "criterion": said})
    stored = got["draft"]["selection"]["criteria"][5]
    assert (stored["comparison"], stored["values"], stored["role"]) == ("at_most", ["0.30"], "abstain")   # its complement
    assert [c["role"] for c in got["draft"]["selection"]["criteria"]] == [
        "context", "context", "context", "context", "setup", "abstain", "context", "context", "context"]
    assert got["abstains"][5] == "> +30%" and got["abstains"][0] is None          # shown: what the author set
    assert (got["builder"][5]["comparison"], got["builder"][5]["values"]) == ("above", ["0.30"])   # the sheet's
    c0 = got["draft"]["selection"]["criteria"][0]
    got = e.edit("copy", {"op": "replace", "index": 5, "criterion": {k: said[k] for k in said if k != "role"}})
    assert got["draft"]["selection"]["criteria"][5] == stored                        # rewritten as set: role kept
    with pytest.raises(ed.Refused, match="an abstention is above, below, at most or at least"):
        e.edit("copy", {"op": "replace", "index": 1, "criterion": dict(
            got["draft"]["selection"]["criteria"][1], role="abstain")})               # RSI 55–75: a range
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
        store.draft(tmp_path, "copy")["selection"]["criteria"][5], comparison="above", role="abstain")})
    with pytest.raises(ed.Refused):
        e.edit("copy", {"op": "replace", "index": 4, "criterion": dict(c4, role="veto")})
    assert store.draft(tmp_path, "copy")["selection"]["criteria"][4]["role"] == "setup"


def test_the_criterion_sheet_carries_the_role_control():
    page = builder_page.builder_page(momentum.ID, momentum.NAME)
    assert 'field("Role", segH("role", roles' in page and "out.role = r" in page
    assert "S.roleWords[r]" in page and "S.abstains[i] ?" in page and "FLIP[c.comparison]" in page


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_in_a_browser_the_author_sets_the_abstention_and_the_complement_is_stored(tmp_path):
    """Momentum's 24h change « at most +30 % »: « Abstains when » pressed, the sheet reads « Above 30 % » — the same
    rule said the other way; Done stores « at most 0.30 », role abstain, and the card reads « > +30 % »."""
    playwright = pytest.importorskip("playwright.sync_api")
    from tests.test_strategies_builder_page import _serve, converted
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(url)
            p.click('.kcard[data-ci="5"]')
            p.click('#blayer [data-seg="role"] [data-v="abstain"]')
            assert p.get_attribute('#blayer [data-seg="cmp"] [data-v="above"]', "aria-pressed") == "true"
            assert p.input_value('#blayer [data-val="0"]') == "30"
            p.click('#blayer [data-sa="1"]')
            converted(p)                                               # Momentum's v6: its conversion said, first
            p.wait_for_function("document.querySelector('.kcard[data-ci=\"5\"]').textContent.indexOf('> +30%') >= 0")
            c = store.draft(root, momentum.ID)["selection"]["criteria"][5]
            assert (c["comparison"], c["role"]) == ("at_most", "abstain") and float(c["values"][0]) == 0.3
            b.close()
    finally:
        for s in servers:
            s.shutdown()
