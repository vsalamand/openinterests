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
    4 = H1, H2, H-R1 (gels sans transition FROZEN) + M1-C1."""
    c = CT.counters(REG, FACTS)
    assert c["frozen_since_origin"] == 4
    assert {r["candidate"] for r in c["denominator_rows"]} == {
        "H1", "H2", "H-R1", "M1-C1"}


def test_removing_a_freeze_fact_moves_the_denominator():
    """La preuve que le 4 est calculé : il suit sa source."""
    fewer = [e for e in FACTS
             if not (e.get("kind") == "freeze"
                     and e.get("candidate") == "H2")]
    assert CT.counters(REG, fewer)["frozen_since_origin"] == 3


def test_a_candidate_that_only_EXPLORES_is_not_counted_as_frozen():
    """OBJECTION 2. Le compteur s'intitule « candidats GELÉS depuis
    l'origine ». Un candidat qui n'a fait qu'entrer en EXPLORING n'a ni T0,
    ni bundle hashé, ni rien avec quoi exercer une pression de sélection.
    La version précédente le comptait — et un test le CONSACRAIT."""
    reg = REG + [_line(candidate="M2-C1", status="EXPLORING")]
    assert CT.counters(reg, FACTS)["frozen_since_origin"] == 4


def test_the_first_freeze_raises_the_denominator_exactly_once():
    reg = REG + [_line(candidate="M2-C1", status="EXPLORING"),
                 _line(candidate="M2-C1", status="FROZEN")]
    assert CT.counters(reg, FACTS)["frozen_since_origin"] == 5
    # ...et aucune transition ULTÉRIEURE ne le recompte.
    reg += [_line(candidate="M2-C1", status="STRESSED"),
            _line(candidate="M2-C1", status="SHADOW"),
            _line(candidate="M2-C1", status="SHADOW", event="look")]
    assert CT.counters(reg, FACTS)["frozen_since_origin"] == 5


def test_m1c1_stays_counted_through_its_grandfathered_exception():
    """Il n'a AUCUNE ligne FROZEN au registre — il est compté parce que le
    fichier de faits porte son gel."""
    assert not any(e.get("status") == "FROZEN" for e in REG)
    assert "M1-C1" in {r["candidate"] for r in
                       CT.counters(REG, FACTS)["denominator_rows"]}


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


def test_m1c1_does_not_contaminate_the_V2_kill_rate():
    """OBJECTION 3. M1-C1 tourne sous son protocole propre, avec ses
    propres gates : le compter diluerait le taux des vrais challengers
    avec un candidat que ces stages n'ont jamais jugé."""
    assert CT.counters(REG, FACTS)["kill_rate"] == {}
    # prose enveloppée à 76 colonnes : on compare le texte normalisé
    assert "aucun candidat V2 n'a encore traversé de stage" in \
        " ".join(CT.render(REG, FACTS).split())


def test_a_real_V2_candidate_creates_the_first_denominator():
    reg = REG + [_line(candidate="M2-C1", status="EXPLORING"),
                 _line(candidate="M2-C1", status="FROZEN"),
                 _line(candidate="M2-C1", status="STRESSED")]
    rate = CT.counters(reg, FACTS)["kill_rate"]
    assert rate["S_STRESSED"] == {"killed": 0, "entered": 1}
    assert "S_SHADOW" not in rate, "M1-C1 s'est réinvité dans la santé V2"


def test_the_two_counter_families_disagree_and_that_is_the_point():
    """LE PRINCIPE, ÉPINGLÉ. Pression de sélection = machine-wide et
    agnostique au protocole (M1-C1 dedans) ; santé du pipeline = strictement
    V2 (M1-C1 dehors). Le jour où les deux s'accordent par construction,
    l'une des deux a cessé de mesurer quoi que ce soit."""
    c = CT.counters(REG, FACTS)
    assert "M1-C1" in {r["candidate"] for r in c["denominator_rows"]}
    assert c["throttle_used"] == 1          # il consomme un slot
    assert c["kill_rate"] == {}             # il ne compte pas en santé V2


# ------------------------------------------------- fenêtre glissante

def test_m1c1_consumes_a_throttle_slot():
    """OBJECTION 1 (tranchée par Vincent). Le grandfathering exempte M1-C1
    de la STATE MACHINE V2, jamais de la pression de sélection qu'il a
    réellement exercée. À 0/2, la machine s'autoriserait TROIS gels réels
    dans le mois — le frein §5 cesserait de freiner."""
    c = CT.counters(REG, FACTS)
    assert c["throttle_used"] == 1 and c["throttle_max"] == 2
    assert "**Throttle gels** : 1/2" in CT.render(REG, FACTS)


