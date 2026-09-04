"""LA TOPOLOGIE DE LA CI — qui déclenche quoi, avec quel jeton, sur quel SHA.

Un round de livraison coûtait 47 à 54 minutes de runner facturées, dont 15 à
20 pendant lesquelles le contrôle qualité ATTENDAIT la suite de tests sur un
SECOND runner, sans rien produire. Deux runners facturés pour un seul
travail, parce que les deux workflows démarraient ensemble sur le même push.

La forme retenue : `tests` vert **puis** appel local du contrôle qualité
comme workflow réutilisable, sur le même SHA. La tentative précédente (#417)
est REJETÉE et le reste : elle exécutait le script candidat sur le serveur
avant le vert.

CE QUE CES TESTS TIENNENT, ET POURQUOI ILS SONT STATIQUES
----------------------------------------------------------
Une topologie de CI ne se vérifie pas en la lançant : chaque essai coûte le
round qu'on cherche justement à économiser, et un essai qui passe ne prouve
rien du chemin qu'il n'a pas emprunté. Ces tests lisent les deux fichiers et
tiennent les invariants qu'aucune économie n'a le droit de baisser.

UN PIÈGE DE LECTURE, NOMMÉ ICI PARCE QU'IL EST SILENCIEUX
-----------------------------------------------------------
En YAML 1.1, `on` est un BOOLÉEN. PyYAML rend donc la clé `on:` d'un
workflow sous la forme `True`, pas `"on"`. Un test qui ferait
`document["on"]` lèverait `KeyError` — ou pire, un test qui ferait
`document.get("on", {})` lirait un dictionnaire VIDE et déclarerait vert un
workflow dont les déclencheurs sont quelconques.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WF = REPO / ".github" / "workflows"

#: Les trois secrets du contrôle qualité, et EXACTEMENT ceux-là. Un secret
#: de plus transmis est un secret de plus exposé à un workflow appelé.
SECRETS = ("VPS_SSH_KEY", "VPS_USER", "VPS_HOST")

#: L'appel doit être LOCAL : `./…` désigne le fichier du MÊME commit. Une
#: référence `@main` ferait juger le SHA poussé par le script d'un autre
#: commit — exactement le défaut que la première moitié de L3 a fermé côté
#: sonde.
LOCAL_CALL = "./.github/workflows/qa.yml"


def _load(name) -> dict:
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def _triggers(document) -> dict:
    """Les déclencheurs, quelle que soit la façon dont YAML a lu `on`.

    `on` est un booléen en YAML 1.1 : la clé rendue est `True`. Chercher
    `"on"` rendrait `None` en silence, et un test qui lit `None` déclare
    vert ce qu'il n'a pas regardé.
    """
    for key in (True, "on", "On", "ON"):
        if key in document:
            return document[key] or {}
    raise AssertionError(f"aucune clé de déclencheurs dans {sorted(document)}")


def _code_lines(name) -> list:
    """Les lignes EXÉCUTABLES : les commentaires ne tiennent rien.

    Constat déjà payé sur ce dépôt : un `flock` retiré du code mais cité
    dans un commentaire faisait passer un garde au vert.
    """
    return [ln for ln in (WF / name).read_text(encoding="utf-8").splitlines()
            if not ln.lstrip().startswith("#")]


def _qa_job() -> dict:
    """Le job de `tests.yml` qui appelle le contrôle qualité."""
    jobs = _load("tests.yml")["jobs"]
    called = [job for job in jobs.values() if "uses" in job]
    assert len(called) == 1, f"{len(called)} jobs appelants, il en faut un"
    return called[0]


# ============================================================================
# La lecture de `on` — le piège d'abord, sinon tout le reste ment
# ============================================================================

def test_the_triggers_are_read_even_though_yaml_calls_on_a_boolean():
    """Si ce test tombe, TOUS les autres deviennent des tautologies : ils
    liraient un dictionnaire vide et le trouveraient conforme."""
    for name in ("tests.yml", "qa.yml"):
        triggers = _triggers(_load(name))
        assert triggers, f"{name} : déclencheurs lus vides"


# ============================================================================
# L'ENCHAÎNEMENT — le contrôle qualité ne démarre qu'après un vert
# ============================================================================

def test_the_quality_job_waits_for_the_tests_job():
    """LE GISEMENT. Sans `needs`, les deux runners démarrent ensemble et le
    second est facturé à attendre le premier."""
    needs = _qa_job().get("needs")
    assert needs == "tests" or needs == ["tests"], needs


def test_the_call_is_local_and_carries_no_reference():
    """`./…` désigne le fichier du MÊME commit. `@main` ferait juger le SHA
    poussé par le script d'un autre commit."""
    uses = _qa_job()["uses"]
    assert uses == LOCAL_CALL, uses
    assert "@" not in uses


