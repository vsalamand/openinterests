"""LE PORT DE SONDE — il pilote L1 et L2, et il pose un ordre `resting`.

Contrat `docs/history/machine/L3-PILOT-CONTRACT.md` §2, §5 ; addendum 1 §1, §1bis,
§3 ; contrat de preuve 1.2 + 1.3 + **addendum 1.4**.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
Une seule, et elle est décisionnelle : **les L1 et L2 gelés peuvent-ils
être pilotés par un port témoin qui pose un ordre `resting` sous les
identités du plan, avec une mise à plat L2 qui neutralise ces ordres ?**
Si non, l'arbitrage D2 tombe, et la spec dit quoi faire — retour en
conception.

Il n'y a donc **aucun chemin nominal ici** : pas de pilote, pas de `run()`,
pas de verdict de campagne, pas de procédure. Le port est exercé en
pilotant `Executor` et `Safety` sur la doublure, directement.

CE QUI EST PROUVÉ, ET CE QUI NE L'EST PAS
-------------------------------------------
**H** — l'orchestration : les lignes, les appels, les identités, les
transitions. **Jamais T** — ce que l'exchange répond. Aucune clé, aucun
réseau, aucune signature réelle ; les clés sont factices et en clair.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from types import MappingProxyType

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from exchange_double import ExchangeDouble, EVENTS                # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import probe_port as PO       # noqa: E402
from openinterests.research.machine import transcript as T        # noqa: E402
from openinterests.research.machine.execution import (            # noqa: E402
    Executor, ExecutionRefusal, Journal)
from openinterests.research.machine.safety import Safety          # noqa: E402
from openinterests.research.machine.wiring import Wiring          # noqa: E402

COMPTE = "0x00000000000000000000000000000000000000c2"
CAND = "M1-C1-V2"


def _plan(network="testnet"):
    sonde = object.__new__(R.Probe)
    sonde.candidate, sonde.network = CAND, network
    return R.Probe._build_the_plan(sonde)


def _label(network="testnet"):
    sonde = object.__new__(R.Probe)
    sonde.candidate, sonde.network = CAND, network
    return R.Probe.label.fget(sonde)


def _piece(tmp_path, double=None, plan=None):
    """Le montage minimal : témoin, port, exécuteur, garde — sur la
    doublure. Le journal est DÉSARMÉ comme un opérateur le ferait : le
    coupe-circuit est armé par défaut, et le port ne se l'accorde pas."""
    double = double or ExchangeDouble()
    plan = plan or _plan()
    journal = tmp_path / "journal.jsonl"
    Journal(journal).append({"event": "unblock", "candidate": _label()})
    temoin = T.Recorder(directory=tmp_path / "t", code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=COMPTE, run="testnet-1",
                        attempt="1")
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    port = PO.ProbePort(transport=transport, recorder=temoin, plan=plan)
    executeur = Executor(Journal(journal), port, candidate=_label())
    return double, plan, temoin, port, executeur, Safety(executeur), journal


def _lines(temoin):
    return [json.loads(l) for l
            in temoin.path.read_text(encoding="utf-8").splitlines() if l]


# ============================================================================
# LA QUESTION DÉCISIONNELLE — L1 PILOTÉ POSE UN ORDRE `resting`
# ============================================================================

def test_l1_driven_by_the_port_rests_an_order_under_the_plan_identity(
        tmp_path):
    """L'INCERTITUDE QUE CETTE UNITÉ EXISTE POUR RÉDUIRE.

    L'ordre part par L1 — donc le journal le voit, donc l'inventaire de la
    mise à plat le verra —, il porte l'identité du PLAN, et l'accusé est
    `resting {oid}`, la seule forme que le lecteur gelé rend comme telle.
    """
    double, plan, temoin, _port, executeur, _garde, journal = _piece(tmp_path)
    intention = plan[0]["intentions"][0]

    resultat = executeur.open_position(coin=intention["coin"],
                                       side=intention["side"], qty=0.01,
                                       boundary=0)

    assert resultat["outcome"] == "accepted"
    assert len(double.orders) == 1, "aucun ordre limite n'est parti"
    assert double.orders[0]["cloid"] == intention["cloid"], \
        "l'ordre ne porte pas l'identité du plan"
    assert double.markets == [], "un ordre au marché est parti à sa place"
    assert double.orders[0]["kind"]["limit"]["tif"] in R.RESTING_TIF, \
        "le `tif` envoyé n'est pas un `tif` qui repose"
    assert double.resting, "l'accusé n'a pas laissé d'ordre au carnet"
    evenements = [json.loads(l)["event"] for l
                  in journal.read_text(encoding="utf-8").splitlines() if l]
    assert "target" in evenements and "ack" in evenements


def test_the_flatten_of_l2_neutralises_the_orders_the_port_placed(tmp_path):
    """ET LA SECONDE MOITIÉ DE LA QUESTION. Un ordre posé par ce chemin
    doit être NEUTRALISABLE par `Safety.flatten` — sinon « aucune position
    ne survit à un arrêt » serait faux pour un ordre au carnet, et
    l'arbitrage D2 tomberait."""
    double, plan, _t, _p, executeur, garde, journal = _piece(tmp_path)
    intention = plan[0]["intentions"][0]
    executeur.open_position(coin=intention["coin"], side=intention["side"],
                            qty=0.01, boundary=0)
    assert double.resting

    verdict = garde.flatten("essai de mise à plat")

    assert double.cancels, "L2 n'a annulé aucun ordre"
    assert double.cancels[0]["cloid"] == intention["cloid"]
    assert not double.resting, "un ordre est resté au carnet"
    lignes = [json.loads(l) for l
              in journal.read_text(encoding="utf-8").splitlines() if l]
    evenements = [l["event"] for l in lignes]
    assert "block" in evenements
    assert evenements.index("block") < len(evenements) - 1, \
        "la ligne `block` doit précéder les annulations"
    assert verdict["state"]


def test_the_pilot_never_disarms_the_breaker_itself(tmp_path):
    """§2 de l'addendum — le désarmement est un acte d'OPÉRATEUR. Sur un
    journal neuf, rien ne part : un port qui écrirait `unblock` viderait le
    coupe-circuit de ce contre quoi il garde."""
    double = ExchangeDouble()
    plan = _plan()
    journal = tmp_path / "journal.jsonl"          # jamais désarmé
    temoin = T.Recorder(directory=tmp_path / "t", code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=COMPTE, run="r",
                        attempt="1")
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    port = PO.ProbePort(transport=transport, recorder=temoin, plan=plan)
    executeur = Executor(Journal(journal), port, candidate=_label())
    with pytest.raises(ExecutionRefusal) as leve:
        executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    assert "coupe-circuit" in str(leve.value).lower()
    assert double.orders == []
    contenu = journal.read_text(encoding="utf-8") if journal.exists() else ""
    assert "unblock" not in contenu, "le port s'est désarmé lui-même"


# ============================================================================
# LE PRIX DE MARQUE — SEULE SOURCE, TÉMOIGNÉE
# ============================================================================

def test_the_mark_price_comes_from_metaandassetctxs_and_is_witnessed(
        tmp_path):
    """§1 — un appel, une ligne `call`, une ligne `answer` : le prix et le
    pas sont lus AU MÊME INSTANT, et c'est cette ligne qui les date."""
    double, plan, temoin, _p, executeur, _g, _j = _piece(tmp_path)
    executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    lignes = _lines(temoin)
    lectures = [l for l in lignes
                if l["kind"] == "call" and l["verb"] == "metaAndAssetCtxs"]
    assert lectures, "le prix de marque n'a pas été témoigné"
    assert "metaAndAssetCtxs" in double.bodies


