"""LE RUNNER DE PREMIER CONTACT — quatre verbes, et rien de réimplémenté.

Mandat Vincent 2026-09-09 ; brief
`docs/tranches/2026-09-09-runner-premier-contact.md`. Plan externe
`docs/machine/PLAN-EXECUTION-EXTERNE.md`.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
**La sonde est-elle exécutable ?** Le plan nomme l'étape 4 et dit lui-même
qu'elle n'existe pas. Toute la chaîne L1 → L2 → B → C est prouvée hors
ligne, et rien ne sait la lancer.

CE QUE CES TESTS TIENNENT
--------------------------
Les cinq défauts qui ont fait REJETER le `probe_run.py` précédent (contrat
du pilote, F1/F2/F3/F7/F8) : mise à plat réimplémentée, scénarios
injectables, `dry_run` rendant `RUN`, sonde injectée portant la preuve
d'identité du code. Le runner COMPOSE ; il ne calcule pas.

AUCUN RÉSEAU, AUCUNE CLÉ
-------------------------
Les clés de ces tests sont factices et en clair. Aucun appel Hyperliquid,
aucun testnet : la doublure est l'oracle de ce qui serait parti.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_probe_pilot as PP                                     # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import probe_pilot as PL      # noqa: E402
from openinterests.research.machine import probe_run as PRUN      # noqa: E402
from openinterests.research.machine import transcript as T        # noqa: E402

#: Une clé factice, en clair, qui n'ouvre rien. Elle sert à prouver qu'elle
#: NE SORT PAS — c'est la seule raison de sa présence.
FAUSSE_CLE = "0x" + "ab" * 32
FAUX_COMPTE = "0x" + "cd" * 20


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD."""
    monkeypatch.setattr(R, "_TREE",
                        PP._plant(tmp_path_factory.mktemp("arbre")))


# ============================================================================
# LES QUATRE VERBES, ET CE QU'ILS NE SONT PAS
# ============================================================================

def test_the_runner_exposes_exactly_four_verbs():
    """Quatre, nommés. Un cinquième serait une étape que le plan externe
    n'autorise pas."""
    assert PRUN.VERBS == ("identity", "dry-run", "run", "recover")


def test_the_runner_never_exposes_a_replay(capsys):
    """§6.5 ouvre un successeur sur DÉCISION D'OPÉRATEUR. Un verbe `replay`
    ferait d'une reprise de campagne une commande, donc un réflexe."""
    assert "replay" not in PRUN.VERBS

    PRUN.main(["--help-verbs"])

    assert "replay" not in capsys.readouterr().out


def test_an_unknown_verb_refuses_and_names_the_usage(capsys):
    """Branche 1 — sortie non nulle, ET l'usage NOMMÉ.

    Sans le garde, l'appel lèverait une `KeyError` que le filtre général
    attraperait : le code de sortie serait le même, et l'opérateur
    lirait « KeyError: 'danse' » au lieu des verbes disponibles. Un refus
    qui ne dit pas quoi faire coûte un aller-retour.
    """
    code = PRUN.main(["danse"])

    assert code != 0
    tout = "".join(capsys.readouterr())
    assert "danse" in tout
    for verbe in PRUN.VERBS:
        assert verbe in tout, f"le refus ne nomme pas le verbe {verbe}"
    assert "KeyError" not in tout, \
        "le refus laisse fuir une exception au lieu de nommer l'usage"


# ============================================================================
# `identity` — LOCAL, ET AUCUN RÉSEAU
#
# Les propriétés d'ÉPINGLES vivent dans `tests/test_identity_check.py`,
# avec la fonction qu'elles jugent : ce sont des propriétés de
# `check_dependencies`, pas du runner qui la consomme.
# ============================================================================

def test_identity_builds_no_transport(monkeypatch, capsys):
    """« Contrôle LOCAL de l'identité, sans appel réseau. » Une dérivation
    est un calcul local ; ce qui serait du réseau, c'est un transport. Si
    le verbe en construisait un, ce test lèverait."""
    def jamais(*a, **k):
        raise AssertionError("un transport a été construit par `identity`")

    monkeypatch.setattr(PRUN, "Wiring", jamais)
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE)

    PRUN.main(["identity"])

    assert capsys.readouterr().out, "le verbe ne rend aucun rapport"


# ============================================================================
# AUCUN SECRET NE SORT — sur aucune voie
# ============================================================================

