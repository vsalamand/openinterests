"""LES SIX FRONTIÈRES D'EXPOSITION — rejouées sous panne, une à une.

`MACHINE-V2.md` §2quater.2.8. Le critère d'acceptation du lot L2 est écrit
en une phrase, et ce fichier est cette phrase :

    chacune finit en RÉCONCILIÉ ou en BLOCK, jamais en « plat » présumé ;
    absent / illisible / tronqué = ARMÉ.

CE QUE LA CAMPAGNE MESURE, ET CE QU'ELLE NE MESURE PAS
-------------------------------------------------------
Elle tue le processus à chaque opération disque, redémarre sur le même
fichier, et regarde ce que la machine conclut. Elle ne mesure PAS le
comportement du vrai exchange : ce sont les sondes de classe C, et c'est
L3. Ici l'exchange est une doublure qui porte LA VÉRITÉ — ce qu'il détient
vraiment — pendant que la machine, elle, n'a que son journal.

C'est le point : la panne coupe le lien entre les deux, et la seule
question est de savoir si la machine ment ensuite.

LA LIMITE, REPRISE COMME FAIT (#409)
-------------------------------------
Si le processus meurt avec une position ouverte, AUCUN composant ne détecte
l'expiration. La chaîne est : stop posé chez l'exchange → battement périmé
→ coupe-circuit armé → réconciliation au redémarrage. Un fail-safe à la
reprise, pas une surveillance proactive — et ces tests éprouvent la
reprise, pas une vigilance qui n'existe pas.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import safety as S           # noqa: E402
from tests.crash_harness import every_crash_point                # noqa: E402
from tests.test_safety import Clock, FakeExchange                # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
COIN = "BTC"


def _truth(*, net=0.0, filled=None, status=None, cloid=None, oid=7001):
    """L'exchange tel qu'il est VRAIMENT après la panne — pas tel que le
    journal l'imagine."""
    x = FakeExchange()
    #: Les `oid` d'après la panne ne rejouent JAMAIS ceux d'avant : deux
    #: intentions sous la même identité d'exchange sont refusées par le
    #: noyau, et une doublure qui les recycle testerait ce refus-là au lieu
    #: de la frontière.
    x.next_oid = oid + 1_000
    if net:
        x.positions = [{"coin": COIN, "net": net}]
    if filled and cloid:
        x.oids[cloid] = oid
        x.fills = [{"oid": oid, "coin": COIN, "qty": abs(filled)}]
    if status and cloid:
        x.oids.setdefault(cloid, oid)
        x.statuses[cloid] = {"outcome": "accepted", "status": status,
                             "oid": oid}
    return x


def _in_service(directory, exchange):
    """Un exécuteur MIS EN SERVICE, explicitement — le coupe-circuit est
    armé par défaut, et ces frontières-ci portent sur ce qui se passe
    APRÈS la mise en service."""
    journal = X.Journal(directory / "orders.jsonl")
    journal.append({"event": "unblock", "why": "mise en service (test)",
                    "candidate": CAND})
    return X.Executor(journal, exchange, candidate=CAND)


def _restart(directory, exchange, clock=None):
    return S.Safety(
        X.Executor(X.Journal(directory / "orders.jsonl"), exchange,
                   candidate=CAND),
        cadence_s=60.0, now=clock or Clock())


def _survives(directory, exchange, label):
    """L'INVARIANT DE TOUTE FRONTIÈRE, et il n'en existe qu'un.

    Au redémarrage : la fin de fichier illisible est mise de côté, le
    coupe-circuit est armé avant toute action, et la mise à plat ne déclare
    `flat` QUE si l'exchange ne montre plus rien et qu'aucune intention non
    reduce-only ne reste potentiellement vivante. Sinon : BLOCK maintenu.
    """
    guard = _restart(directory, exchange)
    guard.executor.journal.quarantine_torn_tail()

    guard.recover()
    assert guard.armed() is True, f"{label} : reprise non armée"

    report = guard.flatten(why=label)
    assert report["armed"] is True, f"{label} : coupe-circuit levé"
    if report["flat"]:
        assert not report["still_live"], (
            f"{label} : « plat » déclaré avec {report['still_live']} "
            "potentiellement vivant")
        assert not [p for p in exchange.positions
                    if abs(p["net"]) > 1e-12], (
            f"{label} : « plat » déclaré alors que l'exchange porte "
            f"{exchange.positions}")
    return report


# ============================================================================
# F1 · fill avant accusé — la réponse se perd, l'ordre vit
# ============================================================================

