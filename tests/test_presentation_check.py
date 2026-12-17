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


def test_a_page_of_screens_passes_on_its_three_lines(tmp_path):
    """The lighter circuit (Vincent, 2026-12-15): three keys, and no check of a « revue » line on a page of screens."""
    shots = '<p>Tu valides ces écrans ?</p><img src="a.png" alt=""><a href="O2/validation.html">lot</a>'
    assert _hook(tmp_path, shots + _box(KEYS)).returncode == 0
    assert _hook(tmp_path, shots).returncode == 2




def test_a_decision_rests_on_two_outside_references_by_their_links(tmp_path):
    """Vincent, 2026-12-17: « vérifier les standards, comparer avec les apps les meilleures du marché […] inscrit, ancré
    et automatique » — a `preuves` line without two references outside the product, on two sites, is refused."""
    ask = "<p>Tu valides ces écrans ?</p>"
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
