"""SORTIR ET METTRE À PLAT — `docs/history/tranches/2026-09-17-sortir-et-mettre-a-plat.md`.

Le run entre par les verbes des livraisons précédentes, sur la doublure à
carnet ; les comptes sont servis par une doublure qui tient ses frais, son
P&L réalisé, son funding et un `accountValue` cohérents.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import (ExecutionRefusal,
                                                     TransportUnavailable)
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_exit as X
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4 import canary_run as RUN
from tests.test_l4_canary_envoi import Carnet0
from tests.test_l4_canary_fins import Approbateur, _ouvert
from tests.test_l4_canary_run import qualifie  # noqa: F401

TAUX = 0.00045
STOP = E.client_id("canary-r1", "ETH", 11, "protect")
OUVERTURE = E.client_id("canary-r1", "ETH", 1, "open")


class Comptes(Carnet0):
    """Frais, P&L réalisé, funding et `accountValue` tenus ensemble."""

    def __init__(self, *, funding=0.0, derive=0.0, illisible=(), **kw):
        super().__init__(**kw)
        self.funding, self.derive, self.illisible = funding, derive, set(illisible)
        self.sortie_rejetee = False

    def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                    reduce_only=False):
        if self.sortie_rejetee:
            self.markets.append({"coin": coin, "cloid": cloid, "rejet": True})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Reduce only order would increase "
                                       "position."}]}}}
        return super().market_open(coin, buys, qty, px, slippage,
                                   cloid=cloid, reduce_only=reduce_only)

    def _comptes(self):
        lignes, entree = [], None
        for f in self.fills:
            sz, px = float(f["sz"]), float(f["px"])
            ferme = entree is not None and f is not self.fills[0]
            pnl = (px - entree) * sz if ferme else 0.0
            entree = px if entree is None else entree
            lignes.append({**f, "fee": str(TAUX * px * sz),
                           "closedPnl": str(pnl)})
        return lignes

    def __call__(self, body):
        kind = body.get("type")
        if "panne:" + str(kind) in self.illisible:
            raise RuntimeError("coupure")
        if kind in self.illisible:
            return {"illisible": True}
        if kind == "userFills":
            return self._comptes()
        if kind == "userFunding":
            return [{"time": 1, "delta": {"type": "funding", "coin": "ETH",
                                          "usdc": str(self.funding)}},
                    {"time": 2, "delta": {"type": "funding", "coin": "BTC",
                                          "usdc": "-9.0"}}]
        rendu = super().__call__(body)
        if kind == "clearinghouseState" and isinstance(rendu, dict):
            lignes = self._comptes()
            valeur = 21.0 + sum(float(l["closedPnl"]) - float(l["fee"])
                                for l in lignes) + self.funding + self.derive
            rendu["marginSummary"] = {"accountValue": str(valeur)}
        return rendu


def _entre(tmp_path, carnet):
    run, horloge = _ouvert(tmp_path, carnet)
    ecrivain = E.EcrivainCanary(run)
    rendu = E.entrer(run, ecrivain, pause=horloge.attendre,
                     annoncer=Approbateur(run, horloge, ["approuvée"]))
    ecrivain.close()
    return run, horloge, rendu


def _journaliser(run, cloid, oid, *, reduce_only, intent):
    """Un ordre que le journal connaît, écrit par le vrai `Journal`."""
    journal = run.safety.executor.journal
    journal.append({"event": "target", "cloid": cloid, "coin": "ETH",
                    "side": -1, "qty": 0.005, "boundary": 77,
                    "intent": intent, "reduce_only": reduce_only,
                    "candidate": "canary-r1"})
    if oid is None:
        journal.append({"event": "undetermined", "cloid": cloid,
                        "coin": "ETH", "candidate": "canary-r1",
                        "why": "scène"})
    else:
        journal.append({"event": "ack", "cloid": cloid, "coin": "ETH",
                        "oid": oid, "candidate": "canary-r1"})


def _acceptation(run):
    return R.read(run.repertoire / RUN.ACCEPTATION)["lines"]


# --- la sortie et la mise à plat

def test_the_nominal_exit_flattens_and_really_cancels_the_stop(
        tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, rendu = _entre(tmp_path, carnet)
    assert rendu["protege"] is True
    sortie = X.sortir(run, 1)
    assert sortie["outcome"] == "accepted"
    assert carnet.markets[-1]["reduce_only"] is True and carnet.position == 0
    plat = X.mettre_a_plat(run, "fin du canary")
    run.fermer()
    assert plat["stops_annules"] == [STOP]
    # L2 neutralise aussi l'ouverture remplie non encore réconciliée.
    assert [c["cloid"] for c in carnet.cancels] == [OUVERTURE, STOP]
    assert plat["rapport"]["flat"] is True
    assert plat["rapport"]["outstanding"] == []
    assert run.safety.armed() is True
    assert [l["event"] for l in _acceptation(run)][-2:] == ["sortie",
                                                            "mise_a_plat"]


def test_flattening_with_a_position_exits_before_cancelling(tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    plat = X.mettre_a_plat(run, "kill")
    run.fermer()
    assert carnet.position == 0 and plat["rapport"]["flat"] is True
    ordre = [(v, c) for v, c in carnet.calls if v in ("market", "cancel")]
    assert ordre[-1] == ("cancel", STOP)
    assert ordre.index(("cancel", STOP)) > [v for v, _ in ordre].index("market")


def test_an_unreadable_position_never_cancels_a_stop(tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    carnet._unreadable = True
    plat = X.mettre_a_plat(run, "fin")
    run.fermer()
    assert plat["stops_annules"] == []
    assert STOP not in [c["cloid"] for c in carnet.cancels]
    assert plat["rapport"]["flat"] is False
    assert plat["echecs"][0].startswith("stops gardés : position illisible — ")
    assert _acceptation(run)[-1]["echecs"] == plat["echecs"]


def test_a_refused_stop_cancellation_is_named(tmp_path, qualifie):
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    run.safety.executor.cancel_order = lambda c: (_ for _ in ()).throw(
        TransportUnavailable("coupure"))
    plat = X.mettre_a_plat(run, "fin")
    run.fermer()
    assert plat["stops_annules"] == [] and plat["rapport"]["flat"] is False
    assert plat["echecs"] == [f"annulation de {STOP} refusée — coupure"]


def test_an_empty_inventory_is_still_flattened(tmp_path, qualifie):
    carnet = Comptes()
    run, _ = _ouvert(tmp_path, carnet)
    plat = X.mettre_a_plat(run, "fin sans exécution")
    run.fermer()
    assert plat == {"rapport": plat["rapport"], "stops_annules": [],
                    "echecs": []}
    assert plat["rapport"]["flat"] is True and carnet.cancels == []


def test_a_refused_exit_is_named(tmp_path, qualifie):
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    run._transport.snapshot = lambda: (_ for _ in ()).throw(
        TransportUnavailable("coupure"))
    sortie = X.sortir(run, 1)
    run.fermer()
    assert sortie["outcome"] == "refused" and "coupure" in sortie["why"]
    assert _acceptation(run)[-1]["outcome"] == "refused"
    assert _acceptation(run)[-1]["why"] == sortie["why"]


def test_an_exit_of_unknown_outcome_is_not_a_refusal(tmp_path, qualifie):
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    run.safety.executor.close_position = lambda **k: (_ for _ in ()).throw(
        ExecutionRefusal("envoi sans réponse", outcome="unknown"))
    sortie = X.sortir(run, 1)
    run.fermer()
    assert sortie == {"outcome": "unknown", "why": "envoi sans réponse"}
    assert _acceptation(run)[-1]["outcome"] == "unknown"


# --- les deux lectures finales

def _plat(tmp_path):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    X.mettre_a_plat(run, "fin")
    return run, horloge, carnet


def _meme_cause(run, evenement, constat):
    """La ligne durable porte LA cause du constat, pas une seconde."""
    ligne = _acceptation(run)[-1]
    assert ligne["event"] == evenement
    assert (ligne["classe"], ligne["cause"]) == (constat["classe"],
                                                 constat["preuve"])


def test_two_flat_readings_establish_the_final_state(tmp_path, qualifie):
    run, horloge, _ = _plat(tmp_path)
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["constat"]["classe"] == "établi"
    _meme_cause(run, "lectures_finales", rendu["constat"])
    premiere, seconde = rendu["lectures"]
    assert seconde["t"] - premiere["t"] == 5
    assert premiere == {**premiere, "position": 0, "ordres_ouverts": 0,
                        "fills_oid_inconnu": 0, "en_vol": 0,
                        "exploitable": True}


def test_readings_too_close_are_unknown(tmp_path, qualifie):
    run, _, _ = _plat(tmp_path)
    rendu = X.deux_lectures(run, ecart_s=5, pause=lambda _s: None)
    run.fermer()
    assert rendu["constat"] == {**rendu["constat"], "classe": "inconnu",
                                "preuve": "lectures trop proches (< 5 s)"}


def test_an_unreadable_final_reading_is_unknown(tmp_path, qualifie):
    run, horloge, carnet = _plat(tmp_path)
    carnet._unreadable = True
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["constat"]["classe"] == "inconnu"
    cause = rendu["lectures"][0].pop("cause")
    assert rendu["lectures"][0] == {"exploitable": False,
                                    "t": rendu["lectures"][0]["t"]}
    assert cause.startswith("lecture refusée — ")
    assert cause in rendu["constat"]["preuve"]


@pytest.mark.parametrize("defaut", ["position", "ordre", "fill_inconnu"])
def test_a_final_state_that_is_not_flat_is_a_contradiction(
        tmp_path, qualifie, defaut):
    run, horloge, carnet = _plat(tmp_path)
    if defaut == "position":
        carnet.position = 0.005
    elif defaut == "ordre":
        carnet.resting[999] = {"coin": "ETH", "cloid": None, "sz": 1.0,
                               "orig": 1.0, "buys": True, "px": "1"}
    else:
        # DATÉ DANS LA FENÊTRE DU RUN (R9) : un fill antérieur serait
        # historique, et ne contredirait rien à lui seul.
        carnet.fills.append({"coin": "ETH", "px": "2000.0", "sz": "0.001",
                             "oid": 12345, "cloid": None, "tid": 1,
                             "time": _debut_de_fenetre(run), "hash": "0x1"})
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["constat"]["classe"] == "contredit"
    champ = {"position": "position", "ordre": "ordres_ouverts",
             "fill_inconnu": "fills_oid_inconnu"}[defaut]
    assert rendu["lectures"][0][champ]
    autres = {"position", "ordres_ouverts", "fills_oid_inconnu"} - {champ}
    assert not any(rendu["lectures"][0][c] for c in autres)


def _debut_de_fenetre(run) -> int:
    """`T0 − Δ` du noyau : la première ligne du journal du run (R9)."""
    return run.safety.executor.journal.read()[0]["t"] * 1000 - 24 * 3600_000


def test_an_unknown_fill_before_the_window_is_counted_not_contradicting(
        tmp_path, qualifie):
    """R9 — la condition *(b)* de C9 ne compte que les fills d'`oid`
    inconnu datés dans la fenêtre ; un fill antérieur est compté à part,
    publié historique, et l'état final reste plat."""
    run, horloge, carnet = _plat(tmp_path)
    carnet.fills.append({"coin": "ETH", "px": "2000.0", "sz": "0.001",
                         "oid": 12345, "cloid": None, "tid": 1,
                         "time": _debut_de_fenetre(run) - 1, "hash": "0x1"})
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["constat"]["classe"] == "établi", rendu["constat"]
    assert [l["fills_oid_inconnu"] for l in rendu["lectures"]] == [0, 0]
    assert [l["fills_historiques"] for l in rendu["lectures"]] == [1, 1]


