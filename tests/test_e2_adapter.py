"""L'adaptateur exp1 — conformité, fail-closed, reproductibilité.

Tests d'acceptation du mandat E2, à passer AVANT tout diagnostic publié.
Ils tournent sur l'archive réelle `data/hl/` (lecture seule) et sur les
seules fenêtres brûlées autorisées ; Holdout-2 n'est jamais lu — c'est
l'objet d'un test.

L'archive est chargée une fois pour toute la session (mémoïsation dans
l'adaptateur), donc le premier test paie ~10 s et les suivants sont
rapides.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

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
    """LA JUSTIFICATION DE LA SEULE RÉEXPRESSION DU MODULE. `_entries_for`
    n'est pas une copie non vérifiée de `run._entries` : il en reproduit la
    sortie tuple pour tuple, pour les trois familles d'entrées. S'il dérive
    un jour du chemin historique, ce test rougit avant qu'un diagnostic ne
    soit publié."""
    hist, _, _ = RUN._entries(RUN.RESEARCH, 25)
    for h, fn, forced in (("H1", SIG.h1_signal, SIG.H1["expiry"]),
                          ("H2", SIG.h2_signal, SIG.H2["expiry"])):
        ref = sorted((c, eb, s, r) for hh, c, eb, s, r in hist if hh == h)
        mine = sorted(A._entries_for(fn, forced, RUN.RESEARCH, 25))
        assert mine == ref, h
        assert len(ref) > 500, h          # la population historique publiée
    c0ref = sorted((c, eb, s, r) for hh, c, eb, s, r in hist if hh == "C0")
    c0mine = sorted(A._entries_for(
        lambda cs, i, ctx: SIG.c0_signal(ctx), 0, RUN.RESEARCH, 25))
    assert c0mine == c0ref


def test_hr1_and_tbh_match_the_committed_E2_C2_readout_exactly():
    """PARITÉ DURE avec l'artefact historique : Exp2 a été calculé avec le
    funding complet (précondition E2-0c : >= 230 coins), et l'archive n'a
    pas bougé depuis pour cette fenêtre. Les chiffres doivent tomber au
    centième."""
    readout = json.loads(
        (ROOT / "docs" / "v5"
         / "E2-C2-readout.json").read_text())["pessimistic"]
    m = A.Exp1Measure("HR1")
    arms = m(stress.Variant("baseline",
                            arms=(stress.CANDIDATE, stress.T_BH)))
    assert round(arms[stress.CANDIDATE].r_an, 2) == readout["HR1"]["R_an"]
    assert arms[stress.CANDIDATE].n_trades == readout["HR1"]["n_positions"]
    assert round(arms[stress.T_BH].r_an, 2) == readout["TBH"]["R_an"]
    assert arms[stress.T_BH].n_trades == readout["TBH"]["n_positions"]


def test_h1_h2_populations_match_the_committed_C2_readout():
    """Les POPULATIONS de H1/H2 sont celles du readout C2. Les métriques,
    elles, ne peuvent pas l'être — voir le test suivant, qui explique
    pourquoi et le démontre."""
    readout = json.loads(
        (ROOT / "docs" / "v5" / "C2-research-readout.json").read_text())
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
        (ROOT / "docs" / "v5" / "C2-research-readout.json").read_text())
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

PROTECTED = ("docs/v5/LOOKS.jsonl", "docs/v5/M1-TRIALS.jsonl",
             "docs/PREREGISTRATIONS.jsonl", "docs/machine/REGISTRY.jsonl",
             "docs/machine/MACHINE-FACTS.jsonl",
             "docs/v5/C2-research-readout.json",
             "docs/v5/E2-C2-readout.json", "docs/v5/FREEZE.json",
             "docs/MACHINE-V2.md")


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
    """Chaque rapport committé porte son propre hash de contenu : on le
    recalcule et il doit tomber juste."""
    mod = _diag_script()
    for ctl in ("H1", "H2", "HR1"):
        r = json.loads((ROOT / "docs" / "machine" / "e2"
                        / f"STRESS-REPORT-{ctl}.json").read_text())
        assert r["report_sha256"] == mod.content_sha(r), ctl
        assert r["e2"]["status"] == "VALID"
        assert r["e2"]["holdout2_never_read"] is True
        allowed = A.CONTROLS[ctl]["window"]
        read = r["e2"]["windows_read"]
        # La fenêtre pleine est lue, plus les sous-périodes diagnostiques —
        # et CHAQUE fenêtre lue est un sous-intervalle de l'allowlist, sans
        # aucun contact avec Holdout-2. C'est la preuve, pas la déclaration.
        assert list(allowed) in read, ctl
        for w in read:
            assert allowed[0] <= w[0] and w[1] <= allowed[1], (ctl, w)
            assert not (w[0] < A.HOLDOUT2[1] and A.HOLDOUT2[0] < w[1]), w


def test_the_invalidated_run_is_kept_with_its_cause():
    """« On ne fait pas disparaître un run raté » (mandat E2-D)."""
    p = (ROOT / "docs" / "machine" / "e2"
         / "STRESS-REPORT-HR1-INVALID-1.json")
    r = json.loads(p.read_text())
    assert r["e2"]["status"] == "INVALID"
    assert "lag placebo" in r["e2"]["invalid_cause"]
    assert r["e2"]["superseded_by"].endswith("STRESS-REPORT-HR1.json")
