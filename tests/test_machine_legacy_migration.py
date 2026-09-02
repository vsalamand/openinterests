"""§5bis — LA RÉ-INSTANCIATION LEGACY, DU CÔTÉ DU REGISTRE ET DE LA TOUR.

MACHINE-V2 R3 §5bis autorise UNE ré-instanciation sous V2, à règle
strictement identique, d'un candidat gelé avant V2 et encore vivant. Elle
« ne consomme pas le quota mensuel de nouveaux gels, qui continue de
s'appliquer intégralement aux nouvelles hypothèses », et elle compte
« partout ailleurs » — dénominateur de sélection, M, budget S1 du
programme.

§7.7 ne nommait que le compteur de throttle. Deux autres pièces du harnais
refusaient la migration sans qu'on l'ait vu, et les deux échouaient dans la
direction opposée à celle du throttle — vers le REFUS TOTAL, pas vers la
permission :

  - `registry.validate_schema` traitait `derived_from` comme un champ hors
    gabarit §4.1, donc un « typo ? ». `build` refuse de dessiner une source
    qui ne valide pas : la ligne de filiation exigée par §5bis.8 aurait
    rendu la Control Tower INAFFICHABLE ;
  - `validate_transitions` exigeait que tout candidat non grandfathered
    entre en EXPLORING. Un migré n'explore jamais (§5bis.4 : « S1 est
    déclaré consommé par référence au registre d'essais legacy ») ; son
    entrée EST son gel (§5bis.6 : nouveau T0 = commit de gel du bundle V2).

LA PROPRIÉTÉ CENTRALE, ÉNONCÉE UNE FOIS
---------------------------------------
    L'exemption de throttle se MÉRITE par une filiation complète et
    auditable. La seule présence d'une clé `derived_from` ne l'accorde
    jamais : une filiation malformée FAIT LEVER, elle ne fait jamais
    baisser le compteur.

C'est la direction qui compte. Les quatre défauts déjà corrigés sur le
frein §5 allaient tous vers le sous-comptage, « la direction qui accorde
la permission » (docstring de `counters`). Une exemption est du
sous-comptage par construction : elle doit donc être la chose la mieux
gardée du fichier.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import control_tower as CT  # noqa: E402
from openinterests.research.machine import facts as F           # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402

FILIATION = {"candidate": "M1-C1", "sha_bundle_legacy": "3d029f3e7bdb1fcc",
             "sha_rule": "a51607cdd078201d", "commit": "719407c"}


def _line(**kw):
    base = {"ts": "2026-09-02T00:00:00Z", "program": "M1",
            "candidate": "M1-C1-V2", "stage": "S_FROZEN",
            "event": "stage_enter", "commit": "abc1234",
            "sha_bundle": "beef0001beef0001", "capital_engaged_usd": 0,
            "capital_max_loss_usd": 0, "outcomes": "visible",
            "status": "FROZEN"}
    base.update(kw)
    return base


def _freeze_fact(candidate, frozen_at, **kw):
    f = {"kind": "freeze", "ts": "2026-09-02T12:00:00Z",
         "candidate": candidate, "program": "M1", "frozen_at": frozen_at,
         "frozen_at_is_upper_bound": False, "source": "test"}
    f.update(kw)
    return f


def _asof(when="2026-09-02T12:00:00Z"):
    return [{"kind": "as_of", "ts": "2026-09-02T12:00:00Z", "as_of": when,
             "source": "test"}]


# ------------------------------------------------ le registre accepte §5bis

def test_a_filiation_is_a_known_field_not_a_suspected_typo():
    """Sans ça, la Control Tower refuse de se dessiner le jour du gel."""
    assert R.validate_schema(_line(derived_from=FILIATION)) == []


def test_a_migrated_candidate_enters_the_registry_AT_ITS_FREEZE():
    """§5bis.4 + §5bis.6 : S1 consommé par référence, nouveau T0 = commit
    de gel. Il n'y a donc pas d'EXPLORING à traverser — mais il y a S2, et
    entrer en FROZEN est exactement ce qui l'y oblige."""
    assert R.validate_transitions([_line(derived_from=FILIATION)]) == []


def test_the_migrated_candidate_still_has_to_survive_S2():
    """L'exemption porte sur le throttle, jamais sur le crash-test."""
    entries = [_line(derived_from=FILIATION),
               _line(derived_from=FILIATION, stage="S_STRESSED",
                     status="STRESSED", ts="2026-09-03T00:00:00Z"),
               _line(derived_from=FILIATION, stage="S_SHADOW",
                     status="SHADOW", ts="2026-09-03T01:00:00Z")]
    assert R.validate_transitions(entries) == []


