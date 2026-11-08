"""LE TRANSPORT HYPERLIQUID — les trois issues, et le secret qui ne sort pas.

Aucun de ces tests ne touche le réseau ni n'a besoin d'une vraie clé : le
signataire et le lecteur HTTP sont des paramètres du constructeur, pas des
attributs qu'on écrase après coup. Ce qui est vérifié est ce qui atteint
réellement le SDK, et ce que le transport rapporte de ce qu'il a reçu.

CE QUE CE FICHIER TIENT
------------------------
  P3. Accepté, rejeté et inconnu sont trois résultats distincts pour
      placement, annulation et consultation — plus une quatrième chose qui
      n'est aucune des trois : « le contrôle n'a pas pu s'exécuter ».
  P4. Une réponse illisible rend l'issue INCONNUE. Jamais « refusé »,
      jamais « accepté », jamais une liste vide.

LES DEUX CONNAISSANCES D'EXCHANGE QU'IL NE FAUT PAS REPERDRE
-------------------------------------------------------------
1. Hyperliquid répond `status: ok` au niveau de la REQUÊTE même quand
   l'ordre est refusé ; le refus réel est niché dans
   `response.data.statuses[i].error`. Lire le statut de surface fait
   revenir un ordre REJETÉ comme un succès.
2. Un historique d'exécutions plafonné tronque en silence. Un historique
   qui touche son plafond ne prouve l'absence de rien — le transport rend
   alors `None`, et le noyau sait que rien n'est établi.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import hl_transport as HL    # noqa: E402

#: Une chaîne qui RESSEMBLE à une clé et n'en est pas une. Elle ne sert
#: qu'à vérifier qu'elle ne ressort nulle part.
FAKE_KEY = "0x" + "ab" * 32
ACCOUNT = "0x00000000000000000000000000000000000000ff"

OK_RESTING = {"status": "ok", "response": {"data": {"statuses": [
    {"resting": {"oid": 77}}]}}}
OK_FILLED = {"status": "ok", "response": {"data": {"statuses": [
    {"filled": {"oid": 78, "totalSz": "2.0", "avgPx": "63000"}}]}}}
NESTED_REFUSAL = {"status": "ok", "response": {"data": {"statuses": [
    {"error": "Insufficient margin to place order."}]}}}
#: LE SUCCÈS DOCUMENTÉ DE `cancelByCloid` — une chaîne, pas un
#: enregistrement. La forme positive n'est pas la même selon le verbe, et
#: un décodeur qui les confond accepte la forme d'un envoi comme une
#: annulation certaine.
OK_CANCEL = {"status": "ok", "response": {"type": "cancel", "data": {
    "statuses": ["success"]}}}


class FakeSigner:
    """Le SDK Hyperliquid, réduit à ce que le transport lui demande. Il
    enregistre les arguments REÇUS : c'est la frontière où l'ordre part
    vraiment, donc la seule où le contrat se vérifie."""

    _RESTING = object()

    def __init__(self, answer=_RESTING, boom=None):
        self.calls, self.prices = [], []
        self.answer = OK_RESTING if answer is FakeSigner._RESTING else answer
        self.boom = boom

    def _go(self, record):
        self.calls.append(record)
        if self.boom is not None:
            raise self.boom
        return self.answer

    def market_open(self, coin, is_buy, sz, px, slippage, **kw):
        return self._go({"m": "market_open", "coin": coin, "is_buy": is_buy,
                         "sz": sz, "px": px, **kw})

    def order(self, coin, is_buy, sz, px, kind, **kw):
        self.prices.append(px)
        return self._go({"m": "order", "coin": coin, "is_buy": is_buy,
                         "sz": sz, "kind": kind, **kw})

    def cancel_by_cloid(self, coin, cloid):
        return self._go({"m": "cancel", "coin": coin, "cloid": cloid})


def fake_http(answers, boom=None):
    """Un lecteur d'endpoints publics : un dictionnaire type → réponse."""
    def read(body):
        if boom is not None:
            raise boom
        return answers[body["type"]]
    return read


