"""ÉTAPE 7 — la boucle qui referme le cycle.

Ce qui est asséré ici est ce que le module REFUSE de faire. Un
optimiseur qui trouve toujours quelque chose à changer est un
générateur de dérive, une semaine à la fois — donc le cas par défaut,
et le plus important, est « aucune proposition ».
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "analysis"))

_s = importlib.util.spec_from_file_location(
    "optimise", REPO / "analysis" / "optimise.py")
opt = importlib.util.module_from_spec(_s)
_s.loader.exec_module(opt)
import r_attribution as ra  # noqa: E402


def _cohort(links, levels):
    return {"links": links, "levels": levels}


def _n(n):
    return {"n": n, "mean": 0.0}


def test_nothing_readable_means_no_proposal():
    """LE CAS PAR DÉFAUT, et il doit rester le plus fréquent. Sous le
    plancher d'échantillon, la décomposition rend des chiffres et pas
    des lectures ; proposer ici serait un réglage."""
    result = {"cohorts": {"intraday-2.8": _cohort(
        {"détection": 0.9, "sélection": -0.4},
        {"null": _n(3), "raw": _n(4), "selected": _n(2)})}}
    out = opt.propose(result, "", "2026-08-15")
    assert out["proposal"] is None
    assert "aucun terme lisible" in out["why"]


def test_a_big_but_thin_term_is_not_picked_over_a_readable_one():
    """LISIBLE est la condition, pas GRAND. Retenir le terme le plus
    gros parce qu'il est gros, alors qu'il est sous le plancher, c'est
    choisir le bruit le plus flatteur — du data-mining hebdomadaire."""
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.15, "sélection": 5.0},
        # sélection est ÉNORME mais n'a que 2 résolutions d'un côté
        {"null": _n(20), "raw": _n(20), "selected": _n(2)})}}
    out = opt.propose(result, "", "2026-08-15")
    assert out["term"] == "détection", out
    assert abs(out["value"] - 0.15) < 1e-9


def test_a_second_bump_in_the_same_week_is_refused():
    """Deux bumps la même semaine rendent l'attribution impossible : le
    R de la semaine suivante ne se rattache plus à l'un ni à l'autre.
    Ce n'est pas de la prudence, c'est la condition pour que le
    compteur signifie quelque chose."""
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.9},
        {"null": _n(20), "raw": _n(20)})}}
    changelog = "- 2026-08-13 — intraday-2.8 : trois familles\n"
    out = opt.propose(result, changelog, "2026-08-15")
    assert out["proposal"] is None
    assert out["blocked_by"] == [("2026-08-13", "intraday-2.8 : trois familles")]
    assert "attribution impossible" in out["why"]


def test_a_bump_outside_the_window_does_not_block():
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.9}, {"null": _n(20), "raw": _n(20)})}}
    changelog = "- 2026-08-01 — intraday-2.5 : ancien\n"
    out = opt.propose(result, changelog, "2026-08-15")
    assert out["proposal"] is not None and out["blocked_by"] == []


def test_the_report_never_names_a_threshold_level():
    """Tout réglage qui refuse quelque chose est l'arbitrage de Vincent
    (clause du 2026-08-12). Le module nomme le TERME et le LEVIER ; le
    chiffre se tranche ailleurs."""
    result = {"cohorts": {"c": _cohort(
        {"sélection": -0.5},
        {"raw": _n(20), "selected": _n(20), "null": _n(20)})}}
    text = opt.render(opt.propose(result, "", "2026-08-15"), "2026-08-15")
    assert "arbitrage de Vincent" in text
    assert "choisir un niveau" in text
    # aucune valeur de seuil proposée dans la prose
    assert "SELECT_MIN" not in text


def test_an_empty_week_says_it_is_normal_not_broken():
    """Un module qui rend « rien » sans dire pourquoi se lit comme une
    panne, et ce projet a déjà payé cette confusion deux jours."""
    text = opt.render(opt.propose({"cohorts": {}}, "", "2026-08-15"),
                      "2026-08-15")
    assert "Aucune proposition" in text
    assert "cas NORMAL" in text


def test_the_floor_is_the_chain_s_own():
    """Pas un second plancher écrit ici : celui de la chaîne, importé.
    Deux planchers divergeraient au premier changement."""
    import inspect
    src = inspect.getsource(opt.dominant_term)
    assert "ra.LINK_MIN_N" in src
    assert opt.WINDOW_DAYS == 7


def test_every_stage_of_the_cycle_gets_a_line():
    """Vincent, 2026-08-15 : le rapport doit lire les SEPT étapes, pas
    seulement le terme dominant. Le système entier s'améliore."""
    rows = opt.stage_readings({"cohorts": {}}, 0, [])
    assert len(rows) == 7
    assert [r[0][0] for r in rows] == list("1234567")
    for name, value, axis in rows:
        assert axis, f"{name} n'a pas d'axe d'amélioration"