def test_no_secret_reaches_any_output_or_exception(monkeypatch, capsys):
    """Une trace qui imprime une clé la publie dans un journal de CI, et un
    secret publié ne se dé-publie pas. Toutes les voies sont vérifiées :
    sortie standard, sortie d'erreur, et le texte de toute exception."""
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE)

    # ON FORCE LA CLÉ DANS LA VOIE DE SORTIE. Sans cela le test serait
    # vacuous : il constaterait qu'une clé jamais écrite n'apparaît pas.
    # Ici une exception PORTE la valeur, comme une bibliothèque tierce le
    # fait volontiers dans son message.
    def fuit(*a, **k):
        raise RuntimeError(f"échec sur la clé {FAUSSE_CLE}")

    monkeypatch.setattr(PRUN.identity_check, "check", fuit)

    code = PRUN.main(["identity"])

    assert code != 0
    tout = "".join(capsys.readouterr())
    assert FAUSSE_CLE not in tout, "la clé est sortie en clair"
    assert FAUSSE_CLE[2:] not in tout, "un fragment de clé est sorti"
    assert "masqué" in tout, "la valeur n'a pas été masquée"


def test_no_argument_can_inject_the_probe(tmp_path):
    """F8 — un paramètre qui fournit ce que le rapport publie comme preuve
    d'identité du code n'est pas un seam de test, c'est une porte : il
    suffirait de passer un `commit` de forme correcte pour publier une
    mesure rattachée à un code qui n'a jamais tourné.

    Le runner CONSTRUIT sa sonde. Aucun argument ne peut en fournir une, et
    la source le dit : `probe.Probe(` n'apparaît qu'à un seul endroit, sans
    alternative.
    """
    source = Path(PRUN.__file__).read_text(encoding="utf-8")

    assert source.count("probe.Probe(") == 1
    for interdit in ("--probe", "--injected-probe", "--commit",
                     "--code-sha256"):
        assert interdit not in source, \
            f"{interdit} injecterait la preuve d'identité du code"


# ============================================================================
# `dry-run` — ZÉRO TRANSPORT (F7)
# ============================================================================

def _campagne(tmp_path, **kw):
    """Le montage du pilote, réutilisé tel quel : autorisation sur disque,
    doublure stricte, journal désarmé par un opérateur."""
    return PP._campagne(tmp_path, **kw)


def test_dry_run_builds_no_transport_at_all(tmp_path, monkeypatch):
    """F7 ET LE DÉFAUT 2 GÉNÉRALISÉ. Un mode sec qui ouvrirait le transport
    « juste pour voir » aurait déjà pu envoyer quelque chose. La doublure
    est l'oracle : aucun corps, aucun ordre, aucune annulation."""
    piece = _campagne(tmp_path)
    double = piece["double"]
    avant = (len(double.bodies), len(double.orders), len(double.cancels))

    code = PRUN.main(["dry-run", "--network", piece["probe"].network,
                      "--candidate", PP.CAND, "--account", piece["probe"].account,
                      "--run", piece["probe"].run,
                      "--authorization", str(piece["authorization"]),
                      "--journal", str(piece["journal"]),
                      "--attempt-root", str(piece["attempts"])])

    assert (len(double.bodies), len(double.orders),
            len(double.cancels)) == avant
    assert code is not None


def test_dry_run_never_returns_a_campaign_verdict(tmp_path, capsys):
    """F7 — un mode sec ne porte JAMAIS le verdict d'une campagne complète."""
    piece = _campagne(tmp_path)

    PRUN.main(["dry-run", "--network", piece["probe"].network,
               "--candidate", PP.CAND, "--account", piece["probe"].account,
               "--run", piece["probe"].run,
               "--authorization", str(piece["authorization"]),
               "--journal", str(piece["journal"]),
               "--attempt-root", str(piece["attempts"])])

    assert "RUN" not in capsys.readouterr().out.split("outcome=")[-1][:12]


# ============================================================================
# LA COUVERTURE DE `MODULES`
# ============================================================================

