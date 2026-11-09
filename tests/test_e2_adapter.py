"""L'adaptateur exp1 — conformité, fail-closed, reproductibilité.

Tests d'acceptation du mandat E2, à passer AVANT tout diagnostic publié.
Ils tournent sur l'archive réelle `data/hl/` (lecture seule) et sur les
seules fenêtres brûlées autorisées ; **aucune donnée remise aux calculs de
ces runs ne provient de Holdout-2** — c'est l'objet d'un test. Affirmation
bornée à dessein : elle porte sur les séries remises aux consommateurs du
chemin corrigé, jamais sur la fenêtre « en général » (arbitrage Vincent,
`docs/history/machine/DATA-EPOCHS.md`).

L'archive est chargée une fois pour toute la session (mémoïsation dans
l'adaptateur), donc le premier test paie ~10 s et les suivants sont
rapides.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

#: TOUTE CE MODULE EST LA VALIDATION HISTORIQUE. Il rejoue l'archive réelle
#: `data/hl/` à travers le moteur de recherche, et il pèse à lui seul
#: l'essentiel des vingt minutes du job de tests.
#:
#: Le marqueur ne le SAUTE pas : `pytest tests` le collecte comme avant. Il
#: le rend SÉPARABLE, pour que la CI puisse l'exécuter dans son propre
#: processus — une fois, et une seule. Le manifeste
#: `tests/HISTORICAL-MANIFEST.json` nomme ce module et la fermeture
#: transitive de ses imports ; un test vérifie que les deux surfaces
#: s'accordent.
pytestmark = pytest.mark.historical

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.exp1 import run as RUN            # noqa: E402
from openinterests.research.exp1 import signals as SIG        # noqa: E402
from openinterests.research.machine import exp1_adapter as A  # noqa: E402
from openinterests.research.machine import stress             # noqa: E402

BASE = stress.Variant("baseline", arms=(stress.CANDIDATE,))


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------- (1) PARITÉ

def test_the_entry_loop_reproduces_run_entries_exactly():
    """LA JUSTIFICATION DE LA SEULE RÉEXPRESSION DU MODULE. Comparé en
    `bound=False`, parce que la boucle historique tournait sur des séries
    NON tronquées ; les runs publiés, eux, sont bornés (manifeste §8.2).
    `_entries_for` n'est pas une copie non vérifiée de `run._entries` :
    il en reproduit la
    sortie tuple pour tuple, pour les trois familles d'entrées. S'il dérive
    un jour du chemin historique, ce test rougit avant qu'un diagnostic ne
    soit publié."""
    hist, _, _ = RUN._entries(RUN.RESEARCH, 25)
    for h, fn, forced in (("H1", SIG.h1_signal, SIG.H1["expiry"]),
                          ("H2", SIG.h2_signal, SIG.H2["expiry"])):
        ref = sorted((c, eb, s, r) for hh, c, eb, s, r in hist if hh == h)
        mine = sorted(A._entries_for(fn, forced, RUN.RESEARCH, 25,
                                     bound=False))
        assert mine == ref, h
        assert len(ref) > 500, h          # la population historique publiée
    c0ref = sorted((c, eb, s, r) for hh, c, eb, s, r in hist if hh == "C0")
    c0mine = sorted(A._entries_for(
        lambda cs, i, ctx: SIG.c0_signal(ctx), 0, RUN.RESEARCH, 25,
        bound=False))
    assert c0mine == c0ref


def test_hr1_and_tbh_populations_match_the_committed_E2_C2_readout():
    """PARITÉ DE POPULATION, sous bornage.

    Les MÉTRIQUES ne sont plus reproductibles au centième, et c'est un
    constat, pas un échec : `E2-C2-readout.json` a été calculé sur des
    séries NON tronquées et a donc lui-même lu la première barre de
    Holdout-2 (7 sorties à 1780272000). Le run publié est borné, ces 7
    sorties se closent une barre plus tôt, et `R_an` passe de -176,93 à
    -183,94. Le verdict historique Exp2 n'est ni touché ni rediscuté
    (hors périmètre) ; l'écart est publié dans READOUT.md.
    """
    readout = json.loads(
        (ROOT / "docs" / "history" / "v5"
         / "E2-C2-readout.json").read_text())["pessimistic"]
    arms = A.Exp1Measure("HR1")(stress.Variant(
        "baseline", arms=(stress.CANDIDATE, stress.T_BH)))
    assert arms[stress.CANDIDATE].n_trades == readout["HR1"]["n_positions"]
    assert arms[stress.T_BH].n_trades == readout["TBH"]["n_positions"]


def test_h1_h2_populations_match_the_committed_C2_readout():
    """Les POPULATIONS de H1/H2 sont celles du readout C2. Les métriques,
    elles, ne peuvent pas l'être — voir le test suivant, qui explique
    pourquoi et le démontre."""
    readout = json.loads(
        (ROOT / "docs" / "history" / "v5" / "C2-research-readout.json").read_text())
    for ctl in ("H1", "H2"):
        arm = A.Exp1Measure(ctl)(BASE)[stress.CANDIDATE]
        assert arm.n_trades == readout["pessimistic"]["intrabar"][ctl][
            "n_trades"], ctl


def test_the_C2_readout_predates_the_funding_backfill_and_that_explains_it():
    """LE CONSTAT LE PLUS IMPORTANT D'E2-C, ET IL EST DÉFAVORABLE.

    `C2-research-readout.json` (commit 21af5a0) a été produit AVANT
    `781f82b archive: funding backfill complete`. À cette date
    `data/hl/funding.jsonl.gz` N'EXISTAIT PAS : le readout Exp1 a été
    calculé avec ZÉRO funding. Rejouer le chemin historique avec l'archive
    de funding de l'époque (vide) reproduit le readout AU CENTIÈME ; le
    rejouer avec l'archive complète d'aujourd'hui donne des R_an plus
    négatifs, parce que les positions paient désormais leur funding.

    L'adaptateur est donc en parité EXACTE avec le chemin historique ; ce
    qui a bougé, c'est le substrat. Le sens du verdict Exp1 n'est pas
    affecté (H1/H2 étaient tués, ils le sont davantage), mais un artefact
    committé porte des chiffres que son propre code ne reproduit plus.
    """
    from openinterests.research.exp1 import data as D
    from openinterests.research.exp1 import stats as S
    from openinterests.research.exp1.engine import (MODELS, resolve_trade,
                                                    slip_for_rank)
    readout = json.loads(
        (ROOT / "docs" / "history" / "v5" / "C2-research-readout.json").read_text())
    entries, c4, _ = RUN._entries(RUN.RESEARCH, 25)
    m = MODELS["pessimistic"]
    for sm in ("intrabar", "close"):
        trs = []
        for h, coin, eb, side, rank in entries:
            if h != "H1":
                continue
            tr = resolve_trade(
                c4[coin], entry_bar=eb, side=side, stop_mult=2.5,
                exit_kind="donchian", exit_len=20, expiry=60,
                slip=slip_for_rank(rank, pessimistic=True),
                stop_slip=m["stop_slip"], fee_rt=m["fee"], stop_model=sm,
                funding=None)                    # l'archive de l'époque
            if tr:
                trs.append(tr)
        got = S.r_an(S.daily_series([t["marks"] for t in trs], *RUN.RESEARCH))
        assert round(got, 2) == readout["pessimistic"][sm]["H1"]["R_an"], sm
    # ...et le funding est bien présent aujourd'hui, donc l'écart est réel.
    assert len(D.load_funding()) >= 230


# --------------------------------------------- (2)(3) FENÊTRES, FAIL-CLOSED

@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_holdout_2_is_refused_for_every_control(ctl):
    """Holdout-2 reste SCELLÉ (MACHINE-V2 §1.2.3). Refus structurel, dans
    l'adaptateur, pour les trois contrôles."""
    v = stress.Variant("holdout", window=A.HOLDOUT2, arms=(stress.CANDIDATE,))
    with pytest.raises(A.AdapterRefusal) as e:
        A.Exp1Measure(ctl)(v)
    assert "SCELL" in str(e.value).upper()


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_a_window_merely_TOUCHING_holdout_2_is_refused(ctl):
    """Un débordement d'une seule seconde suffit : la garde teste le
    chevauchement, pas l'égalité."""
    v = stress.Variant("edge", window=(A.HOLDOUT2[0] - 3600,
                                       A.HOLDOUT2[0] + 3600),
                       arms=(stress.CANDIDATE,))
    with pytest.raises(A.AdapterRefusal):
        A.Exp1Measure(ctl)(v)