def test_the_place_line_carries_the_three_values_and_their_joint(tmp_path):
    """§1bis — `limit_px`, `tif`, `reference_mark_px`, `reference_seq`.

    Trois valeurs, trois noms, jamais confondus : une référence ne s'envoie
    jamais, un prix limite ne valorise jamais rien. Et `reference_seq` est
    la SEULE jointure entre le prix envoyé et la lecture qui l'a fondé.
    """
    double, plan, temoin, _p, executeur, _g, _j = _piece(tmp_path)
    executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    lignes = _lines(temoin)
    place = [l for l in lignes if l["kind"] == "call" and l["verb"] == "place"]
    assert len(place) == 1
    arguments = place[0]["arguments"]
    for champ in ("limit_px", "tif", "reference_mark_px", "reference_seq",
                  "rule"):
        assert champ in arguments, champ
    assert arguments["reference_mark_px"] != arguments["limit_px"], \
        "la référence et le prix envoyé sont confondus"
    fondatrice = [l for l in lignes if l["seq"] == arguments["reference_seq"]]
    assert fondatrice and fondatrice[0]["verb"] == "metaAndAssetCtxs"
    assert fondatrice[0]["seq"] < place[0]["seq"]
    assert fondatrice[0]["incarnation"] == place[0]["incarnation"]


def test_a_reader_can_recompute_the_limit_price_from_the_lines_alone(
        tmp_path):
    """… et le lecteur doit pouvoir REFAIRE le calcul SANS RIEN SAVOIR de la
    fixture. Le pas `szDecimals` se lit dans la réponse `metaAndAssetCtxs`
    que `reference_seq` désigne — la même réponse qui porte le prix, au même
    instant. Le prendre dans la doublure ferait refaire le calcul avec une
    valeur que le transcript ne contient pas, et la vérification ne dirait
    plus rien des lignes."""
    _d, _pl, temoin, _p, executeur, _g, _j = _piece(tmp_path)
    executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    lignes = _lines(temoin)
    place = [l for l in lignes
             if l["kind"] == "call" and l["verb"] == "place"][0]
    arguments = place["arguments"]
    reponse = [l for l in lignes if l["kind"] == "answer"
               and l["call_seq"] == arguments["reference_seq"]][0]
    meta, _contextes = reponse["body"]
    pas = [i["szDecimals"] for i in meta["universe"]
           if i["name"] == arguments["coin"]][0]

    refait = PO.size_and_price(
        arguments["reference_mark_px"], pas, arguments["side"],
        R.PASSIVE_FACTOR[arguments["side"]], R.MIN_NOTIONAL_USD)

    assert refait["limit_px"] == arguments["limit_px"]
    assert refait["qty"] == arguments["qty"]


def test_changing_the_mark_changes_the_order_and_the_mid_changes_nothing(
        tmp_path):
    """§1 critère 2 — `markPx` dimensionne ; `midPx` et `oraclePx` de la
    MÊME réponse ne dimensionnent rien. Un mid n'est pas un prix de marque,
    et le renommer n'en ferait pas un."""
    prix = {}
    for mark in ("2000.0", "4000.0"):
        double = ExchangeDouble(mark_px=mark)
        _d, _pl, temoin, _p, executeur, _g, _j = _piece(
            tmp_path / mark, double=double)
        executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
        place = [l for l in _lines(temoin)
                 if l["kind"] == "call" and l["verb"] == "place"][0]
        prix[mark] = (place["arguments"]["limit_px"],
                      place["arguments"]["qty"])
    assert prix["2000.0"][0] != prix["4000.0"][0], \
        "le prix de marque ne valorise pas le prix limite"
    assert prix["2000.0"][1] != prix["4000.0"][1], \
        "le prix de marque ne dimensionne pas la quantité"


