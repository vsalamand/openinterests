"""LE RUNNER DE PREMIER CONTACT — quatre verbes, jugés par leur RÉSULTAT.

Mandat Vincent 2026-09-09 ; brief
`docs/history/tranches/2026-09-09-runner-premier-contact.md`. Plan externe
`docs/history/machine/PLAN-EXECUTION-EXTERNE.md`.

CE QUE LA VERSION PRÉCÉDENTE A COÛTÉ
--------------------------------------
Cinq BLOCKER reproduits sur `bd3cb588` : `withdraw_amount` contre
`withdrawal_amount`, `outcome` contre `verdict`, `outcome` contre `local`,
`--run` inerte, et l'adaptateur de retrait construit puis jamais transmis —
donc `NOT_RUN` systématique. **Aucun test n'exerçait le verbe `run`**, et
les tests `dry-run` étaient VACANTS : ils passaient sur une valeur non
nulle ou une sortie vide sans jamais prouver le verdict attendu.

La leçon tient en une phrase : une campagne de mutations ne dit rien d'un
chemin que personne n'appelle. Ces tests appellent donc `main()` — jamais
seulement les helpers — et affirment le CODE DE SORTIE et les FICHIERS,
jamais la présence d'un appel.

AUCUN RÉSEAU, AUCUNE CLÉ
-------------------------
Les clés sont factices et en clair ; elles servent à prouver qu'elles ne
sortent pas. La doublure est injectée en remplaçant `PL.Wiring`, jamais par
un argument public du runner — un paramètre qui fournirait le câblage
serait la porte que F8 a fait rejeter.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_probe_pilot as PP                                     # noqa: E402
from exchange_double import ExchangeDouble                        # noqa: E402
from openinterests.research.machine import identity_check as IC   # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import probe_pilot as PL      # noqa: E402
from openinterests.research.machine import probe_run as PRUN      # noqa: E402
from openinterests.research.machine import recovery as REC        # noqa: E402
from openinterests.research.machine import transcript as T        # noqa: E402
from openinterests.research.machine.wiring import Wiring          # noqa: E402

#: Une clé factice, en clair, qui n'ouvre rien. Elle sert à prouver qu'elle
#: NE SORT PAS — c'est la seule raison de sa présence.
FAUSSE_CLE = "0x" + "ab" * 32
FAUX_COMPTE = "0x" + "cd" * 20


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD."""
    monkeypatch.setattr(R, "_TREE",
                        PP._plant(tmp_path_factory.mktemp("arbre")))


def _montage(tmp_path, candidat=None, **kw):
    """Autorisation sur disque, journal désarmé par un opérateur, doublure.

    Le montage du pilote, réutilisé tel quel — mais SANS construire de
    pilote : c'est `main()` qui le construira, comme en production.
    """
    sonde = PP._probe(**({} if candidat is None else {"candidate": candidat}))
    journal = tmp_path / "journal.jsonl"
    PP.OPERATEUR.unblock(journal_path=journal, candidate=sonde.label,
                         run=sonde.run, why="autorisation opérateur d'essai")
    document = PP._autorisation(sonde)
    document.update(kw.pop("autorisation", {}))
    chemin = tmp_path / "autorisation.json"
    chemin.write_text(json.dumps(document), encoding="utf-8")
    # LA SCÈNE DE COMPTE EST DÉCLARÉE, comme partout ailleurs : la
    # doublure échoue si une scène qui traverse `run` l'omet, et le
    # rattachement de l'agent se dit sur LE compte de cette sonde — pas sur
    # celui d'une autre suite.
    double = ExchangeDouble(**PP._scene(
        script=PP._trace(sonde, None),
        agent_role={"role": "agent", "data": {"user": sonde.account}}))
    return {"probe": sonde, "journal": journal, "authorization": chemin,
            "double": double, "attempts": tmp_path / "tentatives"}


def _cable(monkeypatch, double):
    """LA DOUBLURE ENTRE PAR LE CÂBLAGE, jamais par un argument du runner.

    Un paramètre public qui fournirait le transport serait exactement la
    porte que F8 a fait rejeter : il suffirait de l'invoquer pour publier
    une mesure rattachée à un câblage que personne n'a autorisé.
    """
    vrai, appels = Wiring, []

    def cable(**kw):
        appels.append(kw)
        return vrai(**{**kw, "signer": double, "http": double})

    monkeypatch.setattr(PL, "Wiring", cable)
    return appels


def _args(piece, verbe, *extra):
    return [verbe, "--network", piece["probe"].network,
            "--candidate", piece["probe"].candidate,
            "--account", piece["probe"].account,
            "--run", piece["probe"].run,
            "--authorization", str(piece["authorization"]),
            "--journal", str(piece["journal"]),
            "--attempt-root", str(piece["attempts"]), *extra]


# ============================================================================
# D-1 · `identity` lit `local`, jamais `outcome`
# ============================================================================

def test_identity_returns_zero_only_on_local_pass(monkeypatch, capsys):
    """D-1. `identity_check.check` rend `{"local": …}` ; lire `outcome`
    rendait `None`, donc `identity` échouait TOUJOURS, y compris sur une
    identité parfaitement valide. Le contrôle existait et ne disait rien.
    """
    monkeypatch.setattr(IC, "check", lambda **k: {
        "local": IC.LOCAL_PASS, "testnet": IC.TESTNET_NOT_RUN, "why": []})
    monkeypatch.setattr(IC, "report_lines", lambda r: ["identité: PASS"])

    assert PRUN.main(["identity"]) == 0
    assert "PASS" in capsys.readouterr().out


@pytest.mark.parametrize("verdict", [IC.LOCAL_NOT_RUN, IC.LOCAL_BLOCK])
def test_identity_returns_one_on_not_run_or_block(monkeypatch, verdict):
    """Les deux refus locaux rendent 1. `NOT_RUN` n'est pas `PASS` : « je
    n'ai pas pu regarder » n'est pas « tout va bien »."""
    monkeypatch.setattr(IC, "check", lambda **k: {
        "local": verdict, "testnet": IC.TESTNET_NOT_RUN, "why": ["essai"]})
    monkeypatch.setattr(IC, "report_lines", lambda r: ["identité"])

    assert PRUN.main(["identity"]) == 1


