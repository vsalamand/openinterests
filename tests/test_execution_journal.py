"""LE JOURNAL — ce qui reste sur le disque quand le processus meurt.

Propriétés 1 et 2 du mandat de reconstruction (Vincent, 2026-09-02) :

  P1. Un plantage à chaque étape d'écriture conserve toujours le dernier
      préfixe durable du journal. La récupération ne détruit ni ne réécrit
      en place l'unique copie valide.
  P2. Après chaque préfixe d'une séquence, relecture et exécution
      produisent le même état.

CE QUI EST ASSERTÉ, ET CE QUI NE L'EST JAMAIS
----------------------------------------------
Ces tests n'ouvrent aucun fichier source, ne lisent aucun commentaire,
n'espionnent aucune fonction interne par son nom. Ils tuent le processus et
regardent les octets. L'oracle est la propriété — « le préfixe durable
survit » — jamais la forme du correctif qui la tient.

C'est la règle que la livraison rejetée n'a pas tenue : ses tests de reprise
énuméraient les surfaces qui venaient d'être corrigées, et la réparation non
atomique passait dessous sans faire tomber une seule ligne.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X   # noqa: E402
from tests.crash_harness import (crash_after,                 # noqa: E402
                                 every_crash_point)

BOUNDARY = 1788336000
CID = "0x0000000000000000000000000000dead"

#: Une séquence minuscule et légale : une intention, son accusé, son
#: exécution. Ce qu'elle décrit importe peu ici ; ce qui compte est
#: qu'elle fasse plusieurs lignes, donc plusieurs préfixes.
SEQUENCE = [
    {"event": "target", "cloid": CID, "coin": "BTC", "side": 1, "qty": 2.0,
     "boundary": BOUNDARY, "intent": "open", "reduce_only": False, "t": 1},
    # L'accusé porte l'`oid` : une réponse sans `oid` lisible n'est pas
    # un accusé (§2ter.2.2), et la relecture la refuse.
    {"event": "ack", "cloid": CID, "coin": "BTC", "oid": 77, "t": 2},
    {"event": "fill", "cloid": CID, "coin": "BTC", "qty": 1.0, "total": 2.0,
     "t": 3},
    {"event": "fill", "cloid": CID, "coin": "BTC", "qty": 1.0, "total": 2.0,
     "t": 4},
]


def _write_durably(path, records):
    """Écrit hors de toute fenêtre de panne : c'est l'état d'AVANT."""
    j = X.Journal(path)
    for r in records:
        j.append(dict(r))
    return j


def _entire_records(chunk: bytes) -> int:
    """Combien de lignes de tête sont syntaxiquement entières.

    Compté sur les octets, sans rien supposer du vocabulaire : c'est
    l'oracle de « ce que la coupe laisse réellement ».
    """
    n = 0
    for line in chunk.decode("utf-8", "replace").split("\n"):
        if not line.strip():
            continue
        try:
            json.loads(line)
        except ValueError:
            break
        n += 1
    return n


def _read_through_recovery(path, attempts=3):
    """Ce qu'un opérateur peut lire après une panne : relire, et si le
    journal refuse à cause d'une ligne torse, lancer la reprise et relire.

    La reprise a pu être tuée elle aussi — d'où plusieurs tentatives. Un
    journal qui exigerait un nombre non borné de reprises serait un journal
    qui ne converge pas, et l'assertion tomberait.
    """
    j = X.Journal(path)
    for _ in range(attempts):
        try:
            return j.read()
        except X.ExecutionRefusal:
            j.quarantine_torn_tail()
    return j.read()


# ============================================================ P1