def test_h1_h2_cannot_read_research_2_and_hr1_cannot_read_research_1():
    """Chaque contrôle est enfermé dans SA fenêtre : la fenêtre de l'autre
    expérience est contaminée pour lui (interdiction déjà écrite dans
    `exp2.evaluate2`)."""
    for ctl, forbidden in (("H1", A.RESEARCH2), ("H2", A.RESEARCH2),
                           ("HR1", A.RESEARCH1)):
        v = stress.Variant("x", window=forbidden, arms=(stress.CANDIDATE,))
        with pytest.raises(A.AdapterRefusal) as e:
            A.Exp1Measure(ctl)(v)
        assert "allowlist" in str(e.value), ctl


def test_a_subperiod_inside_the_allowlist_is_accepted():
    """La garde ne doit pas interdire aussi le cas licite : une garde qui
    bloque tout est un autre bug."""
    w0, w1 = A.RESEARCH1
    mid = w0 + (w1 - w0) // 2
    m = A.Exp1Measure("H1")
    arm = m(stress.Variant("sub", window=(w0, mid),
                           arms=(stress.CANDIDATE,)))[stress.CANDIDATE]
    assert arm.n_trades > 0
    assert (w0, mid) in m.windows_read


def test_an_unknown_control_is_refused():
    with pytest.raises(A.AdapterRefusal):
        A.Exp1Measure("H3")


