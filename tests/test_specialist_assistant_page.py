"""THE ASSISTANT TAB (mandate MVP 2 T3 §3.8, §9): the states and their words,
on the real pages of the admin, driven like a browser (GET, POST with the
form's token), the model scripted, the sandbox's unit replaced locally."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.specialists import session as S
from openinterests.specialists.admin import Admin
from openinterests.specialists.assistant_page import AssistantPages
from tests.draft_scene import T, VALUES, H, local_sandbox, scenes
from tests.test_specialist_assistant import (MAINTENANT, Client, Marche, _methode, _msg,
                                             _source, _v2)

__all__ = ["local_sandbox"]


@pytest.fixture
def tab(tmp_path, local_sandbox):
    client = Client()
    admin = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None,
                  clock=lambda: MAINTENANT)
    admin.assistant = AssistantPages(admin, market_for=Marche, runner=local_sandbox,
                                     client_factory=lambda: client)
    return admin, client


def _post(admin, path, **champs):
    form = {"t": [admin.token], **{k: [v] for k, v in champs.items()}}
    status, corps = admin.post(path, {}, form)
    for t in list(admin.assistant.working.values()):
        t.join()
    return status, corps


def _page(admin, sid):
    return admin.get(f"/assistant/{sid}", {})[1]


def test_the_two_entries(tab):
    admin, _c = tab
    status, html = admin.get("/assistant", {})
    assert status == 200 and "I have an idea" in html and "Propose me leads" in html
    assert '<a href="/assistant">Assistant</a>' in admin.get("/", {})[1]


def test_the_path_of_the_fixed_case_on_the_real_screens(tab):
    admin, client = tab
    client.script += [_msg(("data_catalogue", {}), stop="tool_use"),
                      _msg(_methode(VALUES, scenes()), stop="tool_use"),
                      _msg("The method is below. Press Build this method.")]
    status, ou = _post(admin, "/assistant/start", entry="idea",
                       text="When BTC longs have paid a high funding rate for several hours and "
                            "the price no longer makes a new 4-hour high, sell the move back down.")
    assert status == 303
    sid = ou.rsplit("/", 1)[1]
    html = _page(admin, sid)
    #: BEFORE BUILDING: the rule, its values, its scenes with their answers.
    assert "I have an idea · started" in html
    assert "The method, v1" in html and "If longs paid at least 0.0000125" in html
    assert "Card · short · close_ref 100.00, stop 101.50, target 97.00" in html
    assert "Silent · funding_not_high" in html and "Build this method</button>" in html
    #: THE PRESS, THEN ONE LINE OF STATE PER STEP.
    client.script += [_msg(_source(VALUES, scenes()), stop="tool_use"),
                      _msg(("check_conformance", {"version": 1}), stop="tool_use"),
                      _msg(("run_replay", {"versions": "[1]"}), stop="tool_use"),
                      _msg("v1 is replayed.")]
    _post(admin, f"/assistant/{sid}/build")
    html = _page(admin, sid)
    for etat in ("Working · writing the family", "Working · conformance 1 of 3",
                 "Working · replay"):
        assert etat in html
    assert "Build this method</button>" not in html
    assert "Replay · " in html and "No ranking." in html
    lien = re.search(r'href="(/assistant/[^"]+/trade\?[^"]+)"', html).group(1).replace("&amp;", "&")
    chemin, requete = lien.split("?")
    q = {k: [v] for k, v in (x.split("=") for x in requete.split("&"))}
    trade = admin.get(chemin, q)[1]
    assert "reproduces the recorded net result to the cent" in trade
    assert "longs paid 0.00002 per hour" in trade and "net: " in trade
    #: THE CHANGE: v1 → v2 side by side, the difference marked.
    v2, sc2 = _v2()
    client.script += [_msg(_methode(v2, sc2), stop="tool_use"), _msg("v2 at 24 hours.")]
    _post(admin, f"/assistant/{sid}/send", text="Require the funding condition for 24 hours.")
    assert "The method, v2" in _page(admin, sid)
    client.script += [_msg(_source(v2, sc2), stop="tool_use"),
                      _msg(("check_conformance", {"version": 2}), stop="tool_use"),
                      _msg(("run_replay", {"versions": "[1, 2]"}), stop="tool_use"),
                      _msg(("preview", {"version": 2}), stop="tool_use"),
                      _msg(("preview", {"version": 2, "withhold_funding": True}), stop="tool_use"),
                      _msg(("save_draft_agent", {"version": 2}), stop="tool_use"),
                      _msg("Saved as a draft.")]
    _post(admin, f"/assistant/{sid}/build")
    html = _page(admin, sid)
    assert "v2 differs from v1: other trades" in html and 'class="diff">persist_h 24' in html
    assert re.search(r"(Card|Silent) · \d\d:\d\d UTC", html) and " · read " in html
    assert "Silent · 00:00 UTC · a series needed by the rule is missing: funding" in html
    assert "Draft saved · not watching · v2 · " in html
    assert "What was examined" in html and "<b>X1</b> · data of the mandate" in html
    #: NO PAPER, NO SIMULATION PROSE on the assistant's screens.
    assert "paper" not in html.lower() and "simulat" not in html.lower()


def test_a_refusal_is_terminal_and_shown(tab):
    admin, client = tab
    client.script += [_msg("Refused · missing series: open interest history is not integrated "
                           "in this delivery.")]
    _s, ou = _post(admin, "/assistant/start", entry="idea", text="Only if open interest rose.")
    html = _page(admin, ou.rsplit("/", 1)[1])
    assert '<p class="refusal">Refused · missing series: open interest history' in html


def test_leads_are_shown_in_three_parts_with_their_ledger_ids(tab):
    admin, client = tab
    code = ("import json\nr = json.load(open('data/BTC/funding_1h.json'))\n"
            "print(json.dumps({'hours': len(r)}))\n")
    fiche = {"title": "Crowded longs", "observation": "Funding stays high.",
             "figures": [{"value": "143 hours", "ledger": "E1"}], "mechanism": "Longs pay.",
             "limits": "Six days of data.", "invalidation": "No pullback.", "data": "OI absent."}
    client.script += [_msg(("examine", {"question": "How many hours?", "code": code,
                                        "series": json.dumps({"BTC": ["funding_1h"]})}),
                           stop="tool_use"),
                      _msg("```sheets " + json.dumps({"sheets": [fiche, fiche]}) + "```")]
    _s, ou = _post(admin, "/assistant/start", entry="leads", text="Crowded longs.",
                   instruments="BTC")
    html = _page(admin, ou.rsplit("/", 1)[1])
    for part in ("Observed", "Hypothesis", "Unknown"):
        assert f'<div class="part">{part}</div>' in html
    assert "143 hours <span class='muted'>(E1)</span>" in html
    assert "<b>E1</b> · How many hours?" in html


def test_one_conversation_at_a_time_on_the_page(tab):
    admin, client = tab
    client.script += [_msg("Hello."), _msg("Hello.")]
    _post(admin, "/assistant/start", entry="idea", text="first")
    status, html = _post(admin, "/assistant/start", entry="idea", text="second")
    assert status == 400 and "another conversation is open" in html
    assert admin.get("/assistant", {})[0] == 303


def test_the_admin_starts_with_the_assistant_key_and_no_other(monkeypatch, tmp_path):
    import importlib.util
    from pathlib import Path
    chemin = Path(__file__).resolve().parents[1] / "scripts/machine/admin.py"
    spec = importlib.util.spec_from_file_location("admin_script", chemin)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    servis = []
    monkeypatch.setattr(m, "serve", lambda admin, port: servis.append(admin))
    base = {"OI_AGENTS_DIR": str(tmp_path / "a"), "OI_PAPER_DIR": str(tmp_path / "p")}
    assert m.main({**base, "ANTHROPIC_API_KEY": "sk-test"}) == 0
    assert servis and servis[0].assistant is not None
    assert m.main({**base, "ANTHROPIC_API_KEY": "sk", "OI_HL_PRIVATE_KEY": "0x"}) == 2


def test_a_session_writes_no_product_journal(tab, tmp_path):
    """Everything a session writes lives under its own directory and its
    draft's: no journal line, no active pointer, no store version."""
    admin, client = tab
    test_the_path_of_the_fixed_case_on_the_real_screens(tab)
    ecrits = [p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file()]
    #: the admin's own form token is the one other file of the store.
    racines = {p.parts[1] for p in ecrits if p.parts[0] == "agents"} - {".admin-form-token"}
    assert not (tmp_path / "paper").exists()
    assert racines == {S.SESSIONS, S.active(admin.agents) and
                       "d" + S.active(admin.agents)["sid"].lower()}
    assert not any(p.name in ("journal.jsonl", "active.json") and p.parts[1] != S.SESSIONS
                   for p in ecrits)
    assert not any(p.name.startswith("v") and p.suffix == ".json" for p in ecrits)


