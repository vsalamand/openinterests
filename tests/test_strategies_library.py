"""STRATEGIES, LOT 4 (framing 61 §4, mockups S1–S3; Vincent, 2026-11-13): the library, the Playbook of the strategies
followed, the strategy's page by ownership, archive and delete, the Builder's one Cancel / Save and its screener."""
from __future__ import annotations

import json
import types
import re
from pathlib import Path

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.ideas.strategies import builder_simple, library, picker
from openinterests.ideas.strategies import editor, starting, store
from openinterests.app import playbook
from tests.account_scene import mine

NOW = "2026-11-13T09:00:00.000Z"
FIELDS = {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
          "setup": [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"}], "n": "20",
          "entry_pct": "1", "r": "2", "candles": "6"}


@pytest.fixture
def root(tmp_path):
    ideas.install(tmp_path, now_iso=NOW)
    return tmp_path


def _copy(root, src="spot-bid-breakout") -> str:
    """Duplicate as the Builder does it: the copy's Builder prefilled, Save writes it — the user's."""
    page = playbook.builder(root, None, copy_of=src)
    name = json.loads(re.search(r'id="sbdata" type="application/json">(.*?)</script>', page).group(1))["name"]
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]              # the Builder's id of a new strategy
    return editor.Editor(root).simple(slug, {"name": name, "fields": FIELDS, "new": True})["id"]


def _ledger_begun(root):
    """An installation whose ledger of strategies that produced ideas is already written, empty (`ideas.PRODUCED`)."""
    from openinterests.ideas import trade_ideas as ideas
    (root / ideas.DIR).mkdir(parents=True, exist_ok=True)
    (root / ideas.DIR / ideas.PRODUCED).write_text("[]")


def _unserved(root, src="spot-bid-breakout") -> str:
    """A COPY NEVER IN SERVICE, written by the store alone: the Builder's Save puts every new strategy in service
    (decision 7)."""
    name = store.copy_name(root, src)
    ident = store.new_id(root, name)
    store.create(root, ident=ident, name=name, rules=starting.simple_rules(FIELDS), now=NOW)
    store.save(root, ident, now=NOW)
    return ident


def _other(root, ident="spot-bid-breakout") -> str:
    """ANOTHER USER'S STRATEGY: its identity's owner set to someone else (the product has one user today)."""
    path = root / store.ROOT_NAME / ident / "strategy.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text()), owner="someone-else")))
    return ident


def _acts(html: str) -> list:
    return re.findall(r'class="btn[^"]*"[^>]*>(✓ Following|Follow|Edit|Duplicate|Pause|Resume|Archive|Restore|Delete)<', html)


# -- ownership -------------------------------------------------------------------------------------------------------

def test_the_starting_strategies_are_the_user_s_and_another_user_s_offers_follow_and_duplicate_only(root):
    """Vincent, 2026-11-13: « une stratégie doit OBLIGATOIREMENT appartenir à un user, donc moi par défaut »."""
    assert {store.owner(root, i) for i, _n, _r in starting.STARTING} == {store.USER}
    assert _acts(playbook.fiche(root, "short-build-up-breakdown")) == ["✓ Following", "Edit", "Duplicate", "Pause",
                                                                       "Archive", "Delete"]
    assert "watchlist/short-build-up-breakdown/simple/index.html" in playbook.files(root)
    _other(root, "short-build-up-breakdown")
    assert _acts(playbook.fiche(root, "short-build-up-breakdown")) == ["✓ Following", "Duplicate"]
    files = playbook.files(root)
    assert "watchlist/short-build-up-breakdown/simple/index.html" not in files          # no Builder but the owner's
    assert "watchlist/short-build-up-breakdown/duplicate/index.html" in files


def test_the_owner_sees_edit_duplicate_archive_delete(root):
    ident = _copy(root)
    assert store.owner(root, ident) == store.USER
    assert _acts(playbook.fiche(root, ident)) == ["✓ Following", "Edit", "Duplicate", "Pause", "Archive", "Delete"]
    assert f"watchlist/{ident}/simple/index.html" in playbook.files(root)


