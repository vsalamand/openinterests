"""LE GEL DU CANDIDAT MIGRÉ — ce que §5bis.1-3 rend vérifiable.

§5bis autorise UNE ré-instanciation « à règle strictement identique ». Le
mot qui compte est *vérifiable* : une migration dont l'identité des règles
se constate en relisant deux fichiers côte à côte n'est pas une migration,
c'est une déclaration. Ce fichier transforme chaque condition testable de
§5bis.1-3 en test.

CE QUI EST TESTÉ ICI ET CE QUI EST TESTÉ AILLEURS
-------------------------------------------------
Ici : l'identité (règles, paramètres, signes, témoins, sizing), la
filiation, l'intégrité du bundle, et le fait qu'AUCUN gate n'a été
assoupli au passage.

Ailleurs : la fenêtre interdite et les refus du driver
(`test_m1_adapter.py`), la parité des témoins (idem, test lent), le
throttle et le point d'entrée FROZEN (`test_machine_legacy_migration.py`),
le verrou du registre de pré-enregistrement
(`test_prereg_legacy_migration.py`).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

from openinterests.research import prereg                       # noqa: E402
from openinterests.research.exp1 import m1candidate as M1C      # noqa: E402
from openinterests.research.machine import m1_adapter as A      # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402
from openinterests.research.machine import stress               # noqa: E402

import freeze_m1c1_v2 as FZ                                     # noqa: E402

BUNDLE_PATH = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-BUNDLE.json"
LEGACY_PREREG = "experiment-3-candidate-M1C1"


def _bundle() -> dict:
    return json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))


# ------------------------------------------------------------- l'identité

def test_the_bundle_hashes_to_its_own_identity():
    """§1.1 : le candidat EST le sha256 de son bundle. Un hash tapé à côté
    de la chose qu'il est censé identifier n'identifie rien."""
    assert FZ.main(["--check"]) == 0


def test_the_bundle_hash_is_computed_from_the_code_not_stored():
    """Le même nombre doit tomber en repartant des modules gelés. S'il
    fallait le fichier pour le retrouver, le fichier pourrait dériver du
    code sans que rien ne le dise."""
    from_code = FZ.sha_bundle(FZ.build_bundle())
    assert _bundle()["sha_bundle"] == from_code


def test_the_parameters_are_the_frozen_constants_THEMSELVES():
    """§5bis.2 : paramètres strictement identiques. Le bundle ne les
    RETAPE pas — il les importe. Ce test l'épingle : un bundle qui
    différerait du code d'un chiffre hasherait vers quelque chose de
    plausible et personne ne le verrait."""
    params = _bundle()["parameters"]
    for key, value in params.items():
        assert getattr(M1C, key) == value, key
    # Aucun paramètre gelé n'est OUBLIÉ : un paramètre absent du bundle
    # serait un degré de liberté non déclaré.
    declared = {k for k in vars(M1C)
                if k.isupper() and not k.startswith("_")}
    assert declared == set(params)


def test_the_rule_hash_is_the_sha_of_the_ONE_implementation():
    """§5bis.1 et invariant 2. Les deux candidats n'ont pas des règles
    équivalentes : ils ont les MÊMES OCTETS, et ce nombre est la preuve."""
    src = REPO / "src" / "openinterests" / "research" / "exp1" / \
        "m1candidate.py"
    expected = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    assert _bundle()["derived_from"]["sha_rule"] == expected
    assert _bundle()["rules"]["sha256_full"] == \
        hashlib.sha256(src.read_bytes()).hexdigest()


def test_the_expected_signs_are_VERBATIM_the_legacy_ones():
    """§5bis.3 : signes attendus identiques. Ajouter ne serait-ce qu'une
    clé ferait déclarer au migré quelque chose que le legacy ne déclarait
    pas — c'est-à-dire un autre candidat."""
    entries = prereg.load(REPO / "docs" / "PREREGISTRATIONS.jsonl")
    legacy = next(e for e in entries if e.get("name") == LEGACY_PREREG)
    assert _bundle()["expected_signs"] == legacy["axes"]


def test_the_candidate_carries_no_stop_because_the_legacy_carries_none():
    """« 1R = 2.5xATR14 sizing seulement, AUCUN ordre stop » (prereg
    legacy). Un stop ajouté au passage serait la retouche la plus facile à
    justifier et la plus fatale : elle change la distribution des sorties
    sans changer une seule ligne de la règle d'entrée."""
    b = _bundle()
    assert "AUCUN ordre stop" in b["rules"]["exit"]
    assert b["parameters"]["ATR_MULT_SIZING"] == M1C.ATR_MULT_SIZING
    assert "sizing UNIQUEMENT" in b["rules"]["sizing"]


