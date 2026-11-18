"""LA FRONTIÈRE BORNÉE DU HARNAIS DE MUTATIONS.

Brief `docs/history/tranches/2026-09-14-harnais-execution-bornee.md`.

POURQUOI CE FICHIER EXISTE
---------------------------
`_suite()` appelait `subprocess.run` sans délai. Une suite qui ne rend
jamais la main faisait pendre la campagne entière — c'est arrivé, et
l'opérateur a cru trois heures qu'elle travaillait.

Le défaut de fond est ailleurs : une mutation dont la suite a expiré
n'est **ni tuée ni survivante**. La ranger d'un côté ou de l'autre
FABRIQUE une détection, et c'est la classe de défaut que ce harnais a déjà
payée deux fois — la couleur du terminal (« 158 survécues sur 158 », dont
des mutations tuées la veille) puis le `.pyc` périmé, où la source mutée
n'était jamais lue. Les deux mesuraient autre chose que le code, en
silence.

CE QUI EST DOUBLÉ, ET COMMENT
------------------------------
Deux doubles, STRICTS. Une commande qui pend ET QUI ENGENDRE — sans
petit-fils, un `subprocess.run(timeout=)` nu passerait la scène. Et une
suite qui DÉCLARE expirer, au numéro d'appel qu'on lui donne, pour
éprouver `run()` sans attendre un vrai délai. Ni l'une ni l'autre ne rend
jamais un résultat plausible.

Aucun faux `pytest` : la frontière lance un argv quelconque, donc elle
s'éprouve sur `sleep`.
"""
from __future__ import annotations

import pytest

#: HEAVY (Vincent, 2026-11-18): nightly, and in a PR touching its perimeter — tests.yml, browser-nightly.yml
pytestmark = pytest.mark.heavy

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import mutate_execution as M                                  # noqa: E402


#: LA CONSTANTE RÉELLE, lue avant que la fixture ne l'isole.
REPRISE_REELLE = M.REPRISE


@pytest.fixture(autouse=True)
def _journal_de_reprise_isole(monkeypatch, tmp_path):
    """`main()` tient un journal de reprise sous le cache de l'utilisateur :
    aucune scène n'y écrit."""
    monkeypatch.setattr(M, "REPRISE", tmp_path / "reprise")


def test_the_real_journal_lives_outside_the_repo_and_the_temp_dir():
    """Le garde mémoire supprime `TMPDIR` en sortie : un journal rangé là
    disparaîtrait à chaque interruption. Dans le dépôt, un `git add -A` le
    committerait."""
    import tempfile
    reel = REPRISE_REELLE.resolve()
    for interdit in (Path(tempfile.gettempdir()).resolve(), M.REPO.resolve()):
        assert interdit not in (reel, *reel.parents), interdit


#: Un shell qui lance un PETIT-FILS détaché du tube, puis attend sans fin.
#: Le petit-fils écrit son pid pour qu'on puisse le chercher après coup.
QUI_ENGENDRE = (
    'sh -c \'sh -c "echo $$ > {pid}; sleep 120" & sleep 120\''
)


def _pend_et_engendre(pid_file: Path) -> list:
    return ["sh", "-c", f'sh -c "echo \\$\\$ > {pid_file}; sleep 120" &'
                        f' sleep 120']