def test_only_the_owner_edits_archives_deletes_or_switches_on(root):
    _other(root)
    e = editor.Editor(root)
    for act in (lambda: e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout", "fields": FIELDS}),
                lambda: e.archive("spot-bid-breakout"), lambda: e.delete("spot-bid-breakout"),
                lambda: e.unobserve("spot-bid-breakout")):
        with pytest.raises(editor.Refused, match="only its owner"):
            act()
    assert [v["version"] for v in store.versions(root, "spot-bid-breakout")] == [1]
    assert "spot-bid-breakout" in store.observed(root) and not store.archived(root, "spot-bid-breakout")


def test_a_legacy_identity_without_the_field_is_owned_by_rule(root):
    path = root / store.ROOT_NAME / "spot-bid-breakout" / "strategy.json"
    path.write_text(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if k != "owner"}))
    assert store.owner(root, "spot-bid-breakout") == store.USER                          # always a user's
    store.create(root, ident="mine", name="Mine", rules=starting.STARTING[0][2], now=NOW)
    assert store.owner(root, "mine") == store.USER


# -- duplicate -------------------------------------------------------------------------------------------------------

def test_duplicate_is_named_copy_owned_by_the_user_followed_active_and_the_next_one_copy_2(root):
    assert store.copy_name(root, "short-build-up-breakdown") == "Short build-up · Breakdown (copy)"
    one = _copy(root)
    assert store.name(root, one) == "Spot bid · Breakout (copy)" and store.owns(root, one)
    #: ONCE SAVED, ITS AUTHOR'S, FOLLOWED AND ACTIVE (decision 7, Vincent, 2026-11-21)
    assert one in store.following(root) and one in store.observed(root)
    assert store.copy_name(root, "spot-bid-breakout") == "Spot bid · Breakout (copy 2)"
    #: NOTHING WRITTEN BY OPENING THE COPY'S BUILDER
    before = sorted(p.name for p in (root / store.ROOT_NAME).iterdir())
    playbook.files(root)
    assert sorted(p.name for p in (root / store.ROOT_NAME).iterdir()) == before


# -- follow ----------------------------------------------------------------------------------------------------------

def test_following_starts_from_the_strategies_in_service_and_followed_marks_only_them(root):
    """The Playbook is Library's « Followed » (Strategies › Ideas mandate §4)."""
    assert store.following(root) == set(store.observed(root))
    store.unfollow(root, "volume-spike-breakout", now=NOW)
    html = library.page(root)
    assert re.findall(r'data-sid="([^"]+)" data-followed="1"', html) == ["short-build-up-breakdown", "spot-bid-breakout"]


def test_unfollow_keeps_the_strategy_in_service_its_ideas_in_markets_and_stops_its_notifications(root, monkeypatch):
    idea = {"id": "spot-bid-breakout-AVAX-1", "strategy": "spot-bid-breakout", "coin": "AVAX", "unit": "4h",
            "close_ms": 1_762_948_800_000, "judged_at_ms": 1_762_948_860_000, "direction": "long", "name": "Spot bid"}
    ideas.save(root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=1_762_948_900_000)
    store.unfollow(root, "spot-bid-breakout", now=NOW)
    assert "spot-bid-breakout" in store.observed(root)                      # still in service: its ideas are born
    on = {s["id"] for s in ideas.summaries(root)}                           # Markets' strategies (`trade_ideas`)
    assert "spot-bid-breakout" in on and [i["id"] for i in ideas.live(ideas.load(root), strategies=on)] == [idea["id"]]
    sent = []
    ideas.notify(root, now_ms=1_762_948_900_000, send=sent.append, url=None)
    assert sent == []                                                       # unfollowed: no notification
    store.follow(root, "spot-bid-breakout", now=NOW)
    ideas.notify(root, now_ms=1_762_948_900_000, send=sent.append, url=None)
    assert len(sent) == 1 and "AVAX" in sent[0]


# -- archive and delete ----------------------------------------------------------------------------------------------

def test_archive_takes_it_out_of_service_and_of_the_library_its_register_says_so(root):
    e = editor.Editor(root)
    ident = _copy(root)
    assert ident in store.observed(root)
    e.archive(ident)
    assert ident not in store.observed(root) and store.archived(root, ident)
    assert store.register(root)[-1]["event"] == "unobserve" and store.register(root)[-1]["via"] == "archive"
    page = library.page(root)
    lib, arch = page.split('class="slib" data-list="archived"')
    assert f'data-sid="{ident}"' not in lib and f'data-sid="{ident}"' in arch
    assert _acts(playbook.fiche(root, ident)) == ["Restore", "Delete"]
    assert "It stops producing ideas. Open positions and orders are not touched." in playbook.FICHE_JS
    with pytest.raises(store.StoreRefusal, match="restore it first"):
        store.follow(root, ident, now=NOW)


