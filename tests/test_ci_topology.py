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
    lignes = [ln for ln in run.splitlines() if "-m pytest" in ln]
    # LE WORKFLOW PORTE DEUX BRANCHES — chemin court, chemin complet — donc
    # deux invocations normales exclusives l'une de l'autre. Ce qui doit
    # rester UNIQUE est la validation historique : la compter, et non les
    # compter toutes, est la grandeur de la règle.
    historiques = [ln for ln in lignes
                   if "-m historical" in ln and "not historical" not in ln]
    assert len(historiques) == 1, [ln.strip() for ln in historiques]
    for ligne in lignes:
        assert "not historical" in ligne or "-m historical" in ligne, (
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
    assert _load("qa.yml")["jobs"]["qa"]["runs-on"] == ["self-hosted", "vps"]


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


def _harness(tmp_path, *, scope_output, rc_normal=0, rc_hist=0,
             empreintes=("meme", "meme"), empreinte_rc=0):
    """Un plateau où le décideur et `uv` sont des doublures.

    Le décideur rend ce qu'on lui dit de rendre ; `uv` enregistre ses
    arguments et sort avec le code qu'on choisit. Le reste est le vrai
    script du workflow, extrait du fichier.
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
    (root / "scripts" / "ci" / "test_scope.sh").write_text(
        f"#!/usr/bin/env bash\ncat {root / 'sortie.txt'}\n", encoding="utf-8")
    faux = root / "bin"
    faux.mkdir()
    journal = root / "invocations.txt"
    # LA DOUBLURE MARQUE SON DÉBUT ET SA FIN. Sans les deux, on ne peut
    # affirmer que la concurrence que le journal SUGGÈRE a réellement eu
    # lieu : deux lancements séquentiels laissent les mêmes lignes.
    (faux / "uv").write_text(
        "#!/usr/bin/env bash\n"
        f'printf "%s\\n" "$*" >> {journal}\n'
        'case "$*" in *"-m pytest"*) sleep 0.4;; esac\n'
        f'printf "FIN %s\\n" "$*" >> {journal}\n'
        f'case "$*" in *"not historical"*) exit {rc_normal};; '
        f'*"-m pytest"*) exit {rc_hist};; *) exit 0;; esac\n',
        encoding="utf-8")
    (faux / "uv").chmod(0o755)
    # L'EMPREINTE DE L'ENSEMBLE OBSERVÉ, DOUBLÉE. Le vrai script est
    # éprouvé par `tests/test_observed_state.py` ; ici on veut choisir ce
    # qu'il rend AVANT et APRÈS, pour prouver que l'étape bloque sur un
    # écart — la propriété que la simultanéité rend nécessaire.
    (root / "empreintes.txt").write_text(
        "\n".join(empreintes) + "\n", encoding="utf-8")
    (root / "scripts" / "ci" / "observed_state.py").write_text(
        "import pathlib, sys\n"
        f"rc = {empreinte_rc}\n"
        "if rc:\n    sys.exit(rc)\n"
        f"p = pathlib.Path({str(root / 'empreintes.txt')!r})\n"
        "lignes = p.read_text().split()\n"
        "print(lignes[0])\n"
        "p.write_text('\\n'.join(lignes[1:] or lignes) + '\\n')\n",
        encoding="utf-8")
    return root, journal, faux


_BRUT: list = []


def _run_step(step_name, tmp_path, *, scope="full", scope_output=None,
              rc_normal=0, rc_hist=0, env=None,
              empreintes=("meme", "meme"), empreinte_rc=0):
    steps = _load("tests.yml")["jobs"]["tests"]["steps"]
    body = [s for s in steps
            if (s.get("id") == step_name or s.get("name") == step_name)][0]["run"]
    root, journal, faux = _harness(tmp_path, scope_output=scope_output or "",
                                   rc_normal=rc_normal, rc_hist=rc_hist,
                                   empreintes=empreintes,
                                   empreinte_rc=empreinte_rc)
    script = root / "etape.sh"
    script.write_text(body, encoding="utf-8")
    environment = {"PATH": f"{faux}:/usr/bin:/bin:/usr/local:/usr/local/bin",
                   "HOME": str(root), "scope": scope,
                   "GITHUB_ENV": str(root / "github_env"),
                   "RUNNER_TEMP": str(root)}
    environment.update(env or {})
    done = subprocess.run(["bash", str(script)], cwd=str(root),
                          capture_output=True, text=True, env=environment)
    # `-m pytest`, PAS « pytest » : le chauffage de l'environnement porte
    # `--with pytest` sans être une invocation de suite, et le compter
    # ferait mesurer une préparation pour une exécution.
    brut = journal.read_text(encoding="utf-8").splitlines() \
        if journal.exists() else []
    invocations = [ln for ln in brut
                   if "-m pytest" in ln and not ln.startswith("FIN ")]
    _BRUT[:] = brut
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


def test_the_normal_scope_runs_one_invocation_and_never_the_historical(
        tmp_path):
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="normal")
    assert done.returncode == 0, done.stderr
    assert len(invocations) == 1, invocations
    assert "not historical" in invocations[0]


def test_the_full_scope_runs_both_suites_simultaneously(tmp_path):
    """LE NOM A CHANGÉ AVEC LA PRÉMISSE. Les deux suites sont lancées en
    même temps, dans deux processus : leur ORDRE d'apparition au journal
    n'est plus une propriété, et l'exiger mesurerait l'ordonnanceur.

    Ce qui reste, et qui est le fond : exactement deux invocations, l'une
    portant `not historical`, l'autre `-m historical`, jamais les deux.
    """
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="full")
    assert done.returncode == 0, (done.stdout, done.stderr)
    assert len(invocations) == 2, invocations
    normales = [i for i in invocations if "not historical" in i]
    historiques = [i for i in invocations
                   if "-m historical" in i and "not historical" not in i]
    assert len(normales) == 1 and len(historiques) == 1, invocations
    # LA CONCURRENCE EST MESURÉE, PAS LUE. Compter les `&` dans le texte
    # du workflow prouverait qu'on a écrit un `&`, jamais que les deux
    # suites se sont recouvertes : la doublure marque son début et sa fin,
    # et le second DÉBUT doit tomber avant la première FIN.
    debuts = [i for i, ln in enumerate(_BRUT)
              if "-m pytest" in ln and not ln.startswith("FIN ")]
    fins = [i for i, ln in enumerate(_BRUT) if ln.startswith("FIN ")
            and "-m pytest" in ln]
    assert len(debuts) == 2 and len(fins) == 2, _BRUT
    assert debuts[1] < fins[0], (
        "les deux suites se sont succédé au lieu de se recouvrir", _BRUT)


def test_a_changed_observed_set_fails_the_job(tmp_path):
    """LA PROPRIÉTÉ QUE LA SIMULTANÉITÉ REND NÉCESSAIRE. Si un processus
    écrit dans ce que la carte observe pendant que l'autre le lit, la carte
    cesse de décrire l'arbre — et la décision de périmètre du run SUIVANT
    serait prise sur une carte fausse, sans que rien ne le dise."""
    done, _inv, _root = _run_step(SUITE, tmp_path, scope="full",
                                  empreintes=("avant", "apres"))
    assert done.returncode != 0, (done.stdout, done.stderr)
    assert "ensemble observé" in done.stdout + done.stderr


def test_an_unreadable_observed_set_fails_the_job(tmp_path):
    """Une empreinte qu'on n'a pas su calculer n'est pas « rien n'a
    bougé » : deux ignorances égales se compareraient égales."""
    done, _inv, _root = _run_step(SUITE, tmp_path, scope="full",
                                  empreinte_rc=2)
    assert done.returncode != 0, (done.stdout, done.stderr)


def test_the_short_path_pays_no_fingerprint_and_no_second_process(tmp_path):
    """Le chemin court ne change pas : une seule suite, rien à surveiller."""
    done, invocations, _root = _run_step(SUITE, tmp_path, scope="normal")
    assert done.returncode == 0, (done.stdout, done.stderr)
    assert len(invocations) == 1, invocations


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