def test_old_freezes_outside_the_window_consume_nothing():
    """Les trois morts pré-V2 sont au dénominateur mais hors fenêtre : un
    gel de 2025 ne consomme plus rien en 2026."""
    ledger = CT.freeze_ledger(REG, FACTS)
    old = [r for r in ledger if r["candidate"] in ("H1", "H2", "H-R1")]
    assert len(old) == 3
    assert CT.counters(REG, FACTS)["throttle_used"] == 1


def test_the_throttle_is_a_real_rolling_window_not_the_whole_history():
    """Le throttle §5 est « ≤ 2 / mois GLISSANT ». Compter toute
    l'histoire bloquerait la machine pour toujours après deux candidats."""
    reg = [_line(candidate="OLD", status="FROZEN", ts="2026-01-05T00:00:00Z"),
           _line(candidate="NEW", status="FROZEN", ts="2026-08-28T00:00:00Z"),
           _line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    c = CT.counters(reg, [])
    assert c["throttle_used"] == 1, c
    assert c["frozen_since_origin"] == 2       # REF n'est pas gelé


def test_two_freezes_inside_the_window_fill_the_throttle():
    reg = [_line(candidate="A", status="FROZEN", ts="2026-08-20T00:00:00Z"),
           _line(candidate="B", status="FROZEN", ts="2026-08-25T00:00:00Z"),
           _line(candidate="C", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    assert CT.counters(reg, [])["throttle_used"] == 2


def test_an_upper_bound_inside_the_window_REFUSES_instead_of_guessing():
    """UNE BORNE NE PEUT PAS TRANCHER UN FREIN. Si tout ce qu'on sait est
    « gelé au plus tard le X » et que X tombe dans la fenêtre, on ignore si
    ce gel consomme un slot. Le générateur refuse plutôt que de choisir le
    côté qui l'arrange — c'est la garantie qui rend honnête l'usage de
    bornes pour H1/H2/H-R1."""
    facts = [{"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
              "program": "P", "frozen_at": "2026-08-28",
              "frozen_at_is_upper_bound": True, "source": "s"}]
    reg = [_line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    with pytest.raises(CT.TowerError) as e:
        CT.counters(reg, facts)
    assert "indécidable" in str(e.value)


def test_an_upper_bound_outside_the_window_is_decidable():
    facts = [{"kind": "freeze", "ts": "2026-09-01", "candidate": "X",
              "program": "P", "frozen_at": "2025-01-01",
              "frozen_at_is_upper_bound": True, "source": "s"}]
    reg = [_line(candidate="REF", status="EXPLORING",
                 ts="2026-09-01T00:00:00Z")]
    assert CT.counters(reg, facts)["throttle_used"] == 0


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
    bad.write_text(json.dumps({"kind": "freeze", "ts": "2026-09-01"})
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

def test_a_duplicate_freeze_is_refused():
    """Le dénominateur compte des candidats, pas des lignes. Un doublon
    gonflerait la pénalité de sélection — la seule direction qui n'est pas
    conservatrice, parce qu'elle fait paraître la machine plus prudente
    qu'elle ne l'est."""
    dup = FACTS + [dict(F.freezes(FACTS)[0])]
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


def test_append_of_a_duplicate_freeze_raises_BEFORE_writing_a_byte(tmp_path):
    """OBJECTION 4, et la récurrence exacte du défaut 2(d) du tour
    précédent : `append` validait la ligne seule ET le fichier existant,
    puis écrivait — sans jamais valider `existant + nouvelle`. Un doublon
    passait et rendait la source invalide APRÈS coup."""
    p = tmp_path / "MACHINE-FACTS.jsonl"
    for e in FACTS:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n")
    before = p.read_bytes()
    dup = dict(F.freezes(FACTS)[0])
    with pytest.raises(F.FactsError) as e:
        F.append(dup, path=p)
    assert "déjà déclaré gelé" in str(e.value)
    assert p.read_bytes() == before, "refusé, mais la ligne a été écrite"
    assert F.validate(p) == []


def test_both_sources_share_ONE_append_only_guarantee():
    """Ré-implémenter une propriété de sûreté par module revient à la
    re-dériver, et la moitié des dérivations seront fausses — celle-ci
    l'a été deux fois. Elle vit désormais à un seul endroit."""
    from openinterests.research.machine import appendonly
    import inspect
    assert "append_validated" in inspect.getsource(R.append)
    assert "append_validated" in inspect.getsource(F.append)
    src = inspect.getsource(appendonly.append_validated)
    assert "existing" in src and "after" in src


def test_a_valid_append_still_goes_through(tmp_path):
    p = tmp_path / "MACHINE-FACTS.jsonl"
    F.append({"kind": "machine_note", "ts": "2026-09-02", "slot": "kpi",
              "text": "x"}, path=p)
    assert len(F.load(p)) == 1 and F.validate(p) == []