def test_delete_only_without_history_greyed_with_its_reason(root):
    ident = _unserved(root)
    idea = {"id": f"{ident}-AVAX-1", "strategy": ident, "coin": "AVAX", "close_ms": 1, "end": {"at_ms": 2}}
    ideas.save(root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=3)
    assert store.why_not_deleted(root, ident, library.history(root, ident)) == "1 idea"
    assert re.search(r'data-act="delete"[^>]* disabled title="1 idea"', playbook.fiche(root, ident))
    with pytest.raises(editor.Refused, match="cannot be deleted: 1 idea"):
        editor.Editor(root).delete(ident)
    #: ITS IDEA GONE FROM THE BOOK, IT STILL PRODUCED ONE (2026-11-21): Archive only
    ideas.save(root, {"ideas": {}, "judged": {}, "how": {}}, now_ms=3)
    with pytest.raises(editor.Refused, match="cannot be deleted: it has produced ideas"):
        editor.Editor(root).delete(ident)
    other = _unserved(root)
    assert editor.Editor(root).delete(other)["id"] == other
    assert other not in {s["id"] for s in store.strategies(root)} and other not in store.following(root)
    assert list((root / store.ROOT_NAME / ".deleted").iterdir())                      # moved aside, never erased


def test_no_action_on_a_strategy_reads_or_touches_an_order_or_a_position(root, monkeypatch):
    """Vincent (framing 61 §4): « aucun effet sur les positions ni les ordres ». Every act of the library, the page and
    the Builder, with the order path poisoned and every file outside the strategy store unchanged."""
    from openinterests.execution import execution
    from openinterests.execution import trader

    def poisoned(*_a, **_k):
        raise AssertionError("an order path was reached")
    for mod in (execution, trader):
        for k, v in list(vars(mod).items()):
            if callable(v) and not isinstance(v, type) and getattr(v, "__module__", "") == mod.__name__:
                monkeypatch.setattr(mod, k, poisoned)
    monkeypatch.setattr(execution.Executor, "__init__", poisoned)
    for rel, text in (("testnet/journal.jsonl", '{"order": 1}\n'), ("testnet/state.json", '{"open": true}'),
                      ("recommendations/manual/1.json", json.dumps({"instrument": "AVAX", "status": "open"}))):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)

    def outside():
        return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
                if p.is_file() and p.relative_to(root).parts[0] != store.ROOT_NAME
                and not p.is_relative_to(mine(root) / store.ROOT_NAME)}
    before = outside()
    e = editor.Editor(root)
    ident = _copy(root)
    e.follow(ident), e.unfollow("spot-bid-breakout"), e.follow("spot-bid-breakout")
    e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="4")})
    e.unobserve(ident), e.observe(ident)                                  # the page's Pause and Resume
    e.archive(ident), e.restore(ident)
    e.delete(_unserved(root))                # a copy never in service: Delete; the one served keeps Archive only
    assert outside() == before


# -- the library -----------------------------------------------------------------------------------------------------

def test_the_library_row_says_no_condition_nor_plan_and_offers_new_and_archived(root):
    """Vincent, 2026-11-18 (« juste le titre, la direction, le time frame, le bouton follow »): the row's conditions,
    trigger and plan are on the strategy's page only."""
    page = library.page(root)
    assert "Price ↓ · OI ↑ · 24h" not in page and "≤ 1% · 2 R · 6 candles" not in page
    assert 'href="watchlist/new/">+ New strategy' in page and 'data-lf="archived"' in page


# -- the screener ----------------------------------------------------------------------------------------------------