def transport(signer=None, http=None, network="testnet", **kw):
    return HL.HyperliquidTransport(
        network, account_address=ACCOUNT, signer=signer,
        http=http or fake_http({"openOrders": [], "clearinghouseState": {"assetPositions": []},
                                "userFills": [], "allMids": {"BTC": "100000"}}), **kw)


# ======================================================== P3 · trois issues

@pytest.mark.parametrize("verb", ["place", "cancel", "snapshot"])
def test_a_verb_reports_three_outcomes_the_caller_can_tell_apart(verb):
    """LES TROIS SITUATIONS SONT DÉFINIES PAR LA PROPRIÉTÉ, PAS PAR LE CODE.

    Une réponse propre est un succès ; une réponse dont l'exchange dit
    lui-même qu'il refuse est un refus ; pas de réponse du tout est une
    issue inconnue. Trois situations, trois valeurs, et l'appelant les
    distingue sans lire un message.
    """
    #: a market exit reads its reference mid before sending (M1): the scenes serve one, and the « unknown » of
    #: `place` is the signer's silence, after that read
    clean = {"openOrders": [], "clearinghouseState": {"assetPositions": []},
             "userFills": [], "allMids": {"BTC": "100000"}}
    scenes = {
        "accepted": dict(signer=FakeSigner(OK_CANCEL if verb == "cancel"
                                           else OK_RESTING),
                         http=fake_http(clean)),
        "rejected": dict(signer=FakeSigner(NESTED_REFUSAL),
                         http=fake_http({"openOrders": {"error": "no user"},
                                         "clearinghouseState": {"assetPositions": []},
                                         "userFills": [], "allMids": {"BTC": "100000"}})),
        "unknown": dict(signer=FakeSigner(boom=ConnectionError("coupure")),
                        http=fake_http(clean, boom=None if verb == "place" else TimeoutError("silence"))),
    }
    seen = {}
    for expected, kit in scenes.items():
        tx = transport(**kit)
        if verb == "place":
            got = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1,
                            "qty": 1.0, "reduce_only": False})
        elif verb == "cancel":
            got = tx.cancel("0x1", "BTC")
        else:
            got = tx.snapshot()
        seen[expected] = got["outcome"]

    assert seen == {"accepted": "accepted", "rejected": "rejected",
                    "unknown": "unknown"}, f"{verb} : {seen}"


@pytest.mark.parametrize("verb", ["place", "cancel", "snapshot"])
def test_a_transport_that_could_not_ask_reports_no_outcome_at_all(
        monkeypatch, verb):
    """LE « VERT PAR ABSENCE », FERMÉ SUR LES TROIS VERBES.

    Sans clé et sans compte, aucun de ces appels n'atteint l'exchange. Les
    convertir en issue — même en « inconnu » — rendrait un verdict sur une
    question jamais posée, et un contrôle qui n'appelle rien serait le
    mieux noté de tous.
    """
    # Les DEUX variables sont retirées : avec un compte hérité de
    # l'environnement, `snapshot` partirait vraiment sur le réseau. Un test
    # qui peut appeler l'exchange n'est pas un test.
    monkeypatch.delenv(HL.KEY_ENV, raising=False)
    monkeypatch.delenv(HL.ACCOUNT_ENV, raising=False)
    tx = HL.HyperliquidTransport("testnet", account_address=None)
    with pytest.raises(X.TransportUnavailable):
        if verb == "place":
            tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 1.0,
                      "reduce_only": False})
        elif verb == "cancel":
            tx.cancel("0x1", "BTC")
        else:
            tx.snapshot()


# ============================================ P4 · l'illisible est inconnu

def test_a_refusal_hidden_under_an_ok_status_is_seen_as_a_refusal():
    """Le refus réel est niché sous un `status: ok` de requête. Lire le
    statut de surface fait revenir un ordre REJETÉ comme un succès, et
    l'exécuteur le croit soumis alors qu'il n'a jamais existé."""
    tx = transport(signer=FakeSigner(NESTED_REFUSAL))
    out = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 1.0,
                    "reduce_only": False})
    assert out["outcome"] == "rejected"