def test_without_a_mark_price_nothing_is_placed(tmp_path):
    """§1, conditions d'arrêt — réponse absente ou illisible : l'intention
    ne part pas, zéro appel sur le signataire. Ce n'est pas une rupture ;
    le scénario vaudra non mesuré et la borne décidera."""
    class SansPrix(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "metaAndAssetCtxs":
                self.bodies.append("metaAndAssetCtxs")
                return [{"universe": []}, []]
            return super().__call__(body)

    double = SansPrix()
    _d, _pl, _t, _p, executeur, _g, _j = _piece(tmp_path, double=double)
    with pytest.raises(ExecutionRefusal) as leve:
        executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    assert "prix de marque" in str(leve.value)
    assert double.orders == [], "un ordre est parti sans prix de marque lu"


# ============================================================================
# LES BORNES DU PORT — UNE INTENTION, UN `place`, AU PLUS
# ============================================================================

def test_an_intention_is_placed_at_most_once(tmp_path):
    """§1bis — aucune relance, silencieuse ou non, quelle que soit la
    réponse. Le port ne s'en remet pas au refus de L1 : il ne réessaie
    pas."""
    double, plan, _t, port, _e, _g, _j = _piece(tmp_path)
    intention = plan[0]["intentions"][0]
    ordre = {"cloid": intention["cloid"], "coin": "ETH", "side": 1,
             "qty": 0.01, "reduce_only": False}
    port.place(dict(ordre))
    with pytest.raises(ExecutionRefusal) as leve:
        port.place(dict(ordre))
    assert "au plus" in str(leve.value)
    assert len(double.orders) == 1


def test_a_cloid_outside_the_plan_never_leaves(tmp_path):
    """Le port n'envoie que ce que le plan a déclaré. Un `cloid` inconnu
    est un ordre que personne n'a spécifié."""
    double, _pl, _t, port, _e, _g, _j = _piece(tmp_path)
    with pytest.raises(ExecutionRefusal):
        port.place({"cloid": "0xdeadbeef", "coin": "ETH", "side": 1,
                    "qty": 0.01, "reduce_only": False})
    assert double.orders == []


def test_no_boolean_ever_reaches_a_call_line(tmp_path):
    """§3.4 — aucune valeur booléenne sur une ligne locale hors le
    `reduce_only` d'une intention. Le `role` du plan dit la même chose sans
    en être un ; une ligne qui en porterait un serait refusée à
    l'écriture, et le port ne doit pas dépendre de ce refus."""
    _d, plan, temoin, _p, executeur, _g, _j = _piece(tmp_path)
    executeur.open_position(coin="ETH", side=1, qty=0.01, boundary=0)
    for ligne in _lines(temoin):
        if ligne["kind"] not in ("call", "plan", "genesis", "discard"):
            continue
        for cle, valeur in (ligne.get("arguments") or {}).items():
            assert not isinstance(valeur, bool), (ligne["kind"], cle)


# ============================================================================
# LE TÉMOIN NE BLOQUE JAMAIS UNE LECTURE
# ============================================================================

class TemoinCasse:
    """Un témoin qui lève sur toute écriture, d'un type arbitraire."""

    broken = True

    def call(self, *_a, **_k):
        raise RuntimeError("témoin fâché")

    def answer(self, **_k):
        raise RuntimeError("témoin fâché")

    def discard(self, *_a):
        raise RuntimeError("témoin fâché")


class TemoinBriseApresLaDemande:
    """Un témoin qui écrit la ligne `call` et TOMBE sur la réponse.

    Le cas que le premier témoin brisé ne couvrait pas : quand `call`
    échoue, la branche `answer` n'est jamais atteinte, et une exception
    remontée depuis CELLE-CI passait inaperçue. La campagne l'a nommé.
    """

    def __init__(self):
        self.calls = []

    def call(self, verb, arguments):
        self.calls.append(verb)
        return {"seq": len(self.calls)}

    def answer(self, **_k):
        raise RuntimeError("témoin fâché sur la réponse")

    def discard(self, *_a):
        raise RuntimeError("témoin fâché sur le rejet")


def test_a_witness_that_breaks_on_the_answer_never_reaches_l1(tmp_path):
    """§6.2 encore, et de l'autre côté de l'appel. La réponse est déjà
    revenue de l'exchange quand le témoin tombe : la lever ferait perdre à
    L1 une réponse QUI EXISTE, et transformerait une panne de journal en
    issue inconnue."""
    double = ExchangeDouble()
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    temoin = TemoinBriseApresLaDemande()
    port = PO.ProbePort(transport=transport, recorder=temoin, plan=_plan())
    lu = port.snapshot()
    assert temoin.calls == ["clearinghouseState"]
    assert lu["outcome"] == "accepted", \
        "la réponse de l'exchange a été perdue par la panne du témoin"
    port.cancel("0x1", "ETH")
    assert double.cancels, "l'annulation a été bloquée par le témoin"


def test_a_read_reaches_the_exchange_whatever_the_witness_does(tmp_path):
    """§6.2 — bloquer une lecture parce que son propre journal est en panne
    transformerait une panne de témoin en position inconnue, au moment
    précis où l'on a besoin de la connaître. L'exception n'est pas une
    `OSError` : n'importe quel type doit passer."""
    double = ExchangeDouble()
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    port = PO.ProbePort(transport=transport, recorder=TemoinCasse(),
                        plan=_plan())
    lu = port.snapshot()
    assert double.bodies, "la lecture n'a pas atteint l'exchange"
    assert lu["outcome"] == "accepted"


def test_a_cancel_reaches_the_exchange_whatever_the_witness_does(tmp_path):
    """Et une annulation aussi : c'est une réduction de risque, et §6.2 les
    laisse toutes passer."""
    double = ExchangeDouble()
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    port = PO.ProbePort(transport=transport, recorder=TemoinCasse(),
                        plan=_plan())
    port.cancel("0x1", "ETH")
    assert double.cancels, "l'annulation a été bloquée par le témoin"


# ============================================================================
# LA DOUBLURE NE REVENDIQUE RIEN
# ============================================================================

def test_the_double_exposes_only_the_two_seams():
    """§3 H1 — les deux seams que le transport gelé expose déjà, et rien
    d'autre. Une méthode publique de plus serait une API inventée."""
    double = ExchangeDouble()
    publiques = {n for n in dir(double)
                 if not n.startswith("_") and callable(getattr(double, n))}
    assert publiques == {"order", "market_open", "cancel_by_cloid",
                         "withdraw_from_bridge"}
    assert callable(double), "le seam `http` doit être l'objet lui-même"


def test_every_shape_the_double_returns_is_read_by_the_frozen_readers():
    """§3 H2 — une forme que L1 ne lit pas n'existe pas dans la doublure.
    Il n'y a pas de seconde description de l'API : il y a le code gelé, et
    une doublure qui ne sait produire que ce qu'il accepte."""
    from openinterests.research.machine.hl_transport import (
        ORDER, read_order_answer, read_status_answer)
    from exchange_double import _resting, filled

    assert read_order_answer(_resting(7), verb=ORDER)["outcome"] == "accepted"
    assert read_order_answer(filled(7, 0.01, "2000.0"),
                             verb=ORDER)["outcome"] == "accepted"
    double = ExchangeDouble()
    assert read_status_answer({"status": "unknownOid"})["outcome"] == \
        "accepted"
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    assert transport.snapshot()["outcome"] == "accepted"


def test_the_double_refuses_an_event_outside_its_closed_table():
    """§3, conditions d'arrêt — une trace qui exigerait une forme absente
    des fixtures L1 n'est pas écrite : la propriété manquante est nommée
    comme T, jamais simulée."""
    double = ExchangeDouble(script=["une_transition_inventee"])
    with pytest.raises(AssertionError) as leve:
        double.order("ETH", True, 0.01, 1000.0, {}, cloid="0x1")
    assert "hors de la table fermée" in str(leve.value)
    assert "T" in str(leve.value)


def test_the_double_is_deterministic():
    """Aucune horloge, aucun aléa : deux exécutions de la même trace
    donnent les mêmes identifiants, donc les mêmes lignes."""
    def trace():
        double = ExchangeDouble(script=["fill"])
        double.order("ETH", True, 0.01, 1000.0, {}, cloid="0x1")
        return double.fills

    assert trace() == trace()


def _executable_strings(fichier: Path):
    """Toutes les chaînes littérales d'un fichier SAUF ses docstrings.

    Une docstring décrit ; une chaîne exécutable est un chemin, un nom, un
    argument — c'est là qu'une écriture se nomme. Les confondre rendrait
    n'importe quelle interdiction invérifiable dès qu'on l'explique.
    """
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    docs = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, (ast.Module, ast.ClassDef, ast.FunctionDef,
                              ast.AsyncFunctionDef)):
            corps = getattr(noeud, "body", None) or []
            if (corps and isinstance(corps[0], ast.Expr)
                    and isinstance(corps[0].value, ast.Constant)
                    and isinstance(corps[0].value.value, str)):
                docs.add(id(corps[0].value))
    return [n.value for n in ast.walk(arbre)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs]


def test_no_test_of_this_unit_names_the_attempt_directory():
    """§3 H3 — aucun test H n'écrit sous `data/probe/`.

    LA PROPRIÉTÉ PORTE SUR LES TESTS, donc elle se vérifie sur LEUR SOURCE.
    Faire un appel et regarder si un répertoire a bougé ne prouverait que
    pour cet appel-là, et laisserait entrer le jour où un autre test écrit :
    ici, aucun fichier de l'unité ne nomme le chemin, et un test qui
    écrirait devrait d'abord venir l'écrire. Les artefacts de H sont des
    tests et une campagne ; ceux de T sont un répertoire de tentative
    committé, et les deux ne se mélangent pas.
    """
    # LE CHEMIN EST COMPOSÉ, ET ON NE LIT QUE LE CODE. Un littéral ici ferait
    # tomber le test sur sa propre prose, et le seul moyen de le rendre vert
    # serait de ne plus DIRE ce qu'il interdit. Ce qu'on cherche est une
    # chaîne exécutable — celle qu'un test qui écrirait devrait bien écrire.
    interdit = "/".join(("data", "probe"))
    unite = (Path(__file__), Path(__file__).with_name("exchange_double.py"))
    for fichier in unite:
        for chaine in _executable_strings(fichier):
            assert interdit not in chaine, (fichier.name, chaine)
    racine = Path(__file__).resolve().parents[1] / interdit
    avant = sorted(p.name for p in racine.iterdir()) if racine.exists() else []
    double = ExchangeDouble()
    double.order("ETH", True, 0.01, 1000.0, {}, cloid="0x1")
    apres = sorted(p.name for p in racine.iterdir()) if racine.exists() else []
    assert avant == apres


def test_the_closed_table_of_events_is_what_it_says():
    """La table des événements est fermée, et écrite. Un nom de plus serait
    une propriété d'exchange inventée."""
    assert set(EVENTS) == {"fill", "partial_fill", "cancel_answered_success",
                           "cancel_answered_error", "unknownOid_once",
                           "nothing"}


# ============================================================================
# L'ACCUSÉ PERDU — JETÉ POUR L'EXÉCUTEUR, JAMAIS POUR LE TÉMOIN
# ============================================================================