def test_a_crash_at_any_point_of_an_append_keeps_the_durable_prefix(tmp_path):
    """LE PRÉFIXE DÉJÀ DURABLE NE SE PERD PAS.

    Deux lignes sont sur le disque. On ajoute la troisième et on tue à
    chaque opération d'écriture. Quoi qu'il arrive, la relecture rend les
    deux premières — ou les trois. Jamais moins, jamais une ligne
    inventée, jamais une ligne du milieu manquante.
    """
    before, added = SEQUENCE[:2], SEQUENCE[2]
    n_dirs = [0]

    def prepare():
        d = tmp_path / f"append-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        _write_durably(d / "orders.jsonl", before)
        return d

    def act(d):
        X.Journal(d / "orders.jsonl").append(dict(added))

    points = every_crash_point(prepare, act)
    assert len(points) > 1, "aucune écriture comptée — le harnais ne voit rien"
    for n, d, crashed in points:
        got = _read_through_recovery(d / "orders.jsonl")
        assert got in (before, before + [added]), (
            f"point de panne {n} : le journal rend {got}")


def test_no_prefix_of_the_bytes_makes_a_record_appear_or_vanish(tmp_path):
    """LA LIGNE TORSE EST LE CAS NORMAL D'UN ARRÊT BRUTAL.

    On prend les octets d'un journal complet et on coupe à CHAQUE position.
    Pour chaque coupe, deux choses sont interdites : rendre une ligne
    incomplète comme si elle était entière, et perdre en silence une ligne
    qui, elle, était complète.

    « COMPLÈTE » VEUT DIRE SYNTAXIQUEMENT ENTIÈRE, PAS TERMINÉE PAR UN SAUT
    DE LIGNE, et le sens de la sécurité l'impose : une intention dont tous
    les octets sont là mais dont le saut de ligne manque décrit un ordre
    peut-être parti. La garder BLOQUE le coin ; l'écarter ferait croire le
    coin libre et autoriserait un second envoi. Plus d'information est ici
    plus sûr.

    La sauter serait perdre exactement l'ordre dont on ignore le sort.
    """
    src = tmp_path / "full.jsonl"
    _write_durably(src, SEQUENCE)
    raw = src.read_bytes()

    for k in range(len(raw) + 1):
        d = tmp_path / f"cut-{k}"
        d.mkdir()
        p = d / "orders.jsonl"
        p.write_bytes(raw[:k])
        complete = _entire_records(raw[:k])
        try:
            got = X.Journal(p).read()
        except X.ExecutionRefusal:
            got = _read_through_recovery(p)
        assert got == SEQUENCE[:complete], (
            f"coupe à {k} octets : {len(got)} lignes rendues, "
            f"{complete} complètes sur le disque")


def test_a_crash_during_the_recovery_never_destroys_the_only_valid_copy(
        tmp_path):
    """LE TEST QUE LA LIVRAISON REJETÉE N'AVAIT PAS.

    Une reprise qui rouvre en écriture le fichier qui PORTE l'état le vide
    à l'ouverture. Une seconde panne à cet instant — le scénario même pour
    lequel la fonction existe — ne perd plus la ligne torse : elle perd
    tout l'historique.

    Ici la panne est provoquée à chaque opération de la reprise, et
    l'exigence est la même à chaque point : les lignes qui étaient durables
    avant le sont encore après.
    """
    durable = SEQUENCE[:3]
    torn = b'{"event": "fill", "cloid": "0x000'
    n_dirs = [0]

    def prepare():
        d = tmp_path / f"recover-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        p = d / "orders.jsonl"
        _write_durably(p, durable)
        with open(p, "ab") as fh:
            fh.write(torn)
        return d

    def act(d):
        X.Journal(d / "orders.jsonl").quarantine_torn_tail()

    points = every_crash_point(prepare, act)
    assert len(points) > 1, "la reprise n'écrit rien — le harnais ne voit rien"
    for n, d, crashed in points:
        got = _read_through_recovery(d / "orders.jsonl")
        assert got == durable, (
            f"point de panne {n} pendant la reprise : le journal rend "
            f"{len(got)} lignes au lieu de {len(durable)}")


