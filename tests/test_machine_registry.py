"""`docs/history/machine/REGISTRY.jsonl` — append-only, schéma, transitions légales.

Le test que `docs/history/MACHINE-V2.md` §4.1 nomme par son nom. Trois aspects,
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
    """Une ligne saine. `stage` suit AUTOMATIQUEMENT `status` (convention
    §4.1 `S_<STATUS>`, désormais vérifiée) sauf mention explicite."""
    base = {"ts": "2026-09-01T07:00:00Z", "program": "M2",
            "candidate": "M2-C1", "event": "stage_enter",
            "commit": "abc1234", "sha_bundle": "0" * 16,
            "capital_engaged_usd": 0, "capital_max_loss_usd": 0,
            "outcomes": "visible", "next_gate": "S1 gate",
            "next_gate_earliest": "2026-09-03", "status": "EXPLORING",
            "owner_action": None}
    base.update(kw)
    base.setdefault("stage", "S_" + str(base.get("status")))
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
    lines = [_line(status=s) for s in path]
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
    lines = [_line(status=a), _line(status=b)]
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
        lines = [_line(status="MICRO_LIVE"),
                 _line(status=term, event="kill"),
                 _line(status="CHAMPION")]
        problems = R.validate_transitions(lines)
        assert any("TERMINAL" in p for p in problems), (term, problems)


def test_a_note_or_a_block_cannot_move_the_status():
    """Un `block` est une mise en attente pendant revue (§S3.6), pas un
    stage. S'il pouvait déplacer le statut, BLOCK deviendrait un stage
    silencieux que la state machine ne connaît pas."""
    for ev in ("note", "block"):
        lines = [_line(status="SHADOW"),
                 _line(status="MICRO_LIVE", event=ev)]
        problems = R.validate_transitions(lines)
        assert any("change le statut" in p for p in problems), (ev, problems)


def test_a_kill_event_must_land_on_killed():
    lines = [_line(status="SHADOW"),
             _line(status="MICRO_LIVE", event="kill")]
    assert any("event `kill`" in p for p in R.validate_transitions(lines))


def test_two_candidates_do_not_contaminate_each_others_state():
    """Le parallélisme est SANS PARTAGE D'ÉTAT (§5, dernier paragraphe).
    Un validateur qui suivrait un seul statut global refuserait deux
    candidats vivants — ou pire, en laisserait passer un illégal."""
    lines = [_line(candidate="A", status="EXPLORING"),
             _line(candidate="B", status="EXPLORING"),
             _line(candidate="A", status="FROZEN"),
             _line(candidate="B", status="FROZEN"),
             _line(candidate="A", status="STRESSED")]
    assert R.validate_transitions(lines) == []


def test_file_order_is_the_chronology_not_the_timestamp(tmp_path):
    """Le fichier est append-only : sa CHRONOLOGIE est son ordre. Trier
    par `ts` laisserait une ligne antidatée réécrire l'histoire sans
    toucher un octet du passé."""
    lines = [_line(status="EXPLORING", ts="2026-09-05T00:00:00Z"),
             _line(status="FROZEN", ts="2026-09-01T00:00:00Z")]
    assert R.validate_transitions(lines) == []


# ------------------------------------------------------- append-only

def test_append_never_rewrites_a_single_byte_of_the_past(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING")])
    before = p.read_bytes()
    R.append(_line(status="FROZEN"), path=p)
    after = p.read_bytes()
    assert after.startswith(before), (
        "l'append a modifié l'existant — un registre réécrivable ne prouve "
        "rien de ce qui était cru le jour même")
    assert len(R.load(p)) == 2


def test_append_refuses_an_illegal_transition_and_writes_nothing(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING"), _line(status="FROZEN"),
               _line(status="STRESSED"), _line(status="SHADOW")])
    before = p.read_bytes()
    with pytest.raises(R.RegistryError) as e:
        R.append(_line(status="STRESSED"), path=p)   # retour en arrière
    assert "ILLÉGALE" in str(e.value)
    assert p.read_bytes() == before, "refus, mais la ligne a été écrite"


def test_append_refuses_a_malformed_line_and_writes_nothing(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING")])
    before = p.read_bytes()
    with pytest.raises(R.RegistryError):
        R.append(_line(status="FROZEN", outcomes="peut-être"),
                 path=p)
    assert p.read_bytes() == before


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


# --------------------------- OBJECTION 2 : les invariants durcis

def test_only_a_NAMED_grandfathered_candidate_may_enter_above_exploring():
    """Le grandfathering est une exception NOMMÉE, jamais une dérogation
    générale. M1-C1 entre en SHADOW parce qu'il est dans GRANDFATHERED ;
    n'importe qui d'autre a sauté les stages censés pouvoir le tuer."""
    assert R.GRANDFATHERED == ("M1-C1",)
    ok = [_line(candidate="M1-C1", status="SHADOW")]
    assert R.validate_transitions(ok) == []
    bad = [_line(candidate="M2-C1", status="SHADOW")]
    problems = R.validate_transitions(bad)
    assert any("EXPLORING" in p and "GRANDFATHERED" in p for p in problems), \
        problems


def test_a_note_saying_grandfathered_does_not_grant_the_exception():
    """La dérogation ne s'auto-attribue pas : écrire « grandfathered »
    dans une note serait exactement la porte de sortie qu'un candidat
    pressé emprunterait."""
    bad = [_line(candidate="M3-C1", status="SHADOW",
                 note="grandfathered: je le dis moi-même")]
    assert any("GRANDFATHERED" in p for p in R.validate_transitions(bad))


def test_the_bundle_hash_is_immutable_for_a_given_candidate():
    """§1.1 : le candidat EST le sha256 de son bundle ; « toute
    modification = nouveau candidat, nouveau T0, preuve antérieure
    annulée ». Un bundle qui change sous un nom constant est la chose la
    plus rentable à falsifier ici : elle fait hériter à un candidat
    modifié les stages que l'ancien avait franchis."""
    lines = [_line(status="EXPLORING", sha_bundle="a" * 16),
             _line(status="FROZEN", sha_bundle="b" * 16)]
    problems = R.validate_transitions(lines)
    assert any("sha_bundle change" in p for p in problems), problems