def test_testnet_not_run_never_turns_a_local_pass_into_a_failure(
        monkeypatch, capsys):
    """`TESTNET_AUTHORIZATION_NOT_RUN` est une INFORMATION : le contrôle
    testnet n'a pas été exécuté, ce qui est normal hors ligne. Le
    transformer en échec rendrait le verbe inutilisable là où il sert."""
    monkeypatch.setattr(IC, "check", lambda **k: {
        "local": IC.LOCAL_PASS, "testnet": IC.TESTNET_NOT_RUN, "why": []})
    monkeypatch.setattr(IC, "report_lines",
                        lambda r: ["local: PASS", "testnet: NOT_RUN"])

    assert PRUN.main(["identity"]) == 0
    assert "NOT_RUN" in capsys.readouterr().out


def test_an_exception_during_identity_returns_one(monkeypatch):
    """Toute exception rend 1. Un contrôle qui explose n'a pas conclu."""
    def leve(**k):
        raise RuntimeError("bibliothèque absente")

    monkeypatch.setattr(IC, "check", leve)
    assert PRUN.main(["identity"]) == 1


def test_identity_does_not_call_check_dependencies_separately(monkeypatch):
    """`identity_check.check` intègre déjà le contrôle des épingles. Un
    second appel ferait deux surfaces pour le même fait, et le jour où
    elles divergent on ne saurait plus laquelle refuse."""
    def jamais(*a, **k):
        raise AssertionError("check_dependencies appelé séparément")

    monkeypatch.setattr(IC, "check_dependencies", jamais)
    monkeypatch.setattr(IC, "check", lambda **k: {
        "local": IC.LOCAL_PASS, "testnet": IC.TESTNET_NOT_RUN, "why": []})
    monkeypatch.setattr(IC, "report_lines", lambda r: ["ok"])

    assert PRUN.main(["identity"]) == 0


def test_a_passing_identity_builds_nothing_and_refuses_nothing(
        monkeypatch, capsys):
    """Contrôle LOCAL : sur un PASS, code 0, aucun refus, AUCUN câblage.

    L'oracle n'est pas une exception — `main()` l'avalerait et rendrait 1,
    ce qui ressemblerait à un succès du test alors que le câblage aurait
    bien été construit. On COMPTE les constructions.
    """
    appels = _cable(monkeypatch, ExchangeDouble(**PP._scene()))
    monkeypatch.setattr(IC, "check", lambda **k: {
        "local": IC.LOCAL_PASS, "testnet": IC.TESTNET_NOT_RUN, "why": []})
    monkeypatch.setattr(IC, "report_lines", lambda r: ["identité: PASS"])
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE)

    code = PRUN.main(["identity"])

    sortie = capsys.readouterr()
    assert code == 0
    assert appels == [], "`identity` a construit un câblage"
    assert "REFUS" not in (sortie.out + sortie.err)
    assert "PASS" in sortie.out


# ============================================================================
# D-2 · `--run` est exigé, et il atteint la sonde
# ============================================================================

def test_run_argument_is_required_and_reaches_the_probe(tmp_path,
                                                        monkeypatch):
    """D-2. `--run` était ignoré : la sonde tirait son `run` d'ailleurs, et
    l'autorisation ne pouvait JAMAIS correspondre à l'exécution. Aucune
    valeur par défaut — un run supposé est un run que personne n'a nommé."""
    piece = _montage(tmp_path)
    _cable(monkeypatch, piece["double"])

    sans = [a for a in _args(piece, "dry-run") if a != "--run"
            and a != piece["probe"].run]
    assert PRUN.main(sans) == 1

    assert PRUN.main(_args(piece, "dry-run")) == 0


def test_a_divergent_run_refuses_before_any_transport(tmp_path, monkeypatch):
    """Un `--run` qui n'est pas celui de l'autorisation refuse AVANT tout
    câblage. Le test ne dépend d'aucune horloge : la divergence est une
    valeur, pas un instant."""
    piece = _montage(tmp_path)
    appels = _cable(monkeypatch, piece["double"])

    argv = _args(piece, "dry-run")
    argv[argv.index("--run") + 1] = "un-autre-run"

    assert PRUN.main(argv) == 1
    assert appels == [], "un câblage a été construit malgré le refus"


# ============================================================================
# D-3 · `dry-run` juge le VERDICT, pas une valeur non nulle
# ============================================================================

def test_dry_run_returns_zero_only_when_authorized(tmp_path, monkeypatch,
                                                   capsys):
    """D-3. L'ancien test passait sur `code is not None` — vrai pour tout.
    Ici : `verdict == NOT_RUN` ET `authorized is True`, et rien d'autre ne
    rend 0. Le runner ne décide jamais sur le TEXTE de `why`."""
    piece = _montage(tmp_path)
    _cable(monkeypatch, piece["double"])

    assert PRUN.main(_args(piece, "dry-run")) == 0

    sortie = capsys.readouterr().out
    assert "verdict=NOT_RUN" in sortie
    assert "authorized=True" in sortie


def test_dry_run_returns_one_when_the_authorization_diverges(
        tmp_path, monkeypatch, capsys):
    """Une autorisation qui ne nomme pas ce compte : `authorized=false`,
    code 1. C'est le même verdict `NOT_RUN` — seul `authorized` sépare un
    essai sec autorisé d'un refus, et c'est pourquoi il existe."""
    piece = _montage(tmp_path, autorisation={"account": FAUX_COMPTE})
    _cable(monkeypatch, piece["double"])

    assert PRUN.main(_args(piece, "dry-run")) == 1
    assert "authorized=False" in capsys.readouterr().out


