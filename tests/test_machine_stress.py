"""La batterie de stress S2 — elle peut TUER, elle ne peut jamais CONFIRMER.

Tout ici tourne sur des fixtures SYNTHÉTIQUES : le mandat qui a construit la
batterie lui interdit de s'exécuter sur la moindre donnée réelle, et la
batterie n'est de toute façon calibrée sur aucun mort connu (H1/H2/H-R1 sont
des contrôles diagnostiques différés, jamais une cible — MACHINE-V2 §7.4).

Les seuils testés ici sont ceux du gabarit §S2.6. Les scénarios sont
construits pour franchir chaque kill d'un côté PUIS de l'autre : un test qui
ne vérifie que le déclenchement ne distingue pas un kill d'un `return True`.
"""
import dataclasses
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.machine import stress   # noqa: E402

CAND = stress.Candidate(
    name="M2-C1", sha_bundle="deadbeefdeadbeef",
    frozen_params={"oi_z": 2.0, "lookback_bars": 30},
    placebo_spec="z-score d'OI permuté par coin, seed 20260901 — figé à T0")


def healthy(v):
    """Le candidat qui survit à TOUT — la ligne de base que chaque test
    dégrade sur un seul axe. Sans elle, un kill qui se déclenche toujours
    passerait pour un kill qui marche."""
    out = {}
    for a in v.arms:
        if a == stress.CANDIDATE:
            out[a] = stress.Arm(r_an=120.0, calmar_robuste=0.90, n_trades=90,
                                per_coin_r_an={"BTC": 60.0, "ETH": 40.0,
                                               "SOL": 20.0})
        elif a == stress.PLACEBO:
            out[a] = stress.Arm(r_an=20.0, calmar_robuste=0.40, n_trades=88)
        else:
            out[a] = stress.Arm(r_an=30.0, calmar_robuste=0.50, n_trades=70)
    return out


def degrade(check, **kw):
    """Un `measure` sain partout, sauf pour le variant d'UN kill."""
    def measure(v):
        arms = healthy(v)
        if v.check == check:
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], **kw)
        return arms
    return measure


def run(measure, cand=CAND, **kw):
    """Le hash T0 est OBLIGATOIRE (objection 1) : ce helper le calcule sur
    les seuils réellement passés, comme le ferait un candidat dont la
    ligne prereg porte ce hash."""
    th = dict(stress.DEFAULT_THRESHOLDS)
    th.update(kw.pop("thresholds", None) or {})
    kw.setdefault("expect_thresholds_sha", stress.thresholds_sha(th))
    return stress.run_battery(cand, measure, thresholds=th, **kw)


# ------------------------------------------------------- la ligne de base

def test_a_healthy_candidate_passes_with_no_kill():
    rep = run(healthy)
    assert rep["verdict"] == "PASS"
    assert rep["kills"] == []
    assert set(rep["checks"]) == set(stress.KILLS)


def test_pass_is_written_as_an_absence_of_objection_never_as_evidence():
    """§S2.1/§6.4 : sur fenêtres brûlées, survivre ne prouve rien. Le
    rapport doit le PORTER, parce que le prochain lecteur d'un
    `verdict: PASS` sera tenté de le citer comme demi-preuve."""
    rep = run(healthy)
    assert "ABSENCE OF OBJECTION" in rep["reading"].upper()
    assert "post-T0" in rep["reading"]


# ------------------------------------------------------ K-S2a friction

def test_k_s2a_kills_when_doubled_costs_take_r_an_to_zero():
    rep = run(degrade("K-S2a", r_an=-3.0))
    assert rep["kills"] == ["K-S2a"]
    assert rep["verdict"] == "KILL"


def test_k_s2a_kills_at_exactly_zero_because_the_rule_says_r_an_le_zero():
    assert run(degrade("K-S2a", r_an=0.0))["kills"] == ["K-S2a"]


def test_k_s2a_asks_for_the_doubled_costs_and_not_something_else():
    seen = []

    def measure(v):
        seen.append(v)
        return healthy(v)
    run(measure)
    (v,) = [v for v in seen if v.check == "K-S2a"]
    assert v.cost_mult == 2.0


# ------------------------------------------------------ K-S2b exécution

def test_k_s2b_kills_when_the_margin_over_a_witness_disappears():
    """§S1.6 exige de battre les DEUX témoins ; perdre la marge sur UN
    seul suffit donc à retirer la condition sous laquelle le candidat a
    été gelé."""
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2b":
            arms[stress.T_BH] = stress.Arm(r_an=30.0, calmar_robuste=0.88)
        return arms
    rep = run(measure)
    assert rep["kills"] == ["K-S2b"]
    assert rep["checks"]["K-S2b"]["measured"]["margin_lost_over"] == \
        [stress.T_BH]


