"""LE CONTRAT D'IDENTITÉ DES ORDRES — clause par clause, hors ligne.

`MACHINE-V2.md` §2ter.2 à §2ter.4, lot **L1** de §2quater.6. Chaque test de
ce fichier matérialise UNE clause du texte gelé, et son nom dit laquelle.

CE QUE CE FICHIER TIENT, ET QUE #407 NE TENAIT PAS
---------------------------------------------------
#407 rapproche les ordres ouverts et les exécutions par le `cloid` — un
contrat que la documentation d'Hyperliquid n'établit nulle part
(§2ter.3.1, classe D). Ici l'identité du FAIT D'EXCHANGE est l'`oid`, et le
`cloid` ne sert qu'à retrouver l'`oid` quand l'accusé s'est perdu.

LES QUATRE MENSONGES QUE CES TESTS INTERDISENT
------------------------------------------------
1. « l'ordre n'est pas dans les ordres ouverts, donc il n'a jamais
   abouti » — l'absence n'établit rien (§2ter.4.2) ;
2. « le statut est terminal, donc il n'y a pas eu d'exécution » — toute la
   famille des annulations peut suivre un partiel (§2ter.4.1) ;
3. « `unknownOid` veut dire jamais arrivé » — son sens pour un ordre qu'on
   vient d'envoyer n'est pas documenté (§2ter.2.4) ;
4. « ce statut inconnu ressemble à une annulation » — tout statut absent de
   la table vaut `UNKNOWN` (§2ter.4.3).

AUCUN APPEL RÉEL À HYPERLIQUID
-------------------------------
Le transport est injecté. Ce qui est vérifié est un effet : des lignes de
journal, une exposition rendue, des ordres REÇUS par le transport, une
lecture refusée.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import hl_transport as HL    # noqa: E402
from tests.crash_harness import crash_after, every_crash_point   # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
ACCOUNT = "0x00000000000000000000000000000000000000ff"

#: L'`oid` que le faux exchange rend par défaut à l'acceptation.
OID = 991_733

#: L'horodatage d'exchange d'un fill lu par le vrai transport (R9) : sans
#: lui, la ligne serait illisible pour une autre raison que celle testée.
T_FILL = 1789197718524


class FakeExchange:
    """L'exchange, piloté fait par fait — et il rend des `oid`.

    Il enregistre ce qu'il a REÇU : les ordres partis, les annulations, les
    consultations. C'est l'oracle de « rien n'est parti » et de « la
    consultation a bien eu lieu ».
    """

    def __init__(self):
        self.placed, self.cancelled, self.consulted = [], [], []
        self.snapshots = 0
        self.place_outcome = "accepted"
        self.place_oid = OID
        self.place_filled = None
        self.cancel_outcome = "accepted"
        self.snapshot_outcome = "accepted"
        self.unavailable = False
        self.open_rows, self.positions, self.fills = [], [], []
        #: `cloid` → réponse de `orderStatus`. Le défaut est le seul honnête :
        #: l'exchange ne connaît pas cet ordre, et ça n'établit RIEN.
        self.statuses: dict = {}

    def _guard(self):
        if self.unavailable:
            raise X.TransportUnavailable("rien à signer — rien n'a été demandé")

    def place(self, order):
        self._guard()
        self.placed.append(dict(order))
        out = {"outcome": self.place_outcome}
        if self.place_outcome == "accepted":
            if self.place_oid is not None:
                out["oid"] = self.place_oid
            if self.place_filled is not None:
                out["filled_qty"] = self.place_filled
        return out

    def cancel(self, cloid, coin):
        self._guard()
        self.cancelled.append((cloid, coin))
        return {"outcome": self.cancel_outcome}

    def order_status(self, cloid):
        self._guard()
        self.consulted.append(cloid)
        return dict(self.statuses.get(
            cloid, {"outcome": "accepted", "status": "unknownOid",
                    "oid": None}))

    def snapshot(self):
        self._guard()
        self.snapshots += 1
        if self.snapshot_outcome != "accepted":
            return {"outcome": self.snapshot_outcome}
        return {"outcome": "accepted",
                "open": [dict(r) for r in self.open_rows],
                "positions": [dict(p) for p in self.positions],
                "fills": (None if self.fills is None
                          else [dict(f) for f in self.fills])}

    # -- mise en scène --------------------------------------------------
    def says(self, cloid, status, oid=OID, outcome="accepted"):
        self.statuses[cloid] = {"outcome": outcome, "status": status,
                                "oid": oid}

    def flat(self):
        self.positions, self.fills, self.open_rows = [], [], []


def _in_service(journal, transport, candidate=CAND):
    """Un exécuteur MIS EN SERVICE, explicitement.

    Le coupe-circuit est ARMÉ PAR DÉFAUT : une machine qui n'a jamais rien
    journalisé n'a jamais rien désarmé non plus. Ces tests-ci portent sur
    autre chose, alors le désarmement est écrit ici — visible, comme il
    l'est en production, jamais implicite.
    """
    journal.append({"event": "unblock", "why": "mise en service (test)",
                    "candidate": candidate})
    return X.Executor(journal, transport, candidate=candidate)


@pytest.fixture
def core(tmp_path):
    x = FakeExchange()
    return _in_service(X.Journal(tmp_path / "orders.jsonl"), x), x


def _opened(e, x, coin="BTC", side=1, qty=1.0, boundary=BOUNDARY):
    """Une intention envoyée et accusée. Rend son `cloid`."""
    return e.open_position(coin=coin, side=side, qty=qty,
                           boundary=boundary)["cloid"]


def _events(e):
    return [ln["event"] for ln in e.journal.read()]


# ============================================================================
# §2ter.2.2 · l'accusé, et l'association `cloid ↔ oid` écrite AVANT la suite
# ============================================================================

def test_an_acknowledgement_carries_the_exchange_identifier_it_was_given(core):
    """§2ter.2.2 — sur `resting` ou `filled`, l'association `cloid ↔ oid`
    est écrite durablement. Le `cloid` identifie l'INTENTION ; l'`oid`
    identifie le FAIT D'EXCHANGE, et c'est lui qui rapproche tout le
    reste."""
    e, x = core
    cid = _opened(e, x)
    acks = [ln for ln in e.journal.read() if ln["event"] == "ack"]
    assert [ln.get("oid") for ln in acks] == [OID]
    assert e.orders()[cid]["oid"] == OID


def test_an_answer_without_a_readable_identifier_is_not_an_acknowledgement(
        core):
    """§2ter.2.2 — « une réponse sans `oid` lisible n'est pas un accusé ».

    L'accepter en ferait un ordre qu'on croit soumis et qu'on ne pourra
    plus jamais rapprocher : ni des ordres ouverts, ni des exécutions, qui
    ne portent que l'`oid`.
    """
    e, x = core
    x.place_oid = None
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == X.UNKNOWN
    assert "ack" not in _events(e)
    assert e.exposure()["BTC"] is X.UNDETERMINED


@pytest.mark.parametrize("junk", [None, "77", 77.5, True, [], {}])
def test_an_identifier_that_is_not_a_whole_number_is_no_identifier(tmp_path,
                                                                   junk):
    """§2ter.2.2 / §2ter.5 classe A — l'`oid` est un entier u64. Une chaîne,
    un flottant ou un booléen ne se rapprochent de rien : les ranger comme
    un identifiant ferait échouer le rapprochement en silence."""
    x = FakeExchange()
    x.place_oid = junk
    e = X.Executor(X.Journal(tmp_path / f"oid-{type(junk).__name__}.jsonl"),
                   x, candidate=CAND)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert "ack" not in _events(e), junk


def test_the_association_is_durable_before_the_next_call_to_the_transport(
        tmp_path):
    """§2ter.2.2 *testable* — « le journal porte `ack{cloid, oid}` AVANT le
    prochain appel au transport ».

    L'oracle est LE FICHIER, relu au moment exact où le second ordre part —
    pas un souvenir du processus, ni l'état rendu par l'objet. Un `fsync`
    est exigé en plus entre les deux appels : `flush()` seul ne vide que le
    tampon de Python.
    """
    x = FakeExchange()
    path = tmp_path / "o.jsonl"
    real_place, on_disk, ops = x.place, [], []

    with crash_after(10 ** 6, root=tmp_path) as counter:
        def watched(order):
            on_disk.append(path.read_text(encoding="utf-8")
                           if path.exists() else "")
            ops.append(list(counter.log))
            return real_place(order)

        x.place = watched
        e = _in_service(X.Journal(path), x)
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
        e.open_position(coin="ETH", side=1, qty=1.0, boundary=BOUNDARY)

    assert len(on_disk) == 2, "le transport n'a pas été appelé deux fois"
    lines = [json.loads(ln) for ln in on_disk[1].splitlines() if ln.strip()]
    acks = [ln for ln in lines if ln["event"] == "ack"]
    assert [ln.get("oid") for ln in acks] == [OID], (
        f"l'association n'était pas dans le fichier quand l'ordre suivant "
        f"est parti : {lines}")
    between = ops[1][len(ops[0]):]
    assert [op for op in between if op.startswith("fsync")], (
        f"l'écriture n'a pas été mise sur disque : {between}")


def test_no_crash_can_leave_an_acknowledgement_without_its_identifier(
        tmp_path):
    """§2ter.2.2 sous panne (P1/P8 étendues à la frontière d'accusé).

    On tue le processus à chaque écriture d'un envoi. À aucun point de
    panne le journal ne rend un accusé amputé de son `oid` : soit
    l'association est là entière, soit elle n'est pas là du tout et l'ordre
    reste INDÉTERMINÉ. Un accusé sans `oid` serait un ordre définitivement
    irrapprochable.
    """
    made, n_dirs = {}, [0]

    def prepare():
        d = tmp_path / f"ack-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        return d

    def act(d):
        x = FakeExchange()
        made[d] = x
        _in_service(X.Journal(d / "orders.jsonl"), x).open_position(
                       coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    points = every_crash_point(prepare, act)
    for n, d, _crashed in points:
        journal = X.Journal(d / "orders.jsonl")
        journal.quarantine_torn_tail()
        for line in journal.read():
            if line["event"] == "ack":
                assert isinstance(line.get("oid"), int) \
                    and not isinstance(line.get("oid"), bool), \
                    f"point de panne {n} : accusé sans oid exploitable {line}"


def test_two_intentions_can_never_share_one_exchange_identifier(tmp_path):
    """§2ter.3 — l'`oid` est LA clé du rapprochement. Deux intentions sous
    le même `oid` rendraient chaque exécution attribuable à deux ordres :
    l'ambiguïté se refuse, elle ne se départage pas."""
    p = tmp_path / "collision.jsonl"
    j = X.Journal(p)
    for cid in ("0xaaaa", "0xbbbb"):
        j.append({"event": "target", "cloid": cid, "coin": "BTC", "side": 1,
                  "qty": 1.0, "boundary": BOUNDARY, "intent": "open",
                  "reduce_only": False})
        j.append({"event": "ack", "cloid": cid, "coin": "BTC", "oid": OID})
    with pytest.raises(X.ExecutionRefusal):
        X.rebuild(X.Journal(p).read())


def test_a_second_acknowledgement_that_contradicts_the_first_is_refused(
        tmp_path):
    """§2ter.2.3 — l'association établie a posteriori CONFIRME celle de
    l'accusé ; elle ne la remplace pas. Deux `oid` pour une intention
    signifient qu'on ne sait plus lequel porte la position."""
    p = tmp_path / "contradiction.jsonl"
    j = X.Journal(p)
    j.append({"event": "target", "cloid": "0xaaaa", "coin": "BTC", "side": 1,
              "qty": 1.0, "boundary": BOUNDARY, "intent": "open",
              "reduce_only": False})
    j.append({"event": "ack", "cloid": "0xaaaa", "coin": "BTC", "oid": OID})
    j.append({"event": "ack", "cloid": "0xaaaa", "coin": "BTC", "oid": OID + 1})
    with pytest.raises(X.ExecutionRefusal):
        X.rebuild(X.Journal(p).read())


# ============================================================================
# §2ter.2.3 · l'accusé perdu, et `orderStatus(cloid)`
# ============================================================================

def test_a_lost_acknowledgement_is_resolved_by_asking_for_the_order(core):
    """§2ter.2.3 — après un accusé perdu, l'exécuteur interroge
    `orderStatus(user, cloid)`, qui accepte le `cloid` hex. La réponse
    établit l'association `cloid ↔ oid` A POSTERIORI, et elle est écrite."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    x.says(cid, "open", oid=4242)
    out = e.order_status(cid)

    assert x.consulted == [cid], "l'exchange n'a pas été interrogé par cloid"
    assert out["oid"] == 4242 and out["status"] == "open"
    assert e.orders()[cid]["oid"] == 4242


def test_the_association_learned_afterwards_is_read_back_from_the_file(
        tmp_path):
    """§2ter.2.3 *testable* — « la réponse écrite est relue du journal,
    jamais de la mémoire ». Un objet neuf sur le même fichier connaît
    l'association ; c'est le redémarrage."""
    x = FakeExchange()
    path = tmp_path / "relecture.jsonl"
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        _in_service(X.Journal(path), x).open_position(
            coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    x.says(cid, "open", oid=4242)
    _in_service(X.Journal(path), x).order_status(cid)

    after = _in_service(X.Journal(path), FakeExchange())
    assert after.orders()[cid]["oid"] == 4242


def test_a_consultation_that_could_not_be_read_writes_nothing(core):
    """§2ter.2.3 — une consultation dont l'issue n'est pas exploitable
    n'établit rien, et ne laisse aucune trace : agir sur une réponse qu'on
    ne sait pas lire est exactement ce que le contrat interdit."""
    e, x = core
    cid = _opened(e, x)
    before = e.journal.path.read_bytes()
    for outcome in ("rejected", "unknown"):
        x.says(cid, "open", outcome=outcome)
        with pytest.raises(X.ExecutionRefusal) as caught:
            e.order_status(cid)
        assert caught.value.outcome == outcome
        assert e.journal.path.read_bytes() == before


def test_a_consultation_that_could_not_be_asked_is_none_of_the_three(core):
    """« Le contrôle n'a pas pu s'exécuter » n'est aucune des trois issues,
    sur la consultation comme sur les autres verbes (P3, conservée)."""
    e, x = core
    _opened(e, x)
    x.unavailable = True
    with pytest.raises(X.TransportUnavailable):
        e.order_status(X.client_id(CAND, "BTC", BOUNDARY, "open"))


def test_no_resend_is_possible_after_a_lost_acknowledgement(core):
    """§2ter.2.3 *testable* — « aucun renvoi n'est possible ». Ni avant que
    la consultation ait répondu, ni après : la frontière est terminale pour
    cette identité (P8, conservée)."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1

    x.place_outcome = "accepted"
    for _ in range(2):
        with pytest.raises(X.ExecutionRefusal):
            e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.says(cid, "open", oid=4242)
    e.order_status(cid)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1, "un second ordre est parti sous la même identité"


# ============================================================================
# §2ter.2.4 · `unknownOid` reste INDÉTERMINÉ — jamais « jamais arrivé »
# ============================================================================

def test_an_absent_order_is_never_turned_into_one_that_never_landed(core):
    """§2ter.2.4 — `unknownOid` est documenté « ordre absent », mais son
    sens pour un ordre qu'on vient d'envoyer ne l'est PAS (classe C3).
    L'exécuteur ne le convertit jamais en « jamais arrivé »."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    out = e.order_status(cid)                     # le défaut : `unknownOid`
    assert out["status"] == "unknownOid"
    assert out["category"] == "absent"
    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert not [ln for ln in e.journal.read() if ln["event"] == "closed"]


def test_no_repetition_turns_an_absent_order_into_an_absence(core):
    """§2ter.2.4 — « ni par règle, ni par délai, ni par décision humaine ».
    Interroger dix fois ne fabrique pas un fait d'exchange."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    for _ in range(10):
        assert e.order_status(cid)["category"] == "absent"
    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert not [ln for ln in e.journal.read() if ln["event"] == "closed"]


def test_an_absent_order_that_had_been_acknowledged_blocks_its_coin(core):
    """§2ter.2.4 — un ordre ACCUSÉ que l'exchange dit ensuite absent est une
    contradiction, pas une absence. Le coin devient INDÉTERMINÉ."""
    e, x = core
    cid = _opened(e, x)
    x.says(cid, "unknownOid", oid=None)
    e.order_status(cid)
    assert e.exposure()["BTC"] is X.UNDETERMINED
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent


# ============================================================================
# §2ter.3 · rapprochement par `oid`
# ============================================================================

def test_open_orders_are_matched_by_the_exchange_identifier(core):
    """§2ter.3.1 — la présence d'un `cloid` dans `openOrders` n'est PAS
    documentée (classe D). Une ligne qui porte notre `cloid` mais un `oid`
    étranger n'est donc pas notre ordre : c'est l'`oid` qui décide."""
    e, x = core
    cid = _opened(e, x)
    x.open_rows = [{"oid": OID + 5, "cloid": cid, "coin": "BTC", "qty": 1.0}]
    x.says(cid, "open")
    rep = e.reconcile()
    assert "BTC" in rep["undetermined_coins"]
    assert e.exposure()["BTC"] is X.UNDETERMINED


def test_fills_are_matched_by_the_exchange_identifier(core):
    """§2ter.3.2 — les lignes de `userFills` portent `oid` et `tid`, jamais
    de `cloid` (documenté). L'exécution se rapproche par `oid`."""
    e, x = core
    cid = _opened(e, x, qty=2.0)
    x.open_rows = []
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    x.says(cid, "filled")
    e.reconcile()
    assert e.exposure()["BTC"] == 2.0
    assert e.orders()[cid]["filled"] == 2.0


def test_a_live_order_whose_identifier_is_unknown_makes_the_coin_undetermined(
        core):
    """§2ter.3.3 — un ordre ouvert d'`oid` inconnu du journal n'est jamais
    ignoré, et jamais attribué par ressemblance. L'exposition du coin n'est
    plus mesurable.

    La ligne porte un `cloid` étranger EXPRÈS : #407 l'aurait rangée parmi
    les ordres vivants et l'aurait simplement oubliée.
    """
    e, x = core
    _opened(e, x)
    x.open_rows = [{"oid": 555_001, "cloid": "0xetranger", "coin": "BTC",
                    "qty": 3.0}]
    rep = e.reconcile()
    assert "BTC" in rep["undetermined_coins"]
    assert e.exposure()["BTC"] is X.UNDETERMINED


def test_a_fill_whose_identifier_is_unknown_makes_the_coin_undetermined(core):
    """§2ter.3.3 — une exécution d'`oid` inconnu est une position que
    quelqu'un porte. #407 la laissait tomber en silence : elle disparaissait
    du livre, ce qui est « croire plat ce qui ne l'est pas »."""
    e, x = core
    cid = _opened(e, x, coin="BTC")
    x.says(cid, "open")                  # notre ordre, lui, n'a rien de trouble
    x.open_rows = [{"oid": OID, "coin": "BTC", "qty": 1.0}]
    x.fills = [{"oid": 555_002, "coin": "ETH", "qty": 3.0}]
    rep = e.reconcile()
    assert "ETH" in rep["undetermined_coins"]
    assert e.exposure()["ETH"] is X.UNDETERMINED
    assert e.exposure()["BTC"] == 0.0, (
        "le coin de notre propre ordre a été entraîné : le test passerait "
        "alors sans que la règle mesurée soit en cause")


def test_an_unknown_identifier_blocks_every_new_order_on_that_coin(core):
    """§2ter.3.3 *testable* — le coin bloque tout ordre nouveau (P5, la clé
    passant de `cloid` à `oid`), et lui seul."""
    e, x = core
    _opened(e, x)
    x.open_rows = [{"oid": 555_003, "cloid": "0xetranger", "coin": "BTC",
                    "qty": 3.0}]
    e.reconcile()
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent
    e.open_position(coin="ETH", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == sent + 1, "un autre coin est devenu inutilisable"


# ============================================================================
# §2ter.3.3, révision R9 · la fenêtre des fills d'`oid` inconnu
# ============================================================================

def _window_start(e):
    """`T0 − Δ` en ms, T0 = la PREMIÈRE ligne du journal — ici le
    désarmement que `_in_service` écrit, comme en production."""
    return e.journal.read()[0]["t"] * 1000 - X.FILL_WINDOW_DELTA_MS


def _unknown_fill(when, coin="ETH", oid=555_010):
    row = {"oid": oid, "coin": coin, "qty": 3.0}
    if when is not _ABSENT:
        row["time"] = when
    return row


_ABSENT = object()


def test_the_window_is_twenty_four_hours():
    """R9 — `Δ = 24 h` tant qu'aucune autre borne n'est mesurée."""
    assert X.FILL_WINDOW_DELTA_MS == 24 * 3600 * 1000


def test_an_unknown_fill_dated_before_the_window_is_historical_not_blocking(
        core):
    """R9 — le contre-exemple de la campagne du 2026-09-21 : un fill
    d'`oid` inconnu, antérieur à `T0 − Δ`, est publié historique et le coin
    reste ouvrable. Il n'est ni attribué, ni retiré du rapport."""
    e, x = core
    x.fills = [_unknown_fill(_window_start(e) - 1)]
    rep = e.reconcile()
    assert rep["undetermined_coins"] == []
    assert rep["historical_fills"] == [555_010]
    sent = len(x.placed)
    e.open_position(coin="ETH", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == sent + 1, "un fill historique a bloqué le coin"


@pytest.mark.parametrize("offset", [0, 1, 24 * 3600 * 1000])
def test_an_unknown_fill_dated_inside_the_window_makes_the_coin_undetermined(
        core, offset):
    """R9 — dans `[T0 − Δ, T1 + Δ]`, bornes INCLUSES : l'égalité exacte à
    `T0 − Δ` bloque, comme tout instant qui suit."""
    e, x = core
    x.fills = [_unknown_fill(_window_start(e) + offset)]
    rep = e.reconcile()
    assert "ETH" in rep["undetermined_coins"]
    assert rep["historical_fills"] == []
    assert e.exposure()["ETH"] is X.UNDETERMINED


@pytest.mark.parametrize("when", [_ABSENT, None, "1700000000000", 1.7e12,
                                  True, -1, 10 ** 18],
                         ids=["absente", "nulle", "chaîne", "flottant",
                              "booléen", "négative", "future"])
def test_an_unknown_fill_without_a_readable_date_is_never_historical(
        core, when):
    """R9 — une date absente, mal typée, négative ou postérieure à
    `T1 + Δ` n'est JAMAIS historique par défaut : le coin est indéterminé."""
    e, x = core
    x.fills = [_unknown_fill(when)]
    rep = e.reconcile()
    assert "ETH" in rep["undetermined_coins"]
    assert rep["historical_fills"] == []


def test_an_unknown_open_order_stays_undetermined_whatever_its_age(core):
    """R9 point 3 — la fenêtre ne vaut QUE pour les fills : un ordre ouvert
    d'`oid` inconnu, même très ancien, rend le coin indéterminé."""
    e, x = core
    x.open_rows = [{"oid": 555_011, "coin": "ETH", "qty": 1.0,
                    "time": _window_start(e) - 10 ** 9}]
    rep = e.reconcile()
    assert "ETH" in rep["undetermined_coins"]


def test_a_position_carried_only_by_historical_fills_is_caught_by_the_drift(
        core):
    """R9 point 4 — un fill ancien ne « porte » jamais une position en
    silence : la position que rien n'explique reste une dérive."""
    e, x = core
    x.fills = [_unknown_fill(_window_start(e) - 1)]
    x.positions = [{"coin": "ETH", "net": 3.0}]
    rep = e.reconcile()
    assert rep["historical_fills"] == [555_010]
    assert [d["coin"] for d in rep["drift"]] == ["ETH"]
    assert e.exposure()["ETH"] is X.UNDETERMINED


def test_an_attributed_fill_reconciles_whatever_its_date(core):
    """R9 point 5 — un fill rattaché à une identité du journal se rapproche
    normalement, même daté avant la fenêtre : la date ne juge que
    l'inconnu."""
    e, x = core
    cid = _opened(e, x, qty=2.0)
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 2.0,
                "time": _window_start(e) - 1}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    x.says(cid, "filled")
    rep = e.reconcile()
    assert rep["historical_fills"] == []
    assert e.orders()[cid]["filled"] == 2.0


def test_the_window_starts_at_the_first_line_of_the_journal_of_the_run(
        tmp_path):
    """R9 point 6 — une tentative rompue du même run reste couverte : la
    fenêtre part de la PREMIÈRE ligne du journal du run, pas de l'exécuteur
    qui reprend. Un fill inconnu postérieur à cette ligne bloque, même s'il
    précède de plus de `Δ` la reprise."""
    journal = X.Journal(tmp_path / "orders.jsonl")
    t0 = int(X.time.time()) - 3 * 24 * 3600
    journal.append({"event": "unblock", "why": "première tentative (test)",
                    "candidate": CAND, "t": t0})
    x = FakeExchange()
    e = _in_service(journal, x)
    x.fills = [_unknown_fill(t0 * 1000 + 3600 * 1000)]
    rep = e.reconcile()
    assert "ETH" in rep["undetermined_coins"]


@pytest.mark.parametrize("lines", [[], [{"event": "unblock"}],
                                   [{"event": "unblock", "t": "hier"}],
                                   [{"event": "unblock", "t": 5},
                                    {"event": "ack", "t": None}]],
                         ids=["vide", "sans t", "t illisible",
                              "une ligne sans t"])
def test_a_journal_without_a_readable_start_has_no_window(lines):
    """R9 point 2 — sans instant de départ lisible, aucune fenêtre : aucun
    fill n'est historique, tout fill inconnu bloque."""
    assert X.fill_window_start(lines) is None
    assert X.historical_fill(0, X.fill_window_start(lines)) is False


@pytest.mark.parametrize("row", [{"coin": "BTC", "qty": 1.0},
                                 {"oid": None, "coin": "BTC", "qty": 1.0},
                                 {"oid": "77", "coin": "BTC", "qty": 1.0}])
def test_an_open_row_without_a_readable_identifier_makes_the_reading_unusable(
        core, row):
    """§2ter.3.4 — « une ligne sans `oid` lisible rend la lecture ENTIÈRE
    inutilisable : UNKNOWN, jamais filtrée ». `openOrders` rend l'`oid` :
    son absence est une réponse malformée, pas un ordre anonyme."""
    e, x = core
    _opened(e, x)
    before = e.journal.path.read_bytes()
    x.open_rows = [dict(row)]
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.reconcile()
    assert caught.value.outcome == X.UNKNOWN
    assert e.journal.path.read_bytes() == before


@pytest.mark.parametrize("row", [{"coin": "BTC", "qty": 1.0},
                                 {"oid": None, "coin": "BTC", "qty": 1.0}])
def test_a_fill_row_without_a_readable_identifier_makes_the_reading_unusable(
        core, row):
    """§2ter.3.4, côté exécutions — une exécution qu'on ne sait pas
    rattacher rend la lecture inutilisable ; la filtrer ferait disparaître
    une position réelle."""
    e, x = core
    _opened(e, x)
    x.fills = [dict(row)]
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.reconcile()
    assert caught.value.outcome == X.UNKNOWN


# ============================================================================
# §2ter.4.1 · un statut terminal ne prouve jamais zéro fill
# ============================================================================

def test_a_terminal_status_never_proves_the_absence_of_fills(core):
    """§2ter.4.1 — `canceled` et toute la famille `*Canceled` peuvent SUIVRE
    une exécution partielle. Traiter l'annulation comme une non-position
    rendait la position invisible aux deux garde-fous à la fois."""
    e, x = core
    cid = _opened(e, x, qty=3.0)
    x.open_rows = []
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 1.0}]
    x.says(cid, "canceled")
    e.reconcile()
    assert e.exposure()["BTC"] == 1.0
    assert e.unprotected() == ["BTC"]


