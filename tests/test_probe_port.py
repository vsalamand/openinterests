"""LE PORT DE SONDE — il pilote L1 et L2, et il pose un ordre `resting`.

Contrat `docs/machine/L3-PILOT-CONTRACT.md` §2, §5 ; addendum 1 §1, §1bis,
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
    """§5.2 C1d — l'accusé est perdu POUR L'EXÉCUTEUR, et le transcript sait
    ce que l'exchange a répondu. Un port qui « perdrait » l'accusé en ne
    l'écrivant pas mentirait au témoin ; celui-ci l'écrit, puis écrit
    `discard`, et rend `UNKNOWN`."""
    double, plan, temoin, _p, executeur, _g, journal = _piece(tmp_path)
    borne = R.SCENARIOS.index("C1d")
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
    borne = R.SCENARIOS.index("C1b")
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
    double, plan, temoin, port, _e, _g, _j = _piece(tmp_path)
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