def test_an_unmeasured_stage_is_named_not_filled_with_a_number():
    """LE RÉSULTAT LE PLUS IMPORTANT DU TABLEAU. Le réflexe serait
    d'inventer un chiffre pour remplir la ligne : ce serait le défaut
    que ce projet paie en boucle — un nombre qui ressemble à une mesure
    sans en être une."""
    rows = opt.stage_readings({"cohorts": {}}, 0, [])
    text = opt.render(opt.propose({"cohorts": {}}, "", "2026-08-15"),
                      "2026-08-15", rows)
    assert "non mesurée" in text
    assert "étape(s) sur 7 sans mesure" in text
    assert "inventer un chiffre" in text


def test_a_readable_cohort_fills_stages_four_to_six():
    cohort = {"links": {"détection": 0.3, "sélection": -0.2},
              "levels": {"null": _n(20), "raw": _n(20), "selected": _n(20)},
              "book": {"cap5": {"taken": 12, "refused": 3,
                                "refused_r": 1.5}}}
    rows = {r[0]: r for r in opt.stage_readings(
        {"cohorts": {"c": cohort}}, 4, [])}
    assert "-0.200R" in rows["4. Sélection"][1]
    assert "lisible" == rows["4. Sélection"][2]
    assert "12 pris" in rows["5. Exécution simulée"][1]
    assert "+1.50R refusé" in rows["5. Exécution simulée"][1]
    assert "4 idée(s)" in rows["1. Découverte"][1]


def test_the_report_is_written_to_disk_dated(tmp_path):
    """FINDING [Q3] DE LA REVUE : la sortie partait dans `cron.log`
    derrière `|| true`. Aucun lecteur, et un échec avalé — le défaut
    même que l'étape 7 existe pour fermer, dans sa propre livraison."""
    briefs = tmp_path / "briefs"
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    rc = opt.main(["--journal", str(journal), "--briefs", str(briefs),
                   "--today", "2026-08-16", "--ruleset", str(tmp_path / "x")])
    assert rc == 0
    written = briefs / "2026-08-16-stage7.md"
    assert written.exists()
    assert "Les sept étapes" in written.read_text(encoding="utf-8")


def test_a_report_that_cannot_be_written_exits_non_zero(tmp_path):
    """Un rapport qu'on ne peut pas écrire n'est pas un rapport. Le
    runner ne masque plus le code retour."""
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    rc = opt.main(["--journal", str(journal), "--briefs", "/proc/nope",
                   "--today", "2026-08-16", "--ruleset", str(tmp_path / "x")])
    assert rc == 1


def test_health_check_sees_a_stage7_report_that_stopped(tmp_path):
    """Le lecteur : au-delà de huit jours sans rapport, l'étape 7 a
    cessé de tourner et ça se voit."""
    import importlib.util as ilu
    s = ilu.spec_from_file_location("health_check",
                                    REPO / "deploy" / "health_check.py")
    hc = ilu.module_from_spec(s)
    s.loader.exec_module(hc)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-08-01-stage7.md").write_text("x", encoding="utf-8")
    now = 1786752000            # 2026-08-16
    ok, why = hc.stage7_has_a_reader(now, briefs=briefs)
    assert ok is False and "cessé de tourner" in why
    (briefs / "2026-08-16-stage7.md").write_text("x", encoding="utf-8")
    assert hc.stage7_has_a_reader(now, briefs=briefs)[0] is True


