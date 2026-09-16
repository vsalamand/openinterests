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
SECRETS = ("DEV_HOST_SSH_KEY", "DEV_HOST_USER", "DEV_HOST_HOST")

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


def test_no_required_check_is_ever_made_green_by_a_job_filter():
    """LE DÉFAUT QUE CE LOT FERME. Un job sauté par son `if` rend son check
    **vert** pour une règle de protection de branche : « skipped » et
    « success » sont indiscernables du côté du merge. Les deux checks
    requis — `tests` et `qa / qa` — ne doivent donc porter AUCUN `if` de
    job : ce qui doit bloquer, bloque en ÉCHOUANT."""
    for job in _load("tests.yml")["jobs"].values():
        assert "if" not in job, job


def test_the_forced_push_guard_is_a_step_that_fails(tmp_path):
    """Le garde anti-push-forcé était un `if` de job. Devenu une ÉTAPE, il
    rend le job ROUGE au lieu de le faire disparaître — un rebase ne peut
    plus faire passer une livraison pour jugée."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    guard = [step for step in steps
             if "github.event.forced" in str(step.get("run", ""))
             or "github.event.forced" in str(step.get("if", ""))]
    assert guard, "aucune étape ne refuse un push forcé"
    run = str(guard[0].get("run", ""))
    assert "exit 1" in run, "le garde ne fait pas échouer le job"


def test_a_marker_that_says_no_on_a_triggered_run_fails_the_job():
    """Le déclencheur ne tire QUE sur un push touchant le marqueur. Si la
    décision calculée dit pourtant `false`, les deux surfaces se
    contredisent — et une contradiction entre le déclencheur et le calcul
    est exactement ce qui a coûté un round. Elle échoue, elle ne se
    range pas du côté qui arrange."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    marker = [step for step in steps if step.get("id") == "marker"][0]
    run = marker["run"]
    assert "qa_requested=false" in run
    assert run.count("exit 1") >= 2, (
        "le désaccord déclencheur/décision ne fait pas échouer le job")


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
    que la comparaison à la base de fusion demande — une branche de
    plusieurs commits se juge ENTIÈRE, pas sur son dernier commit."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    checkout = [step for step in steps
                if str(step.get("uses", "")).startswith("actions/checkout")]
    assert len(checkout) == 1, checkout
    assert checkout[0]["with"]["fetch-depth"] == 0, (
        "la décision de périmètre compare à la base de fusion avec main : "
        "une branche de plusieurs commits doit être jugée entière")


def test_the_tests_job_publishes_no_dead_output():
    """LA PREMIÈRE DETTE DU LOT PRÉCÉDENT. `qa_requested` était publié en
    sortie du job et consommé NULLE PART depuis que le job appelé n'a plus
    de `if` : le code de sortie de l'étape est l'unique autorité. Une
    sortie que personne ne lit est une seconde surface qui peut diverger de
    la vérité qu'elle prétend porter — la classe de défaut que ce dépôt
    paie en boucle."""
    assert "outputs" not in _load("tests.yml")["jobs"]["tests"]
    for line in _code_lines("tests.yml"):
        assert not ("qa_requested" in line and "GITHUB_OUTPUT" in line), line


def test_the_marker_decision_is_immediately_after_the_checkout():
    """LA SECONDE DETTE DU LOT PRÉCÉDENT. Le test d'avant cherchait des
    NOMS d'étapes contenant « install », « cache », « setup-python » — une
    liste de motifs, donc la même faute d'un cran plus bas : une
    installation nommée autrement ne l'aurait pas fait rougir.

    L'invariant exact ne demande aucune liste : la décision est l'étape qui
    SUIT IMMÉDIATEMENT le checkout. Rien ne peut se glisser entre les deux
    sans le faire tomber, quel que soit son nom."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    checkout = [n for n, step in enumerate(steps)
                if "checkout" in str(step.get("uses", ""))]
    marker = [n for n, step in enumerate(steps) if step.get("id") == "marker"]
    assert len(checkout) == 1 and len(marker) == 1, (checkout, marker)
    assert marker[0] == checkout[0] + 1, (
        f"la décision est en position {marker[0]}, le checkout en "
        f"{checkout[0]} — une étape s'est glissée entre les deux")


# ============================================================================
# LES DEUX INVOCATIONS — et la validation historique exécutée UNE fois
# ============================================================================

def _suite_step() -> dict:
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    running = [step for step in steps
               if "pytest" in str(step.get("run", ""))]
    assert len(running) == 1, [step.get("name") for step in running]
    return running[0]


def test_the_scope_decision_has_its_own_step_before_the_suite():
    """Elle est calculée, publiée dans le journal, et elle précède la
    suite : décider après avoir payé n'économise rien."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    scope = [n for n, step in enumerate(steps)
             if "test_scope.sh" in str(step.get("run", ""))]
    suite = [n for n, step in enumerate(steps)
             if "pytest" in str(step.get("run", ""))]
    assert scope and suite and scope[0] < suite[0], (scope, suite)


def test_the_scope_step_refuses_any_answer_it_did_not_expect():
    """`scope=normal` ou `scope=full`, et rien d'autre. Une sortie
    inattendue fait rougir le job — elle ne se range pas du côté qui
    arrange."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    scope = [step for step in steps
             if "test_scope.sh" in str(step.get("run", ""))][0]["run"]
    assert "scope=normal" in scope and "scope=full" in scope
    assert "exit 1" in scope


def test_the_normal_suite_never_runs_the_historical_validation():
    """L'invocation normale porte `-m "not historical"`. Sans elle, le mode
    normal paierait exactement ce qu'il prétend économiser."""
    run = _suite_step()["run"]
    assert 'not historical' in run


def test_the_historical_validation_runs_exactly_once_and_isolated():
    """LE PIÈGE NOMMÉ. `pytest tests` suivi de `pytest -m historical`
    exécuterait la validation historique DEUX fois — la première l'inclut
    déjà. Le mode complet est donc `-m "not historical"` PUIS
    `-m historical`, dans deux processus, et la somme est exactement la
    population de référence."""
    run = _suite_step()["run"]
    assert "-m historical" in run or "-m 'historical'" in run
    lignes = [ln for ln in _logical_lines(run) if "-m pytest" in ln]
    # TROIS INVOCATIONS, ET CHACUNE PORTE SA SÉLECTION. La troisième est le
    # CONTRAT DE FORME DU SDK : il ne peut pas voyager avec la suite
    # normale, qui tourne SANS le SDK épinglé pour qu'`identity_check` y
    # rende `LOCAL_IDENTITY_NOT_RUN`. Une invocation sans sélection ferait
    # payer deux fois la même population, ou ne rien exécuter du tout.
    assert len(lignes) == 3, [ln.strip() for ln in lignes]
    for ligne in lignes:
        assert ("not historical" in ligne or "-m historical" in ligne
                or "::test_" in ligne), (
            f"une invocation pytest sans sélection : {ligne.strip()}")


def test_both_exit_codes_stay_blocking():
    """Deux invocations, deux codes de sortie, et aucun des deux ne se
    perd : `set -o pipefail` et une capture explicite — jamais un `|| true`,
    jamais un `;` qui avale le premier."""
    run = _suite_step()["run"]
    executables = [ln for ln in run.splitlines()
                   if not ln.lstrip().startswith("#")]
    assert "set -o pipefail" in run
    for ligne in executables:
        assert "|| true" not in ligne, ligne
    assert any("PYTEST_RC" in ln and "exit" in ln for ln in executables), (
        "le code de sortie de la suite ne remonte nulle part")
    assert any("HIST_RC" in ln for ln in executables), (
        "le code de sortie de la validation historique se perd")


def test_the_audit_hook_is_armed_only_for_the_historical_invocation():
    """Le hook d'audit observe le processus historique. L'armer pour la
    suite normale la ferait payer une instrumentation dont elle n'a pas
    besoin, et rendrait le verdict dépendant de l'ordre d'exécution."""
    run = _suite_step()["run"]
    lignes = [ln for ln in run.splitlines() if "OI_HISTORICAL_AUDIT" in ln]
    assert lignes, "le hook n'est armé nulle part"
    for ligne in lignes:
        assert "historical" in ligne and "not historical" not in ligne, ligne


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
    assert run.count("exit 1") >= 2, (
        "rien ne refuse une sortie inattendue")
    assert "GITHUB_OUTPUT" not in run, (
        "la décision ne se publie plus : le code de sortie est l'autorité")


@pytest.mark.parametrize("forbidden", ["failure(", "!cancelled(",
                                       "continue-on-error"])
def test_nothing_lets_a_failure_through(forbidden):
    """Aucune de ces formes ne doit exister dans les lignes exécutables :
    chacune fait tourner — ou réussir — quelque chose après un échec."""
    for name in ("tests.yml", "qa.yml"):
        for line in _code_lines(name):
            assert forbidden not in line, (name, line.strip())


def test_the_only_always_in_the_whole_topology_is_the_cleanup():
    """`always()` est admis UNE fois, et sous condition : l'étape qui
    efface le matériel SSH. Partout ailleurs il ferait survivre à un échec
    quelque chose qui doit mourir avec lui — un job entier, ou une étape
    qui conclut. Le test compte les occurrences pour qu'une seconde ne
    puisse pas s'ajouter sans se faire voir."""
    porteuses = [(name, line.strip())
                 for name in ("tests.yml", "qa.yml")
                 for line in _code_lines(name) if "always()" in line]
    assert len(porteuses) == 1, porteuses
    assert porteuses[0][0] == "qa.yml"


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

