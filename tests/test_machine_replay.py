"""LE REJEU DÉTERMINISTE — §6.5, sur des tentatives réellement rompues.

Contrat de preuve L3 v1.2 consolidé **§6.5**, borné par l'addendum 1.5 ;
brief `docs/history/tranches/2026-09-09-rejeu-deterministe.md`.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
**Une campagne interrompue peut-elle repartir, et à quelle condition ?**
C1b sait dire `FLAT_PROVEN` ; personne ne savait s'en servir. Sans ce
morceau, une tentative rompue prouvée plate reste un cul-de-sac.

CE QUI EST PROUVÉ, ET CE QUI NE L'EST PAS
-------------------------------------------
**H** — ce que le rejeu ouvre, et ce qu'il refuse d'ouvrir. **Jamais T** :
ouvrir une tentative n'appelle rien. Aucune clé, aucun réseau.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_machine_flat_proven as C1B                            # noqa: E402
import test_probe_pilot as PP                                     # noqa: E402
from openinterests.research.machine import flat_proven as FP      # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import recovery as REC        # noqa: E402
from openinterests.research.machine import replay as RP           # noqa: E402
from openinterests.research.machine import transcript as T        # noqa: E402


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD.
    Même plantation que `test_probe_pilot.py` : une seconde façon de
    planter un arbre divergerait le jour où l'une bouge."""
    monkeypatch.setattr(R, "_TREE",
                        PP._plant(tmp_path_factory.mktemp("arbre")))


@pytest.fixture
def prouve(tmp_path_factory, tmp_path):
    """UNE TENTATIVE ROMPUE, REPRISE, ET PROUVÉE PLATE.

    Le montage est celui de C1b, réutilisé tel quel : campagne réelle par
    `Pilot.run`, tuée par `crash_harness`, puis reprise par C1. Le verdict
    est vérifié ICI — un rejeu qui partirait d'une entrée non prouvée
    testerait autre chose que ce qu'il annonce.
    """
    source = C1B._source(tmp_path_factory, True)
    racine = tmp_path / "tentatives"
    directory = racine / "tentative-1"
    shutil.copytree(source["directory"], directory)
    journal = tmp_path / "journal.jsonl"
    shutil.copy2(source["journal"], journal)
    piece = {**source, "directory": directory, "journal": journal,
             "attempt_root": racine}
    assert FP.verdict(directory=piece["directory"],
                      journal_path=piece["journal"],
                      plan=piece["probe"].plan)["state"] == FP.FLAT_PROVEN
    return piece


def _replay(piece, **kw):
    return RP.replay(directory=piece["directory"],
                     attempt_root=piece["attempt_root"],
                     journal_path=piece["journal"],
                     probe=piece["probe"], **kw)


def _registry(piece):
    chemin = Path(piece["attempt_root"]) / RP.REGISTRY
    if not chemin.is_file():
        return []
    return [json.loads(l) for l
            in chemin.read_text(encoding="utf-8").splitlines() if l]


# ============================================================================
# §6.5 — LE CHEMIN NOMINAL
# ============================================================================

def test_a_flat_proven_attempt_opens_a_successor(prouve):
    """« `FLAT_PROVEN` ouvre une nouvelle tentative. » C'est la seule porte
    de sortie d'une campagne interrompue."""
    rendu = _replay(prouve)

    assert rendu["state"] == FP.FLAT_PROVEN, rendu.get("why")
    assert rendu["attempt"] == "tentative-2"
    assert Path(rendu["directory"]).name == "tentative-2"


def test_the_attempt_identifier_is_strictly_incremented(prouve):
    """« Un identifiant de tentative incrémenté dans le même run. » Un
    identifiant réutilisé ferait deux tentatives d'un seul répertoire, et
    le lecteur ne saurait plus laquelle il relit."""
    rendu = _replay(prouve)

    assert rendu["attempt"] != Path(prouve["directory"]).name
    assert int(rendu["attempt"].rsplit("-", 1)[1]) == \
        int(Path(prouve["directory"]).name.rsplit("-", 1)[1]) + 1


def test_the_successor_carries_new_order_identities(prouve):
    """LE POINT TECHNIQUE CENTRAL. `client_id` est DÉTERMINISTE sur
    (candidat, coin, frontière, intention) : rejouer le même plan rendrait
    les mêmes `cloid`, et L1 refuse tout renvoi d'un identifiant déjà connu
    — quelle que soit son issue. Sans identités neuves, le rejeu serait
    refusé par le noyau au premier ordre."""
    avant = {i["cloid"] for p in prouve["probe"].plan for i in p["intentions"]}

    rendu = _replay(prouve)

    apres = {i["cloid"] for p in rendu["probe"].plan for i in p["intentions"]}
    assert apres and not (apres & avant), \
        "le successeur réutilise des identités de la tentative rompue"
    assert len(apres) == len(avant), "le plan du successeur n'a pas la " \
        "même forme — ce n'est plus le même plan"


