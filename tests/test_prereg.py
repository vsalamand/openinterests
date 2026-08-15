"""LE PRÉ-ENREGISTREMENT (phase 2, siège Risk 4 voix sur 4, 2026-08-15).

Ce qui est asséré ici est la seule chose qui compte : qu'un seuil ne
puisse pas être jugé sur des données déjà vues. La règle existait dans
un document depuis le 2026-08-11 ; elle demandait à quelqu'un de se
souvenir, six semaines plus tard, de ce qui était déjà lu. Ici elle est
structurelle.
"""
from __future__ import annotations

import pytest

from openinterests.research import prereg


def _rows(*specs):
    return [{"created_at": d, "sel_score": s, "r": r} for d, s, r in specs]


def _split(row, threshold):
    return (row.get("sel_score") or -1) >= threshold


def test_a_hypothesis_never_sees_the_data_that_predates_it(tmp_path):
    """LA GARANTIE, EN UN TEST. La sonde du 2026-08-15 a grillé ses 17
    cartes pour tout usage confirmatoire ; un seuil inscrit après elle
    ne doit pas pouvoir les relire."""
    p = tmp_path / "prereg.jsonl"
    e = prereg.register(p, name="select-min-4", hypothesis="score>=4 bat <4",
                        threshold=4, population="bras raw résolu",
                        exclusions="cartes sans score", metric="R/trade",
                        ts="2026-08-15T00:00:00Z")
    rows = _rows(("2026-08-10T10:00:00Z", 5, 2.0),   # AVANT : invisible
                 ("2026-08-14T10:00:00Z", 5, 2.0),   # AVANT : invisible
                 ("2026-08-16T10:00:00Z", 5, 1.0),   # après
                 ("2026-08-17T10:00:00Z", 2, -1.0))  # après
    seen = prereg.eligible(e, rows)
    assert len(seen) == 2, "des cartes antérieures à l'inscription sont lues"
    out = prereg.evaluate(e, rows, split=_split)
    assert out["excluded_before_registration"] == 2
    assert out["mean_hi"] == 1.0 and out["mean_lo"] == -1.0


def test_a_thin_evaluation_is_a_number_and_says_so(tmp_path):
    p = tmp_path / "prereg.jsonl"
    e = prereg.register(p, name="h", hypothesis="x", threshold=4,
                        population="p", exclusions="e", metric="R/trade",
                        ts="2026-08-15T00:00:00Z")
    out = prereg.evaluate(e, _rows(("2026-08-16T10:00:00Z", 5, 1.0),
                                   ("2026-08-16T11:00:00Z", 2, -1.0)),
                          split=_split)
    assert out["is_reading"] is False
    assert "plancher" in out["why"]


def test_a_registered_hypothesis_cannot_be_rewritten(tmp_path):
    """Déplacer un seuil après coup rendrait l'horodatage décoratif."""
    p = tmp_path / "prereg.jsonl"
    prereg.register(p, name="h", hypothesis="x", threshold=4, population="p",
                    exclusions="e", metric="m", ts="2026-08-15T00:00:00Z")
    with pytest.raises(ValueError, match="déjà inscrit"):
        prereg.register(p, name="h", hypothesis="x", threshold=5,
                        population="p", exclusions="e", metric="m",
                        ts="2026-08-16T00:00:00Z")


def test_an_edited_entry_is_flagged_not_hidden(tmp_path):
    """Un registre qui cache ses propres altérations est pire qu'aucun
    registre : l'entrée revient avec son drapeau."""
    p = tmp_path / "prereg.jsonl"
    prereg.register(p, name="h", hypothesis="x", threshold=4, population="p",
                    exclusions="e", metric="m", ts="2026-08-15T00:00:00Z")
    p.write_text(p.read_text(encoding="utf-8").replace('"threshold": 4',
                                                       '"threshold": 3'),
                 encoding="utf-8")
    entries = prereg.load(p)
    assert entries[0]["tampered"] is True
    assert entries[0]["threshold"] == 3      # rendue telle quelle, signalée


