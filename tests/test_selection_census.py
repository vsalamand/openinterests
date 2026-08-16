"""Le recensement de l'étape 4 — la règle rejouée, jamais réimplémentée.

Ce qui est asséré est ce que le comex a conditionné (2026-08-16, 4/4) :
les raisons viennent de `select_verdict` importée, une carte sans axes
est irréplayable et jamais devinée, le n effectif minore le n nominal
par clusters de fenêtres chevauchantes, et le rapport dit lui-même
qu'il ne décide rien.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "selection_census", REPO / "analysis" / "selection_census.py")
sc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(sc)


def _card(cid, *, axes, score, arm="raw", asset="BTC",
          created="2026-08-14T10:00:00Z", resolved="2026-08-14T14:00:00Z",
          filled=True, ruleset="intraday-2.8"):
    emitted = {"event": "emitted",
               "card": {"card_id": cid, "asset": asset,
                        "created_at": created, "ruleset": ruleset,
                        "direction": "long",
                        "context": {"arm": arm, "family": "t3",
                                    "sel_score": score,
                                    "sel_axes": axes}}}
    lines = [json.dumps(emitted)]
    if resolved:
        lines.append(json.dumps(
            {"event": "resolved", "card_id": cid, "ts": resolved,
             "r": 0.5 if filled else None,
             "entry_ref": 100.0 if filled else None,
             "status": "expired" if filled else "no_fill"}))
    return "\n".join(lines) + "\n"


AXES_OK = {"structure": True, "funding": True, "oi": True,
           "perp_cvd": True, "volume": True, "regime": None}


def _journal(tmp_path, chunks):
    p = tmp_path / "cards.jsonl"
    p.write_text("".join(chunks), encoding="utf-8")
    return p


def test_the_reasons_are_the_production_rules_not_a_rewrite(tmp_path):
    """Chaque seau correspond au verdict de `select_verdict` sur les
    axes journalisés : veto structure, plancher d'axes jugeables, part
    sous la barre, sélection — et l'irréplayable reste à part."""
    j = _journal(tmp_path, [
        _card("selected", axes=AXES_OK, score=5),
        _card("veto", axes={**AXES_OK, "structure": False}, score=5),
        _card("thin", axes={"structure": True, "funding": True,
                            "oi": None, "perp_cvd": None, "volume": None,
                            "regime": None}, score=2),
        _card("below", axes=AXES_OK, score=1),
        _card("noaxes", axes=None, score=None),
    ])
    cen = sc.census(sc.load_cards(j))["intraday-2.8"]
    assert cen[sc.SELECTED] == 1
    assert cen[sc.VETO] == 1
    assert cen[sc.INSUFFICIENT] == 1
    assert cen[sc.BELOW_SHARE] == 1
    assert cen[sc.IRREPLAYABLE] == 1


def test_the_rule_is_imported_not_reimplemented(tmp_path, monkeypatch):
    """Si la règle de production change, le recensement suit SANS être
    modifié — c'est l'assertion comportementale que l'import est
    l'autorité (la classe du −0.432R retiré le 2026-08-15)."""
    j = _journal(tmp_path, [_card("below", axes=AXES_OK, score=1)])
    monkeypatch.setattr(sc, "select_verdict",
                        lambda score, detail: (True, None, 6))
    cen = sc.census(sc.load_cards(j))["intraday-2.8"]
    assert cen == {sc.SELECTED: 1}


def test_null_and_selected_twin_arms_are_not_the_population(tmp_path):
    j = _journal(tmp_path, [
        _card("raw1", axes=AXES_OK, score=5),
        _card("null1", axes=None, score=None, arm="null"),
        _card("twin1", axes=AXES_OK, score=5, arm="selected"),
    ])
    cen = sc.census(sc.load_cards(j))
    assert sum(cen["intraday-2.8"].values()) == 1


def test_overlapping_fills_of_one_asset_collapse_into_one_cluster(tmp_path):
    j = _journal(tmp_path, [
        _card("a", axes=AXES_OK, score=5,
              created="2026-08-14T10:00:00Z", resolved="2026-08-14T14:00:00Z"),
        _card("b", axes=AXES_OK, score=5,
              created="2026-08-14T12:00:00Z", resolved="2026-08-14T16:00:00Z"),
        _card("c", axes=AXES_OK, score=5,
              created="2026-08-14T20:00:00Z", resolved="2026-08-14T22:00:00Z"),
        _card("eth", axes=AXES_OK, score=5, asset="ETH",
              created="2026-08-14T10:00:00Z", resolved="2026-08-14T14:00:00Z"),
        _card("nofill", axes=AXES_OK, score=5, filled=False,
              created="2026-08-14T10:00:00Z", resolved="2026-08-14T14:00:00Z"),
    ])
    clus = sc.clusters(sc.load_cards(j))
    assert clus["BTC"] == (3, 2)          # a+b chevauchent, c est seul
    assert clus["ETH"] == (1, 1)          # un autre actif ne clusterise pas
    # la carte non remplie ne compte nulle part : elle n'a pas de R


def test_the_dropped_journal_feeds_the_upstream_funnel(tmp_path):
    d = tmp_path / "dropped_axis_gate.jsonl"
    d.write_text(
        json.dumps({"ts": 1, "asset": "BTC", "family": "t2",
                    "reason": "no taker flow"}) + "\n"
        + json.dumps({"ts": 2, "asset": "SOL", "family": "t2",
                      "reason": "no taker flow"}) + "\n",
        encoding="utf-8")
    assert sc.load_dropped(d) == {"no taker flow": 2}
    assert sc.load_dropped(tmp_path / "absent.jsonl") == {}


def test_the_report_seals_and_disclaims_and_survives_an_empty_journal(
        tmp_path):
    j = tmp_path / "empty.jsonl"
    j.write_text("", encoding="utf-8")
    briefs = tmp_path / "briefs"
    rc = sc.main(["--journal", str(j), "--briefs", str(briefs),
                  "--today", "2026-08-16"])
    assert rc == 0
    text = (briefs / "2026-08-16-selection.md").read_text(encoding="utf-8")
    assert "pas une décision" in text
    assert "sha256" in text and "coupure" in text
    assert "appartient à Vincent" in text
    assert "MINORE" in text


def test_the_sunday_block_runs_the_census():
    """Le câblage est asséré par health_check ; ce test tient le runner
    lui-même — le recensement vit dans le bloc dominical, sans
    `|| true` sur son chemin."""
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    import re
    sun = re.search(r'if \[ "\$\(date -u \+%u\)" = "7" \]([\s\S]*?)\nfi\b',
                    daily)
    assert sun and "selection_census.py" in sun.group(1)
    line = [ln for ln in sun.group(1).splitlines()
            if "selection_census.py" in ln][0]
    assert "|| true" not in line