def test_a_crash_during_the_recovery_always_leaves_the_prefix_on_disk(
        tmp_path):
    """LA VERSION LA PLUS DURE DE LA MÊME PROPRIÉTÉ : à chaque instant, un
    fichier du répertoire porte le préfixe durable.

    Le test précédent autorise la reprise à être relancée. Celui-ci
    n'autorise rien : il exige qu'AUCUN instant n'existe où les lignes
    durables ne sont nulle part. C'est la propriété que « ne détruit pas
    l'unique copie valide » énonce vraiment.
    """
    durable = SEQUENCE[:3]
    probe = tmp_path / "probe"
    probe.mkdir()
    _write_durably(probe / "orders.jsonl", durable)
    #: Les octets EXACTS du préfixe durable, tels que le journal les écrit.
    #: Les reconstruire à la main ferait dépendre le test d'une forme de
    #: sérialisation qu'il n'a pas à connaître.
    want = (probe / "orders.jsonl").read_bytes()
    torn = b'{"event": "fill", "cloid": "0x000'
    n_dirs = [0]

    def prepare():
        d = tmp_path / f"onDisk-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        p = d / "orders.jsonl"
        _write_durably(p, durable)
        with open(p, "ab") as fh:
            fh.write(torn)
        return d

    def act(d):
        X.Journal(d / "orders.jsonl").quarantine_torn_tail()

    for n, d, crashed in every_crash_point(prepare, act):
        holders = [f for f in sorted(d.iterdir())
                   if f.is_file() and want in f.read_bytes()]
        assert holders, (
            f"point de panne {n} : plus aucun fichier de {d.name} ne porte "
            f"les {len(durable)} lignes durables — "
            f"{[f.name for f in sorted(d.iterdir())]}")


def test_a_torn_tail_makes_the_read_refuse_instead_of_shrugging(tmp_path):
    """SAUTER SILENCIEUSEMENT ET METTRE DE CÔTÉ NE SE VALENT PAS.

    Les deux rendent les mêmes lignes. Mais sauter perd la fin illisible
    pour toujours et ne prévient personne, alors qu'elle décrit justement
    l'ordre dont l'issue est inconnue. La relecture doit REFUSER : c'est le
    seul moment où quelqu'un apprend qu'il faut réconcilier.

    (Mutation P2 « une ligne illisible est sautée » — elle a survécu à la
    première campagne, parce que les lignes rendues étaient les mêmes.)
    """
    p = tmp_path / "shrug.jsonl"
    _write_durably(p, SEQUENCE[:2])
    with open(p, "a", encoding="utf-8") as fh:
        fh.write('{"event": "fill", "cloid": "0xbe')
    with pytest.raises(X.ExecutionRefusal):
        X.Journal(p).read()


def test_the_torn_line_is_kept_aside_and_not_thrown_away(tmp_path):
    """Elle décrit un ordre dont l'issue est inconnue : c'est ce qu'il faut
    donner à la réconciliation, et jamais ce qu'il faut effacer."""
    p = tmp_path / "orders.jsonl"
    _write_durably(p, SEQUENCE[:2])
    torn = '{"event": "fill", "cloid": "0xbeef'
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(torn)

    out = X.Journal(p).quarantine_torn_tail()
    assert out is not None
    kept = [f for f in tmp_path.iterdir()
            if f.is_file() and f != p and torn in f.read_text(encoding="utf-8")]
    assert kept, "la ligne torse a disparu du disque"
    assert X.Journal(p).read() == SEQUENCE[:2]


def test_an_order_that_appears_without_an_intention_is_refused(tmp_path):
    """L'INTENTION S'ÉCRIT AVANT L'APPEL RÉSEAU, et la relecture le tient.

    Un ordre qui apparaît déjà accusé signifie qu'une ligne manque, ou que
    quelqu'un a court-circuité le journal. Dans les deux cas on ne sait pas
    ce qui a été demandé — et agir sans le savoir est la seule erreur qui
    coûte du capital.
    """
    p = tmp_path / "orphan.jsonl"
    X.Journal(p).append({"event": "ack", "cloid": CID, "coin": "BTC",
                         "oid": 77})
    with pytest.raises(X.ExecutionRefusal):
        X.rebuild(X.Journal(p).read())