def test_a_permissions_policy_is_declared_and_not_merely_inherited():
    """L'ABSENCE N'EST PAS UNE POLITIQUE. Sans bloc `permissions`, le jeton
    reçoit ce que le RÉGLAGE DU DÉPÔT accorde par défaut — aujourd'hui la
    lecture, demain ce que quelqu'un aura changé dans une page de
    paramètres, sans qu'un seul fichier de ce dépôt ne bouge.

    Le test précédent passait quand le bloc était absent : il vérifiait le
    contenu d'une déclaration au lieu de vérifier qu'elle existe. Il
    protégeait donc une propriété que personne ne tenait.
    """
    for name in ("tests.yml", "qa.yml"):
        document = _load(name)
        assert "permissions" in document, (
            f"{name} : aucune politique de permissions déclarée — le jeton "
            "reçoit le défaut du dépôt, qui n'est pas dans ce fichier")
        assert document["permissions"], name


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


def test_the_tests_job_receives_no_write_at_all():
    """La suite ne pousse rien, ne commente rien, ne publie rien. Le seul
    jeton dont elle a besoin est celui qui lit le dépôt."""
    document = _load("tests.yml")
    politique = {**(document.get("permissions") or {}),
                 **(document["jobs"]["tests"].get("permissions") or {})}
    assert politique, "le job tests n'a aucune politique effective"
    assert set(politique.values()) == {"read"}, politique


def test_the_quality_job_gets_exactly_the_two_reads_it_needs():
    """`contents: read` pour lire le dépôt, `checks: read` pour interroger
    le check `tests` sur ce SHA. Rien d'autre : un scope de plus est un
    scope de plus exposé sur une machine qui persiste."""
    politique = _load("qa.yml")["permissions"]
    assert politique == {"contents": "read", "checks": "read"}, politique


def test_the_cancelling_concurrency_lives_in_the_caller_only():
    """Un seul verrou pour tout le run : celui de l'appelant couvre le job
    appelé. Un second, côté appelé, annulerait un contrôle en cours pour un
    push qui n'a pas encore de vert."""
    caller = _load("tests.yml")["concurrency"]
    assert caller["cancel-in-progress"] is True
    assert "concurrency" not in _load("qa.yml")


def test_the_suite_only_runs_on_a_submitted_delivery():
    """LA CIBLE ÉCONOMIQUE, TENUE PAR LE DÉCLENCHEUR. Un push de travail
    qui ne soumet rien ne doit faire tourner aucun runner : la suite ne
    tire QUE sur un push touchant `deploy/.qa`.

    `paths-ignore` disparaît : les deux clés ne peuvent pas coexister, et
    surtout une liste d'exclusions laisse passer tout ce qu'on a oublié
    d'y écrire, alors qu'une liste d'inclusions ne laisse passer que ce
    qu'on a nommé."""
    push = _triggers(_load("tests.yml"))["push"]
    assert push["paths"] == ["deploy/.qa"], push
    assert "paths-ignore" not in push


def test_main_triggers_no_run_at_all():
    """Après un merge, la suite a déjà tourné sur le SHA jugé. La rejouer
    sur `main` paie une seconde fois un vert qu'on possède déjà."""
    push = _triggers(_load("tests.yml"))["push"]
    assert push["branches-ignore"] == ["main"], push


def test_the_green_check_defence_survives_as_a_second_line():
    """Elle devient redondante dans le chemin normal — `needs` a déjà
    attendu — et elle RESTE. Une défense qui ne coûte rien quand tout va
    bien est la seule qui tienne quand le chemin normal change."""
    assert any("Require a green tests check" in line
               for line in _code_lines("qa.yml"))


def test_the_quality_job_runs_on_the_self_hosted_runner():
    """ZÉRO MINUTE GITHUB POUR LE CONTRÔLE. Il tournait sur un runner
    hébergé pour, essentiellement, ouvrir une session SSH vers la machine
    qui fait le travail. Il tourne désormais SUR cette machine."""
    assert _load("qa.yml")["jobs"]["qa"]["runs-on"] == ["self-hosted", "dev"]


def test_the_quality_job_checks_out_nothing():
    """LA FRONTIÈRE, DITE EXACTEMENT. Ce job exécute le workflow de la
    branche — c'est inévitable, GitHub le lit depuis le commit poussé —
    mais il ne checkout NI n'exécute les sources Python candidates. Le
    risque résiduel est accepté parce que le dépôt est privé et ses
    écrivains de confiance ; il n'est pas nul, et le prétendre serait
    faux."""
    for step in _load("qa.yml")["jobs"]["qa"]["steps"]:
        assert "checkout" not in str(step.get("uses", "")), step
        assert "git clone" not in str(step.get("run", "")), step


def test_the_ssh_material_never_lands_under_the_home_directory():
    """Sur un runner ÉPHÉMÈRE, `~/.ssh` disparaissait avec la machine. Sur
    un runner auto-hébergé, il PERSISTE : une clé écrite là reste sur le
    serveur après le job. Clé et `known_hosts` vivent sous
    `RUNNER_TEMP`, que le runner nettoie."""
    code = "\n".join(_code_lines("qa.yml"))
    assert "~/.ssh" not in code and "$HOME/.ssh" not in code
    assert "RUNNER_TEMP" in code
    assert "mktemp" in code
    assert "chmod 600" in code


def test_the_key_is_removed_even_when_the_gate_fails():
    """Un `trap` dans l'étape, et une étape de nettoyage finale : le
    secret ne survit ni à un échec, ni à une annulation."""
    steps = _load("qa.yml")["jobs"]["qa"]["steps"]
    ssh = [step for step in steps if "ssh " in str(step.get("run", ""))][0]
    assert "trap " in ssh["run"], "aucun trap de suppression dans l'étape SSH"
    cleanup = [step for step in steps
               if str(step.get("if", "")).strip() == "always()"]
    assert len(cleanup) == 1, "il faut exactement une étape de nettoyage"
    assert "rm -f" in cleanup[0]["run"]


def test_the_only_always_is_the_cleanup_and_it_renders_no_verdict():
    """L'EXCEPTION EST BORNÉE. `always()` sur un job, ou sur une étape qui
    peut rendre un verdict, ferait passer un échec pour un résultat. Ici
    il ne couvre que la suppression d'un fichier."""
    document = _load("qa.yml")
    for job in document["jobs"].values():
        assert "always()" not in str(job.get("if", ""))
        porteuses = [step for step in job["steps"]
                     if "always()" in str(step.get("if", ""))]
        for step in porteuses:
            run = step["run"]
            assert "ssh " not in run and "exit" not in run, step


def test_only_one_quality_job_at_a_time_on_the_shared_runner():
    """Le runner auto-hébergé est UNE machine. Deux contrôles simultanés
    se disputeraient le même arbre — et le verrou distant ne protège que
    le côté serveur, pas la file du runner."""
    concurrency = _load("qa.yml")["jobs"]["qa"]["concurrency"]
    assert concurrency["group"], concurrency
    assert concurrency.get("cancel-in-progress") in (False, None)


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


def test_the_forced_push_guard_moved_but_did_not_disappear():
    """Il vivait dans un `if` de job du contrôle qualité, où il rendait le
    check VERT en écartant le job. Il vit désormais dans une ÉTAPE de
    `tests` qui échoue — et il ne doit plus rester d'`if` de job nulle
    part pour le remplacer en silence."""
    assert any("github.event.forced" in line
               for line in _code_lines("tests.yml"))
    for job in _load("qa.yml")["jobs"].values():
        assert "if" not in job, job


# ============================================================================
# LE WORKFLOW, ÉPROUVÉ PAR EFFET — plus par la présence de sous-chaînes
# ============================================================================
#
# Les tests précédents cherchaient `exit 1`, `PYTEST_RC`, `scope=full`
# quelque part dans le script. Le contrôle qualité a eu raison : un motif
# présent dans un commentaire, ou une variable capturée puis jamais relue,
# passait sans que le fail-closed soit câblé. Ici, les blocs `run` sont
# EXÉCUTÉS, avec des doublures, et on regarde ce qui se passe.

import os
import subprocess
import tempfile


def _harness(tmp_path, *, scope_output, rc_normal=0, rc_hist=0, uv_output=""):
    """Un plateau où les deux décideurs et `uv` sont des doublures.

    Les décideurs rendent ce qu'on leur dit de rendre ; `uv` enregistre ses
    arguments, imprime pour la suite normale la sortie qu'on lui donne, et
    sort avec le code qu'on choisit. Le reste est le vrai script du
    workflow, extrait du fichier.
    """
    root = Path(tmp_path)
    (root / "scripts" / "ci").mkdir(parents=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "tests" / "HISTORICAL-MANIFEST.json").write_text(
        (REPO / "tests" / "HISTORICAL-MANIFEST.json").read_text(
            encoding="utf-8"), encoding="utf-8")
    # La sortie voulue est posée dans un FICHIER et recopiée : l'écrire
    # dans le script ferait passer un `\n` pour deux caractères, et le test
    # mesurerait son propre échappement au lieu du garde.
    (root / "sortie.txt").write_text(scope_output, encoding="utf-8")
    for decideur in ("test_scope.sh", "render_scope.sh"):
        (root / "scripts" / "ci" / decideur).write_text(
            f"#!/usr/bin/env bash\ncat {root / 'sortie.txt'}\n",
            encoding="utf-8")
    (root / "uv-sortie.txt").write_text(uv_output, encoding="utf-8")
    faux = root / "bin"
    faux.mkdir()
    journal = root / "invocations.txt"
    (faux / "uv").write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> {journal}\n'
        f'case "$*" in *"not historical"*) cat {root / "uv-sortie.txt"}; '
        f'exit {rc_normal};; '
        f'*) exit {rc_hist};; esac\n', encoding="utf-8")
    (faux / "uv").chmod(0o755)
    return root, journal, faux