def test_a_terminal_status_releases_nothing_when_the_book_disagrees(core):
    """§2ter.4.1 — « un désaccord rend le coin INDÉTERMINÉ ». La libération
    exige les exécutions par `oid` ET la position lue, sur la MÊME
    opération."""
    e, x = core
    cid = _opened(e, x, qty=3.0)
    x.open_rows = []
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 7.0}]      # l'exchange dit autre chose
    x.says(cid, "filled")
    e.reconcile()
    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert x.consulted == [cid], "le statut n'a jamais été demandé"
    assert e.orders()[cid]["filled"] == 1.0, "l'exécution n'a pas été rapprochée"


# ============================================================================
# §2ter.4.2 · seul un rejet positif établit l'absence d'exécution
# ============================================================================

def test_an_absence_from_the_open_orders_never_establishes_never_landed(core):
    """§2ter.4.2 — « tout autre chemin — absence dans `openOrders`, absence
    dans un historique plafonné, silence, délai écoulé — n'établit rien ».

    C'EST LE DÉFAUT DE #407 : il concluait « jamais abouti » d'une absence
    parmi les ordres ouverts et d'un historique lisible sans l'ordre.
    """
    e, x = core
    cid = _opened(e, x)
    x.flat()                                  # ni ouvert, ni exécuté, ni statut
    rep = e.reconcile()

    closures = [ln for ln in e.journal.read() if ln["event"] == "closed"]
    assert closures == [], f"une absence a été convertie en fait : {closures}"
    assert e.orders()[cid]["phase"] != X.RECONCILED
    assert "BTC" in rep["undetermined_coins"]


