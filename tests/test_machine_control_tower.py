"""Le générateur de Control Tower — la vue régénérée depuis le JSONL.

`docs/MACHINE-V2.md` §4 : « le JSONL est la vérité, le MD est une vue ».
Une vue qui ne se régénère pas est un document que quelqu'un met à jour de
mémoire, c'est-à-dire un document faux à retardement.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.machine import control_tower as CT  # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402

TOWER = ROOT / "docs" / "machine" / "CONTROL-TOWER.md"

#: Le contexte réel de la page committée : les trois faits que le registre
#: NE CONTIENT PAS (§1.0 KPI, dénominateur pré-V2, budgets S1). Recopiés
#: ici depuis la page, pas devinés.
CTX = CT.Context(
    as_of="2026-09-01",
    kpi_note=("Aucun candidat n'a encore traversé le pipeline V2 ; M1-C1 "
              "(grandfathered) alimentera ces colonnes à partir de son GO "
              "micro-live éventuel."),
    frozen_since_origin=4,
    frozen_since_origin_detail=("H1, H2 (Exp1, tués), H-R1 (Exp2, tuée), "
                                "M1-C1 (shadow)."),
    kill_rate_note=("S1 pré-V2 pour mémoire : Exp1/Exp2 tués en écran, M1 "
                    "sorti de E en 3 essais/20."),
    programs=(("M1 (pression de positionnement)", "candidat en shadow",
               "3 essais / 20 · 1,8 j / 2",
               "protocole propre gelé, hors state machine V2"),))


def _line(**kw):
    base = {"ts": "2026-09-01T07:00:00Z", "program": "M2",
            "candidate": "M2-C1", "stage": "S_EXPLORE",
            "event": "stage_enter", "commit": "abc1234",
            "sha_bundle": "abcdef0123456789", "capital_engaged_usd": 0,
            "capital_max_loss_usd": 0, "outcomes": "visible",
            "next_gate": "S1 gate", "next_gate_earliest": "2026-09-03",
            "status": "EXPLORING", "owner_action": None}
    base.update(kw)
    return base


# ------------------------------------------------------------ compteurs

def test_m_is_derived_from_the_registry_because_it_is_a_gate_input():
    """§4.2 : « M n'est plus documentaire : c'est un input de gate
    (S4.10) ». Un M tenu à la main est un seuil de gate qui dérive."""
    entries = [_line(candidate="A", status="MICRO_LIVE"),
               _line(candidate="B", status="MICRO_LIVE"),
               _line(candidate="A", status="CHAMPION"),
               _line(candidate="C", status="SHADOW")]
    assert CT.counters(entries)["m_s4"] == 2


def test_m_counts_a_candidate_once_however_many_lines_it_has():
    entries = [_line(candidate="A", status="MICRO_LIVE"),
               _line(candidate="A", status="MICRO_LIVE", event="look")]
    assert CT.counters(entries)["m_s4"] == 1


def test_dead_candidates_stop_consuming_the_envelope():
    """Un candidat tué ne risque plus de capital ; le compter encore
    ferait paraître l'enveloppe §5 pleine alors qu'elle est libre."""
    entries = [_line(candidate="A", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="B", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="A", status="KILLED", event="kill",
                     capital_engaged_usd=0, capital_max_loss_usd=0)]
    c = CT.counters(entries)
    assert c["capital_engaged_usd"] == 1000
    assert c["capital_max_loss_usd"] == 250
    assert c["envelope_usd"] == 500


def test_the_kill_rate_is_attributed_to_the_stage_the_candidate_died_in():
    """« un S2 qui tue tout est aussi malade qu'un S2 qui ne tue rien »
    (§4.2) — la santé se lit par stage, donc le kill doit être imputé au
    stage d'AVANT, pas à la ligne du verdict."""
    entries = [_line(candidate="A", status="STRESSED", stage="S2"),
               _line(candidate="A", status="KILLED", stage="S2",
                     event="kill")]
    assert CT.counters(entries)["kills_by_stage"] == {"S2": 1}


# ------------------------------------------- ce qui n'est PAS dérivable

def test_the_selection_denominator_is_never_guessed_from_the_jsonl():
    """LE NUMÉRO LE PLUS DANGEREUX DE LA PAGE. Le registre ne connaît que
    M1-C1 ; le dénominateur réel est 4 (H1, H2, H-R1 gelés avant lui).
    Le dériver du JSONL afficherait 1 et diviserait par quatre, en
    silence, la pénalité de sélection citée dans tout dossier de scale."""
    # La prose est enveloppée à 76 colonnes : on compare sur le texte
    # normalisé, sinon le test mesurerait le retour à la ligne.
    page = " ".join(CT.render(R.load(R.DEFAULT_PATH), CT.Context()).split())
    assert " ".join(CT.MISSING.split()) in page
    assert "Candidats gelés depuis l'origine : 1" not in page
    assert "Candidats gelés depuis l'origine : 4" not in page   # ni inventé


