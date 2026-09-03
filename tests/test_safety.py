"""LE COUPE-CIRCUIT ET LA SURVEILLANCE — ce qui sort, et ce qui ne sort pas.

Propriétés 1 à 4 de la livraison 2 (mandat Vincent, 2026-09-03).

  P1. Sous coupe-circuit armé : toute ouverture ou augmentation d'exposition
      est bloquée ; un stop protecteur passe s'il ne fait que réduire ; la
      mise à plat reste permise ; l'annulation d'un ordre capable
      d'augmenter l'exposition reste permise ; un stop protecteur ne se
      retire que sur position plate ou par remplacement sûr.
  P2. La lecture qui dimensionne et qui autorise est FRAÎCHE : réussie, non
      ambiguë, obtenue dans la même opération, jamais un cache.
  P3. Au démarrage, un état absent, illisible ou tronqué signifie ARMÉ.
      Seul un désarmement explicite, autorisé, écrit durablement et relu
      avec succès désarme.
  P4. Un redémarrage avec position ouverte se réconcilie sur la vue de
      l'exchange.

OÙ VIT LE GARDE, ET POURQUOI CE N'EST PAS DANS L'EXÉCUTEUR
------------------------------------------------------------
Au niveau du TRANSPORT. Un garde posé dans l'exécuteur ne protège que les
appelants qui passent par cet exécuteur-là ; posé sous lui, il voit tout ce
qui part, quelle que soit la porte empruntée. Le noyau vérifié de #407 n'est
pas rouvert : la sûreté se compose au-dessus de lui, elle ne s'y insère pas.

L'ORACLE EST L'ORDRE REÇU PAR L'EXCHANGE
-----------------------------------------
Jamais le refus levé. Un refus levé après l'envoi est un refus qui arrive
trop tard, et c'est exactement ce qu'un test qui compte les exceptions ne
verrait pas.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X      # noqa: E402
from openinterests.research.machine import safety as S         # noqa: E402
from tests.crash_harness import every_crash_point              # noqa: E402
from tests.test_execution_core import FakeExchange             # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
NOW = 1788400000
AUTHORISATION = "vincent: reprise après incident expliqué"


def _switch(tmp_path, name="switch.jsonl", **kw):
    return S.Switch(tmp_path / name, max_silence_s=900, **kw)


def _armed(tmp_path, name="switch.jsonl"):
    switch = _switch(tmp_path, name)
    switch.arm("test")
    return switch


def _disarmed(tmp_path, name="switch.jsonl"):
    switch = _switch(tmp_path, name)
    switch.beat(now=NOW)
    switch.disarm(why="test", authorisation=AUTHORISATION, now=NOW)
    return switch


def _machine(tmp_path, switch, *, name="orders.jsonl", inner=None):
    """Un exécuteur dont le transport passe SOUS le coupe-circuit."""
    inner = FakeExchange() if inner is None else inner
    journal = X.Journal(tmp_path / name)
    guarded = S.GuardedTransport(inner, switch=switch, order_journal=journal,
                                 now=lambda: NOW)
    return X.Executor(journal, guarded, candidate=CAND), inner


def _hold(inner, coin, net, cloid=None):
    inner.holds(coin, net, cloid)


# ======================================== P1 · ce qui sort sous armement

def test_an_opening_order_never_reaches_the_exchange_when_armed(tmp_path):
    """La raison d'être du coupe-circuit : plus une once d'exposition
    nouvelle, quelle que soit la porte empruntée."""
    executor, inner = _machine(tmp_path, _armed(tmp_path))
    with pytest.raises(X.ExecutionRefusal):
        executor.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert inner.placed == [], "un ordre d'ouverture est parti sous armement"


@pytest.mark.parametrize("order,label", [
    ({"reduce_only": False, "side": -1, "qty": 1.0}, "sans reduce_only"),
    ({"reduce_only": True, "side": 1, "qty": 1.0}, "dans le SENS de la position"),
    ({"reduce_only": True, "side": -1, "qty": 5.0}, "plus grand que la position"),
])
def test_only_an_order_that_really_reduces_gets_through_when_armed(
        tmp_path, order, label):
    """RÉDUIRE NE SE LIT PAS SUR LE SEUL DRAPEAU `reduce_only`.

    Un ordre du même sens que la position l'augmente ; un ordre plus grand
    qu'elle la retourne. Le garde compare donc l'ordre à la position que
    l'exchange porte VRAIMENT, et c'est cette comparaison — pas le
    drapeau — qui sépare le risque croissant du risque décroissant.
    """
    switch = _armed(tmp_path)
    inner = FakeExchange()
    _hold(inner, "BTC", 2.0)
    guarded = S.GuardedTransport(inner, switch=switch,
                                 order_journal=X.Journal(tmp_path / "o.jsonl"),
                                 now=lambda: NOW)
    with pytest.raises(X.ExecutionRefusal):
        guarded.place({"cloid": "0x1", "coin": "BTC", **order})
    assert inner.placed == [], label


def test_a_protective_stop_gets_through_when_armed_if_it_only_reduces(
        tmp_path):
    """Une position déjà ouverte doit pouvoir être protégée pendant que le
    coupe-circuit est armé : refuser le stop laisserait l'exposition nue,
    ce qui est le contraire d'une sécurité."""
    switch = _armed(tmp_path)
    inner = FakeExchange()
    _hold(inner, "BTC", 2.0)
    guarded = S.GuardedTransport(inner, switch=switch,
                                 order_journal=X.Journal(tmp_path / "o.jsonl"),
                                 now=lambda: NOW)
    answer = guarded.place({"cloid": "0x1", "coin": "BTC", "side": -1,
                            "qty": 2.0, "reduce_only": True, "kind": "stop",
                            "trigger_px": 50000.0})
    assert answer["outcome"] == X.ACCEPTED
    assert len(inner.placed) == 1 and inner.placed[0]["kind"] == "stop"