@pytest.mark.parametrize("junk", ["ok", None, 42, [], {"statut": "peut-être"},
                                  {"status": "ok", "response": "surprise"}])
def test_a_response_that_cannot_be_read_is_unknown_and_never_a_refusal(junk):
    """UNE RÉPONSE QU'ON NE SAIT PAS LIRE N'EST PAS UN REFUS.

    Le refus est un FAIT de l'exchange : il libère le coin et autorise à
    réessayer plus tard. L'illisible n'établit rien — l'ordre a pu partir.
    Ranger l'un dans l'autre, c'est déclarer plat ce dont on ne sait rien.
    """
    tx = transport(signer=FakeSigner(junk))
    out = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 1.0,
                    "reduce_only": False})
    assert out["outcome"] == "unknown", junk


def test_an_order_filled_on_arrival_reports_the_quantity_it_got():
    """Un ordre au marché peut s'exécuter dans la réponse même. Ne pas la
    lire laisserait une position ouverte face à une exposition affichée à
    zéro, jusqu'à la réconciliation suivante."""
    tx = transport(signer=FakeSigner(OK_FILLED))
    out = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 2.0,
                    "reduce_only": False})
    assert out["outcome"] == "accepted" and out["filled_qty"] == 2.0


def test_a_live_order_without_an_identifier_makes_the_reading_unusable():
    """§2ter.3.4 — une ligne SANS `oid` lisible rend la lecture ENTIÈRE
    inutilisable. Elle n'est ni filtrée (l'ordre vivant disparaîtrait), ni
    remontée anonyme.

    REMPLACE `test_a_live_order_without_an_identifier_survives_into_the_snapshot`
    (#407). La propriété — « une ligne qu'on ne sait pas rattacher ne se
    filtre jamais » — est INCHANGÉE ; ce qui change est la clé. #407
    rapprochait par `cloid` et devait donc accepter une ligne sans `cloid`,
    puisque la documentation n'en promet aucun (classe D). Le
    rapprochement se fait maintenant par `oid`, que `openOrders` rend
    toujours : son absence est une réponse malformée, et le contrat
    ferme plus fort qu'avant au lieu de fermer moins.
    """
    tx = transport(http=fake_http({
        "openOrders": [{"coin": "BTC", "sz": "1.0"},
                       {"coin": "ETH", "oid": 12, "sz": "2.0"}],
        "clearinghouseState": {"assetPositions": []},
        "userFills": []}))
    reading = tx.snapshot()
    assert reading["outcome"] == "unknown"
    assert "open" not in reading, "une lecture inutilisable a rendu des lignes"


def test_a_position_keeps_the_sign_the_exchange_gave_it():
    """Un short rendu positif serait une exposition inversée, et la
    protection partirait du mauvais côté."""
    tx = transport(http=fake_http({
        "openOrders": [],
        "clearinghouseState": {"assetPositions": [
            {"position": {"coin": "BTC", "szi": "-2.5"}},
            {"position": {"coin": "ETH", "szi": "1.5"}},
            {"position": {"coin": "SOL", "szi": "0"}}]},
        "userFills": []}))
    nets = {p["coin"]: p["net"] for p in tx.snapshot()["positions"]}
    assert nets == {"BTC": -2.5, "ETH": 1.5}


@pytest.mark.parametrize("szi", [None, "", "beaucoup", {}, [], "NaN", "inf"])
def test_a_position_size_that_cannot_be_read_makes_the_reading_undetermined(
        szi):
    """UNE TAILLE ILLISIBLE N'EST NI ZÉRO, NI « PAS DE POSITION ».

    Les traiter pareil fait disparaître du snapshot une position réellement
    ouverte dont un seul champ est malformé. Le noyau croit alors le coin
    plat et lève sa protection — l'unique erreur qui coûte, par le chemin
    le plus discret qui soit.
    """
    tx = transport(http=fake_http({
        "openOrders": [],
        "clearinghouseState": {"assetPositions": [
            {"position": {"coin": "BTC", "szi": szi}}]},
        "userFills": []}))
    assert tx.snapshot()["outcome"] == "unknown", szi