def test_dry_run_builds_no_wiring_at_all(tmp_path, monkeypatch):
    """F7 — un essai sec qui ouvrirait le câblage « juste pour voir »
    aurait déjà pu envoyer quelque chose. `PL.Wiring` LÈVE s'il est appelé."""
    piece = _montage(tmp_path)

    def jamais(**k):
        raise AssertionError("un câblage a été construit en essai à blanc")

    monkeypatch.setattr(PL, "Wiring", jamais)

    assert PRUN.main(_args(piece, "dry-run")) == 0


# ============================================================================
# D-4 · le câblage du `run` — un seul, public, et le retrait le traverse
# ============================================================================

def _run_reel(tmp_path, monkeypatch, *, montant="12.5"):
    piece = _montage(tmp_path)
    appels = _cable(monkeypatch, piece["double"])
    extra = ["--withdraw-amount", montant] if montant else []
    code = PRUN.main(_args(piece, "run", *extra))
    return piece, appels, code


def test_a_real_run_reaches_RUN_through_a_single_wiring(tmp_path,
                                                        monkeypatch, capsys):
    """D-4 ET D-5, de bout en bout par `main()`.

    L'ancien runner passait `withdraw_amount` à un câblage qui attend
    `withdrawal_amount` (TypeError), lisait `outcome` là où le pilote rend
    `verdict` (KeyError), et n'a jamais transmis l'adaptateur de retrait —
    donc `NOT_RUN` systématique. Rien de tout cela n'était exercé.

    Ici la campagne tourne réellement sur la doublure : quatre scénarios,
    un seul câblage construit APRÈS l'autorisation, le retrait tenté
    exactement une fois, et le code 0 seulement sur `RUN`.
    """
    piece, appels, code = _run_reel(tmp_path, monkeypatch)
    sortie = capsys.readouterr().out

    assert code == 0, sortie
    assert "verdict=RUN" in sortie
    assert len(appels) == 1, f"{len(appels)} câblages construits, attendu 1"
    assert appels[0].get("withdrawal_amount") == 12.5, \
        "le montant n'a pas traversé le câblage"
    assert len(piece["double"].withdrawals) == 1, \
        f"retrait tenté {len(piece['double'].withdrawals)} fois, attendu 1"


def test_every_scenario_is_walked_and_read_back(tmp_path, monkeypatch):
    """Les quatre scénarios du plan sont parcourus ET relus du disque : une
    ligne `plan` déclare une intention, elle n'atteste pas un passage."""
    piece, _appels, code = _run_reel(tmp_path, monkeypatch)
    assert code == 0

    tentative = next(p for p in piece["attempts"].iterdir() if p.is_dir())
    relu = PL.read_attempt(tentative)
    assert len(relu["scenarios"]) == len(R.SCENARIOS), relu["scenarios"]
    assert relu["chain"], "la chaîne du transcript ne se relit pas"


def test_without_the_amount_the_run_refuses_and_the_double_is_untouched(
        tmp_path, monkeypatch):
    """Le montant n'a AUCUN défaut : l'inventer en ferait un fait du dépôt.
    Sans lui, refus — et la doublure ne bouge pas d'un cran."""
    piece, appels, code = _run_reel(tmp_path, monkeypatch, montant=None)

    assert code == 1
    assert appels == [], "un câblage a été construit sans montant"
    assert piece["double"].orders == [] and piece["double"].withdrawals == []


def test_the_pilot_seams_are_still_none_when_run_starts(tmp_path,
                                                        monkeypatch):
    """LE PILOTE RÉELLEMENT CONSTRUIT, inspecté à l'instant où `run()` part.

    L'ancien runner faisait `pilote._http = pilote._signer = transport`, ce
    qui contourne l'ordre de construction — celui-là même qui interdit un
    transport avant l'autorisation. On capture l'instance et on lit ses
    seams : aucune inspection de source, aucune expression régulière.
    """
    piece = _montage(tmp_path)
    _cable(monkeypatch, piece["double"])
    vus = []
    vrai = PRUN.Pilot

    class Espion(vrai):
        def run(self):
            vus.append((self._signer, self._http))
            return super().run()

    monkeypatch.setattr(PRUN, "Pilot", Espion)

    assert PRUN.main(_args(piece, "run", "--withdraw-amount", "12.5")) == 0

    assert vus, "le pilote n'a pas été construit par le runner"
    for signataire, lecteur in vus:
        assert signataire is None and lecteur is None, \
            "un seam du pilote a été renseigné avant `run()`"


def test_exactly_one_wiring_per_verb_and_after_the_authorization(
        tmp_path, monkeypatch):
    """COMBIEN DE CÂBLAGES, ET QUAND — mesuré, pas lu dans la source.

    `run` en construit UN, et seulement après une autorisation conforme :
    une autorisation divergente n'en construit aucun. La voie d'incident en
    construit un aussi — c'est son transport de lecture — et un seul.
    """
    piece = _montage(tmp_path)
    appels = _cable(monkeypatch, piece["double"])

    divergent = _args(piece, "run", "--withdraw-amount", "12.5")
    divergent[divergent.index("--run") + 1] = "un-autre-run"
    assert PRUN.main(divergent) == 1
    assert appels == [], "un câblage a été construit avant l'autorisation"

    assert PRUN.main(_args(piece, "run", "--withdraw-amount", "12.5")) == 0
    assert len(appels) == 1, f"{len(appels)} câblages pour une campagne"

    appels.clear()
    directory = _tentative_fabriquee(piece, run=piece["probe"].run)
    PRUN.main(_recover_argv(piece, directory))
    assert len(appels) == 1, f"{len(appels)} câblages pour une reprise"