def test_flattening_still_reaches_the_exchange_when_armed(tmp_path):
    """Un coupe-circuit qui empêche de se mettre à plat est un piège, pas
    une sécurité."""
    switch = _armed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    _hold(inner, "BTC", 2.0)
    executor.close_position(coin="BTC", boundary=BOUNDARY)
    assert len(inner.placed) == 1
    assert inner.placed[0]["reduce_only"] is True
    assert inner.placed[0]["side"] == -1 and inner.placed[0]["qty"] == 2.0


def test_cancelling_an_order_that_could_increase_exposure_stays_allowed(
        tmp_path):
    """Annuler un ordre d'ouverture en vol RÉDUIT le risque. L'interdire
    sous armement enfermerait l'exécuteur avec l'exposition qu'il cherche à
    ne pas prendre."""
    switch = _switch(tmp_path)
    switch.beat(now=NOW)
    switch.disarm(why="mise en place", authorisation=AUTHORISATION, now=NOW)
    executor, inner = _machine(tmp_path, switch)
    out = executor.open_position(coin="BTC", side=1, qty=1.0,
                                 boundary=BOUNDARY)
    switch.arm("incident")

    executor.cancel_order(out["cloid"])
    assert inner.cancelled == [(out["cloid"], "BTC")]


def test_a_protective_stop_cannot_be_cancelled_while_a_position_is_open(
        tmp_path):
    """Retirer la protection d'une position vivante ouvre une fenêtre nue.
    Aucune raison ne la justifie tant qu'aucun remplacement accepté n'est
    en place."""
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    inner.place_filled = 2.0
    opened = executor.open_position(coin="BTC", side=1, qty=2.0,
                                    boundary=BOUNDARY)
    inner.place_filled = None
    _hold(inner, "BTC", 2.0, opened["cloid"])
    stop = executor.protect(coin="BTC", boundary=BOUNDARY, trigger_px=1.0)
    before = list(inner.cancelled)

    with pytest.raises(X.ExecutionRefusal):
        executor.cancel_order(stop["cloid"])
    assert inner.cancelled == before, "l'annulation du stop a atteint l'exchange"


def test_a_protective_stop_may_be_cancelled_once_the_position_is_flat(
        tmp_path):
    """La contrepartie : un garde qui ne se lève jamais laisserait des
    ordres morts s'accumuler chez l'exchange."""
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    inner.place_filled = 2.0
    opened = executor.open_position(coin="BTC", side=1, qty=2.0,
                                    boundary=BOUNDARY)
    inner.place_filled = None
    _hold(inner, "BTC", 2.0, opened["cloid"])
    stop = executor.protect(coin="BTC", boundary=BOUNDARY, trigger_px=1.0)

    inner.flat()
    executor.cancel_order(stop["cloid"])
    assert (stop["cloid"], "BTC") in inner.cancelled


# ============================== P1 · le remplacement d'un stop, dans l'ordre