def _run_step(step_name, tmp_path, *, scope="full", scope_output=None,
              rc_normal=0, rc_hist=0, env=None, uv_output=""):
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    body = [s for s in steps
            if (s.get("id") == step_name or s.get("name") == step_name)][0]["run"]
    root, journal, faux = _harness(tmp_path, scope_output=scope_output or "",
                                   rc_normal=rc_normal, rc_hist=rc_hist,
                                   uv_output=uv_output)
    script = root / "etape.sh"
    script.write_text(body, encoding="utf-8")
    environment = {"PATH": f"{faux}:/usr/bin:/bin:/usr/local:/usr/local/bin",
                   "HOME": str(root), "scope": scope,
                   "GITHUB_ENV": str(root / "github_env"),
                   "RUNNER_TEMP": str(root)}
    environment.update(env or {})
    done = subprocess.run(["bash", str(script)], cwd=str(root),
                          capture_output=True, text=True, env=environment)
    invocations = journal.read_text(encoding="utf-8").splitlines() \
        if journal.exists() else []
    return done, invocations, root


# --- la sortie du décideur, éprouvée -----------------------------------------

def test_an_exact_normal_is_accepted_and_published(tmp_path):
    done, _inv, root = _run_step("scope", tmp_path, scope_output="scope=normal\n")
    assert done.returncode == 0, done.stderr
    assert "scope=normal" in (root / "github_env").read_text(encoding="utf-8")


def test_an_exact_full_is_accepted_and_published(tmp_path):
    done, _inv, root = _run_step("scope", tmp_path, scope_output="scope=full\n")
    assert done.returncode == 0, done.stderr
    assert "scope=full" in (root / "github_env").read_text(encoding="utf-8")


@pytest.mark.parametrize("sortie", ["", "\n", "scope=normal et un mot\n",
                                    "scope=peut-être\n", "normal\n",
                                    "scope=normal\nscope=full\n"],
                         ids=["vide", "ligne-vide", "bavarde", "inconnue",
                              "sans-préfixe", "double"])
def test_any_other_answer_fails_the_job_before_pytest(tmp_path, sortie):
    """Vide, bavarde, inconnue : le job rougit, et RIEN n'est publié — donc
    l'étape suivante n'a pas de périmètre à exécuter."""
    done, invocations, root = _run_step("scope", tmp_path, scope_output=sortie)
    assert done.returncode != 0, (done.stdout, done.stderr)
    assert invocations == [], invocations
    publie = (root / "github_env")
    assert not publie.exists() or "scope=" not in publie.read_text(
        encoding="utf-8")


# --- les deux invocations et leurs codes de sortie ---------------------------

SUITE = "Run the suite — render skips are failures"


def _logical_lines(run):
    """Les lignes LOGIQUES du script, continuations `\\` recollées.

    Une invocation qui nomme quatorze node IDs ne tient pas sur une ligne,
    et découper le script sur `\n` la ferait paraître vide de sélection.
    On juge la commande, pas sa mise en page.
    """
    lignes, courante = [], ""
    for brute in run.splitlines():
        texte = brute.rstrip()
        if texte.endswith("\\"):
            courante += texte[:-1] + " "
            continue
        lignes.append(courante + texte)
        courante = ""
    if courante:
        lignes.append(courante)
    return lignes

# LES DEUX IDENTITÉS, CLOSES. Elles sont citées, jamais découvertes : une
# règle de découverte pour deux tests connus serait une seconde vérité de
# plus à tenir.
SDK_NODE_IDS = (
    "tests/test_probe_pilot.py::"
    "test_the_agent_address_comes_from_the_real_sdk_wallet",
    "tests/test_probe_pilot.py::"
    "test_the_account_address_is_never_taken_for_the_agent",
)

#: LE FICHIER DE LA FRONTIÈRE SIGNÉE. Ses tests construisent le vrai
#: `Exchange` et traversent la sérialisation réelle : ils ne peuvent pas
#: tourner dans la suite normale, qui s'exécute sans le SDK. Chacun est
#: NOMMÉ dans l'étape — une sélection par fichier rouvrirait la porte que
#: le run 34602084278 a montrée.
SDK_CONTRACT_FILE = "tests/test_wiring_sdk_contract.py"


def test_the_sdk_contract_step_names_its_two_tests_and_collects_nothing_else():
    """LE DÉFAUT QUE CE CORRECTIF FERME (run 34602084278).

    `pytest tests -m sdk_contract` COLLECTE tout l'arbre avant de
    désélectionner. L'environnement de cette étape ne porte QUE le SDK
    épinglé : la collecte s'est interrompue sur un `import yaml`, pytest a
    rendu `2`, et le contrat de forme n'a pas été vérifié du tout.

    Citer les deux node IDs ferme la divergence entre ce que le marqueur
    désigne et ce que la commande collecte. Ce test tombe si la collecte
    large revient.
    """
    run = _suite_step()["run"]
    invocation = [ln for ln in _logical_lines(run)
                  if "-m pytest" in ln and "::test_" in ln]
    assert len(invocation) == 1, [ln.strip() for ln in invocation]
    ligne = invocation[0]
    for node_id in SDK_NODE_IDS:
        assert node_id in ligne, ligne.strip()
    assert "probe-requirements.txt" in run, (
        "le contrat de forme ne tourne plus dans l'environnement épinglé")
    executables = [ln for ln in run.splitlines()
                   if not ln.lstrip().startswith("#")]
    for ligne in executables:
        assert "-m sdk_contract" not in ligne, (
            f"la collecte large est revenue : {ligne.strip()}")


def _named_contract_tests(run):
    """Les tests du fichier de contrat, et les node IDs que l'étape CITE.

    Les identités citées sont les TOKENS de la commande logique — ce que
    le shell passera à pytest —, jamais un morceau de texte trouvé dedans.
    """
    invocation = [ln for ln in _logical_lines(run)
                  if "-m pytest" in ln and "::test_" in ln]
    assert len(invocation) == 1, [ln.strip() for ln in invocation]
    source = (Path(__file__).resolve().parents[1]
              / SDK_CONTRACT_FILE).read_text(encoding="utf-8")
    noms = re.findall(r"^def (test_[a-z_0-9]+)", source, re.M)
    assert noms, f"{SDK_CONTRACT_FILE} ne porte plus aucun test"
    return noms, set(invocation[0].split())


def _absent_from(noms, cites):
    """Les tests que l'étape NE cite pas — par égalité de node id.

    Une inclusion de sous-chaîne déclarerait `test_x` cité parce que
    `test_x_twice` l'est. C'est la SEULE comparaison du contrôle, et les
    deux tests ci-dessous passent par elle : réécrite en `in`, la
    régression tombe.
    """
    return [nom for nom in noms
            if f"{SDK_CONTRACT_FILE}::{nom}" not in cites]


def test_every_frontier_contract_test_is_named_in_the_ci_step():
    """AUCUN TEST DU CONTRAT NE RESTE HORS DE L'ÉTAPE.

    Nommer les identités ferme la collecte large, mais ouvre une autre
    porte : un test AJOUTÉ au fichier et oublié dans le workflow ne
    tournerait nulle part, et le job resterait vert. Ce contrôle compare
    les deux listes, et c'est lui qui rend la citation sûre.

    LA COMPARAISON EST UNE ÉGALITÉ, PAS UNE INCLUSION. Une recherche de
    sous-chaîne déclarerait `test_x` nommé parce que `test_x_twice` l'est :
    le garde écrit pour fermer le vert muet en rouvrirait un.
    """
    noms, cites = _named_contract_tests(_suite_step()["run"])
    absents = _absent_from(noms, cites)
    assert absents == [], (
        f"ces tests du contrat ne sont nommés nulle part dans l'étape : "
        f"{absents}")


def test_a_forgotten_test_whose_name_prefixes_another_is_still_refused():
    """LE TEST DISCRIMINANT DU GARDE LUI-MÊME.

    `test_x` oublié dans l'étape et `test_x_twice` présent : l'inclusion de
    sous-chaîne concluait « nommé », et le test oublié n'aurait tourné
    nulle part sans que rien ne le signale. L'égalité de token refuse.
    """
    absents = _absent_from(["test_x", "test_x_twice"],
                           {f"{SDK_CONTRACT_FILE}::test_x_twice"})
    assert absents == ["test_x"]


def test_the_sdk_contract_step_refuses_a_skip_and_never_counts_deselections():
    """LE CODE DE SORTIE ET LE RAPPORT DE SKIP, RIEN D'AUTRE.

    Un `deselected` n'est plus un oracle : avec deux node IDs il n'y en a
    pas, et en compter un serait revenir à juger la commande sur ce qu'elle
    ne fait plus. Reste ce qui prouve : `rc == 0`, et aucune ligne
    `SKIPPED` — la forme qu'aurait prise le retour d'un `importorskip`.
    """
    run = _suite_step()["run"]
    executables = [ln for ln in run.splitlines()
                   if not ln.lstrip().startswith("#")]
    assert any('SDK_RC" -ne 0' in ln for ln in executables), (
        "le code de sortie du contrat de forme ne remonte nulle part")
    gardes = [ln for ln in executables if "/tmp/pytest-sdk" in ln
              and ln.lstrip().startswith("if grep")]
    assert len(gardes) == 1, [ln.strip() for ln in gardes]
    assert "^SKIPPED " in gardes[0], gardes[0].strip()
    assert "deselected" not in gardes[0], gardes[0].strip()