def test_a_position_the_exchange_reports_as_flat_is_simply_absent():
    """La contrepartie, sans laquelle le garde précédent bloquerait tout :
    un `szi` lisible et nul est une vraie absence de position."""
    tx = transport(http=fake_http({
        "openOrders": [],
        "clearinghouseState": {"assetPositions": [
            {"position": {"coin": "SOL", "szi": "0"}}]},
        "userFills": []}))
    snap = tx.snapshot()
    assert snap["outcome"] == "accepted" and snap["positions"] == []


@pytest.mark.parametrize("row", ["une ligne", 42, None, ["BTC", 1.0]])
def test_an_order_row_that_is_not_even_a_record_makes_the_reading_undetermined(
        row):
    """L'écarter en silence ferait disparaître un ordre vivant, et le noyau
    conclurait à une position plate. La promesse « une ligne sans
    identifiant remonte telle quelle » ne vaut que si AUCUNE ligne ne
    disparaît."""
    tx = transport(http=fake_http({
        "openOrders": [{"coin": "ETH", "oid": 12, "sz": "2.0"}, row],
        "clearinghouseState": {"assetPositions": []},
        "userFills": []}))
    assert tx.snapshot()["outcome"] == "unknown", row


@pytest.mark.parametrize("row", ["surprise",
                                 {"oid": 13, "coin": "BTC",
                                  "sz": "beaucoup"}])
def test_a_fill_row_that_cannot_be_read_makes_the_reading_undetermined(row):
    """Une exécution dont on ne sait pas lire la quantité ne s'additionne
    pas. La même règle que pour les deux listes voisines : ce qu'on ne sait
    pas lire rend la lecture inutilisable, jamais silencieusement vide."""
    tx = transport(http=fake_http({
        "openOrders": [],
        "clearinghouseState": {"assetPositions": []},
        "userFills": [{"oid": 12, "coin": "BTC", "sz": "1.0",
                       "time": T_FILL}, row]}))
    assert tx.snapshot()["outcome"] == "unknown", row


#: Un horodatage d'exchange réel : le premier fill ETH du 2026-09-12.
T_FILL = 1789197718524


def test_each_fill_carries_its_exchange_timestamp():
    """R9 — le noyau ne peut dater un fill que si le transport garde son
    `time` : sans lui, la fenêtre de §2ter.3.3 n'a rien à comparer."""
    tx = transport(http=fake_http({
        "openOrders": [],
        "clearinghouseState": {"assetPositions": []},
        "userFills": [{"oid": 12, "coin": "BTC", "sz": "1.0",
                       "time": T_FILL, "tid": 7}]}))
    assert tx.snapshot()["fills"] == [
        {"oid": 12, "coin": "BTC", "qty": 1.0, "time": T_FILL}]


@pytest.mark.parametrize("when", [None, "1789197718524", 1.5, True, -1],
                         ids=["nulle", "chaîne", "flottant", "booléen",
                              "négative"])
def test_a_fill_without_a_readable_timestamp_makes_the_reading_undetermined(
        when):
    """R9 point 2 — une date illisible n'est jamais historique par défaut :
    le transport refuse la ligne, et la lecture entière devient
    inutilisable, comme pour un `oid` ou une quantité illisibles."""
    ligne = {"oid": 12, "coin": "BTC", "sz": "1.0", "time": when}
    for row in (ligne, {k: v for k, v in ligne.items() if k != "time"}):
        tx = transport(http=fake_http({
            "openOrders": [],
            "clearinghouseState": {"assetPositions": []},
            "userFills": [row]}))
        assert tx.snapshot()["outcome"] == "unknown", row