def test_f1_a_fill_before_the_acknowledgement_never_ends_in_a_believed_flat(
        tmp_path):
    """F1 — l'envoi part, l'exchange accepte et exécute, la réponse se
    perd. Le journal ne porte que l'intention ; l'exposition, elle, existe.

    L'issue admissible est UNE seule : coin bloqué jusqu'à réconciliation.
    Jamais « plat ».
    """
    made, n = {}, [0]

    def prepare():
        d = tmp_path / f"f1-{n[0]}"
        n[0] += 1
        d.mkdir()
        return d

    def act(d):
        x = FakeExchange()
        x.place_outcome = "unknown"           # la réponse se perd
        made[d] = x
        e = _in_service(d, x)
        try:
            e.open_position(coin=COIN, side=1, qty=1.0, boundary=BOUNDARY)
        except X.ExecutionRefusal:
            pass

    points = every_crash_point(prepare, act)
    cloid = X.client_id(CAND, COIN, BOUNDARY, "open")
    assert any(made[d].placed for _n, d, _c in points), (
        "aucun point de panne n'a laissé partir l'ordre : la frontière "
        "n'est pas exercée, et la campagne passerait à vide")
    for point, d, _crashed in points:
        sent = bool(made[d].placed)
        # L'exchange détient la vérité : si l'ordre est parti, il est rempli.
        truth = _truth(net=1.0 if sent else 0.0, filled=1.0 if sent else None,
                       status="filled" if sent else None, cloid=cloid)
        report = _survives(d, truth, f"F1 point {point}")
        if sent:
            assert report["flat"] is False, (
                f"F1 point {point} : plat présumé sur une position réelle")


# ============================================================================
# F2 · crash après fill, avant l'écriture de l'accusé
# ============================================================================

def test_f2_a_crash_before_the_acknowledgement_is_written_stays_undetermined(
        tmp_path):
    """F2 — l'exchange a exécuté, et le processus meurt avant d'écrire
    l'accusé. Le journal ne connaîtra jamais l'`oid` par lui-même : il
    faudra le retrouver par `orderStatus(cloid)`."""
    made, n = {}, [0]

    def prepare():
        d = tmp_path / f"f2-{n[0]}"
        n[0] += 1
        d.mkdir()
        return d

    def act(d):
        x = FakeExchange()
        x.place_filled = 1.0                  # exécuté dans la réponse même
        made[d] = x
        e = _in_service(d, x)
        e.open_position(coin=COIN, side=1, qty=1.0, boundary=BOUNDARY)

    points = every_crash_point(prepare, act)
    cloid = X.client_id(CAND, COIN, BOUNDARY, "open")
    assert any(made[d].placed for _n, d, _c in points), (
        "aucun point de panne n'a laissé partir l'ordre : la frontière "
        "n'est pas exercée, et la campagne passerait à vide")
    for point, d, _crashed in points:
        sent = bool(made[d].placed)
        truth = _truth(net=1.0 if sent else 0.0, filled=1.0 if sent else None,
                       status="filled" if sent else None, cloid=cloid)
        report = _survives(d, truth, f"F2 point {point}")
        if sent:
            assert report["flat"] is False


# ============================================================================
# F3 · crash après accusé, avant l'envoi du stop
# ============================================================================

def test_f3_a_position_found_without_a_stop_is_never_presumed_protected(
        tmp_path):
    """F3 — l'ouverture est accusée et exécutée, le processus meurt AVANT
    d'envoyer le stop. Au redémarrage, aucun stop n'est journalisé : la
    position est nue, et la machine doit le dire."""
    d = tmp_path / "f3"
    d.mkdir()
    x = FakeExchange()
    x.place_filled = 2.0
    e = _in_service(d, x)
    cloid = e.open_position(coin=COIN, side=1, qty=2.0,
                            boundary=BOUNDARY)["cloid"]

    truth = _truth(net=2.0, filled=2.0, status="filled", cloid=cloid,
                   oid=x.oids[cloid])
    guard = _restart(d, truth)
    report = guard.recover()

    assert report["protected"] == [], "un stop absent a été présumé en place"
    assert COIN in report["unprotected"]
    assert guard.armed() is True


# ============================================================================
# F4 · stop envoyé sans réponse — la protection est INDÉTERMINÉE
# ============================================================================

def test_f4_a_stop_without_an_answer_ends_flat_and_blocked_after_a_cadence(
        tmp_path):
    """F4 — le stop part, aucune réponse. La protection n'est ni établie ni
    exclue. Au-delà d'une cadence : **flat + BLOCK** — on sort plutôt que
    de rester exposé sans stop, et l'inventaire *(b)* contient l'intention
    de stop, neutralisée en *(c)*."""
    d = tmp_path / "f4"
    d.mkdir()
    x = FakeExchange()
    x.place_filled = 2.0
    e = _in_service(d, x)
    opened = e.open_position(coin=COIN, side=1, qty=2.0,
                             boundary=BOUNDARY)["cloid"]
    x.place_filled = None
    x.positions = [{"coin": COIN, "net": 2.0}]
    x.says(opened, "filled")
    x.fills = [{"oid": x.oids[opened], "coin": COIN, "qty": 2.0}]

    x.place_outcome = "unknown"               # le stop part sans réponse
    with pytest.raises(X.ExecutionRefusal):
        e.protect(coin=COIN, boundary=BOUNDARY, trigger_px=50000.0)
    x.place_outcome = "accepted"

    clock = Clock()
    guard = S.Safety(e, cadence_s=60.0, now=clock)
    assert guard.watch()["flattened"] is False
    clock.tick(61.0)
    assert guard.watch()["flattened"] is True
    assert guard.armed() is True