def test_the_filter_holds_the_three_conditions_that_gate_the_call():
    """Le garde anti-push-forcé, l'exclusion de `main`, et la DÉCISION
    calculée par le job `tests`. Les trois, sinon un push sans marqueur
    ferait tourner un contrôle que personne n'a demandé."""
    condition = _qa_job()["if"]
    assert "github.event.forced" in condition
    assert "refs/heads/main" in condition
    assert "needs.tests.outputs.qa_requested == 'true'" in condition


def test_the_call_requires_a_true_and_never_merely_a_not_false():
    """`!= 'false'` ferait démarrer le contrôle sur une sortie MANQUANTE —
    et une sortie manquante veut dire que la décision n'a pas pu être
    prise. L'absence de décision doit empêcher le contrôle, donc empêcher
    le merge, jamais contourner l'invariant du marqueur."""
    condition = _qa_job()["if"]
    assert "!=" not in condition.replace("github.ref !=", "")
    assert "'false'" not in condition


@pytest.mark.parametrize("dead", ["head_commit.added", "head_commit.removed",
                                  "head_commit.modified", "event.commits"])
def test_no_workflow_reads_a_field_the_push_payload_does_not_carry(dead):
    """LE DÉFAUT QUI A COÛTÉ UN ROUND. Le payload `push` exposé à GitHub
    Actions NE PORTE PAS `added`, `removed` ni `modified` sur les objets
    commit : toute condition qui les lit est silencieusement fausse, et le
    contrôle ne démarre jamais — sur un commit qui touchait pourtant le
    marqueur."""
    for name in ("tests.yml", "qa.yml"):
        for line in _code_lines(name):
            assert dead not in line, (name, line.strip())


def test_the_checkout_fetches_the_parent_the_decision_needs():
    """La décision compare le commit de tête à son PREMIER PARENT : sans
    lui, git présente la tête comme un commit racine, et tout fichier
    présent paraîtrait ajouté. `fetch-depth: 2` est la profondeur exacte
    que cette comparaison demande."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    checkout = [step for step in steps
                if str(step.get("uses", "")).startswith("actions/checkout")]
    assert len(checkout) == 1, checkout
    assert checkout[0]["with"]["fetch-depth"] == 2


def test_the_decision_is_published_as_an_output_of_the_tests_job():
    """Elle est calculée dans le job qui a déjà l'arbre, et publiée. Le
    job appelé n'a pas à la recalculer — et surtout pas à la deviner."""
    job = _load("tests.yml")["jobs"]["tests"]
    assert job["outputs"] == {
        "qa_requested": "${{ steps.marker.outputs.qa_requested }}"}


def test_the_marker_step_exists_and_runs_the_decision_script():
    """L'identifiant `marker` est ce que l'output référence : sans lui,
    l'output serait vide et le contrôle ne démarrerait jamais — en
    silence, comme la première fois."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    marker = [step for step in steps if step.get("id") == "marker"]
    assert len(marker) == 1, [step.get("id") for step in steps]
    assert "scripts/ci/qa_marker.sh" in marker[0]["run"]
    assert "set -euo pipefail" in marker[0]["run"]


def test_the_marker_step_refuses_any_output_it_did_not_expect():
    """La sortie du script est VALIDÉE avant d'être écrite : seules les
    deux lignes exactes passent. Écrire dans `GITHUB_OUTPUT` ce que le
    script a bien voulu dire ferait de la validation une formalité."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    run = [step for step in steps if step.get("id") == "marker"][0]["run"]
    assert "qa_requested=true" in run and "qa_requested=false" in run
    assert "GITHUB_OUTPUT" in run
    ecriture = [ln for ln in run.splitlines() if "GITHUB_OUTPUT" in ln][0]
    garde = run[:run.index(ecriture)]
    assert "exit 1" in garde, (
        "rien ne refuse une sortie inattendue AVANT de l'écrire")


@pytest.mark.parametrize("forbidden", ["always(", "failure(", "!cancelled(",
                                       "continue-on-error"])
def test_nothing_lets_a_failure_through(forbidden):
    """Aucune de ces formes ne doit exister dans les lignes exécutables :
    chacune fait tourner — ou réussir — quelque chose après un échec."""
    for name in ("tests.yml", "qa.yml"):
        for line in _code_lines(name):
            assert forbidden not in line, (name, line.strip())


# ============================================================================
# LE CHECK `tests` — un seul producteur, et son nom ne bouge pas
# ============================================================================

def test_only_one_workflow_defines_a_job_called_tests():
    """Le contrôle qualité attend un check nommé `tests` sur le SHA. Deux
    producteurs du même nom rendraient l'attente ambiguë : elle pourrait se
    satisfaire du vert de l'autre."""
    producers = [path.name for path in sorted(WF.glob("*.yml"))
                 if "tests" in (yaml.safe_load(
                     path.read_text(encoding="utf-8")) or {}).get("jobs", {})]
    assert producers == ["tests.yml"], producers


