"""`docs/machine/REGISTRY.jsonl` — append-only, schéma, transitions légales.

Le test que `docs/MACHINE-V2.md` §4.1 nomme par son nom. Trois aspects,
trois familles de tests, plus la garantie qui compte le plus : le VRAI
fichier committé valide.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from openinterests.research.machine import registry as R   # noqa: E402


def _line(**kw):
    base = {"ts": "2026-09-01T07:00:00Z", "program": "M2",
            "candidate": "M2-C1", "stage": "S_EXPLORE",
            "event": "stage_enter", "commit": "abc1234",
            "sha_bundle": "0" * 16, "capital_engaged_usd": 0,
            "capital_max_loss_usd": 0, "outcomes": "visible",
            "next_gate": "S1 gate", "next_gate_earliest": "2026-09-03",
            "status": "EXPLORING", "owner_action": None}
    base.update(kw)
    return base


def _write(path, lines):
    path.write_text("".join(json.dumps(l, sort_keys=True) + "\n"
                            for l in lines), encoding="utf-8")


# --------------------------------------------------------------- schéma

def test_a_clean_line_has_no_schema_problem():
    assert R.validate_schema(_line()) == []


@pytest.mark.parametrize("kw,needle", [
    ({"status": "PROMOTED"}, "status inconnu"),
    ({"event": "promote"}, "event inconnu"),
    ({"outcomes": "half-sealed"}, "outcomes doit valoir"),
    ({"capital_engaged_usd": "1000"}, "doit être un nombre"),
    ({"capital_max_loss_usd": -1}, "négatif"),
    ({"ts": "hier"}, "horodatage"),
    ({"stage": ""}, "champ requis manquant"),
])
def test_the_schema_names_what_is_wrong(kw, needle):
    problems = R.validate_schema(_line(**kw))
    assert any(needle in p for p in problems), problems


def test_an_unannounced_field_is_surfaced_because_that_is_what_a_typo_is():
    problems = R.validate_schema(_line(capital_engaged_used=1))
    assert any("typo" in p for p in problems), problems


def test_a_missing_status_is_a_problem_not_a_default():
    """Un statut absent qui vaudrait EXPLORING par défaut inventerait un
    stage. `UNKNOWN` n'est jamais `FLAT` (CLAUDE.md §5)."""
    e = _line()
    del e["status"]
    assert any("status" in p for p in R.validate_schema(e))


# --------------------------------------------------- transitions légales

def test_the_whole_legal_path_validates():
    path = ["EXPLORING", "FROZEN", "STRESSED", "SHADOW", "MICRO_LIVE",
            "CHAMPION"]
    lines = [_line(status=s, stage="S_" + s) for s in path]
    assert R.validate_transitions(lines) == []


@pytest.mark.parametrize("pair", [
    ("FROZEN", "EXPLORING"),         # retour en arrière
    ("SHADOW", "STRESSED"),          # le « fix » qui reprend le stress
    ("MICRO_LIVE", "SHADOW"),
    ("CHAMPION", "MICRO_LIVE"),
    ("EXPLORING", "SHADOW"),         # stage sauté
    ("STRESSED", "MICRO_LIVE"),      # shadow sauté
    ("FROZEN", "CHAMPION"),
    ("SHADOW", "INDETERMINATE"),     # verdict terminal réservé à S4
    ("EXPLORING", "CHAMPION"),
])
def test_illegal_transitions_are_refused(pair):
    a, b = pair
    lines = [_line(status=a, stage="S_" + a), _line(status=b, stage="S_" + b)]
    problems = R.validate_transitions(lines)
    assert any("ILLÉGALE" in p for p in problems), (pair, problems)


def test_going_backwards_is_never_legal_anywhere_in_the_graph():
    """§2 : « Un retour en arrière n'existe pas : un candidat modifié est
    un candidat neuf. » Vérifié sur le GRAPHE, pas sur des exemples — un
    ajout futur d'arête ne peut pas rouvrir une marche arrière sans faire
    tomber ce test."""
    order = {s: i for i, s in enumerate(
        ("EXPLORING", "FROZEN", "STRESSED", "SHADOW", "MICRO_LIVE",
         "CHAMPION"))}
    for src, dests in R.LEGAL_TRANSITIONS.items():
        for d in dests:
            if src in order and d in order:
                assert order[d] > order[src], f"{src} -> {d} recule"


def test_kill_is_reachable_from_every_live_stage():
    """Les flèches KILL en pointillés de §2 partent de TOUS les stages, y
    compris S5 : un champion garde les kills hérités K3/K4/K5 (§S5.6)."""
    for st in ("EXPLORING", "FROZEN", "STRESSED", "SHADOW", "MICRO_LIVE",
               "CHAMPION"):
        assert "KILLED" in R.LEGAL_TRANSITIONS[st], st


def test_indeterminate_comes_only_from_micro_live():
    froms = [s for s, d in R.LEGAL_TRANSITIONS.items() if "INDETERMINATE" in d]
    assert froms == ["MICRO_LIVE"], froms