def test_a_discarded_delivery_hides_the_ack_from_l1_not_from_the_witness(
        tmp_path):
    """§5.2 accusé perdu — l'accusé est perdu POUR L'EXÉCUTEUR, et le transcript sait
    ce que l'exchange a répondu. Un port qui « perdrait » l'accusé en ne
    l'écrivant pas mentirait au témoin ; celui-ci l'écrit, puis écrit
    `discard`, et rend `UNKNOWN`."""
    double, plan, temoin, _p, executeur, _g, journal = _piece(tmp_path)
    borne = R.SCENARIOS.index("repos-accuse-perdu")
    intention = plan[borne]["intentions"][0]
    assert intention["delivery"] == "discarded"

    # L1 GELÉ NE REND PAS UNE INDÉTERMINATION, IL LA LÈVE — après l'avoir
    # journalisée. Le port n'a pas à le savoir : il rend `UNKNOWN`, et le
    # refus porteur est la façon dont L1 exige la réconciliation.
    with pytest.raises(ExecutionRefusal) as leve:
        executeur.open_position(coin=intention["coin"],
                                side=intention["side"], qty=0.01,
                                boundary=borne)
    assert leve.value.outcome == "unknown"
    assert double.orders, "rien n'est parti : l'accusé n'a pas été JETÉ"
    lignes = _lines(temoin)
    place = [l for l in lignes if l["kind"] == "call" and l["verb"] == "place"]
    reponses = [l for l in lignes if l["kind"] == "answer"
                and l["call_seq"] == place[0]["seq"]]
    assert reponses, "le témoin n'a pas la réponse que l'exchange a rendue"
    jetes = [l for l in lignes if l["kind"] == "discard"]
    assert [l["call_seq"] for l in jetes] == [place[0]["seq"]]
    evenements = [json.loads(l)["event"] for l
                  in journal.read_text(encoding="utf-8").splitlines() if l]
    assert "undetermined" in evenements and "ack" not in evenements


def test_a_kept_delivery_gives_the_ack_to_l1(tmp_path):
    """Et le contraste : sans la règle `discarded`, le même chemin rend
    l'accusé. Sinon « l'accusé est jeté » se confondrait avec « le port ne
    sait pas rendre d'accusé »."""
    _d, plan, temoin, _p, executeur, _g, journal = _piece(tmp_path)
    borne = R.SCENARIOS.index("repos-annule")
    intention = plan[borne]["intentions"][0]
    assert intention["delivery"] == "kept"
    resultat = executeur.open_position(coin=intention["coin"],
                                       side=intention["side"], qty=0.01,
                                       boundary=borne)
    assert resultat["outcome"] == "accepted"
    assert [l for l in _lines(temoin) if l["kind"] == "discard"] == []
    evenements = [json.loads(l)["event"] for l
                  in journal.read_text(encoding="utf-8").splitlines() if l]
    assert "ack" in evenements


# ============================================================================
# LA LISTE DE VERBES EST EXACTE — RIEN DE DORMANT, RIEN DE FACTICE
# ============================================================================

def test_the_port_exposes_exactly_its_verbs():
    """Contrat §2 — la surface publique du port EST sa table de verbes.

    Une méthode publique absente de la table serait un chemin que personne
    n'a spécifié ; un verbe déclaré sans méthode serait une capacité
    annoncée qui n'existe pas. Les deux se ferment en exigeant l'ÉGALITÉ,
    et non l'inclusion.
    """
    publiques = {nom for nom, membre in vars(PO.ProbePort).items()
                 if not nom.startswith("_") and callable(membre)}
    assert publiques == set(PO.VERBS), sorted(publiques ^ set(PO.VERBS))


def test_every_verb_reaches_the_exchange_and_leaves_a_line(tmp_path):
    """… ET AUCUN N'EST DORMANT. Un verbe qui ne toucherait jamais
    l'exchange serait une méthode de façade : elle rendrait une forme
    plausible sans que rien ne parte, et la campagne testnet croirait avoir
    mesuré ce que personne n'a appelé. Chacun est donc appelé ici, et on
    exige les deux effets : l'appel EST arrivé, et le témoin l'a écrit.
    """
    double, plan, temoin, port, _e, _g, _j = _piece(
        tmp_path, double=ExchangeDouble(
            modes=("disabled",),
            agent_role={"role": "agent", "data": {"user": COMPTE}}))
    intention = plan[0]["intentions"][0]
    appels = {
        "mark": lambda: port.mark("ETH"),
        "place": lambda: port.place({"cloid": intention["cloid"],
                                     "coin": "ETH", "side": 1, "qty": 0.01,
                                     "reduce_only": False}),
        "order_status": lambda: port.order_status(intention["cloid"]),
        "snapshot": port.snapshot,
        "fills_by_time": lambda: port.fills_by_time(0),
        "cancel": lambda: port.cancel(intention["cloid"], "ETH"),
        "account_mode": lambda: port.account_mode(COMPTE),
        "agent_role": lambda: port.agent_role(COMPTE),
    }
    assert set(appels) == set(PO.VERBS), "un verbe n'est pas exercé ici"

    for nom, appel in appels.items():
        avant = len(_lines(temoin))
        appel()
        assert len(_lines(temoin)) > avant, f"{nom} n'a rien écrit"

    # LES EFFETS, PAS LES LIGNES : ce qui prouve qu'un appel est parti est ce
    # que la doublure a REÇU, jamais ce que le port dit avoir fait.
    assert double.orders and double.cancels
    assert {"metaAndAssetCtxs", "orderStatus", "clearinghouseState",
            "userFillsByTime"} <= set(double.bodies)


# ============================================================================
# LE TÉMOIN BRISÉ — L'ÉTAT AUTORITATIF EST CELUI DE L'ENREGISTREUR
# ============================================================================
#
# Il n'y a pas de second journal, pas de compteur parallèle, pas de drapeau
# que le port tiendrait pour son compte. `Recorder.broken` et
# `Recorder.may_call` SONT la source, et le port les relit. Deux sources du
# même fait divergent le jour où l'une bouge — et ce jour-là on ne sait plus
# laquelle croire, au moment précis où l'on a besoin de savoir.


def _brise(monkeypatch):
    """Rend TOUTE écriture durable impossible, comme un disque plein.

    C'est le vrai chemin : `Recorder` attrape l'`OSError`, se déclare
    `broken` pour le reste de son incarnation, et ses écritures rendent
    `None` sans lever. Simuler cet état en le POSANT à la main testerait un
    drapeau ; le provoquer teste le mécanisme.
    """
    def _plus_de_disque(*_a, **_k):
        raise OSError("disque plein")
    monkeypatch.setattr(T, "write_durably", _plus_de_disque)


def test_a_reduction_still_runs_exactly_once_when_the_witness_is_broken(
        tmp_path, monkeypatch):
    """§6.2 — lecture, annulation et sortie reduce-only passent malgré la
    rupture. EXACTEMENT UNE FOIS : ni bloquées par la panne du témoin, ni
    rejouées pour compenser une trace absente."""
    double, plan, temoin, port, _e, _g, _j = _piece(tmp_path)
    _brise(monkeypatch)

    port.snapshot()
    port.order_status("0x1")
    port.fills_by_time(0)
    port.cancel(plan[0]["intentions"][0]["cloid"], "ETH")

    assert temoin.broken, "l'enregistreur ne s'est pas déclaré brisé"
    assert double.bodies.count("clearinghouseState") == 1
    assert double.bodies.count("orderStatus") == 1
    assert double.bodies.count("userFillsByTime") == 1
    assert len(double.cancels) == 1


def test_an_opening_never_leaves_without_a_durable_call_line(
        tmp_path, monkeypatch):
    """§6.2, l'autre moitié — ce qui AJOUTE du risque ne part pas sans sa
    ligne `call` écrite durablement. Un ordre parti sans trace est un ordre
    dont personne ne peut dire qu'il a été demandé."""
    double, plan, temoin, port, _e, _g, _j = _piece(tmp_path)
    intention = plan[0]["intentions"][0]
    _brise(monkeypatch)

    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": intention["cloid"], "coin": "ETH", "side": 1,
                    "qty": 0.01, "reduce_only": False})

    assert "témoin" in str(leve.value).lower()
    assert double.orders == [], "un ordre est parti sans ligne `call`"
    assert temoin.broken