def test_a_refusal_at_send_time_is_the_other_positive_rejection(core):
    """§2ter.4.2 *(i)* — `statuses[i].error` SANS `oid` : « l'ordre n'a
    jamais existé chez l'exchange : c'est le seul “jamais arrivé” ».

    Le fait est déjà établi, et il l'est POSITIVEMENT. Rien ne reste à
    demander à l'exchange sur un ordre qu'il vient de refuser : l'interroger
    rendrait `unknownOid`, donc INDÉTERMINÉ, donc un coin bloqué pour
    toujours par une réponse qui n'apprend rien. Un garde qui immobilise un
    coin sain coûte des entrées sans rien protéger.
    """
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "rejected"
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.place_outcome = "accepted"
    x.flat()
    e.reconcile()

    assert x.consulted == [], "un ordre jamais arrivé a été interrogé"
    assert e.orders()[cid]["phase"] == X.RECONCILED
    assert e.exposure()["BTC"] == 0.0
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == 2, "le coin est resté bloqué après un refus"


def test_a_positive_rejection_by_the_exchange_establishes_non_execution(core):
    """§2ter.4.2 *(ii)* — un statut de la classe *Rejeté* établit que
    l'ordre a existé et n'a pas été exécuté. C'est le SEUL chemin, avec le
    refus à l'envoi, et il libère le coin."""
    e, x = core
    cid = _opened(e, x)
    x.flat()
    x.says(cid, "perpMarginRejected")
    e.reconcile()

    assert x.consulted == [cid], "le statut n'a jamais été demandé"
    assert e.orders()[cid]["phase"] == X.RECONCILED
    assert e.orders()[cid]["closed"] == "rejected", (
        "le sort écrit ne vient pas du statut rendu par l'exchange")
    assert e.exposure()["BTC"] == 0.0
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == 2, "le coin est resté bloqué après un rejet positif"