def test_the_picker_groups_every_measure_of_data_by_data_s_family_its_order_and_names(root):
    """The screener, the Builder's groups, the strategy's page and the library group alike: Data's families, in
    `readings.by_family`'s order, under `readings.family_name`'s names (lot 4 review: the Builder sorted Price last on
    its own) — whatever lot 2 makes of them."""
    from openinterests.market import readings
    from openinterests.ideas.strategies import document as doc
    got = picker.catalogue()
    #: EVERY MEASURE PROBED, each family met whatever list it sits in (lot 2 moves the funding to « Book & funding »)
    probe = [{"element": "m.data", "params": {"metric": m}} for ms in readings.MEASURES.values() for m in ms]
    assert [q["name"] for q in got] == [name for name, _ in readings.by_family(probe)]
    assert all(q["name"] == readings.family_name(q["id"]) for q in got)
    keys = [r["key"] for q in got for r in q["rows"]]
    assert sorted(k[2:] for k in keys if k[0] == "m") == sorted(doc.DATA_METRICS)    # every measure, once
    #: a reading that is one measure at one threshold is its measure's row (lot 4 review: one measure, one label)
    assert {k[2:] for k in keys if k[0] == "r"} == set(readings.NAMES) - set(picker.SAME_AS)
    assert {k[2:] for k in keys if k[0] == "l"} == set(readings.LEVELS)
    where = {r["key"]: q["id"] for q in got for r in q["rows"]}
    assert all(where[f"m:{m}"] == readings.family_of({"element": "m.data", "params": {"metric": m}})
               for m in doc.DATA_METRICS)
    assert where["r:Spot bid"] == readings.family_of({"element": "m.reading", "params": {"reading": "Spot bid"}}) and where[f"l:{readings.LEVELS[0]}"] == "price"
    rsi = next(r for q in got for r in q["rows"] if r["key"] == "m:rsi")
    assert (rsi["op"], rsi["value"]) == ("at_most", "30")
    #: THE BUILDER GROUPS ITS CONDITIONS THE SAME WAY, its families in the same order and words
    assert [(f["id"], f["name"]) for f in builder_simple.families()] == [(q["id"], q["name"]) for q in got]
    page = builder_simple.page(root, None, None)
    assert '"questions": ' in page and "famOf" in page and "D.qof[c.metric]" in builder_simple.SCRIPT
    assert 'key=lambda x: x["id"] == "price"' not in Path(builder_simple.__file__).read_text()


def test_markets_now_counts_the_markets_meeting_each_condition_on_fresh_facts_nothing_written(tmp_path, monkeypatch):
    from tests.test_ideas_judge import C, _preview_root
    at = C + 20 * 60_000
    _preview_root(tmp_path, monkeypatch, at)
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    got = picker.counts(tmp_path, [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"},
                                   {"reading": "Spot bid", "window": "24h"},
                                   {"metric": "rsi", "window": "24h", "op": "at_most", "value": "30"},
                                   {"metric": "nothing", "op": "above", "value": "0"}], now_ms=at)
    assert got["counts"] == [[2, 3], [2, 3], [0, 0], None] and got["markets"] == 3
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
    assert picker.counts(tmp_path, [{"reading": "Spot bid", "window": "24h"}], now_ms=at + 3 * 3_600_000)["counts"] \
        == [[0, 0]]                                                         # stale facts are no market « now »


# -- the Builder: one Cancel, one Save --------------------------------------------------------------------------------

def test_the_builder_has_one_cancel_and_one_save_and_never_the_service():
    page = builder_simple.page(None, "x", starting.STARTING[0][2], name="X", back="watchlist/x/")
    assert page.count('id="bcancel"') == 1 and page.count('id="bsave"') == 1 and "Editing" in page
    assert '"back": "watchlist/x/"' in page
    s = builder_simple.SCRIPT
    #: no observe / unobserve call in the Builder: the service is its page's Pause and Resume (decision 7)
    assert "/observe" not in s and "unobserve" not in s
    assert 'el("bcancel").onclick=function(){location.href="/"+D.back;}' in s
    assert 'n+(n===1?" unsaved change":" unsaved changes")' in s