@pytest.mark.parametrize("montant", ["0", "-1", "nan", "inf"])
def test_an_unusable_amount_refuses_before_anything_happens(
        tmp_path, monkeypatch, montant):
    """UN RETRAIT EST UN MOUVEMENT D'ARGENT : zéro, négatif, `nan` et `inf`
    ne dimensionnent rien.

    La règle n'est pas réécrite ici — `read_quantity`, gelée, est la seule
    politique de quantité du dépôt. Ce qui est vérifié est l'EFFET : code
    1, aucun câblage, aucune tentative sur le disque, doublure intacte.
    """
    piece = _montage(tmp_path)
    appels = _cable(monkeypatch, piece["double"])

    code = PRUN.main(_args(piece, "run", "--withdraw-amount", montant))

    assert code == 1
    assert appels == [], "un câblage a été construit sur un montant refusé"
    assert not piece["attempts"].exists(), "une tentative a été ouverte"
    assert piece["double"].orders == [] and piece["double"].withdrawals == []


# ============================================================================
# H-6 · la publication — quatre fichiers, et le journal ancré
# ============================================================================

def test_a_finished_run_publishes_the_four_files(tmp_path, monkeypatch):
    """H-6. Un run terminé qui ne publie rien laisse une mesure que
    personne ne peut relire : le rapport vivrait dans la sortie d'un
    terminal, et disparaîtrait avec lui."""
    piece, _appels, code = _run_reel(tmp_path, monkeypatch)
    assert code == 0

    tentative = next(p for p in piece["attempts"].iterdir() if p.is_dir())
    for nom in ("transcript.jsonl", "report.json", "verdict.json",
                "journal.jsonl"):
        assert (tentative / nom).is_file(), f"{nom} n'a pas été publié"

    rapport = json.loads((tentative / "report.json").read_text("utf-8"))
    verdict = json.loads((tentative / "verdict.json").read_text("utf-8"))
    assert rapport["verdict"] == "RUN"
    assert verdict["verdict"] == rapport["verdict"]
    assert len(rapport["scenarios"]) == len(R.SCENARIOS)


def test_the_journal_copy_matches_the_anchor_the_transcript_published(
        tmp_path, monkeypatch):
    """LA COPIE EST CELLE QUE LE TRANSCRIPT A ANCRÉE, pas le journal tel
    qu'il est maintenant. Sur `journal_len` octets, son empreinte doit être
    exactement le dernier `journal_sha` publié — sinon la preuve porte sur
    un fichier que la campagne n'a jamais vu."""
    piece, _appels, code = _run_reel(tmp_path, monkeypatch)
    assert code == 0

    tentative = next(p for p in piece["attempts"].iterdir() if p.is_dir())
    lignes = T.read(tentative / "transcript.jsonl")["lines"]
    ancre = lignes[-1]
    copie = (tentative / "journal.jsonl").read_bytes()

    assert len(copie) >= ancre["journal_len"]
    prefixe = copie[:ancre["journal_len"]]
    assert hashlib.sha256(prefixe).hexdigest() == ancre["journal_sha"], \
        "la copie du journal ne correspond pas à l'ancrage publié"


def test_no_secret_reaches_any_published_file(tmp_path, monkeypatch, capsys):
    """Aucun secret sur aucune voie : sortie, erreur, rapport, verdict,
    transcript, copie du journal. Un secret publié ne se dé-publie pas."""
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE)
    piece, _appels, code = _run_reel(tmp_path, monkeypatch)
    assert code == 0

    tentative = next(p for p in piece["attempts"].iterdir() if p.is_dir())
    tout = "".join(capsys.readouterr())
    for nom in ("transcript.jsonl", "report.json", "verdict.json",
                "journal.jsonl"):
        tout += (tentative / nom).read_text(encoding="utf-8")

    assert FAUSSE_CLE not in tout
    assert FAUSSE_CLE[2:] not in tout


# ==========================================================================
# LES CINQ VERBES, ET CE QU'ILS NE SONT PAS
# ==========================================================================

def test_the_runner_exposes_exactly_five_verbs():
    """Cinq, nommés — le cinquième est le redémarrage PROVOQUÉ (addendum
    1.8 §3). Un sixième serait une étape que le plan externe n'autorise
    pas."""
    assert PRUN.VERBS == ("identity", "dry-run", "run", "recover", "restart")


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


# ==========================================================================
# LA TABLE DES MODULES, ET SON COUPLAGE
# ==========================================================================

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
# `recover` — voie d'incident, doublure réellement reliée
# ============================================================================

def _tentative_fabriquee(piece, *, run):
    """Un répertoire de tentative dont le `genesis` décrit — ou non — cette
    campagne, et dont un `call` reste sans réponse : rompu au sens de §6.1."""
    directory = piece["attempts"] / "tentative-1"
    directory.mkdir(parents=True, exist_ok=True)
    genesis = {"seq": 0, "kind": "genesis", "origin": "local", "schema": 1,
               "code_sha256": piece["probe"].commit,
               "plan_sha256": piece["probe"].plan_sha256,
               "policy_sha256": "c" * 64, "network": piece["probe"].network,
               "account": piece["probe"].account, "run": run,
               "attempt": "1", "incarnation": "z" * 32, "t_mono": 0.0,
               "t_wall": 0.0, "journal_len": 0, "journal_sha": "d" * 64,
               "prev_sha256": "genesis"}
    appel = {"seq": 1, "kind": "call", "origin": "local",
             "verb": "openOrders", "arguments": {}, "incarnation": "z" * 32,
             "t_mono": 0.0, "t_wall": 0.0, "journal_len": 0,
             "journal_sha": "d" * 64, "prev_sha256": T.digest_of(genesis)}
    (directory / "transcript.jsonl").write_text(
        json.dumps(genesis) + "\n" + json.dumps(appel) + "\n",
        encoding="utf-8")
    return directory


def _recover_argv(piece, directory):
    return ["recover", "--directory", str(directory),
            "--journal", str(piece["journal"]),
            "--network", piece["probe"].network,
            "--candidate", piece["probe"].candidate,
            "--account", piece["probe"].account,
            "--run", piece["probe"].run,
            "--authorization", str(piece["authorization"])]