def test_a_rejection_contradicted_by_a_fill_leaves_the_coin_undetermined(core):
    """§2ter.4.2 — « rapproché aux fills par `oid` (attendu : aucun — un
    fill trouvé est un désaccord → INDÉTERMINÉ) »."""
    e, x = core
    cid = _opened(e, x)
    x.open_rows = []
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 1.0}]
    x.says(cid, "rejected")
    e.reconcile()
    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert x.consulted == [cid], "le statut n'a jamais été demandé"
    assert not [ln for ln in e.journal.read()
                if ln["event"] == "closed"], "un rejet démenti a clos l'ordre"


# ============================================================================
# §2ter.4.3 · la taxonomie officielle, fermée, `UNKNOWN` par défaut
# ============================================================================

#: La table gelée, recopiée depuis §2ter.4.3. Elle est ici pour être
#: comparée à celle du code : deux copies qui divergent se voient.
OFFICIAL = {
    "open": "live",
    "triggered": "triggered",
    "filled": "executed",
    "canceled": "cancelled",
    "marginCanceled": "cancelled",
    "vaultWithdrawalCanceled": "cancelled",
    "openInterestCapCanceled": "cancelled",
    "selfTradeCanceled": "cancelled",
    "reduceOnlyCanceled": "cancelled",
    "siblingFilledCanceled": "cancelled",
    "delistedCanceled": "cancelled",
    "liquidatedCanceled": "cancelled",
    "scheduledCancel": "cancelled",
    "rejected": "rejected_by_exchange",
    "tickRejected": "rejected_by_exchange",
    "minTradeNtlRejected": "rejected_by_exchange",
    "perpMarginRejected": "rejected_by_exchange",
    "reduceOnlyRejected": "rejected_by_exchange",
    "badAloPxRejected": "rejected_by_exchange",
    "iocCancelRejected": "rejected_by_exchange",
    "badTriggerPxRejected": "rejected_by_exchange",
    "marketOrderNoLiquidityRejected": "rejected_by_exchange",
    "positionIncreaseAtOpenInterestCapRejected": "rejected_by_exchange",
    "positionFlipAtOpenInterestCapRejected": "rejected_by_exchange",
    "tooAggressiveAtOpenInterestCapRejected": "rejected_by_exchange",
    "openInterestIncreaseRejected": "rejected_by_exchange",
    "insufficientSpotBalanceRejected": "rejected_by_exchange",
    "oracleRejected": "rejected_by_exchange",
    "perpMaxPositionRejected": "rejected_by_exchange",
    "unknownOid": "absent",
}


