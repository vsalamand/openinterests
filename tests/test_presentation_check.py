"""THE LIST BEFORE PRESENTING TO VINCENT, APPLIED BY THE TOOL (Vincent, 2026-11-15: « je veux surtout que cette règle soit
complètement intégrée et durable […] ça vaut pour toutes les règles d'améliorations de la livraison et de la qualité »):
- the list lives once, in the skill `qualite`, between its markers (the delivery page retired on 2026-11-27);
- a page asking Vincent a decision is refused at publication without its box, each line filled; other pages pass."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import presentation_check as pc  # noqa: E402

KEYS = ["besoin", "preuves", "limites"]


#: TWO REFERENCES OUTSIDE THE PRODUCT, BY THEIR LINKS (Vincent, 2026-12-17)
CITED = ' <a href="https://www.tradervue.com/help">Tradervue</a>, <a href="https://edgewonk.com/features">Edgewonk</a>'


def _box(keys, text="un fait"):
    return '<div id="oi-checklist">' + "".join(
        f'<p data-check="{k}">{text}{CITED if k == "preuves" and text.strip() else ""}</p>' for k in keys) + "</div>"


def _hook(tmp_path, html, **extra):
    page = tmp_path / "page.html"
    page.write_text(html)
    ev = {"tool_name": "Artifact", "tool_input": {"file_path": str(page), **extra}}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "presentation_check.py"), "hook"],
                          input=json.dumps(ev), capture_output=True, text=True)


def test_the_list_lives_once_in_the_quality_skill_with_its_three_keys():
    got = pc.checklist(ROOT)
    assert [k for k, _ in got] == KEYS and all(len(t) > 40 for _, t in got)
    homes = [p for p in [ROOT / "CLAUDE.md", *(ROOT / ".claude").rglob("*.md")]
             if "<!-- checklist -->" in p.read_text(encoding="utf-8")]
    assert homes == [ROOT / ".claude" / "skills" / "qualite" / "SKILL.md"]


def test_a_decision_page_without_its_box_is_refused_and_given_the_list(tmp_path):
    r = _hook(tmp_path, "<h2>Ce qui attend ta décision</h2><p>Je recommande…</p>")
    assert r.returncode == 2 and "besoin" in r.stderr and "Ce que vaut une preuve" in r.stderr


@pytest.mark.parametrize("missing", ["preuves", "limites"])
def test_a_box_missing_a_line_or_leaving_it_empty_is_refused(tmp_path, missing):
    keys = [k for k in KEYS if k != missing]
    assert _hook(tmp_path, "<p>À ratifier</p>" + _box(keys)).returncode == 2
    #: THE OTHER LINES FULL, THEIR SOURCES KEPT (review of #1736: the sources removed everywhere made any line fail)
    full = {k: "un fait" + (CITED if k == "preuves" else "") for k in KEYS}
    empty = '<div id="oi-checklist">' + "".join(
        f'<p data-check="{k}">{" " if k == missing else full[k]}</p>' for k in KEYS) + "</div>"
    r = _hook(tmp_path, "<p>À ratifier</p>" + empty)
    assert r.returncode == 2 and "lacks: " + missing + "." in r.stderr


def test_a_full_box_passes_and_a_page_asking_nothing_passes(tmp_path):
    assert _hook(tmp_path, "<p>Ce qui attend ta décision</p>" + _box(KEYS)).returncode == 0
    assert _hook(tmp_path, "<h1>Un tableau de bord</h1><p>Les chiffres du jour.</p>").returncode == 0


def test_the_edits_sent_with_a_publish_are_judged_too(tmp_path):
    html = "<p>Rien à décider</p>"
    r = _hook(tmp_path, html, edits=[{"old_str": "Rien à décider", "new_str": "Ce qui attend ta décision"}])
    assert r.returncode == 2


def test_a_hook_that_cannot_read_its_input_never_blocks():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "presentation_check.py"), "hook"], input="not json",
                       capture_output=True, text=True)
    assert r.returncode == 0


def test_the_hooks_are_declared_for_the_session_and_before_each_page():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    assert any("session_rules.py" in h["command"] for e in hooks["SessionStart"] for h in e["hooks"])
    pre = [e for e in hooks["PreToolUse"] if e.get("matcher") == "Artifact"]
    assert pre and "presentation_check.py\" hook" in pre[0]["hooks"][0]["command"]


@pytest.mark.parametrize("ask", ["Vincent, peux-tu valider cette option ?", "Je te laisse trancher entre A et B.",
                                 "Décide du seuil", "Approuves-tu ce choix ?", "Quelle option choisis-tu ?"])
def test_any_explicit_request_to_decide_needs_its_box(tmp_path, ask):
    """Codex's review of the list's PR: « peux-tu valider » passed without a box."""
    assert _hook(tmp_path, f"<p>{ask}</p>").returncode == 2


def test_the_lines_count_only_inside_the_box(tmp_path):
    """Codex's review: an empty box, its lines elsewhere on the page, passed."""
    lines = "".join(f'<p data-check="{k}">un fait{CITED if k == "preuves" else ""}</p>' for k in KEYS)
    assert _hook(tmp_path, '<p>À ratifier</p><div id="oi-checklist"></div>' + lines).returncode == 2
    nested = '<p>À ratifier</p><section id="oi-checklist"><div>' + lines + "</div></section>"
    assert _hook(tmp_path, nested).returncode == 0