@pytest.mark.render
@pytest.mark.journey
def test_library_to_page_to_builder_then_cancel_writes_nothing(root):
    """The journey (framing 61 §7, lot 4): the library, a strategy's page, Edit, a condition added from the screener and
    the direction changed — « 2 unsaved changes » —, Cancel: back on the page, nothing posted, the store unchanged."""
    import os
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    from openinterests.app import ui
    from openinterests.app import strategy_pages as pages
    ident = _copy(root)
    site = root / "site"
    for k, v in {**ui.assets(), **pages.render(root)}.items():
        (site / k).parent.mkdir(parents=True, exist_ok=True)
        (site / k).write_text(v)
    posted = []

    def snapshot():
        return {str(p.relative_to(root)): p.read_bytes() for p in sorted((root / store.ROOT_NAME).rglob("*")) if p.is_file()}
    before = snapshot()

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(site), **k)

        def log_message(self, *a):
            return

        def _json(self, body):
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path.startswith("/api/strategies"):
                return self._json(editor.Editor(root).catalogue())
            return super().do_GET()

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            posted.append(self.path)
            if self.path == "/api/strategies/counts":
                return self._json({"counts": [[1, 2] for _ in body.get("items") or []]})
            return self._json({"say": "refused in this test"})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(base + "/watchlist/library/")
            p.click(f'.slr[data-sid="{ident}"] .sln a')
            p.wait_for_url(re.compile(rf"/watchlist/{ident}/$"))
            p.click(f'.pbact a[href="watchlist/{ident}/simple/"]')
            p.wait_for_selector("#bcancel")
            p.click('[data-addto="context"]')
            assert p.locator("#blayer .pkg > span:first-child").all_text_contents() == [q["name"] for q in picker.catalogue()]
            p.wait_for_function("document.querySelector('[data-pk=\"m:rsi\"] .pcnt').textContent==='1 / 2'")
            p.click('[data-pk="m:rsi"] [data-pkadd]')
            p.click("#bsx")
            p.click('[data-dir="short"]')
            assert p.inner_text("#bchg") == "2 unsaved changes" and "RSI 14" in p.inner_text("#rsec-conditions")
            p.click("#bcancel")
            p.wait_for_url(re.compile(rf"/watchlist/{ident}/$"))
            b.close()
    finally:
        srv.shutdown()
    assert set(posted) == {"/api/strategies/counts"} and snapshot() == before


def test_delete_while_it_never_produced_an_idea_then_archive_only_its_reason_seen(root):
    """DELETE, SAID WITHOUT AMBIGUITY (review answered by Vincent's « Ok pour moi », 2026-11-21: « préciser sans
    ambiguïté le comportement de Delete ; ne pas introduire la règle des 30 jours telle qu'écrite »): its owner deletes a
    strategy that never produced an idea nor a trade — in service or not, since every new one is (decision 7). Its first
    idea is kept for good (`ideas.ever_produced`), beyond the book's 30 days: from then on Archive only, the reason written
    on the page, not in a title a phone never shows."""
    from openinterests.ideas import activations, trade_ideas as ideas
    ident = _unserved(root)
    _ledger_begun(root)                                          # the ledger begun: nothing served before it
    path = root / activations.PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"strategy": ident, "event": "observe", "version": 1, "at": NOW}) + "\n")
    assert store.why_not_deleted(root, ident, library.history(root, ident)) is None
    #: AN IDEA BORN, ENDED, THEN FORGOTTEN BY THE BOOK 30 DAYS LATER: the strategy still produced it
    t = 1_794_000_000_000
    idea = {"id": f"{ident}-BTC-{t}", "strategy": ident, "coin": "BTC", "end": {"reason": "expired", "at_ms": t}}
    ideas.save(root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=t)
    ideas.save(root, ideas.load(root), now_ms=t + ideas.KEEP_ENDED_MS + 1)
    assert ideas.load(root)["ideas"] == {} and ident in ideas.ever_produced(root)
    assert store.why_not_deleted(root, ident, library.history(root, ident)) == "it has produced ideas"
    page = playbook.fiche(root, ident)
    assert re.search(r'data-act="delete"[^>]* disabled', page)
    assert '<div class="pbwhy">Delete · it has produced ideas</div>' in page
    with pytest.raises(editor.Refused, match="cannot be deleted: it has produced ideas"):
        editor.Editor(root).delete(ident)


def test_a_new_strategy_in_service_is_deleted_out_of_service_moved_aside(root):
    """A STRATEGY SAVED BY MISTAKE: in service from its Save (decision 7), no idea yet — Delete takes it out of service
    and moves it aside, never erased; no order nor position read."""
    from openinterests.ideas import activations, trade_ideas as ideas
    ident = _unserved(root)
    _ledger_begun(root)                                          # the ledger begun: nothing served before it
    path = root / activations.PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"strategy": ident, "event": "observe", "version": 1, "at": NOW}) + "\n")
    assert ident in store.observed(root)
    editor.Editor(root).delete(ident)
    assert ident not in store.observed(root)
    assert any(x.name.startswith(ident + ".") for x in (root / store.ROOT_NAME / ".deleted").iterdir())