def test_the_port_asks_the_recorder_its_own_gate_before_an_opening(
        tmp_path):
    """La porte de §6.2 EST `may_call`, et c'est l'enregistreur qui la
    tient. Le port la lui demande au lieu d'en tenir une seconde : une
    porte recopiée s'ouvre le jour où l'originale se ferme."""
    double, plan, temoin, port, _e, _g, _j = _piece(tmp_path)
    demande = []

    def _porte(verb, *, reduce_only=False):
        demande.append((verb, reduce_only))
        return False

    temoin.may_call = _porte
    with pytest.raises(ExecutionRefusal):
        port.place({"cloid": plan[0]["intentions"][0]["cloid"], "coin": "ETH",
                    "side": 1, "qty": 0.01, "reduce_only": False})

    assert ("place", False) in demande
    # ET LA PORTE SE DEMANDE EN PREMIER. Rien n'a touché l'exchange : pas
    # même la lecture du prix. Refuser plus loin ferait dépendre le refus
    # d'un détail de la dérivation plutôt que de la règle qui l'interdit,
    # et une lecture faite pour rien est une lecture qu'on aura à
    # expliquer.
    assert double.bodies == [], "l'exchange a été touché malgré la porte"
    assert double.orders == []


def test_a_price_read_without_a_call_line_serves_a_reduction_but_founds_nothing(
        tmp_path, monkeypatch):
    """Le prix lu SANS ligne `call` reste utilisable tout de suite pour
    réduire le risque — le refuser transformerait une panne de témoin en
    exposition maintenue. Mais il ne FONDE rien : sans ligne, aucun lecteur
    ne peut refaire la dérivation, donc la référence n'est pas probante."""
    double, _pl, _t, port, _e, _g, _j = _piece(tmp_path)
    _brise(monkeypatch)

    lu = port.mark("ETH")

    assert lu["outcome"] == "accepted", "le prix a été refusé au risque"
    assert lu["mark_px"] > 0 and lu["sz_decimals"] >= 0
    assert lu["reference"] == PO.REFERENCE_UNPROVEN
    assert lu["seq"] is None
    assert "metaAndAssetCtxs" in double.bodies


def test_a_reference_without_a_seq_forbids_the_opening(tmp_path):
    """`reference_seq` absent interdit l'ouverture. C'est la seule jointure
    entre le prix envoyé et la lecture qui le fonde ; sans elle, la ligne
    `call place` affirme un prix que rien ne rattache à une lecture."""
    _d, plan, _t, port, _e, _g, _j = _piece(tmp_path)
    vraie = port.mark

    def _sans_jointure(coin):
        lu = dict(vraie(coin))
        lu.update({"seq": None, "reference": PO.REFERENCE_UNPROVEN})
        return lu

    port.mark = _sans_jointure
    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": plan[0]["intentions"][0]["cloid"], "coin": "ETH",
                    "side": 1, "qty": 0.01, "reduce_only": False})
    assert "référence" in str(leve.value).lower()


class TemoinQuiTombeSurLaReponse:
    """Écrit la ligne `call`, échoue sur `answer`, et le DIT."""

    def __init__(self):
        self.broken, self._seq = False, 0

    def may_call(self, _verb, *, reduce_only=False):
        return not self.broken

    def call(self, _verb, _arguments):
        self._seq += 1
        return {"seq": self._seq}

    def answer(self, **_k):
        self.broken = True
        return None

    def discard(self, *_a):
        return None


def test_a_failed_answer_leaves_the_issue_unproven_and_the_witness_broken(
        tmp_path):
    """Une panne sur l'écriture de `answer` ne cache rien et n'invente
    rien : l'appel a eu lieu, sa réponse est rendue, mais RIEN NE LA
    PROUVE — et cet état se constate, au lieu de passer pour un succès."""
    double = ExchangeDouble()
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    temoin = TemoinQuiTombeSurLaReponse()
    port = PO.ProbePort(transport=transport, recorder=temoin, plan=_plan())

    lu = port.mark("ETH")

    assert double.bodies == ["metaAndAssetCtxs"], "l'appel n'a pas eu lieu"
    assert lu["outcome"] == "accepted"
    assert lu["reference"] == PO.REFERENCE_UNPROVEN
    assert lu["seq"] is None
    assert temoin.broken and port.broken


def test_the_broken_state_is_the_recorders_own_never_a_second_one(
        tmp_path, monkeypatch):
    """Le port RELIT l'état de l'enregistreur ; il n'en tient pas un
    deuxième. La preuve : on bascule l'enregistreur, et le port suit —
    sans qu'aucun appel ne soit passé entre-temps."""
    _d, _pl, temoin, port, _e, _g, _j = _piece(tmp_path)
    assert port.broken is False
    temoin.broken = True
    assert port.broken is True
    temoin.broken = False
    assert port.broken is False


# ============================================================================
# LA DOCTRINE D'ENVOI — UNE SEULE, POUR LES DEUX CHEMINS
# ============================================================================
#
# Après l'appel, une exception ne distingue plus « rien n'est parti » de
# « l'ordre est passé et la réponse s'est perdue ». « Inconnu » est le seul
# verdict tenable, et il l'est des DEUX côtés : une clôture reduce-only qui
# remonterait son exception imposerait à la mise à plat une doctrine que
# l'ouverture n'a pas, sur le chemin le plus critique qui soit.


class SignataireQuiTombe(ExchangeDouble):
    """Le réseau lâche APRÈS que l'ordre soit parti — le cas indécidable."""

    def order(self, *a, **k):
        self.orders.append({"cloid": k.get("cloid")})
        raise OSError("connexion coupée après l'envoi")

    def market_open(self, *a, **k):
        self.markets.append({"cloid": k.get("cloid")})
        raise OSError("connexion coupée après l'envoi")


def test_a_network_exception_is_unknown_on_both_paths(tmp_path):
    """Les deux chemins rendent la MÊME forme d'issue. Un appelant qui
    devrait attraper une exception ici et lire une issue là ferait deux
    codes pour un seul fait."""
    issues = {}
    for role, borne in (("resting", R.SCENARIOS.index("repos-annule")),
                        ("reduce_only", R.SCENARIOS.index("remplissage-clos"))):
        double = SignataireQuiTombe()
        _d, plan, _t, port, _e, _g, _j = _piece(tmp_path / role, double=double)
        intentions = {i["role"]: i for i in plan[borne]["intentions"]}
        intention = (intentions["close"] if role == "reduce_only"
                     else intentions["open"])
        issues[role] = port.place(
            {"cloid": intention["cloid"], "coin": "ETH",
             "side": intention["side"], "qty": 0.01,
             "reduce_only": intention["reduce_only"]})

    assert issues["resting"]["outcome"] == "unknown"
    assert issues["reduce_only"]["outcome"] == "unknown", \
        "la clôture reduce-only remonte une exception là où l'ouverture " \
        "rend une issue"
    assert set(issues["resting"]) == set(issues["reduce_only"])


def test_an_unknown_send_never_makes_the_identity_reusable(tmp_path):
    """Et le `cloid` reste MARQUÉ COMME TENTÉ. Le rejouer supposerait que
    rien n'est parti — ce que précisément personne ne sait. La règle tient
    sur les deux chemins."""
    for role, borne in (("resting", R.SCENARIOS.index("repos-annule")),
                        ("reduce_only", R.SCENARIOS.index("remplissage-clos"))):
        double = SignataireQuiTombe()
        _d, plan, _t, port, _e, _g, _j = _piece(tmp_path / role, double=double)
        intentions = {i["role"]: i for i in plan[borne]["intentions"]}
        intention = (intentions["close"] if role == "reduce_only"
                     else intentions["open"])
        ordre = {"cloid": intention["cloid"], "coin": "ETH",
                 "side": intention["side"], "qty": 0.01,
                 "reduce_only": intention["reduce_only"]}
        assert port.place(dict(ordre))["outcome"] == "unknown"

        with pytest.raises(ExecutionRefusal) as leve:
            port.place(dict(ordre))
        assert "au plus" in str(leve.value), role