def test_the_normal_scope_runs_one_invocation_and_never_the_historical(
        tmp_path):
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="normal")
    assert done.returncode == 0, done.stderr
    # DEUX : la suite normale, puis le contrat de forme du SDK dans son
    # environnement épinglé. La validation historique, elle, n'est pas là.
    assert len(invocations) == 2, invocations
    assert "not historical" in invocations[0]
    for node_id in SDK_NODE_IDS:
        assert node_id in invocations[1], invocations
    assert "historical" not in invocations[1], invocations


def test_the_full_scope_runs_the_normal_then_the_historical(tmp_path):
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="full")
    assert done.returncode == 0, done.stderr
    assert len(invocations) == 3, invocations
    assert "not historical" in invocations[0]
    for node_id in SDK_NODE_IDS:
        assert node_id in invocations[1], invocations
    # LA VALIDATION HISTORIQUE EST LA TROISIÈME, et elle reste isolée dans
    # son propre processus : le contrat de forme s'est intercalé entre les
    # deux, il ne s'y est pas mélangé.
    assert "-m historical" in invocations[2]
    assert "not historical" not in invocations[2]


@pytest.mark.parametrize("rc_normal,rc_hist,attendu", [
    (1, 0, "rouge"), (0, 1, "rouge"), (1, 1, "rouge"), (0, 0, "vert")],
    ids=["normale-rouge", "historique-rouge", "les-deux-rouges",
         "les-deux-vertes"])
def test_both_exit_codes_really_govern_the_verdict(tmp_path, rc_normal,
                                                   rc_hist, attendu):
    """LA PREUVE D'EFFET. Une variable capturée puis jamais relue passait le
    test de présence. Ici on choisit les deux codes de sortie et on regarde
    celui du job."""
    done, _inv, _root = _run_step(SUITE, tmp_path, scope="full",
                                  rc_normal=rc_normal, rc_hist=rc_hist)
    if attendu == "rouge":
        assert done.returncode != 0, (rc_normal, rc_hist, done.stdout)
    else:
        assert done.returncode == 0, (done.stdout, done.stderr)


# ============================================================================
# LE NAVIGATEUR — celui de l'image, aucun dépôt tiers, et PUBLIÉ
# ============================================================================
#
# CE QUE CE LOT (CI-D1) A FERMÉ. La préparation des 37 tests de rendu passait
# par `playwright install --with-deps chromium` : un téléchargement de ~150 Mo
# ET un `apt-get` vers des dépôts tiers — hors de notre contrôle, et première
# cause de panne de ce job. C'est cette panne que le lot supprime.
#
# CE QUI EST ÉTABLI, ET CE QUI NE L'EST PAS. `_find_chromium`
# (src/openinterests/renderers/plan_chart.py) interroge `OI_CHROMIUM`, puis
# `shutil.which` sur `chromium`, `chromium-browser`, `google-chrome`,
# `chrome`, et SEULEMENT ensuite `~/.cache/ms-playwright` : l'ORDRE est
# établi, et l'image ubuntu-24.04 est documentée pour poser
# `/usr/bin/chromium`. Que le binaire téléchargé n'ait jamais servi, ou que
# le navigateur lancé après ce lot soit le même qu'avant, en sont des
# INFÉRENCES — aucun run ne les a mesurées. Le prochain run établira le
# chemin et les versions réellement utilisés.
#
# CE QUE CES TESTS TIENNENT, ET POURQUOI CERTAINS EXÉCUTENT. Interdire une
# sous-chaîne (`apt`, `--with-deps`, `ubuntu-latest`) se lit dans le fichier
# et suffit. Mais « le navigateur publié est celui qui est réellement lancé »
# est une propriété de COMPORTEMENT : les deux étapes sont donc extraites du
# workflow et EXÉCUTÉES, avec un PATH de doublure et un Playwright de
# doublure. Une preuve qui se contenterait de lire le texte accepterait un
# job qui publie un chemin et en lance un autre — la classe de défaut que ce
# dépôt paie en boucle.

import json
import re
import shutil

#: La version de Playwright que la PRODUCTION exécute. Le test ne la recopie
#: pas : il la LIT ici, pour qu'un pin de CI qui s'écarterait du VPS rougisse.
PROD_REQUIREMENTS = REPO / "deploy" / "requirements.txt"

#: `bash` par son chemin absolu : les étapes s'exécutent avec un PATH réduit
#: à la doublure, et la résolution du programme lancé ne doit pas en dépendre.
BASH = shutil.which("bash") or "/bin/bash"

#: Toute commande qui irait chercher un paquet dans un dépôt système.
APT = re.compile(r"\b(apt|apt-get|aptitude|add-apt-repository|dpkg)\b")


def _production_playwright_version() -> str:
    for line in PROD_REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("playwright=="):
            return line.strip().split("==", 1)[1]
    raise AssertionError("la production ne déclare plus de version de Playwright")


def _browser_step() -> dict:
    """L'étape par son EFFET : celle qui publie le navigateur retenu.

    La chercher par son NOM ferait passer un renommage pour une disparition,
    et — pire — laisserait vert un workflow où plus rien ne publie.
    """
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    hits = [step for step in steps
            if "OI_CHROMIUM" in str(step.get("run", ""))
            and "GITHUB_ENV" in str(step.get("run", ""))]
    assert len(hits) == 1, (
        "aucune étape — ou plusieurs — ne publie le navigateur retenu : "
        f"{[step.get('name') for step in steps]}")
    return hits[0]


def _proof_step() -> dict:
    """L'étape qui LANCE le navigateur publié, elle aussi par son effet."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    hits = [step for step in steps
            if "executable_path" in str(step.get("run", ""))]
    assert len(hits) == 1, (
        "aucune étape ne lance le navigateur publié avant la suite")
    return hits[0]


def _proof_script() -> str:
    """Le python embarqué dans l'étape de preuve, extrait de son heredoc."""
    found = re.search(r"<<'PROOF'\n(.*?)\nPROOF\n", _proof_step()["run"], re.S)
    assert found, "le script de preuve n'est plus un heredoc `PROOF`"
    return found.group(1)


def _step_index(step) -> int:
    return _load("tests.yml")["jobs"]["tests"]["steps"].index(step)


def _run_browser_step(tmp_path, *, browsers=(), version="Chromium 152.0.7977.0",
                      env=None):
    """L'étape de résolution, exécutée avec un PATH qui ne contient QUE les
    navigateurs qu'on lui donne — donc identique sur ce Mac et sur le runner.

    Chaque faux navigateur laisse une trace quand il est EXÉCUTÉ : « aucun
    navigateur lancé » se lit sur cette trace, pas sur la sortie du script.
    """
    root = Path(tmp_path)
    binaries = root / "bin"
    binaries.mkdir()
    for name in browsers:
        exe = binaries / name
        # Le shebang porte un chemin ABSOLU : le PATH de l'étape est réduit
        # à ce répertoire, et `/usr/bin/env bash` n'y trouverait rien.
        exe.write_text(f'#!{BASH}\necho "{name}" >> "{root / "executions.txt"}"\n'
                       f'echo "{version} ({name})"\n', encoding="utf-8")
        exe.chmod(0o755)
    script = root / "etape.sh"
    script.write_text(_browser_step()["run"], encoding="utf-8")
    github_env = root / "github_env"
    github_env.write_text("", encoding="utf-8")
    environment = {"PATH": str(binaries), "HOME": str(root),
                   "GITHUB_ENV": str(github_env)}
    environment.update(env or {})
    done = subprocess.run(
        [BASH, str(script)], cwd=str(root), capture_output=True, text=True,
        env=environment)
    return done, github_env.read_text(encoding="utf-8"), binaries


#: Un Playwright de doublure : il n'ouvre rien, il ENREGISTRE avec quel
#: exécutable on lui a demandé de lancer, et rend une version reconnaissable.
STUB_PLAYWRIGHT = """
import json
import os
from contextlib import contextmanager


class _Browser:
    version = "Doublure/152.0.7977.0"

    def close(self):
        pass


class _Chromium:
    def launch(self, **kwargs):
        with open(os.environ["JOURNAL_LANCEMENT"], "w") as sortie:
            json.dump(kwargs, sortie)
        return _Browser()


class _Play:
    chromium = _Chromium()


@contextmanager
def sync_playwright():
    yield _Play()
"""

STUB_METADATA = ("Metadata-Version: 2.1\n"
                 "Name: playwright\n"
                 "Version: {version}\n")


def _run_proof_script(tmp_path, *, declared, on_path=()):
    """Le script de preuve, exécuté contre un Playwright de doublure.

    Ce qui est éprouvé ici n'est PAS que Chromium s'ouvre — aucune machine
    locale ne peut en répondre — mais que le chemin PUBLIÉ est exactement
    celui qui est passé à `launch`, et que les trois versions atterrissent
    dans le journal.
    """
    root = Path(tmp_path)
    stub = root / "doublures"
    (stub / "playwright").mkdir(parents=True)
    (stub / "playwright" / "__init__.py").write_text("", encoding="utf-8")
    (stub / "playwright" / "sync_api.py").write_text(STUB_PLAYWRIGHT,
                                                     encoding="utf-8")
    version = _production_playwright_version()
    dist = stub / f"playwright-{version}.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text(STUB_METADATA.format(version=version),
                                   encoding="utf-8")
    binaries = root / "bin"
    binaries.mkdir()
    for name in on_path:
        exe = binaries / name
        exe.write_text(f"#!{BASH}\n", encoding="utf-8")
        exe.chmod(0o755)
    script = root / "preuve.py"
    script.write_text(_proof_script(), encoding="utf-8")
    journal = root / "lancement.json"
    done = subprocess.run(
        [sys.executable, str(script)], cwd=str(root), capture_output=True,
        text=True,
        env={"PATH": str(binaries), "HOME": str(root),
             "OI_CHROMIUM": declared,
             "JOURNAL_LANCEMENT": str(journal),
             "PYTHONPATH": os.pathsep.join([str(stub), str(REPO / "src")])})
    lance = (json.loads(journal.read_text(encoding="utf-8"))
             if journal.exists() else None)
    return done, lance


