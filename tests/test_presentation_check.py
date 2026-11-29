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

KEYS = ["besoin", "sources", "recommandation", "ecrans", "servi", "preuves", "revue", "mots", "limites"]


def _box(keys, text="un fait"):
    return '<div id="oi-checklist">' + "".join(f'<p data-check="{k}">{text}</p>' for k in keys) + "</div>"


def _hook(tmp_path, html, **extra):
    page = tmp_path / "page.html"
    page.write_text(html)
    ev = {"tool_name": "Artifact", "tool_input": {"file_path": str(page), **extra}}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "presentation_check.py"), "hook"],
                          input=json.dumps(ev), capture_output=True, text=True)


def test_the_list_lives_once_in_the_quality_skill_with_its_nine_keys():
    got = pc.checklist(ROOT)
    assert [k for k, _ in got] == KEYS and all(len(t) > 40 for _, t in got)
    homes = [p for p in [ROOT / "CLAUDE.md", *(ROOT / ".claude").rglob("*.md")]
             if "<!-- checklist -->" in p.read_text(encoding="utf-8")]
    assert homes == [ROOT / ".claude" / "skills" / "qualite" / "SKILL.md"]


def test_a_decision_page_without_its_box_is_refused_and_given_the_list(tmp_path):
    r = _hook(tmp_path, "<h2>Ce qui attend ta décision</h2><p>Je recommande…</p>")
    assert r.returncode == 2 and "sources" in r.stderr and "Rechercher avant de proposer" in r.stderr


@pytest.mark.parametrize("missing", ["sources", "revue"])
def test_a_box_missing_a_line_or_leaving_it_empty_is_refused(tmp_path, missing):
    keys = [k for k in KEYS if k != missing]
    assert _hook(tmp_path, "<p>À ratifier</p>" + _box(keys)).returncode == 2
    empty = _box(KEYS).replace(f'data-check="{missing}">un fait', f'data-check="{missing}"> ')
    r = _hook(tmp_path, "<p>À ratifier</p>" + empty)
    assert r.returncode == 2 and missing in r.stderr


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
    lines = "".join(f'<p data-check="{k}">un fait</p>' for k in KEYS)
    assert _hook(tmp_path, '<p>À ratifier</p><div id="oi-checklist"></div>' + lines).returncode == 2
    nested = '<p>À ratifier</p><section id="oi-checklist"><div>' + lines + "</div></section>"
    assert _hook(tmp_path, nested).returncode == 0


def test_a_page_of_screens_names_its_product_design_review_or_is_refused(tmp_path):
    """Vincent, 2026-11-29: « Je veux une review de product design sur ces écrans. Ça devrait être dans le process
    automatique aussi »."""
    shots = '<p>Tu valides ces écrans ?</p><img src="a.png" alt="">'
    r = _hook(tmp_path, shots + _box(KEYS))
    assert r.returncode == 2 and "product design review" in r.stderr
    named = _box(KEYS).replace('data-check="revue">un fait', 'data-check="revue">revue produit indépendante : 4/5')
    assert _hook(tmp_path, shots + named).returncode == 0
    assert _hook(tmp_path, "<p>Ce qui attend ta décision</p>" + _box(KEYS)).returncode == 0      # no screens