def _vivant(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


# ============================================================================
# L'ARRÊT CONTRÔLÉ
# ============================================================================

def test_a_command_that_never_returns_is_stopped_at_the_deadline(tmp_path):
    """Le délai TIENT, et il tient vite : une borne qui expire trois fois
    trop tard n'a pas borné grand-chose."""
    debut = time.monotonic()
    with pytest.raises(M.CampagneIndeterminee, match="délai"):
        M._borne(["sleep", "120"], cwd=tmp_path, env=dict(os.environ),
                 timeout=1.0)
    assert time.monotonic() - debut < 20, "l'arrêt a pris trop longtemps"


def test_the_grandchild_dies_with_the_group(tmp_path):
    """LA SCÈNE QUI COMPTE, et celle qu'un `subprocess.run(timeout=)` nu
    ne passerait pas : il tue l'enfant DIRECT, pas ses descendants.

    La suite portée lance des sous-processus — `git`, un second écrivain,
    un `gh` factice — qui survivraient et continueraient de tenir des
    verrous et des fichiers.
    """
    pid_file = tmp_path / "petit-fils.pid"
    with pytest.raises(M.CampagneIndeterminee):
        M._borne(_pend_et_engendre(pid_file), cwd=tmp_path,
                 env=dict(os.environ), timeout=2.0)
    assert pid_file.exists(), "le petit-fils n'a jamais démarré : scène vide"
    petit_fils = int(pid_file.read_text().strip())
    fin = time.monotonic() + 5
    while _vivant(petit_fils) and time.monotonic() < fin:
        time.sleep(0.1)
    assert not _vivant(petit_fils), f"le petit-fils {petit_fils} a survécu"


def test_a_command_that_returns_in_time_is_not_disturbed(tmp_path):
    """LE CONTRÔLE DE LA FRONTIÈRE ELLE-MÊME : une borne qui tuerait tout
    passerait les deux scènes précédentes."""
    sortie, secondes = M._borne(
        ["sh", "-c", "echo bonjour"], cwd=tmp_path, env=dict(os.environ),
        timeout=30)
    assert sortie.strip() == "bonjour"
    assert 0 <= secondes < 30


def test_a_group_already_dead_is_not_an_error(tmp_path):
    """Un groupe déjà mort ne laisse aucun survivant — et ne lève pas."""
    process = subprocess.Popen(["true"], start_new_session=True)
    process.wait()
    assert M._arreter_le_groupe(process) == 0


# ============================================================================
# AUCUNE DÉTECTION FABRIQUÉE
# ============================================================================

#: LE PREMIER APPEL EST LE SOCLE, et il doit être VERT : `run()` refuse
#: de mesurer sur un rouge. Les suivants sont les mutations, et elles
#: tombent — sinon chacune serait « survécue » et le double dirait autre
#: chose que ce que la scène veut éprouver.
VERT = {"fallen": [], "summary": "910 passed", "secondes": 0.1}
ROUGE = {"fallen": ["tests/test_x.py::test_y"],
         "summary": "1 failed, 909 passed", "secondes": 0.1}


def _mutation_numero(appel: int) -> int:
    """Le rang de la mutation mesurée à cet appel — le socle est le 1er."""
    return appel - 2


class _SuiteQuiExpire:
    """Un double STRICT : il expire à l'appel DÉCLARÉ, jamais au hasard.

    Avant ce numéro il rend une suite lisible ; à ce numéro il lève. Il ne
    rend JAMAIS un résultat plausible pour une mesure qui n'a pas eu lieu.
    """

    def __init__(self, a_lappel: int):
        assert a_lappel >= 2, "l'appel 1 est le socle, il ne peut pas expirer"
        self.a_lappel = a_lappel
        self.appels = 0

    def __call__(self, root, timeout=None, scope="machine"):
        #: LE SOCLE DU CHEMIN D'ORDRE (M2) précède celui de la machine : vert, et hors du compte des appels
        if scope == "order_path" and self.appels == 0:
            return dict(VERT)
        self.appels += 1
        if self.appels == self.a_lappel:
            raise M.CampagneIndeterminee("délai dépassé (double)")
        return dict(VERT if self.appels == 1 else ROUGE)


def test_an_expired_suite_stops_the_campaign(tmp_path, monkeypatch):
    """La campagne s'ARRÊTE. Passer à la suivante publierait un « 0
    survivante » dont une ligne n'a jamais été mesurée."""
    double = _SuiteQuiExpire(a_lappel=3)
    monkeypatch.setattr(M, "_suite", double)
    with pytest.raises(M.CampagneIndeterminee, match="campagne arrêtée"):
        M.run()
    assert double.appels == 3, "la campagne a continué après l'expiration"


def test_the_refusal_names_the_mutation_and_what_was_measured(tmp_path,
                                                              monkeypatch):
    """Un opérateur qui reçoit « ça a expiré » ne sait pas où reprendre."""
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=2))
    with pytest.raises(M.CampagneIndeterminee) as leve:
        M.run()
    message = str(leve.value)
    assert M.MUTATIONS[_mutation_numero(2)]["what"] in message
    assert "rien ne conclut sur les autres" in message


def test_an_indeterminate_campaign_writes_no_results_at_all(tmp_path,
                                                            monkeypatch):
    """NI TUÉE, NI SURVIVANTE. Rien ne sort : `run()` lève au lieu de
    rendre un rapport dont une ligne serait inventée."""
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=2))
    with pytest.raises(M.CampagneIndeterminee):
        rapport = M.run()
        assert False, f"un rapport a été rendu : {rapport['mutations']}"