def test_modules_and_the_mutation_tree_stay_consistent():
    """`MODULES` ET L'ARBRE DE CAMPAGNE SONT COUPLÉS — et ce couplage est
    la raison pour laquelle le runner n'est pas encore empreint (dette D7).

    `modules_digest()` lit sur disque CHAQUE fichier nommé par `MODULES`.
    La campagne de mutations, elle, ne tourne pas dans le dépôt : elle
    construit un arbre ISOLÉ qui ne porte que les fichiers de `CARRIED`.
    Nommer dans l'une ce que l'autre ne copie pas fait lever
    `FileNotFoundError` et met les 75 tests du pilote par terre — mesuré le
    2026-09-09, et la campagne refuse alors de mesurer quoi que ce soit.

    Ce test tient le couplage dans le sens qui compte : **toute entrée de
    `MODULES` est portée par `CARRIED`**. Il tombera le jour où quelqu'un
    ajoutera `probe_run.py` à la table sans l'ajouter à l'arbre — ce qui
    est exactement l'erreur à empêcher, et exactement ce qu'il faudra faire
    ensemble pour fermer D7.
    """
    campagne = (Path(__file__).resolve().parents[1]
                / "scripts/mutate_execution.py").read_text(encoding="utf-8")
    portes = set(re.findall(r'MODULE\}/([a-z_0-9]+\.py)', campagne))
    orphelins = sorted(set(PL.MODULES) - portes)

    assert not orphelins, (
        f"{orphelins} est nommé par `MODULES` mais absent de `CARRIED` : "
        f"`modules_digest()` lèvera dans l'arbre de campagne et la "
        f"campagne de mutations refusera de mesurer. Les deux se "
        f"modifient ENSEMBLE, jamais l'une sans l'autre")


def test_modules_covers_the_whole_decisional_closure(): 
    """LA PROPRIÉTÉ FINALE — la fermeture décisionnelle moins `MODULES` est
    VIDE.

    Ce que le runner atteint, l'autorisation le nomme. Sans cela, une
    modification de `probe_run.py`, `identity_check.py`, `recovery.py` ou
    `flat_proven.py` resterait **invisible pour l'autorisation** : le
    runner pourrait être autorisé et atteindre le transport avec un code
    dont aucune empreinte n'a bougé aux yeux de la porte. Qu'aucun GO
    externe ne soit rendu n'y change rien — c'est une règle humaine
    future, pas une protection du code.

    La fermeture est CALCULÉE ici, jamais recopiée : une liste écrite à la
    main deviendrait fausse au premier import ajouté, et le jour où elle
    le deviendrait, personne ne le saurait.
    """
    dossier = Path(PL.__file__).resolve().parent

    def importe(nom):
        out = set()
        for noeud in ast.walk(ast.parse((dossier / nom).read_text("utf-8"))):
            if isinstance(noeud, ast.ImportFrom) and noeud.level == 1:
                candidats = ([noeud.module] if noeud.module
                             else [a.name for a in noeud.names])
                out |= {f"{c}.py" for c in candidats
                        if (dossier / f"{c}.py").is_file()}
        return out

    ferme, pile = set(), ["probe_run.py"]
    while pile:
        courant = pile.pop()
        if courant in ferme:
            continue
        ferme.add(courant)
        pile += list(importe(courant))

    # ÉGALITÉ EXACTE, DANS LES DEUX SENS. Une simple inclusion laisserait
    # la table grossir sans raison : nommer un module qu'aucun verbe
    # n'atteint épingle des octets qui ne décident rien, et fait périmer
    # l'autorisation au premier commit qui les touche. `withdrawal_policy`
    # est la seule entrée hors fermeture, et elle est justifiée : elle est
    # GELÉE, épinglée octet pour octet à côté des trois fichiers L1/L2, et
    # la porte de retrait la relit — un contrat de refus qu'on ne nommerait
    # pas pourrait être vidé sans que rien ne bouge.
    attendu = ferme | {"withdrawal_policy.py"}

    assert set(PL.MODULES) == attendu, (
        f"non nommés par `MODULES` : {sorted(attendu - set(PL.MODULES))} — "
        f"leur contenu peut bouger sans que l'autorisation s'en aperçoive ; "
        f"surnuméraires : {sorted(set(PL.MODULES) - attendu)} — la table "
        f"épingle des octets qu'aucun verbe n'atteint")
    assert len(PL.MODULES) == len(set(PL.MODULES)) == 14


# ============================================================================
# `recover` — VOIE D'INCIDENT, ET FAIL-CLOSED AVANT TOUT APPEL
# ============================================================================