def test_the_official_taxonomy_is_classified_exactly_as_the_frozen_table():
    """§2ter.4.3 — la table est gelée « une fois pour toutes ». Un statut
    déplacé de classe change ce que la machine s'autorise à conclure."""
    assert X.STATUS_CLASSES == OFFICIAL


@pytest.mark.parametrize("status", ["queued", "Filled", "", "canceledLater",
                                    None, 17])
def test_a_status_the_table_does_not_know_is_unknown_and_blocks_the_coin(
        core, status):
    """§2ter.4.3 — « tout statut absent de cette table — y compris tout
    statut ajouté par l'exchange après R4 — vaut `UNKNOWN`, coin
    INDÉTERMINÉ, jusqu'à une nouvelle version hashée »."""
    e, x = core
    cid = _opened(e, x)
    x.says(cid, status)
    assert e.order_status(cid)["category"] == "unclassified", status
    assert e.exposure()["BTC"] is X.UNDETERMINED, status
    assert not [ln for ln in e.journal.read() if ln["event"] == "closed"]


def test_a_triggered_order_is_never_read_as_a_protection_still_in_place(core):
    """§2ter.4.3 — « la suite n'est pas documentée » : même `oid` ou ordre
    enfant, exécution ou repos. La protection n'est plus PRÉSUMÉE en place,
    et rien n'est conclu avant réconciliation."""
    e, x = core
    cid = _opened(e, x, qty=2.0)
    x.fills = [{"oid": OID, "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    x.says(cid, "filled")
    e.reconcile()

    x.place_oid = OID + 1                    # le stop a sa propre identité
    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    assert e.unprotected() == []

    x.says(stop["cloid"], "triggered", oid=OID + 1)
    x.open_rows = []
    e.reconcile()
    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert "BTC" in e.unprotected(), "le stop déclenché passe pour vivant"


def test_a_liquidation_cancel_leaves_the_coin_undetermined(core):
    """§2ter.4.3 — `liquidatedCanceled` est un INCIDENT, jamais une
    annulation ordinaire. Le protocole complet (mise à plat + BLOCK) est du
    ressort de L2 ; L1 tient le minimum : le coin ne se libère pas."""
    e, x = core
    cid = _opened(e, x)
    x.flat()
    x.says(cid, "liquidatedCanceled")
    e.reconcile()
    assert e.exposure()["BTC"] is X.UNDETERMINED


# ============================================================================
# §2ter.2.6 *(c)* · `cancelByCloid` — trois issues, et une chaîne qui ne
# prouve rien
# ============================================================================

def test_the_three_outcomes_of_a_cancellation_stay_observably_distinct(
        tmp_path):
    """§2ter.2.6 *(c)* / P3 conservée — accepté, refusé et inconnu ont trois
    conséquences observables deux à deux différentes, et aucune n'est
    `TransportUnavailable`."""
    signatures = {}
    for outcome in ("accepted", "rejected", "unknown"):
        x = FakeExchange()
        e = _in_service(X.Journal(tmp_path / f"cancel-{outcome}.jsonl"), x)
        j = e.journal
        cid = _opened(e, x)
        x.cancel_outcome = outcome
        try:
            told = ("rendu", e.cancel_order(cid).get("outcome"))
        except X.ExecutionRefusal as exc:
            told = ("levé", exc.outcome)
        signatures[outcome] = (tuple(ln["event"] for ln in j.read()), told)

    for a, b in (("accepted", "rejected"), ("accepted", "unknown"),
                 ("rejected", "unknown")):
        assert signatures[a] != signatures[b], (a, b, signatures[a])


def test_the_documented_cancel_error_proves_neither_absence_nor_fill(core):
    """§2ter.2.6 *(c)* — « Order was never placed, already canceled, or
    filled. » couvre TROIS faits contraires sous une seule chaîne. Elle ne
    libère pas l'ordre : rien n'est écrit sur son sort, et le coin reste
    fermé aux ordres nouveaux jusqu'à réconciliation."""
    e, x = core
    cid = _opened(e, x)
    x.cancel_outcome = "rejected"
    out = e.cancel_order(cid)
    assert out["outcome"] == "rejected"

    order = e.orders()[cid]
    assert order["closed"] is None, "l'annulation a inventé un sort"
    assert order["phase"] != X.RECONCILED
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent


def test_a_cancellation_reaches_the_transport_under_the_client_identifier(
        core):
    """§2ter.2.6 *(c)* — l'annulation part par `cancelByCloid`, donc sous
    l'identité de l'INTENTION : c'est le seul identifiant qu'on possède
    quand l'accusé s'est perdu."""
    e, x = core
    cid = _opened(e, x)
    e.cancel_order(cid)
    assert x.cancelled == [(cid, "BTC")]


# ============================================================================
# Objection 3 · le rapport rendu et l'état relu ne se contredisent jamais
# ============================================================================

def test_the_report_of_a_reconciliation_never_contradicts_the_journal(core):
    """LE JOURNAL EST L'ÉTAT ; ce que `reconcile` REND doit en être une
    lecture, jamais un compte tenu à côté.

    Le scénario qui les faisait diverger : accusé perdu, `orderStatus(cloid)`
    retrouve l'`oid`, l'ordre est partiellement exécuté et TOUJOURS ouvert,
    la lecture concorde de bout en bout. Rien n'est trouble du point de vue
    de la lecture — donc le rapport disait « aucun coin indéterminé » —
    alors que l'ordre porte encore son indétermination d'accusé perdu et que
    l'exposition relue vaut `UNDETERMINED`. Le lot suivant croirait le coin
    résolu.
    """
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=3.0, boundary=BOUNDARY)

    x.place_outcome = "accepted"
    x.says(cid, "open", oid=4242)
    x.open_rows = [{"oid": 4242, "coin": "BTC", "qty": 2.0}]
    x.fills = [{"oid": 4242, "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 1.0}]
    rep = e.reconcile()

    assert e.orders()[cid]["oid"] == 4242, "l'oid perdu n'a pas été retrouvé"
    assert e.orders()[cid]["filled"] == 1.0, "le partiel n'a pas été rapproché"
    relu = sorted(coin for coin, net in e.exposure().items()
                  if net is X.UNDETERMINED)
    assert rep["undetermined_coins"] == relu, (
        f"le rapport dit {rep['undetermined_coins']} et le journal relu dit "
        f"{relu}")


# ============================================================================
# Le transport · ce qu'il range, et ce qu'il refuse de ranger
# ============================================================================

def _transport(http=None, signer=None):
    return HL.HyperliquidTransport(
        "testnet", account_address=ACCOUNT, signer=signer,
        http=http or (lambda body: {}))


def test_an_acknowledgement_reports_the_identifier_the_exchange_gave():
    """§2ter.2.2, classe A — `statuses[i]` ∈ {`resting {oid}`,
    `filled {oid, totalSz, avgPx}`}. Les deux formes portent l'`oid`."""
    resting = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"resting": {"oid": 77}}]}}})
    filled = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"filled": {"oid": 78, "totalSz": "2.0",
                                 "avgPx": "63000"}}]}}})
    assert resting["outcome"] == "accepted" and resting["oid"] == 77
    assert filled["outcome"] == "accepted" and filled["oid"] == 78
    assert filled["filled_qty"] == 2.0


def test_an_acknowledgement_naming_two_identifiers_is_ambiguous():
    """Un accusé qui nomme DEUX `oid` différents ne dit pas lequel porte
    l'intention. En retenir un — le premier, le dernier — serait choisir au
    hasard l'ordre qu'on suivra et abandonner l'autre chez l'exchange.
    L'ambiguïté se refuse : issue INCONNUE."""
    got = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"resting": {"oid": 77}},
                     {"filled": {"oid": 78, "totalSz": "1.0"}}]}}})
    assert got["outcome"] == "unknown"
    assert "oid" not in got