def test_the_recovery_of_an_intact_journal_changes_nothing(tmp_path):
    """Une reprise qui n'a rien à reprendre ne doit rien toucher : sinon
    chaque démarrage réécrit le fichier qui porte l'état, et le risque du
    test précédent revient à chaque lancement."""
    p = tmp_path / "orders.jsonl"
    _write_durably(p, SEQUENCE)
    before = p.read_bytes()
    assert X.Journal(p).quarantine_torn_tail() is None
    assert p.read_bytes() == before


# ============================================================ P2

def test_an_event_the_rebuild_does_not_know_is_refused_when_written(tmp_path):
    """Un événement que la relecture ignorerait disparaît de l'état — et
    l'état décide d'engager du capital. Le vocabulaire est fermé aux deux
    bouts : refusé à l'écriture, refusé à la relecture."""
    p = tmp_path / "orders.jsonl"
    j = X.Journal(p)
    with pytest.raises(X.ExecutionRefusal):
        j.append({"event": "trouvaille", "cloid": CID, "coin": "BTC"})
    assert not p.exists() or p.read_bytes() == b""

    p2 = tmp_path / "hand.jsonl"
    p2.write_text(json.dumps({"event": "trouvaille", "cloid": CID}) + "\n",
                  encoding="utf-8")
    with pytest.raises(X.ExecutionRefusal):
        X.rebuild(X.Journal(p2).read())


def test_no_prefix_of_a_journal_undoes_a_fact_an_earlier_prefix_had(tmp_path):
    """LA RELECTURE NE REVIENT JAMAIS EN ARRIÈRE.

    Sur tous les préfixes d'une séquence, deux quantités ne décroissent
    jamais : les ordres connus, et la quantité exécutée de chacun. Un
    préfixe plus long qui en saurait MOINS serait une relecture qui dépend
    d'autre chose que des lignes — un souvenir, un ordre d'itération, un
    défaut de valeur.
    """
    p = tmp_path / "orders.jsonl"
    _write_durably(p, SEQUENCE)
    lines = X.Journal(p).read()

    seen: dict = {}
    for k in range(len(lines) + 1):
        orders = X.rebuild(lines[:k])
        for cid, o in seen.items():
            assert cid in orders, f"préfixe {k} : {cid} a disparu"
            assert orders[cid]["filled"] >= o["filled"], (
                f"préfixe {k} : la quantité exécutée de {cid} a diminué")
        seen = {c: dict(o) for c, o in orders.items()}


def test_the_state_is_read_from_the_file_and_not_from_the_writer(tmp_path):
    """Un journal relu par un objet neuf, dans un processus qui n'a rien
    écrit, rend le même état. C'est le redémarrage."""
    p = tmp_path / "orders.jsonl"
    writer = X.Journal(p)
    for r in SEQUENCE:
        writer.append(dict(r))
    assert X.rebuild(X.Journal(p).read()) == X.rebuild(writer.read())


# =========================================== le harnais lui-même

def test_the_harness_counts_a_truncation_opened_through_os_open(tmp_path):
    """`open(chemin, "w")` N'EST PAS LE SEUL CHEMIN VERS UNE TRONCATURE.

    `os.open(..., O_TRUNC)` vide le fichier tout aussi complètement, et à
    la même instruction. Un harnais qui ne compte que le premier prétend
    couvrir « le point qui décide » sans le couvrir : la campagne
    passerait au vert sans avoir jamais tué le processus à l'instant
    qu'elle annonce viser.
    """
    victim = tmp_path / "cible.txt"
    victim.write_text("l'état qui compte", encoding="utf-8")
    with crash_after(10 ** 6, root=tmp_path) as counter:
        os.close(os.open(str(victim), os.O_WRONLY | os.O_TRUNC))
    assert any("troncature" in op for op in counter.log), counter.log