def test_a_fill_history_at_its_cap_proves_the_absence_of_nothing():
    """Un historique plafonné tronque en silence. Le rendre tel quel
    laisserait conclure « cet ordre n'a jamais abouti » à partir d'une
    liste qui s'arrête avant lui — le défaut qui a contaminé une campagne
    entière sur le funding."""
    full = [{"oid": 5000 + i, "coin": "BTC", "sz": "1.0", "time": T_FILL}
            for i in range(HL.FILLS_CAP)]
    tx = transport(http=fake_http({"openOrders": [],
                                   "clearinghouseState": {"assetPositions": []},
                                   "userFills": full}))
    assert tx.snapshot()["fills"] is None

    tx2 = transport(http=fake_http({"openOrders": [],
                                    "clearinghouseState": {"assetPositions": []},
                                    "userFills": full[:-1]}))
    assert isinstance(tx2.snapshot()["fills"], list)


# ================================================== le contrat vers le SDK

def test_the_order_reaches_the_sdk_with_its_side_size_and_identifier():
    """`reduce_only` n'était jamais transmis au SDK dans la livraison
    rejetée : une FERMETURE partait comme une ouverture en sens inverse,
    donc doublait l'exposition au lieu de la solder. L'assertion porte sur
    ce que le SDK reçoit — pas sur ce que le code a l'air de faire."""
    sdk = FakeSigner()
    tx = transport(signer=sdk)
    tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 2.0,
              "reduce_only": False})
    tx.place({"cloid": "0x2", "coin": "BTC", "side": -1, "qty": 2.0,
              "reduce_only": True})

    ouverture, fermeture = sdk.calls
    assert ouverture["is_buy"] is True and ouverture["reduce_only"] is False
    assert fermeture["is_buy"] is False and fermeture["reduce_only"] is True
    assert [c["cloid"] for c in sdk.calls] == ["0x1", "0x2"]
    assert [c["sz"] for c in sdk.calls] == [2.0, 2.0]


@pytest.mark.parametrize("side,buys", [(-1, False), (1, True)])
def test_a_stop_reaches_the_sdk_as_a_reducing_trigger_on_the_given_side(
        side, buys):
    """Le sens du stop vient de l'appelant, qui seul connaît la position à
    protéger. Le déduire d'un défaut ici serait une supposition, et une
    supposition dans ce sens double la position."""
    sdk = FakeSigner()
    tx = transport(signer=sdk)
    tx.place({"cloid": "0x9", "coin": "BTC", "side": side, "qty": 1.0,
              "reduce_only": True, "kind": "stop", "trigger_px": 70000.0})
    call = sdk.calls[0]
    assert call["m"] == "order" and call["is_buy"] is buys
    assert call["reduce_only"] is True
    assert call["kind"]["trigger"]["triggerPx"] == 70000.0
    assert call["kind"]["trigger"]["tpsl"] == "sl"


@pytest.mark.parametrize("side,buys", [(-1, False), (1, True)])
def test_a_take_profit_reaches_the_sdk_as_a_resting_reducing_limit(side, buys):
    """LA VENTE À LA TARGET REPOSE DANS LE CARNET : un ordre limite `Gtc`
    au prix de la Target, reduce-only. Ni un ordre au marché, ni un
    déclencheur : il ne s'exécute qu'à son prix, ou pas du tout."""
    sdk = FakeSigner()
    tx = transport(signer=sdk)
    tx.place({"cloid": "0x7", "coin": "BTC", "side": side, "qty": 1.0,
              "reduce_only": True, "kind": "take_profit",
              "limit_px": 61000.0})
    call = sdk.calls[0]
    assert call == {"m": "order", "coin": "BTC", "is_buy": buys, "sz": 1.0,
                    "kind": {"limit": {"tif": "Gtc"}}, "reduce_only": True,
                    "cloid": "0x7"}
    assert sdk.prices == [61000.0]


# =============================================== le réseau et le secret

