"""Le générateur de Control Tower — la vue régénérée depuis les sources.

`docs/MACHINE-V2.md` §4 : « le JSONL est la vérité, le MD est une vue ».
Une vue qui ne se régénère pas est un document que quelqu'un met à jour de
mémoire, c'est-à-dire un document faux à retardement.

OBJECTION 3 : plus AUCUN fait n'est injecté à la main. `render` prend les
deux sources append-only et rien d'autre — il n'existe pas de paramètre
par lequel un appelant pourrait taper un chiffre sur la page.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.machine import control_tower as CT  # noqa: E402
from openinterests.research.machine import facts as F           # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402

TOWER = ROOT / "docs" / "machine" / "CONTROL-TOWER.md"


def _line(**kw):
    base = {"ts": "2026-09-01T07:00:00Z", "program": "M2",
            "candidate": "M2-C1", "event": "stage_enter",
            "commit": "abc1234", "sha_bundle": "abcdef0123456789",
            "capital_engaged_usd": 0, "capital_max_loss_usd": 0,
            "outcomes": "visible", "next_gate": "S1 gate",
            "next_gate_earliest": "2026-09-03", "status": "EXPLORING",
            "owner_action": None}
    base.update(kw)
    base.setdefault("stage", "S_" + str(base.get("status")))
    return base


REG = R.load(R.DEFAULT_PATH)
FACTS = F.load(F.DEFAULT_PATH)


# --------------------------------------- plus rien n'est injecté à la main

def test_render_takes_only_the_two_sources():
    """Il ne doit exister AUCUN paramètre par lequel taper un chiffre sur
    la page — c'est l'objection 3 dans sa forme la plus courte."""
    import inspect
    params = list(inspect.signature(CT.render).parameters)
    assert params == ["reg_entries", "fact_entries"], params


def test_the_selection_denominator_is_computed_not_typed():
    """§4.2 appelle ce compteur « l'anti-multiple-testing rendu visible ».
    Un nombre tapé sur une page n'est pas visible, il est affirmé. Il vaut
    4 = 3 gels pré-V2 (H1, H2, H-R1) + 1 candidat au registre (M1-C1)."""
    c = CT.counters(REG, FACTS)
    assert c["frozen_since_origin"] == 4
    assert len(F.prior_freezes(FACTS)) == 3
    assert {n for n, _, _ in c["denominator_rows"]} == {"H1", "H2", "H-R1",
                                                        "M1-C1"}


def test_removing_a_prior_freeze_moves_the_denominator():
    """La preuve que le 4 est calculé : il suit sa source."""
    fewer = [e for e in FACTS
             if not (e.get("kind") == "prior_freeze"
                     and e.get("candidate") == "H2")]
    assert CT.counters(REG, fewer)["frozen_since_origin"] == 3


def test_a_new_candidate_raises_the_denominator_on_its_own():
    reg = REG + [_line(candidate="M2-C1", status="EXPLORING")]
    assert CT.counters(reg, FACTS)["frozen_since_origin"] == 5


# ------------------------------------------------------------ compteurs

def test_m_is_derived_from_the_registry_because_it_is_a_gate_input():
    """§4.2 : « M n'est plus documentaire : c'est un input de gate
    (S4.10) ». Un M tenu à la main est un seuil de gate qui dérive."""
    entries = [_line(candidate="A", status="MICRO_LIVE"),
               _line(candidate="B", status="MICRO_LIVE"),
               _line(candidate="A", status="CHAMPION"),
               _line(candidate="C", status="SHADOW")]
    assert CT.counters(entries, [])["m_s4"] == 2


def test_dead_candidates_stop_consuming_the_envelope():
    entries = [_line(candidate="A", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="B", status="MICRO_LIVE",
                     capital_engaged_usd=1000, capital_max_loss_usd=250),
               _line(candidate="A", status="KILLED", event="kill",
                     capital_engaged_usd=0, capital_max_loss_usd=0)]
    c = CT.counters(entries, [])
    assert c["capital_engaged_usd"] == 1000
    assert c["capital_max_loss_usd"] == 250


def test_the_kill_rate_carries_its_denominator():
    """OBJECTION 3 : un compte de kills sans dénominateur ne dit rien.
    §4.2 demande si un stage tue trop ou pas assez, et ni l'une ni l'autre
    question n'a de réponse sans combien de candidats y sont entrés."""
    entries = [_line(candidate="A", status="STRESSED"),
               _line(candidate="B", status="STRESSED"),
               _line(candidate="A", status="KILLED", event="kill",
                     stage="S_STRESSED")]
    rate = CT.counters(entries, [])["kill_rate"]
    assert rate["S_STRESSED"] == {"killed": 1, "entered": 2}


def test_the_real_page_shows_the_shadow_denominator():
    assert CT.counters(REG, FACTS)["kill_rate"]["S_SHADOW"] == {
        "killed": 0, "entered": 1}


# ------------------------------------------------- fenêtre glissante

def test_the_throttle_is_a_real_rolling_window_not_the_whole_history():
    """OBJECTION 3 : le throttle §5 est « ≤ 2 / mois GLISSANT ». Un gel
    d'il y a six mois ne consomme plus rien ; le compter bloquerait la
    machine pour toujours après deux candidats."""
    old = _line(candidate="OLD", status="FROZEN", ts="2026-01-05T00:00:00Z")
    recent = _line(candidate="NEW", status="FROZEN",
                   ts="2026-08-28T00:00:00Z")
    ref = _line(candidate="REF", status="EXPLORING",
                ts="2026-09-01T00:00:00Z")
    c = CT.counters([old, recent, ref], [])
    assert c["throttle_used"] == 1, c
    assert c["throttle_max"] == 2