def test_windows_read_is_recorded_proof_not_a_declaration():
    m = A.Exp1Measure("H1")
    assert m.windows_read == []
    m(BASE)
    assert m.windows_read == [A.RESEARCH1]


# ------------------------------- (4) CHAQUE DIMENSION DE `Variant` AGIT

def _r(ctl, **kw):
    v = stress.Variant("v", arms=(stress.CANDIDATE,), **kw)
    return A.Exp1Measure(ctl)(v)[stress.CANDIDATE]


def test_cost_mult_changes_the_result():
    base, doubled = _r("H1"), _r("H1", cost_mult=2.0)
    assert doubled.r_an != base.r_an
    assert doubled.r_an < base.r_an, "doubler les coûts doit dégrader"


def test_entry_delay_changes_the_result():
    assert _r("H1", entry_delay_bars=1).r_an != _r("H1").r_an


def test_worst_fill_changes_the_result_and_is_not_cost_mult():
    """Deux leviers distincts : l'un frappe le fill, l'autre les frais.
    S'ils étaient confondus, K-S2a et K-S2b mesureraient la même chose."""
    wf, cm = _r("H1", worst_fill=True), _r("H1", cost_mult=2.0)
    assert wf.r_an != _r("H1").r_an
    assert wf.r_an != cm.r_an


def test_the_placebo_arm_really_differs_from_the_candidate_arm():
    """Le lag ne s'applique qu'à l'ARME placebo : l'arme candidate d'une
    variante placebo reste non perturbée, puisque K-S2c compare les deux."""
    arms = A.Exp1Measure("H1")(stress.Variant(
        "p", placebo=True, arms=(stress.CANDIDATE, stress.PLACEBO)))
    assert arms[stress.PLACEBO].r_an != arms[stress.CANDIDATE].r_an
    assert arms[stress.CANDIDATE].r_an == _r("H1").r_an


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_candidate_arm_of_a_placebo_variant_is_NEVER_lagged(ctl):
    """LE DÉFAUT QUI A INVALIDÉ LE PREMIER RAPPORT H-R1. La branche H-R1
    appliquait le lag à TOUTES les armes, candidate comprise : les deux
    arrivaient identiques, `delta` tombait à 0.000, et K-S2c « tuait » un
    artefact de code au lieu de mesurer un placebo. Vérifié pour les trois
    contrôles, pas seulement celui où le bug était visible."""
    m = A.Exp1Measure(ctl)
    arms = m(stress.Variant("p", placebo=True,
                            arms=(stress.CANDIDATE, stress.PLACEBO)))
    base = A.Exp1Measure(ctl)(BASE)[stress.CANDIDATE]
    assert arms[stress.CANDIDATE].r_an == base.r_an, "arme candidate décalée"
    assert arms[stress.PLACEBO].r_an != arms[stress.CANDIDATE].r_an


def test_a_placebo_variant_that_would_perturb_nothing_is_refused():
    """LE CHEMIN PERMISSIF SILENCIEUX, ATTRAPÉ PAR SON PROPRE TEST.
    `placebo=True` sans l'arme placebo ne perturbait RIEN, et rendait la
    baseline intacte — qui se serait lue comme un placebo mesuré."""
    with pytest.raises(A.AdapterRefusal) as e:
        _r("H1", placebo=True)
    assert "perturberait rien" in str(e.value)


def test_dropping_a_coin_changes_the_result_and_removes_only_its_positions():
    base = _r("H1")
    coin = max(base.per_coin_r_an, key=lambda c: base.per_coin_r_an[c])
    jack = _r("H1", drop_coins=(coin,))
    assert coin not in (jack.per_coin_r_an or {})
    assert jack.n_trades < base.n_trades
    # l'univers n'est PAS re-classé : les autres coins gardent leurs
    # positions, une par une (manifeste §5).
    assert set(jack.per_coin_r_an) == set(base.per_coin_r_an) - {coin}