# ============================================================================
# LA DOUBLURE — L'IDENTITÉ DU CLIENT SURVIT À L'EXÉCUTION
# ============================================================================

def test_the_client_identity_survives_the_move_from_resting_to_filled(
        tmp_path):
    """Sans ça, le chemin nominal de B1 n'est pas représentable.

    L'ordre part sous le `cloid` DU PLAN ; c'est par ce `cloid` que le
    journal le suit, et c'est par lui que `orderStatus` doit le retrouver
    une fois rempli. Si l'exécution efface l'identité du client, la
    question « cet ordre-là est-il rempli ? » n'a plus de réponse — et
    c'est exactement la question que le chemin de remplissage existe pour poser.
    """
    double = ExchangeDouble(script=["fill"])
    _d, plan, _t, port, _e, _g, _j = _piece(tmp_path, double=double)
    intention = plan[R.SCENARIOS.index("remplissage-clos")]["intentions"][0]

    accuse = port.place({"cloid": intention["cloid"], "coin": "ETH",
                         "side": 1, "qty": 0.01, "reduce_only": False})
    assert accuse["outcome"] == "accepted"
    oid = accuse["oid"]
    assert not double.resting, "l'ordre n'a pas été rempli"

    lu = port.order_status(intention["cloid"])

    assert lu["outcome"] == "accepted"
    assert lu["oid"] == oid, "l'`oid` retrouvé n'est pas celui de l'accusé"
    assert lu["status"] == "filled"


def test_a_fill_carries_the_client_identity_of_the_order_it_emptied():
    """La correspondance `cloid` ↔ `oid` est TENUE DANS L'EXÉCUTION
    elle-même, pas seulement dans le carnet : c'est l'exécution qui vide le
    carnet, et si elle n'emporte pas l'identité, celle-ci disparaît avec
    l'ordre."""
    double = ExchangeDouble(script=["fill"])
    double.order("ETH", True, 0.01, 1000.0, {"limit": {"tif": "Alo"}},
                 cloid="0xabc")
    assert double.fills, "aucune exécution"
    assert double.fills[0]["cloid"] == "0xabc"
    assert double.fills[0]["oid"] == 101


def test_a_failure_before_the_send_never_consumes_the_identity(tmp_path):
    """LA SEULE EXCEPTION À « LE `cloid` RESTE TENTÉ », et elle est étroite.

    Une panne de SIGNATAIRE se produit AVANT que quoi que ce soit puisse
    partir : le transport gelé le dit lui-même — « rien n'a été demandé à
    l'exchange, ce n'est pas un refus ». Consommer l'identité là-dessus
    condamnerait l'intention pour une panne qui n'a rien envoyé, et sur la
    clôture reduce-only cela condamnerait la mise à plat elle-même.

    Après l'envoi, l'inverse : l'issue est inconnue et l'identité reste
    tenue. Les deux règles ne se contredisent pas — elles se séparent
    exactement là où la certitude s'arrête.
    """
    from openinterests.research.machine.hl_transport import (
        TransportUnavailable)

    for role, borne in (("resting", R.SCENARIOS.index("repos-annule")),
                        ("reduce_only", R.SCENARIOS.index("remplissage-clos"))):
        double = ExchangeDouble()
        _d, plan, _t, port, _e, _g, _j = _piece(tmp_path / role, double=double)
        intentions = {i["role"]: i for i in plan[borne]["intentions"]}
        intention = (intentions["close"] if role == "reduce_only"
                     else intentions["open"])
        ordre = {"cloid": intention["cloid"], "coin": "ETH",
                 "side": intention["side"], "qty": 0.01,
                 "reduce_only": intention["reduce_only"]}

        def _pas_de_signataire():
            raise TransportUnavailable("rien n'a été demandé à l'exchange")

        port._transport._signing = _pas_de_signataire
        with pytest.raises(TransportUnavailable):
            port.place(dict(ordre))
        assert double.orders == [] and double.markets == [], role

        # LE SIGNATAIRE REVIENT — et l'intention doit encore pouvoir partir.
        port._transport._signing = lambda: double
        issue = port.place(dict(ordre))
        assert issue["outcome"] == "accepted", role
        assert double.orders or double.markets, role


class TemoinQuiTombeJusteAvantLOrdre:
    """Le prix s'écrit ; la ligne de l'ORDRE, non. Et la porte dit oui.

    Ce n'est pas une contorsion : `may_call` sonde la durabilité, puis les
    lignes s'écrivent l'une après l'autre — un disque qui se remplit entre
    la lecture du prix et l'envoi rend exactement cet état. C'est POUR
    CETTE FENÊTRE que la vérification de la ligne existe en plus de la
    porte : la référence est probante, la porte est ouverte, et pourtant
    l'ordre partirait sans qu'aucune ligne ne dise qu'il a été demandé.
    """

    broken = False

    def __init__(self):
        self.seq = 0

    def may_call(self, _verb, *, reduce_only=False):
        return True

    def call(self, verb, _arguments):
        if verb == "place":
            return None               # le disque vient de se remplir
        self.seq += 1
        return {"seq": self.seq}

    def answer(self, *, call_seq, capture, body):
        self.seq += 1
        return {"seq": self.seq}

    def discard(self, *_a):
        return None


def test_an_opening_stops_when_the_line_fails_after_the_gate_said_yes(
        tmp_path):
    """La porte n'est pas la preuve. Elle dit qu'on PEUT écrire ; seule la
    ligne dit qu'on A écrit. Un ordre parti entre les deux serait un ordre
    dont personne ne peut dire qu'il a été demandé."""
    double = ExchangeDouble()
    transport = Wiring(network="testnet", account_address=COMPTE,
                       signer=double, http=double).transport
    plan = _plan()
    temoin = TemoinQuiTombeJusteAvantLOrdre()
    port = PO.ProbePort(transport=transport, recorder=temoin, plan=plan)
    intention = plan[0]["intentions"][0]

    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": intention["cloid"], "coin": "ETH", "side": 1,
                    "qty": 0.01, "reduce_only": False})

    assert "ligne `call`" in str(leve.value)
    assert temoin.seq > 0, "le prix n'a même pas été témoigné : mauvaise " \
                           "fenêtre, le test ne prouverait pas la ligne"
    assert double.orders == [], "un ordre est parti sans ligne `call`"


class TransportQuiLeve:
    """Un transport dont `place` LÈVE. Il ne prétend rien d'Hyperliquid :
    il sert à prouver la doctrine du PORT, indépendamment de ce que le
    transport gelé attrape déjà pour son compte."""

    def __init__(self, double):
        self._double = double
        self.account_address = COMPTE

    def place(self, _order):
        raise OSError("connexion coupée")

    def cancel(self, *a):
        return {"outcome": "accepted"}

    def order_status(self, _c):
        return {"outcome": "accepted"}

    def snapshot(self):
        return {"outcome": "accepted"}

    def _info(self, body):
        return self._double(body)

    def _signing(self):
        return self._double