# ---------------------------------------------- ce que le registre refuse

@pytest.mark.parametrize("stage,status", [
    ("S_STRESSED", "STRESSED"), ("S_SHADOW", "SHADOW"),
    ("S_MICRO_LIVE", "MICRO_LIVE"), ("S_CHAMPION", "CHAMPION")])
def test_a_filiation_opens_FROZEN_and_nothing_above_it(stage, status):
    """La dérogation est exactement d'un cran. Un migré qui apparaîtrait
    en SHADOW aurait sauté le stress historique — le seul stage qui, sur
    fenêtres brûlées, peut encore le tuer."""
    problems = R.validate_transitions(
        [_line(derived_from=FILIATION, stage=stage, status=status)])
    assert problems and "EXPLORING" in problems[0]


def test_a_candidate_without_filiation_still_cannot_start_frozen():
    """Non-régression du garde-fou d'origine : un challenger ordinaire qui
    apparaît gelé a sauté S1 et son registre d'essais."""
    problems = R.validate_transitions([_line()])
    assert problems and "EXPLORING" in problems[0]


@pytest.mark.parametrize("bad", [
    "dérivé de M1-C1", 42, [], {},
    {"candidate": "M1-C1"},
    {k: v for k, v in FILIATION.items() if k != "commit"},
    dict(FILIATION, sha_rule=""),
])
def test_a_malformed_filiation_is_a_schema_error(bad):
    """Une filiation incomplète n'est pas auditable ; §5bis.8 exige les
    quatre. Et une filiation qu'on ne peut pas auditer ne peut pas non
    plus exempter."""
    assert R.validate_schema(_line(derived_from=bad)) != []


def test_a_malformed_filiation_does_NOT_buy_the_entry_point():
    """Le garde le plus important des deux : si une filiation malformée
    ouvrait quand même FROZEN, `derived_from: "peu importe"` suffirait à
    sauter S1."""
    problems = R.validate_transitions([_line(derived_from={"x": 1})])
    assert problems and "EXPLORING" in problems[0]


def test_a_filiation_naming_the_candidate_itself_is_refused():
    """Un candidat dérivé de lui-même n'a pas d'ancêtre : il en a
    l'apparence, et l'apparence est ce qui achèterait l'exemption."""
    self_ref = dict(FILIATION, candidate="M1-C1-V2")
    assert R.validate_schema(_line(derived_from=self_ref)) != []


def test_a_filiation_that_changes_under_a_constant_name_is_refused():
    """Même protection que `sha_bundle` (§1.1) : la filiation fait partie
    de l'identité du migré. La voir changer, c'est voir une ascendance
    réécrite après coup."""
    entries = [_line(derived_from=FILIATION),
               _line(derived_from=dict(FILIATION, candidate="H1"),
                     stage="S_STRESSED", status="STRESSED",
                     ts="2026-09-03T00:00:00Z")]
    problems = R.validate_transitions(entries)
    assert any("derived_from" in p for p in problems)


# -------------------------------- les trois auditeurs disent la même chose

@pytest.mark.parametrize("bad", [
    "dérivé de M1-C1", 42, [], {}, {"candidate": "M1-C1"},
    {k: v for k, v in FILIATION.items() if k != "commit"},
    dict(FILIATION, sha_rule=""), dict(FILIATION, note="pratique"),
])
def test_registry_facts_and_prereg_judge_a_filiation_IDENTICALLY(bad):
    """§5bis.8 fait porter LA MÊME filiation à la ligne prereg et à la
    ligne registre. Trois vérifications écrites séparément divergent : une
    filiation passerait l'une et échouerait l'autre, et une source
    deviendrait invalide APRÈS avoir été acceptée — le registre est
    append-only, il n'y aurait pas de retour en arrière.

    C'est la classe de défaut la plus coûteuse de ce dépôt : le même fait
    sur deux surfaces, corrigé sur une seule."""
    from openinterests.research import prereg

    assert (R.validate_schema(_line(derived_from=bad)) != []
            and F.validate_entry(_freeze_fact("M1-C1-V2", "2026-09-02T10:00:00Z",
                                              derived_from=bad)) != []
            and prereg.filiation_shape_problems(bad, "M1-C1-V2") != [])


def test_the_field_list_has_exactly_one_definition():
    from openinterests.research import prereg
    assert R.DERIVED_FROM_FIELDS is prereg.DERIVED_FROM_FIELDS


# ------------------------------------------------------ les faits de gel

def test_a_freeze_fact_may_carry_its_filiation():
    assert F.validate_entry(
        _freeze_fact("M1-C1-V2", "2026-09-02T10:00:00Z",
                     derived_from=FILIATION)) == []