def test_the_replacement_places_the_new_stop_before_cancelling_the_old(
        tmp_path):
    """POSER, OBTENIR L'ACCUSÉ, PUIS SEULEMENT ANNULER.

    L'ordre inverse crée une fenêtre où la position n'est plus protégée. Ce
    test observe la SÉQUENCE reçue par l'exchange, pas l'état final : une
    inversion donnerait le même état final.
    """
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    inner.place_filled = 2.0
    opened = executor.open_position(coin="BTC", side=1, qty=2.0,
                                    boundary=BOUNDARY)
    inner.place_filled = None
    _hold(inner, "BTC", 2.0, opened["cloid"])
    old = executor.protect(coin="BTC", boundary=BOUNDARY, trigger_px=1.0)

    seen = []
    real_place, real_cancel = inner.place, inner.cancel
    inner.place = lambda o: (seen.append(("place", o.get("kind"))),
                             real_place(o))[1]
    inner.cancel = lambda c, coin: (seen.append(("cancel", c)),
                                    real_cancel(c, coin))[1]

    report = S.replace_protection(executor, coin="BTC",
                                  boundary=BOUNDARY + 14400, trigger_px=2.0,
                                  old_cloid=old["cloid"])
    assert report["replaced"] is True
    assert seen[0] == ("place", "stop"), seen
    assert ("cancel", old["cloid"]) in seen
    assert seen.index(("place", "stop")) < seen.index(("cancel",
                                                       old["cloid"]))


def test_when_the_exchange_refuses_a_second_stop_the_old_one_is_kept(
        tmp_path):
    """Si l'exchange n'accepte pas deux stops simultanés, on garde l'ancien
    et on rapporte qu'aucun remplacement automatique sûr n'est possible. On
    n'annule JAMAIS l'ancien en premier — la mise à plat reste proposable,
    mais aucune fenêtre nue n'est créée."""
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    inner.place_filled = 2.0
    opened = executor.open_position(coin="BTC", side=1, qty=2.0,
                                    boundary=BOUNDARY)
    inner.place_filled = None
    _hold(inner, "BTC", 2.0, opened["cloid"])
    old = executor.protect(coin="BTC", boundary=BOUNDARY, trigger_px=1.0)
    before = list(inner.cancelled)

    inner.place_outcome = "rejected"
    report = S.replace_protection(executor, coin="BTC",
                                  boundary=BOUNDARY + 14400, trigger_px=2.0,
                                  old_cloid=old["cloid"])

    assert report["replaced"] is False
    assert inner.cancelled == before, "l'ancien stop a été annulé quand même"
    assert report["still_protected_by"] == old["cloid"]


# ================================ P2 · la lecture qui autorise est fraîche

def test_the_guard_reads_the_exchange_in_the_same_operation_each_time(
        tmp_path):
    """Une autorisation fondée sur une lecture d'un cycle antérieur est une
    autorisation fondée sur une position qui n'existe peut-être plus."""
    switch = _armed(tmp_path)
    inner = FakeExchange()
    _hold(inner, "BTC", 2.0)
    guarded = S.GuardedTransport(inner, switch=switch,
                                 order_journal=X.Journal(tmp_path / "o.jsonl"),
                                 now=lambda: NOW)
    order = {"cloid": "0x1", "coin": "BTC", "side": -1, "qty": 1.0,
             "reduce_only": True}
    guarded.place(dict(order))
    first = inner.snapshots
    guarded.place(dict(order, cloid="0x2"))
    assert inner.snapshots > first, "la seconde décision a réutilisé la première lecture"


@pytest.mark.parametrize("break_it,label", [
    (lambda x: setattr(x, "snapshot_outcome", "unknown"), "lecture sans réponse"),
    (lambda x: setattr(x, "snapshot_outcome", "rejected"), "lecture refusée"),
    (lambda x: setattr(x, "open_rows", [{"cloid": None, "coin": "BTC",
                                         "qty": 1.0}]), "coin ambigu"),
])
def test_no_order_leaves_when_the_fresh_reading_is_not_usable(
        tmp_path, break_it, label):
    """Sans lecture exploitable, on ne sait pas si l'ordre réduit ou
    augmente. Ne rien envoyer est le seul comportement correct."""
    switch = _armed(tmp_path)
    inner = FakeExchange()
    _hold(inner, "BTC", 2.0)
    break_it(inner)
    guarded = S.GuardedTransport(inner, switch=switch,
                                 order_journal=X.Journal(tmp_path / "o.jsonl"),
                                 now=lambda: NOW)
    with pytest.raises(X.ExecutionRefusal):
        guarded.place({"cloid": "0x1", "coin": "BTC", "side": -1, "qty": 1.0,
                       "reduce_only": True})
    assert inner.placed == [], label