def test_the_reduce_only_close_answers_unknown_rather_than_raising(tmp_path):
    """LA DOCTRINE DU PORT NE SE DÉLÈGUE PAS.

    Le transport gelé classe déjà en « inconnu » ce qui tombe après
    l'appel, et tant mieux — mais s'en remettre à lui ferait dépendre la
    doctrine de la mise à plat d'un détail interne de L1. Le port tient la
    sienne : ce qui tombe autour de l'envoi reduce-only rend `UNKNOWN`,
    comme sur le chemin `resting`, et n'oblige personne à écrire deux codes
    pour un seul fait.
    """
    double = ExchangeDouble()
    plan = _plan()
    journal = tmp_path / "journal.jsonl"
    Journal(journal).append({"event": "unblock", "candidate": _label()})
    temoin = T.Recorder(directory=tmp_path / "t", code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=COMPTE, run="r",
                        attempt="1")
    port = PO.ProbePort(transport=TransportQuiLeve(double), recorder=temoin,
                        plan=plan)
    intentions = {i["role"]: i for i in
                  plan[R.SCENARIOS.index("remplissage-clos")]["intentions"]}
    fermeture = intentions["close"]

    issue = port.place({"cloid": fermeture["cloid"], "coin": "ETH",
                        "side": fermeture["side"], "qty": 0.01,
                        "reduce_only": True})

    assert issue["outcome"] == "unknown"
    assert "why" in issue
    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": fermeture["cloid"], "coin": "ETH",
                    "side": fermeture["side"], "qty": 0.01,
                    "reduce_only": True})
    assert "au plus" in str(leve.value)


# ============================================================================
# LA FRONTIÈRE DE PUBLICATION, CÔTÉ PORT
# ============================================================================
#
# Le transcript est un fichier JSON par lignes. Tout ce que le port y écrit
# franchit donc la même frontière que le rapport, et pour la même raison :
# un tuple propriétaire, un `Path`, un `set` ou un `NaN` glissé dans les
# arguments d'un `call` ne tombe pas ici — il tombe à la relecture, chez
# quelqu'un qui n'a plus le contexte.

def test_every_line_the_port_writes_crosses_the_json_frontier_unchanged(
        tmp_path):
    """LES SIX VERBES, ET CHAQUE LIGNE RELUE À L'IDENTIQUE.

    `json.dumps` sans `default=`, puis `json.loads`, puis égalité : c'est
    le seul contrôle qui distingue « sérialisable » de « sérialisable en
    perdant quelque chose ». Un tuple qui revient en liste passerait un
    test de sérialisation et casserait une comparaison en aval.
    """
    double, plan, temoin, port, _e, _g, _j = _piece(tmp_path)
    intention = plan[0]["intentions"][0]
    port.mark("ETH")
    port.place({"cloid": intention["cloid"], "coin": "ETH", "side": 1,
                "qty": 0.01, "reduce_only": False})
    port.order_status(intention["cloid"])
    port.snapshot()
    port.fills_by_time(0)
    port.cancel(intention["cloid"], "ETH")

    lignes = _lines(temoin)
    assert len(lignes) >= 12, "les six verbes n'ont pas tous témoigné"
    for ligne in lignes:
        texte = json.dumps(ligne, sort_keys=True, ensure_ascii=False)
        assert json.loads(texte) == ligne, ligne.get("kind")


def test_no_port_answer_carries_a_shape_without_a_json_form(tmp_path):
    """ET LES ISSUES RENDUES À L1 AUSSI. Elles finissent dans le journal
    d'exécution et dans les rapports ; une forme sans JSON y ferait tomber
    la publication au lieu de tomber ici."""
    double, plan, _t, port, _e, _g, _j = _piece(tmp_path)
    intention = plan[0]["intentions"][0]
    issues = [port.mark("ETH"),
              port.place({"cloid": intention["cloid"], "coin": "ETH",
                          "side": 1, "qty": 0.01, "reduce_only": False}),
              port.order_status(intention["cloid"]), port.snapshot(),
              port.fills_by_time(0), port.cancel(intention["cloid"], "ETH")]
    for issue in issues:
        texte = json.dumps(issue, sort_keys=True, ensure_ascii=False)
        assert json.loads(texte) == issue, issue


# ============================================================================
# LA SORTIE QUE L2 MINTE — CE QUE LE PILOTE A RÉVÉLÉ
# ============================================================================

def test_the_exit_l2_mints_is_not_refused_by_the_plan_whitelist(tmp_path):
    """B1 PROUVAIT LA MISE À PLAT SUR UN ORDRE QUI N'AVAIT JAMAIS REMPLI.

    `Safety._exit` dimensionne sa sortie sur la position relue et lui donne
    une identité qui porte l'INSTANT DU BLOCAGE : aucun plan ne peut la
    déclarer d'avance. La liste blanche du port la refusait donc, et « aucune
    position ne survit à un arrêt » — la garantie même que B1 revendiquait —
    était fausse dès qu'une position existait.

    Une sortie reduce-only RÉDUIT le risque, et §6.2 les laisse toutes
    passer. Le port n'a jamais eu à refuser celle-là : il refusait une
    OUVERTURE que personne n'a spécifiée, ce qui est un autre fait.
    """
    double, plan, _t, port, executeur, garde, _j = _piece(tmp_path)
    intention = plan[R.SCENARIOS.index("remplissage-clos")]["intentions"][0]
    double._script = {intention["cloid"]: ["fill"]}
    executeur.open_position(coin="ETH", side=intention["side"], qty=0.005,
                            boundary=R.SCENARIOS.index("remplissage-clos"))
    assert double.position != 0, "la position d'essai n'existe pas"

    verdict = garde.flatten("mise à plat avec une position ouverte")

    assert double.markets, "L2 n'a pas pu sortir : sa sortie a été refusée"
    assert double.position == 0, "une position a survécu à l'arrêt"
    assert verdict["flat"] is True and verdict["state"] == "flat"


def test_an_opening_outside_the_plan_is_still_refused(tmp_path):
    """… ET LA LISTE BLANCHE TIENT TOUJOURS POUR CE QU'ELLE VISAIT. Une
    OUVERTURE hors du plan est un ordre que personne n'a spécifié, et elle
    ne part pas — relâcher la règle pour les sorties ne la relâche pas pour
    les entrées."""
    double, _pl, _t, port, _e, _g, _j = _piece(tmp_path)
    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": "0xdeadbeef", "coin": "ETH", "side": 1,
                    "qty": 0.01, "reduce_only": False})
    # ET LE REFUS NOMME LE PLAN. Sans cela, une ouverture hors plan tomberait
    # plus loin, sur la borne de position d'une SORTIE — un refus juste pour
    # une raison fausse, et l'ouverture redeviendrait permise le jour où une
    # position existe.
    assert "OUVERTURE" in str(leve.value) and "plan" in str(leve.value)
    assert double.orders == [] and double.markets == []


# ============================================================================
# LA RÈGLE DE QUANTITÉ — LE MINIMUM TENU AUX DEUX PRIX
# ============================================================================

@pytest.mark.parametrize("side", (1, -1))
def test_the_quantity_reaches_the_minimum_at_both_prices(side):
    """LE DÉFAUT D'ORIGINE, ET SA SYMÉTRIE.

    La règle dimensionnait au seul prix de MARQUE puis envoyait l'ordre à
    `PASSIVE_FACTOR × ce prix`. Côté achat le facteur vaut 0,5 : l'ordre
    soumis valait CINQ dollars pour un minimum de dix, et il aurait été
    rejeté à l'entrée sans que rien, hors ligne, ne le dise.

    Dimensionner au seul prix LIMITE aurait le défaut inverse. Côté vente
    le facteur vaut 1,5 : la quantité dérivée d'un prix plus haut ouvre une
    POSITION dont le notionnel au prix de marque passe SOUS le minimum, et
    la clôture reduce-only partirait sur cette position sous-dimensionnée.

    Le `min` des deux prix ferme les deux sens. Ce test tombe si l'un ou
    l'autre est rétabli seul — d'où les deux sens en paramètre, et les deux
    assertions plutôt qu'une.
    """
    mark = 2000.0
    derive = PO.size_and_price(mark, 4, side, R.PASSIVE_FACTOR[side],
                               R.MIN_NOTIONAL_USD)

    assert derive is not None
    assert derive["qty"] * derive["limit_px"] >= R.MIN_NOTIONAL_USD - 1e-9, \
        "l'ordre ENVOYÉ est sous le minimum de l'exchange"
    assert derive["qty"] * mark >= R.MIN_NOTIONAL_USD - 1e-9, \
        "la POSITION ouverte serait sous le minimum de l'exchange"