def test_k_s2b_treats_an_exact_tie_at_the_margin_as_not_beaten():
    """« égalité = non battu » (M1 §4.3, repris §S1.6).

    Valeurs choisies EXACTES en binaire (1.0 − 0.75 = 0.25 au bit près) :
    la règle testée est la règle, pas l'arrondi flottant."""
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2b":
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], calmar_robuste=1.0)
            arms[stress.TWIN] = stress.Arm(r_an=30.0, calmar_robuste=0.75)
            arms[stress.T_BH] = stress.Arm(r_an=30.0, calmar_robuste=0.0)
        return arms
    rep = run(measure, thresholds={"witness_margin_calmar": 0.25})
    assert rep["kills"] == ["K-S2b"]
    assert rep["checks"]["K-S2b"]["measured"]["witnesses"][
        stress.TWIN]["delta"] == 0.25


def test_the_decimal_tie_is_not_beaten_where_float_would_say_it_is():
    """OBJECTION 4b. En binaire, 0.90 - 0.85 vaut 0.05000000000000004 > 0.05
    et la règle gelée « égalité = non battu » tombait exactement à la
    frontière qu'elle définit. La correction n'est PAS un epsilon — ce
    serait un seuil absent de la spec gelée — mais une comparaison
    DÉCIMALE EXACTE : Decimal('0.90') - Decimal('0.85') == Decimal('0.05'),
    donc égalité, donc non battu, donc KILL."""
    assert (0.90 - 0.85) > 0.05                  # le piège flottant, tel quel
    assert stress._beats(0.90, 0.85, 0.05) is False   # la règle, exacte

    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2b":
            arms[stress.TWIN] = stress.Arm(r_an=30.0, calmar_robuste=0.85)
        return arms
    assert run(measure)["kills"] == ["K-S2b"]


def test_the_decimal_comparison_still_lets_a_real_margin_through():
    """La correction ne durcit rien : au-delà de la marge, on bat."""
    assert stress._beats(0.91, 0.85, 0.05) is True
    assert stress._beats(0.90, 0.85, 0.049) is True


def test_the_placebo_tie_is_also_exact():
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2c":
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], calmar_robuste=0.90)
            arms[stress.PLACEBO] = stress.Arm(r_an=20.0, calmar_robuste=0.85)
        return arms
    assert run(measure)["kills"] == ["K-S2c"]


def test_k_s2b_delays_entry_by_one_bar_and_asks_for_the_worst_fill():
    seen = []

    def measure(v):
        seen.append(v)
        return healthy(v)
    run(measure)
    (v,) = [v for v in seen if v.check == "K-S2b"]
    assert v.entry_delay_bars == 1 and v.worst_fill is True
    assert set(v.arms) == {stress.CANDIDATE, stress.TWIN, stress.T_BH}


# -------------------------------------------------------- K-S2c placebo

def test_k_s2c_kills_when_the_placebo_comes_within_the_margin():
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2c":
            arms[stress.PLACEBO] = stress.Arm(r_an=20.0, calmar_robuste=0.87)
        return arms
    assert run(measure)["kills"] == ["K-S2c"]


def test_k_s2c_kills_when_the_placebo_is_outright_better():
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2c":
            arms[stress.PLACEBO] = stress.Arm(r_an=200.0, calmar_robuste=1.4)
        return arms
    rep = run(measure)
    assert rep["kills"] == ["K-S2c"]
    assert rep["checks"]["K-S2c"]["measured"]["delta"] < 0


def test_k_s2c_records_the_placebo_that_was_declared_at_freeze():
    """Le placebo est DÉFINI AU GEL. Le rapport doit dire lequel, sinon
    « le placebo n'a rien donné » n'est vérifiable par personne."""
    rep = run(healthy)
    assert rep["checks"]["K-S2c"]["placebo_spec"] == CAND.placebo_spec


def test_the_battery_refuses_a_candidate_with_no_declared_placebo():
    cand = dataclasses.replace(CAND, placebo_spec="")
    with pytest.raises(stress.StressRefusal) as e:
        run(healthy, cand=cand)
    assert "DEFINED AT FREEZE" in str(e.value).upper()


# -------------------------------------------------- K-S2d concentration

