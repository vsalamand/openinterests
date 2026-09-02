"""L'EXÉCUTEUR HYPERLIQUID — les pannes, provoquées une par une.

`ROADMAP-V5.2.md` étape F et `MACHINE-V2.md` §S3.6 (préconditions V5.2
§12.1) exigent que l'exécuteur survive à des situations précises avant
qu'un centime réel bouge : redémarrage avec position ouverte, `UNKNOWN`
reconstruit, retrait refusé par l'agent wallet, 7 jours de testnet sans
intervention.

CE QUE CES TESTS CHERCHENT
--------------------------
Une seule erreur coûte de l'argent réel : croire plat ce qui ne l'est pas.
Tout le reste — un ordre rejeté, un doublon refusé, un stop replacé — se
rattrape. Chaque test ci-dessous provoque donc une panne et vérifie que
l'exécuteur s'arrête plutôt que de supposer.

Aucun réseau, aucune clé, aucun argent : le transport est un faux
exchange qu'on peut casser à volonté. C'est la seule façon de prouver un
comportement de panne — un exécuteur soudé à un vrai exchange n'est testé
que le jour où il est trop tard.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import executor as E   # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000


class FakeExchange(E.Exchange):
    """Un exchange qu'on peut casser. Chaque drapeau reproduit une panne
    réelle : le réseau qui ne répond pas, l'exchange qui refuse, l'ordre
    qui n'existe plus, la position qui ne correspond pas."""

    def __init__(self):
        self.placed, self.open, self.pos = [], {}, {}
        self.fail_place = False
        self.reject = False
        self.fail_query = False

    def place(self, order):
        self.placed.append(order)
        if self.fail_place:
            raise TimeoutError("pas de réponse")
        if self.reject:
            return {"status": "rejected", "why": "insufficient margin"}
        self.open[order["cloid"]] = order
        return {"status": "ok", "oid": len(self.placed)}

    def cancel(self, cid):
        self.open.pop(cid, None)
        return {"status": "ok"}

    def open_orders(self):
        if self.fail_query:
            raise ConnectionError("exchange injoignable")
        return list(self.open.values())

    def positions(self):
        if self.fail_query:
            raise ConnectionError("exchange injoignable")
        return [{"coin": c, "sz": s} for c, s in self.pos.items()]

    def fills(self, since):
        return []


@pytest.fixture
def ex(tmp_path):
    j = E.Journal(tmp_path / "orders.jsonl")
    x = FakeExchange()
    return E.Executor(j, x, candidate=CAND), x, j


# ------------------------------------------------- la machine à états

def test_every_state_has_declared_transitions():
    """Fail-closed : ce qui n'est pas écrit est refusé, pas toléré."""
    assert set(E.TRANSITIONS) == set(E.STATES)
    for src, dsts in E.TRANSITIONS.items():
        for d in dsts:
            assert d in E.STATES, (src, d)


def test_UNKNOWN_is_reachable_from_every_non_terminal_state():
    """N'importe quel appel réseau peut ne pas répondre — depuis n'importe
    quel état où un ordre attend encore quelque chose."""
    for s in (E.INTENT, E.SUBMITTED, E.PARTIAL, E.FILLED, E.CANCELLED):
        assert E.UNKNOWN in E.TRANSITIONS[s], s


def test_UNKNOWN_is_left_ONLY_by_reconciliation():
    """Il n'expire pas, il ne se présume pas résolu. Les seules sorties
    sont des états qu'une réponse de l'exchange peut établir."""
    assert E.SUBMITTED not in E.TRANSITIONS[E.UNKNOWN]
    assert set(E.TRANSITIONS[E.UNKNOWN]) == {
        E.PARTIAL, E.FILLED, E.CANCELLED, E.REJECTED, E.RECONCILED}


def test_RECONCILED_is_terminal():
    assert E.TRANSITIONS[E.RECONCILED] == ()


def test_an_illegal_transition_in_the_journal_RAISES(tmp_path):
    """Un journal qui décrit une trajectoire impossible décrit un état qui
    n'a jamais existé. Agir dessus serait pire que s'arrêter."""
    cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
    lines = [{"event": "intent", "cloid": cid, "coin": "BTC", "side": 1,
              "sz": 1.0, "t": 1},
             {"event": "ack", "cloid": cid, "coin": "BTC", "t": 2},
             {"event": "fill", "cloid": cid, "coin": "BTC",
              "filled_sz": 1.0, "total_sz": 1.0, "t": 3},
             {"event": "ack", "cloid": cid, "coin": "BTC", "t": 4}]
    with pytest.raises(E.ExecutorRefusal, match="ILLÉGALE"):
        E.replay(lines)


def test_an_order_that_appears_without_an_intent_RAISES():
    """L'intention s'écrit AVANT l'appel réseau. Un ordre qui apparaît
    déjà envoyé signifie qu'une ligne manque ou que quelqu'un a
    court-circuité le journal : dans les deux cas on ne sait pas ce qu'on
    a demandé."""
    with pytest.raises(E.ExecutorRefusal, match="sans intention"):
        E.replay([{"event": "ack", "cloid": "0xdead", "coin": "BTC",
                   "t": 1}])


# --------------------------------------- UNKNOWN n'est jamais FLAT

def test_a_crash_between_the_journal_and_the_network_leaves_INTENT(ex):
    """LE TEST QUI JUSTIFIE L'ORDRE D'ÉCRITURE. L'intention est sur disque
    avant l'envoi ; si le processus meurt là, le rejeu la retrouve et le
    coin reste bloqué. Écrire après l'envoi perdrait exactement les ordres
    qu'on a le plus besoin de retrouver."""
    _, _, j = ex
    cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
    j.append({"event": "intent", "cloid": cid, "coin": "BTC", "side": 1,
              "sz": 1.0, "boundary": BOUNDARY})
    orders = E.replay(j.read())
    assert orders[cid]["state"] == E.INTENT
    assert E.blocked_coins(orders) == ["BTC"]


def test_a_send_without_an_answer_becomes_UNKNOWN_not_nothing(ex):
    """Un timeout ne dit RIEN sur l'ordre : il peut être arrivé, avoir été
    accepté, et la réponse s'être perdue."""
    e, x, _ = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal, match="INDÉTERMINÉ"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    orders = e.state()
    assert list(orders.values())[0]["state"] == E.UNKNOWN
    assert E.unknown_orders(orders)