def test_an_order_still_in_flight_contradicts_the_final_state(
        tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["lectures"][0]["en_vol"] >= 1
    assert rendu["constat"]["classe"] == "contredit"


# --- la comptabilité

def test_the_accounts_reconcile_to_the_account_value(tmp_path, qualifie):
    run, _, _ = _plat(tmp_path)
    comptes = X.comptabilite(run, solde_avant=21.0, debut_ms=0)
    run.fermer()
    assert comptes["constat"]["classe"] == "établi"
    assert [l["sz"] for l in comptes["fills"]] == [0.005, 0.005]
    assert comptes["frais"] == pytest.approx(2 * TAUX * 2000 * 0.005)
    assert comptes["pnl_net"] == pytest.approx(-comptes["frais"])
    assert comptes["funding"] == 0.0
    assert _acceptation(run)[-1]["event"] == "comptabilite"


def test_funding_of_this_coin_counts_and_others_do_not(tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    X.mettre_a_plat(run, "fin")
    carnet.funding = -0.05
    comptes = X.comptabilite(run, solde_avant=21.0, debut_ms=0)
    run.fermer()
    assert comptes["funding"] == pytest.approx(-0.05)
    assert comptes["constat"]["classe"] == "établi"


@pytest.mark.parametrize("derive,classe", [
    (0.02, "contredit"), (-0.02, "contredit"), (0.01, "établi"),
])
def test_an_unexplained_gap_is_a_contradiction(tmp_path, qualifie, derive,
                                               classe):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    X.mettre_a_plat(run, "fin")
    carnet.derive = derive
    comptes = X.comptabilite(run, solde_avant=21.0, debut_ms=0)
    run.fermer()
    assert comptes["constat"]["classe"] == classe
    _meme_cause(run, "comptabilite", comptes["constat"])


@pytest.mark.parametrize("illisible,solde,cause", [
    ("userFills", 21.0, "fills ou funding mal formés : TypeError"),
    ("userFunding", 21.0, "fills ou funding mal formés : TypeError"),
    ("panne:userFills", 21.0, "userFills : RuntimeError: coupure"),
    ("panne:userFunding", 21.0, "userFunding : RuntimeError: coupure"),
    ("clearinghouseState", 21.0, "accountValue illisible"),
    (None, -1.0, "solde de référence illisible : -1.0"),
    (None, True, "solde de référence illisible : True"),
    (None, False, "solde de référence illisible : False"),
])
def test_unreadable_accounts_are_unknown(tmp_path, qualifie, illisible,
                                         solde, cause):
    """Chaque absence porte sa cause : une panne n'est pas un compte vide."""
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    X.mettre_a_plat(run, "fin")
    if illisible:
        carnet.illisible.add(illisible)
    comptes = X.comptabilite(run, solde_avant=solde, debut_ms=0)
    run.fermer()
    assert comptes["constat"]["classe"] == "inconnu"
    assert comptes["pnl_net"] is None
    assert comptes["constat"]["preuve"] == f"comptes illisibles : {[cause]}"
    _meme_cause(run, "comptabilite", comptes["constat"])


def test_only_the_fills_of_this_run_are_counted(tmp_path, qualifie):
    carnet = Comptes()
    run, horloge, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    X.mettre_a_plat(run, "fin")
    carnet.fills.append({"coin": "ETH", "px": "2000.0", "sz": "0.001",
                         "oid": 4242, "cloid": None, "tid": 9, "time": 9,
                         "hash": "0x9"})
    comptes = X.comptabilite(run, solde_avant=21.0, debut_ms=0)
    run.fermer()
    assert 4242 not in [l["oid"] for l in comptes["fills"]]


def test_only_stops_are_cancelled_beyond_the_frozen_protocol(
        tmp_path, qualifie):
    """Un ordre reduce-only NON stop, encore vivant, n'est pas annulé ici."""
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    autre = "0x" + "7" * 32
    _journaliser(run, autre, 777, reduce_only=True, intent="close")
    carnet.resting[777] = {"coin": "ETH", "cloid": autre, "sz": 0.005,
                           "orig": 0.005, "buys": False, "px": "2100"}
    plat = X.mettre_a_plat(run, "fin")
    run.fermer()
    assert plat["stops_annules"] == [STOP]
    assert autre not in [c["cloid"] for c in carnet.cancels]
    assert autre in plat["rapport"]["outstanding"]


def test_no_stop_is_cancelled_on_an_undetermined_coin(tmp_path, qualifie):
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    X.sortir(run, 1)
    _journaliser(run, "0x" + "8" * 32, None, reduce_only=False, intent="open")
    plat = X.mettre_a_plat(run, "fin")
    run.fermer()
    assert plat["rapport"]["undetermined_coins"] == ["ETH"]
    assert plat["stops_annules"] == []
    assert plat["echecs"] == ["stops gardés : coin indéterminé ['ETH']"]
    assert STOP not in [c["cloid"] for c in carnet.cancels]


def test_no_stop_is_cancelled_while_a_position_remains(tmp_path, qualifie):
    carnet = Comptes()
    run, _, _ = _entre(tmp_path, carnet)
    carnet.sortie_rejetee = True
    plat = X.mettre_a_plat(run, "fin")
    run.fermer()
    assert carnet.position == 0.005 and plat["rapport"]["undetermined_coins"] == []
    assert plat["stops_annules"] == []
    assert plat["echecs"] == ["stops gardés : position ouverte"]
    assert STOP not in [c["cloid"] for c in carnet.cancels]


def test_a_capped_fill_history_is_not_a_final_reading(tmp_path, qualifie):
    run, horloge, carnet = _plat(tmp_path)
    carnet.fills.extend({"coin": "ETH", "px": "1", "sz": "1", "oid": 1,
                         "cloid": None, "tid": i, "time": i, "hash": "0x0"}
                        for i in range(2000))
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    assert rendu["constat"]["classe"] == "inconnu"
    assert rendu["lectures"][0]["exploitable"] is False
    assert "historique de fills inexploitable" in rendu["constat"]["preuve"]


def test_an_intention_in_flight_alone_contradicts_the_final_state(
        tmp_path, qualifie):
    run, horloge, carnet = _plat(tmp_path)
    _journaliser(run, "0x" + "9" * 32, 778, reduce_only=True, intent="close")
    rendu = X.deux_lectures(run, ecart_s=5, pause=horloge.attendre)
    run.fermer()
    premiere = rendu["lectures"][0]
    assert (premiere["en_vol"], premiere["ordres_ouverts"],
            premiere["position"], premiere["fills_oid_inconnu"]) == (1, 0, 0, 0)
    assert rendu["constat"]["classe"] == "contredit"