def test_an_exploratory_entry_never_becomes_a_reading(tmp_path):
    """La sonde du 2026-08-15 est inscrite EXPLORATOIRE. Elle ne décide
    rien ; elle dit quelles données sont brûlées. Même avec un n
    confortable, elle ne doit jamais se lire comme un verdict."""
    p = tmp_path / "prereg.jsonl"
    e = prereg.register(p, name="sonde", hypothesis="distribution",
                        threshold=4, population="p", exclusions="e",
                        metric="R/trade", ts="2026-08-15T00:00:00Z",
                        exploratory=True)
    rows = _rows(*[(f"2026-08-2{i % 10}T10:00:00Z", 5, 1.0)
                   for i in range(10)],
                 *[(f"2026-08-2{i % 10}T11:00:00Z", 2, -1.0)
                   for i in range(10)])
    out = prereg.evaluate(e, rows, split=_split)
    assert out["n_hi"] >= prereg.MIN_N and out["n_lo"] >= prereg.MIN_N
    assert out["is_reading"] is False
    assert "brûlées" in out["why"]


def test_every_required_field_is_demanded(tmp_path):
    """Chaque champ répond à une question de Risk : quoi, quel seuil,
    sur qui, moins qui, mesuré comment, à partir de quand."""
    p = tmp_path / "prereg.jsonl"
    with pytest.raises(ValueError, match="champs manquants"):
        prereg.register(p, name="h", hypothesis="", threshold=4,
                        population="p", exclusions="e", metric="m",
                        ts="2026-08-15T00:00:00Z")


def test_the_registry_in_the_repo_is_intact_and_declares_the_burned_probe():
    """LE REGISTRE RÉEL, pas une fixture.

    Il porte deux entrées qui ne se ressemblent pas : la sonde du
    2026-08-15, inscrite EXPLORATOIRE parce qu'elle a brûlé ses 17
    cartes pour tout usage confirmatoire, et la première hypothèse
    confirmatoire — le seuil de production, jugé seulement sur les
    cartes à venir.
    """
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    entries = prereg.load(repo / "docs" / "PREREGISTRATIONS.jsonl")
    assert entries, "le registre est vide"
    assert not any(e["tampered"] for e in entries), \
        "une entrée a été éditée après coup"
    by_name = {e["name"]: e for e in entries}
    probe = by_name["sonde-2026-08-15-distribution-sel_score"]
    assert probe["exploratory"] is True, \
        "la sonde qui a grillé l'échantillon doit être exploratoire"
    live = by_name["select-min-4-lift"]
    assert live["exploratory"] is False and live["threshold"] == 4
    # le seuil inscrit est celui de la PRODUCTION, pas un nouveau choisi
    # au vu des R — ce serait le reparamétrage interdit
    import importlib.util
    s = importlib.util.spec_from_file_location(
        "ra", repo / "analysis" / "r_attribution.py")
    ra = importlib.util.module_from_spec(s)
    s.loader.exec_module(ra)
    assert live["threshold"] == ra.DERIVED_SELECT_MIN


def test_the_reader_refuses_a_tampered_registry(tmp_path):
    """Signaler une altération dans un texte que personne ne relit
    reviendrait au même que la taire : le lecteur sort en erreur."""
    import importlib.util
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    s = importlib.util.spec_from_file_location(
        "prereg_read", repo / "analysis" / "prereg_read.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    reg = tmp_path / "prereg.jsonl"
    prereg.register(reg, name="h", hypothesis="x", threshold=4,
                    population="p", exclusions="e", metric="m",
                    ts="2026-08-15T00:00:00Z")
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(reg), "--journal", str(journal)]) == 0
    reg.write_text(reg.read_text(encoding="utf-8").replace(
        '"threshold": 4', '"threshold": 2'), encoding="utf-8")
    assert mod.main(["--registry", str(reg), "--journal", str(journal)]) == 1