#: THE TESTERS' LINE OF A PAGE OF SCREENS, EACH AT 5/5 (Vincent, 2026-12-17)
TESTED = ('<ul data-check="testeurs"><li>Karim, trader swing : 5/5</li><li>Léa, scalpeuse 5/5</li>'
          "<li>critique de design (frontend-design) 5/5</li></ul>")


def _screens(testers=TESTED, keys=KEYS):
    return '<p>Tu valides ces maquettes ?</p><img src="a.png" alt="">' + _box(keys).replace(
        "</div>", testers + "</div>")


def test_a_page_of_screens_passes_on_its_three_lines_and_its_testers(tmp_path):
    """The lighter circuit (Vincent, 2026-12-15): three keys, and no check of a « revue » line on a page of screens;
    the testers' line since 2026-12-17."""
    shots = '<p>Tu valides ces écrans ?</p><img src="a.png" alt=""><a href="O2/validation.html">lot</a>'
    assert _hook(tmp_path, shots + _box(KEYS).replace("</div>", TESTED + "</div>")).returncode == 0
    assert _hook(tmp_path, shots).returncode == 2


def test_a_page_of_screens_without_its_testers_at_5_is_refused(tmp_path):
    """Vincent, 2026-12-17: « est-ce que les trader persona ont fait des reviews pour noter 5 sur 5 ? Ça doit être
    automatique, ça aussi » — two trader personas and a design critic, each named with 5/5."""
    r = _hook(tmp_path, _screens(testers=""))
    assert r.returncode == 2 and "testeurs (two trader personas and a design critic" in r.stderr
    r = _hook(tmp_path, _screens(TESTED.replace("Léa, scalpeuse 5/5", "Léa, scalpeuse 4/5")))
    assert r.returncode == 2 and "Léa, scalpeuse at 4/5, below 5/5" in r.stderr
    r = _hook(tmp_path, _screens(TESTED.replace("<li>Léa, scalpeuse 5/5</li>", "")))
    assert r.returncode == 2 and "two trader personas at 5/5 (found 1)" in r.stderr
    r = _hook(tmp_path, _screens(TESTED.replace("critique de design (frontend-design) 5/5", "")))
    assert r.returncode == 2 and "a design critic at 5/5" in r.stderr
    r = _hook(tmp_path, _screens(TESTED.replace("Karim, trader swing : 5/5", "5/5")))
    assert r.returncode == 2 and "a score without its name" in r.stderr
    #: AN ITERATION WRITTEN DOWN COUNTS BY ITS LAST SCORE (review of #1749)
    assert _hook(tmp_path, _screens(TESTED.replace("trader swing : 5/5", "trader swing : 3/5 → 5/5"))).returncode == 0
    r = _hook(tmp_path, _screens(TESTED.replace("trader swing : 5/5", "trader swing : 5/5 → 4/5")))
    assert r.returncode == 2 and "Karim, trader swing at 4/5" in r.stderr
    assert _hook(tmp_path, _screens(TESTED.replace("5/5", "4.5/5", 1))).returncode == 2
    written = '<p data-check="testeurs">Karim 5/5, Léa 5/5, critique design 5,0/5</p>'
    assert _hook(tmp_path, _screens(written)).returncode == 0