class MisleadingExchange(FakeExchange):
    """Une lecture qui N'EST PAS exploitable et qui porte quand même des
    données plausibles.

    C'est le cas qui sépare vraiment les deux gardes. Avec une doublure qui
    ne rend rien quand la lecture échoue, le garde « position nulle »
    refuse tout seul et le contrôle de LISIBILITÉ semble superflu — il ne
    l'est que grâce à la forme du faux. Une vraie réponse d'erreur peut
    très bien charrier des chiffres.
    """

    def snapshot(self):
        self.snapshots += 1
        return {"outcome": "unknown", "open": [], "fills": [],
                "positions": [{"coin": "BTC", "net": 2.0}]}


def test_an_unusable_reading_blocks_even_when_it_carries_plausible_numbers(
        tmp_path):
    """LE CONTRÔLE DE LISIBILITÉ DOIT REFUSER SEUL.

    L'ordre ci-dessous réduirait parfaitement la position que la réponse
    annonce. Le seul motif de refus disponible est que cette réponse ne
    dit pas qu'elle a réussi — et c'est exactement le motif qui doit
    suffire.

    (Mutation P2 « une lecture inexploitable n'empêche plus l'envoi » — elle
    a survécu à la première campagne : c'est le test qui était faible.)
    """
    inner = MisleadingExchange()
    guarded = S.GuardedTransport(inner, switch=_armed(tmp_path),
                                 order_journal=X.Journal(tmp_path / "o.jsonl"),
                                 now=lambda: NOW)
    with pytest.raises(X.ExecutionRefusal):
        guarded.place({"cloid": "0x1", "coin": "BTC", "side": -1, "qty": 1.0,
                       "reduce_only": True})
    assert inner.placed == []


def test_a_disarmed_switch_lets_every_order_through(tmp_path):
    """LA CONTREPARTIE, SANS LAQUELLE LE GARDE SERAIT UN MUR.

    Un garde qui bloque aussi quand il n'est pas armé passerait tous les
    tests ci-dessus en n'étant qu'une panne.
    """
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    executor.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(inner.placed) == 1
    assert inner.snapshots == 0, "une lecture a été faite sans nécessité"


# ============================================ P3 · absent = ARMÉ, et le reste

def test_a_switch_state_that_does_not_exist_yet_means_armed(tmp_path):
    """Un VPS remis à zéro n'a pas d'état. Le lire comme « désarmé » ferait
    partir des ordres au premier démarrage venu."""
    verdict = _switch(tmp_path, "jamais-écrit.jsonl").state(now=NOW)
    assert verdict["state"] == S.ARMED


def test_a_torn_switch_state_means_armed_AND_says_it_needs_recovery(
        tmp_path):
    """DEUX FAITS, PAS UN.

    Rattraper l'illisible pour rendre « armé » sans dire pourquoi
    reproduirait un vert par absence à l'envers : le journal resterait
    cassé, et personne ne l'apprendrait.
    """
    path = tmp_path / "switch.jsonl"
    switch = S.Switch(path, max_silence_s=900)
    switch.beat(now=NOW)
    switch.disarm(why="ok", authorisation=AUTHORISATION, now=NOW)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write('{"event": "beat", "t": 178')

    verdict = S.Switch(path, max_silence_s=900).state(now=NOW)
    assert verdict["state"] == S.ARMED
    assert verdict["needs_recovery"] is True


def test_only_an_authorised_disarm_disarms(tmp_path):
    """Le désarmement est la seule opération qui rend du risque possible :
    elle exige d'être nommée."""
    switch = _switch(tmp_path)
    switch.beat(now=NOW)
    for missing in (None, "", "   "):
        with pytest.raises(X.ExecutionRefusal):
            switch.disarm(why="parce que", authorisation=missing, now=NOW)
        assert switch.state(now=NOW)["state"] == S.ARMED