@pytest.mark.parametrize("oid_bis", [77, 78])
def test_an_acknowledgement_carrying_more_than_one_status_is_unknown(oid_bis):
    """Un verbe, un ordre, UN statut. Deux statuts — même sous le même
    `oid` — décrivent une réponse dont on ne sait pas laquelle est la
    nôtre ; en retenir une serait choisir au hasard l'ordre qu'on suivra."""
    got = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"resting": {"oid": 77}},
                     {"filled": {"oid": oid_bis, "totalSz": "1.0"}}]}}})
    assert got["outcome"] == "unknown"
    assert "oid" not in got


# --- objection 1 · la forme positive n'est pas la même selon le verbe ---

#: Des réponses qui ne portent AUCUNE forme documentée. Aucune n'est un
#: succès, et aucune n'est un refus : l'exchange n'a rien établi.
SHAPELESS = [[], [{}], [{"resting": {}}], [{"filled": {}}],
             [{"resting": {"oid": 7}}, {"resting": {"oid": 7}}],
             # Les DEUX formes à la fois : aucune documentation ne décrit
             # ça, et en retenir une serait choisir au hasard si l'ordre
             # repose ou s'il est exécuté.
             [{"resting": {"oid": 7}, "filled": {"oid": 8, "totalSz": "1"}}],
             # Et la variante que SEUL le garde de forme peut refuser : les
             # deux formes complètes, chacune plausible prise isolément.
             [{"resting": {"oid": 7, "totalSz": "1"},
               "filled": {"oid": 8, "totalSz": "2"}}]]


@pytest.mark.parametrize("statuses", SHAPELESS + [["success"]])
def test_an_order_answer_without_a_documented_shape_is_not_an_acknowledgement(
        statuses):
    """§2ter.2.2 / §2ter.5 classe A — un accusé d'ENVOI est
    `statuses[i]` ∈ {`resting {oid}`, `filled {oid, totalSz, avgPx}`}, une
    fois et une seule. Une liste vide, un enregistrement creux, une forme
    d'un AUTRE verbe : rien de tout cela n'accuse quoi que ce soit."""
    got = HL.read_order_answer({"status": "ok", "response": {
        "data": {"statuses": statuses}}}, verb="order")
    assert got["outcome"] == "unknown", statuses


@pytest.mark.parametrize("statuses", SHAPELESS + [["success", "success"],
                                                  ["succes"],
                                                  [{"resting": {"oid": 7}}]])
def test_a_cancel_answer_without_its_documented_success_is_unknown(statuses):
    """§2ter.2.6 *(c)* — le succès documenté de `cancelByCloid` est
    `statuses: ["success"]`, UNE fois. Tout le reste est inconnu.

    LE DÉFAUT QUE CE TEST FERME : un décodeur commun aux deux verbes
    rendait « accepté » sur une liste vide, sur un enregistrement creux et
    sur la forme d'un envoi — et l'annulation écrivait alors un fait
    d'annulation certain à partir d'une réponse illisible.
    """
    got = HL.read_order_answer({"status": "ok", "response": {
        "type": "cancel", "data": {"statuses": statuses}}}, verb="cancel")
    assert got["outcome"] == "unknown", statuses


@pytest.mark.parametrize("statuses", SHAPELESS)
def test_an_unreadable_answer_never_closes_an_order_as_cancelled(tmp_path,
                                                                 statuses):
    """L'effet du défaut, mesuré là où il coûte : dans le JOURNAL. Une
    réponse sans forme documentée ne doit rien écrire sur le sort de
    l'ordre — ni annulé, ni absent, ni exécuté."""
    class Shapeless(FakeExchange):
        def cancel(self, cloid, coin):
            self.cancelled.append((cloid, coin))
            return HL.read_order_answer(
                {"status": "ok", "response": {"data": {
                    "statuses": statuses}}}, verb="cancel")

    x = Shapeless()
    e = _in_service(X.Journal(tmp_path / "creux.jsonl"), x)
    cid = _opened(e, x)
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.cancel_order(cid)
    assert caught.value.outcome == X.UNKNOWN, statuses
    assert e.orders()[cid]["closed"] is None, statuses


# --- objection 4 · seul le refus DOCUMENTÉ est un refus ---

@pytest.mark.parametrize("verb", ["order", "cancel"])
@pytest.mark.parametrize("response", [
    {"status": "wat", "response": {}},
    {"status": "err", "response": "quelque chose s'est mal passé"},
    {"status": None, "response": {}},
    {"status": 500, "response": {}},
])
def test_an_envelope_the_exchange_did_not_call_ok_is_unknown(verb, response):
    """§2ter.4.2 — le rejet positif d'un ENVOI a une forme, et une seule :
    `statuses[i].error` **sans `oid`**. Aucune autre enveloppe ne l'établit.

    Ranger une enveloppe qu'on ne comprend pas dans « refusé » LIBÈRE le
    coin et autorise une nouvelle entrée, sur un ordre qui a très bien pu
    partir.
    """
    got = HL.read_order_answer(response, verb=verb)
    assert got["outcome"] == "unknown", (verb, response)


#: Toutes les places où une identité d'exchange peut accompagner une
#: erreur. §2ter.4.2 dit « SANS `oid` » — sans dire où le chercher.
ERROR_WITH_IDENTITY = [
    {"error": "refused", "oid": 7},
    {"error": "refused", "resting": {"oid": 7}},
    {"error": "refused", "filled": {"oid": 7, "totalSz": "1"}},
    {"error": "refused", "oid": 7, "resting": {"oid": 7}},
]


@pytest.mark.parametrize("status", ERROR_WITH_IDENTITY)
def test_an_error_that_also_names_an_identifier_is_ambiguous(status):
    """§2ter.4.2 — « `statuses[i].error` SANS `oid` ». Une erreur qui porte
    quand même une identité d'exchange décrit un ordre qui a EXISTÉ : ce
    n'est pas le « jamais arrivé », et deviner lequel des deux faits compte
    serait choisir au hasard.

    L'`oid` se cherche PARTOUT dans l'enregistrement, pas seulement dans les
    formes `resting` et `filled` : le chercher à un endroit et pas à
    l'autre laisse passer exactement le cas qu'on croyait fermé.
    """
    got = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [dict(status)]}}})
    assert got["outcome"] == "unknown", status


def test_an_error_naming_no_identifier_stays_the_positive_rejection():
    """Et la forme documentée, elle, reste un REFUS : c'est le seul
    « jamais arrivé », et le bloquer ferait perdre des entrées pour rien."""
    got = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"error": "Insufficient margin to place order."}]}}})
    assert got["outcome"] == "rejected"


@pytest.mark.parametrize("status", ERROR_WITH_IDENTITY)
def test_an_error_naming_an_identifier_never_frees_the_coin(tmp_path, status):
    """L'EFFET, MESURÉ DANS LE JOURNAL. Un refus écrit `closed="rejected"`
    et libère le coin ; ici l'ordre a une identité d'exchange, donc il a
    peut-être vécu. Rien n'est écrit sur son sort, et la frontière reste
    fermée."""
    class Odd(FakeExchange):
        def place(self, order):
            self.placed.append(dict(order))
            return HL.read_order_answer({"status": "ok", "response": {
                "data": {"statuses": [dict(status)]}}})

    x = Odd()
    e = _in_service(X.Journal(tmp_path / "erreur.jsonl"), x)
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == X.UNKNOWN, status
    assert not [ln for ln in e.journal.read()
                if ln["event"] == "closed"], status
    assert e.exposure()["BTC"] is X.UNDETERMINED, status
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent, "le coin a été libéré par un refus ambigu"


def test_an_envelope_we_cannot_read_never_frees_the_coin(tmp_path):
    """L'effet, mesuré dans le JOURNAL et sur la frontière suivante : un
    refus libère le coin, l'inconnu le bloque. Ranger l'un dans l'autre est
    l'unique erreur qui coûte."""
    class Odd(FakeExchange):
        def place(self, order):
            self.placed.append(dict(order))
            return HL.read_order_answer({"status": "wat", "response": {}})

    x = Odd()
    e = _in_service(X.Journal(tmp_path / "enveloppe.jsonl"), x)
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == X.UNKNOWN
    assert not [ln for ln in e.journal.read() if ln["event"] == "closed"]
    assert e.exposure()["BTC"] is X.UNDETERMINED
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent, "le coin a été libéré par une enveloppe illisible"