# ============================================================================
# LA RESTAURATION, VÉRIFIÉE
# ============================================================================

class _ArbreQuiReste:
    """L'arbre de campagne SURVIT à la scène, pour qu'on puisse le relire.

    `run()` le construit dans un `TemporaryDirectory`, détruit dès que la
    campagne lève — et une restauration qu'on ne peut pas relire n'est pas
    une restauration prouvée.
    """

    def __init__(self, chemin):
        self.chemin = str(chemin)

    def __enter__(self):
        return self.chemin

    def __exit__(self, *_):
        return False


def test_the_mutated_file_is_restored_even_on_expiry(tmp_path, monkeypatch):
    """Une mutation laissée en place contaminerait TOUTES les suivantes —
    elles tomberaient toutes, et le « 0 survivante » obtenu ainsi ne
    prouverait rien.

    La scène relit l'arbre APRÈS l'expiration, sur le fichier de la
    mutation qui a expiré : c'est celle dont la restauration passe par le
    `finally`, donc la seule que le chemin nominal ne couvre pas.
    """
    monkeypatch.setattr(M.tempfile, "TemporaryDirectory",
                        lambda: _ArbreQuiReste(tmp_path))
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=3))
    with pytest.raises(M.CampagneIndeterminee):
        M.run()
    #: UN ARBRE PAR TRAVAILLEUR : le premier est `t0/arbre`.
    root = Path(tmp_path) / "t0" / "arbre"
    expiree = M.MUTATIONS[_mutation_numero(3)]
    for mutation in M.MUTATIONS[:_mutation_numero(3) + 1]:
        relative = mutation["file"]
        assert (root / relative).read_text(encoding="utf-8") == \
            (M.REPO / relative).read_text(encoding="utf-8"), relative
    assert expiree["new"] not in (root / expiree["file"]).read_text(
        encoding="utf-8"), "la mutation qui a expiré est restée en place"


def test_a_restoration_that_did_not_take_is_refused(tmp_path, monkeypatch):
    """VÉRIFIÉE, PAS SUPPOSÉE. Si l'écriture de restauration n'a pas pris,
    la campagne refuse d'écrire quoi que ce soit."""
    vrai_tree = M._tree

    def _tree_en_lecture_seule(work):
        root = vrai_tree(work)
        cible = root / M.MUTATIONS[0]["file"]
        original = cible.read_text(encoding="utf-8")

        class _Sabotee(type(cible)):
            pass

        # Le sabotage porte sur l'ÉCRITURE de restauration : elle rend la
        # main sans rien changer, exactement comme un disque plein
        # silencieux le ferait.
        vraie_ecriture = type(cible).write_text

        def _ecriture(self, data, *a, **k):
            if str(self) == str(cible) and data == original:
                return len(data)                  # … et n'écrit rien
            return vraie_ecriture(self, data, *a, **k)

        monkeypatch.setattr(type(cible), "write_text", _ecriture)
        return root

    monkeypatch.setattr(M, "_tree", _tree_en_lecture_seule)
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=10**9))
    with pytest.raises(SystemExit, match="RESTAURATION REFUSÉE"):
        M.run()


# ============================================================================
# L'ARTEFACT OFFICIEL
# ============================================================================

def test_the_official_artefact_is_untouched_after_an_expiry(tmp_path,
                                                            monkeypatch):
    """INTACT À L'OCTET. Une campagne partielle ne remplace jamais une
    mesure complète : on perdrait la seule preuve qu'on avait."""
    officiel = tmp_path / "MUTATION-EXECUTION.json"
    avant = b'{"mutations": 313, "survivors": 0}\n'
    officiel.write_bytes(avant)
    monkeypatch.setattr(M, "ARTEFACT", officiel)
    monkeypatch.setattr(M, "DIAGNOSTIC", tmp_path / "diagnostic.json")
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=2))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py"])
    assert M.main() == 2, "une campagne indéterminée doit sortir en 2"
    assert officiel.read_bytes() == avant


