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
    # le seuil inscrit est celui de la PRODUCTION, lu à sa source — pas
    # une valeur recopiée dans la couche d'analyse, qui divergerait au
    # premier changement de règle
    import sys
    sys.path.insert(0, str(repo / "src"))
    from openinterests.intraday.detect22 import SELECT_MIN
    assert live["threshold"] == SELECT_MIN


def test_perp_cvd_inverted_sign_is_registered_exploratory_not_actionable():
    """Comex 2026-08-16 (4/4) : « perp_cvd inversé au registre comme
    hypothèse pré-enregistrée, rien d'autre » — pas de modification de
    la règle de sélection, jugée sur cartes futures uniquement."""
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    entries = prereg.load(repo / "docs" / "PREREGISTRATIONS.jsonl")
    by_name = {e["name"]: e for e in entries}
    axis = by_name["perp-cvd-inverted-sign-2026-08-16"]
    assert axis["exploratory"] is True, \
        "signe observé sous le plancher — aucune décision ne s'appuie dessus"
    assert axis["ts"] == "2026-08-16T12:46:00Z"
    assert "INVERSE" in axis["hypothesis"]


def test_the_reader_refuses_a_tampered_registry(tmp_path):
    """Signaler une altération dans un texte que personne ne relit
    reviendrait au même que la taire : le lecteur sort en erreur."""
    mod = _load_reader()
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


def _load_reader():
    import importlib.util
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    s = importlib.util.spec_from_file_location(
        "prereg_read", repo / "analysis" / "prereg_read.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    return mod


def _journal_line(card_id, sel_score, sel_axes, arm="raw"):
    import json
    emitted = {"event": "emitted",
               "card": {"card_id": card_id, "asset": "BTC",
                        "created_at": "2026-08-10T00:00:00Z",
                        "direction": "long", "ruleset": "intraday-2.8",
                        "context": {"arm": arm, "family": "t3_capitulation",
                                    "sel_score": sel_score,
                                    "sel_axes": sel_axes}}}
    resolved = {"event": "resolved", "card_id": card_id, "r": 1.0,
                "ts": "2026-08-11T00:00:00Z"}
    return json.dumps(emitted) + "\n" + json.dumps(resolved) + "\n"


def test_the_full_rule_entry_is_evaluated_not_crashed(tmp_path):
    """L'entrée règle-complète porte un seuil TEXTE. Avant le dispatch,
    `score_split` comparait un entier à cette chaîne : TypeError à la
    première carte éligible, avalé par le runner — l'instrument au
    statut le plus élevé plantait en silence."""
    mod = _load_reader()
    reg = tmp_path / "prereg.jsonl"
    prereg.register(reg, name="regle-complete", hypothesis="x",
                    threshold="select_verdict() de detect22.py, importée",
                    population="p", exclusions="e", metric="m",
                    ts="2026-08-09T00:00:00Z")
    axes = {"structure": True, "volume": True, "funding": True,
            "oi": True, "cvd": True, "basis": True}
    journal = tmp_path / "cards.jsonl"
    journal.write_text(_journal_line("c1", 6, axes), encoding="utf-8")
    assert mod.main(["--registry", str(reg),
                     "--journal", str(journal)]) == 0


def test_the_rule_split_replays_the_veto_the_score_cannot_see(tmp_path):
    """Un score qui passe avec un veto de structure qui refuse : la
    production rejette, le seuil de score accepterait. Le dispatch doit
    mesurer la production."""
    mod = _load_reader()
    axes_vetoed = {"structure": False, "volume": True, "funding": True,
                   "oi": True, "cvd": True, "basis": True}
    journal = tmp_path / "cards.jsonl"
    journal.write_text(_journal_line("c1", 5, axes_vetoed),
                       encoding="utf-8")
    rows = mod.ra.derive_arms(mod.ra.load_rows(
        journal, extra={"sel_score": "sel_score",
                        "sel_axes": "sel_axes"}))
    (row,) = rows
    assert mod.score_split(row, 4) is True       # le score seul accepte
    assert mod.rule_split(row, None) is False    # la production refuse


def test_a_row_without_axes_is_excluded_from_the_rule_not_counted_lo(
        tmp_path):
    mod = _load_reader()
    journal = tmp_path / "cards.jsonl"
    journal.write_text(_journal_line("c1", 5, None), encoding="utf-8")
    rows = mod.ra.derive_arms(mod.ra.load_rows(
        journal, extra={"sel_score": "sel_score",
                        "sel_axes": "sel_axes"}))
    (row,) = rows
    assert mod._replayable(row) is False


def test_an_unknown_threshold_blocks_instead_of_measuring_wrong(tmp_path):
    """Un seuil que le module ne sait pas évaluer sort en erreur — un
    readout qui saute une hypothèse en silence est un registre partiel
    qui se présente comme complet."""
    mod = _load_reader()
    reg = tmp_path / "prereg.jsonl"
    prereg.register(reg, name="inconnu", hypothesis="x",
                    threshold="la médiane mobile des scores",
                    population="p", exclusions="e", metric="m",
                    ts="2026-08-09T00:00:00Z")
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(reg),
                     "--journal", str(journal)]) == 1