# --- objection 5 · une quantité qui n'en est pas une n'entre pas ---

@pytest.mark.parametrize("body", [
    {"oid": 7},                                  # `filled` sans totalSz
    {"oid": 7, "totalSz": "0"},
    {"oid": 7, "totalSz": "-1"},
    {"oid": 7, "totalSz": None},
    {"oid": 7, "totalSz": "beaucoup"},
    {"oid": 7, "totalSz": "nan"},
    {"oid": 7, "totalSz": "inf"},
])
def test_a_fill_at_send_time_without_a_usable_quantity_is_unknown(body):
    """`filled {oid, totalSz, avgPx}` est la forme documentée. Un `filled`
    sans quantité exploitable n'est pas cette forme.

    LE CAS QUI COÛTE LE PLUS : `totalSz = "-1"`. Il ne fait pas que perdre
    la quantité, il INVERSE l'exposition — une ouverture longue de 1
    s'inscrit comme un short de 1 dans le journal. Et `totalSz` absent ou
    nul rend une exécution invisible : position ouverte, exposition
    affichée à zéro.
    """
    got = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"filled": dict(body)}]}}})
    assert got["outcome"] == "unknown", body


@pytest.mark.parametrize("qty", [-1.0, "2.0", float("nan"), float("inf"),
                                 True, [2.0]])
def test_a_quantity_that_is_not_one_never_reaches_the_journal(tmp_path, qty):
    """L'effet, mesuré dans le JOURNAL. Le noyau ne fait pas confiance à son
    port : c'est ici que vit la justesse, et une quantité qu'on ne sait pas
    lire ne se dimensionne pas. L'ordre est accusé, donc il existe — mais son
    exécution est INDÉTERMINÉE, jamais un nombre inventé."""
    class Odd(FakeExchange):
        def place(self, order):
            self.placed.append(dict(order))
            return {"outcome": "accepted", "oid": OID, "filled_qty": qty}

    x = Odd()
    e = _in_service(X.Journal(tmp_path / f"qte-{type(qty).__name__}.jsonl"),
                    x)
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == X.UNKNOWN, qty
    assert not [ln for ln in e.journal.read() if ln["event"] == "fill"], qty
    assert e.exposure()["BTC"] is X.UNDETERMINED, qty


@pytest.mark.parametrize("kind", ["openOrders", "userFills"])
@pytest.mark.parametrize("sz", ["-1", "-0.5", "0", "0.0", "-0"])
def test_a_quantity_that_is_not_one_in_a_reading_row_makes_it_unusable(kind,
                                                                       sz):
    """UNE SEULE RÈGLE POUR UNE SEULE QUESTION : `read_quantity`.

    Le sens d'une exposition est porté par la position, jamais par la
    taille. Une exécution négative se soustrairait d'une exécution réelle
    et la rendrait invisible — « croire plat ce qui ne l'est pas », par
    l'arithmétique. Une exécution NULLE ne dimensionne rien non plus, et
    un ordre ouvert de taille nulle n'est pas ouvert.

    Le gate QA a trouvé le trou : la même question — « est-ce une
    quantité ? » — était tranchée par deux critères différents dans le
    même fichier, l'un refusant zéro à l'accusé et l'autre le laissant
    passer à la lecture. C'est la forme de défaut que ce projet paie en
    boucle, et elle vaut aussi contre moi.
    """
    answers = {"openOrders": [], "clearinghouseState": {"assetPositions": []},
               "userFills": []}
    answers[kind] = [{"oid": 11, "coin": "BTC", "sz": sz}]
    tx = _transport(http=lambda body: answers[body["type"]])
    assert tx.snapshot()["outcome"] == "unknown", (kind, sz)


# --- objection 6 · une position qu'on ne sait pas nommer ---

@pytest.mark.parametrize("kind", ["openOrders", "userFills"])
def test_a_zero_quantity_never_travels_as_far_as_the_reconciliation(core,
                                                                    kind):
    """L'EFFET, MESURÉ DANS LA RÉCONCILIATION. Le noyau ne fait pas
    confiance à son port : une ligne de taille nulle qui traverserait la
    lecture contribuerait `0` à l'exposition, sans lever ni refus ni
    alerte — le défaut invisible, sur le module dont l'en-tête dit que la
    seule erreur qui coûte est de croire plat ce qui ne l'est pas."""
    e, x = core
    cid = _opened(e, x)
    row = {"oid": OID, "coin": "BTC", "qty": 0.0}
    setattr(x, "open_rows" if kind == "openOrders" else "fills", [row])
    before = e.journal.path.read_bytes()
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.reconcile()
    assert caught.value.outcome == X.UNKNOWN, kind
    assert e.journal.path.read_bytes() == before, kind
    assert e.orders()[cid]["phase"] != X.RECONCILED, kind


@pytest.mark.parametrize("value", [True, False])
def test_a_size_that_is_a_boolean_is_not_a_size(value):
    """`True` vaut `1.0` pour `float()` — donc un `szi`, un `sz` ou un
    `totalSz` booléen entrait dans le livre comme une position d'une unité.
    C'est le jumeau exact de `coin=True`, sur l'autre moitié de la ligne, et
    les trois chemins doivent le refuser."""
    ack = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"filled": {"oid": 7, "totalSz": value}}]}}})
    assert ack["outcome"] == "unknown", value

    for kind, answers in (
        ("position", {"openOrders": [],
                      "clearinghouseState": {"assetPositions": [
                          {"position": {"coin": "BTC", "szi": value}}]},
                      "userFills": []}),
        ("ordre ouvert", {"openOrders": [{"oid": 7, "coin": "BTC",
                                          "sz": value}],
                          "clearinghouseState": {"assetPositions": []},
                          "userFills": []}),
        ("exécution", {"openOrders": [],
                       "clearinghouseState": {"assetPositions": []},
                       "userFills": [{"oid": 7, "coin": "BTC",
                                      "sz": value, "time": T_FILL}]}),
    ):
        tx = _transport(http=lambda body, a=answers: a[body["type"]])
        assert tx.snapshot()["outcome"] == "unknown", (kind, value)


@pytest.mark.parametrize("value", ["1.0", "0", "-1", "", "nan", "inf", "2",
                                   None, True, False, "beaucoup", [1], 2, 2.5])
def test_one_question_gets_one_answer_across_the_transport(value):
    """LE SECOND CONSTAT DU GATE QA, épinglé comme PROPRIÉTÉ.

    « Est-ce une quantité ? » se posait par deux chemins de conversion dans
    le même fichier : `float()` brut à l'accusé, `_size()` à la lecture. Les
    deux ne divergeaient pas encore ; ils divergent le jour où une
    protection est ajoutée à l'un des deux — et c'est exactement ce que le
    refus des booléens vient de faire.

    Le test ne fixe donc pas une implémentation : il exige que sur la MÊME
    valeur, l'accusé et la lecture disent la même chose.
    """
    ack = HL.read_order_answer({"status": "ok", "response": {"data": {
        "statuses": [{"filled": {"oid": 7, "totalSz": value}}]}}})
    reading = _transport(http=lambda body: {
        "openOrders": [], "clearinghouseState": {"assetPositions": []},
        "userFills": [{"oid": 7, "coin": "BTC", "sz": value,
                       "time": T_FILL}]}[body["type"]]
    ).snapshot()
    assert (ack["outcome"] == "accepted") == \
        (reading["outcome"] == "accepted"), value


@pytest.mark.parametrize("coin", [123, True, "", None, 1.5, ["BTC"]])
def test_a_position_whose_coin_is_not_a_name_makes_the_reading_unusable(coin):
    """§2ter.3.4 — une exposition qu'on ne sait pas SITUER rend la lecture
    inutilisable. `123` et `True` sont « vrais » au sens de Python et ne
    sont le nom d'aucun instrument : les laisser passer met dans le livre
    une position que personne ne retrouvera jamais en cherchant BTC."""
    tx = _transport(http=lambda body: {
        "openOrders": [],
        "clearinghouseState": {"assetPositions": [
            {"position": {"coin": coin, "szi": "5.0"}}]},
        "userFills": []}[body["type"]])
    assert tx.snapshot()["outcome"] == "unknown", coin