def test_the_picker_says_not_available_never_not_read():
    """THE THREE STATES (framing 61, Data): a measure not read says « Not available »."""
    src = Path(builder_simple.__file__).read_text()
    assert '"Not available"' in src and '"Not read"' not in src


def test_a_former_strategy_says_former_strategy_and_no_state(tmp_path):
    """A FORMER STRATEGY'S ROW SAYS « Former strategy » — never « Paused » over a strategy in service (found on the
    integration of the Strategies › Ideas lots), and no service state (Vincent, 2026-11-18: no service note on a
    strategy's row)."""
    from tests.test_strategies_list_sections import scene
    scene(tmp_path)
    said = dict(re.findall(r'<div class="slr old" data-sid="([^"]+)".*?<small>(.*?)</small>', library.former(tmp_path)))
    on = store.running(tmp_path)
    assert {"ttttt", "edited-live", "momentum-breakout-swing"} <= set(on) and "resting" in said
    assert said and set(said.values()) == {"Former strategy"}, said


# -- decision 7 (Vincent, 2026-11-21: « Oui ; une modification ne réactive pas une stratégie en pause ») -----------------

def _new(root, name="Mine seven") -> str:
    """A strategy its author makes in the Builder and saves — the page's body, no service asked."""
    return editor.Editor(root).simple("mine-seven", {"name": name, "fields": FIELDS, "new": True})["id"]


def _state(html: str) -> list:
    """The page's sub line, its words."""
    sub = html.split('<div class="pbsub">', 1)[1].split("</div>", 1)[0]
    return [w.strip() for w in re.sub(r"<[^>]+>", " ", sub).split("·")]


def test_a_strategy_its_author_saves_is_followed_by_its_author_and_active(root):
    ident = _new(root)
    assert ident in store.following(root) and ident in store.observed(root)
    assert store.observed(root)[ident] == 1


def test_a_duplicate_saved_is_its_author_s_followed_and_active_too(root):
    one = _copy(root)
    assert store.owns(root, one) and one in store.following(root) and one in store.observed(root)


def test_its_page_says_its_state_and_its_owner_pauses_it(root):
    ident = _new(root)
    page = playbook.fiche(root, ident)
    assert "Active" in _state(page)
    assert re.search(rf'<button type="button" class="btn" data-act="pause" data-id="{ident}"[^>]*>Pause</button>', page)
    editor.Editor(root).unobserve(ident)                                    # « Pause »: out of service, its ideas stop
    assert ident not in store.observed(root) and ident in store.following(root)
    page = playbook.fiche(root, ident)
    assert "Paused" in _state(page) and "Active" not in _state(page)
    assert re.search(rf'<button type="button" class="btn" data-act="resume" data-id="{ident}"[^>]*>Resume</button>', page)
    #: THE PAGE'S GESTURES ARE THE EDITOR'S OWN VERBS: Pause unobserves, Resume observes — written at the press
    assert 'pause:"unobserve",resume:"observe"' in playbook.FICHE_JS


def test_another_s_strategy_says_its_state_without_pause(root):
    _other(root)
    page = playbook.fiche(root, "spot-bid-breakout")
    assert "Active" in _state(page) and 'data-act="pause"' not in page and 'data-act="resume"' not in page


def test_an_edit_of_a_paused_strategy_saved_keeps_it_paused(root):
    e = editor.Editor(root)
    ident = _new(root)
    e.unobserve(ident)
    #: WHATEVER A PAGE SENDS — a former Builder's « active » included: an edit never switches the service on
    for k, body in enumerate(({}, {"active": True}, {"active": True, "base_active": True})):
        got = e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles=str(4 + k)), **body})
        assert ident not in store.observed(root), body
    assert got["version"] == 4 and "Paused" in _state(playbook.fiche(root, ident))


def test_an_edit_of_an_active_strategy_saved_serves_its_new_version(root):
    e = editor.Editor(root)
    ident = _new(root)
    e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="4")})
    assert store.observed(root)[ident] == 2
    #: AND NEVER PAUSES IT EITHER: the service is the page's Pause and Resume alone
    e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="5"), "active": False})
    assert store.observed(root)[ident] == 3


def test_the_builder_carries_no_service_switch():
    s = builder_simple.SCRIPT
    assert 'id="bact"' not in s and "ACTIVE" not in s and "active:" not in s