def test_two_freezes_inside_the_window_fill_the_throttle():
    lines = [_line(candidate="A", status="FROZEN", ts="2026-08-20T00:00:00Z"),
             _line(candidate="B", status="FROZEN", ts="2026-08-25T00:00:00Z"),
             _line(candidate="C", status="EXPLORING",
                   ts="2026-09-01T00:00:00Z")]
    assert CT.counters(lines, [])["throttle_used"] == 2


def test_as_of_is_the_latest_recorded_fact_never_today():
    """Un générateur dont la sortie change alors que personne n'a changé
    de fait n'est pas vérifiable en CI, et la fenêtre glissante glisserait
    en silence sous une page périmée."""
    assert CT.as_of(REG, FACTS) == "2026-09-01"
    later = REG + [_line(candidate="Z", status="EXPLORING",
                         ts="2027-03-04T00:00:00Z")]
    assert CT.as_of(later, FACTS) == "2027-03-04"


# ------------------------------------------------------- rendu, détails

def test_the_grandfathering_suffix_is_derived_from_the_line_itself():
    with_note = CT.render([_line(candidate="M1-C1", status="SHADOW",
                                 note="grandfathered: protocole propre")], [])
    without = CT.render([_line(candidate="M1-C1", status="SHADOW")], [])
    assert "S-SHADOW *(protocole propre, grandfathered)*" in with_note
    assert "grandfathered" not in without


def test_the_kpi_row_is_dashes_not_zeros():
    """Un 0 en time-to-micro-live se lirait comme « immédiat ». `UNKNOWN`
    n'est jamais `FLAT` (CLAUDE.md §5)."""
    page = CT.render([], [])
    assert "| — | — | — | — | — |" in page
    assert "| 0 |" not in page


def test_the_programme_status_is_derived_from_the_registry():
    """Le statut d'un programme est ce que font ses candidats — pas une
    colonne qu'on remplit à côté."""
    page = CT.render(REG, FACTS)
    assert "| candidat en shadow |" in page


def test_the_render_is_deterministic():
    assert CT.render(REG, FACTS) == CT.render(REG, FACTS)


def test_prose_is_wrapped_but_table_rows_are_left_intact():
    for ln in CT.render(REG, FACTS).splitlines():
        if not ln.startswith("|"):
            assert len(ln) <= CT.WRAP, ln


def test_the_generated_page_carries_the_registrys_own_gate_text_verbatim():
    """Le générateur n'abrège JAMAIS le gate : une vue qui le résume laisse
    le lecteur discuter un gate qu'il n'a pas sous les yeux."""
    assert REG[-1]["next_gate"] in CT.render(REG, FACTS)


# --------------------------------------------- le générateur face au réel

def test_the_generator_refuses_to_draw_an_invalid_registry(tmp_path):
    bad = tmp_path / "REGISTRY.jsonl"
    bad.write_text(
        json.dumps(_line(candidate="A", status="SHADOW")) + "\n",
        encoding="utf-8")
    with pytest.raises(CT.TowerError) as e:
        CT.build(bad, F.DEFAULT_PATH)
    assert "INVALIDE" in str(e.value)


def test_the_generator_refuses_to_draw_invalid_facts(tmp_path):
    bad = tmp_path / "MACHINE-FACTS.jsonl"
    bad.write_text(json.dumps({"kind": "prior_freeze", "ts": "2026-09-01"})
                   + "\n", encoding="utf-8")
    with pytest.raises(CT.TowerError) as e:
        CT.build(R.DEFAULT_PATH, bad)
    assert "MACHINE-FACTS" in str(e.value)


def test_the_committed_page_IS_the_generated_view():
    """L'OBJECTIF DE SORTIE DE L'OBJECTION 3. La page committée est
    exactement la sortie du générateur, sans qu'aucun fait ne soit injecté
    à la main. Ce test remplace celui qui épinglait un écart : il n'y en a
    plus."""
    assert TOWER.read_text(encoding="utf-8") == CT.build()


def test_the_denominator_of_four_survives_on_the_real_page():
    """Le reviewer l'exige explicitement : le compteur doit rester 4, et
    c'est maintenant la SOURCE qui le porte, pas la page."""
    assert "Candidats gelés depuis l'origine : 4" in TOWER.read_text(
        encoding="utf-8")


# ------------------------------------------------- la source des faits

def test_a_duplicate_prior_freeze_is_refused():
    """Le dénominateur compte des candidats, pas des lignes. Un doublon
    gonflerait la pénalité de sélection — la seule direction qui n'est pas
    conservatrice, parce qu'elle fait paraître la machine plus prudente
    qu'elle ne l'est."""
    dup = FACTS + [dict(F.prior_freezes(FACTS)[0])]
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl",
                                     delete=False) as fh:
        for e in dup:
            fh.write(json.dumps(e, sort_keys=True) + "\n")
        path = fh.name
    assert any("déjà déclaré gelé" in p for p in F.validate(path))


def test_a_note_slot_the_renderer_ignores_is_refused():
    """Une note dont le renderer ignore le slot disparaîtrait de la page :
    un fait perdu en silence, ce que ce fichier existe pour empêcher."""
    problems = F.validate_entry({"kind": "machine_note", "ts": "2026-09-01",
                                 "slot": "inventé", "text": "x"})
    assert any("slot inconnu" in p for p in problems)


def test_the_last_note_wins_because_a_correction_is_an_append():
    entries = [{"kind": "machine_note", "ts": "2026-09-01", "slot": "kpi",
                "text": "ancienne"},
               {"kind": "machine_note", "ts": "2026-09-02", "slot": "kpi",
                "text": "nouvelle"}]
    assert F.notes(entries)["kpi"] == "nouvelle"


def test_the_committed_facts_file_validates():
    assert F.validate(F.DEFAULT_PATH) == []