def test_the_temporary_output_is_not_the_official_artefact(tmp_path,
                                                           monkeypatch):
    """LE FORMAT OFFICIEL NE BOUGE PAS pour publier un fragment : y glisser
    un état partiel ferait lire « campagne » à un morceau, et les tests de
    fraîcheur — qui n'itèrent que sur les clés présentes — ne pourraient
    plus rien exiger."""
    diagnostic = tmp_path / "diagnostic.json"
    monkeypatch.setattr(M, "ARTEFACT", tmp_path / "officiel.json")
    monkeypatch.setattr(M, "DIAGNOSTIC", diagnostic)
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=2))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py"])
    assert M.main() == 2
    assert diagnostic != M.ARTEFACT
    dit = json.loads(diagnostic.read_text(encoding="utf-8"))
    assert dit["campagne"] == "INDÉTERMINÉE"
    #: AUCUNE DES CLÉS QUI FONT UNE CAMPAGNE. Les porter ferait passer le
    #: diagnostic pour un artefact auprès de qui le lirait sans regarder.
    for clef in ("results", "survivors", "mutations", "measured_on"):
        assert clef not in dit, clef
    assert not (tmp_path / "officiel.json").exists()


# ============================================================================
# LES MESURES
# ============================================================================

def test_each_result_carries_its_duration(tmp_path, monkeypatch):
    """Une campagne qui ralentit doit pouvoir le dire avec des chiffres."""
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=10**9))
    rapport = M.run()
    assert all(r["secondes"] == 0.1 for r in rapport["results"])
    #: LA SOMME DU TRAVAIL, et elle porte son nom. `secondes` est le temps
    #: ÉCOULÉ : les deux coïncident en séquentiel et seulement là — à six
    #: travailleurs, la somme vaut six fois le travail accompli pendant le
    #: même temps. Publier l'une sous le nom de l'autre ferait lire le gain
    #: à l'envers, et c'est arrivé au checkpoint des vingt.
    assert rapport["secondes_de_travail"] == round(0.1 * len(M.MUTATIONS), 1)
    assert rapport["secondes"] < rapport["secondes_de_travail"], \
        "le temps écoulé ne peut pas dépasser la somme des mesures ici"


def test_a_campaign_that_completes_still_writes_the_artefact(tmp_path,
                                                             monkeypatch):
    """LE CONTRÔLE. Sans lui, une frontière qui échouerait TOUJOURS
    passerait toutes les scènes précédentes."""
    officiel = tmp_path / "officiel.json"
    monkeypatch.setattr(M, "ARTEFACT", officiel)
    monkeypatch.setattr(M, "DIAGNOSTIC", tmp_path / "diagnostic.json")
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=10**9))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py"])
    assert M.main() == 0
    ecrit = json.loads(officiel.read_text(encoding="utf-8"))
    assert ecrit["mutations"] == len(M.MUTATIONS)
    assert ecrit["survivors"] == 0
    assert not (tmp_path / "diagnostic.json").exists()


# ============================================================================
# UNE OBSERVATION QUI ÉCHOUE N'EST PAS « PERSONNE »
#
# Objection de revue, 2026-09-14 : `ps` tournait sans délai et son code de
# sortie était ignoré. Un `ps` en échec rend une sortie vide, la boucle
# n'itère sur rien, et l'arrêt confirme « zéro survivant » sans avoir rien
# regardé. C'est la classe de défaut que ce harnais a déjà payée deux fois
# — la couleur du terminal, puis le `.pyc` — rentrée par le contrôle même
# qui est censé la fermer.
# ============================================================================

def _faux_ps(directory: Path, *, code: int, sortie: str = "") -> Path:
    binaire = directory / "bin"
    binaire.mkdir(parents=True, exist_ok=True)
    script = binaire / "ps"
    script.write_text(f'#!/bin/sh\nprintf "%s" "{sortie}"\nexit {code}\n',
                      encoding="utf-8")
    script.chmod(0o755)
    return binaire


#: TROIS ÉCHECS, ET ILS SE GARDENT SÉPARÉMENT. Le premier jeu — code non
#: nul, sortie VRAISEMBLABLE — est le seul que le contrôle du code de
#: sortie attrape : avec une sortie vide, le garde « `ps` muet » suffirait
#: et la scène passerait même sans lui. Un test qu'un autre garde rend
#: vert ne garde rien.
@pytest.mark.parametrize("code,sortie", [
    (1, "    1     1 Ss\n  999   999 S"),   # échoue APRÈS avoir écrit
    (1, ""),                                 # échoue sans rien écrire
    (0, ""),                                 # réussit, mais ne se voit pas
], ids=["code-non-nul-sortie-plausible", "code-non-nul-muet", "muet"])
def test_a_failed_observation_is_not_zero_survivors(tmp_path, monkeypatch,
                                                    code, sortie):
    """LÈVE, et ne rend surtout pas une liste vide."""
    binaire = _faux_ps(tmp_path, code=code, sortie=sortie)
    monkeypatch.setenv("PATH", f"{binaire}:{os.environ['PATH']}")
    with pytest.raises(M.ObservationImpossible):
        M._membres_vivants(os.getpgid(0))