@pytest.mark.parametrize("facteur", (0.5, 1.5))
def test_the_reference_price_is_the_smaller_of_the_two(facteur):
    """ET C'EST BIEN LE `min` QUI DÉCIDE, PAS UN DES DEUX PRIX.

    La quantité rendue est exactement celle que le plus petit des deux
    prix impose. Un test qui ne vérifierait que « ≥ 10 des deux côtés »
    passerait aussi sur une quantité inutilement grosse : ici on exige la
    PLUS PETITE qui satisfasse la contrainte, ce qui borne l'exposition.
    """
    import math
    mark, pas = 2000.0, 10.0 ** -4
    derive = PO.size_and_price(mark, 4, 1, facteur, R.MIN_NOTIONAL_USD)
    reference = min(mark, derive["limit_px"])
    attendue = round(math.ceil(R.MIN_NOTIONAL_USD / reference / pas - 1e-9)
                     * pas, 4)

    assert derive["qty"] == attendue, (derive, reference)
    assert (derive["qty"] - pas) * reference < R.MIN_NOTIONAL_USD, \
        "un pas de moins suffirait : la quantité n'est pas la plus petite"


# ============================================================================
# LA PRIMITIVE `Ioc` DU PORT — DEUX POSTURES DE PRIX, UNE SEULE TABLE
# ============================================================================

def _plan_traversant(tif="Ioc"):
    """Un plan d'une intention traversante, écrit À LA MAIN.

    Il n'est PAS construit par `Probe` : le constructeur de plan refuse
    encore tout `tif` qui ne repose pas, et c'est voulu — tant qu'aucun
    scénario ne déclare d'ordre traversant, le plan reste fermé. Le port,
    lui, reçoit son plan ; c'est ce qu'on exerce ici.
    """
    intention = MappingProxyType({
        "cloid": "0x" + "1c" * 16, "coin": "ETH", "side": 1, "role": "open",
        "quantity_rule": R.QUANTITY_RULE, "price_rule": R.PRICE_RULE_OPEN,
        "reduce_only": False, "delivery": "kept", "tif": tif})
    return (MappingProxyType({"scenario": "traversant", "what": "essai",
                              "intentions": (intention,)}),)


@pytest.mark.parametrize("side", (1, -1))
def test_a_crossing_order_aims_at_the_book_and_a_resting_one_away(side):
    """LES DEUX POSTURES VONT EN SENS CONTRAIRES, PAR SENS D'ORDRE.

    Un achat qui repose se place SOUS le prix de marque, un achat qui
    traverse AU-DESSUS ; pour une vente, l'inverse. Un facteur traversant
    du mauvais côté produirait un `Ioc` incapable d'apparier quoi que ce
    soit — un ordre qui revient annulé à tout coup, donc une mesure qui ne
    mesure rien.
    """
    mark = 2000.0
    repos = PO.size_and_price(mark, 4, side, R.PASSIVE_FACTOR[side],
                              R.MIN_NOTIONAL_USD)["limit_px"]
    traversant = PO.size_and_price(mark, 4, side, R.CROSSING_FACTOR[side],
                                   R.MIN_NOTIONAL_USD)["limit_px"]

    if side > 0:
        assert repos < mark < traversant
    else:
        assert traversant < mark < repos


def test_the_price_factor_is_read_from_the_tif_and_never_guessed(tmp_path):
    """LE PORT LIT LA TABLE, IL NE CHOISIT PAS.

    L'ordre part sous le `tif` du plan ET sous le facteur que ce `tif`
    commande. Ce test tombe si le port revient au facteur passif pour
    tout : le prix limite repasserait SOUS le prix de marque, et l'`Ioc`
    ne pourrait plus rien apparier.
    """
    double = ExchangeDouble()
    plan = _plan_traversant()
    intention = plan[0]["intentions"][0]
    _d, _p, _t, port, _e, _g, _j = _piece(tmp_path, double=double, plan=plan)

    issue = port.place({"cloid": intention["cloid"], "coin": "ETH",
                        "side": 1, "qty": 0.01, "reduce_only": False})

    assert issue["outcome"] == "accepted"
    envoye = double.orders[0]
    assert envoye["kind"]["limit"]["tif"] == "Ioc"
    assert float(envoye["px"]) > float(double.mark_px), \
        "l'ordre traversant a été prixé du côté qui ne traverse pas"
    # ET IL NE REPOSE PAS. Un `Ioc` au carnet serait une forme que
    # l'exchange ne rend jamais, et tout ce qui s'y appuierait serait faux.
    assert not double.resting, "l'`Ioc` a été posé au carnet"
    assert double.position != 0, "l'`Ioc` ne s'est pas exécuté"


def test_an_unmatched_crossing_order_answers_instead_of_resting(tmp_path):
    """PERSONNE EN FACE EST UNE RÉPONSE, PAS UNE PANNE.

    Le carnet vide en face rend une erreur documentée : rien n'est vivant,
    rien n'est ouvert. Le port la relaie telle quelle — il ne la convertit
    ni en accusé, ni en inconnu.
    """
    plan = _plan_traversant()
    cloid = plan[0]["intentions"][0]["cloid"]
    double = ExchangeDouble(unmatched={cloid})
    _d, _p, _t, port, _e, _g, _j = _piece(tmp_path, double=double, plan=plan)

    issue = port.place({"cloid": cloid, "coin": "ETH", "side": 1,
                        "qty": 0.01, "reduce_only": False})

    assert len(double.orders) == 1, "aucun ordre n'est parti : le refus " \
        "vient d'ailleurs et le test ne prouve pas ce qu'il annonce"
    assert issue["outcome"] == "rejected", issue
    assert not double.resting and double.position == 0, \
        "un ordre non apparié a quand même laissé quelque chose derrière"


def test_a_tif_without_a_declared_factor_refuses_by_name(tmp_path):
    """UN `tif` SANS FACTEUR NE PART PAS.

    Retomber sur le facteur passif enverrait un ordre à un prix que
    personne n'a déclaré, et qu'aucun relecteur ne pourrait recalculer
    depuis les lignes. Le refus nomme le `tif`.
    """
    plan = _plan_traversant(tif="Fok")
    cloid = plan[0]["intentions"][0]["cloid"]
    _d, _p, _t, port, _e, _g, _j = _piece(tmp_path, plan=plan)

    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": cloid, "coin": "ETH", "side": 1,
                    "qty": 0.01, "reduce_only": False})

    assert "Fok" in str(leve.value)


def test_the_factor_table_carries_no_second_copy_of_a_factor():
    """UNE SEULE SOURCE PAR POSTURE. `FACTOR_BY_TIF` RENVOIE aux deux
    dictionnaires ; elle n'en recopie aucune valeur. Le test tombe si l'un
    d'eux est dupliqué — deux copies divergent le jour où l'une bouge."""
    assert R.FACTOR_BY_TIF["Alo"] is R.PASSIVE_FACTOR
    assert R.FACTOR_BY_TIF["Gtc"] is R.PASSIVE_FACTOR
    assert R.FACTOR_BY_TIF["Ioc"] is R.CROSSING_FACTOR
    assert set(R.FACTOR_BY_TIF) == set(R.RESTING_TIF) | {"Ioc"}