def test_the_same_bundle_across_stages_is_fine():
    lines = [_line(status="EXPLORING", sha_bundle="a" * 16),
             _line(status="FROZEN", sha_bundle="a" * 16),
             _line(status="STRESSED", sha_bundle="a" * 16)]
    assert R.validate_transitions(lines) == []


def test_sha_bundle_is_a_required_field():
    e = _line()
    del e["sha_bundle"]
    assert any("sha_bundle" in p for p in R.validate_schema(e))


def test_a_kill_event_that_does_not_kill_is_caught_even_without_a_move():
    """LE TROU DE LA PREMIÈRE VERSION : le contrôle `kill` vivait dans la
    branche des transitions et n'était atteint que si le statut changeait.
    Un `kill` sur une ligne dont le statut ne bouge pas passait."""
    lines = [_line(status="SHADOW"),
             _line(status="SHADOW", event="kill")]
    assert any("event `kill`" in p for p in R.validate_transitions(lines))


def test_a_kill_event_on_the_very_first_line_is_also_caught():
    lines = [_line(candidate="M1-C1", status="SHADOW", event="kill")]
    assert any("event `kill`" in p for p in R.validate_transitions(lines))


def test_a_killed_status_must_be_carried_by_a_kill_event():
    lines = [_line(status="EXPLORING"),
             _line(status="KILLED", event="note")]
    assert any("s'écrit `kill`" in p for p in R.validate_transitions(lines))


def test_stage_and_status_may_not_diverge():
    """Une ligne où les deux divergent est une ligne que la Control Tower
    afficherait comme un stage où le candidat n'est pas."""
    assert any("divergent" in p for p in
               R.validate_schema(_line(status="SHADOW", stage="S_MICRO_LIVE")))
    assert R.validate_schema(_line(status="SHADOW", stage="S_SHADOW")) == []


def test_append_refuses_to_write_on_top_of_an_ALREADY_invalid_registry(
        tmp_path):
    """OBJECTION 2(d), VALIDE — et mon rapport précédent la décrivait mal.
    L'ancienne version soustrayait les problèmes préexistants et ne
    rejetait que les nouveaux, au motif qu'un refus total ne laisserait
    d'issue qu'en éditant le passé. Faux deux fois : le seul écrivain de
    ce fichier est `append`, donc un registre invalide a été édité à la
    main ; et la Control Tower refuse déjà de le rendre. Un registre
    corrompu arrête la machine et remonte à Vincent."""
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="SHADOW"), _line(status="STRESSED")])  # illégal
    before = p.read_bytes()
    with pytest.raises(R.RegistryError) as e:
        R.append(_line(status="SHADOW"), path=p)
    assert "INVALIDE" in str(e.value)
    assert p.read_bytes() == before


def test_append_still_works_on_a_clean_registry(tmp_path):
    p = tmp_path / "REGISTRY.jsonl"
    _write(p, [_line(status="EXPLORING")])
    R.append(_line(status="FROZEN"), path=p)
    assert len(R.load(p)) == 2 and R.validate(p) == []