def test_a_reader_below_5_passes_only_when_the_three_share_no_blocking_point(tmp_path):
    """Vincent, 2026-12-17 (« oui j'accepte »): the 5/5 is measured on the blocking points the three readers share; a
    wish of one reader goes to the product manager. A score below 5 passes only when the line says the three share none,
    and the two traders and the critic are still each named with a score."""
    common = '<p data-check="testeurs">Karim 3/5, Marc 4/5, critique de design 5/5 ; blocages communs aux trois : aucun</p>'
    assert _hook(tmp_path, _screens(common)).returncode == 0
    r = _hook(tmp_path, _screens(common.replace(" ; blocages communs aux trois : aucun", "")))
    assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr
    r = _hook(tmp_path, _screens(common.replace("aucun", "le mot « wall »")))
    assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr
    r = _hook(tmp_path, _screens(common.replace("Marc 4/5, ", "")))
    assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr
    r = _hook(tmp_path, _screens(common.replace("critique de design 5/5 ; ", "")))
    assert r.returncode == 2 and "a design critic" in r.stderr
    #: ADVERSARIAL REVIEW OF #1751: A BLOCKING POINT STILL NAMED, A SCOPED MENTION, A MENTION COUNTED AS A READER
    for said in ("aucun nouveau, reste le mot wall", "aucun sauf le mot wall",
                 "aucun, soit 5/5 sur les blocages", "aucun ; sur la page d'actif, blocages communs : le stop"):
        r = _hook(tmp_path, _screens(common.replace("aucun", said)))
        assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr, said
    scoped = common.replace("blocages communs aux trois : aucun", "blocages communs aux trois sur la Home : aucun")
    assert _hook(tmp_path, _screens(scoped)).returncode == 2
    for before in ("nouveaux ", "sur la Home, ", "hors le mot wall, ", "page d'actif : le stop illisible ; sur la Home, "):
        r = _hook(tmp_path, _screens(common.replace("blocages communs", before + "blocages communs")))
        assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr, before
    for scoped in ("; page d'actif : le stop illisible pour les trois ; Home 5/5, ", "; Home 5/5, "):
        r = _hook(tmp_path, _screens(common.replace(" ; ", " " + scoped, 1).replace(" ; blocages", ", blocages")))
        assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr, scoped
    for written in ("Sur la Home, Karim 3/5, Marc 4/5, critique de design 5/5 ; blocages communs aux trois : aucun",
                    "Karim 3/5 (Home), Marc 4/5, critique de design 5/5 ; blocages communs aux trois : aucun",
                    "page d'actif, stop illisible, Home, Karim 3/5, Marc 4/5, critique de design 5/5 ; "
                    "blocages communs aux trois : aucun",
                    "Sur la Home Karim 3/5, Marc 4/5, critique de design 5/5 ; blocages communs aux trois : aucun"):
        r = _hook(tmp_path, _screens(f'<p data-check="testeurs">{written}</p>'))
        assert r.returncode == 2 and "below 5/5" in r.stderr, written
    one_trader = common.replace("Marc 4/5, ", "")
    r = _hook(tmp_path, _screens(one_trader))
    assert r.returncode == 2 and "Karim at 3/5, below 5/5" in r.stderr


def test_a_decision_without_screens_needs_no_testers(tmp_path):
    assert _hook(tmp_path, "<p>Tu valides ce circuit ?</p>" + _box(KEYS)).returncode == 0