def test_an_unobservable_group_is_neither_zero_nor_a_count(tmp_path,
                                                           monkeypatch):
    """`_arreter_le_groupe` rend `INDENOMBRABLE`, pas 0 : l'appelant doit
    s'arrêter, pas conclure."""
    process = subprocess.Popen(["sleep", "60"], start_new_session=True)
    try:
        binaire = _faux_ps(tmp_path, code=1)
        monkeypatch.setenv("PATH", f"{binaire}:{os.environ['PATH']}")
        assert M._arreter_le_groupe(process, grace=0.2) == M.INDENOMBRABLE
    finally:
        monkeypatch.undo()
        try:
            os.killpg(os.getpgid(process.pid), 9)
        except ProcessLookupError:
            pass
        process.wait()


def test_an_unobservable_stop_is_said_not_assumed(tmp_path, monkeypatch):
    """Le refus DIT qu'on n'a pas pu observer — « aucun survivant » serait
    une affirmation qu'on n'a pas les moyens de faire."""
    monkeypatch.setattr(M, "_arreter_le_groupe",
                        lambda *a, **k: M.INDENOMBRABLE)
    with pytest.raises(M.CampagneIndeterminee, match="n'a pas pu être observé"):
        M._borne(["sleep", "60"], cwd=tmp_path, env=dict(os.environ),
                 timeout=0.5)


def test_the_observation_itself_is_bounded():
    """Une observation qui pend ferait pendre l'arrêt dont elle rend
    compte. Le délai est dans l'appel, donc dans le fait."""
    source = Path(M.__file__).read_text(encoding="utf-8")
    bloc = source[source.index("def _membres_vivants"):
                  source.index("def _arreter_le_groupe")]
    assert "timeout=OBSERVATION" in bloc
    assert "returncode != 0" in bloc


# ============================================================================
# L'ESCALADE, ET LES INTERRUPTIONS
# ============================================================================

def _ignore_term(pid_file: Path) -> list:
    """Un enfant qui IGNORE `SIGTERM`, et un petit-fils qui l'ignore aussi.

    La scène du petit-fils utilisait `sleep`, qui MEURT sur `SIGTERM` :
    l'escalade vers `SIGKILL` n'y était jamais exercée, et la retirer
    aurait laissé le test vert. Un test qui ne garde pas ce qu'il prétend
    garder est vacuaire.
    """
    return ["sh", "-c",
            f'trap "" TERM; sh -c \'trap "" TERM; echo $$ > {pid_file};'
            f' sleep 90\' & sleep 90']


def test_a_descendant_that_ignores_sigterm_is_escalated_to_sigkill(tmp_path):
    """SANS L'ESCALADE, CETTE SCÈNE TOMBE — c'est ce qui la distingue de
    celle du petit-fils ordinaire."""
    pid_file = tmp_path / "tetu.pid"
    with pytest.raises(M.CampagneIndeterminee):
        M._borne(_ignore_term(pid_file), cwd=tmp_path, env=dict(os.environ),
                 timeout=2.0)
    assert pid_file.exists(), "le petit-fils têtu n'a pas démarré : scène vide"
    tetu = int(pid_file.read_text().strip())
    fin = time.monotonic() + 5
    while _vivant(tetu) and time.monotonic() < fin:
        time.sleep(0.1)
    assert not _vivant(tetu), f"le petit-fils {tetu} a survécu au SIGKILL"


def _interrompue(pid_file: Path) -> str:
    return (
        "import os, sys\n"
        f"sys.path.insert(0, {str(REPO / 'scripts')!r})\n"
        "import mutate_execution as M\n"
        "M._armer_le_demontage()\n"
        "try:\n"
        "    M._borne(['sh', '-c', 'sh -c \"echo $$ > "
        f"{pid_file}" "; sleep 90\" & sleep 90'],\n"
        "             cwd='/tmp', env=dict(os.environ), timeout=60)\n"
        "except BaseException as exc:\n"
        "    print(type(exc).__name__, flush=True)\n")