# --- ce que le job n'a plus le droit de faire --------------------------------

def test_the_job_names_its_image_instead_of_asking_for_the_latest():
    """`ubuntu-latest` est un ALIAS que GitHub rebascule d'une LTS à la
    suivante à la date qu'il choisit : nommer `ubuntu-24.04` retire CE
    saut-là. L'étiquette fixe la version d'Ubuntu, pas le CONTENU de
    l'image — son navigateur et ses versions bougent avec les
    reconstructions. C'est pourquoi le job résout, vérifie et publie au lieu
    de supposer."""
    assert _load("tests.yml")["jobs"]["tests"]["runs-on"] == "ubuntu-24.04"
    for line in _code_lines("tests.yml"):
        assert "ubuntu-latest" not in line, line.strip()


def test_the_browser_preparation_never_asks_for_system_dependencies():
    """`--with-deps` installait par apt des paquets que le `.deb` de Google
    Chrome a déjà tirés sur cette image. Il ne revient pas."""
    for line in _code_lines("tests.yml"):
        assert "--with-deps" not in line, line.strip()


def test_no_step_reaches_for_a_third_party_package_repository():
    """LE CŒUR DU LOT. Aucune commande de paquets système dans ce job : un
    dépôt tiers indisponible faisait tomber une suite qui n'en dépend pas."""
    for line in _code_lines("tests.yml"):
        assert not APT.search(line), line.strip()


def test_nothing_downloads_a_browser_the_renderer_would_not_launch():
    """`playwright install` téléchargeait ~150 Mo dans `~/.cache/ms-playwright`
    — un répertoire que `_find_chromium` ne consulte QU'APRÈS le PATH. Le
    job ne prépare qu'un seul navigateur : celui qu'il résout, vérifie et
    publie."""
    for line in _code_lines("tests.yml"):
        assert "playwright install" not in line, line.strip()
        assert "ms-playwright" not in line, line.strip()


def test_every_playwright_the_job_installs_is_pinned_to_production():
    """ÉPINGLÉ, ET ÉPINGLÉ À LA PRODUCTION. La version n'est pas recopiée
    dans ce test : elle est LUE dans `deploy/requirements.txt`. Un pin de CI
    qui s'écarterait du VPS ferait juger le code par un pilote que la
    production n'exécute pas."""
    attendu = f"playwright=={_production_playwright_version()}"
    # Le guillemet fermant n'appartient pas au pin : depuis CI-D2, la suite
    # normale porte Playwright dans une variable, vide sur le chemin moteur.
    specs = re.findall(r"--with\s+(playwright[^\s\"']*)",
                       "\n".join(_code_lines("tests.yml")))
    assert specs, "le job n'installe plus Playwright du tout"
    for spec in specs:
        assert spec == attendu, (spec, attendu)


def test_no_render_test_is_removed_by_anything_but_the_render_marker():
    """La seule désélection de tests de rendu est le marqueur `render`, sur
    le chemin moteur (CI-D2) — jamais un `-k`, un `--deselect` ou un
    `--ignore`, qui retireraient une population qu'aucun test ne recompte.
    Le garde anti-V-57 — un skip de rendu est un ÉCHEC — reste câblé."""
    run = _suite_step()["run"]
    for ligne in [ln for ln in run.splitlines() if "-m pytest" in ln]:
        for interdit in (" -k ", "--deselect", "--ignore"):
            assert interdit not in ligne, ligne.strip()
    assert "no headless chromium" in run, (
        "le garde qui fait d'un skip de rendu un échec a disparu")


# --- le navigateur retenu : publié, et publié AVANT d'être utilisé -----------

def test_the_job_publishes_the_browser_it_will_use():
    """Sans cette étape, le navigateur réellement lancé n'est écrit nulle
    part : un run vert ne dirait pas contre quoi les 37 tests ont rendu."""
    assert _browser_step() is not None


def test_the_browser_is_settled_and_proven_before_the_suite_that_needs_it():
    """Un refus qui coûte le prix d'un succès n'est pas un refus rapide : la
    résolution et la preuve précèdent la suite, pas l'inverse."""
    suite = _step_index(_suite_step())
    assert _step_index(_browser_step()) < _step_index(_proof_step()) < suite


def test_the_step_resolves_the_browser_by_the_same_rule_as_the_renderer():
    """LES DEUX SURFACES SONT LE MÊME MÉCANISME. `_find_chromium` interroge
    `shutil.which` sur quatre noms dans un ordre ; l'étape interroge
    `command -v` sur les mêmes noms dans le même ordre. Le test le vérifie
    en donnant à l'étape un PATH que Python interroge ensuite lui-même."""
    for browsers in (("chromium",), ("chromium-browser",), ("google-chrome",),
                     ("chrome",), ("chromium", "google-chrome")):
        with tempfile.TemporaryDirectory() as tmp:
            done, published, binaries = _run_browser_step(tmp, browsers=browsers)
            assert done.returncode == 0, done.stderr
            attendu = next(
                chemin for chemin in
                (shutil.which(nom, path=str(binaries))
                 for nom in ("chromium", "chromium-browser", "google-chrome",
                             "chrome"))
                if chemin)
            assert published.strip() == f"OI_CHROMIUM={attendu}", (
                browsers, published)


def test_the_published_browser_carries_its_path_and_its_version_to_the_log():
    """Un run doit pouvoir être CITÉ sans relire un script : le chemin exact
    et la version du binaire atterrissent dans le journal."""
    with tempfile.TemporaryDirectory() as tmp:
        done, published, binaries = _run_browser_step(
            tmp, browsers=("chromium",), version="Chromium 152.0.7977.0")
        assert done.returncode == 0, done.stderr
        assert str(binaries / "chromium") in done.stdout, done.stdout
        assert "152.0.7977.0" in done.stdout, done.stdout
        assert "OI_CHROMIUM=" in published


def test_an_image_without_a_browser_fails_the_job_instead_of_skipping():
    """LA RÈGLE NON NÉGOCIABLE DE CE WORKFLOW. Une absence de navigateur ne
    doit jamais se traduire par 37 tests qui passent parce qu'ils n'ont pas
    tourné. Elle rougit ici, en deux secondes, et elle NOMME la classe."""
    with tempfile.TemporaryDirectory() as tmp:
        done, published, _bin = _run_browser_step(tmp, browsers=())
        assert done.returncode == 1, done.stdout + done.stderr
        assert "::error::" in done.stdout, done.stdout
        assert "V-57" in done.stdout, done.stdout
        assert published.strip() == "", published


# --- la preuve : ce qui est publié est ce qui est LANCÉ ----------------------

def test_the_proof_launches_exactly_the_browser_the_job_published():
    """L'INVARIANT QUE TOUT LE LOT SERT. Publier un chemin et en lancer un
    autre serait la même faute qu'un garde qui accuse la mauvaise cause : le
    journal deviendrait une fiction. Ici, l'argument reçu par `launch` est
    lu, et il doit être le chemin publié."""
    with tempfile.TemporaryDirectory() as tmp:
        navigateur = Path(tmp) / "navigateur-de-l-image"
        navigateur.write_text("", encoding="utf-8")
        done, lance = _run_proof_script(tmp, declared=str(navigateur))
        assert done.returncode == 0, done.stdout + done.stderr
        assert lance is not None, "rien n'a été lancé"
        assert lance["executable_path"] == str(navigateur), lance


def test_the_proof_publishes_the_path_the_browser_version_and_playwright():
    """Les trois faits demandés au journal, et aucun recopié d'un fichier :
    le chemin vient de la résolution, la version du navigateur vient de
    Playwright, la version de Playwright de son propre paquet."""
    with tempfile.TemporaryDirectory() as tmp:
        navigateur = Path(tmp) / "navigateur-de-l-image"
        navigateur.write_text("", encoding="utf-8")
        done, _lance = _run_proof_script(tmp, declared=str(navigateur))
        assert done.returncode == 0, done.stdout + done.stderr
        assert str(navigateur) in done.stdout, done.stdout
        assert "Doublure/152.0.7977.0" in done.stdout, done.stdout
        assert _production_playwright_version() in done.stdout, done.stdout


def test_a_published_path_the_renderer_does_not_resolve_fails_the_job():
    """DEUX SURFACES QUI DIVERGENT, REFUSÉES. Si le chemin publié n'existe
    pas, `_find_chromium` l'ignore et répond autre chose : le job doit
    rougir plutôt que laisser la suite tourner contre un binaire que
    personne n'a nommé."""
    with tempfile.TemporaryDirectory() as tmp:
        done, lance = _run_proof_script(
            tmp, declared=str(Path(tmp) / "n-existe-pas"),
            on_path=("chromium",))
        assert done.returncode == 1, done.stdout + done.stderr
        assert "::error::" in done.stdout, done.stdout
        assert lance is None, "un navigateur a été lancé malgré la divergence"