def _lines(r):
    return [ln for ln in r.stderr.splitlines() if ln.startswith("- ")]


def test_the_mechanical_feedback_is_found_with_its_file_and_line(tmp_path):
    """Vincent, 2026-12-17: « à chaque fois, c'est les mêmes retours que je fais […] changer les règles pour que ce soit
    automatique »: « · » separators, em dashes, emoji, « unchanged » on the page and in its captures' alt text."""
    page = _screens() + "\n<p>Entry 3.2 · Stop 3.1</p>\n<p>Ticket unchanged</p>\n<img alt=\"Home 🔥\" src=\"b.png\">"
    r = _hook(tmp_path, page)
    assert r.returncode == 2 and "Vincent's recurring feedback" in r.stderr
    found = _lines(r)
    assert any(ln.startswith("- page.html:2: « · » as a separator") for ln in found), found
    assert any(ln.startswith("- page.html:3: « unchanged »") for ln in found), found
    assert any(ln.startswith("- page.html:4: emoji") for ln in found), found
    assert _hook(tmp_path, _screens() + "<p>Stop &mdash; 3.1</p>").returncode == 2


def test_the_sibling_mock_ups_are_read_too(tmp_path):
    """The mock-ups published with the page (its `files`) and those it links, each named with its line."""
    (tmp_path / "v1.html").write_text("<html>\n<body>\n<p>Gain — 2R</p>\n</body></html>")
    r = _hook(tmp_path, _screens() + '<a href="v1.html">v1</a>')
    assert r.returncode == 2 and "- v1.html:3: em dash" in r.stderr
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "m.html").write_text("<p>won</p>\n<p>⭐ top</p>")
    r = _hook(tmp_path, _screens(), files={"m.html": str(tmp_path / "sub" / "m.html")})
    assert r.returncode == 2 and "- m.html:2: emoji" in r.stderr
    clean = tmp_path / "sub" / "ok.html"
    clean.write_text("<p>Entry 3.2</p>")
    assert _hook(tmp_path, _screens(), files={"ok.html": {"from": str(clean)}}).returncode == 0


def test_what_the_user_never_reads_is_not_linted(tmp_path):
    """Styles, scripts and comments are no text; the product's ⚠ is a symbol, no emoji; emoji stay where Vincent kept
    them (Telegram, the spotting Home's event, 2026-12-16), marked `data-emoji-kept`."""
    hidden = ("<style>.a{color:red} /* · */</style><script>// —</script><!-- unchanged -->"
              "<p>⚠ Stop</p><div data-emoji-kept><p>🟢 Long BTC</p></div>")
    assert _hook(tmp_path, _screens() + hidden).returncode == 0
    assert _hook(tmp_path, _screens() + "<p>⚠️ Stop</p>").returncode == 2


def test_a_separator_drawn_by_a_style_is_seen(tmp_path):
    """Review of #1749: the served `.na::before{content:"· "}` shows a « · » no text holds."""
    r = _hook(tmp_path, _screens() + '\n<style>\n.na::before{content:"· "}</style><span class="na">Funding</span>')
    assert r.returncode == 2 and "- page.html:3: « · » as a separator" in r.stderr


def test_an_unclosed_tag_never_keeps_the_emoji_exemption_open(tmp_path):
    """Review of #1749: an unclosed <p> inside the kept element left every later emoji exempt."""
    page = _screens() + "<div data-emoji-kept><p>🟢 Long BTC<p>🔴 Short ETH</div><p>🔥 Hot</p>"
    r = _hook(tmp_path, page)
    assert r.returncode == 2 and "🔥" in r.stderr and "🟢" not in r.stderr