def test_every_scenario_starts_over(prouve):
    """« Il ne sauve RIEN de la précédente », y compris les scénarios dont
    toutes les lignes précèdent la rupture : un scénario se prouve aussi
    par ses bornes de position nulle, postérieures à elle."""
    rendu = _replay(prouve)

    noms = [p["scenario"] for p in rendu["probe"].plan]
    assert noms == [p["scenario"] for p in prouve["probe"].plan]
    assert not Path(rendu["directory"]).exists() or not list(
        Path(rendu["directory"]).glob("*.jsonl")), \
        "le répertoire du successeur porte déjà des lignes"


def test_the_broken_attempt_is_published_as_broken(prouve):
    """« La tentative rompue, son transcript brisé, son transcript de
    récupération et son journal sont publiés avec le statut `rompue`. »"""
    avant = (Path(prouve["directory"]) / "transcript.jsonl").read_bytes()
    recuperation = (Path(prouve["directory"])
                    / REC.RECOVERY_TRANSCRIPT).read_bytes()

    _replay(prouve)

    statut = json.loads((Path(prouve["directory"]) / RP.STATUS)
                        .read_text(encoding="utf-8"))
    assert statut["status"] == RP.BROKEN
    assert statut["successor"] == "tentative-2"
    assert (Path(prouve["directory"]) / "transcript.jsonl").read_bytes() \
        == avant, "le transcript brisé a été réécrit"
    assert (Path(prouve["directory"]) / REC.RECOVERY_TRANSCRIPT) \
        .read_bytes() == recuperation


def test_the_broken_attempt_stays_in_the_run_list(prouve):
    """« Comptées dans la liste des tentatives du run. » Une tentative
    rompue qui disparaîtrait du registre ferait un run dont le compte
    d'essais ne correspond à rien."""
    _replay(prouve)

    lignes = _registry(prouve)
    rompues = [l for l in lignes if l.get("attempt") == "tentative-1"]
    assert rompues and rompues[0]["status"] == RP.BROKEN
    assert any(l.get("attempt") == "tentative-2" for l in lignes)


# ============================================================================
# LES BRANCHES — aucune n'ouvre de successeur
# ============================================================================

def test_without_flat_proven_there_is_no_replay(prouve):
    """`FLAT_PROVEN` est la SEULE entrée. On fait tomber le verdict en
    retirant une lecture de clôture d'un répertoire réel."""
    chemin = Path(prouve["directory"]) / REC.RECOVERY_TRANSCRIPT
    lignes = T.read(chemin)["lines"]
    premier = min(l["seq"] for l in lignes if l.get("kind") == "call"
                  and l["verb"] == "userFillsByTime")
    C1B._rewrite(chemin, [l for l in lignes if l["seq"] < premier])

    rendu = _replay(prouve)

    assert rendu["state"] == FP.BLOCK_TERMINAL
    assert rendu.get("directory") is None
    assert not (Path(prouve["attempt_root"]) / "tentative-2").exists()


def test_the_verdict_is_never_supplied_by_the_caller(prouve):
    """Un verdict fourni serait une preuve que personne ne peut refaire —
    et l'appelant le plus motivé à le fournir est celui qui veut rejouer.
    La signature ne l'admet pas, et un test le tient."""
    import inspect
    parametres = set(inspect.signature(RP.replay).parameters)

    assert not parametres & {"state", "verdict", "flat_proven", "proven"}


def test_a_second_replay_does_not_create_a_second_successor(prouve):
    """L'idempotence. Deux appels ouvriraient sinon deux tentatives
    concurrentes sur le même run, avec deux jeux d'ordres vivants."""
    premier = _replay(prouve)
    lignes = len(_registry(prouve))

    second = _replay(prouve)

    assert second["attempt"] == premier["attempt"]
    assert len(_registry(prouve)) == lignes, "le registre a doublé"
    # Le répertoire du successeur n'est PAS créé d'avance : `Recorder` le
    # crée en écrivant son genesis, et un répertoire vide ferait croire à
    # une tentative ouverte là où rien n'a commencé.
    assert sorted(p.name for p in Path(prouve["attempt_root"]).iterdir()
                  if p.is_dir()) == ["tentative-1"]
    successeurs = [l["successor"] for l in _registry(prouve)
                   if l.get("status") == RP.BROKEN]
    assert successeurs == ["tentative-2"], "deux successeurs inscrits"