def test_an_unread_history_refuses_delete_and_is_never_replaced(root):
    """Codex on 769b6f5b: `produced.json` there but unreadable is an unknown history — Delete refused, and the next
    write of the book never replaces it by the book's strategies alone."""
    from openinterests.ideas import trade_ideas as ideas
    ident = _unserved(root)
    f = root / ideas.DIR / ideas.PRODUCED
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("{not json")
    assert ideas.ever_produced(root) is None
    assert store.why_not_deleted(root, ident, library.history(root, ident)) == "its history is not read"
    with pytest.raises(editor.Refused, match="its history is not read"):
        editor.Editor(root).delete(ident)
    idea = {"id": "x-BTC-1", "strategy": "x", "coin": "BTC", "close_ms": 1}
    ideas.save(root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=3)
    assert f.read_text() == "{not json"


def test_a_strategy_deleted_during_the_pass_publishes_no_idea(root, monkeypatch):
    """Codex on 769b6f5b: the judge holds its strategies from the pass's start; one deleted (or paused) before its first
    idea is born publishes none — read again at the birth."""
    from openinterests.ideas import trade_ideas as ideas
    ident = _unserved(root)
    born = {"id": f"{ident}-BTC-1", "strategy": ident, "coin": "BTC", "close_ms": 1}

    def update(book, docs, r, row, *, sz, now_ms, index=None):
        book["ideas"][born["id"]] = dict(born)
        if index is not None:
            index.setdefault("BTC", []).append(born["id"])
        return {"born": [born["id"]], "ended": [], "why": {}}
    monkeypatch.setattr(ideas, "update", update)
    monkeypatch.setattr(ideas, "recover", lambda _r: {"ideas": {}, "judged": {}, "how": {}})
    from openinterests.ideas import activations
    _ledger_begun(root)
    path = root / activations.PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"strategy": ident, "event": "observe", "version": 1, "at": NOW}) + "\n")
    j = ideas.Judge(root, [], sizes={}, now_ms=1, rows=types.SimpleNamespace(row=lambda *a: {}))
    editor.Editor(root).delete(ident)                            # deleted since the pass began
    assert ident not in store.observed(root)
    j("BTC", types.SimpleNamespace(coin="BTC"), {}, 2)
    j.flush()
    assert j.born == [] and ideas.load(root)["ideas"] == {} and ident not in (ideas.ever_produced(root) or ())


def test_an_installation_without_the_ledger_keeps_archive_for_every_strategy_once_in_service(root):
    """Codex on 69e81ccd: before the ledger, a strategy once in service may have produced ideas since forgotten — its
    first write counts it as having produced, the former rule kept for it; one created afterwards is judged by its ideas."""
    from openinterests.ideas import activations, trade_ideas as ideas
    old, new = _unserved(root), _unserved(root)
    path = root / activations.PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"strategy": old, "event": "observe", "version": 1, "at": NOW}) + "\n")
        f.write(json.dumps({"strategy": old, "event": "unobserve", "version": 1, "at": NOW}) + "\n")
    assert not (root / ideas.DIR / ideas.PRODUCED).exists()
    assert store.why_not_deleted(root, old, library.history(root, old)) == "it has produced ideas"
    assert store.why_not_deleted(root, new, library.history(root, new)) is None
    ideas.begin_ledger(root)                                     # the facts pass's first, after the upgrade
    assert old in ideas.ever_produced(root) and new not in ideas.ever_produced(root)
    with path.open("a") as f:
        f.write(json.dumps({"strategy": new, "event": "observe", "version": 1, "at": NOW}) + "\n")
    assert store.why_not_deleted(root, new, library.history(root, new)) is None
    assert store.why_not_deleted(root, old, library.history(root, old)) == "it has produced ideas"


def test_an_observation_not_read_begins_no_ledger_and_delete_waits(root):
    """Codex on a1628ae9: the migration reads the observations strictly — a line not read is an incomplete history:
    no ledger begun from it, Delete refused until it is read."""
    from openinterests.ideas import trade_ideas as ideas
    ident = _unserved(root)
    p = store._observations_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('{"strategy": "x", "event": "observe"}\n{cut\n')
    assert ideas.ever_produced(root) is None
    ideas.begin_ledger(root)
    assert not (root / ideas.DIR / ideas.PRODUCED).exists()
    assert store.why_not_deleted(root, ident, library.history(root, ident)) == "its history is not read"