def test_an_UNKNOWN_order_BLOCKS_every_new_intent_on_that_coin(ex):
    """Travailler par-dessus une incertitude construit deux positions là
    où on en croit une."""
    e, x, _ = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.fail_place = False
    with pytest.raises(E.ExecutorRefusal, match="INDÉTERMINÉ"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY + 14400)


@pytest.mark.parametrize("unknown_first", [True, False])
def test_an_unknown_coin_is_UNKNOWN_in_the_book_whatever_else_is_clear(
        tmp_path, unknown_first):
    """`UNKNOWN` gagne toujours : un coin qui porte le moindre ordre
    indéterminé est indéterminé, même si d'autres ordres du même coin sont
    parfaitement clairs.

    LES DEUX ORDRES D'ITÉRATION SONT TESTÉS, et ce n'est pas du zèle : une
    mutation qui supprimait la protection « un ordre clair ne réécrit pas
    un INDÉTERMINÉ déjà posé » a survécu à la première version de ce test,
    qui plaçait toujours l'indéterminé en dernier. Le rejeu lit le journal
    dans l'ordre du fichier, et rien ne garantit lequel des deux arrive en
    premier."""
    j = E.Journal(tmp_path / "orders.jsonl")
    a = E.cloid(CAND, "BTC", BOUNDARY, "open")
    b = E.cloid(CAND, "BTC", BOUNDARY + 14400, "open")
    clear, murky = (b, a) if unknown_first else (a, b)
    for cid, sz in ((a, 1.0), (b, 2.0)):
        j.append({"event": "intent", "cloid": cid, "coin": "BTC", "side": 1,
                  "sz": sz, "boundary": BOUNDARY})
        j.append({"event": "ack", "cloid": cid, "coin": "BTC"})
    j.append({"event": "unknown", "cloid": murky, "coin": "BTC",
              "why": "test"})
    j.append({"event": "fill", "cloid": clear, "coin": "BTC",
              "filled_sz": 1.0, "total_sz": 1.0})
    assert E.position_book(E.replay(j.read()))["BTC"] == E.UNKNOWN


def test_a_truncated_journal_line_RAISES_instead_of_being_skipped(tmp_path):
    """Une ligne tronquée est le cas NORMAL d'un arrêt brutal — le
    processus est mort en écrivant. La sauter, c'est perdre exactement
    l'ordre dont on ignore le sort."""
    p = tmp_path / "orders.jsonl"
    cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
    p.write_text(json.dumps({"event": "intent", "cloid": cid, "coin": "BTC",
                             "side": 1, "sz": 1.0, "t": 1}) + "\n"
                 + '{"event": "ack", "cloid": "0xab', encoding="utf-8")
    with pytest.raises(E.ExecutorRefusal, match="illisible"):
        E.Journal(p).read()


# ------------------------------------------------ doublon et réessai

def test_the_client_id_is_derived_so_a_retry_is_the_SAME_order():
    """Un identifiant tiré au sort par tentative ferait de chaque timeout
    réseau un doublon possible, et la seule protection serait que
    l'appelant pense à ne pas réessayer."""
    a = E.cloid(CAND, "BTC", BOUNDARY, "open")
    b = E.cloid(CAND, "BTC", BOUNDARY, "open")
    assert a == b and a.startswith("0x") and len(a) == 34
    assert E.cloid(CAND, "BTC", BOUNDARY, "close") != a
    assert E.cloid(CAND, "ETH", BOUNDARY, "open") != a


def test_a_resend_from_UNKNOWN_is_refused_and_says_to_reconcile(ex):
    """L'IDEMPOTENCE VIT DANS L'IDENTIFIANT, PAS DANS LE RENVOI.

    Un envoi sans réponse laisse l'ordre INDÉTERMINÉ, et le module tient
    depuis le début que l'indéterminé ne se quitte QUE par réconciliation.
    Le renvoyer directement écrirait `UNKNOWN -> SUBMITTED`, illégal — une
    des dix-huit écritures que le garde d'écriture ferme désormais.

    Le test précédent affirmait le contraire : il renvoyait depuis
    INDÉTERMINÉ et vérifiait que l'identifiant était le même. Il encodait
    un comportement que la machine à états n'autorise pas, et qui aurait
    rendu le journal irrejouable."""
    e, x, _ = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal, match="INDÉTERMINÉ"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.fail_place = False
    with pytest.raises(E.ExecutorRefusal, match="réconciliation"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)


def test_NO_resend_is_permitted_without_reconciling_first(ex):
    """LE DOUBLE ORDRE, FERMÉ PAR CONSTRUCTION.

    Renvoyer depuis SUBMITTED reposait sur une propriété NON DÉMONTRÉE :
    que l'exchange déduplique deux ordres au même `cloid`. Si ce n'est pas
    le cas, un ordre déjà accepté part une seconde fois — un double ordre,
    avec du capital réel en face.

    Un exécuteur ne s'appuie pas sur une propriété d'exchange qu'il n'a pas
    vérifiée. La réconciliation, elle, rend une information vraie."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1
    with pytest.raises(E.ExecutorRefusal, match="réconciliation"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1, "un second ordre est parti"


def test_the_derived_id_still_lets_reconciliation_find_the_order(ex):
    """Ce que le `cloid` dérivé garde : retrouver l'ordre même quand
    l'accusé s'est perdu. On n'en dépend plus pour la déduplication, on
    s'en sert pour l'identification."""
    e, x, _ = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    sent = x.placed[0]["cloid"]
    assert sent == E.cloid(CAND, "BTC", BOUNDARY, "open")
    x.fail_place = False
    x.open = {sent: {"cloid": sent, "coin": "BTC", "sz": 1.0}}
    e.reconcile()                       # l'ordre est retrouvé par son id
    assert e.state()[sent]["state"] == E.UNKNOWN   # toujours en vol


def test_a_reconciled_never_landed_order_is_NOT_retried(ex):
    """LE CHOIX INVERSE, ET IL EST DÉLIBÉRÉ. Une réconciliation qui
    ÉTABLIT avec l'exchange que l'ordre n'a jamais abouti le rend
    TERMINAL : pas de reprise à cette frontière de barre.

    L'ancien comportement le laissait en `CANCELLED`, donc renvoyable — et
    l'accusé de réception écrivait alors `CANCELLED -> SUBMITTED`, une
    transition illégale que `replay()` refuserait. Aucun test ne le voyait
    parce qu'aucun ne rappelait `replay()` après la reprise.

    Le coût du choix actuel est une entrée manquée ; le prix de l'autre
    était un double envoi."""
    e, x, j = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.fail_place = False
    x.pos = {}
    e.reconcile()
    assert e.state()[x.placed[0]["cloid"]]["state"] == E.RECONCILED
    with pytest.raises(E.ExecutorRefusal, match="déjà terminé"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    E.replay(j.read())          # et le journal reste rejouable


def test_a_terminated_order_is_never_resent(ex):
    """Le renvoyer serait un second ordre sous une identité qui en désigne
    un premier."""
    e, x, j = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 1.0)
    j.append({"event": "reconcile", "cloid": cid, "coin": "BTC",
              "state": E.RECONCILED})
    with pytest.raises(E.ExecutorRefusal, match="déjà terminé"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)


# ------------------------------------------------------ fill partiel

def test_partial_fills_accumulate_and_only_close_at_the_total(ex):
    """Trois tiers font un ordre plein, et c'est le JOURNAL qui
    l'établit — pas un drapeau que quelqu'un met à jour."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=3.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 3.0)
    assert e.state()[cid]["state"] == E.PARTIAL
    e.record_fill(cid, "BTC", 1.0, 3.0)
    assert e.state()[cid]["state"] == E.PARTIAL
    e.record_fill(cid, "BTC", 1.0, 3.0)
    assert e.state()[cid]["state"] == E.FILLED
    assert e.state()[cid]["filled_sz"] == 3.0