def test_a_terminal_verdict_closes_the_candidate_for_good():
    for term in R.TERMINAL:
        lines = [_line(status="MICRO_LIVE", stage="S4"),
                 _line(status=term, stage="S4", event="kill"),
                 _line(status="CHAMPION", stage="S5")]
        problems = R.validate_transitions(lines)
        assert any("TERMINAL" in p for p in problems), (term, problems)


def test_a_note_or_a_block_cannot_move_the_status():
    """Un `block` est une mise en attente pendant revue (§S3.6), pas un
    stage. S'il pouvait déplacer le statut, BLOCK deviendrait un stage
    silencieux que la state machine ne connaît pas."""
    for ev in ("note", "block"):
        lines = [_line(status="SHADOW", stage="S3"),
                 _line(status="MICRO_LIVE", stage="S4", event=ev)]
        problems = R.validate_transitions(lines)
        assert any("change le statut" in p for p in problems), (ev, problems)


def test_a_kill_event_must_land_on_killed():
    lines = [_line(status="SHADOW", stage="S3"),
             _line(status="MICRO_LIVE", stage="S4", event="kill")]
    assert any("event `kill`" in p for p in R.validate_transitions(lines))


def test_two_candidates_do_not_contaminate_each_others_state():
    """Le parallélisme est SANS PARTAGE D'ÉTAT (§5, dernier paragraphe).
    Un validateur qui suivrait un seul statut global refuserait deux
    candidats vivants — ou pire, en laisserait passer un illégal."""
    lines = [_line(candidate="A", status="EXPLORING"),
             _line(candidate="B", status="EXPLORING"),
             _line(candidate="A", status="FROZEN", stage="S1"),
             _line(candidate="B", status="FROZEN", stage="S1"),
             _line(candidate="A", status="STRESSED", stage="S2")]
    assert R.validate_transitions(lines) == []


def test_file_order_is_the_chronology_not_the_timestamp(tmp_path):
    """Le fichier est append-only : sa CHRONOLOGIE est son ordre. Trier
    par `ts` laisserait une ligne antidatée réécrire l'histoire sans
    toucher un octet du passé."""
    lines = [_line(status="EXPLORING", ts="2026-09-05T00:00:00Z"),
             _line(status="FROZEN", stage="S1", ts="2026-09-01T00:00:00Z")]
    assert R.validate_transitions(lines) == []


# ------------------------------------------------------- append-only

def test_append_never_rewrites_a_single_byte_of_the_past(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING")])
    before = p.read_bytes()
    R.append(_line(status="FROZEN", stage="S1"), path=p)
    after = p.read_bytes()
    assert after.startswith(before), (
        "l'append a modifié l'existant — un registre réécrivable ne prouve "
        "rien de ce qui était cru le jour même")
    assert len(R.load(p)) == 2


def test_append_refuses_an_illegal_transition_and_writes_nothing(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="SHADOW", stage="S3")])
    before = p.read_bytes()
    with pytest.raises(R.RegistryError) as e:
        R.append(_line(status="STRESSED", stage="S2"), path=p)
    assert "ILLÉGALE" in str(e.value)
    assert p.read_bytes() == before, "refus, mais la ligne a été écrite"


def test_append_refuses_a_malformed_line_and_writes_nothing(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING")])
    before = p.read_bytes()
    with pytest.raises(R.RegistryError):
        R.append(_line(status="FROZEN", stage="S1", outcomes="peut-être"),
                 path=p)
    assert p.read_bytes() == before


def test_append_does_not_choke_on_a_registry_that_was_already_dirty(tmp_path):
    """Un registre déjà porteur d'un problème ne doit pas bloquer une
    ligne LÉGALE : sinon la seule issue serait d'éditer le passé, c'est-
    à-dire exactement ce que l'append-only interdit."""
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="SHADOW", stage="S3"),
               _line(status="STRESSED", stage="S2")])   # déjà illégal
    R.append(_line(status="SHADOW", stage="S3"), path=p)
    assert len(R.load(p)) == 3


def test_an_unparseable_line_raises_instead_of_being_dropped(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    p.write_text('{"ts": "2026-09-01"}\nnot json at all\n', encoding="utf-8")
    with pytest.raises(R.RegistryError):
        R.load(p)


# ----------------------------------------------- le fichier réel du dépôt

def test_the_committed_registry_validates():
    """Le seul test qui protège la vérité de la machine. Un validateur
    vert sur des fixtures et rouge sur le fichier réel ne valide rien."""
    problems = R.validate(R.DEFAULT_PATH)
    assert problems == [], problems


def test_m1c1_is_flagged_as_entering_outside_the_front_of_the_pipeline():
    """M1-C1 entre le registre en SHADOW — c'est LÉGITIME (grandfathered
    sous son protocole propre) et ça doit rester VISIBLE : le jour où un
    candidat non-grandfathered fait pareil, c'est un stage sauté."""
    adv = R.entry_point_advisories(R.load(R.DEFAULT_PATH))
    assert any("M1-C1" in a for a in adv), adv