def test_an_unknown_network_is_refused():
    """Un défaut serait la valeur utilisée le jour où quelqu'un oublie de
    la passer. Si ce défaut est le testnet, on croit tester en production ;
    si c'est le mainnet, on envoie de l'argent réel en croyant tester."""
    with pytest.raises(X.TransportUnavailable):
        HL.HyperliquidTransport("prod", account_address=ACCOUNT)


def test_the_testnet_and_the_mainnet_are_two_different_endpoints():
    t = HL.HyperliquidTransport("testnet", account_address=ACCOUNT)
    m = HL.HyperliquidTransport("mainnet", account_address=ACCOUNT,
                                i_know_this_is_real=True)
    assert "testnet" in t.base and "testnet" not in m.base
    assert t.base != m.base


def test_the_mainnet_needs_a_word_that_cannot_be_typed_by_accident():
    """Un booléen n'empêche pas une bêtise volontaire ; il empêche
    l'involontaire, qui est celle qui arrive."""
    with pytest.raises(X.TransportUnavailable):
        HL.HyperliquidTransport("mainnet", account_address=ACCOUNT)


def test_the_key_never_appears_in_the_object_or_in_what_comes_out_of_it(
        monkeypatch):
    """Un objet qui porte le secret finit par l'imprimer — dans une trace,
    un debug, un rapport."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE_KEY)
    tx = HL.HyperliquidTransport("testnet", account_address=ACCOUNT)
    assert FAKE_KEY not in repr(tx)
    assert FAKE_KEY not in json.dumps({k: str(v) for k, v in vars(tx).items()})


def test_a_key_that_leaked_into_a_third_party_message_is_masked(monkeypatch):
    """Le filet pour ce qu'on ne contrôle pas : la trace d'exception d'une
    bibliothèque tierce. On ne compte pas dessus — on compte sur le fait de
    ne jamais mettre la clé dans un message — mais un filet qui ne sert
    jamais ne coûte rien."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE_KEY)
    sdk = FakeSigner(boom=RuntimeError(f"échec de signature avec {FAKE_KEY}"))
    tx = transport(signer=sdk)
    out = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 1.0,
                    "reduce_only": False})
    assert out["outcome"] == "unknown"
    assert FAKE_KEY not in json.dumps(out)


def test_an_error_message_from_the_exchange_never_carries_the_key(monkeypatch):
    monkeypatch.setenv(HL.KEY_ENV, FAKE_KEY)
    tx = transport(signer=FakeSigner(
        {"status": "err", "response": f"clé refusée : {FAKE_KEY}"}))
    out = tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "qty": 1.0,
                    "reduce_only": False})
    assert FAKE_KEY not in json.dumps(out)


# -- the isolated margin (Vincent, 2026-10-08) ---------------------------------------------

class _Levier:
    def __init__(self, answer=None, raises=None):
        self.answer, self.raises, self.calls = answer, raises, []

    def update_leverage(self, leverage, name, is_cross=True):
        self.calls.append((leverage, name, is_cross))
        if self.raises:
            raise self.raises
        return self.answer


@pytest.mark.parametrize("signer,want", [
    (_Levier({"status": "ok", "response": {"type": "default"}}), {"outcome": "accepted"}),
    (_Levier({"status": "err", "response": "Cannot switch leverage type with open position."}),
     {"outcome": "rejected", "why": "Cannot switch leverage type with open position."}),
    (_Levier(raises=TimeoutError("read timed out")),
     {"outcome": "unknown", "why": "TimeoutError: read timed out"}),
    (_Levier("?"), {"outcome": "unknown", "why": "unexpected answer shape"}),
], ids=["ok", "err", "exception", "shape"])
def test_an_isolated_leverage_setting_has_three_outcomes(signer, want):
    from openinterests.research.machine.hl_transport import HyperliquidTransport
    tx = HyperliquidTransport("testnet", account_address="0x" + "c2" * 20, signer=signer)
    assert tx.set_isolated_leverage("AVAX", 4) == want
    assert signer.calls == [(4, "AVAX", False)]


# ============================================================================
# MODIFY (manual trade mandate §0decies; Testnet trial of 2026-11-08)
# ============================================================================