def test_supplying_the_denominator_replaces_the_marker():
    page = " ".join(CT.render(R.load(R.DEFAULT_PATH), CTX).split())
    assert " ".join(CT.MISSING.split()) not in page
    assert "Candidats gelés depuis l'origine : 4" in page


def test_the_kpi_row_defaults_to_dashes_not_to_zeros():
    """Un 0 en time-to-micro-live se lirait comme « immédiat ». `UNKNOWN`
    n'est jamais `FLAT` (CLAUDE.md §5)."""
    page = CT.render([], CT.Context())
    assert "| — | — | — | — | — |" in page
    assert "| 0 |" not in page


# ------------------------------------------------------- rendu, détails

def test_the_grandfathering_suffix_is_derived_from_the_line_itself():
    """M1-C1 porte sa propre note « grandfathered » dans le registre. Un
    libellé qu'on DIT au générateur d'afficher n'est vérifiable par
    personne."""
    with_note = CT.render([_line(candidate="X", status="SHADOW",
                                 stage="S_SHADOW",
                                 note="grandfathered: protocole propre")],
                          CT.Context())
    without = CT.render([_line(candidate="X", status="SHADOW",
                               stage="S_SHADOW")], CT.Context())
    assert "S-SHADOW *(protocole propre, grandfathered)*" in with_note
    assert "grandfathered" not in without


def test_the_table_shows_the_last_line_of_each_candidate():
    entries = [_line(candidate="A", status="EXPLORING"),
               _line(candidate="A", status="FROZEN", stage="S1",
                     next_gate="S2 battery")]
    page = CT.render(entries, CT.Context())
    assert "| FROZEN |" in page and "| EXPLORING |" not in page
    assert "S2 battery" in page


def test_the_render_is_deterministic():
    e = R.load(R.DEFAULT_PATH)
    assert CT.render(e, CTX) == CT.render(e, CTX)


def test_prose_is_wrapped_but_table_rows_are_left_intact():
    page = CT.render(R.load(R.DEFAULT_PATH), CTX)
    for ln in page.splitlines():
        if not ln.startswith("|"):
            assert len(ln) <= CT.WRAP, ln


# ----------------------------------------- le générateur face au réel

def test_the_generator_refuses_to_draw_an_invalid_registry(tmp_path):
    """Une tour rendue depuis un registre porteur d'une transition
    illégale est l'image d'une machine qui n'existe pas."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ct_script", ROOT / "scripts" / "control_tower.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    bad = tmp_path / "REGISTRY.jsonl"
    bad.write_text(
        json.dumps(_line(candidate="A", status="SHADOW")) + "\n" +
        json.dumps(_line(candidate="A", status="EXPLORING")) + "\n",
        encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        mod.build(bad)
    assert "INVALIDE" in str(e.value)


def test_the_generated_page_carries_the_registrys_own_gate_text_verbatim():
    """Le générateur n'abrège JAMAIS le gate : la formulation gelée est
    celle du JSONL, et une vue qui la résume laisse le lecteur discuter
    un gate qu'il n'a pas sous les yeux."""
    entries = R.load(R.DEFAULT_PATH)
    page = CT.render(entries, CTX)
    gate = entries[-1]["next_gate"]
    assert gate in page


def test_the_committed_page_differs_from_the_generator_only_where_expected():
    """LE CONSTAT DU MANDAT E1, ÉPINGLÉ PLUTÔT QUE RACONTÉ.

    `docs/machine/CONTROL-TOWER.md` a été écrit à la main au gel ; il
    n'est pas encore la sortie de ce générateur. Avec le contexte fourni,
    l'écart se réduit à DEUX lignes, et à deux seulement :

      1. la cellule « prochain gate », abrégée à la main sur la page
         alors que le JSONL porte la formulation gelée complète ;
      2. « aucun passage encore » vs « aucun kill enregistré ».

    Ce test échouera dès que l'écart bougera — en s'élargissant (une
    dérive de la vue), ou en se refermant (la page régénérée). Les deux
    méritent qu'on repasse ici : c'est le seul endroit où la décision de
    Vincent sur cette page sera visible en CI.
    """
    import difflib
    committed = TOWER.read_text(encoding="utf-8")
    generated = CT.render(R.load(R.DEFAULT_PATH), CTX)
    delta = [ln for ln in difflib.unified_diff(
        committed.splitlines(), generated.splitlines(), n=0)
        if ln[:1] in "+-" and not ln.startswith(("---", "+++"))]
    removed = [ln for ln in delta if ln.startswith("-")]
    added = [ln for ln in delta if ln.startswith("+")]
    assert len(removed) == 2 and len(added) == 2, delta
    assert any("regard 1 : N≥40" in ln for ln in removed), delta
    assert any("refutation hi90(SR)<0" in ln for ln in added), delta
    assert any("aucun passage encore" in ln for ln in removed), delta
    assert any("aucun kill enregistré" in ln for ln in added), delta