def test_k_s2d_kills_when_dropping_the_best_coin_flips_the_sign():
    def measure(v):
        arms = healthy(v)
        if v.drop_coins:
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], r_an=-12.0)
        return arms
    rep = run(measure)
    assert rep["kills"] == ["K-S2d"]
    assert rep["checks"]["K-S2d"]["measured"]["best_coin"] == "BTC"


def test_k_s2d_does_not_kill_on_a_mere_drop_that_keeps_the_sign():
    """La règle est un CHANGEMENT DE SIGNE, pas une baisse. Un candidat
    dont le meilleur coin porte la moitié du R reste vivant — c'est
    K-S2d tel qu'écrit, et l'élargir serait durcir un gate gelé."""
    def measure(v):
        arms = healthy(v)
        if v.drop_coins:
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], r_an=1.0)
        return arms
    assert run(measure)["kills"] == []


def test_the_battery_picks_the_coin_to_drop_itself():
    """Laisser l'appelant nommer le coin après avoir vu le résultat est
    exactement la façon dont ce check se contourne."""
    seen = []

    def measure(v):
        seen.append(v)
        return healthy(v)
    run(measure)
    (v,) = [v for v in seen if v.drop_coins]
    assert v.drop_coins == ("BTC",)


def test_k_s2d_refuses_when_the_per_coin_breakdown_is_absent():
    def measure(v):
        arms = healthy(v)
        arms[stress.CANDIDATE] = dataclasses.replace(
            arms[stress.CANDIDATE], per_coin_r_an=None)
        return arms
    with pytest.raises(stress.StressRefusal) as e:
        run(measure)
    assert "per-coin" in str(e.value)


# ----------------------------------------------------- K-S2e fragilité

def test_k_s2e_kills_when_more_than_half_a_neighbourhood_is_dead():
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2e":
            (key, val), = v.param_overrides
            if key == "oi_z" and val != 2.0:
                arms[stress.CANDIDATE] = dataclasses.replace(
                    arms[stress.CANDIDATE],
                    r_an=120.0 if val == 2.2 else -1.0)
        return arms
    rep = run(measure)
    assert rep["kills"] == ["K-S2e"]
    assert rep["checks"]["K-S2e"]["measured"]["fragile_params"] == ["oi_z"]


def test_k_s2e_does_not_kill_at_exactly_half_the_rule_says_strictly_more():
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2e":
            (key, val), = v.param_overrides
            if key == "oi_z" and val < 2.0:          # 2 points sur 4
                arms[stress.CANDIDATE] = dataclasses.replace(
                    arms[stress.CANDIDATE], r_an=-1.0)
        return arms
    rep = run(measure)
    assert rep["kills"] == []
    assert rep["checks"]["K-S2e"]["measured"]["per_param"]["oi_z"][
        "dead_share"] == 0.5


def test_k_s2e_is_per_parameter_and_never_pooled():
    """UN seuil en lame de couteau tue, même noyé dans des voisins
    robustes. Mettre en commun laisserait un paramètre large diluer
    exactement le défaut que le check nomme."""
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2e":
            (key, val), = v.param_overrides
            if key == "lookback_bars":
                arms[stress.CANDIDATE] = dataclasses.replace(
                    arms[stress.CANDIDATE], r_an=-1.0)
        return arms
    rep = run(measure)
    m = rep["checks"]["K-S2e"]["measured"]
    assert rep["kills"] == ["K-S2e"]
    assert m["fragile_params"] == ["lookback_bars"]
    assert m["pooled_dead_share"] == 0.5          # à lui seul, ne tuerait pas


def test_an_integer_threshold_is_perturbed_to_integers():
    """Servir 24,0 bougies à un moteur mesurerait son arrondi, pas le
    plateau du candidat."""
    assert stress.neighborhood(30, 0.20, 4) == [24, 27, 33, 36]


def test_a_float_threshold_keeps_its_grid():
    got = stress.neighborhood(2.0, 0.20, 4)
    assert got == pytest.approx([1.6, 1.8, 2.2, 2.4])


def test_the_grid_is_symmetric_and_excludes_the_frozen_value():
    for pts in (2, 4, 6):
        g = stress.neighborhood(100.0, 0.20, pts)
        assert len(g) == pts and 100.0 not in g
        assert g[0] == pytest.approx(80.0) and g[-1] == pytest.approx(120.0)


def test_an_odd_grid_is_refused_because_it_would_not_be_symmetric():
    with pytest.raises(stress.StressRefusal):
        stress.neighborhood(2.0, 0.2, 3)