def test_a_job_that_published_nothing_never_reaches_the_suite():
    """Si l'étape de résolution disparaissait, la preuve ne trouverait aucun
    chemin publié — et elle refuse, au lieu de laisser `_find_chromium` se
    débrouiller en silence."""
    with tempfile.TemporaryDirectory() as tmp:
        done, lance = _run_proof_script(tmp, declared="", on_path=("chromium",))
        assert done.returncode == 1, done.stdout + done.stderr
        assert lance is None


# ============================================================================
# LA CAPACITÉ DE RENDU — le navigateur requis seulement quand le rendu l'est
# ============================================================================
#
# CE QUE CE LOT (CI-D2) FERME. Chaque livraison résolvait, lançait et exigeait
# le navigateur de l'image, même quand elle ne touchait que le moteur : une
# panne de ce navigateur bloquait le chemin critique pour une capacité qu'il
# n'utilise pas. Une décision fail-closed dit désormais si le rendu est
# requis ; la SEULE réponse qui retire le navigateur exige que chaque chemin
# du diff soit un chemin moteur reconnu.
#
# CE QUI NE BOUGE PAS. Le décideur de périmètre historique, son manifeste et
# l'invocation historique ; le check `tests` ; l'enchaînement vers `qa / qa`.
# Et dès que le rendu est requis, tout le comportement du lot CI-D1.

import ast

RENDER_SCOPE = REPO / "scripts" / "ci" / "render_scope.sh"

#: La porte que les deux étapes du navigateur ouvrent en premier. Toute
#: valeur autre que `not_required` — absente comprise — laisse passer.
GATE = 'if [ "${render:-}" = "not_required" ]; then'


def _render_step() -> dict:
    """L'étape de décision, par son EFFET : celle qui appelle le script."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    hits = [step for step in steps
            if "render_scope.sh" in str(step.get("run", ""))]
    assert len(hits) == 1, [step.get("name") for step in steps]
    return hits[0]


def _selection(invocation: str) -> str:
    """La sélection `-m` que la suite normale a RÉELLEMENT passée à pytest."""
    assert " -m " in invocation, invocation
    return invocation.rsplit(" -m ", 1)[1]


# --- la décision, placée avant tout ce qu'elle épargne ------------------------

def test_the_render_decision_precedes_every_installation_and_the_browser():
    """Décider après avoir préparé le navigateur n'isolerait rien : la
    décision précède `setup-python`, `uv`, la résolution et la preuve."""
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    decision = _step_index(_render_step())
    installations = [n for n, step in enumerate(steps)
                     if ("uses" in step and "checkout" not in str(step["uses"]))
                     or "pip install" in str(step.get("run", ""))]
    assert installations and decision < min(installations), (
        decision, installations)
    assert (decision < _step_index(_browser_step())
            < _step_index(_proof_step()) < _step_index(_suite_step()))


@pytest.mark.parametrize("sortie", ["render=required\n",
                                    "render=not_required\n"])
def test_an_exact_render_answer_is_accepted_and_published(tmp_path, sortie):
    done, _inv, root = _run_step("render", tmp_path, scope_output=sortie)
    assert done.returncode == 0, done.stderr
    assert (root / "github_env").read_text(encoding="utf-8") == sortie


@pytest.mark.parametrize("sortie", [
    "", "render=peut-être\n", "render=not_required et un mot\n",
    "not_required\n", "render=not_required\nrender=required\n",
    "scope=normal\n"],
    ids=["vide", "inconnue", "bavarde", "sans-préfixe", "double",
         "autre-décideur"])
def test_any_other_render_answer_fails_the_job_and_publishes_nothing(
        tmp_path, sortie):
    done, _inv, root = _run_step("render", tmp_path, scope_output=sortie)
    assert done.returncode != 0, (done.stdout, done.stderr)
    publie = root / "github_env"
    assert not publie.exists() or "render=" not in publie.read_text(
        encoding="utf-8")


# --- le navigateur : ni résolu ni lancé sur le chemin moteur ------------------

def test_an_engine_delivery_neither_resolves_nor_launches_a_browser(tmp_path):
    """Un navigateur EST sur le PATH : l'étape ne le cherche pas, ne le
    lance pas, et ne publie rien."""
    done, published, _bin = _run_browser_step(
        tmp_path, browsers=("chromium",), env={"render": "not_required"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert published.strip() == "", published
    assert not (Path(tmp_path) / "executions.txt").exists(), "un navigateur a été lancé"
    assert "render=not_required" in done.stdout, done.stdout


@pytest.mark.parametrize("valeur", [None, "", "required", "not-required",
                                    "NOT_REQUIRED", " not_required"])
def test_any_other_render_value_still_demands_the_browser(tmp_path, valeur):
    """FAIL-CLOSED. Une décision absente, vide ou mal écrite n'est pas une
    livraison moteur : sans navigateur, le job rougit comme sous CI-D1."""
    env = {} if valeur is None else {"render": valeur}
    done, published, _bin = _run_browser_step(tmp_path, browsers=(), env=env)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "V-57" in done.stdout, done.stdout
    assert published.strip() == "", published


def test_an_engine_delivery_never_reaches_the_browser_proof(tmp_path):
    """L'étape de preuve n'appelle pas `uv` : aucune roue Playwright, aucun
    lancement."""
    root = Path(tmp_path)
    faux = root / "bin"
    faux.mkdir()
    journal = root / "uv.txt"
    (faux / "uv").write_text(f'#!{BASH}\necho appel >> "{journal}"\n',
                             encoding="utf-8")
    (faux / "uv").chmod(0o755)
    script = root / "preuve.sh"
    script.write_text(_proof_step()["run"], encoding="utf-8")
    done = subprocess.run(
        [BASH, str(script)], cwd=str(root), capture_output=True, text=True,
        env={"PATH": f"{faux}:/usr/bin:/bin", "HOME": str(root),
             "render": "not_required"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert not journal.exists(), "la preuve a invoqué uv sur le chemin moteur"
    assert "render=not_required" in done.stdout, done.stdout


def test_both_browser_steps_open_on_the_same_gate_before_anything_else():
    """UNE porte, écrite à l'identique, en tête des deux étapes : deux
    conditions rédigées différemment finiraient par ne plus dire la même
    chose."""
    for step in (_browser_step(), _proof_step()):
        executables = [ln.strip() for ln in step["run"].splitlines()
                       if ln.strip() and not ln.strip().startswith("#")]
        assert executables[:2] == ["set -euo pipefail", GATE], executables[:3]


# --- la suite : la sélection réellement passée à pytest -----------------------

def test_an_engine_delivery_runs_the_suite_without_playwright_or_render_tests(
        tmp_path):
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="normal",
                                         env={"render": "not_required"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert (_selection(invocations[0])
            == "not historical and not sdk_contract and not render")
    assert "playwright" not in invocations[0], invocations[0]


@pytest.mark.parametrize("valeur", [None, "", "required", "peut-être"])
def test_any_other_render_value_runs_the_render_tests_with_playwright(
        tmp_path, valeur):
    env = {} if valeur is None else {"render": valeur}
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="normal",
                                         env=env)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _selection(invocations[0]) == "not historical and not sdk_contract"
    assert (f"--with playwright=={_production_playwright_version()}"
            in invocations[0]), invocations[0]


def test_the_render_decision_never_touches_the_historical_invocation(tmp_path):
    """Les deux décisions sont indépendantes : le contrat de forme du SDK et
    la validation historique reçoivent la même commande sur les deux chemins."""
    _d1, moteur, _r1 = _run_step(SUITE, tmp_path / "moteur", scope="full",
                                 env={"render": "not_required"})
    _d2, rendu, _r2 = _run_step(SUITE, tmp_path / "rendu", scope="full",
                                env={"render": "required"})
    assert len(moteur) == len(rendu) == 3, (moteur, rendu)
    assert moteur[1:] == rendu[1:]


@pytest.mark.parametrize("render,ligne,attendu", [
    ("not_required", "SKIPPED [1] tests/test_neuf.py:3: could not import "
     "'playwright': No module named 'playwright'", "rouge"),
    ("required", "SKIPPED [37] tests/test_plan_chart.py:140: "
     "no headless chromium", "rouge"),
    ("required", "SKIPPED [1] tests/test_plan_chart.py:900: une autre raison",
     "rouge"),
    (None, "SKIPPED [1] tests/test_plan_chart.py:900: une autre raison",
     "rouge"),
    ("required", "SKIPPED [1] tests/data/test_fetch_live.py:13: live "
     "network fetch, opt-in", "vert"),
    ("not_required", "SKIPPED [1] tests/data/test_fetch_live.py:13: live "
     "network fetch, opt-in", "vert")],
    ids=["moteur-playwright-absent", "requis-chromium", "requis-autre-skip",
         "absent-autre-skip", "requis-skip-sans-rapport",
         "moteur-skip-sans-rapport"])
def test_a_render_test_that_did_not_run_is_never_green(tmp_path, render,
                                                      ligne, attendu):
    """Désélectionné n'est pas sauté. Un test de rendu SAUTÉ — navigateur ou
    Playwright absent, ou n'importe quel skip du fichier de rendu quand le
    rendu est requis — rend le job rouge, pytest eût-il rendu 0."""
    env = {} if render is None else {"render": render}
    done, _inv, _root = _run_step(SUITE, tmp_path, scope="normal", env=env,
                                  uv_output=ligne + "\n")
    if attendu == "rouge":
        assert done.returncode != 0, done.stdout
        assert "::error::" in done.stdout, done.stdout
    else:
        assert done.returncode == 0, done.stdout + done.stderr


# --- la population : collectée, sans Playwright, et partitionnée exactement ---

#: Un greffon pytest qui RECENSE la collecte avant et après désélection, et
#: fait ÉCHOUER tout import de Playwright — l'état exact du chemin moteur.
RECENSEMENT = '''
import json
import os
import sys

import pytest


class _SansPlaywright:
    def find_spec(self, name, path=None, target=None):
        if name == "playwright" or name.startswith("playwright."):
            raise ModuleNotFoundError(f"No module named {name!r} (doublure)")
        return None


sys.meta_path.insert(0, _SansPlaywright())


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    config._recensement = [{
        "id": item.nodeid,
        "fonction": getattr(item, "originalname", item.name),
        "render": item.get_closest_marker("render") is not None,
        "chromium": "no headless chromium" in [
            m.kwargs.get("reason") for m in item.iter_markers("skipif")],
        "historical": item.get_closest_marker("historical") is not None,
        "sdk_contract": item.get_closest_marker("sdk_contract") is not None,
    } for item in items]


def pytest_collection_finish(session):
    with open(os.environ["RECENSEMENT"], "w", encoding="utf-8") as sortie:
        json.dump({"tous": session.config._recensement,
                   "retenus": [item.nodeid for item in session.items]}, sortie)
'''


def _recenser(dossier, selection):
    dossier.mkdir(parents=True)
    (dossier / "recensement_rendu.py").write_text(RECENSEMENT, encoding="utf-8")
    sortie = dossier / "recensement.json"
    env = dict(os.environ)
    env.pop("OI_HISTORICAL_AUDIT", None)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(dossier)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["RECENSEMENT"] = str(sortie)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q",
         "-p", "recensement_rendu", "-p", "no:cacheprovider",
         "-m", selection],
        cwd=str(REPO), capture_output=True, text=True, env=env)
    donnees = (json.loads(sortie.read_text(encoding="utf-8"))
               if sortie.exists() else None)
    return done, donnees


@pytest.fixture(scope="module")
def recensements(tmp_path_factory):
    """Les deux sélections que le workflow passe RÉELLEMENT, chacune
    collectée sur tout l'arbre. Aucune expression n'est recopiée ici."""
    base = tmp_path_factory.mktemp("recensement")
    resultats = {}
    for render in ("not_required", "required"):
        _done, invocations, _root = _run_step(
            SUITE, base / f"etape-{render}", scope="normal",
            env={"render": render})
        selection = _selection(invocations[0])
        resultats[render] = (selection,
                             *_recenser(base / f"collecte-{render}", selection))
    return resultats


def test_the_whole_tree_collects_without_playwright(recensements):
    for render, (selection, done, donnees) in recensements.items():
        assert done.returncode == 0, (render, selection, done.stdout[-3000:],
                                      done.stderr[-3000:])
        assert donnees is not None, (render, done.stdout[-3000:])


def test_the_render_marker_and_the_browser_skip_are_one_population(
        recensements):
    """LES DEUX SURFACES JUMELLES. Un test qui saute faute de navigateur sans
    porter `render` tournerait sur le chemin moteur ; un test `render` sans ce
    skip ne serait pas un test de navigateur."""
    _sel, _done, donnees = recensements["required"]
    rendu = {r["id"] for r in donnees["tous"] if r["render"]}
    navigateur = {r["id"] for r in donnees["tous"] if r["chromium"]}
    assert rendu, "aucun test de rendu collecté"
    assert rendu == navigateur, sorted(rendu ^ navigateur)


def test_the_two_selections_partition_the_reference_population_exactly(
        recensements):
    """La référence est la suite normale d'avant CI-D2. Rendu requis : elle
    entière. Chemin moteur : elle, moins EXACTEMENT les tests de rendu."""
    _s1, _d1, requis = recensements["required"]
    _s2, _d2, moteur = recensements["not_required"]
    assert requis["tous"] == moteur["tous"]
    tous = requis["tous"]
    reference = {r["id"] for r in tous
                 if not r["historical"] and not r["sdk_contract"]}
    rendu = {r["id"] for r in tous if r["render"]}
    assert len(set(requis["retenus"])) == len(requis["retenus"])
    assert set(requis["retenus"]) == reference
    assert rendu <= reference
    assert set(moteur["retenus"]) == reference - rendu


# --- la clôture du renderer ne contient aucun chemin moteur -------------------

def _cloture_statique(fichiers):
    """Les modules du dépôt que ces fichiers importent, transitivement, y
    compris les imports écrits DANS une fonction — un import paresseux du
    renderer est un import."""
    racines = (REPO / "src", REPO / "tests")

    def resoudre(module):
        for racine in racines:
            base = racine.joinpath(*module.split("."))
            if (base / "__init__.py").is_file():
                return base / "__init__.py"
            if base.with_suffix(".py").is_file():
                return base.with_suffix(".py")
        return None

    vus, pile = set(), [REPO / f for f in fichiers]
    while pile:
        chemin = pile.pop()
        relatif = str(chemin.relative_to(REPO))
        if relatif in vus:
            continue
        vus.add(relatif)
        paquet = (".".join(chemin.with_suffix("").relative_to(REPO / "src").parts)
                  if relatif.startswith("src/") else "")
        for noeud in ast.walk(ast.parse(chemin.read_text(encoding="utf-8"))):
            noms = []
            if isinstance(noeud, ast.Import):
                noms = [alias.name for alias in noeud.names]
            elif isinstance(noeud, ast.ImportFrom):
                parties = paquet.split(".") if noeud.level else []
                if noeud.level and chemin.name != "__init__.py":
                    parties = parties[:-1]
                if noeud.level > 1:
                    parties = parties[:len(parties) - (noeud.level - 1)]
                module = ".".join(parties + ([noeud.module] if noeud.module else []))
                noms = [module] + [f"{module}.{a.name}" for a in noeud.names]
            for nom in noms:
                morceaux = nom.split(".")
                for n in range(1, len(morceaux) + 1):
                    cible = resoudre(".".join(morceaux[:n]))
                    if cible and str(cible.relative_to(REPO)) not in vus:
                        pile.append(cible)
    return vus


def _tests_de_rendu(recensements):
    _sel, _done, donnees = recensements["required"]
    rendu = [r for r in donnees["tous"] if r["render"]]
    return ({r["id"].split("::")[0] for r in rendu},
            {r["fonction"] for r in rendu})


def test_no_dynamic_import_escapes_the_render_closure(recensements):
    """La clôture statique n'est une clôture que s'il n'y a pas d'import
    dynamique. Dans le fichier de rendu, seuls les tests NON `render` sont
    exemptés : c'est là que vit le chargement de `scripts/daily_brief.py`."""
    fichiers, fonctions = _tests_de_rendu(recensements)
    interdits = {"importlib", "__import__", "import_module", "exec_module",
                 "spec_from_file_location"}
    suspects = []
    for relatif in sorted(_cloture_statique(fichiers)):
        arbre = ast.parse((REPO / relatif).read_text(encoding="utf-8"))
        noeuds = [arbre]
        if relatif in fichiers:
            noeuds = [n for n in arbre.body
                      if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                      or n.name in fonctions or not n.name.startswith("test")]
        for noeud in noeuds:
            for sous in ast.walk(noeud):
                nom = (sous.id if isinstance(sous, ast.Name)
                       else sous.attr if isinstance(sous, ast.Attribute)
                       else sous.name.split(".")[0] if isinstance(sous, ast.alias)
                       else None)
                if nom in interdits:
                    suspects.append((relatif, getattr(sous, "lineno", None), nom))
    assert suspects == [], suspects


