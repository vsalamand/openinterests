"""LE PRÉ-ENREGISTREMENT (phase 2, siège Risk 4 voix sur 4, 2026-08-15).

Ce qui est asséré ici est la seule chose qui compte : qu'un seuil ne
puisse pas être jugé sur des données déjà vues. La règle existait dans
un document depuis le 2026-08-11 ; elle demandait à quelqu'un de se
souvenir, six semaines plus tard, de ce qui était déjà lu. Ici elle est
structurelle.

Les scènes du LECTEUR v4 du registre (`analysis/prereg_read.py`, qui
rejouait les règles de sélection des cartes contre le journal du produit
éditorial) vivent avec lui au tag `legacy-v4-2026-09-21` depuis la réforme
du 2026-09-21 : ce fichier ne garde que le registre lui-même.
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
    cartes à venir. Le seuil de production lui-même (`SELECT_MIN` de
    `intraday/detect22.py`) vit au tag du legacy ; sa valeur inscrite, 4,
    reste ce que le registre atteste.
    """
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    entries = prereg.load(repo / "docs" / "history" / "PREREGISTRATIONS.jsonl")
    assert entries, "le registre est vide"
    assert not any(e["tampered"] for e in entries), \
        "une entrée a été éditée après coup"
    by_name = {e["name"]: e for e in entries}
    probe = by_name["sonde-2026-08-15-distribution-sel_score"]
    assert probe["exploratory"] is True, \
        "la sonde qui a grillé l'échantillon doit être exploratoire"
    live = by_name["select-min-4-lift"]
    assert live["exploratory"] is False and live["threshold"] == 4


def test_perp_cvd_inverted_sign_is_registered_exploratory_not_actionable():
    """Comex 2026-08-16 (4/4) : « perp_cvd inversé au registre comme
    hypothèse pré-enregistrée, rien d'autre » — pas de modification de
    la règle de sélection, jugée sur cartes futures uniquement."""
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    entries = prereg.load(repo / "docs" / "history" / "PREREGISTRATIONS.jsonl")
    by_name = {e["name"]: e for e in entries}
    axis = by_name["perp-cvd-inverted-sign-2026-08-16"]
    assert axis["exploratory"] is True, \
        "signe observé sous le plancher — aucune décision ne s'appuie dessus"
    assert axis["ts"] == "2026-08-16T12:46:00Z"
    assert "INVERSE" in axis["hypothesis"]


def test_one_candidate_rule_at_a_time(tmp_path):
    """LE VERROU DU COMEX (2026-08-16, 4/4 — invariant P3), livré AVEC
    la première règle candidate et pas avant, comme le siège l'a demandé :
    un verrou construit spéculativement se révèle faux au premier usage.

    Deux candidates en vol sur la même population et l'attribution est
    perdue — on saurait que quelque chose a bougé, jamais laquelle des
    deux l'a fait.
    """
    p = tmp_path / "prereg.jsonl"
    common = dict(hypothesis="h", threshold=0, population="pop",
                  exclusions="none", metric="R")

    first = prereg.register(p, name="cand-a", ts="2026-08-23T00:00:00Z",
                            kind=prereg.CANDIDATE,
                            axes={"funding": "-"}, **common)
    assert first["kind"] == prereg.CANDIDATE
    assert prereg.active_candidate(prereg.load(p))["name"] == "cand-a"

    # Une SECONDE candidate est refusée tant que la première est ouverte.
    try:
        prereg.register(p, name="cand-b", ts="2026-08-24T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"}, **common)
        raise AssertionError("une deuxième candidate a été acceptée")
    except ValueError as e:
        assert "cand-a" in str(e)

    # Une LECTURE ordinaire n'est pas concernée par le verrou.
    prereg.register(p, name="lecture", ts="2026-08-24T00:00:00Z",
                    exploratory=True, **common)

    # Fermée, le verrou se libère — et la fermeture est une ligne de
    # plus, jamais une édition : le registre garde ce qui a été tenté.
    prereg.close_candidate(p, name="cand-a", verdict="abandonnée",
                           ts="2026-08-30T00:00:00Z")
    assert prereg.active_candidate(prereg.load(p)) is None
    prereg.register(p, name="cand-b", ts="2026-08-30T00:00:00Z",
                    kind=prereg.CANDIDATE, axes={"oi": "+"}, **common)
    assert prereg.active_candidate(prereg.load(p))["name"] == "cand-b"
    # Rien n'a été effacé.
    assert any(e.get("name") == "cand-a" for e in prereg.load(p))
    assert not any(e.get("tampered") for e in prereg.load(p))


def test_a_candidate_rule_must_declare_its_expected_sign_per_axis(tmp_path):
    """L'invariant P3 exige axes + signe attendu PAR AXE, figés avant de
    regarder. Sans eux, « la règle a marché » se raconte après coup dans
    le sens qui arrange."""
    p = tmp_path / "prereg.jsonl"
    try:
        prereg.register(p, name="sans-axes", hypothesis="h", threshold=0,
                        population="pop", exclusions="none", metric="R",
                        ts="2026-08-23T00:00:00Z", kind=prereg.CANDIDATE)
        raise AssertionError("une candidate sans axes a été acceptée")
    except ValueError as e:
        assert "axes" in str(e)