def test_a_threshold_whose_neighbourhood_collapses_is_a_refusal_not_a_pass():
    """UN SEUIL ENTIER PETIT EST UN PIÈGE : ±20 % autour de 1 arrondit à 1
    partout, le voisinage est vide, et K-S2e passerait sans avoir mesuré
    quoi que ce soit. Un check qui NE PEUT PAS échouer ne doit jamais être
    consigné comme un check qui n'a pas échoué."""
    assert stress.neighborhood(1, 0.20, 4) == []
    cand = dataclasses.replace(CAND, frozen_params={"persist_n": 1})
    with pytest.raises(stress.StressRefusal) as e:
        run(healthy, cand=cand)
    assert "persist_n" in str(e.value)


def test_a_candidate_with_no_frozen_threshold_is_refused():
    cand = dataclasses.replace(CAND, frozen_params={})
    with pytest.raises(stress.StressRefusal) as e:
        run(healthy, cand=cand)
    assert "K-S2e" in str(e.value)


def test_a_candidate_whose_thresholds_are_all_non_numeric_is_refused():
    cand = dataclasses.replace(CAND, frozen_params={"side": "long"})
    with pytest.raises(stress.StressRefusal):
        run(healthy, cand=cand)


# ------------------------------------------- les diagnostics ne tuent pas

def test_a_catastrophic_diagnostic_cannot_flip_the_verdict():
    """§S2.6, dernier point : « rapporte sans tuer ». Le verdict se lit
    dans `kills` et nulle part ailleurs."""
    cand = dataclasses.replace(
        CAND, subperiods=(("2024H2", 0, 1), ("2025H1", 1, 2)),
        top_n_grid=(15, 40), funding_shocks=(3.0,),
        cross_venues=("binance",))

    def measure(v):
        arms = healthy(v)
        if v.check == "diagnostic":
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], r_an=-9999.0, calmar_robuste=-5.0)
        return arms
    rep = run(measure, cand=cand)
    assert rep["verdict"] == "PASS" and rep["kills"] == []
    assert rep["diagnostics"]["subperiods"]["2024H2"]["R_an"] == -9999.0
    assert rep["diagnostics"]["top_n_sensitivity"]["15"]["R_an"] == -9999.0
    assert rep["diagnostics"]["funding_shock"]["3.0"]["R_an"] == -9999.0
    assert rep["diagnostics"]["cross_venue_transfer"]["binance"]["R_an"] \
        == -9999.0


def test_the_diagnostics_declare_their_own_low_power():
    """Un tableau de sous-périodes sans cette phrase se lit comme une
    preuve de robustesse — y compris par celui qui l'a produit."""
    rep = run(healthy)
    note = rep["diagnostics"]["_note"]
    assert "REPORTS WITHOUT KILLING" in note.upper()
    assert "low power" in note.lower()


def test_diagnostics_can_be_switched_off_without_touching_the_kills():
    rep = run(healthy, diagnostics=False)
    assert "diagnostics" not in rep and rep["verdict"] == "PASS"


# ----------------------------------------------- seuils gelés et rapport

def test_the_t0_threshold_hash_is_MANDATORY_not_optional():
    """§S2.6 : « seuils instanciés ET HASHÉS à T0, AVANT exécution ». Un
    paramètre optionnel rend l'invariant optionnel, donc nul — il n'existe
    aucune façon d'appeler la batterie sans déclarer le gel auquel on
    prétend appartenir."""
    with pytest.raises(TypeError):
        stress.run_battery(CAND, healthy)            # pas de hash = refus
    with pytest.raises(stress.StressRefusal) as e:
        stress.run_battery(CAND, healthy, expect_thresholds_sha="")
    assert "hashed at T0" in str(e.value) or "HASHED at T0" in str(e.value)


def test_a_threshold_mismatch_refuses_the_run():
    good = stress.thresholds_sha(stress.DEFAULT_THRESHOLDS)
    with pytest.raises(stress.StressRefusal) as e:
        stress.run_battery(CAND, healthy, thresholds={"cost_mult": 1.1},
                           expect_thresholds_sha=good)
    assert "10/19" in str(e.value)


def test_hardening_a_threshold_is_allowed_and_shows_up_in_the_report():
    """§3, dernier paragraphe : durcir librement, assouplir seulement avec
    une justification écrite. Le rapport porte les seuils RÉELLEMENT
    utilisés — il ne peut pas revendiquer ceux du gabarit."""
    rep = run(healthy, thresholds={"witness_margin_calmar": 0.30})
    assert rep["thresholds"]["witness_margin_calmar"] == 0.30
    assert rep["thresholds_sha"] != stress.thresholds_sha(
        stress.DEFAULT_THRESHOLDS)