class _SansBougies(Marche):
    def candles(self, now, lookback):
        from openinterests.research.paper.market import Unavailable
        if lookback < 1000:
            raise Unavailable("candleSnapshot: timeout")
        return super().candles(now, lookback)


def test_candles_unavailable_shows_the_message_and_no_verdict(tab):
    admin, client = tab
    admin.assistant.market_for = _SansBougies
    client.script += [_msg(_methode(VALUES, scenes()), stop="tool_use"), _msg("Read it.")]
    _s, ou = _post(admin, "/assistant/start", entry="idea", text="the fixed case")
    sid = ou.rsplit("/", 1)[1]
    client.script += [_msg(_source(VALUES, scenes()), stop="tool_use"),
                      _msg(("check_conformance", {"version": 1}), stop="tool_use"),
                      _msg(("preview", {"version": 1}), stop="tool_use"), _msg("No candles.")]
    _post(admin, f"/assistant/{sid}/build")
    html = _page(admin, sid)
    assert "<h2>Candles unavailable · candleSnapshot: timeout</h2>" in html
    assert "Card · " not in html.split("Candles unavailable")[1][:200]


def test_a_picked_lead_is_built_with_the_exploratory_label(tab):
    admin, client = tab
    test_leads_are_shown_in_three_parts_with_their_ledger_ids(tab)
    sid = S.active(admin.agents)["sid"]
    assert "Build this lead</button>" in _page(admin, sid)
    client.script += [_msg(_methode(VALUES, scenes()), stop="tool_use"), _msg("Read it.")]
    status, _c = _post(admin, f"/assistant/{sid}/lead", k="2")
    assert status == 303 and S.load(admin.agents, sid)["from_sheet"] == 2
    client.script += [_msg(_source(VALUES, scenes()), stop="tool_use"),
                      _msg(("check_conformance", {"version": 1}), stop="tool_use"),
                      _msg(("run_replay", {"versions": "[1]"}), stop="tool_use"), _msg("Done.")]
    _post(admin, f"/assistant/{sid}/build")
    assert "<b>exploratory · same data as the search</b>" in _page(admin, sid)


def test_without_a_provisioned_key_the_assistant_says_so(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    admin = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None,
                  clock=lambda: MAINTENANT)
    admin.assistant = AssistantPages(admin, market_for=Marche)
    _s, ou = _post(admin, "/assistant/start", entry="idea", text="x")
    assert "Refused · no API key is provisioned on this server" in _page(admin, ou.rsplit("/", 1)[1])


def test_a_page_opened_before_a_restart_still_submits(tmp_path):
    """Bug of 2026-09-28 13:48 UTC: the admin drew a new form token at each
    start, so a page opened before a restart was refused as « stale ». The
    token is kept in the agent store and survives a restart."""
    avant = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None)
    apres = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None)
    assert apres.token == avant.token
    fichier = tmp_path / "agents" / ".admin-form-token"
    assert oct(fichier.stat().st_mode & 0o777) == "0o600"
    status, _c = apres.post("/suspend", {}, {"t": [avant.token]})
    assert status == 303
    #: A FORM THAT IS NOT OURS is still refused, and says how to recover.
    status, html = apres.post("/suspend", {}, {"t": ["forged"]})
    assert status == 403 and 'href="/"' in html