# ------------------------------------------------------------ la filiation

def test_the_filiation_is_complete_and_passes_BOTH_auditors():
    """§5bis.8. La même filiation voyage sur la ligne prereg et sur la
    ligne registre : elle doit passer les deux, sinon la source devient
    invalide après avoir été acceptée."""
    df = _bundle()["derived_from"]
    assert set(df) == set(prereg.DERIVED_FROM_FIELDS)
    assert prereg.filiation_shape_problems(df, "M1-C1-V2") == []
    assert R.filiation_problems({"candidate": "M1-C1-V2",
                                 "derived_from": df}) == []


def test_the_filiation_resolves_to_the_legacy_prereg_entry():
    """Une filiation qui ne pointe sur rien n'est pas auditable : elle
    affirme un ancêtre."""
    entries = prereg.load(REPO / "docs" / "PREREGISTRATIONS.jsonl")
    names = {e.get("name") for e in entries}
    assert _bundle()["derived_from"]["candidate"] in names


def test_both_names_of_the_legacy_are_recorded():
    """Le registre l'appelle `M1-C1`, le pré-enregistrement
    `experiment-3-candidate-M1C1`. Les deux sont écrits pour qu'aucun
    auditeur n'ait à deviner de quel domaine vient un nom."""
    assert _bundle()["legacy_names"] == {
        "prereg_entry": LEGACY_PREREG, "registry_candidate": "M1-C1"}


# --------------------------------------------- aucun gate n'est assoupli

def test_the_S2_thresholds_are_the_UNMODIFIED_templates():
    """§3 : un candidat peut DURCIR librement ; tout assouplissement exige
    une justification écrite dans la prereg. Il n'y en a pas, parce qu'il
    n'y a pas d'assouplissement — et c'est vérifiable plutôt que promis."""
    assert _bundle()["gates"]["S2"]["thresholds"] == \
        stress.DEFAULT_THRESHOLDS


def test_the_S2_threshold_hash_is_the_one_the_battery_will_demand():
    """§S2.6 : « seuils instanciés et hashés à T0, AVANT exécution ».
    `run_battery` refuse un hash qui ne correspond pas — donc ce nombre
    est ce qui empêche de bouger un seuil entre le gel et le run."""
    g = _bundle()["gates"]["S2"]
    assert g["thresholds_sha"] == stress.thresholds_sha(g["thresholds"])


def test_the_S3_clock_takes_the_CONSERVATIVE_reading():
    """Le shadow legacy tourne déjà sur les mêmes règles ; compter ses
    jours de parité serait un ASSOUPLISSEMENT (§3), autorisé mais à
    justifier par écrit. Aucune justification n'est écrite, donc l'horloge
    repart au T0 du migré. Ce test rend le choix visible : le changer
    exigerait de changer le bundle, donc un nouveau candidat."""
    assert "ne sont PAS comptés" in _bundle()["gates"]["S3"]["clock_starts"]


def test_the_forbidden_windows_are_declared_in_the_bundle():
    """§5bis.7 : la fenêtre [T0 legacy, T0 migré) est INTERDITE, Holdout-2
    est scellé. Déclarés au gel, pas seulement codés dans l'adaptateur —
    un gate qui ne vit que dans le code n'est pas pré-enregistré."""
    f = _bundle()["gates"]["S2"]["forbidden_windows"]
    assert f["holdout2"] == list(A.HOLDOUT2)
    assert f["legacy_forward_from"] == A.T0_LEGACY
    assert _bundle()["gates"]["S2"]["window"] == list(A.WINDOW)


def test_the_placebo_is_sealed_in_the_bundle():
    """§S2.6 K-S2c : le placebo est DÉFINI AU GEL. Le choisir une fois les
    chiffres connus est la route d'overfit que S2 existe pour fermer."""
    assert _bundle()["gates"]["S2"]["placebo_spec"] == A.PLACEBO_SPEC