def test_recover_refuses_a_divergent_genesis_before_any_call(
        tmp_path, capsys):
    """Branche 4 — la tentative rompue n'est pas celle que l'autorisation
    décrit, ou le code a bougé. Le refus vient AVANT tout appel : la
    doublure ne bouge pas d'un cran."""
    piece = _campagne(tmp_path)
    directory = piece["attempts"] / "tentative-1"
    directory.mkdir(parents=True)
    (directory / "transcript.jsonl").write_text(json.dumps({
        "seq": 0, "kind": "genesis", "origin": "local",
        "run": "un-autre-run", "attempt": "1", "network": "testnet",
        "account": FAUX_COMPTE, "code_sha256": "0" * 40,
        "plan_sha256": "b" * 64, "policy_sha256": "c" * 64,
        "schema": 1, "incarnation": "z" * 32, "t_mono": 0.0, "t_wall": 0.0,
        "journal_len": 0, "journal_sha": "d" * 64, "prev_sha256": "genesis",
    }) + "\n", encoding="utf-8")
    double = piece["double"]
    avant = len(double.bodies)

    code = PRUN.main(["recover", "--directory", str(directory),
                      "--journal", str(piece["journal"]),
                      "--network", piece["probe"].network,
                      "--candidate", PP.CAND,
                      "--account", piece["probe"].account,
                      "--run", piece["probe"].run,
                      "--authorization", str(piece["authorization"])])

    assert code != 0
    assert len(double.bodies) == avant, "un appel est parti sur un genesis " \
        "qui ne correspond pas"
    # LE REFUS EST NOMMÉ, ET IL EST CELUI-LÀ. Sans le garde, la reprise
    # refuserait plus loin pour une autre raison — le code de sortie serait
    # le même et personne ne saurait que la tentative n'était pas la sienne.
    tout = "".join(capsys.readouterr())
    assert "genesis divergent" in tout
    assert "un-autre-run" in tout, "le refus ne dit pas ce qui diverge"


def _genesis_conforme(directory, sonde):
    """Un répertoire de tentative dont le `genesis` décrit BIEN cette sonde,
    et dont un `call` reste sans réponse — donc rompu au sens de §6.1."""
    directory.mkdir(parents=True, exist_ok=True)
    genesis = {"seq": 0, "kind": "genesis", "origin": "local", "schema": 1,
               "code_sha256": sonde.commit, "plan_sha256": sonde.plan_sha256,
               "policy_sha256": "c" * 64, "network": sonde.network,
               "account": sonde.account, "run": sonde.run, "attempt": "1",
               "incarnation": "z" * 32, "t_mono": 0.0, "t_wall": 0.0,
               "journal_len": 0, "journal_sha": "d" * 64,
               "prev_sha256": "genesis"}
    appel = {"seq": 1, "kind": "call", "origin": "local", "verb": "openOrders",
             "arguments": {}, "incarnation": "z" * 32, "t_mono": 0.0,
             "t_wall": 0.0, "journal_len": 0, "journal_sha": "d" * 64,
             "prev_sha256": T.digest_of(genesis)}
    (directory / "transcript.jsonl").write_text(
        json.dumps(genesis) + "\n" + json.dumps(appel) + "\n",
        encoding="utf-8")


def test_recover_quarantines_a_torn_journal_tail_and_publishes_it(
        tmp_path, capsys):
    """Branche 5 — une queue illisible est le cas NORMAL d'un arrêt brutal.
    Elle est isolée par `quarantine_torn_tail`, gelée, et **ce qui a été
    isolé est publié** : elle décrit un ordre peut-être parti, et la taire
    ferait croire le coin libre.

    Sans elle, `Journal.read` LÈVE et la reprise refuserait pour « ancrage
    impossible » — la voie d'incident serait fermée par la panne même
    qu'elle existe pour encaisser.
    """
    piece = _campagne(tmp_path)
    directory = piece["attempts"] / "tentative-1"
    _genesis_conforme(directory, piece["probe"])
    with open(piece["journal"], "a", encoding="utf-8") as fh:
        fh.write('{"event": "target", "cloid": "0xdead')      # coupé net

    PRUN.main(["recover", "--directory", str(directory),
               "--journal", str(piece["journal"]),
               "--network", piece["probe"].network,
               "--candidate", PP.CAND,
               "--account", piece["probe"].account,
               "--run", piece["probe"].run,
               "--authorization", str(piece["authorization"])])

    sortie = capsys.readouterr()
    tout = (sortie.out + sortie.err).lower()
    assert "isol" in tout, "la fin isolée n'est pas publiée"


def test_recover_uses_a_spent_probe_budget(tmp_path):
    """`probes_left=0` : la voie d'incident ne sonde pas encore, elle
    CONSTATE. Un verdict non probant y vaut `BLOCK_TERMINAL`, pas `ARMED` —
    sinon l'incident se refermerait en silence sur un « on verra »."""
    assert PRUN.PROBES_LEFT == 0