def test_the_real_registry_reads_green_end_to_end(tmp_path):
    """`main()` contre le VRAI registre du dépôt doit sortir 0.

    C'est le test que la revue de code a réclamé : la première version
    du dispatch classait le script de diagnostic exploratoire
    (seuil = texte libre, lecture de distribution) comme « non
    évaluable » et sortait 1 — une fausse alarme quotidienne dans
    run-daily, avec une suite entièrement verte. Un readout qui échoue
    sur le registre de production n'est couvert par aucun registre
    synthétique."""
    from pathlib import Path
    mod = _load_reader()
    real = Path(__file__).resolve().parent.parent / "docs" / \
        "PREREGISTRATIONS.jsonl"
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(real),
                     "--journal", str(journal)]) == 0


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


def test_the_machine_v2_kinds_are_out_of_card_scope(tmp_path):
    """MACHINE V2 (`docs/MACHINE-V2.md` §7.5, gelée 2026-09-01) ajoute deux
    kinds au registre : `program_open` (memo de mécanisme — §S0.3 : « aucun
    outcome ne peut être produit ») et `stress_readout` (verdict KILL-ONLY
    sur fenêtres brûlées — §S2.9). Ni l'un ni l'autre n'a de population de
    cartes v4. Les compter en « non évaluable » ferait sortir le lecteur en
    erreur dans `run-daily.sh` chaque matin — la fausse alarme quotidienne
    que le test de bout en bout garde depuis l'ère V5.2."""
    mod = _load_reader()
    reg = tmp_path / "prereg.jsonl"
    for name, kind in (("prog-m2", "program_open"),
                       ("stress-m2c1", "stress_readout")):
        prereg.register(reg, name=name, hypothesis="x",
                        threshold={"s2_cost_mult": 2},
                        population="p", exclusions="e", metric="m",
                        ts="2026-09-01T00:00:00Z", kind=kind)
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(reg), "--journal", str(journal)]) == 0
    entries = prereg.load(reg)
    assert all(mod.out_of_card_scope(e) for e in entries)
    assert all(mod.split_for(e)[0] is None for e in entries)


def test_the_v5_2_kinds_keep_behaving_exactly_as_before(tmp_path):
    """Le commit d6974f8 a mis `protocol_freeze` et `candidate_rule` hors
    périmètre cartes. L'ajout des kinds Machine V2 ne doit rien y changer :
    c'est la régression que la factorisation aurait pu introduire."""
    mod = _load_reader()
    reg = tmp_path / "prereg.jsonl"
    prereg.register(reg, name="gel", hypothesis="x", threshold={"a": 1},
                    population="p", exclusions="e", metric="m",
                    ts="2026-08-31T00:00:00Z", kind="protocol_freeze")
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(reg), "--journal", str(journal)]) == 0
    (e,) = prereg.load(reg)
    assert mod.out_of_card_scope(e)
    assert "hors périmètre cartes" in mod.split_for(e)[2]


def test_a_numeric_threshold_stays_evaluable_whatever_the_kind(tmp_path):
    """LE GARDE QUI EMPÊCHE UN KIND DE FAIRE DISPARAÎTRE UNE MESURE. Un
    seuil NUMÉRIQUE reste un seuil de score : sans ce garde, ajouter un
    kind suffirait à retirer en silence une hypothèse que ce module sait
    mesurer."""
    mod = _load_reader()
    e = {"kind": "program_open", "threshold": 4}
    assert mod.out_of_card_scope(e) is False
    assert mod.split_for(e)[0] is mod.score_split


def test_an_unknown_kind_still_blocks_instead_of_measuring_wrong(tmp_path):
    """La liste est FERMÉE : un kind inconnu porteur d'un seuil texte
    n'est pas silencieusement toléré."""
    mod = _load_reader()
    reg = tmp_path / "prereg.jsonl"
    prereg.register(reg, name="inconnu", hypothesis="x",
                    threshold="une règle non câblée", population="p",
                    exclusions="e", metric="m", ts="2026-09-01T00:00:00Z",
                    kind="shadow_readout")
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    assert mod.main(["--registry", str(reg), "--journal", str(journal)]) == 1