def test_a_partially_filled_order_still_blocks_the_coin(ex):
    """Une exécution partielle est une position ouverte, pas une
    non-position."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=3.0, boundary=BOUNDARY)
    e.record_fill(x.placed[0]["cloid"], "BTC", 1.0, 3.0)
    assert "BTC" in E.blocked_coins(e.state())


# ---------------------------------------------- désynchronisation

def test_a_position_mismatch_ARMS_the_kill_switch(ex):
    """Continuer à dimensionner sur un livre faux est la manière la plus
    directe de dépasser la perte maximale déclarée."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 1.0)
    x.open.clear()
    x.pos = {"BTC": 5.0}               # l'exchange en voit cinq fois plus
    rep = e.reconcile()
    assert rep["drift"] and e.killed()


def test_reconciliation_is_idempotent(ex):
    """Elle tourne précisément quand on ne sait plus combien de fois
    quelque chose a eu lieu : la relancer doit donner le même état."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 1.0)
    x.open.clear()
    x.pos = {"BTC": 1.0}
    e.reconcile()
    first = {c: o["state"] for c, o in e.state().items()}
    e.reconcile()
    assert {c: o["state"] for c, o in e.state().items()} == first


def test_reconciliation_refuses_when_the_exchange_is_unreachable(ex):
    """Ne rien faire est le comportement CORRECT : agir sans savoir est la
    seule erreur qui coûte du capital."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.fail_query = True
    with pytest.raises(E.ExecutorRefusal, match="INDÉTERMINÉ"):
        e.reconcile()


def test_only_the_exchange_may_declare_an_unknown_order_flat(ex):
    """La seule lecture qui autorise à déclarer plat vient de l'exchange,
    jamais de nous."""
    e, x, _ = ex
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    x.fail_place = False
    x.pos = {"BTC": 1.0}               # l'ordre ÉTAIT passé
    e.reconcile()
    # L'exchange établit FILLED, puis la ligne de clôture. Ce qui compte
    # est que l'indéterminé ait été levé PAR L'EXCHANGE, et que la position
    # reste visible — pas l'étiquette finale.
    states = [ln.get("state") for ln in e.j.read()
              if ln.get("event") == "reconcile" and ln.get("cloid") == cid]
    assert states == [E.FILLED, E.RECONCILED]
    assert e.state()[cid]["state"] == E.RECONCILED
    assert E.position_book(e.state())["BTC"] == 1.0


# --------------------------------------------------- redémarrage

def test_the_state_is_a_function_of_the_file_not_of_memory(tmp_path):
    """LE REDÉMARRAGE AVEC POSITION OUVERTE (précondition V5.2 §12.1). Un
    nouvel exécuteur, sur le même fichier, retrouve exactement le même
    état — sans rien avoir gardé en mémoire."""
    p = tmp_path / "orders.jsonl"
    x = FakeExchange()
    e1 = E.Executor(E.Journal(p), x, candidate=CAND)
    e1.submit(coin="BTC", side=1, sz=2.0, boundary=BOUNDARY)
    e1.record_fill(x.placed[0]["cloid"], "BTC", 1.0, 2.0)
    before = e1.state()
    e2 = E.Executor(E.Journal(p), FakeExchange(), candidate=CAND)
    assert e2.state() == before
    assert E.blocked_coins(e2.state()) == ["BTC"]


# --------------------------------------------------- stop et heartbeat

def test_the_stop_lives_at_the_exchange(ex):
    """Un stop tenu côté client disparaît avec le processus — c'est
    exactement au moment où l'exécuteur tombe qu'on en a besoin."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 1.0)
    assert e.unprotected() == ["BTC"]
    e.place_stop(cid, "BTC", 50000.0)
    assert e.unprotected() == []
    assert any(o.get("kind") == "stop" for o in x.placed)
    assert all(o.get("reduce_only") for o in x.placed
               if o.get("kind") == "stop")


def test_an_open_position_without_a_stop_is_reported(ex):
    """Une position vivante sans stop est la seule chose qui puisse
    dépasser la perte maximale déclarée pendant que personne ne regarde."""
    e, x, _ = ex
    e.submit(coin="ETH", side=-1, sz=1.0, boundary=BOUNDARY)
    e.record_fill(x.placed[0]["cloid"], "ETH", 1.0, 1.0)
    assert "ETH" in e.unprotected()


def test_a_stale_heartbeat_arms_the_kill_switch_BY_ITSELF(ex):
    """Une sécurité qui exige qu'un humain la déclenche est une sécurité
    qui n'agit pas la nuit."""
    e, _, j = ex
    j.append({"event": "heartbeat", "t": 1000})
    assert e.check_heartbeat(now=1000 + 60)["stale"] is False
    assert not e.killed()
    assert e.check_heartbeat(now=1000 + 100000)["stale"] is True
    assert e.killed()


def test_an_ABSENT_heartbeat_is_stale_not_fresh(ex):
    """Absent n'est pas frais — la même règle que partout ailleurs ici."""
    e, _, _ = ex
    assert e.check_heartbeat(now=1_000_000)["stale"] is True
    assert e.killed()