@pytest.mark.parametrize("signal_", ["SIGINT", "SIGTERM"],
                         ids=["ctrl-c", "sigterm"])
def test_an_interrupted_campaign_leaves_no_descendant(tmp_path, signal_):
    """LA RÉGRESSION QUE `start_new_session` A FAILLI INTRODUIRE.

    La session sort l'enfant du groupe de premier plan du terminal : le
    `SIGINT` d'un Ctrl-C ne l'atteint plus. Avant elle, l'enfant mourait
    avec la campagne — la session seule aurait donc transformé un
    nettoyage automatique en FUITE GARANTIE. D'où le nettoyage en
    `finally`, et le démontage armé sur `SIGTERM`.
    """
    import signal as S
    pid_file = tmp_path / f"{signal_}.pid"
    script = tmp_path / "campagne.py"
    script.write_text(_interrompue(pid_file), encoding="utf-8")
    campagne = subprocess.Popen([sys.executable, str(script)],
                                stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
    fin = time.monotonic() + 20
    while not pid_file.exists() and time.monotonic() < fin:
        time.sleep(0.1)
    assert pid_file.exists(), "le petit-fils n'a pas démarré : scène vide"
    campagne.send_signal(getattr(S, signal_))
    try:
        campagne.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        campagne.kill()
        pytest.fail("la campagne n'a pas rendu la main après l'interruption")
    petit_fils = int(pid_file.read_text().strip())
    fin = time.monotonic() + 5
    while _vivant(petit_fils) and time.monotonic() < fin:
        time.sleep(0.1)
    if _vivant(petit_fils):
        os.kill(petit_fils, 9)
        pytest.fail(f"le petit-fils {petit_fils} a survécu à {signal_}")


def test_the_entry_point_arms_the_teardown(tmp_path, monkeypatch):
    """Le démontage est ARMÉ par `main()`. Une garantie qu'on arme
    seulement dans le test ne protège pas la campagne réelle."""
    import signal as S
    monkeypatch.setattr(M, "ARTEFACT", tmp_path / "officiel.json")
    monkeypatch.setattr(M, "DIAGNOSTIC", tmp_path / "diagnostic.json")
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=10**9))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py"])
    avant = S.getsignal(S.SIGTERM)
    try:
        assert M.main() == 0
        assert S.getsignal(S.SIGTERM) is M._demonter_proprement
    finally:
        S.signal(S.SIGTERM, avant)


# ============================================================================
# LA PUBLICATION EST UN REMPLACEMENT, JAMAIS UNE ÉCRITURE EN PLACE
#
# `write_text` sur le chemin officiel tronque d'abord et écrit ensuite : une
# coupure au milieu laisse un JSON incomplet, qui se lit comme « campagne
# illisible » alors que la mesure, elle, avait abouti. On perdrait une preuve
# qui existait.
# ============================================================================

def test_publishing_replaces_the_file_it_does_not_write_into_it(tmp_path):
    """L'INODE CHANGE — c'est ce qui distingue un remplacement d'une
    écriture en place, et rien ne peut le contourner.

    Une première version de cette scène espionnait `os.open` sur le chemin
    officiel. Elle était VACUAIRE : `Path.write_text` passe par le `open`
    intégré, pas par `os.open` — elle aurait laissé passer exactement ce
    qu'elle prétendait interdire. Vérifié en le faisant.
    """
    cible = tmp_path / "officiel.json"
    cible.write_text("ancien\n", encoding="utf-8")
    avant = cible.stat().st_ino
    M.publier({"x": 1}, cible)
    assert cible.stat().st_ino != avant, "écriture EN PLACE, pas remplacement"
    assert json.loads(cible.read_text(encoding="utf-8")) == {"x": 1}