def test_a_stage7_that_never_ran_stops_being_green(tmp_path):
    """« Jamais tourné » ne peut pas rester indistinguable de « pas
    encore dimanche », pour toujours.

    FINDING [Q5] DU GATE sur la livraison de l'étape 7 : la branche
    « aucun rapport » rendait `True` inconditionnellement. Si
    `optimise.py` échouait à chaque fois — plantage, mauvais chemin,
    permission — le contrôle restait vert indéfiniment. C'est mot pour
    mot l'agrégateur qui n'a jamais démarré et dont personne ne s'est
    aperçu pendant des heures.
    """
    import importlib.util as ilu
    s = ilu.spec_from_file_location("health_check",
                                    REPO / "deploy" / "health_check.py")
    hc = ilu.module_from_spec(s)
    s.loader.exec_module(hc)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    now = 1786752000            # 2026-08-16

    # Deux jours après la mise en service : l'attente est normale.
    ok, why = hc.stage7_has_a_reader(now, briefs=briefs, since="2026-08-14")
    assert ok is True, why
    assert "aucun rapport encore" in why, why

    # Un mois après, toujours rien : ce n'est plus de la patience.
    ok, why = hc.stage7_has_a_reader(now, briefs=briefs, since="2026-07-14")
    assert ok is False, why
    assert "jamais tourné" in why, why


def test_the_stage7_severity_follows_the_cause(tmp_path):
    """FINDING [Q3] : tout partait en `warn`, y compris une panne.

    « Aucun rapport encore » est de l'attente ; « l'étape a cessé de
    tourner » est un échec. Les rendre au même niveau est exactement ce
    que ce projet paie — des pannes restées au niveau log.

    Le test EXÉCUTE la règle de sévérité sur les raisons que la fonction
    produit vraiment. Première version : il relisait le site d'appel
    dans le source — la faute que le gate venait de relever deux fois
    dans le même lot.
    """
    import importlib.util as ilu
    s = ilu.spec_from_file_location("health_check",
                                    REPO / "deploy" / "health_check.py")
    hc = ilu.module_from_spec(s)
    s.loader.exec_module(hc)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    now = 1786752000            # 2026-08-16

    _ok, waiting = hc.stage7_has_a_reader(now, briefs=briefs,
                                          since="2026-08-14")
    assert hc.stage7_is_only_waiting(waiting), waiting

    _ok, never = hc.stage7_has_a_reader(now, briefs=briefs,
                                        since="2026-07-14")
    assert not hc.stage7_is_only_waiting(never), never

    (briefs / "2026-08-01-stage7.md").write_text("x", encoding="utf-8")
    _ok, stopped = hc.stage7_has_a_reader(now, briefs=briefs)
    assert not hc.stage7_is_only_waiting(stopped), stopped


# --- La barre de persistance (option B, Vincent 2026-08-16) -----------


def _readable_cohort(n=12):
    """Un terme lisible (n >= 8 par côté) mais SOUS la barre N de 16."""
    return {"cohorts": {"c": _cohort(
        {"détection": 0.9}, {"null": _n(n), "raw": _n(n)})}}


def _read(term="détection", sign="+", readable=True, n_to=12, cohort="c"):
    return {"term": term, "sign": sign, "readable": readable,
            "n_from": n_to, "n_to": n_to, "cohort": cohort}


def test_a_readable_term_below_the_bar_does_not_propose():
    """Lisible n'est plus suffisant : sans persistance ni N >= 16, le
    terme se re-lit dimanche prochain au lieu de motiver un bump."""
    out = opt.propose(_readable_cohort(12), "", "2026-08-16", reads=[])
    assert out["proposal"] is None
    assert "BARRE DE PERSISTANCE" in out["why"]
    assert out["persistence"]["passed"] is False
    assert out["persistence"]["streak"] == 1


def test_three_consecutive_readable_reads_pass_the_bar():
    reads = [_read(), _read()]          # deux dimanches antérieurs
    out = opt.propose(_readable_cohort(12), "", "2026-08-16", reads=reads)
    assert out["proposal"] is not None
    assert out["persistence"]["streak"] == 3


def test_sixteen_per_side_passes_without_any_history():
    out = opt.propose(_readable_cohort(16), "", "2026-08-16", reads=[])
    assert out["proposal"] is not None
    assert out["persistence"]["passed"] is True


def test_a_sign_flip_resets_the_streak():
    """Le compteur se dérive du journal : un dimanche où le signe a
    changé casse la série, il ne se « pardonne » pas."""
    reads = [_read(sign="+"), _read(sign="-")]
    out = opt.propose(_readable_cohort(12), "", "2026-08-16", reads=reads)
    assert out["proposal"] is None
    assert out["persistence"]["streak"] == 1


def test_an_unreadable_prior_read_breaks_the_streak():
    reads = [_read(), _read(readable=False)]
    out = opt.propose(_readable_cohort(12), "", "2026-08-16", reads=reads)
    assert out["persistence"]["streak"] == 1