def test_the_tests_job_carries_no_custom_name():
    """Un `name:` remplacerait le nom du check, et l'attente chercherait un
    check qui n'existe plus."""
    assert "name" not in _load("tests.yml")["jobs"]["tests"]


# ============================================================================
# LE CONTRÔLE QUALITÉ — appelable, et appelable SEULEMENT
# ============================================================================

def test_the_quality_workflow_is_only_callable():
    """`workflow_call` est le SEUL déclencheur.

    `push` le ferait redémarrer en parallèle de la suite — le gaspillage
    qu'on retire. `workflow_dispatch` contournerait l'invariant qui exige
    `deploy/.qa` DANS le commit jugé : un déclenchement manuel jugerait un
    SHA que personne n'a soumis.
    """
    triggers = _triggers(_load("qa.yml"))
    assert set(triggers) == {"workflow_call"}, sorted(triggers)


def test_no_workflow_gains_a_pull_request_trigger():
    """Les PRs viennent des branches du même dépôt : l'événement push a
    déjà testé le SHA. Le double déclencheur payait chaque suite DEUX
    fois."""
    for name in ("tests.yml", "qa.yml"):
        assert "pull_request" not in _triggers(_load(name))


def test_the_three_secrets_declared_and_passed_are_exactly_the_same():
    """Un secret de plus transmis est un secret de plus exposé ; un secret
    de moins, et l'étape SSH échoue au pire moment."""
    declared = _triggers(_load("qa.yml"))["workflow_call"]["secrets"]
    assert tuple(declared) == SECRETS, sorted(declared)
    for name in SECRETS:
        assert declared[name]["required"] is True, name
    passed = _qa_job()["secrets"]
    assert tuple(passed) == SECRETS, sorted(passed)
    for name in SECRETS:
        assert f"secrets.{name}" in passed[name], (name, passed[name])


def test_no_workflow_inherits_the_whole_secret_store():
    """`secrets: inherit` transmettrait TOUT — y compris ce que le contrôle
    qualité n'a aucune raison de voir."""
    for name in ("tests.yml", "qa.yml"):
        for line in _code_lines(name):
            assert "inherit" not in line, (name, line.strip())


# ============================================================================
# CE QUI NE BAISSE PAS — permissions, concurrence, marqueur, verrou
# ============================================================================

def test_no_workflow_is_granted_a_write_scope():
    """Ni l'un ni l'autre n'écrit quoi que ce soit : ils lisent un diff et
    rendent un verdict."""
    for name in ("tests.yml", "qa.yml"):
        document = _load(name)
        blocks = [document.get("permissions")] + \
            [job.get("permissions") for job in document["jobs"].values()]
        for block in blocks:
            for scope, level in (block or {}).items():
                assert level == "read", (name, scope, level)


def test_the_cancelling_concurrency_lives_in_the_caller_only():
    """Un seul verrou pour tout le run : celui de l'appelant couvre le job
    appelé. Un second, côté appelé, annulerait un contrôle en cours pour un
    push qui n'a pas encore de vert."""
    caller = _load("tests.yml")["concurrency"]
    assert caller["cancel-in-progress"] is True
    assert "concurrency" not in _load("qa.yml")


def test_the_marker_is_never_ignored_by_the_suite():
    """`deploy/.qa` dans `paths-ignore` ferait attendre au contrôle un vert
    qui ne peut pas exister."""
    ignored = _triggers(_load("tests.yml"))["push"]["paths-ignore"]
    assert "deploy/.qa" not in ignored


def test_the_green_check_defence_survives_as_a_second_line():
    """Elle devient redondante dans le chemin normal — `needs` a déjà
    attendu — et elle RESTE. Une défense qui ne coûte rien quand tout va
    bien est la seule qui tienne quand le chemin normal change."""
    assert any("Require a green tests check" in line
               for line in _code_lines("qa.yml"))


def test_the_ssh_step_and_its_tree_lock_are_untouched():
    """Le verrou d'arbre, le SHA explicite et la lecture du script hors
    arbre sont des constats déjà payés : rien de cette livraison ne les
    touche."""
    code = "\n".join(_code_lines("qa.yml"))
    assert "git show ${{ github.sha }}:deploy/run-qa.sh" in code
    assert "git checkout" not in code
    assert "flock -w 900 /tmp/oi-tree.lock" in code
    assert "oi-run-qa-${{ github.run_id }}.sh" in code
    assert "timeout-minutes: 50" in code


def test_the_forced_push_guard_survives():
    """Un rebase re-touche des chemins de marqueur déjà mergés : seuls les
    vrais pushes de marqueur déclenchent."""
    assert any("github.event.forced" in line for line in _code_lines("qa.yml"))
