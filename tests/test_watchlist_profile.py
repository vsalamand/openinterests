"""THE LIBRARY'S ROW, SIMPLIFIED, AND AN ADDRESS'S PUBLIC PROFILE (Vincent's comments on UX-B2, 2026-11-18).

« Les stratégies là présentées, c'est trop chargé. Il faut simplifier tout ça : juste le titre, la direction, le time
frame, le bouton follow » — a Library row says its name, its side, its unit, « by 0x12ab…9f3c » when another account's,
and Follow; nothing else. « Le buy … c'est qui est le owner, quitte à le mettre cliquable pour qu'on puisse aller voir son
portfolio et follow » — « by » leads to the address's public profile (UX-B1 mockup 13; mandate §1 bis point 2), read
only, for any account and a visitor: the address, its saved strategies not archived as Library rows, Follow on each
(« Connect to follow » for a visitor). Its bytes are everybody's: no value of the owner's account (no trades, no size,
no follow state); the reader's follows come with the reader's own part (plan A3). A well-formed address with nothing
saved is an empty profile; any other address answers as a strategy that never was.

And (Vincent, same day): « inactive, no ideas, c'est pas nécessaire. Pareil pour le evaluated … cette feature n'existe
pas » — no strategy screen says « Not evaluated » nor « Inactive · no ideas »."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path


from openinterests.account import files as af, profile
from tests.test_account_routes import A, B, GET, L1, SIMPLE, _call, editor_scene  # noqa: F401 — the fixture
from tests.test_asset_page import browser  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
C = "0x" + "c3" * 20                                          # an address that saved nothing


def _save(root, who, ident, *, archive=False, saved=True):
    from openinterests.ideas.strategies import starting, store
    with af.serving(who):
        store.create(root, ident=ident, name=ident.upper(), rules=starting.simple_rules(SIMPLE), now=L1)
        if saved:
            store.save(root, ident, now=L1)
        if archive:
            store.archive(root, ident, now=L1)


def _row(html, ident):
    got = re.search(r'<div class="slr" data-sid="' + ident + r'".*?</div>', html, re.S)
    assert got, ident
    return got.group(0)


def _text(fragment):
    return [t for t in (x.strip() for x in re.split(r"<[^>]+>", fragment)) if t]


def test_a_library_row_says_its_name_side_unit_author_and_follow_only(editor_scene):
    from openinterests.ideas.strategies import library
    root = editor_scene.base
    _save(root, B, "b-pub")
    _save(root, A, "a-cat")                                   # the operator's: the catalogue's
    with af.common():
        page = library.page(root)
    row = _row(page, "b-pub")
    short = profile.short_address(B.lower())
    assert _text(row) == ["B-PUB", "Short", "4H", "·", f"by {short}", "Follow"], _text(row)
    assert f'<a href="watchlist/by/{B.lower()}/">by {short}</a>' in row
    operator = _row(page, "a-cat")
    assert ">by " not in operator and len(_text(operator)) == 4                  # name, side, unit, Follow
    #: NOTHING ELSE: neither its conditions, trigger, plan, live ideas nor any state, nor their header
    for gone in ("Not evaluated", "Inactive", "Live ideas", "Conditions", "candles", "Stop ", 'class="slc"',
                 'class="slt"', 'class="slp"', 'class="sli"', 'class="slh"'):
        assert gone not in page, gone
    #: THE READER'S OWN NEVER SAYS « by » ITS OWN ADDRESS (UX-B2, #1402): the common page cannot know whose — « by »
    #: hidden until the reader's part says whose rows are its own, or the editor says a visitor (in a browser, below)
    assert ".slby{display:none}" in library.CSS and '.slr[data-by="1"] .slby{display:inline}' in library.CSS


def test_no_strategy_screen_says_an_evaluation_or_a_service_note(editor_scene):
    from openinterests.ideas.strategies import builder_simple, library
    from openinterests.app import playbook
    root = editor_scene.base
    _save(root, B, "b-pub")
    with af.common():
        lib = library.page(root)
    for who in (A, B, None):
        with af.serving(who):
            fiche = playbook.page_at(root, "watchlist/b-pub/")
        for html in (lib, fiche):
            assert "Not evaluated" not in html and "Inactive · no ideas" not in html and 'class="pbin"' not in html
    assert "no ideas until it is switched on" not in library.JS
    assert "Inactive: its rules produce no idea" not in builder_simple.SCRIPT
    assert not hasattr(library, "state_words") and not hasattr(library, "IDLE")
    src = "\n".join(p.read_text() for p in [*(ROOT / "src/openinterests/ideas/strategies").glob("*.py"),
                                            *(ROOT / "src/openinterests/app").glob("*.py")])
    assert "Not evaluated" not in src and "Inactive · no ideas" not in src
    #: ANOTHER'S PAGE: « by » leads to its author's profile too
    with af.serving(A):
        fiche = playbook.page_at(root, "watchlist/b-pub/")
    assert f'<a href="watchlist/by/{B.lower()}/">by {profile.short_address(B.lower())}</a>' in fiche


def test_the_public_profile_lists_an_address_s_saved_strategies_and_nothing_of_its_account(editor_scene):
    from openinterests.ideas.strategies import editor as ed
    from openinterests.app import playbook
    root = editor_scene.base
    _save(root, B, "b-pub")
    _save(root, B, "b-two")
    _save(root, B, "b-arch", archive=True)
    _save(root, B, "b-draft", saved=False)
    _save(root, A, "a-pub")
    e = ed.Editor(root)
    with af.serving(B):
        e.follow("b-pub")                                     # B's own follow: never in its profile's bytes
    pages = {}
    for who in (A, B, C, None):
        with af.serving(who):
            pages[who] = playbook.page_at(root, f"watchlist/by/{B.lower()}/")
    #: EVERYBODY'S BYTES: the owner, another account, a visitor read the same page
    assert len(set(pages.values())) == 1, "the profile differs by reader"
    html = pages[None]
    assert [m for m in re.findall(r'<div class="slr" data-sid="([^"]+)"', html)] == ["b-pub", "b-two"]
    assert profile.short_address(B.lower()) in html and f'data-copy="{B.lower()}"' in html
    assert ">Published strategies<" in html
    for row in (_row(html, "b-pub"), _row(html, "b-two")):
        assert 'data-followed="0"' in row and 'data-mine="0"' in row and ">Follow<" in row
        assert ">by " not in row                                             # the page names its author once
    seen = re.sub(r"<script>.*?</script>", "", html, flags=re.S)
    for none in ("✓ Following", "trades", "Profile · $", "Your risk settings", "b-arch", "b-draft", "a-pub", "a-only"):
        assert none not in seen, none
    #: ITS ADDRESS AS TYPED: any case, the same page
    with af.serving(None):
        assert playbook.page_at(root, f"/watchlist/by/{B.upper().replace('0X', '0x')}/index.html") == html


def test_an_address_with_nothing_saved_is_an_empty_profile_and_any_other_answers_as_none(editor_scene):
    from openinterests.app import playbook
    root = editor_scene.base
    _save(root, C, "c-arch", archive=True)
    _save(root, C, "c-draft", saved=False)
    with af.serving(None):
        empty = playbook.page_at(root, f"watchlist/by/{C}/")
        never = playbook.page_at(root, "watchlist/by/0x" + "d4" * 20 + "/")
        assert empty is not None and 'class="slr"' not in empty and ">No strategy<" in empty
        #: AN ADDRESS THAT SAVED SOMETHING ONCE AND ONE THAT NEVER WAS ANSWER ALIKE, BUT FOR THE ADDRESS ITSELF
        assert empty.replace(C, "x").replace(profile.short_address(C), "y") == \
            never.replace("0x" + "d4" * 20, "x").replace(profile.short_address("0x" + "d4" * 20), "y")
        none = playbook.missing(root, "watchlist/never-was/")
        for bad in ("watchlist/by/", "watchlist/by/0x123/", f"watchlist/by/{C}0/", "watchlist/by/c3c3/",
                    f"watchlist/by/{C}/simple/", "watchlist/by/0x" + "g1" * 20 + "/"):
            assert playbook.page_at(root, bad) is None, bad
            assert playbook.missing(root, bad) == none, bad


def test_the_profile_is_served_to_a_visitor_and_to_any_account_through_the_editor(editor_scene):
    s = editor_scene
    _save(s.base, B, "b-pub")
    url = f"/api/strategies/page?path=watchlist/by/{B.lower()}/"
    got = {who: _call(s.port, GET, url, cookie=s.cookies.get(who), full=True) for who in ("A", "B", None)}
    assert {g[0] for g in got.values()} == {200} and len({g[1] for g in got.values()}) == 1
    assert "b-pub" in got[None][1] and got[None][2].getheader("Cache-Control") == "no-cache"
    assert not [m for m in ("a-only-strategy", "a-only-word") if m in got["B"][1]]
    bad = _call(s.port, GET, "/api/strategies/page?path=watchlist/by/0x123/")
    assert bad[:2] == _call(s.port, GET, "/api/strategies/page?path=watchlist/never-was/")


def test_the_dashboard_relays_a_profile_s_address_to_the_editor():
    spec = importlib.util.spec_from_file_location("srv", ROOT / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    for path in (f"/watchlist/by/{B}/", f"/watchlist/by/{B.lower()}/index.html", "/watchlist/by/0x123/"):
        assert srv._STRATEGY_PAGE.match(path), path
    for path in (f"/watchlist/by/{B}/x/", f"/watchlist/by/{B}/../library/"):
        assert not srv._STRATEGY_PAGE.match(path), path


# -- in a real browser ---------------------------------------------------------------------------------------------------