def test_a_write_that_fails_midway_leaves_the_former_artefact_whole(
        tmp_path, monkeypatch):
    """L'ANCIEN FICHIER SURVIT ENTIER, et rien ne traîne."""
    cible = tmp_path / "officiel.json"
    avant = b'{"mutations": 313, "survivors": 0}\n'
    cible.write_bytes(avant)

    class _EcritureQuiCasse:
        """Double STRICT : il écrit un morceau, PUIS il lève. Une panne qui
        n'écrirait rien ne prouverait pas qu'un fichier à moitié écrit ne
        remplace jamais l'ancien."""

        def __init__(self, vrai):
            self.vrai = vrai

        def __call__(self, *a, **k):
            flux = self.vrai(*a, **k)
            ecrire = flux.write

            def _write(data):
                ecrire(data[:20])
                raise OSError("disque plein")

            flux.write = _write
            return flux

    monkeypatch.setattr(os, "fdopen", _EcritureQuiCasse(os.fdopen))
    with pytest.raises(OSError, match="disque plein"):
        M.publier({"x": 1}, cible)
    monkeypatch.undo()
    assert cible.read_bytes() == avant, "l'ancien artefact a été abîmé"
    restes = [p.name for p in tmp_path.iterdir() if p.name != "officiel.json"]
    assert restes == [], f"un temporaire a survécu : {restes}"


# ============================================================================
# UN ESSAI NE PUBLIE JAMAIS L'OFFICIEL
# ============================================================================

def _campagne(monkeypatch, tmp_path, argv, *, appels=10**9):
    monkeypatch.setattr(M, "ARTEFACT", tmp_path / "officiel.json")
    monkeypatch.setattr(M, "DIAGNOSTIC", tmp_path / "diagnostic.json")
    monkeypatch.setattr(M, "_suite", _SuiteQuiExpire(a_lappel=appels))
    monkeypatch.setattr(sys, "argv", ["mutate_execution.py", *argv])
    return M.main()


def test_a_sample_refuses_to_write_the_official_artefact(tmp_path,
                                                         monkeypatch,
                                                         capsys):
    """LE REFUS EST AVANT LA MESURE. Le découvrir après une heure de
    campagne serait une heure perdue."""
    code = _campagne(monkeypatch, tmp_path, ["--sample", "3"])
    assert code == 2
    assert "REFUS" in capsys.readouterr().err
    assert not (tmp_path / "officiel.json").exists()


def test_a_named_output_leaves_the_official_artefact_untouched(tmp_path,
                                                               monkeypatch):
    officiel = tmp_path / "officiel.json"
    avant = b'{"intact": true}\n'
    officiel.write_bytes(avant)
    essai = tmp_path / "essai.json"
    assert _campagne(monkeypatch, tmp_path,
                     ["--sample", "3", "--out", str(essai)]) == 0
    assert officiel.read_bytes() == avant
    assert json.loads(essai.read_text(encoding="utf-8"))["mutations"] == 3


def test_a_sample_keeps_the_catalogue_order(tmp_path, monkeypatch):
    """LES PREMIÈRES, DANS L'ORDRE. Un tirage au hasard rendrait deux
    essais incomparables — et c'est la comparaison qui est l'objet."""
    essai = tmp_path / "essai.json"
    _campagne(monkeypatch, tmp_path, ["--sample", "4", "--out", str(essai)])
    ecrit = json.loads(essai.read_text(encoding="utf-8"))["results"]
    attendu = [m["what"] for m in M.MUTATIONS[:4]]
    assert [r["mutation"] for r in ecrit] == attendu


def test_a_sample_says_it_is_a_sample(tmp_path, monkeypatch):
    """Sans cette métadonnée, un échantillon se lit comme une campagne
    complète qui aurait perdu des mutations."""
    essai = tmp_path / "essai.json"
    _campagne(monkeypatch, tmp_path, ["--sample", "3", "--out", str(essai)])
    ecrit = json.loads(essai.read_text(encoding="utf-8"))
    assert ecrit["echantillon"] == 3
    assert ecrit["mode"] == "séquentiel"


def test_a_full_campaign_still_publishes_the_official_artefact(tmp_path,
                                                               monkeypatch):
    """LE CONTRÔLE. Sans lui, un refus d'écrire posé trop large passerait
    toutes les scènes ci-dessus."""
    assert _campagne(monkeypatch, tmp_path, []) == 0
    ecrit = json.loads((tmp_path / "officiel.json").read_text(
        encoding="utf-8"))
    assert ecrit["mutations"] == len(M.MUTATIONS)
    assert ecrit["echantillon"] is None


# ============================================================================
# L'ENVIRONNEMENT ENREGISTRÉ — UNE LISTE FERMÉE
# ============================================================================