def test_the_bar_levels_are_vincents_option_b():
    """2026-08-16, « Ok go avec B » : 3 lectures OU N >= 16 par côté.
    Un bump de ces niveaux est un arbitrage, jamais une dérive."""
    assert opt.PERSIST_READS == 3
    assert opt.PERSIST_N == 16


# --- Le journal immuable des lectures et l'alerte de stagnation -------


def test_every_run_journals_a_read_even_when_nothing_is_readable(tmp_path):
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    rc = opt.main(["--journal", str(journal),
                   "--briefs", str(tmp_path / "briefs"),
                   "--today", "2026-08-16",
                   "--ruleset", str(tmp_path / "x")])
    assert rc == 0
    reads = opt.load_reads(tmp_path / "stage7_reads.jsonl")
    assert len(reads) == 1
    assert reads[0]["readable"] is False
    assert reads[0]["day"] == "2026-08-16"


def test_the_reads_journal_accumulates_and_defaults_beside_the_cards(
        tmp_path):
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    for day in ("2026-08-16", "2026-08-23"):
        opt.main(["--journal", str(journal),
                  "--briefs", str(tmp_path / "briefs"),
                  "--today", day, "--ruleset", str(tmp_path / "x")])
    reads = opt.load_reads(tmp_path / "stage7_reads.jsonl")
    assert [r["day"] for r in reads] == ["2026-08-16", "2026-08-23"]


def test_a_stalled_floor_is_an_alert_not_a_silence(tmp_path):
    """Verrou (c) du comex : rien de lisible ET un N qui ne progresse
    pas sur deux lectures = une ligne d'alerte dans le rapport."""
    assert opt.stalled([_read(readable=False, n_to=4),
                        _read(readable=False, n_to=4)], 4, False) is True
    assert opt.stalled([_read(readable=False, n_to=2),
                        _read(readable=False, n_to=4)], 6, False) is False
    assert opt.stalled([_read(), _read()], 12, True) is False
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    briefs = tmp_path / "briefs"
    for day in ("2026-08-16", "2026-08-23", "2026-08-30"):
        opt.main(["--journal", str(journal), "--briefs", str(briefs),
                  "--today", day, "--ruleset", str(tmp_path / "x")])
    text = (briefs / "2026-08-30-stage7.md").read_text(encoding="utf-8")
    assert "ALERTE — le N ne progresse plus" in text


def test_the_report_names_the_p3_invariant_when_it_proposes():
    out = opt.propose(_readable_cohort(20), "", "2026-08-16", reads=[])
    text = opt.render(out, "2026-08-16")
    assert "invariant P3" in text
    assert "UN SEUL" in text and "candidat actif" in text


def test_a_reads_journal_write_failure_exits_non_zero(tmp_path):
    """Finding [Q1/Q3] du gate : le journal des lectures est la SEULE
    source du compteur de persistance — une panne d'écriture durable le
    rendait muet en vert. La panne est écrite DANS le rapport (le canal
    surveillé) et le run sort en erreur."""
    journal = tmp_path / "empty.jsonl"
    journal.write_text("", encoding="utf-8")
    briefs = tmp_path / "briefs"
    bad_reads = tmp_path / "reads-as-dir"
    bad_reads.mkdir()                    # open(dir, "a") -> OSError
    rc = opt.main(["--journal", str(journal), "--briefs", str(briefs),
                   "--today", "2026-08-16", "--reads", str(bad_reads),
                   "--ruleset", str(tmp_path / "x")])
    assert rc == 1
    text = (briefs / "2026-08-16-stage7.md").read_text(encoding="utf-8")
    assert "PANNE — la lecture du jour n'a PAS été journalisée" in text


# --- Indépendance des fills (disclosure, Risk 2026-08-16) -------------


def _n_eff(n, n_effectif):
    return {"n": n, "mean": 0.0, "n_effectif": n_effectif, "n_date": n}


def test_effective_ns_are_read_from_the_levels_disclosure():
    cohort = _cohort({"détection": 0.9},
                     {"null": _n_eff(20, 5), "raw": _n_eff(20, 20)})
    assert opt._term_effective_ns(cohort, "détection") == (5, 20)


def test_an_unknown_term_has_no_effective_n():
    assert opt._term_effective_ns(_cohort({}, {}), "détection") == (0, 0)