def test_recover_refuses_a_divergent_genesis_before_any_call(
        tmp_path, monkeypatch, capsys):
    """Le `genesis` rompu ne décrit pas CETTE campagne : refus AVANT tout
    appel, et la doublure ne bouge pas d'un cran.

    Le test ne dépend d'aucune horloge : la divergence est une VALEUR — le
    `run` —, pas un instant. Deux exécutions à des secondes différentes
    rendent le même verdict.
    """
    piece = _montage(tmp_path)
    _cable(monkeypatch, piece["double"])
    directory = _tentative_fabriquee(piece, run="un-autre-run")
    avant = len(piece["double"].bodies)

    code = PRUN.main(_recover_argv(piece, directory))

    assert code == 1
    assert len(piece["double"].bodies) == avant, \
        "un appel est parti sur un genesis qui ne correspond pas"
    tout = "".join(capsys.readouterr())
    assert "genesis divergent" in tout and "un-autre-run" in tout


def test_recover_quarantines_a_torn_journal_tail_and_publishes_it(
        tmp_path, monkeypatch, capsys):
    """Une queue illisible est le cas NORMAL d'un arrêt brutal : sans la
    mise en quarantaine, `Journal.read` LÈVE et la voie d'incident serait
    fermée par la panne même qu'elle existe pour encaisser. Ce qui est
    isolé est PUBLIÉ — cette fin décrit un ordre peut-être parti, et la
    taire ferait croire le coin libre."""
    piece = _montage(tmp_path)
    _cable(monkeypatch, piece["double"])
    directory = _tentative_fabriquee(piece, run=piece["probe"].run)
    with open(piece["journal"], "a", encoding="utf-8") as fh:
        fh.write('{"event": "target", "cloid": "0xdead')      # coupé net

    PRUN.main(_recover_argv(piece, directory))

    assert "isol" in "".join(capsys.readouterr()).lower(), \
        "la fin isolée n'est pas publiée"


#: L'ARBRE SOUS LEQUEL LA CAMPAGNE DE C1b EST CONSTRUITE, partagé.
#:
#: `Probe.commit` est FIGÉ à la construction, et la reprise compare ce
#: commit à celui de l'arbre courant : c'est le garde qui empêche de
#: publier une mesure rattachée à un code qui n'a pas tourné. La campagne
#: de C1b étant mise en cache, replanter un arbre neuf à chaque test ferait
#: diverger les deux — le refus serait alors « genesis divergent » et
#: masquerait le verdict que le test vise. Un seul arbre, donc, pour la
#: fixture et pour les tests qui la relisent.
_ARBRE_PARTAGE: list = []


def _repris(tmp_path_factory, tmp_path, monkeypatch, suffixe):
    """Une campagne RÉELLE interrompue puis reprise — le montage de C1b."""
    import test_machine_flat_proven as C1B
    if not _ARBRE_PARTAGE:
        _ARBRE_PARTAGE.append(PP._plant(tmp_path_factory.mktemp("c1b")))
        # LE CACHE A PU ÊTRE REMPLI PAR UN AUTRE MODULE, sous un autre
        # arbre : la sonde y porterait alors un commit que le nôtre ne
        # publie pas, et la reprise refuserait pour « genesis divergent »
        # — un refus juste, mais pas celui que ces tests visent. On le vide
        # une fois pour qu'il se reconstruise sous l'arbre partagé.
        C1B._CONSTRUITES.clear()
    monkeypatch.setattr(R, "_TREE", _ARBRE_PARTAGE[0])
    piece = C1B._fresh(C1B._source(tmp_path_factory, True), tmp_path)
    _cable(monkeypatch, piece["double"])
    return C1B, piece


def _argv_repris(piece, tmp_path):
    return ["recover", "--directory", str(piece["directory"]),
            "--journal", str(piece["journal"]),
            "--network", piece["probe"].network, "--candidate", PP.CAND,
            "--account", piece["probe"].account,
            "--run", piece["probe"].run,
            "--authorization", str(tmp_path / "absente.json")]


def test_recover_returns_zero_only_on_flat_proven(tmp_path_factory, tmp_path,
                                                  monkeypatch, capsys):
    """LE CHEMIN NOMINAL DE LA VOIE D'INCIDENT, par `main()`.

    Une campagne réelle interrompue, reprise par le verbe : le verdict est
    la position nulle prouvée, et le code 0 ne s'obtient que là. La
    doublure est REBRANCHÉE par le câblage — la reprise relit réellement
    l'exchange, elle ne fait pas semblant.
    """
    _C1B, piece = _repris(tmp_path_factory, tmp_path, monkeypatch, "t2")

    code = PRUN.main(_argv_repris(piece, tmp_path))

    sortie = "".join(capsys.readouterr())
    assert "verdict=FLAT_PROVEN" in sortie, sortie
    assert code == 0


def test_recover_returns_one_when_the_verdict_is_block_terminal(
        tmp_path_factory, tmp_path, monkeypatch, capsys):
    """`probes_left=0` : la voie d'incident CONSTATE. On retire une lecture
    de clôture d'un répertoire réel — le verdict tombe en `BLOCK_TERMINAL`,
    jamais en `ARMED`, et le code est 1."""
    C1B, piece = _repris(tmp_path_factory, tmp_path, monkeypatch, "t3")
    chemin = piece["directory"] / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    premier = min(l["seq"] for l in lignes if l.get("kind") == "call"
                  and l["verb"] == "userFillsByTime")
    C1B._rewrite(chemin, [l for l in lignes if l["seq"] < premier])

    code = PRUN.main(_argv_repris(piece, tmp_path))

    assert code == 1
    assert "verdict=BLOCK_TERMINAL" in "".join(capsys.readouterr())


def test_recover_uses_a_spent_probe_budget():
    """Un verdict non probant vaut `BLOCK_TERMINAL`, pas `ARMED` — sinon
    l'incident se refermerait en silence sur un « on verra »."""
    assert PRUN.PROBES_LEFT == 0