def test_a_freeze_fact_with_a_malformed_filiation_is_refused():
    assert F.validate_entry(
        _freeze_fact("M1-C1-V2", "2026-09-02T10:00:00Z",
                     derived_from={"candidate": "M1-C1"})) != []


# ------------------------------------------- le throttle, et lui seul

def _sources_with_migration():
    """Les quatre gels réels + la ré-instanciation, tous dans la fenêtre
    glissante. C'est la situation exacte du gel du migré."""
    facts = _asof() + [
        _freeze_fact("H1", "2026-08-31T12:20:28+02:00", program="Exp1"),
        _freeze_fact("H2", "2026-08-31T12:20:28+02:00", program="Exp1"),
        _freeze_fact("H-R1", "2026-08-31T14:38:46+02:00", program="Exp2"),
        _freeze_fact("M1-C1", "2026-08-31T22:57:00+02:00"),
    ]
    reg = [_line(derived_from=FILIATION)]
    return reg, facts


def test_a_conforming_migration_does_not_consume_a_freeze_slot():
    """§5bis, la clause elle-même. Sans ce comportement, le gel du migré
    ferait passer le frein de 4/2 à 5/2 — en punissant une
    ré-instanciation qui n'ajoute aucune hypothèse."""
    reg, facts = _sources_with_migration()
    c = CT.counters(reg, facts)
    assert c["throttle_used"] == 4
    assert "M1-C1-V2" not in c["throttle_candidates"]
    assert c["throttle_migrations"] == ["M1-C1-V2"]


def test_the_migration_counts_EVERYWHERE_ELSE():
    """« elle compte partout ailleurs » : dénominateur de sélection (donc
    M à l'entrée en S4), et le dossier de scale la cite comme les autres.
    Une exemption qui déborderait sur le dénominateur effacerait une
    tentative réelle."""
    reg, facts = _sources_with_migration()
    c = CT.counters(reg, facts)
    assert c["frozen_since_origin"] == 5
    assert "M1-C1-V2" in {r["candidate"] for r in c["denominator_rows"]}


def test_only_a_WELL_FORMED_filiation_is_exempt():
    """LA PROPRIÉTÉ CENTRALE. Une filiation malformée n'obtient pas
    l'exemption : elle FAIT LEVER. Le refus est la seule issue sûre —
    l'exclure serait sous-compter le frein, la compter en silence
    masquerait une source corrompue."""
    reg, facts = _sources_with_migration()
    reg = [_line(derived_from={"candidate": "M1-C1"})]
    with pytest.raises(CT.TowerError, match="filiation"):
        CT.counters(reg, facts)


def test_a_freeze_fact_can_be_exempt_the_same_way_and_says_so():
    """Le migré finira par avoir sa ligne FROZEN au registre ; mais la
    même exemption doit valoir si le gel n'est connu que par un fait,
    sinon la règle dépendrait de QUEL fichier porte le gel."""
    _, facts = _sources_with_migration()
    facts = facts + [_freeze_fact("M1-C1-V2", "2026-09-02T10:00:00Z",
                                  derived_from=FILIATION)]
    c = CT.counters([], facts)
    assert c["throttle_used"] == 4
    assert c["frozen_since_origin"] == 5


def test_the_page_names_the_exemption_out_loud():
    """Un frein qu'on relâche en silence est un frein qu'on a retiré. La
    page dit combien de gels sont hors throttle, et pourquoi."""
    reg, facts = _sources_with_migration()
    page = CT.render(reg, facts)
    assert "§5bis" in page and "M1-C1-V2" in page


def test_the_throttle_still_reads_exceeded_at_four():
    """Non-régression : l'exemption ne doit pas faire redescendre le frein
    réellement franchi par H1, H2, H-R1 et M1-C1."""
    reg, facts = _sources_with_migration()
    assert CT.counters(reg, facts)["throttle_exceeded"] is True
    assert "DÉPASSÉ" in CT.render(reg, facts)


def test_a_new_hypothesis_still_pays_the_full_throttle():
    """« Le throttle mensuel continue de s'appliquer intégralement à toute
    nouvelle hypothèse et à tout nouveau candidat de recherche. »"""
    reg, facts = _sources_with_migration()
    reg = reg + [_line(candidate="M2-C1", program="M2", stage="S_EXPLORING",
                       status="EXPLORING", sha_bundle="feed0002feed0002",
                       ts="2026-09-02T02:00:00Z"),
                 _line(candidate="M2-C1", program="M2",
                       sha_bundle="feed0002feed0002",
                       ts="2026-09-02T03:00:00Z")]
    c = CT.counters(reg, facts)
    assert c["throttle_used"] == 5
    assert "M2-C1" in c["throttle_candidates"]