def test_the_report_hash_is_deterministic_and_content_bound():
    a, b = run(healthy), run(healthy)
    assert stress.report_sha256(a) == stress.report_sha256(b)
    c = dict(a, verdict="KILL")
    assert stress.report_sha256(c) != stress.report_sha256(a)


def test_a_candidate_without_its_bundle_hash_is_not_a_candidate():
    cand = dataclasses.replace(CAND, sha_bundle="")
    with pytest.raises(stress.StressRefusal):
        run(healthy, cand=cand)


def test_a_missing_witness_refuses_instead_of_letting_k_s2b_pass():
    def measure(v):
        arms = healthy(v)
        arms.pop(stress.T_BH, None)
        return arms
    with pytest.raises(stress.StressRefusal) as e:
        run(measure)
    assert "witness" in str(e.value) or "arm" in str(e.value)


def test_a_missing_calmar_refuses_instead_of_counting_as_a_low_calmar():
    """Un nombre absent et un nombre faible sont deux faits différents
    (R-05) ; les confondre déciderait un kill par accident."""
    def measure(v):
        arms = healthy(v)
        if v.check == "K-S2b":
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], calmar_robuste=None)
        return arms
    with pytest.raises(stress.StressRefusal) as e:
        run(measure)
    assert "Calmar_robuste" in str(e.value)


def test_all_five_kills_can_fire_at_once_and_all_are_reported():
    """Le rapport publie TOUTES les objections, pas la première : « le
    candidat est mort » et « le candidat est mort de cinq façons » ne
    disent pas la même chose au programme qui décide de son budget S1."""
    def measure(v):
        arms = healthy(v)
        arms[stress.CANDIDATE] = dataclasses.replace(
            arms[stress.CANDIDATE], r_an=-1.0, calmar_robuste=0.10)
        if v.check == "K-S2d" and not v.drop_coins:
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], r_an=5.0)
        return arms
    rep = run(measure)
    assert rep["kills"] == list(stress.KILLS)


# --------------------------------------------------------- structurel

def test_the_battery_imports_nothing_that_could_reach_data():
    """§1.1/§S2.4 : le harnais est versionné indépendamment du moteur
    golden-pinné, et une batterie qui saurait ouvrir un fichier pourrait
    lire Holdout-2 par accident. Les deux garanties sont STRUCTURELLES ou
    ne sont pas : vérifiées sur l'AST des imports, pas sur le texte du
    module — une docstring qui prononce « exp1 » n'est pas un import, et
    un test qui les confond est un test qu'on apprend à contourner.
    """
    import ast
    src = (ROOT / "src" / "openinterests" / "research" / "machine"
           / "stress.py").read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    # Liste FERMÉE et volontairement courte : que du stdlib pur calcul.
    # `decimal` est arrivé avec la comparaison exacte (objection 4b) — il
    # ne sait pas plus ouvrir un fichier que `hashlib`.
    assert imported == {"__future__", "dataclasses", "decimal", "hashlib",
                        "json"}, imported
    called = {n.func.id for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "open" not in called


def test_a_declared_transfer_venue_actually_produces_a_diagnostic():
    """OBJECTION 4a. `cross_venue=True` ne produisait RIEN : une option qui
    ne fait rien est un mensonge d'API. Les venues sont désormais NOMMÉES,
    et chacune donne son variant."""
    seen = []

    def measure(v):
        seen.append(v)
        return healthy(v)
    cand = dataclasses.replace(CAND, cross_venues=("binance", "bybit"))
    rep = run(measure, cand=cand)
    assert set(rep["diagnostics"]["cross_venue_transfer"]) == {"binance",
                                                               "bybit"}
    assert {v.venue for v in seen if v.venue} == {"binance", "bybit"}


def test_no_declared_venue_says_so_instead_of_staying_silent():
    rep = run(healthy)
    assert "no transfer venue declared" in \
        rep["diagnostics"]["cross_venue_transfer"]


def test_the_transfer_diagnostic_cannot_kill():
    def measure(v):
        arms = healthy(v)
        if v.venue:
            arms[stress.CANDIDATE] = dataclasses.replace(
                arms[stress.CANDIDATE], r_an=-5000.0)
        return arms
    cand = dataclasses.replace(CAND, cross_venues=("binance",))
    assert run(measure, cand=cand)["verdict"] == "PASS"