# ============================================================================

def test_identity_refuses_when_the_pins_are_not_resolved(tmp_path, capsys):
    """Une dépendance sans `==` n'est pas épinglée, et une fermeture
    incomplète laisserait entrer une bibliothèque que personne ne nomme."""
    faux = tmp_path / "pins.txt"
    faux.write_text("hyperliquid-python-sdk\n", encoding="utf-8")

    rapport = IC.check_dependencies(path=faux, installed=lambda n: None)

    assert not rapport["ok"]
    assert any("non épinglée" in w for w in rapport["why"])


def test_the_shipped_closure_is_fully_pinned():
    """LA FERMETURE TRANSITIVE ENTIÈRE est épinglée, dépendances de
    dépendances comprises. `--no-deps` est la moitié du verrou : sans la
    fermeture écrite, l'installateur résoudrait lui-même ce qui manque."""
    rapport = IC.check_dependencies(installed=lambda n: None)

    assert rapport["pins"], "aucune épingle livrée"
    assert not any("non épinglée" in w for w in rapport["why"])
    for nom in ("hyperliquid-python-sdk", "eth-account", "eth-utils",
                "pydantic", "requests"):
        assert nom in rapport["pins"], f"{nom} absent de la fermeture"


def test_installed_must_equal_pinned():
    """Deux surfaces qui se contredisent valent moins qu'une seule qui
    refuse : une version installée qui diverge de l'épingle BLOQUE."""
    pins = IC.check_dependencies(installed=lambda n: None)["pins"]
    juste = IC.check_dependencies(installed=lambda n: pins.get(n))
    faux = IC.check_dependencies(
        installed=lambda n: "0.0.0-divergente" if n == "eth-account"
        else pins.get(n))

    assert juste["ok"], juste["why"]
    assert not faux["ok"]
    assert any("eth-account" in w for w in faux["why"])


# ==========================================================================
# `restart` — le redémarrage provoqué, et `recover` qui le publie
# ==========================================================================

def test_restart_refuses_a_candidate_without_the_suffix_before_any_wiring(
        tmp_path, monkeypatch, capsys):
    """LES IDENTITÉS DU REDÉMARRAGE NE SONT JAMAIS CELLES DE LA CAMPAGNE :
    le candidat porte le suffixe, ou rien ne se construit.

    LA MORT EST REMPLACÉE ICI AUSSI : si le refus disparaissait, le verbe
    irait jusqu'à `os._exit` et tuerait le processus de test lui-même —
    une campagne de mutations y lisait un verdict illisible au lieu d'une
    chute (2026-09-20). Une mort injectée est une chute nommée."""
    piece = _montage(tmp_path)
    appels = _cable(monkeypatch, piece["double"])
    die, codes, fermer = PP._mort_simulee(tmp_path)
    monkeypatch.setattr(PRUN, "_DIE", die)

    try:
        code = PRUN.main(_args(piece, "restart"))
    finally:
        fermer()

    assert code == 1
    assert codes == [], "le processus est allé jusqu'à mourir"
    assert PRUN.RESTART_SUFFIX in capsys.readouterr().err
    assert appels == [], "un câblage a été construit avant le refus"
    assert piece["double"].orders == []


def test_restart_dies_with_the_restart_exit_code(tmp_path, monkeypatch,
                                                  capsys):
    """LE VERBE MEURT, IL NE REND PAS : la mort injectée reçoit le code 75
    après la déclaration durable, et `recover` — le verbe, par `main()` —
    publie `verdict.json` avec la position nulle prouvée."""
    from crash_harness import SimulatedCrash
    piece = _montage(tmp_path, candidat=f"{PP.CAND}{PRUN.RESTART_SUFFIX}")
    _cable(monkeypatch, piece["double"])
    die, codes, fermer = PP._mort_simulee(tmp_path)
    monkeypatch.setattr(PRUN, "_DIE", die)
    try:
        with pytest.raises(SimulatedCrash):
            PRUN.main(_args(piece, "restart"))
    finally:
        fermer()
    directory = piece["attempts"] / "tentative-1"

    assert codes == [PL.RESTART_EXIT_CODE]
    assert "restart: le processus meurt ici" in capsys.readouterr().out
    assert (directory / PL.RESTART_DECLARATION).is_file()
    assert abs(piece["double"].position) > 0

    code = PRUN.main(_recover_argv(piece, directory))

    assert code == 0, capsys.readouterr()
    verdict = json.loads((directory / "verdict.json").read_text("utf-8"))
    assert verdict == {"verdict": "FLAT_PROVEN", "why": None,
                       "attempt": "tentative-1", "recovered": True,
                       "restart": True,
                       "restart_declaration": PL.DECLARATION_ESTABLISHED,
                       "restart_why": None}


def test_recover_publishes_its_verdict_on_disk(tmp_path_factory, tmp_path,
                                               monkeypatch):
    """UN VERDICT QUI NE VIT QUE DANS UN TERMINAL DISPARAÎT AVEC LUI : la
    voie d'incident ordinaire écrit le sien, sans déclaration de
    redémarrage."""
    _C1B, piece = _repris(tmp_path_factory, tmp_path, monkeypatch, "t4")

    PRUN.main(_argv_repris(piece, tmp_path))

    verdict = json.loads(
        (Path(piece["directory"]) / "verdict.json").read_text("utf-8"))
    assert verdict["verdict"] == "FLAT_PROVEN"
    assert verdict["restart"] is False
    assert verdict["restart_declaration"] == PL.DECLARATION_ABSENT


# ==========================================================================
# LA DÉCLARATION DE REDÉMARRAGE EST RELUE ET CONFRONTÉE — addendum 1.8 §3.6
# ==========================================================================