def test_the_persistence_disclosure_never_changes_whether_the_bar_passes():
    """Même avec un n effectif très inférieur au n nominal, la barre
    reste tranchée sur le N NOMINAL — passer au n effectif serait un
    seuil plus strict que Vincent n'a pas arbitré (clause 2026-08-12)."""
    cohort = {"cohorts": {"c": _cohort(
        {"détection": 0.9},
        {"null": _n_eff(16, 2), "raw": _n_eff(16, 2)})}}
    out = opt.propose(cohort, "", "2026-08-16", reads=[])
    assert out["proposal"] is not None            # N nominal >= 16 : passe
    assert out["persistence"]["n_from_effectif"] == 2
    assert out["persistence"]["n_to_effectif"] == 2
    text = opt.render(out, "2026-08-16")
    assert "n indépendant (disclosure, Risk 2026-08-16)" in text
    assert "2/2 contre 16/16 nominal" in text


def test_the_disclosure_also_renders_when_the_bar_is_not_met():
    cohort = {"cohorts": {"c": _cohort(
        {"détection": 0.9},
        {"null": _n_eff(12, 3), "raw": _n_eff(12, 3)})}}
    out = opt.propose(cohort, "", "2026-08-16", reads=[])
    assert out["proposal"] is None
    text = opt.render(out, "2026-08-16")
    assert "n indépendant (disclosure, Risk 2026-08-16)" in text
    assert "3/3 contre 12/12 nominal" in text


def test_a_ruleset_bump_breaks_the_persistence_streak():
    """Risk, comex 2026-08-16 (4/4) : « stratifier par version de
    ruleset est OBLIGATOIRE, le tampon [changelog] ne suffit pas — la
    persistance 3-dimanches comparerait deux populations si un bump
    démarre entre-temps. » Deux lectures dominicales lisibles, même
    terme, même signe, mais une COHORTE différente (bump de ruleset
    entre les deux) : la série NE continue PAS."""
    reads = [_read(cohort="intraday-2.7"), _read(cohort="intraday-2.7")]
    cohort = {"cohorts": {"intraday-2.8": _cohort(
        {"détection": 0.9}, {"null": _n(12), "raw": _n(12)})}}
    out = opt.propose(cohort, "", "2026-08-16", reads=reads)
    assert out["persistence"]["streak"] == 1, (
        "le bump de ruleset doit casser la série, pas la continuer sur "
        "une population différente")


def test_persistence_streak_requires_the_same_cohort_directly():
    assert opt.persistence_streak(
        [_read(cohort="intraday-2.7")], "détection", 0.9,
        cohort="intraday-2.8") == 1
    assert opt.persistence_streak(
        [_read(cohort="intraday-2.8")], "détection", 0.9,
        cohort="intraday-2.8") == 2


def test_a_none_cohort_is_not_a_wildcard():
    """Les lectures écrites avant ce correctif n'ont pas de `cohort` :
    elles ne doivent matcher NI entre elles par accident de None==None
    dans un sens dangereux, NI une cohorte nommée — seulement se
    comporter comme une rupture propre si le contexte a changé."""
    old_read = {"term": "détection", "sign": "+", "readable": True,
               "n_from": 12, "n_to": 12}          # pas de clé "cohort"
    assert opt.persistence_streak(
        [old_read], "détection", 0.9, cohort="intraday-2.8") == 1


def test_the_journaled_read_carries_its_cohort(tmp_path):
    """La ligne de stage7_reads.jsonl porte déjà `cohort` (best[0]) —
    ce correctif ne fait QUE la lire enfin dans le compteur de
    persistance, il n'ajoute aucun nouveau champ au journal."""
    journal = tmp_path / "cards.jsonl"
    journal.write_text("\n".join([
        json.dumps({"event": "emitted", "card": {
            "card_id": f"c{i}", "asset": "BTC", "ruleset": "intraday-2.9",
            "context": {"arm": "raw" if i % 2 else "null",
                        "family": "t3"}}})
        for i in range(20)] + [
        json.dumps({"event": "resolved", "card_id": f"c{i}",
                   "ts": "2026-08-16T00:00:00Z", "r": 1.0})
        for i in range(20)]), encoding="utf-8")
    briefs = tmp_path / "briefs"
    reads_path = tmp_path / "reads.jsonl"
    rc = opt.main(["--journal", str(journal), "--briefs", str(briefs),
                   "--today", "2026-08-16", "--reads", str(reads_path),
                   "--ruleset", str(tmp_path / "x")])
    assert rc == 0
    lines = [json.loads(ln) for ln in
            reads_path.read_text(encoding="utf-8").splitlines() if ln]
    assert lines[0]["cohort"] == "intraday-2.9"