def test_nothing_to_replay_opens_nothing(tmp_path, prouve):
    """Répertoire absent : `NOT_RUN`, jamais un successeur."""
    rendu = RP.replay(directory=tmp_path / "vide",
                      attempt_root=tmp_path / "racine",
                      journal_path=prouve["journal"], probe=prouve["probe"])

    assert rendu["state"] != FP.FLAT_PROVEN
    assert not (tmp_path / "racine").exists()


def test_an_unreadable_attempt_identifier_opens_nothing(prouve, tmp_path):
    """Un identifiant non incrémentable ne se devine pas."""
    bizarre = Path(prouve["attempt_root"]) / "tentative-finale"
    bizarre.mkdir()
    for nom in ("transcript.jsonl", REC.RECOVERY_TRANSCRIPT):
        (bizarre / nom).write_bytes(
            (Path(prouve["directory"]) / nom).read_bytes())

    rendu = RP.replay(directory=bizarre,
                      attempt_root=prouve["attempt_root"],
                      journal_path=prouve["journal"], probe=prouve["probe"])

    assert rendu["state"] != FP.FLAT_PROVEN
    assert rendu.get("directory") is None


def test_no_successor_when_the_status_cannot_be_written(prouve, monkeypatch):
    """§6.2 appliquée au rejeu : la sonde n'agit pas là où elle ne peut pas
    témoigner. Le statut ne s'écrit pas, donc aucun successeur ne s'ouvre —
    sinon une tentative existerait sans que rien ne dise de quoi elle est
    la suite."""
    vraie = RP.write_durably

    def refuse(path, text, *, append=False):
        if Path(path).name == RP.STATUS:
            raise OSError("disque plein")
        return vraie(path, text, append=append)

    monkeypatch.setattr(RP, "write_durably", refuse)

    rendu = _replay(prouve)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert not (Path(prouve["attempt_root"]) / "tentative-2").exists()


# ============================================================================
# CE QUE LE REJEU NE FAIT PAS
# ============================================================================

def test_the_replay_opens_but_never_executes(prouve):
    """Il OUVRE la tentative ; il ne l'exécute pas. La doublure est
    l'oracle : aucun appel, aucun ordre. L'exécution reste `Pilot.run`, et
    une autorisation qu'un programme s'accorde lui-même n'en est plus une
    (dette D5)."""
    avant = len(prouve["double"].bodies), len(prouve["double"].orders)

    _replay(prouve)

    assert (len(prouve["double"].bodies),
            len(prouve["double"].orders)) == avant


def test_an_opened_successor_is_not_a_successful_one(prouve):
    """Une tentative ouverte n'est pas une tentative réussie. Le successeur
    n'a ni transcript ni verdict : le relire rend `ARMED`, jamais une
    réussite implicite."""
    rendu = _replay(prouve)

    relu = FP.verdict(directory=rendu["directory"],
                      journal_path=prouve["journal"],
                      plan=rendu["probe"].plan, probes_left=1)
    assert relu["state"] == FP.ARMED


def test_an_orphan_successor_directory_is_never_overwritten(prouve):
    """UN RÉPERTOIRE QUI EXISTE SANS ÊTRE INSCRIT N'EST PAS LE NÔTRE.

    Le cas est réel : une tentative ouverte puis interrompue avant que le
    registre ne la porte laisse un répertoire orphelin. Écrire par-dessus
    mélangerait deux tentatives dans un seul répertoire — le transcript de
    l'une chaînant sur le genesis de l'autre —, et le lecteur ne saurait
    plus laquelle il relit. Le rejeu refuse et le dit.
    """
    orphelin = Path(prouve["attempt_root"]) / "tentative-2"
    orphelin.mkdir(parents=True)
    (orphelin / "transcript.jsonl").write_text("{}\n", encoding="utf-8")

    rendu = _replay(prouve)

    assert rendu["state"] != FP.FLAT_PROVEN
    assert "existe déjà" in (rendu.get("why") or "")
    assert (orphelin / "transcript.jsonl").read_text(encoding="utf-8") \
        == "{}\n", "le répertoire orphelin a été touché"
    assert not (Path(prouve["directory"]) / RP.STATUS).exists(), \
        "un statut a été publié alors qu'aucun successeur ne s'ouvre"