def _provoked(tmp_path, monkeypatch):
    """Une tentative RÉELLEMENT provoquée par le verbe, morte, prête à être
    reprise ; sa déclaration est celle que le pilote a écrite."""
    from crash_harness import SimulatedCrash
    piece = _montage(tmp_path, candidat=f"{PP.CAND}{PRUN.RESTART_SUFFIX}")
    _cable(monkeypatch, piece["double"])
    die, _codes, fermer = PP._mort_simulee(tmp_path)
    monkeypatch.setattr(PRUN, "_DIE", die)
    try:
        with pytest.raises(SimulatedCrash):
            PRUN.main(_args(piece, "restart"))
    finally:
        fermer()
    directory = piece["attempts"] / "tentative-1"
    return piece, directory, directory / PL.RESTART_DECLARATION


def _recovered_verdict(piece, directory):
    code = PRUN.main(_recover_argv(piece, directory))
    return code, json.loads((directory / "verdict.json").read_text("utf-8"))


def test_a_real_provoked_restart_is_established_and_published(tmp_path,
                                                              monkeypatch):
    """LA DÉCLARATION RÉELLE CONCORDE — l'écrivain et le lecteur se tiennent
    par effet : ce que `_provoke_restart` écrit, `read_restart_declaration`
    l'établit contre la genèse, la sonde, le répertoire et le transcript."""
    piece, directory, chemin = _provoked(tmp_path, monkeypatch)
    declaration = json.loads(chemin.read_text("utf-8"))
    assert set(declaration) == set(PL.RESTART_FIELDS)

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0
    assert verdict["verdict"] == "FLAT_PROVEN"
    assert verdict["restart"] is True
    assert verdict["restart_declaration"] == PL.DECLARATION_ESTABLISHED
    assert verdict["restart_why"] is None


#: CHAQUE ALTÉRATION, ET LE MOT QUE LE MOTIF DOIT PORTER. Une altération
#: rend le fichier (octets) ou le dictionnaire (JSON) qui remplace la
#: déclaration réelle.
ALTERATIONS = {
    "json illisible": (lambda d: b"{ pas du json", "illisible"),
    "pas un dictionnaire": (lambda d: [d], "dictionnaire"),
    "provoked faux": (lambda d: {**d, "provoked": False}, "provoked"),
    "champ absent": (lambda d: {k: v for k, v in d.items() if k != "oid"},
                     "absents"),
    "mauvais commit": (lambda d: {**d, "commit": "f" * 40}, "commit"),
    "mauvais run": (lambda d: {**d, "run": "autre-run"}, "run"),
    "mauvais réseau": (lambda d: {**d, "network": "mainnet"}, "network"),
    "mauvais compte": (lambda d: {**d, "account": "0x" + "1" * 40},
                       "account"),
    "mauvaise tentative": (lambda d: {**d, "attempt": "tentative-2"},
                           "attempt"),
    "mauvais coin": (lambda d: {**d, "coin": "BTC"}, "coin"),
    "mauvais code de sortie": (lambda d: {**d, "exit_code": 1}, "exit_code"),
    "date illisible": (lambda d: {**d, "date": "hier"}, "date"),
    "date antérieure à la genèse": (
        lambda d: {**d, "date": "2020-01-01T00:00:00Z"}, "genèse"),
    "cloid hors plan": (lambda d: {**d, "cloid": "0x" + "e" * 32}, "cloid"),
    "cloid déclaré jamais engagé": (
        lambda d: {**d, "cloid": "__CLOTURE__"}, "engagé"),
    "mauvais oid": (lambda d: {**d, "oid": d["oid"] + 1000}, "oid"),
    "position nulle": (lambda d: {**d, "position": 0.0}, "nulle"),
    "position divergente": (lambda d: {**d, "position": d["position"] * 2},
                            "lecture d'état"),
}


@pytest.mark.parametrize("nom", sorted(ALTERATIONS))
def test_a_tampered_declaration_never_publishes_restart_true(
        tmp_path, monkeypatch, nom):
    """PRÉSENTE MAIS MALFORMÉE, INCOMPLÈTE OU DIVERGENTE = NON ÉTABLIE, avec
    son motif — jamais `restart: true`. Et la reprise n'en dépend pas : la
    position nulle reste prouvée, le code reste 0."""
    piece, directory, chemin = _provoked(tmp_path, monkeypatch)
    reelle = json.loads(chemin.read_text("utf-8"))
    alteration, mot = ALTERATIONS[nom]
    remplacement = alteration(reelle)
    if remplacement == {**reelle, "cloid": "__CLOTURE__"}:
        # UNE IDENTITÉ DU PLAN, DÉCLARÉE PAR LA LIGNE `plan`, JAMAIS ENVOYÉE :
        # la clôture conditionnelle de `remplissage-clos`.
        remplacement["cloid"] = PP._identites(
            piece["probe"], "remplissage-clos")["close"]
    if isinstance(remplacement, bytes):
        chemin.write_bytes(remplacement)
    else:
        chemin.write_text(json.dumps(remplacement), encoding="utf-8")

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN", verdict
    assert verdict["restart"] is False, nom
    assert verdict["restart_declaration"] == PL.DECLARATION_NOT_ESTABLISHED
    assert mot in (verdict["restart_why"] or ""), (nom, verdict["restart_why"])


def test_a_declaration_dropped_into_an_ordinary_broken_attempt_is_not_established(
        tmp_path_factory, tmp_path, monkeypatch):
    """LE FAUX FICHIER SUR UNE REPRISE ORDINAIRE : une tentative rompue par
    une panne réelle, jamais provoquée, reçoit une déclaration dont tous
    les champs d'identité concordent. La chaîne durable la dément — l'ordre
    engagé repose, aucun statut exécuté, la mort n'a pas eu lieu sur la
    lecture d'état de la provocation — et `restart` reste faux."""
    C1B, piece = _repris(tmp_path_factory, tmp_path, monkeypatch, "t5")
    directory = Path(piece["directory"])
    brises = T.read(directory / "transcript.jsonl")["lines"]
    genesis = brises[0]
    engagee = sorted(C1B.FP.engaged_identities(directory))[0]
    (directory / PL.RESTART_DECLARATION).write_text(json.dumps({
        "provoked": True, "why": "faux", "commit": genesis["code_sha256"],
        "run": genesis["run"], "network": genesis["network"],
        "account": genesis["account"], "attempt": directory.name,
        "cloid": engagee, "oid": 101, "position": 0.005, "coin": "ETH",
        "date": "2099-01-01T00:00:00Z", "exit_code": PL.RESTART_EXIT_CODE}),
        encoding="utf-8")

    code = PRUN.main(_argv_repris(piece, tmp_path))

    verdict = json.loads((directory / "verdict.json").read_text("utf-8"))
    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN"
    assert verdict["restart"] is False
    assert verdict["restart_declaration"] == PL.DECLARATION_NOT_ESTABLISHED
    assert verdict["restart_why"]


