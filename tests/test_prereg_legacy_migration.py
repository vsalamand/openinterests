"""LE VERROU « UN SEUL CANDIDAT » FACE À LA CLAUSE §5bis DE MACHINE V2.

`prereg.py` porte un verrou daté du comex du 2026-08-16 (ère v4) : une
seule `candidate_rule` ouverte à la fois. MACHINE-V2 R3 §5bis autorise UNE
ré-instanciation, à règle strictement identique, d'un candidat gelé avant
V2 et encore vivant — et §5bis.11 exige explicitement que **le legacy
continue intact** pendant que le migré vit. Les deux sont donc ouverts en
même temps, ce que le verrou de 2026-08-16 refuse.

`docs/MACHINE-V2.md` §7.7 nomme ce conflit et le classe « amendement de
harnais versionné requis AVANT toute migration ». C'est ce que ce fichier
épingle.

CE QUI EST TESTÉ N'EST PAS « LA MIGRATION PASSE »
------------------------------------------------
Le défaut facile serait de désarmer le verrou. La propriété due au
protocole est plus étroite, et c'est elle qui est testée :

    Le verrou ne cède QUE devant une filiation §5bis complète, auditable
    dans le fichier lui-même, et UNE SEULE FOIS par candidat legacy.
    Toute autre deuxième candidate reste refusée, exactement comme avant.

Chaque refus ci-dessous est une manière dont une hypothèse neuve pourrait
se déguiser en migration pour échapper au frein anti-multiple-testing.
"""
from __future__ import annotations

import pytest

from openinterests.research import prereg

COMMON = dict(hypothesis="h", threshold=0, population="pop",
              exclusions="none", metric="R")

#: La filiation exigée par §5bis.8 : « ligne prereg et ligne registre
#: portent le nom et le `sha_bundle` du legacy, le hash de règle commun,
#: et le commit épinglé du code de règle ».
FILIATION = {"candidate": "legacy-c1", "sha_bundle_legacy": "3d029f3e7bdb1fcc",
             "sha_rule": "aaaabbbbccccdddd", "commit": "719407c"}


def _legacy(p, name="legacy-c1", ts="2026-08-31T22:57:00Z"):
    return prereg.register(p, name=name, ts=ts, kind=prereg.CANDIDATE,
                           axes={"oi": "+"}, **COMMON)


# ------------------------------------------------------ ce que §5bis ouvre

def test_a_conforming_legacy_migration_registers_beside_its_legacy(tmp_path):
    """§5bis.11 : « le legacy continue intact ». Les deux coexistent."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    migre = prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                            kind=prereg.CANDIDATE, axes={"oi": "+"},
                            derived_from=FILIATION, **COMMON)

    assert migre["derived_from"] == FILIATION
    assert {e["name"] for e in prereg.open_candidates(prereg.load(p))} == {
        "legacy-c1", "migre-v2"}
    # La filiation est HASHÉE comme le reste : la retoucher après coup se
    # voit (§5bis.8 « auditable »).
    assert not any(e.get("tampered") for e in prereg.load(p))


def test_the_legacy_stays_closable_while_the_migrated_one_lives(tmp_path):
    """Avec deux candidates ouvertes, fermer l'une ne doit pas exiger
    qu'elle soit « la » candidate active — cette notion n'existe plus."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                    kind=prereg.CANDIDATE, axes={"oi": "+"},
                    derived_from=FILIATION, **COMMON)

    prereg.close_candidate(p, name="migre-v2", verdict="KILL S2",
                           ts="2026-09-03T00:00:00Z")
    assert [e["name"] for e in prereg.open_candidates(prereg.load(p))] == [
        "legacy-c1"]
    # §5bis.12 : « un KILL du migré n'arrête pas le legacy ».
    assert prereg.active_candidate(prereg.load(p))["name"] == "legacy-c1"


# --------------------------------------------- ce que §5bis n'ouvre PAS

def test_a_plain_second_candidate_is_still_refused(tmp_path):
    """Le verrou de 2026-08-16 tient pour tout le reste. Sans lui, §5bis
    ne serait pas une clause de migration mais une porte ouverte."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    with pytest.raises(ValueError, match="legacy-c1"):
        prereg.register(p, name="hypothese-neuve", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"}, **COMMON)


def test_a_filiation_naming_nobody_is_refused(tmp_path):
    """Une filiation qui ne pointe sur aucune entrée du registre n'est pas
    auditable : elle se contente d'affirmer un ancêtre."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    bad = dict(FILIATION, candidate="candidat-fantome")
    with pytest.raises(ValueError, match="candidat-fantome"):
        prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=bad, **COMMON)