def test_the_harness_refuses_a_campaign_that_exercised_nothing(tmp_path):
    """UNE BOUCLE D'INJECTION QUI NE TUE JAMAIS EST UN VERT PAR ABSENCE.

    Si l'action ne touche pas le disque, la campagne rend un seul point —
    l'exécution complète — et la boucle qui l'itère ne vérifie rien tout en
    passant. Le refus vit dans le HARNAIS, pas dans chaque appelant : une
    garde qu'il faut penser à écrire est une garde qu'on oublie, et elle a
    déjà été oubliée une fois dans cette livraison.
    """
    with pytest.raises(AssertionError):
        every_crash_point(lambda: tmp_path, lambda work: None)


# ================================= la durabilité de l'entrée de répertoire

def test_creating_a_journal_makes_its_directory_entry_durable(tmp_path):
    """`fsync` SUR LE FICHIER NE SUFFIT PAS QUAND LE FICHIER EST NEUF.

    `fsync(fd)` rend durables les données et l'inode, PAS l'entrée du
    répertoire qui pointe vers un fichier nouvellement créé. Un plantage
    juste après le tout premier ajout peut donc faire disparaître le
    journal entier, alors que l'ajout a rendu la main normalement — au
    redémarrage d'un VPS remis à zéro, c'est-à-dire exactement quand le
    journal porte ce qu'on ignore.
    """
    with crash_after(10 ** 6, root=tmp_path) as counter:
        X.Journal(tmp_path / "neuf" / "orders.jsonl").append(dict(SEQUENCE[0]))
    assert "fsync(répertoire)" in counter.log, counter.log


def test_the_same_durability_covers_appending_setting_aside_and_replacing(
        tmp_path):
    """UNE SEULE GARANTIE, LES TROIS CHEMINS.

    La même vérité — une écriture n'est durable que si l'entrée qui la
    référence l'est aussi — était tenue à la reprise et pas à l'ajout,
    alors que l'ajout tourne à chaque ordre et la reprise seulement après
    un plantage. La même vérité traitée à deux endroits différemment est la
    forme de défaut que ce projet paie en boucle.
    """
    seen = {}
    for name, act in (
            ("ajout", lambda p: X.Journal(p).append(dict(SEQUENCE[0]))),
            ("quarantaine", _torn_then_recover)):
        work = tmp_path / name
        work.mkdir()
        with crash_after(10 ** 6, root=work) as counter:
            act(work / "orders.jsonl")
        seen[name] = [op for op in counter.log if "répertoire" in op]
    for name, syncs in seen.items():
        assert syncs, f"{name} ne rend durable aucune entrée de répertoire"


def _torn_then_recover(path):
    journal = X.Journal(path)
    for record in SEQUENCE[:2]:
        journal.append(dict(record))
    with open(path, "a", encoding="utf-8") as fh:
        fh.write('{"event": "fill", "cloid": "0xbe')
    journal.quarantine_torn_tail()


def test_a_crash_at_any_point_of_the_very_first_append_keeps_the_journal(
        tmp_path):
    """LE JOURNAL NEUF EST LE CAS LE PLUS EXPOSÉ : rien n'existe encore, et
    tout ce qui existe après dépend de cette première écriture."""
    n_dirs = [0]

    def prepare():
        d = tmp_path / f"first-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        return d

    def act(d):
        X.Journal(d / "neuf" / "orders.jsonl").append(dict(SEQUENCE[0]))

    for n, d, crashed in every_crash_point(prepare, act):
        got = _read_through_recovery(d / "neuf" / "orders.jsonl")
        assert got in ([], [SEQUENCE[0]]), (
            f"point de panne {n} : le journal neuf rend {got}")