# ============================================================================
# F5 · stop rejeté — une re-pose, puis flat + BLOCK
# ============================================================================

def test_f5_a_stop_the_exchange_refuses_twice_ends_flat_and_blocked(tmp_path):
    """F5 — le stop est REJETÉ : fait positif, connu, et la position est nue
    et le sait. « Une re-pose à la cadence suivante ; second rejet → flat +
    BLOCK. »"""
    d = tmp_path / "f5"
    d.mkdir()
    x = FakeExchange()
    x.place_filled = 2.0
    e = _in_service(d, x)
    opened = e.open_position(coin=COIN, side=1, qty=2.0,
                             boundary=BOUNDARY)["cloid"]
    x.place_filled = None
    x.positions = [{"coin": COIN, "net": 2.0}]
    x.says(opened, "filled")
    x.fills = [{"oid": x.oids[opened], "coin": COIN, "qty": 2.0}]

    clock = Clock()
    guard = S.Safety(e, cadence_s=60.0, now=clock)
    x.place_outcome = "rejected"
    first = e.protect(coin=COIN, boundary=BOUNDARY, trigger_px=50000.0)
    assert first["outcome"] == "rejected"
    assert e.unprotected() == [COIN], "un stop refusé a éteint l'alerte"

    assert guard.watch()["flattened"] is False        # la re-pose a sa chance
    clock.tick(61.0)
    assert guard.watch()["flattened"] is True
    assert guard.armed() is True


# ============================================================================
# F6 · fill partiel puis crash — le reste peut encore vivre
# ============================================================================

def test_f6_a_partial_fill_then_a_crash_never_ends_in_a_believed_flat(
        tmp_path):
    """F6 — une partie est exécutée, le reste est peut-être encore vivant.
    « Le reste est un ordre potentiellement vivant : `cancelByCloid` puis
    réconciliation *(d)*. » Une position partielle EST une position."""
    made, n = {}, [0]

    def prepare():
        d = tmp_path / f"f6-{n[0]}"
        n[0] += 1
        d.mkdir()
        return d

    def act(d):
        x = FakeExchange()
        x.place_filled = 1.0                  # 1 sur 3
        made[d] = x
        e = _in_service(d, x)
        e.open_position(coin=COIN, side=1, qty=3.0, boundary=BOUNDARY)

    points = every_crash_point(prepare, act)
    cloid = X.client_id(CAND, COIN, BOUNDARY, "open")
    assert any(made[d].placed for _n, d, _c in points), (
        "aucun point de panne n'a laissé partir l'ordre : la frontière "
        "n'est pas exercée, et la campagne passerait à vide")
    for point, d, _crashed in points:
        sent = bool(made[d].placed)
        # Le reste est encore ouvert chez l'exchange : `open`, pas terminal.
        truth = _truth(net=1.0 if sent else 0.0, filled=1.0 if sent else None,
                       status="open" if sent else None, cloid=cloid)
        if sent:
            truth.open_rows = [{"oid": truth.oids[cloid], "coin": COIN,
                                "qty": 2.0}]
        report = _survives(d, truth, f"F6 point {point}")
        if sent:
            assert report["flat"] is False, (
                f"F6 point {point} : plat présumé sur un partiel")
            assert cloid in report["still_live"]


# ============================================================================
# Absent / illisible / tronqué = ARMÉ
# ============================================================================

@pytest.mark.parametrize("tail", [
    '{"event": "target", "cloid": "0x1", "coin": "BTC", "side": 1,',
    '{"event": "ack", "cloid": "0x1", "coin"',
    "{",
])
def test_a_torn_journal_leaves_the_machine_armed_before_anything_else(
        tmp_path, tail):
    """« Absent / illisible / tronqué = armé. » Une fin de fichier illisible
    décrit justement l'ordre dont l'issue est inconnue : tant qu'elle n'est
    pas mise de côté et réconciliée, la machine reste bloquée — et le garde
    de *(a)* empêche toute exposition nouvelle."""
    d = tmp_path / "torn"
    d.mkdir()
    path = d / "orders.jsonl"
    path.write_text(
        '{"event": "target", "cloid": "0x0", "coin": "BTC", "side": 1, '
        '"qty": 1.0, "boundary": 1, "intent": "open", "reduce_only": false}\n'
        + tail, encoding="utf-8")

    x = FakeExchange()
    guard = _restart(d, x)
    assert guard.armed() is True

    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        guard.executor.open_position(coin=COIN, side=1, qty=1.0,
                                     boundary=BOUNDARY)
    assert len(x.placed) == sent, "un ordre est parti sur un journal illisible"