def test_a_param_override_changes_the_result():
    assert _r("H1", param_overrides=(("d_in", 40),)).r_an != _r("H1").r_an


def test_top_n_changes_the_result():
    assert _r("H1", top_n=10).r_an != _r("H1").r_an


def test_a_subperiod_changes_the_result():
    w0, w1 = A.RESEARCH1
    sub = _r("H1", window=(w0, w0 + (w1 - w0) // 2))
    assert sub.n_trades < _r("H1").n_trades


def test_a_funding_shock_changes_the_result():
    """Et il doit vraiment traverser jusqu'au moteur : le funding est
    facturé heure par heure dans `resolve_trade`."""
    assert _r("H1", funding_shock=5.0).r_an != _r("H1").r_an


def test_a_cross_venue_request_is_refused_not_silently_ignored():
    """OBJECTION 4a d'E1, appliquée au réel : une option qui ne fait rien
    est un mensonge d'API. Ici elle ne peut RIEN faire — l'archive est HL
    seule — donc elle lève."""
    with pytest.raises(A.AdapterRefusal) as e:
        _r("H1", venue="binance")
    assert "Hyperliquid" in str(e.value)


def test_an_unknown_parameter_name_is_refused():
    with pytest.raises(A.AdapterRefusal) as e:
        _r("H1", param_overrides=(("inventé", 1),))
    assert "inconnu" in str(e.value)


def test_a_parameter_belonging_to_another_control_is_refused():
    """`z` est à H2 ; l'appliquer à H1 ne ferait rien du tout — donc ça
    lève, au lieu de mesurer un candidat non perturbé en croyant l'avoir
    perturbé."""
    with pytest.raises(A.AdapterRefusal) as e:
        _r("H1", param_overrides=(("z", 1.0),))
    assert "appartient à H2" in str(e.value)


def test_hr1_has_no_price_only_twin_and_says_so():
    v = stress.Variant("v", arms=(stress.TWIN,))
    with pytest.raises(A.AdapterRefusal) as e:
        A.Exp1Measure("HR1")(v)
    assert "jumeau prix-seul" in str(e.value)


def test_an_undefined_arm_is_refused():
    with pytest.raises(A.AdapterRefusal):
        A.Exp1Measure("H1")(stress.Variant("v", arms=("inventée",)))


def test_the_frozen_parameters_are_restored_even_when_the_body_raises():
    """Le context manager mute les dicts gelés EN PLACE. S'il ne les
    restaurait pas, un test suivant — ou pire, un diagnostic suivant —
    tournerait sur des paramètres silencieusement modifiés."""
    before = (dict(SIG.H1), dict(SIG.H2), SIG.SMA_REGIME)
    with pytest.raises(A.AdapterRefusal):
        with A._overridden("H1", {"d_in": 10, "inconnu": 1}):
            pass
    assert (dict(SIG.H1), dict(SIG.H2), SIG.SMA_REGIME) == before
    try:
        with A._overridden("H1", {"d_in": 10}):
            assert SIG.H1["d_in"] == 10
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert (dict(SIG.H1), dict(SIG.H2), SIG.SMA_REGIME) == before


# ---------------------------------- (5) AUCUNE SOURCE PROTÉGÉE MODIFIÉE

PROTECTED = ("docs/history/v5/LOOKS.jsonl", "docs/history/v5/M1-TRIALS.jsonl",
             "docs/history/PREREGISTRATIONS.jsonl", "docs/history/machine/REGISTRY.jsonl",
             "docs/history/machine/MACHINE-FACTS.jsonl",
             "docs/history/v5/C2-research-readout.json",
             "docs/history/v5/E2-C2-readout.json", "docs/history/v5/FREEZE.json",
             "docs/history/MACHINE-V2.md")


def test_running_the_adapter_touches_no_protected_source():
    """PREUVE PAR OCTETS. Un regard consommé en douce dans LOOKS.jsonl
    serait un regard volé au protocole gelé — et l'adaptateur n'appelle
    jamais `run.evaluate` ni `exp2.evaluate2` pour cette raison."""
    before = {p: _sha(ROOT / p) for p in PROTECTED}
    A.Exp1Measure("H1")(BASE)
    A.Exp1Measure("HR1")(stress.Variant("v", arms=(stress.CANDIDATE,)))
    after = {p: _sha(ROOT / p) for p in PROTECTED}
    assert after == before


def test_the_adapter_never_calls_the_look_consuming_runners():
    """Garantie STRUCTURELLE, sur l'AST : `run.evaluate` et
    `exp2.evaluate2` sont les deux seules fonctions qui écrivent dans
    LOOKS.jsonl."""
    import ast
    src = (ROOT / "src" / "openinterests" / "research" / "machine"
           / "exp1_adapter.py").read_text(encoding="utf-8")
    called = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            called.add(n.func.attr)
    assert "evaluate" not in called
    assert "evaluate2" not in called
    assert "_one_look" not in called and "_consume_look" not in called


# ------------------------------------------- (6) REPRODUCTIBILITÉ

def test_two_identical_runs_give_identical_numbers():
    a = A.Exp1Measure("H1")(BASE)[stress.CANDIDATE]
    b = A.Exp1Measure("H1")(BASE)[stress.CANDIDATE]
    assert (a.r_an, a.calmar_robuste, a.n_trades) == \
           (b.r_an, b.calmar_robuste, b.n_trades)


def test_the_candidate_bundle_says_it_is_a_diagnostic_not_a_freeze():
    """Il n'y a NI candidat NI T0 ici. Le champ `sha_bundle` ne doit pas
    pouvoir se lire comme un hash de gel."""
    for ctl in ("H1", "H2", "HR1"):
        cand = A.candidate_for(ctl)
        assert cand.name.startswith("E2-DIAG-")
        assert cand.sha_bundle.startswith("e2diag-")
        assert "manifeste" in cand.placebo_spec
        assert cand.cross_venues == ()


# --------------------------------- (6) REPRODUCTIBILITÉ DU RAPPORT

def _diag_script():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "e2_diagnostics", ROOT / "scripts" / "e2_diagnostics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_report_hash_covers_the_measurement_not_the_wall_clock():
    """Le hash a d'abord couvert `generated_at` : deux runs identiques
    rendaient deux hashes différents alors que TOUTES les valeurs mesurées
    étaient identiques — le hash ne pouvait donc pas témoigner de la
    reproductibilité, sa seule raison d'être."""
    mod = _diag_script()
    a = {"verdict": "KILL", "kills": ["K-S2a"],
         "e2": {"control": "H1", "generated_at": "2026-09-01T00:00:00+00:00"}}
    b = {"verdict": "KILL", "kills": ["K-S2a"],
         "e2": {"control": "H1", "generated_at": "2027-05-05T12:00:00+00:00"}}
    assert mod.content_sha(a) == mod.content_sha(b)
    c = {"verdict": "PASS", "kills": [],
         "e2": {"control": "H1", "generated_at": "2026-09-01T00:00:00+00:00"}}
    assert mod.content_sha(c) != mod.content_sha(a)


def test_the_published_reports_hash_to_what_they_claim():
    mod = _diag_script()
    for ctl in ("H1", "H2", "HR1"):
        r = json.loads((ROOT / "docs" / "history" / "machine" / "e2"
                        / f"STRESS-REPORT-{ctl}.json").read_text())
        assert r["measurement_sha256"] == mod.content_sha(r), ctl
        assert r["e2"]["status"] == "VALID"


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_published_proof_covers_every_consumer_not_just_endpoints(ctl):
    """OBJECTION 1, ÉPINGLÉE. La preuve publiée porte sur les SÉRIES
    remises à tous les consommateurs — construction de spans, appartenance
    à l'univers, features, résolution — et pas seulement sur les bornes
    d'entrée/sortie des résolveurs."""
    r = json.loads((ROOT / "docs" / "history" / "machine" / "e2"
                    / f"STRESS-REPORT-{ctl}.json").read_text())["e2"]
    allowed = A.CONTROLS[ctl]["window"]
    proof = r["series_bound_proof"]
    assert proof["series_checked"] > 0
    assert proof["max_bound"] <= allowed[1], ctl
    assert proof["max_bound"] <= A.HOLDOUT2[0], ctl
    assert r["series_bound_covers_all_consumers"] is True
    assert r["holdout2_not_touched_by_this_run"] is True
    # les formulations globales interdites par l'arbitrage ont disparu
    assert "holdout2_never_read" not in r
    assert "holdout2_never_touched" not in r
    # le chiffre d'endpoints survit, sous un nom qui ne peut plus être
    # confondu avec la preuve de chemin complet
    assert r["resolver_endpoint_max_ts"] < allowed[1]


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_ADVERSARIAL_no_consumer_reaches_the_unbounded_archive(ctl):
    """LE TEST ADVERSARIAL. `_candles` — le seul accès non borné — est
    remplacé par une fonction qui LÈVE, puis la batterie COMPLÈTE tourne :
    tous les checks, tous les bras, tous les diagnostics. Si un
    consommateur situé après le chargement prend encore la route non
    bornée (c'est ce que faisait T-BH), il échoue bruyamment au lieu de
    mesurer discrètement la mauvaise chose."""
    A._bounded("4h", A.CONTROLS[ctl]["window"][1])      # amorce le cache
    A._bounded("1d", A.CONTROLS[ctl]["window"][1])
    original = A._candles

    def forbidden(interval):
        raise AssertionError(
            f"série NON BORNÉE demandée ({interval}) pendant une mesure — "
            "un consommateur contourne la troncature")
    A._candles = forbidden
    try:
        measure = A.Exp1Measure(ctl)
        stress.run_battery(
            A.candidate_for(ctl), measure,
            expect_thresholds_sha=stress.thresholds_sha(
                stress.DEFAULT_THRESHOLDS),
            diagnostics=True)
        bounds = measure.verify_bounds()
    finally:
        A._candles = original
    assert bounds["max_bound"] <= A.HOLDOUT2[0]


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_witness_arm_is_bounded_like_everything_else(ctl):
    """T-BH était le chemin oublié : construit sur l'archive complète,
    borné seulement au résolveur."""
    if stress.T_BH not in A.CONTROLS[ctl]["witnesses"]:
        pytest.skip("pas de témoin T-BH")
    A._bounded("4h", A.CONTROLS[ctl]["window"][1])
    A._bounded("1d", A.CONTROLS[ctl]["window"][1])
    original = A._candles
    A._candles = lambda i: (_ for _ in ()).throw(
        AssertionError("T-BH lit l'archive complète"))
    try:
        A.Exp1Measure(ctl)(stress.Variant("w", arms=(stress.T_BH,)))
    finally:
        A._candles = original


def test_every_invalidated_run_is_kept_with_its_cause_and_a_fingerprint():
    """« On ne fait pas disparaître un run raté » (mandat E2-D), et
    l'empreinte d'un rapport annoté doit rester vérifiable (objection 3)."""
    mod = _diag_script()
    found = sorted((ROOT / "docs" / "history" / "machine" / "e2").glob("*INVALID*.json"))
    # PAS un compte figé : le nombre de reprises n'est pas la propriété, et
    # le figer ne fait que rougir à la reprise suivante. Ce qui compte :
    # chacun est conservé, annoté, vérifiable — et les index se suivent
    # sans trou ni doublon, donc aucun run raté n'a été enterré.
    assert found, "aucun run invalidé conservé"
    by_ctl = {}
    for q in found:
        ctl, idx = q.stem.rsplit("-INVALID-", 1)
        by_ctl.setdefault(ctl, []).append(int(idx))
    for ctl, idxs in by_ctl.items():
        assert sorted(idxs) == list(range(1, len(idxs) + 1)), (ctl, idxs)
    for p in found:
        r = json.loads(p.read_text())
        assert r["e2"]["status"] == "INVALID", p.name
        assert r["e2"]["invalid_cause"], p.name
        assert r["e2"]["superseded_by"], p.name
        assert r["measurement_sha256"] == mod.content_sha(r), p.name


# ------------------- OBJECTION 1 : la borne est STRUCTURELLE

@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_truncated_series_cannot_contain_a_bar_at_or_past_the_bound(ctl):
    """LA BORNE EST STRUCTURELLE, pas déclarative : aucune barre >= la
    borne n'existe dans les séries remises aux résolveurs, donc aucun
    index ne peut en atteindre une, quoi que fasse le résolveur."""
    end = A.CONTROLS[ctl]["window"][1]
    for interval in ("4h", "1d"):
        for rows in A._bounded(interval, end).values():
            assert all(b["t"] < end for b in rows), (ctl, interval)


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_resolvers_really_stay_inside_the_window(ctl):
    """Mesuré sur les barres RÉELLEMENT indexées (`exit_bar` converti via
    la série remise au résolveur), pas sur la fenêtre demandée."""
    m = A.Exp1Measure(ctl)
    m(BASE if ctl != "HR1" else stress.Variant(
        "b", arms=(stress.CANDIDATE,)))
    allowed = A.CONTROLS[ctl]["window"]
    assert m.access_max_ts is not None
    assert m.access_max_ts < allowed[1], ctl
    assert m.access_max_ts < A.HOLDOUT2[0], ctl


def test_the_bounded_run_differs_from_the_unbounded_one():
    """Le bornage n'est pas cosmétique : il retire les 7 sorties H-R1
    qui lisaient la première barre de Holdout-2, et R_an bouge."""
    bounded = A.Exp1Measure("HR1")(
        stress.Variant("b", arms=(stress.CANDIDATE,)))[stress.CANDIDATE]
    spans_b = A._hr1_spans(A.RESEARCH2, 25, bound=True)
    spans_u = A._hr1_spans(A.RESEARCH2, 25, bound=False)
    assert len(spans_b) == len(spans_u) == 268
    assert round(bounded.r_an, 2) != -176.93       # la valeur non bornée


# ------------------- OBJECTION 2 : le placebo est CIRCULAIRE

def test_the_rotation_is_circular_and_wraps():
    """Le mot scellé au manifeste §4 est « circulaire ». Un simple retard
    ne reboucle pas ; celui-ci si — c'est la sémantique scellée, pas celle
    qui arrangeait le code."""
    rows = [{"t": i, "c": float(i), "o": 0.0, "h": 0.0, "l": 0.0, "v": 0.0}
            for i in range(10)]
    rot = A._rotate_daily(rows, 3)
    assert [r["t"] for r in rot] == list(range(10)), "horodatages perdus"
    assert [r["c"] for r in rot] == [7.0, 8.0, 9.0, 0.0, 1.0, 2.0, 3.0,
                                     4.0, 5.0, 6.0]
    assert A._rotate_daily(rows, 10) == rows          # tour complet
    assert A._rotate_daily(rows, 13)[0]["c"] == 7.0   # modulo la longueur
    assert A._rotate_daily([], 3) == []


def test_the_rotation_is_a_permutation_not_a_truncation():
    """Une rotation circulaire conserve TOUTES les valeurs — c'est ce qui
    la distingue d'un décalage, qui en perd aux bords."""
    rows = [{"t": i, "c": float(i)} for i in range(50)]
    rot = A._rotate_daily(rows, 180)
    assert sorted(r["c"] for r in rot) == sorted(r["c"] for r in rows)


@pytest.mark.parametrize("ctl", ["H1", "H2", "HR1"])
def test_the_placebo_arm_uses_the_rotation_and_differs(ctl):
    arms = A.Exp1Measure(ctl)(stress.Variant(
        "p", placebo=True, arms=(stress.CANDIDATE, stress.PLACEBO)))
    assert arms[stress.PLACEBO].r_an != arms[stress.CANDIDATE].r_an, ctl


def test_the_published_placebo_spec_says_circular():
    for ctl in ("H1", "H2", "HR1"):
        spec = A.candidate_for(ctl).placebo_spec
        assert "CIRCULAIRE" in spec.upper(), ctl
        assert str(A.PLACEBO_ROTATION_BARS) in spec


# ------------------- OBJECTION 3 : empreintes et publication

def test_annotating_a_report_INVALID_leaves_its_measurement_hash_intact():
    """L'empreinte porte la MESURE. L'annoter ne re-mesure rien — c'est
    précisément ce que la première version cassait."""
    mod = _diag_script()
    r = {"verdict": "KILL", "kills": ["K-S2a"],
         "e2": {"control": "H1", "generated_at": "2026-09-01T00:00:00+00:00",
                "status": "VALID"}}
    before = mod.content_sha(r)
    r["e2"].update(status="INVALID", invalid_cause="parce que",
                   superseded_by="autre.json",
                   announced_sha256_before_correction="deadbeef")
    r["e2"]["generated_at"] = "2027-01-01T00:00:00+00:00"
    assert mod.content_sha(r) == before
    r["verdict"] = "PASS"
    assert mod.content_sha(r) != before


def test_publishing_over_a_different_measurement_is_refused(tmp_path):
    mod = _diag_script()
    p = tmp_path / "STRESS-REPORT-X.json"
    a = {"verdict": "KILL", "e2": {"control": "X"}}
    a["measurement_sha256"] = mod.content_sha(a)
    mod.publish(p, a)
    before = p.read_bytes()
    b = {"verdict": "PASS", "e2": {"control": "X"}}
    b["measurement_sha256"] = mod.content_sha(b)
    with pytest.raises(SystemExit) as e:
        mod.publish(p, b)
    assert "REFUS" in str(e.value)
    assert p.read_bytes() == before, "refusé, mais le fichier a bougé"
    mod.publish(p, a)                       # même mesure : autorisé


def test_invalidate_never_buries_an_existing_failed_run(tmp_path):
    mod = _diag_script()
    p = tmp_path / "STRESS-REPORT-X.json"
    for i in (1, 2):
        r = {"verdict": "KILL", "e2": {"control": "X", "n": i}}
        r["measurement_sha256"] = mod.content_sha(r)
        p.write_text(json.dumps(r), encoding="utf-8")
        mod.invalidate(p, f"cause {i}", "successeur.json")
    names = sorted(q.name for q in tmp_path.glob("*INVALID*"))
    assert names == ["STRESS-REPORT-X-INVALID-1.json",
                     "STRESS-REPORT-X-INVALID-2.json"]
    kept = json.loads((tmp_path / names[0]).read_text())
    assert kept["e2"]["n"] == 1 and kept["e2"]["invalid_cause"] == "cause 1"


# ------------- OBJECTION 2 : publication et empreintes vérifiées

def test_a_tampered_artefact_with_a_stale_hash_is_refused(tmp_path):
    """Le contenu change, l'empreinte STOCKÉE ne bouge pas : comparer les
    hashes déclarés laissait passer. On recalcule désormais."""
    mod = _diag_script()
    p = tmp_path / "STRESS-REPORT-X.json"
    r = {"verdict": "KILL", "e2": {"control": "X"}}
    r["measurement_sha256"] = mod.content_sha(r)
    mod.publish(p, r)
    tampered = json.loads(p.read_text())
    tampered["verdict"] = "PASS"                  # hash inchangé
    p.write_text(json.dumps(tampered, indent=1, sort_keys=True,
                            ensure_ascii=False) + "\n", encoding="utf-8")
    new = {"verdict": "KILL", "e2": {"control": "X", "n": 2}}
    new["measurement_sha256"] = mod.content_sha(new)
    with pytest.raises(SystemExit) as e:
        mod.publish(p, new)
    assert "EMPREINTE FAUSSE" in str(e.value)
    with pytest.raises(SystemExit):
        mod.invalidate(p, "cause", "x.json")


def test_an_incoming_report_with_a_wrong_fingerprint_is_refused(tmp_path):
    mod = _diag_script()
    bad = {"verdict": "KILL", "e2": {"control": "X"},
           "measurement_sha256": "0" * 64}
    with pytest.raises(SystemExit) as e:
        mod.publish(tmp_path / "X.json", bad)
    assert "EMPREINTE FAUSSE" in str(e.value)


def test_republishing_the_identical_artefact_touches_no_byte(tmp_path):
    mod = _diag_script()
    p = tmp_path / "X.json"
    r = {"verdict": "KILL", "e2": {"control": "X"}}
    r["measurement_sha256"] = mod.content_sha(r)
    mod.publish(p, r)
    before = p.read_bytes()
    mod.publish(p, r)                              # idempotent
    assert p.read_bytes() == before


def test_the_same_measurement_cannot_erase_an_existing_annotation(tmp_path):
    """L'empreinte EXCLUT volontairement les annotations : deux fichiers
    différents peuvent la partager. Une republication de la même mesure
    effacerait donc un INVALID sans rien voir — d'où la comparaison par
    OCTETS, pas par empreinte."""
    mod = _diag_script()
    p = tmp_path / "X.json"
    annotated = {"verdict": "KILL",
                 "e2": {"control": "X", "status": "INVALID",
                        "invalid_cause": "à conserver",
                        "superseded_by": "y.json"}}
    annotated["measurement_sha256"] = mod.content_sha(annotated)
    p.write_text(json.dumps(annotated, indent=1, sort_keys=True,
                            ensure_ascii=False) + "\n", encoding="utf-8")
    before = p.read_bytes()
    plain = {"verdict": "KILL", "e2": {"control": "X", "status": "VALID"}}
    plain["measurement_sha256"] = mod.content_sha(plain)
    assert plain["measurement_sha256"] == annotated["measurement_sha256"]
    with pytest.raises(SystemExit) as e:
        mod.publish(p, plain)
    assert "REFUS" in str(e.value)
    assert p.read_bytes() == before


# ------------- OBJECTION 3 : le readout PROJETTE les rapports

def test_the_readout_projects_the_reports_and_invents_no_number():
    """Le READOUT est une PROJECTION des rapports, jamais une seconde
    mesure : §1.4 avait été rempli avec une instrumentation qui ne voyait
    que les barres de sortie, sous le nom d'une grandeur qui couvre tous
    les accès."""
    text = (ROOT / "docs" / "history" / "machine" / "e2" / "READOUT.md").read_text()
    for ctl in ("H1", "H2", "HR1"):
        r = json.loads((ROOT / "docs" / "history" / "machine" / "e2"
                        / f"STRESS-REPORT-{ctl}.json").read_text())
        assert r["measurement_sha256"][:16] in text, ctl
        assert r["e2"]["resolver_endpoint_max_iso"] in text, ctl