# ------------------------------------------------------ coupe-circuit

def test_the_kill_switch_forbids_new_exposure(ex):
    e, _, _ = ex
    e.arm_kill_switch("test")
    with pytest.raises(E.ExecutorRefusal, match="coupe-circuit"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)


def test_the_kill_switch_still_allows_GETTING_FLAT(ex):
    """Un coupe-circuit qui empêche de se mettre à plat est un piège, pas
    une sécurité."""
    e, x, _ = ex
    e.arm_kill_switch("test")
    e.submit(coin="BTC", side=-1, sz=1.0, boundary=BOUNDARY,
             intent="close", reduce_only=True)
    assert x.placed and x.placed[0]["reduce_only"] is True


def test_the_last_line_decides_whether_the_switch_is_armed(ex):
    """Append-only : un désarmement est une ligne de plus, jamais une
    édition, et l'historique garde qui a coupé quoi et quand."""
    e, _, _ = ex
    e.arm_kill_switch("incident")
    assert e.killed()
    e.disarm_kill_switch("incident résolu et expliqué")
    assert not e.killed()
    assert sum(1 for ln in e.j.read()
               if ln.get("event") == "kill_switch") == 2


def test_an_unknown_journal_event_is_refused(ex):
    """Un événement que le rejeu ignore disparaît de l'état — et l'état
    décide d'engager du capital."""
    e, _, j = ex
    with pytest.raises(E.ExecutorRefusal, match="event inconnu"):
        j.append({"event": "oops", "cloid": "0x1"})


# ------------------------------------------------------- l'ordre rejeté

def test_a_rejected_order_is_journalled_and_does_not_block_forever(ex):
    e, x, _ = ex
    x.reject = True
    out = e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    assert out["state"] == E.REJECTED
    assert e.state()[out["cloid"]]["state"] == E.REJECTED
    assert "BTC" not in E.blocked_coins(e.state())


# ============ constats du gate QA (2026-09-02) — corrigés ici ============

def test_reconciling_an_INTENT_never_sent_leaves_a_REPLAYABLE_journal(ex):
    """[Q2] LE PLUS GRAVE DES CONSTATS, et il visait le chemin de secours.

    `reconcile()` écrivait `state: RECONCILED` pour tout ordre non
    terminal disparu de l'exchange. Or `RECONCILED` n'est PAS une
    transition légale depuis `INTENT`, `SUBMITTED` ni `PARTIAL`. Le
    scénario que ce module revendique comme sa raison d'être — un
    plantage entre le journal et le réseau — appelait donc `reconcile()`,
    qui écrivait une ligne que `replay()` refuserait au redémarrage
    suivant.

    Le chemin de récupération cassait l'exécuteur, définitivement et en
    silence : `reconcile()` rendait un dict normal, aucune alerte, et la
    corruption n'apparaissait qu'au prochain `state()`.
    """
    e, x, j = ex
    cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
    j.append({"event": "intent", "cloid": cid, "coin": "BTC", "side": 1,
              "sz": 1.0, "boundary": BOUNDARY})      # plantage juste après
    x.open.clear()
    x.pos = {}                                        # l'exchange ne sait rien
    e.reconcile()
    # LE TEST QUI COMPTE : le journal se rejoue encore.
    orders = E.replay(j.read())
    assert orders[cid]["state"] == E.RECONCILED
    assert "BTC" not in E.blocked_coins(orders)


@pytest.mark.parametrize("start", [E.SUBMITTED, E.PARTIAL])
def test_reconciling_any_live_state_stays_replayable(ex, start):
    """La même garantie depuis les deux autres états vivants."""
    e, x, j = ex
    cid = E.cloid(CAND, "ETH", BOUNDARY, "open")
    j.append({"event": "intent", "cloid": cid, "coin": "ETH", "side": 1,
              "sz": 2.0, "boundary": BOUNDARY})
    j.append({"event": "ack", "cloid": cid, "coin": "ETH"})
    if start == E.PARTIAL:
        e.record_fill(cid, "ETH", 1.0, 2.0)
    x.open.clear()
    x.pos = {}
    e.reconcile()
    assert E.replay(j.read())[cid]["state"] == E.RECONCILED


def test_reconcile_NEVER_writes_a_transition_replay_would_refuse(ex):
    """La propriété générale, plutôt qu'un cas par état : quoi que
    l'exchange réponde, le journal reste rejouable."""
    e, x, j = ex
    for i, (coin, held) in enumerate((("BTC", 0.0), ("ETH", 3.0))):
        cid = E.cloid(CAND, coin, BOUNDARY + i, "open")
        j.append({"event": "intent", "cloid": cid, "coin": coin, "side": 1,
                  "sz": 3.0, "boundary": BOUNDARY + i})
        j.append({"event": "ack", "cloid": cid, "coin": coin})
        e.record_fill(cid, coin, 1.0, 3.0)
    x.open.clear()
    x.pos = {"ETH": 3.0}
    e.reconcile()
    E.replay(j.read())          # ne doit pas lever


def test_a_PARTIAL_then_CANCELLED_position_stays_VISIBLE(ex):
    """[Q1] `PARTIAL -> CANCELLED` est légal et réel : exécution partielle,
    puis annulation du reste. Le solde exécuté existe CHEZ L'EXCHANGE.

    Il disparaissait des DEUX garde-fous à la fois — le livre de positions
    affichait 0 sur ce coin, et la position n'apparaissait jamais « sans
    stop ». Invisible aux deux, sans erreur, sans log : c'est exactement
    « croire plat ce qui ne l'est pas », l'unique erreur que ce module
    existe pour empêcher."""
    e, x, j = ex
    e.submit(coin="BTC", side=1, sz=3.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 3.0)          # un tiers exécuté
    j.append({"event": "cancel", "cloid": cid, "coin": "BTC"})
    orders = e.state()
    assert orders[cid]["state"] == E.CANCELLED
    assert orders[cid]["filled_sz"] == 1.0
    # La position existe : les deux garde-fous doivent la voir.
    assert E.position_book(orders)["BTC"] == 1.0
    assert "BTC" in e.unprotected()