def test_an_incomplete_filiation_is_refused_field_by_field(tmp_path):
    """§5bis.8 énumère quatre choses. Trois sur quatre ne sont pas une
    filiation auditable — elles sont une filiation qu'il faut croire."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    for missing in FILIATION:
        partial = {k: v for k, v in FILIATION.items() if k != missing}
        with pytest.raises(ValueError, match=missing):
            prereg.register(p, name=f"migre-sans-{missing}",
                            ts="2026-09-02T00:00:00Z", kind=prereg.CANDIDATE,
                            axes={"oi": "+"}, derived_from=partial, **COMMON)


def test_a_second_migration_of_the_same_legacy_is_refused(tmp_path):
    """§5bis : « UNE SEULE FOIS », et §5bis.10 « aucune troisième
    ré-instanciation ». Sans ce refus, le quota mensuel se contourne en
    migrant le même ancêtre autant de fois qu'on veut."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                    kind=prereg.CANDIDATE, axes={"oi": "+"},
                    derived_from=FILIATION, **COMMON)
    with pytest.raises(ValueError, match="déjà"):
        prereg.register(p, name="migre-v2-bis", ts="2026-09-03T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=FILIATION, **COMMON)


def test_a_second_migration_is_refused_even_after_the_first_is_killed(
        tmp_path):
    """« UNE SEULE FOIS » compte les ré-instanciations, pas les vivantes.
    Un migré tué a consommé l'unique occasion — sinon un KILL en S2
    deviendrait un droit de rejouer, ce que §S2.10 refuse déjà au niveau
    du programme."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                    kind=prereg.CANDIDATE, axes={"oi": "+"},
                    derived_from=FILIATION, **COMMON)
    prereg.close_candidate(p, name="migre-v2", verdict="KILL S2",
                           ts="2026-09-03T00:00:00Z")
    with pytest.raises(ValueError, match="déjà"):
        prereg.register(p, name="migre-v2-ter", ts="2026-09-04T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=FILIATION, **COMMON)


def test_a_migration_of_a_migrated_candidate_is_refused(tmp_path):
    """§5bis.10 : « tout candidat dérivé d'un candidat migré est un
    candidat V2 ORDINAIRE : throttle plein ». Une chaîne de filiations
    ferait du throttle une formalité."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                    kind=prereg.CANDIDATE, axes={"oi": "+"},
                    derived_from=FILIATION, **COMMON)
    chained = dict(FILIATION, candidate="migre-v2")
    with pytest.raises(ValueError, match="migre-v2"):
        prereg.register(p, name="petit-fils", ts="2026-09-04T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=chained, **COMMON)


def test_a_closed_legacy_cannot_be_migrated(tmp_path):
    """§5bis exige un legacy VIVANT (aucun verdict). Une fermeture EST un
    verdict rendu : migrer après coup ressusciterait une preuve close."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    prereg.close_candidate(p, name="legacy-c1", verdict="KILL",
                           ts="2026-09-01T00:00:00Z")
    with pytest.raises(ValueError, match="legacy-c1"):
        prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=FILIATION, **COMMON)


def test_a_migration_still_declares_its_expected_signs(tmp_path):
    """La filiation ne dispense d'aucune obligation ordinaire : §5bis.3
    exige des signes attendus IDENTIQUES, donc présents."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    with pytest.raises(ValueError, match="axes"):
        prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, derived_from=FILIATION,
                        **COMMON)


def test_a_filiation_on_a_non_candidate_line_is_refused(tmp_path):
    """Une filiation portée par une lecture ordinaire n'est vérifiée par
    rien et ne dispense de rien : elle ne pourrait que tromper un lecteur
    du registre. Le registre refuse d'écrire ce qu'il ne contrôle pas."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    with pytest.raises(ValueError, match="derived_from"):
        prereg.register(p, name="lecture", ts="2026-09-02T00:00:00Z",
                        exploratory=True, derived_from=FILIATION, **COMMON)


def test_a_filiation_that_is_not_an_object_is_refused(tmp_path):
    """Une chaîne « dérivé de M1-C1 » se lit, ne se vérifie pas."""
    p = tmp_path / "prereg.jsonl"
    _legacy(p)
    with pytest.raises(ValueError, match="derived_from"):
        prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from="dérivé de legacy-c1", **COMMON)


def test_the_first_candidate_may_not_claim_a_filiation_out_of_nowhere(
        tmp_path):
    """Registre vide : il n'y a aucun ancêtre à migrer. Un premier
    candidat qui s'en déclare un se donnerait l'exemption de throttle
    sans qu'aucun gel antérieur ait jamais eu lieu."""
    p = tmp_path / "prereg.jsonl"
    with pytest.raises(ValueError, match="legacy-c1"):
        prereg.register(p, name="migre-v2", ts="2026-09-02T00:00:00Z",
                        kind=prereg.CANDIDATE, axes={"oi": "+"},
                        derived_from=FILIATION, **COMMON)


# ------------------------------------------------------- non-régression

def test_the_committed_registry_holds_the_legacy_AND_its_one_migration():
    """Sur le vrai fichier, après le gel du 2026-09-02 : deux candidates
    ouvertes, et c'est l'état que §5bis.11 EXIGE — « le legacy continue
    intact » pendant que le migré vit.

    La version précédente de ce test épinglait l'état d'avant (une seule
    ouverte) et devait tomber au gel ; elle est tombée, et voici ce qu'elle
    est devenue. Ce qui est épinglé maintenant est plus fort que le
    décompte : que la deuxième soit une migration §5bis conforme, et pas
    une deuxième hypothèse."""
    from pathlib import Path
    real = Path(__file__).resolve().parents[1] / "docs" / \
        "PREREGISTRATIONS.jsonl"
    entries = prereg.load(real)
    opened = prereg.open_candidates(entries)
    assert [e["name"] for e in opened] == [
        "experiment-3-candidate-M1C1", "machine-v2-M1C1-migration"]
    # La seule filiation du fichier, et elle pointe sur le legacy.
    derived = [e for e in entries if e.get("derived_from")]
    assert len(derived) == 1
    assert derived[0]["derived_from"]["candidate"] == \
        "experiment-3-candidate-M1C1"
    assert prereg.filiation_shape_problems(
        derived[0]["derived_from"], derived[0]["name"]) == []
    assert not any(e.get("tampered") for e in entries)


def test_the_committed_registry_refuses_a_SECOND_migration():
    """« UNE SEULE FOIS » (§5bis), sur le vrai fichier. C'est le test qui
    empêche de contourner le quota mensuel en migrant le même ancêtre
    autant de fois qu'on veut."""
    from pathlib import Path
    real = Path(__file__).resolve().parents[1] / "docs" / \
        "PREREGISTRATIONS.jsonl"
    entries = prereg.load(real)
    assert len(prereg.migrations_of(
        entries, "experiment-3-candidate-M1C1")) == 1