@pytest.mark.parametrize("coin", [123, True, 1.5])
def test_a_position_under_an_unusable_name_never_lets_an_exit_conclude_flat(
        core, coin):
    """L'EFFET, MESURÉ DANS `close_position`. La sortie cherche son coin
    dans la lecture ; une position rangée sous un nom qui n'en est pas un
    ne correspond à rien, la boucle ne trouve rien, et la sortie conclut
    « il n'y a rien » — sur un compte qui porte 5 BTC.

    C'est l'unique erreur qui coûte, atteinte par le chemin le plus discret
    qui soit : une valeur mal typée dans une lecture par ailleurs propre.
    """
    e, x = core
    x.positions = [{"coin": coin, "net": 5.0}]
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.close_position(coin="BTC", boundary=BOUNDARY)
    assert len(x.placed) == sent


def test_a_documented_cancel_success_is_an_accepted_outcome():
    """§2ter.2.6 *(c)* — `cancelByCloid` rend `statuses: ["success"]`, une
    chaîne et non un enregistrement. La ranger dans « illisible »
    rendrait l'issue ACCEPTÉE inatteignable contre le vrai exchange."""
    got = HL.read_order_answer({"status": "ok", "response": {
        "type": "cancel", "data": {"statuses": ["success"]}}}, verb="cancel")
    assert got["outcome"] == "accepted"


def test_a_status_string_the_transport_does_not_know_is_unknown():
    """Fermé aux deux bouts : une chaîne de statut inconnue n'est ni un
    succès ni un refus."""
    got = HL.read_order_answer({"status": "ok", "response": {
        "data": {"statuses": ["peut-être"]}}})
    assert got["outcome"] == "unknown"


def test_the_transport_asks_for_the_order_by_its_client_identifier():
    """§2ter.2.3, classe A — `orderStatus` accepte « soit l'`oid` u64, soit
    le `cloid` hex de 16 octets », sur l'endpoint public : aucune clé."""
    asked = []

    def http(body):
        asked.append(dict(body))
        return {"status": "unknownOid"}

    _transport(http=http).order_status("0xdead")
    assert asked == [{"type": "orderStatus", "user": ACCOUNT, "oid": "0xdead"}]


def test_the_transport_reads_the_status_and_the_identifier_it_was_given():
    """La réponse documentée : `{"status": "order", "order": {"order":
    {"oid": …}, "status": …}}`."""
    got = _transport(http=lambda body: {
        "status": "order",
        "order": {"order": {"coin": "BTC", "oid": 91490942},
                  "status": "filled", "statusTimestamp": 1724361546645}}
    ).order_status("0xdead")
    assert got == {"outcome": "accepted", "status": "filled", "oid": 91490942}


def test_the_transport_reports_an_absent_order_as_the_exchange_said_it():
    """`unknownOid` est une réponse LISIBLE de l'exchange : le transport la
    range telle quelle, et c'est le noyau qui refuse de la convertir."""
    got = _transport(http=lambda body: {"status": "unknownOid"}).order_status(
        "0xdead")
    assert got == {"outcome": "accepted", "status": "unknownOid", "oid": None}


@pytest.mark.parametrize("junk", [
    None, 42, [], "unknownOid", {"statut": "order"},
    {"status": "order"},
    {"status": "order", "order": {"status": "filled"}},
    {"status": "order", "order": {"order": {"oid": 7}}},
    {"status": "order", "order": {"order": {"oid": "7"}, "status": "filled"}},
    {"status": "order", "order": {"order": {"oid": 7}, "status": 3}},
])
def test_an_order_status_that_cannot_be_read_is_unknown_and_never_a_refusal(
        junk):
    """P4 étendue à la consultation — l'illisible n'est jamais un refus. Un
    refus libère ; l'inconnu bloque."""
    got = _transport(http=lambda body: junk).order_status("0xdead")
    assert got["outcome"] == "unknown", junk


def test_a_consultation_the_transport_could_not_make_is_no_outcome_at_all(
        monkeypatch):
    """P3 conservée — sans adresse de compte, il n'y a personne à
    interroger, et ce n'est aucune des trois issues."""
    monkeypatch.delenv(HL.ACCOUNT_ENV, raising=False)
    tx = HL.HyperliquidTransport("testnet", account_address=None)
    with pytest.raises(X.TransportUnavailable):
        tx.order_status("0xdead")


def test_a_consultation_the_network_swallowed_is_unknown():
    """Pas de réponse du tout : l'ordre a pu vivre, rien n'est établi."""
    def http(body):
        raise TimeoutError("silence")

    assert _transport(http=http).order_status("0xdead")["outcome"] == "unknown"


def test_the_snapshot_carries_the_exchange_identifier_of_every_row():
    """§2ter.3.1 / 3.2 — `openOrders` et `userFills` remontent avec leur
    `oid` : c'est la clé du rapprochement, et la seule."""
    tx = _transport(http=lambda body: {
        "openOrders": [{"coin": "BTC", "oid": 11, "sz": "1.0"}],
        "clearinghouseState": {"assetPositions": []},
        "userFills": [{"coin": "BTC", "oid": 12, "sz": "2.0", "tid": 9,
                       "time": T_FILL}],
    }.get(body["type"]))
    reading = tx.snapshot()
    assert [r["oid"] for r in reading["open"]] == [11]
    assert [f["oid"] for f in reading["fills"]] == [12]


# --- objection 2 · une lecture incomplète n'est pas une absence ---

@pytest.mark.parametrize("state", [{}, {"assetPositions": None},
                                   {"assetPositions": {}},
                                   {"assetPositions": "aucune"},
                                   {"autreChose": []}])
def test_a_reading_without_a_positions_list_is_never_a_flat_position(state):
    """§2ter.3.4 — une réponse de positions qu'on ne sait pas lire rend la
    lecture inutilisable. La lire comme « aucune position » est le défaut
    jumeau de « funding absent donc zéro » : une réponse incomplète
    deviendrait une absence d'exposition, et le noyau lèverait sa
    protection sur une position bien réelle."""
    tx = _transport(http=lambda body: {
        "openOrders": [], "clearinghouseState": state, "userFills": []
    }[body["type"]])
    assert tx.snapshot()["outcome"] == "unknown", state


@pytest.mark.parametrize("kind", ["openOrders", "userFills"])
@pytest.mark.parametrize("row", [{"oid": 11, "sz": "1.0"},
                                 {"oid": 11, "coin": None, "sz": "1.0"},
                                 {"oid": 11, "coin": "", "sz": "1.0"}])
def test_a_row_without_a_usable_coin_makes_the_whole_reading_unknown(kind,
                                                                     row):
    """§2ter.3.4 — « une ligne sans `oid` lisible (OU SANS COIN) rend la
    lecture entière inutilisable ». Une exposition qu'on ne sait pas situer
    ne se borne à rien, et la borner quand même déclarerait sûrs des coins
    dont on ne sait rien. La règle est tenue au même endroit que celle de
    l'`oid` — une garantie tenue à un endroit et pas à l'autre est la forme
    de défaut que ce projet paie en boucle."""
    answers = {"openOrders": [], "clearinghouseState": {"assetPositions": []},
               "userFills": []}
    answers[kind] = [dict(row)]
    tx = _transport(http=lambda body: answers[body["type"]])
    assert tx.snapshot()["outcome"] == "unknown", (kind, row)


@pytest.mark.parametrize("kind", ["openOrders", "userFills"])
@pytest.mark.parametrize("row", [{"coin": "BTC", "sz": "1.0"},
                                 {"coin": "BTC", "sz": "1.0", "oid": None},
                                 {"coin": "BTC", "sz": "1.0", "oid": "11"},
                                 {"coin": "BTC", "sz": "1.0", "oid": 1.5}])
def test_a_row_without_a_readable_identifier_makes_the_whole_reading_unknown(
        kind, row):
    """§2ter.3.4 — la ligne n'est pas filtrée, et elle n'est pas rendue
    anonyme : c'est la LECTURE ENTIÈRE qui devient inutilisable."""
    answers = {"openOrders": [], "clearinghouseState": {"assetPositions": []},
               "userFills": []}
    answers[kind] = [dict(row)]
    tx = _transport(http=lambda body: answers[body["type"]])
    assert tx.snapshot()["outcome"] == "unknown", (kind, row)