def test_the_intent_is_written_BEFORE_the_network_call(tmp_path):
    """[Q1] Le test précédent fabriquait la ligne d'intention à la main :
    rien ne prouvait que `submit()` l'écrit AVANT d'appeler le réseau. Une
    inversion aurait produit le même état final.

    Ici l'ORDRE des opérations est observé, pas son résultat."""
    order = []
    j = E.Journal(tmp_path / "orders.jsonl")
    real_append = j.append

    def spy_append(rec):
        order.append("journal:" + str(rec.get("event")))
        return real_append(rec)

    j.append = spy_append
    x = FakeExchange()
    real_place = x.place

    def spy_place(o):
        order.append("network:place")
        return real_place(o)

    x.place = spy_place
    E.Executor(j, x, candidate=CAND).submit(
        coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    assert order[0] == "journal:intent", order
    assert order.index("journal:intent") < order.index("network:place")


def test_the_reconcile_event_shape_is_the_one_replay_expects(ex):
    """[Q5/Q6] Un test injectait la ligne de réconciliation à la main : si
    `reconcile()` écrivait un autre schéma, il restait vert sans jamais
    exercer le vrai code."""
    e, x, _ = ex
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    e.record_fill(cid, "BTC", 1.0, 1.0)
    x.open.clear()
    x.pos = {"BTC": 1.0}
    e.reconcile()                                  # le VRAI chemin
    assert e.state()[cid]["state"] == E.RECONCILED
    with pytest.raises(E.ExecutorRefusal, match="déjà terminé"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)


# =====================================================================
#  F1–F7 — un test par famille, énumérant SES surfaces (règle Vincent)
#  Oracles indépendants : aucun test ne lit le texte source.
# =====================================================================

class SpyExchange(FakeExchange):
    """Enregistre les kwargs REÇUS. C'est l'oracle du contrat F2 : ce qui
    est vérifié est ce qui part vers le SDK, pas ce que le code a l'air de
    faire."""

    def __init__(self):
        super().__init__()
        self.calls = []

    def place(self, order):
        self.calls.append(dict(order))
        return super().place(order)

    def cancel(self, cid):
        self.calls.append({"cancel": cid})
        self.open.pop(cid, None)
        return {"status": "ok"}


def _roundtrip(tmp_path, side):
    """Aller-retour complet : ouverture, stop, fermeture reduce_only,
    réconciliation. Rend (exécuteur, exchange, identifiants)."""
    j = E.Journal(tmp_path / f"rt-{side}.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="BTC", side=side, sz=2.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "BTC", 2.0, 2.0)
    e.place_stop(o["cloid"], "BTC", 50000.0)
    x.pos = {"BTC": {"coin": "BTC", "sz": 2.0, "side": side}}
    c = e.submit(coin="BTC", side=-side, sz=2.0, boundary=BOUNDARY,
                 intent="close", reduce_only=True)
    e.record_fill(c["cloid"], "BTC", 2.0, 2.0)
    x.pos = {}
    x.open.clear()
    return e, x, (o["cloid"], c["cloid"])


@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_F1_net_position_is_one_definition_across_every_surface(
        tmp_path, side, label):
    """F1 — SES CINQ SURFACES, sur un aller-retour long ET short.

    F1.1 `net_position` · F1.2 `position_book` · F1.3 dérive dans
    `reconcile` · F1.4 `unprotected` · F1.5 attribution `exchange_sz`.

    Le défaut : le signe était inversé une seconde fois sur `reduce_only`,
    donc une position ouverte puis soldée à 100 % affichait `2×` au lieu
    de zéro — dans la fonction dont le commentaire revendiquait avoir
    corrigé cette famille.
    """
    e, x, (o_id, c_id) = _roundtrip(tmp_path, side)
    orders = e.state()

    # F1.1 + F1.2 : une seule définition, et l'exposition est NULLE.
    assert E.net_position(orders)["BTC"] == 0.0, label
    assert E.position_book(orders) == E.net_position(orders)

    # F1.4 : plus rien à protéger.
    assert e.unprotected() == [], label

    # F1.3 : l'exchange est plat, nous aussi — aucune dérive, aucun
    # coupe-circuit.
    rep = e.reconcile()
    assert rep["drift"] == [], (label, rep["drift"])
    assert not e.killed(), label

    # F1.5 : l'attribution passe par la même définition.
    assert E.net_position(e.state())["BTC"] == 0.0, label
    E.replay(e.j.read())          # et le journal reste rejouable


@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_F1_an_open_position_is_seen_by_every_surface(tmp_path, side, label):
    """La contrepartie : tant que la position est ouverte, les surfaces la
    voient toutes — un garde qui ne voit jamais rien serait aussi faux."""
    j = E.Journal(tmp_path / f"open-{side}.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="ETH", side=side, sz=3.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "ETH", 3.0, 3.0)
    assert E.net_position(e.state())["ETH"] == 3.0 * side, label
    assert e.unprotected() == ["ETH"], label       # pas encore de stop
    e.place_stop(o["cloid"], "ETH", 1.0)
    assert e.unprotected() == [], label            # protégée


def test_F2_transport_contract_across_every_surface(tmp_path):
    """F2 — SES SIX SURFACES, vérifiées sur les KWARGS REÇUS.

    F2.1 `reduce_only` transmis · F2.2 stop au sens inverse de la position
    · F2.3 `stop_placed` conditionné à l'accusé · F2.4 `cancel` sous le
    même contrat de panne · F2.5 chemin d'annulation · F2.6 `fills`
    retiré.

    Le défaut de F2.1 était le plus coûteux : `reduce_only` n'était jamais
    passé au SDK, donc une FERMETURE partait comme une ouverture en sens
    inverse — elle aurait doublé l'exposition au lieu de la solder.
    """
    e, x, (o_id, c_id) = _roundtrip(tmp_path, 1)
    opens = [c for c in x.calls if c.get("kind") != "stop" and "cancel" not in c]
    stops = [c for c in x.calls if c.get("kind") == "stop"]

    # F2.1 : l'ouverture ne porte pas reduce_only, la fermeture SI.
    assert opens[0]["reduce_only"] is False
    assert opens[1]["reduce_only"] is True

    # F2.2 : le stop d'un LONG vend.
    assert stops and stops[0]["side"] == -1 and stops[0]["reduce_only"] is True
    assert stops[0]["sz"] == 2.0

    # F2.6 : l'interface ne promet plus ce que personne n'exerce.
    from openinterests.research.machine import hl_transport as HL
    assert not hasattr(HL.HyperliquidTransport, "fills")


def test_F2_a_short_stop_buys(tmp_path):
    """F2.2, l'autre sens : un stop de SHORT achète. Le déduire d'un défaut
    aurait doublé la position au lieu de la solder."""
    j = E.Journal(tmp_path / "s.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="BTC", side=-1, sz=1.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "BTC", 1.0, 1.0)
    e.place_stop(o["cloid"], "BTC", 70000.0)
    assert [c for c in x.calls if c.get("kind") == "stop"][0]["side"] == 1


def test_F2_a_REFUSED_stop_is_never_journalled(tmp_path):
    """F2.3 — une protection fantôme éteint l'alerte que `unprotected()`
    doit donner. Un stop refusé ne laisse aucune trace de succès."""
    j = E.Journal(tmp_path / "r.jsonl")
    x = SpyExchange()
    x.reject = True
    e = E.Executor(j, x, candidate=CAND)
    x.reject = False
    o = e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "BTC", 1.0, 1.0)
    x.reject = True
    with pytest.raises(E.ExecutorRefusal, match="REFUSÉ"):
        e.place_stop(o["cloid"], "BTC", 50000.0)
    assert not any(ln.get("event") == "stop_placed" for ln in e.j.read())
    assert e.unprotected() == ["BTC"], "l'alerte doit rester allumée"


def test_F2_cancel_resolves_a_live_unknown(tmp_path):
    """F2.5 + F3.1 — un `UNKNOWN` que l'exchange montre encore ouvert
    n'avait AUCUNE issue. L'annulation en est une, et elle vient d'un fait
    constaté."""
    j = E.Journal(tmp_path / "c.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    x.fail_place = True
    with pytest.raises(E.ExecutorRefusal):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = x.placed[0]["cloid"]
    assert e.state()[cid]["state"] == E.UNKNOWN
    x.fail_place = False
    e.cancel(cid, "BTC")
    assert e.state()[cid]["state"] == E.CANCELLED
    E.replay(e.j.read())


def test_F3_recovery_across_every_surface(tmp_path):
    """F3 — SES CINQ SURFACES.

    F3.1 issue d'un `UNKNOWN` vivant (couvert ci-dessus) · F3.2 mise à
    plat depuis PARTIAL · F3.3 ligne tronquée · F3.4 `check_5` ne lève
    jamais · F3.5 `fsync` avant envoi.
    """
    # F3.2 : solder une position PARTIELLEMENT exécutée.
    j = E.Journal(tmp_path / "p.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="BTC", side=1, sz=3.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "BTC", 1.0, 3.0)
    assert E.net_position(e.state())["BTC"] == 1.0
    e.flatten("BTC", BOUNDARY)
    e.record_fill(E.cloid(CAND, "BTC", BOUNDARY, "flatten"), "BTC", 1.0, 1.0)
    assert E.net_position(e.state())["BTC"] == 0.0

    # F3.3 : une ligne tronquée se met en quarantaine, elle ne se perd pas.
    p = tmp_path / "t.jsonl"
    j2 = E.Journal(p)
    j2.append({"event": "intent", "cloid": "0xaa", "coin": "BTC",
               "side": 1, "sz": 1.0, "boundary": BOUNDARY})
    with open(p, "a", encoding="utf-8") as fh:
        fh.write('{"event": "ack", "cloid": "0xa')
    with pytest.raises(E.ExecutorRefusal):
        j2.read()
    rec = j2.recover_truncated()
    assert rec and "réconcilier" in rec["next"].lower()
    assert Path(rec["quarantined"]).read_text(encoding="utf-8").startswith("{")
    assert len(j2.read()) == 1          # relisible, et rien d'inventé
    assert j2.recover_truncated() is None


def test_F3_fsync_is_called_before_the_network(tmp_path, monkeypatch):
    """F3.5 — `flush()` vide le tampon de Python, pas celui du noyau. Sans
    `fsync`, l'intention « écrite » peut n'exister nulle part quand la
    machine tombe, et toute la garantie « l'intention précède le réseau »
    repose dessus."""
    seen = []
    real = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (seen.append("fsync"),
                                                 real(fd))[1])
    x = SpyExchange()
    real_place = x.place

    def spy(o):
        seen.append("network")
        return real_place(o)

    x.place = spy
    E.Executor(E.Journal(tmp_path / "f.jsonl"), x, candidate=CAND).submit(
        coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    assert seen.index("fsync") < seen.index("network"), seen


#: LA TABLE §2 TRANSCRITE À LA MAIN — l'oracle indépendant (F5.1).
SPEC_TRANSITIONS = {
    "INTENT": {"SUBMITTED", "REJECTED", "UNKNOWN", "CANCELLED"},
    "SUBMITTED": {"PARTIAL", "FILLED", "CANCELLED", "REJECTED", "UNKNOWN"},
    "PARTIAL": {"PARTIAL", "FILLED", "CANCELLED", "UNKNOWN"},
    "FILLED": {"RECONCILED", "UNKNOWN"},
    "CANCELLED": {"RECONCILED", "UNKNOWN"},
    "REJECTED": {"RECONCILED"},
    "UNKNOWN": {"PARTIAL", "FILLED", "CANCELLED", "REJECTED", "RECONCILED"},
    "RECONCILED": set(),
}
#: Chaque événement et SA cible — `fill` avec ses DEUX cibles possibles.
SPEC_EVENT_TARGETS = {"ack": ["SUBMITTED"], "cancel": ["CANCELLED"],
                      "reject": ["REJECTED"], "unknown": ["UNKNOWN"],
                      "fill": ["PARTIAL", "FILLED"]}


def test_F5_production_table_matches_the_hand_transcribed_spec():
    """F5.1 — sans cet oracle, la matrice ne prouverait que la cohérence
    de la table de production avec elle-même."""
    assert {k: set(v) for k, v in E.TRANSITIONS.items()} == SPEC_TRANSITIONS


def test_F5_oracles_across_every_surface(tmp_path):
    """F5 — LA MATRICE COMPLÈTE : 7 états vivants × 5 événements, et les
    DEUX cibles de `fill`.

    L'oracle précédent omettait `fill` : 7 des 18 triplets illégaux — 39 %
    — n'étaient couverts par aucun test, et le message de commit affirmait
    le contraire. Une régression les autorisant aurait laissé la suite
    entièrement verte.
    """
    live = [s for s in E.STATES if s not in E.TERMINAL]
    assert len(live) == 7
    illegal_seen, legal_seen, unreachable = [], [], []
    for src in live:
        for ev, targets in SPEC_EVENT_TARGETS.items():
            for tgt in targets:
                j = E.Journal(tmp_path / f"{src}-{ev}-{tgt}.jsonl")
                e = E.Executor(j, FakeExchange(), candidate=CAND)
                cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
                j.append({"event": "intent", "cloid": cid, "coin": "BTC",
                          "side": 1, "sz": 2.0, "boundary": BOUNDARY})
                for step in {"SUBMITTED": ["ack"],
                             "PARTIAL": ["ack", "half"],
                             "FILLED": ["ack", "full"],
                             "CANCELLED": ["cancel"], "REJECTED": ["reject"],
                             "UNKNOWN": ["unknown"]}.get(src, []):
                    if step in ("half", "full"):
                        j.append({"event": "fill", "cloid": cid,
                                  "coin": "BTC", "total_sz": 2.0,
                                  "filled_sz": 1.0 if step == "half" else 2.0})
                    else:
                        j.append({"event": step, "cloid": cid, "coin": "BTC"})
                assert E.replay(j.read())[cid]["state"] == src
                rec = {"event": ev, "cloid": cid, "coin": "BTC"}
                if ev == "fill":
                    have = E.replay(j.read())[cid].get("filled_sz", 0)
                    rec.update(total_sz=2.0,
                               filled_sz=(2.0 - have) if tgt == "FILLED"
                               else 0.5)
                legal = tgt == src or tgt in SPEC_TRANSITIONS[src]
                # Certaines cibles sont INATTEIGNABLES par construction :
                # les quantités exécutées ne décroissent pas, donc un
                # `fill` ne peut pas ramener un ordre FILLED à PARTIAL.
                # Les compter comme « refusées » serait s'attribuer une
                # protection que la structure donne déjà — on les recense
                # à part, et le total des deux fait les 18.
                if E.target_state(ev, rec, E.replay(j.read())[cid]) != tgt:
                    if not legal:
                        unreachable.append((ev, src, tgt))
                    continue
                try:
                    e._write(rec)
                    legal_seen.append((ev, src, tgt))
                    assert legal, f"{src} -[{ev}]-> {tgt} aurait dû être refusé"
                except E.ExecutorRefusal:
                    illegal_seen.append((ev, src, tgt))
                    assert not legal, f"{src} -[{ev}]-> {tgt} est légal"
                E.replay(j.read())
    couverts = illegal_seen + unreachable
    assert len(couverts) == 18, (sorted(illegal_seen), sorted(unreachable))
    assert sum(1 for ev, _, _ in couverts if ev == "fill") == 7
    assert illegal_seen, "aucun refus mesuré — l'oracle ne prouve rien"


def _fill_journal(tmp_path, name, total=3.0, have=0.0):
    """Un ordre accusé, éventuellement partiellement exécuté."""
    j = E.Journal(tmp_path / name)
    e = E.Executor(j, FakeExchange(), candidate=CAND)
    cid = E.cloid(CAND, "BTC", BOUNDARY, "open")
    j.append({"event": "intent", "cloid": cid, "coin": "BTC", "side": 1,
              "sz": total, "boundary": BOUNDARY})
    j.append({"event": "ack", "cloid": cid, "coin": "BTC"})
    if have:
        j.append({"event": "fill", "cloid": cid, "coin": "BTC",
                  "filled_sz": have, "total_sz": total})
    return j, e, cid


def _only_fill(monkeypatch, answer):
    """Détourne la fonction autoritative POUR `fill` seulement, en
    délégant le reste au vrai calcul. Aucune lecture de source : on change
    la réponse et on regarde qui la suit."""
    real = E.target_state

    def stub(event, rec, current):
        return answer if event == "fill" else real(event, rec, current)

    monkeypatch.setattr(E, "target_state", stub)


def test_F6_the_WRITE_DOOR_asks_the_authoritative_function(tmp_path,
                                                           monkeypatch):
    """F6.2 — LE TEST QUI SÉPARE « unifié » de « d'accord ».

    L'ancien test vérifiait que les deux chemins TOMBAIENT D'ACCORD sur
    trois cas de quantités. Deux copies identiques tombent d'accord, et
    continueraient jusqu'à ce que l'une bouge : il prouvait un accord, pas
    une unicité — et la porte d'écriture gardait bien sa propre copie.

    Ici, la fonction autoritative rend une cible ILLÉGALE depuis
    `SUBMITTED`. Si la porte la consulte, elle refuse ; si elle recalcule
    dans son coin, elle trouve une cible légale et écrit. Une copie
    survivante ne peut pas passer ce test.
    """
    j, e, cid = _fill_journal(tmp_path, "f6-door.jsonl")
    assert E.RECONCILED not in E.TRANSITIONS[E.SUBMITTED]   # le piège est bien un piège
    _only_fill(monkeypatch, E.RECONCILED)
    with pytest.raises(E.ExecutorRefusal, match="transition"):
        e.record_fill(cid, "BTC", 3.0, 3.0)
    # Et rien n'a été écrit : le refus tombe AVANT l'octet.
    assert E.replay(j.read())[cid]["state"] == E.SUBMITTED


def test_F6_the_REPLAY_asks_the_same_authoritative_function(tmp_path,
                                                            monkeypatch):
    """F6.1 — l'autre chemin suit la même réponse. Ensemble, les deux
    tests disent : il y a UNE définition, et les deux chemins la lisent."""
    j, e, cid = _fill_journal(tmp_path, "f6-replay.jsonl")
    _only_fill(monkeypatch, E.CANCELLED)          # légal depuis SUBMITTED
    e.record_fill(cid, "BTC", 3.0, 3.0)
    assert E.replay(j.read())[cid]["state"] == E.CANCELLED
    # …et sans le détournement, la même ligne rend la VRAIE cible.
    monkeypatch.undo()
    assert E.replay(j.read())[cid]["state"] == E.FILLED


def test_F6_the_semantics_of_the_grid_are_unchanged(tmp_path):
    """La sémantique ne bouge pas : sur toute la grille des quantités, la
    cible reste celle d'avant l'unification."""
    for have, add, total, expect in [(0, 1.0, 3.0, E.PARTIAL),
                                     (2.0, 1.0, 3.0, E.FILLED),
                                     (0, 3.0, 3.0, E.FILLED)]:
        j, e, cid = _fill_journal(tmp_path, f"f6-{have}{add}.jsonl",
                                  total, have)
        cur = E.replay(j.read())[cid]
        rec = {"event": "fill", "cloid": cid, "coin": "BTC",
               "filled_sz": add, "total_sz": total}
        assert E.target_state("fill", rec, cur) == expect
        e.record_fill(cid, "BTC", add, total)
        assert E.replay(j.read())[cid]["state"] == expect


@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_F1_a_fully_closed_position_needs_no_protection(tmp_path, side,
                                                        label):
    """F1.4 — LE CAS QUI SÉPARE LES DEUX LECTURES, trouvé par l'artefact
    de mutation.

    Sans stop, ouvert puis intégralement soldé : la lecture ORDRE PAR
    ORDRE signale encore le coin « à protéger » parce que l'ordre
    d'ouverture porte du fill ; la lecture NETTE voit zéro et se tait.
    Les tests précédents passaient avec les deux versions — par
    coïncidence, parce qu'ils plaçaient toujours un stop."""
    j = E.Journal(tmp_path / f"fc-{side}.jsonl")
    x = SpyExchange()
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="SOL", side=side, sz=1.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "SOL", 1.0, 1.0)
    assert e.unprotected() == ["SOL"], label       # ouverte, sans stop
    c = e.submit(coin="SOL", side=-side, sz=1.0, boundary=BOUNDARY,
                 intent="close", reduce_only=True)
    e.record_fill(c["cloid"], "SOL", 1.0, 1.0)
    assert E.net_position(e.state())["SOL"] == 0.0, label
    assert e.unprotected() == [], label            # soldée : rien à protéger


def test_F1_a_PARTIALLY_closed_position_still_needs_protection(tmp_path):
    """L'autre moitié du même discriminant : une fermeture partielle
    laisse une exposition, et l'exclusion `reduce_only` de l'ancienne
    lecture la faisait disparaître."""
    j = E.Journal(tmp_path / "pc.jsonl")
    e = E.Executor(j, SpyExchange(), candidate=CAND)
    o = e.submit(coin="SOL", side=1, sz=3.0, boundary=BOUNDARY)
    e.record_fill(o["cloid"], "SOL", 3.0, 3.0)
    c = e.submit(coin="SOL", side=-1, sz=1.0, boundary=BOUNDARY,
                 intent="close", reduce_only=True)
    e.record_fill(c["cloid"], "SOL", 1.0, 1.0)
    assert E.net_position(e.state())["SOL"] == 2.0
    assert e.unprotected() == ["SOL"]


# ============ F3.1bis — la réponse AMBIGUË (mandat Vincent 2026-09-02) ====

class AmbiguousExchange(FakeExchange):
    """L'exchange rend un ordre VIVANT sans identifiant exploitable."""

    def __init__(self, coin="BTC"):
        super().__init__()
        self.coin = coin
        self.ambiguous = True

    def open_orders(self):
        if self.fail_query:
            raise ConnectionError("exchange injoignable")
        rows = list(self.open.values())
        if self.ambiguous:
            rows.append({"cloid": None, "coin": self.coin, "sz": 1.0})
        return rows


def test_F3_an_ambiguous_open_order_makes_the_WHOLE_coin_indeterminate(
        tmp_path):
    """Toute la réconciliation retrouve les ordres par leur identifiant
    client. Si l'exchange rend un ordre VIVANT sans identifiant
    exploitable, l'ordre local n'est plus retrouvé — et il était alors
    résolu en « jamais abouti », donc terminal, donc position PLATE.

    Un ordre vivant devenait invisible. C'est « croire plat ce qui ne
    l'est pas » par le seul chemin qui reste après un plantage.
    """
    j = E.Journal(tmp_path / "amb.jsonl")
    x = AmbiguousExchange("BTC")
    e = E.Executor(j, x, candidate=CAND)
    o = e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    cid = o["cloid"]
    x.open.clear()                      # notre ordre n'est plus retrouvable
    rep = e.reconcile()

    # 1 — aucun ordre local du coin ne devient terminal
    assert e.state()[cid]["state"] not in E.TERMINAL
    # 2 — l'exposition inconnue n'est PAS représentée par zéro
    assert e.net_positions()["BTC"] == E.UNKNOWN
    # 3 — aucune exposition nouvelle
    with pytest.raises(E.ExecutorRefusal, match="INDÉTERMIN"):
        e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY + 14400)
    # 4 — la cause est rapportée, pas devinée
    assert "BTC" in rep["ambiguous_coins"]
    assert any("identifiant" in str(ln.get("why", "")) for ln in j.read())
    E.replay(j.read())


def test_F3_an_ambiguous_coin_is_still_reported_as_needing_protection(
        tmp_path):
    """Une exposition qu'on ne sait pas mesurer est la première à
    protéger, pas la dernière."""
    j = E.Journal(tmp_path / "amb2.jsonl")
    x = AmbiguousExchange("ETH")
    e = E.Executor(j, x, candidate=CAND)
    e.submit(coin="ETH", side=1, sz=1.0, boundary=BOUNDARY)
    x.open.clear()
    e.reconcile()
    assert "ETH" in e.unprotected()


def test_F3_another_coin_stays_usable_when_one_is_ambiguous(tmp_path):
    """L'indétermination est BORNÉE AU COIN. Bloquer tout l'exécuteur sur
    une ligne mal formée d'un seul instrument serait un garde qui coûte
    plus qu'il ne protège."""
    j = E.Journal(tmp_path / "amb3.jsonl")
    x = AmbiguousExchange("BTC")
    e = E.Executor(j, x, candidate=CAND)
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.open.clear()
    e.reconcile()
    e.submit(coin="ETH", side=1, sz=1.0, boundary=BOUNDARY)   # doit passer
    assert e.net_positions()["BTC"] == E.UNKNOWN


def test_F3_a_clean_response_resolves_the_coin_again(tmp_path):
    """La contrepartie : dès que l'exchange redevient lisible, le coin
    cesse d'être indéterminé. Un garde qui ne se lève jamais est un
    exécuteur définitivement arrêté."""
    j = E.Journal(tmp_path / "amb4.jsonl")
    x = AmbiguousExchange("BTC")
    e = E.Executor(j, x, candidate=CAND)
    e.submit(coin="BTC", side=1, sz=1.0, boundary=BOUNDARY)
    x.open.clear()
    e.reconcile()
    assert e.net_positions()["BTC"] == E.UNKNOWN
    x.ambiguous = False
    e.reconcile()
    assert e.net_positions().get("BTC") != E.UNKNOWN
    assert e.ambiguous_coins() == set()