def test_the_non_perturbable_thresholds_are_declared_WITH_their_reason():
    """Deux seuils sortent du voisinage K-S2e. Chaque exclusion porte sa
    raison, structurelle et vérifiable sans voir un seul résultat — c'est
    ce qui la distingue d'un bouton."""
    np_ = _bundle()["gates"]["S2"]["non_perturbable"]
    assert set(np_) == {"A_FUND_MAX", "B_FUND_PCTILE"}
    assert all(len(v) > 40 for v in np_.values())
    assert set(_bundle()["gates"]["S2"]["perturbable"]) == set(A.FROZEN_PARAMS)


def test_the_promotion_point_is_UNIQUE():
    """§S4.10 et §3.6 : un candidat a exactement UN point de promotion,
    fixé par le plan. C'est ce qui rend la correction `alpha/M` valide
    sans dépendre des regards effectivement pris."""
    assert _bundle()["gates"]["S4"]["promotion_points"] == 1


# ------------------------------------------------- les termes de §5bis

def test_the_migration_terms_are_recorded_not_left_to_the_clause():
    """§5bis.9, .11 et .12 gouvernent des décisions qui tomberont dans des
    mois. Les recopier au bundle évite qu'un lecteur futur les
    reconstruise depuis la clause — et que cette reconstruction soit
    l'endroit où l'un des termes se perd."""
    t = _bundle()["migration_terms"]
    assert t["counts_in_throttle"] is False
    assert t["counts_in_selection_denominator"] is True
    assert t["counts_in_M_at_S4_entry"] is True
    assert "DERNIER gel" in t["counts_as_programme_attempt"]
    assert "n'ouvre aucun capital" in t["no_simultaneous_live"]
    assert "CORRÉLÉES" in t["correlated_evidence"]


def test_S1_is_consumed_by_reference_and_never_replayed():
    """§5bis.4. Rejouer S1 rouvrirait l'exploration — et une exploration
    rejouée sur des fenêtres déjà vues est un degré de liberté rendu au
    chercheur, ce que la clause interdit explicitement."""
    t = _bundle()["migration_terms"]
    assert "M1-TRIALS.jsonl" in t["s1_consumed_by_reference"]
    assert "jamais rejoué" in t["s1_consumed_by_reference"]


# ----------------------------------------------------- l'éligibilité §5bis

def test_an_unrecognised_look_kind_BLOCKS_the_freeze(tmp_path, monkeypatch):
    """§5bis.5 : zéro regard pour le legacy au nouveau T0, et son PREMIER
    regard clôt l'éligibilité. La vérification est une ALLOWLIST, pas une
    recherche de mot-clé : « ce regard mentionne-t-il M1 ? » répondrait
    non pour un kind que personne n'a anticipé, et laisserait passer le
    gel."""
    fake = tmp_path / "LOOKS.jsonl"
    fake.write_text(json.dumps({"kind": "look_m1c1_forward", "n": 1}) + "\n",
                    encoding="utf-8")
    monkeypatch.setattr(FZ, "LOOKS", fake)
    with pytest.raises(FZ.FreezeRefusal, match="kind non reconnu"):
        FZ.refuse_unless_eligible()


def test_the_LOOKS_file_still_holds_zero_legacy_look():
    """LA CONDITION QUI A RENDU LA MIGRATION POSSIBLE (§5bis.5), épinglée
    séparément de tout le reste : zéro regard journalisé pour le legacy.

    Vérifiée sur le fichier réel, avec l'allowlist du script — donc un
    regard M1 sous un kind que personne n'a anticipé la fait tomber. Le
    jour du premier regard legacy, elle tombera : c'est voulu. §5bis.5 dit
    que ce regard CLÔT l'éligibilité, et un test vert ce jour-là dirait le
    contraire."""
    looks = [json.loads(x) for x
             in FZ.LOOKS.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert {x.get("kind") for x in looks} <= {"issue_eval", "issue_eval_exp2"}


def test_the_freeze_refuses_a_second_reinstantiation():
    """§5bis : « UNE SEULE FOIS ». La migration étant inscrite, le script
    doit maintenant refuser de recommencer — et il refuserait de même si
    elle avait été tuée (§5bis.10 : aucune troisième ré-instanciation)."""
    entries = prereg.load(REPO / "docs" / "PREREGISTRATIONS.jsonl")
    assert prereg.migrations_of(entries, LEGACY_PREREG), \
        "la migration devrait être inscrite à ce stade"
    with pytest.raises(FZ.FreezeRefusal, match="déjà"):
        FZ.refuse_unless_eligible()