GIT_RENDU = ["git", "-c", "user.name=t", "-c", "user.email=t@l",
             "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]


def _git_rendu(repo, *argv):
    done = subprocess.run([*GIT_RENDU, *argv], cwd=str(repo),
                          capture_output=True, text=True)
    assert done.returncode == 0, (argv, done.stderr)
    return done.stdout


def _ecrire(repo, fichiers):
    for relatif, contenu in fichiers.items():
        cible = Path(repo) / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(contenu, bytes):
            cible.write_bytes(contenu)
        else:
            cible.write_text(contenu, encoding="utf-8")


def _depot_rendu(tmp_path, fichiers):
    """Un vrai dépôt git, le VRAI script, une base publiée comme origin/main."""
    repo = Path(tmp_path) / "depot"
    repo.mkdir(parents=True)
    _git_rendu(repo, "init", "-q")
    _ecrire(repo, {"scripts/ci/render_scope.sh": RENDER_SCOPE.read_bytes(),
                   **fichiers})
    _git_rendu(repo, "add", "-A")
    _git_rendu(repo, "commit", "-qm", "base")
    _git_rendu(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo


def _livrer(repo, fichiers, message="livraison"):
    _ecrire(repo, fichiers)
    _git_rendu(repo, "add", "-A")
    _git_rendu(repo, "commit", "-qm", message)


def _decider_rendu(repo, extra=None):
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
           "HOME": str(repo), "GIT_CEILING_DIRECTORIES": str(Path(repo).parent)}
    env.update(extra or {})
    return subprocess.run(["bash", str(RENDER_SCOPE)], cwd=str(repo),
                          capture_output=True, text=True, env=env)


def _rend(repo, attendu, raison=None, extra=None):
    """La réponse, exactement une ligne ; et quand on la connaît, la RAISON —
    sans elle, une scène requise pour une autre cause passerait pour la
    preuve de son garde."""
    done = _decider_rendu(repo, extra)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"render={attendu}\n", (done.stdout, done.stderr)
    if raison is not None:
        assert raison in done.stderr, (raison, done.stderr)


#: Une base qui porte, AVANT la livraison, chaque fichier qu'une scène
#: modifie — une modification n'existe que sur un fichier présent.
BASE_RENDU = {
    "deploy/.qa": "1\n",
    "deploy/requirements.txt": "playwright==1.62.0\n",
    "docs/machine/MUTATION-EXECUTION.json": "{}\n",
    "scripts/mutate_execution.py": "x = 1\n",
    "scripts/daily_brief.py": "x = 1\n",
    "analysis/qa.py": "x = 1\n",
    "pyproject.toml": "[project]\n",
    ".github/workflows/tests.yml": "name: tests\n",
    "src/openinterests/__init__.py": "",
    "src/openinterests/read.py": "x = 1\n",
    "src/openinterests/renderers/plan_chart.py": "x = 1\n",
    "src/openinterests/research/machine/probe.py": "x = 1\n",
    "tests/HISTORICAL-MANIFEST.json": "{}\n",
    "tests/conftest.py": "x = 1\n",
    "tests/test_probe.py": "def test_x():\n    pass\n",
    "tests/fixtures/state.json": "{}\n",
    "exemplars/a.read.json": "{}\n",
}

#: Une livraison moteur calquée sur une livraison RÉELLE (#461, journal L4a-1).
LIVRAISON_MOTEUR = {
    "deploy/.qa": "2\n",
    "docs/tranches/2026-09-12-journal.md": "brief\n",
    "docs/machine/MUTATION-EXECUTION.json": '{"a": 1}\n',
    "scripts/mutate_execution.py": "x = 2\n",
    "src/openinterests/research/machine/l4/registry.py": "x = 1\n",
    "tests/HISTORICAL-MANIFEST.json": '{"a": 1}\n',
    "tests/l4_second_writer.py": "import os\n",
    "tests/test_l4_registry.py": "def test_y():\n    pass\n",
    "tests/test_probe.py": "def test_x():\n    assert True\n",
}


def test_a_recognised_engine_delivery_needs_no_browser(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _livrer(repo, LIVRAISON_MOTEUR)
    _rend(repo, "not_required")


@pytest.mark.parametrize("chemin,contenu", [
    ("src/openinterests/renderers/plan_chart.py", "x = 2\n"),
    ("src/openinterests/read.py", "x = 2\n"),
    ("src/openinterests/__init__.py", "# un octet\n"),
    ("tests/fixtures/state.json", '{"a": 1}\n'),
    ("exemplars/b.read.json", "{}\n"),
    ("pyproject.toml", "[project]\nname = 'x'\n"),
    ("uv.lock", "version = 1\n"),
    ("deploy/requirements.txt", "playwright==1.63.0\n"),
    (".github/workflows/tests.yml", "name: tests2\n"),
    ("scripts/ci/render_scope.sh", None),
    ("tests/conftest.py", "x = 2\n"),
    ("tests/__init__.py", ""),
    ("tests/test_nouveau_rendu.py", "from openinterests.renderers import plan_chart\n"),
    ("tests/test_navigateur.py", "import playwright\n"),
    ("tests/test_chrome.py", "# needs Chromium\n"),
    ("tests/notify/test_x.py", "def test_z():\n    pass\n"),
    ("scripts/daily_brief.py", "x = 2\n"),
    ("analysis/qa.py", "x = 2\n"),
    ("README.md", "readme\n"),
    ("src/openinterests/research_bis/x.py", "x = 1\n"),
    ("docsx/a.md", "a\n"),
], ids=lambda valeur: valeur if isinstance(valeur, str) and "/" in valeur
    or valeur in ("pyproject.toml", "uv.lock", "README.md") else "")
def test_anything_the_renderer_or_its_dependencies_see_needs_the_browser(
        tmp_path, chemin, contenu):
    """Le renderer, ses dépendances partagées, le décideur lui-même, un test
    qui cite le navigateur, un chemin inconnu, et deux pièges de préfixe :
    UN seul de ces chemins suffit à rendre le rendu requis."""
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    if contenu is None:
        contenu = RENDER_SCOPE.read_text(encoding="utf-8") + "\n# un octet\n"
    _livrer(repo, {**LIVRAISON_MOTEUR, chemin: contenu})
    _rend(repo, "required", raison=chemin)


def test_a_long_test_module_citing_the_browser_early_still_needs_it(tmp_path):
    """LE DÉFAUT QUE CE TEST ÉPINGLE, trouvé le 2026-09-13 par le test de
    clôture sur `tests/test_plan_chart.py`. `printf … | grep -q` sous
    `pipefail` : grep sort au premier motif, printf reçoit SIGPIPE, le tube
    rend 141, et le `if` conclut « ne cite rien ». Fail-open sur tout module
    plus long qu'un tampon de tube — donc sur le fichier de rendu lui-même."""
    corps = "import playwright\n" + "# remplissage\n" * 20000
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _livrer(repo, {**LIVRAISON_MOTEUR, "tests/test_long_rendu.py": corps})
    _rend(repo, "required", raison="tests/test_long_rendu.py")


def test_an_older_renderer_commit_on_the_branch_still_needs_the_browser(tmp_path):
    """La branche est jugée ENTIÈRE : un dernier commit moteur ne blanchit
    pas un commit renderer antérieur."""
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _livrer(repo, {"src/openinterests/renderers/plan_chart.py": "x = 3\n"}, "rendu")
    _livrer(repo, LIVRAISON_MOTEUR)
    _rend(repo, "required", raison="plan_chart.py")


def test_a_deleted_engine_file_is_an_unknown_impact(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _git_rendu(repo, "rm", "-q", "scripts/mutate_execution.py")
    _git_rendu(repo, "commit", "-qm", "suppression")
    _rend(repo, "required", raison="statut D")


def test_a_renamed_engine_file_is_an_unknown_impact(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _git_rendu(repo, "mv", "docs/machine/MUTATION-EXECUTION.json",
               "docs/machine/MUTATION.json")
    _git_rendu(repo, "commit", "-qm", "renommage")
    _rend(repo, "required", raison="statut D")


def test_a_path_git_has_to_quote_is_an_unknown_impact(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _livrer(repo, {"docs/résumé.md": "x\n"})
    _rend(repo, "required", raison="cité")


def test_an_empty_diff_is_an_unknown_impact(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _rend(repo, "required", raison="diff vide")


def test_a_branch_without_a_base_is_an_unknown_impact(tmp_path):
    repo = _depot_rendu(tmp_path, BASE_RENDU)
    _livrer(repo, LIVRAISON_MOTEUR)
    _git_rendu(repo, "update-ref", "-d", "refs/remotes/origin/main")
    _rend(repo, "required", raison="aucune base")


def test_outside_a_repository_is_an_unknown_impact(tmp_path):
    ailleurs = Path(tmp_path) / "ailleurs"
    ailleurs.mkdir()
    _rend(ailleurs, "required", raison="pas de dépôt")


def test_the_force_can_only_ask_for_more(tmp_path):
    """`RENDER_FORCE=required` réarme le navigateur sans revert ; aucune
    valeur ne le retire."""
    repo = _depot_rendu(tmp_path / "moteur", BASE_RENDU)
    _livrer(repo, LIVRAISON_MOTEUR)
    _rend(repo, "required", raison="demandé", extra={"RENDER_FORCE": "required"})
    repo = _depot_rendu(tmp_path / "rendu", BASE_RENDU)
    _livrer(repo, {"src/openinterests/renderers/plan_chart.py": "x = 2\n"})
    _rend(repo, "required", extra={"RENDER_FORCE": "not_required"})


def test_no_file_the_render_tests_load_or_read_is_recognised_as_engine(
        recensements, tmp_path):
    """LA LISTE MOTEUR N'EST PAS RECOPIÉE : chaque fichier de la clôture est
    modifié SEUL, et le vrai script doit le juger requis. Élargir un préfixe
    moteur sur le renderer fait tomber ce test.

    Les modules viennent de la clôture statique ; le collecteur charge
    `tests/__init__.py` et `tests/conftest.py` sans qu'aucun import ne les
    nomme ; les trois racines de données sont celles que les tests de rendu
    ont OUVERTES contre un vrai navigateur (observé le 2026-09-13)."""
    fichiers, _fonctions = _tests_de_rendu(recensements)
    cloture = _cloture_statique(fichiers) | {"tests/__init__.py",
                                              "tests/conftest.py"}
    for racine in ("src/openinterests/renderers/vendor", "tests/fixtures",
                   "exemplars"):
        premiers = sorted(p for p in (REPO / racine).rglob("*") if p.is_file())
        assert premiers, racine
        cloture.add(str(premiers[0].relative_to(REPO)))
    repo = _depot_rendu(tmp_path, {r: (REPO / r).read_bytes() for r in cloture})
    base = _git_rendu(repo, "rev-parse", "HEAD").strip()
    juges_moteur = []
    for relatif in sorted(cloture):
        cible = repo / relatif
        cible.write_bytes(cible.read_bytes() + b"\n")
        _git_rendu(repo, "commit", "-qam", relatif)
        done = _decider_rendu(repo)
        if done.stdout != "render=required\n":
            juges_moteur.append((relatif, done.stdout, done.stderr))
        _git_rendu(repo, "reset", "-q", "--hard", base)
    assert juges_moteur == []