def _rechained_broken_transcript(directory, transform):
    """Le transcript rompu, TRANSFORMÉ puis rechaîné — la seule façon de
    fabriquer un état que le pilote ne produit pas, pour exercer une
    concordance à la fois."""
    import test_machine_flat_proven as C1B
    chemin = directory / "transcript.jsonl"
    lignes = T.read(chemin)["lines"]
    C1B._rewrite(chemin, C1B._rechain(transform(lignes)))


def test_a_declaration_whose_order_reads_unexecuted_is_not_established(
        tmp_path, monkeypatch):
    """LE STATUT RELU DÉCIDE : le même `oid`, la même position, la même
    mort — mais la chaîne dit `canceled` là où la déclaration suppose une
    exécution. Non établie, sur ce seul motif."""
    piece, directory, _chemin = _provoked(tmp_path, monkeypatch)

    def annule(lignes):
        appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
        out = []
        for l in lignes:
            if l.get("kind") == "answer" and (appels.get(l.get("call_seq"))
                                              or {}).get("verb") == "orderStatus" \
                    and l["body"].get("status") == "filled":
                l = dict(l, body={**l["body"], "status": "canceled"})
            out.append(l)
        return out
    _rechained_broken_transcript(directory, annule)

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN", verdict
    assert verdict["restart"] is False
    assert "exécutée" in verdict["restart_why"]


def test_a_declaration_over_an_incompatible_terminal_sequence_is_not_established(
        tmp_path, monkeypatch):
    """LA MORT A EU LIEU AILLEURS : la dernière ligne n'est pas le `call
    clearinghouseState` sans réponse de la provocation. Toujours une
    rupture (un appel sans retour), jamais un redémarrage établi."""
    piece, directory, _chemin = _provoked(tmp_path, monkeypatch)

    def autre_fin(lignes):
        derniere = dict(lignes[-1], verb="openOrders", arguments={})
        return lignes + [derniere]
    _rechained_broken_transcript(directory, autre_fin)

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN", verdict
    assert verdict["restart"] is False
    assert "séquence terminale" in verdict["restart_why"]


def test_a_declaration_of_a_null_position_read_null_is_not_established(
        tmp_path, monkeypatch):
    """POSITION NULLE DES DEUX CÔTÉS : la déclaration et la dernière lecture
    d'état concordent sur zéro — et zéro n'est pas une position ouverte.
    C'est la seule scène où la nullité décide seule."""
    piece, directory, chemin = _provoked(tmp_path, monkeypatch)

    def sans_position(lignes):
        appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
        out = []
        for l in lignes:
            if l.get("kind") == "answer" and (appels.get(l.get("call_seq"))
                                              or {}).get("verb") \
                    == "clearinghouseState":
                l = dict(l, body={**l["body"], "positions": []})
            out.append(l)
        return out
    _rechained_broken_transcript(directory, sans_position)
    reelle = json.loads(chemin.read_text("utf-8"))
    chemin.write_text(json.dumps({**reelle, "position": 0.0}),
                      encoding="utf-8")

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN", verdict
    assert verdict["restart"] is False
    assert "nulle" in verdict["restart_why"]


def test_a_declaration_whose_cloid_has_no_plan_line_is_not_established(
        tmp_path, monkeypatch):
    """ENGAGÉ MAIS JAMAIS DÉCLARÉ : la ligne `plan` retirée de la chaîne
    rompue, le `cloid` a bien son `call place` — et il n'est pas une
    identité du plan. Le lecteur de §6.4 tient d'ailleurs une telle
    ouverture pour incohérente ; la déclaration, elle, n'est pas établie
    sur ce seul motif, avant même l'engagement."""
    piece, directory, _chemin = _provoked(tmp_path, monkeypatch)
    _rechained_broken_transcript(
        directory, lambda lignes: [l for l in lignes if l.get("kind") != "plan"])

    _code, verdict = _recovered_verdict(piece, directory)

    assert verdict["restart"] is False
    assert "aucune ligne `plan`" in verdict["restart_why"]


def test_a_declaration_whose_oid_is_not_the_acknowledged_one_is_not_established(
        tmp_path, monkeypatch):
    """L'`oid` DÉCLARÉ EST CELUI DE L'ACCUSÉ RELU, pas celui d'un statut :
    l'accusé du `call place` réécrit avec un autre `oid`, les statuts
    inchangés — la déclaration porte l'`oid` des statuts, et c'est
    l'accusé qui la dément."""
    piece, directory, _chemin = _provoked(tmp_path, monkeypatch)

    def autre_accuse(lignes):
        appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
        out = []
        for l in lignes:
            if l.get("kind") == "answer" and (appels.get(l.get("call_seq"))
                                              or {}).get("verb") == "place":
                l = dict(l, body={**l["body"], "oid": 999_999})
            out.append(l)
        return out
    _rechained_broken_transcript(directory, autre_accuse)

    code, verdict = _recovered_verdict(piece, directory)

    assert code == 0 and verdict["verdict"] == "FLAT_PROVEN", verdict
    assert verdict["restart"] is False
    assert "accusé relu" in verdict["restart_why"]