def test_the_recorded_environment_is_a_closed_whitelist(monkeypatch):
    """TOUT CHAMP HORS LISTE SERAIT UN CHAMP QUE PERSONNE N'A VOULU.
    Un balayage de `os.environ` emporterait des jetons et des chemins."""
    monkeypatch.setenv("UN_SECRET_QUI_TRAINE", "ne-doit-pas-sortir")
    e = M.environnement()
    assert set(e) == {"python", "pytest", "greffons", "variables",
                      "variables_presentes"}
    assert set(e["variables"]) == set(M.ENV_VALEUR)
    assert "UN_SECRET_QUI_TRAINE" not in json.dumps(e, ensure_ascii=False)


def test_path_bearing_variables_record_presence_only(monkeypatch):
    """`PYTHONPATH` et `PYTEST_ADDOPTS` portent des chemins et des
    arguments arbitraires : leur CONTENU n'est pas décidé par ce fichier."""
    monkeypatch.setenv("PYTHONPATH", "/home/quelquun/prive")
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p secret_plugin")
    e = M.environnement()
    assert e["variables_presentes"] == ["PYTEST_ADDOPTS", "PYTHONPATH"]
    dit = json.dumps(e, ensure_ascii=False)
    assert "/home/quelquun/prive" not in dit
    assert "secret_plugin" not in dit


def test_the_environment_records_what_changes_a_measure(monkeypatch):
    """`FORCE_COLOR` a déjà fait annoncer « 158 survécues sur 158 » en
    coloriant la sortie que le harnais analysait."""
    monkeypatch.setenv("FORCE_COLOR", "3")
    assert M.environnement()["variables"]["FORCE_COLOR"] == "3"


# ============================================================================
# LE SUIVI — OBSERVÉ CONTRE ESTIMÉ
# ============================================================================

def test_no_estimate_is_shown_before_five_measures():
    """Une estimation tirée de deux mesures n'en est pas une, et
    l'afficher inviterait à s'y fier."""
    depart = time.monotonic() - 10
    for faites in range(1, M.ASSEZ_POUR_ESTIMER):
        ligne = M._suivi(faites, 100, depart)
        assert "reste ?" in ligne
        assert "estimé" not in ligne


def test_the_estimate_follows_observed_throughput():
    """LE DÉBIT GLOBAL, PAS LA DURÉE TYPIQUE. La médiane efface les
    mutations longues — une campagne en porte une à 161 s pour une médiane
    à 11,5 s, soit 4 % du total à elle seule."""
    depart = time.monotonic() - 100          # 10 faites en 100 s -> 10 s/pièce
    ligne = M._suivi(10, 30, depart)
    assert "10/30" in ligne and "écoulé 1m40" in ligne
    assert "reste ~3m20 estimé" in ligne, ligne


def test_the_progress_line_separates_what_is_measured_from_what_is_guessed():
    ligne = M._suivi(10, 30, time.monotonic() - 100)
    assert "écoulé" in ligne and "~" in ligne and "estimé" in ligne
    assert M._suivi(30, 30, time.monotonic() - 100).endswith("terminé]")


def test_un_arbre_de_campagne_desactive_la_maintenance_automatique():
    """UNE COURSE CONTRE UN PROCESSUS DÉTACHÉ, observée en CI le
    2026-09-18 : cinq rouges sur le même SHA, jamais sur le même test,
    tous de la forme `OSError: [Errno 39] Directory not empty:
    '/tmp/…/arbre/.git/objects'` — et une fois `.git/objects/info`.

    Depuis git 2.50, un `commit` peut déclencher `git maintenance run
    --auto --detach`, qui écrit dans `.git/objects` APRÈS la fin de la
    commande. Le nettoyage du répertoire temporaire court alors contre ce
    processus. Le runner porte git 2.55 et le déclenche ; la machine de
    développement, en 2.43, ne le faisait pas — d'où un rouge qui ne se
    reproduisait qu'en CI.

    Un dépôt de campagne est jetable et ne vit que le temps d'une mesure :
    il n'a rien à maintenir.
    """
    source = (REPO / "scripts" / "mutate_execution.py").read_text(
        encoding="utf-8")
    bloc = source.split("common = [", 1)[1].split("]", 1)[0]
    assert "maintenance.auto=false" in bloc, bloc
    assert "gc.auto=0" in bloc, bloc
    assert "gc.autoDetach=false" in bloc, bloc