PARENT_C, CHILD_C = "0x" + "a1" * 16, "0x" + "c1" * 16
MODIFY = [{"cloid": PARENT_C, "coin": "BTC", "side": 1, "qty": 0.0091, "limit_px": 1743.9, "trigger_px": None,
           "reduce_only": False, "kind": None},
          {"cloid": CHILD_C, "coin": "BTC", "side": -1, "qty": 0.0091, "limit_px": 1656.7, "trigger_px": 1656.7,
           "reduce_only": True, "kind": "stop"}]
#: THE ANSWER THE TRIAL READ: one status per request, each its new oid under the same cloid
OK_MODIFIED = {"status": "ok", "response": {"type": "order", "data": {"statuses": [
    {"resting": {"oid": 64843635146, "cloid": PARENT_C}}, {"resting": {"oid": 64843639138, "cloid": CHILD_C}}]}}}


class ModifySigner(FakeSigner):
    def bulk_modify_orders_new(self, modify_requests):
        return self._go({"m": "batchModify", "requests": modify_requests})


def test_a_modify_reaches_the_sdk_by_cloid_the_parent_a_limit_the_child_its_stop():
    sdk = ModifySigner(OK_MODIFIED)
    got = transport(signer=sdk).modify(MODIFY)
    assert got == [{"outcome": HL.ACCEPTED, "oid": 64843635146}, {"outcome": HL.ACCEPTED, "oid": 64843639138}]
    parent, child = sdk.calls[0]["requests"]
    assert parent["oid"] == PARENT_C and parent["order"] == {
        "coin": "BTC", "is_buy": True, "sz": 0.0091, "limit_px": 1743.9, "order_type": {"limit": {"tif": "Gtc"}},
        "reduce_only": False, "cloid": PARENT_C}
    assert child["oid"] == CHILD_C and child["order"]["order_type"] == {
        "trigger": {"triggerPx": 1656.7, "isMarket": True, "tpsl": "sl"}}
    assert child["order"]["is_buy"] is False and child["order"]["reduce_only"] is True


def test_a_modify_reports_each_request_s_outcome_and_never_a_guess():
    refused = {"status": "ok", "response": {"type": "order", "data": {"statuses": [
        {"error": "Cannot modify canceled or filled order"}, {"resting": {"oid": 7}}]}}}
    assert [g["outcome"] for g in transport(signer=ModifySigner(refused)).modify(MODIFY)] == [HL.REJECTED, HL.ACCEPTED]
    one = {"status": "ok", "response": {"type": "order", "data": {"statuses": [{"resting": {"oid": 7}}]}}}
    assert [g["outcome"] for g in transport(signer=ModifySigner(one)).modify(MODIFY)] == [HL.UNKNOWN, HL.UNKNOWN]
    boom = transport(signer=ModifySigner(boom=ConnectionError("coupure"))).modify(MODIFY)
    assert [g["outcome"] for g in boom] == [HL.UNKNOWN, HL.UNKNOWN]
    assert [g["outcome"] for g in transport(signer=ModifySigner({"status": "err"})).modify(MODIFY)] == [HL.UNKNOWN] * 2



def test_a_modify_is_signed_with_its_expiry_then_cleared():
    """Consolidated review of lot B: a change arriving after the book was read unchanged must be refused by the
    exchange — signed with the send's 30 s, cleared after the call."""
    import time as _t

    class Expiring(ModifySigner):
        def __init__(self, answer):
            super().__init__(answer)
            self.expiry, self.during = "unset", None

        def set_expires_after(self, v):
            self.expiry = v

        def bulk_modify_orders_new(self, modify_requests):
            self.during = self.expiry
            return super().bulk_modify_orders_new(modify_requests)
    sdk = Expiring(OK_MODIFIED)
    now = int(_t.time() * 1000)
    transport(signer=sdk).modify(MODIFY)
    assert now + 29_000 <= sdk.during <= now + 31_000 and sdk.expiry is None