def test_a_disarm_the_file_does_not_confirm_does_not_disarm(tmp_path):
    """ÉCRIRE N'EST PAS AVOIR DÉSARMÉ.

    Le désarmement n'est acquis que lorsqu'une RELECTURE le confirme. Ici
    le journal porte déjà une ligne illisible : l'écriture réussit, la
    relecture ne peut pas conclure, et le désarmement doit donc échouer
    bruyamment au lieu de laisser croire qu'il a eu lieu.
    """
    path = tmp_path / "switch.jsonl"
    switch = S.Switch(path, max_silence_s=900)
    switch.beat(now=NOW)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write('{"event": "beat", "t": 178')

    with pytest.raises(X.ExecutionRefusal):
        switch.disarm(why="test", authorisation=AUTHORISATION, now=NOW)
    assert switch.state(now=NOW)["state"] == S.ARMED


def test_a_crash_at_any_point_of_a_disarm_leaves_the_switch_armed(tmp_path):
    """LE SENS DE LA PANNE EST TOUJOURS LE MÊME : vers l'armement.

    Le désarmement écrit ; une panne pendant cette écriture ne doit jamais
    laisser un état qui se relit « désarmé » alors que la procédure n'est
    pas allée au bout.
    """
    n_dirs = [0]

    def prepare():
        work = tmp_path / f"disarm-{n_dirs[0]}"
        n_dirs[0] += 1
        work.mkdir()
        S.Switch(work / "switch.jsonl", max_silence_s=900).beat(now=NOW)
        return work

    def act(work):
        S.Switch(work / "switch.jsonl", max_silence_s=900).disarm(
            why="reprise", authorisation=AUTHORISATION, now=NOW)

    for n, work, crashed in every_crash_point(prepare, act):
        switch = S.Switch(work / "switch.jsonl", max_silence_s=900)
        verdict = switch.state(now=NOW)
        if verdict["state"] != S.DISARMED:
            assert verdict["state"] == S.ARMED
            continue
        # S'il est désarmé, c'est qu'un enregistrement ENTIER le porte :
        # jamais un désarmement sur la foi d'une ligne à moitié écrite.
        last = [r for r in switch.records() if r["event"] == "disarm"][-1]
        assert str(last.get("authorisation") or "").strip(), (
            f"point de panne {n} : désarmé par un enregistrement incomplet")
        assert not crashed or n > 0


def test_a_stale_heartbeat_arms_without_any_external_service(tmp_path):
    """LA SURVEILLANCE NE DÉPEND D'AUCUN SERVICE.

    L'expiration se lit sur le journal et sur l'heure, ici même. Aucun
    appel réseau, aucun ordonnanceur, aucune Action : un quota épuisé ou un
    service en panne ne peut donc pas faire ressembler le silence à la
    santé.
    """
    switch = _disarmed(tmp_path)
    assert switch.state(now=NOW + 60)["state"] == S.DISARMED
    assert switch.state(now=NOW + 100_000)["state"] == S.ARMED


def test_an_absent_heartbeat_is_stale_not_fresh(tmp_path):
    """Absent n'est pas frais — la même règle que partout ailleurs ici."""
    switch = _switch(tmp_path)
    switch.disarm(why="test", authorisation=AUTHORISATION, now=NOW)
    assert switch.state(now=NOW)["state"] == S.ARMED


def test_a_restart_reads_the_same_verdict_from_the_file(tmp_path):
    """L'état est une fonction du fichier, jamais d'un souvenir."""
    path = tmp_path / "switch.jsonl"
    first = S.Switch(path, max_silence_s=900)
    first.beat(now=NOW)
    first.disarm(why="test", authorisation=AUTHORISATION, now=NOW)
    assert S.Switch(path, max_silence_s=900).state(now=NOW) == \
        first.state(now=NOW)


# ================== P4 · redémarrage avec position ouverte

def test_a_restart_with_an_open_position_reconciles_to_the_exchange_view(
        tmp_path):
    """LE REDÉMARRAGE QUI COMPTE : le processus meurt en tenant une
    position, et ce qu'il retrouve doit être ce que l'exchange porte."""
    switch = _disarmed(tmp_path)
    executor, inner = _machine(tmp_path, switch)
    inner.place_filled = 3.0
    opened = executor.open_position(coin="BTC", side=1, qty=3.0,
                                    boundary=BOUNDARY)
    inner.place_filled = None
    _hold(inner, "BTC", 3.0, opened["cloid"])

    # Même fichier, même exchange, processus neuf.
    restarted, _ = _machine(tmp_path, switch, inner=inner)
    assert restarted.exposure()["BTC"] == 3.0
    restarted.reconcile()
    assert restarted.exposure()["BTC"] == 3.0
    assert restarted.orders()[opened["cloid"]]["phase"] == X.RECONCILED