def test_a_page_of_screens_said_by_its_words_or_a_markdown_image(tmp_path):
    """Review of #1749: « Tu valides ces écrans ? » with a linked mock-up escaped every new check."""
    (tmp_path / "v1.html").write_text("<p>Gain — 2R</p>")
    r = _hook(tmp_path, "<p>Tu valides ces écrans ?</p>" + _box(KEYS) + '<a href="v1.html">v1</a>')
    assert r.returncode == 2 and "testeurs (two trader" in r.stderr and "- v1.html:1: em dash" in r.stderr
    r = _hook(tmp_path, "Tu valides ce lot ?\n\n![home](home.png)\n" + _box(KEYS))
    assert r.returncode == 2 and "testeurs (two trader" in r.stderr
    commented = "<p>Tu valides ce circuit ?</p><!-- <img src=a.png> -->" + _box(KEYS)
    assert _hook(tmp_path, commented).returncode == 0


def test_a_mock_up_that_cannot_be_read_leaves_the_page_s_checks_on(tmp_path):
    """Review of #1749: an error reading a sibling let the page go out unchecked."""
    locked = tmp_path / "locked"
    locked.mkdir()
    (locked / "m.html").write_text("<p>x</p>")
    locked.chmod(0)
    try:
        r = _hook(tmp_path, "<p>Tu valides ces maquettes ?</p>", files={"m.html": str(locked / "m.html")})
    finally:
        locked.chmod(0o755)
    assert r.returncode == 2 and "besoin" in r.stderr


def test_a_page_asking_nothing_is_never_linted(tmp_path):
    assert _hook(tmp_path, "<h1>Tableau</h1><img src=a.png alt='x'><p>Entry · Stop — unchanged 🔥</p>").returncode == 0




def test_a_decision_rests_on_two_outside_references_by_their_links(tmp_path):
    """Vincent, 2026-12-17: « vérifier les standards, comparer avec les apps les meilleures du marché […] inscrit, ancré
    et automatique » — a `preuves` line without two references outside the product, on two sites, is refused."""
    ask = "<p>Tu valides ces libellés ?</p>"
    bare = _box(KEYS).replace(CITED, "")
    r = _hook(tmp_path, ask + bare)
    assert r.returncode == 2 and "reference sources" in r.stderr
    one_site = _box(KEYS).replace("https://edgewonk.com/features", "https://www.tradervue.com/features")
    assert _hook(tmp_path, ask + one_site).returncode == 2
    own = _box(KEYS).replace("https://edgewonk.com/features", "https://claude.ai/artifact/x")
    assert _hook(tmp_path, ask + own).returncode == 2
    written = bare.replace('data-check="preuves">un fait',
                           'data-check="preuves">un fait https://tradezella.com/x https://www.tradingview.com/y')
    assert _hook(tmp_path, ask + written).returncode == 0
    elsewhere = ask + bare + CITED
    assert _hook(tmp_path, elsewhere).returncode == 2


def test_the_product_s_own_sites_and_one_site_twice_are_no_two_references(tmp_path):
    """Review of #1736: app. and testnet. of the product counted as two sites; « tradingview.com. » and
    help.tradervue.com counted apart from their site."""
    ask = '<p>Tu valides ?</p><div id="oi-checklist"><p data-check="besoin">un fait</p>'
    end = '<p data-check="limites">un fait</p></div>'

    def page(preuves):
        return ask + f'<p data-check="preuves">un fait {preuves}</p>' + end
    own = "https://app.openinterests.trade/x https://testnet.openinterests.trade/y"
    assert _hook(tmp_path, page(own)).returncode == 2
    twice = '<a href="https://www.tradingview.com">https://www.tradingview.com</a>. https://help.tradingview.com/z'
    assert _hook(tmp_path, page(twice)).returncode == 2
    sub = "https://www.tradervue.com/x, https://help.tradervue.com/y"
    assert _hook(tmp_path, page(sub)).returncode == 2
    local = "http://127.0.0.1:8000/asset/BTC http://10.0.0.5/x http://[::1]:8000/ http://mnew/ https://www.tradingview.com/x"
    assert _hook(tmp_path, page(local)).returncode == 2
    assert _hook(tmp_path, page("https://help.tradervue.com/y, https://www.tradingview.com/x.")).returncode == 0
