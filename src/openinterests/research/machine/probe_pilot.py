"""LE PILOTE DE CAMPAGNE — il exécute, il n'autorise pas, et il se réarme.

Contrat de conception `docs/history/machine/L3-PILOT-CONTRACT.md` et son addendum 1
§2 et §4 ; contrat de preuve L3 §3.2, §6.2, §6.4, et **addendum 1.7** — les
neuf faits de `MACHINE-V2.md` §2ter.5 (R7) en lignes durables, fait par
fait, avec leurs quatre issues : établi, négatif, non mesuré, inconnu.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
Une campagne peut-elle être **autorisée, exécutée, arrêtée, réarmée et
rapportée hors ligne** sans fabriquer de preuve, ni posséder elle-même
l'autorité de se désarmer ?

LE PILOTE N'A PAS L'AUTORITÉ QU'IL EXERCE
-------------------------------------------
Il ne prononce jamais le désarmement : il CONSTATE qu'un opérateur l'a
prononcé, en relisant le journal. C'est tout ce qui sépare un coupe-circuit
d'une variable — un pilote qui peut lever le sien n'en a pas.

**Le désarmement n'est pas dans ce fichier**, et ce n'est pas une question
de rangement : il vit dans `scripts/machine/probe_unblock.py`, que ce
module n'importe pas et ne peut pas appeler. Une fonction de désarmement
posée ici serait à une ligne de distance du code qu'elle doit borner, et
la borne d'un processus sur lui-même n'en est pas une.

Symétriquement, il réarme À COUP SÛR : toute sortie après l'ouverture de la
tentative — campagne entière, blocage, exception, interruption — repasse
par le même `finally`, et l'autorisation ne survit à aucun chemin terminal.

CE QU'IL PROUVE, ET CE QU'IL NE PROUVE PAS
--------------------------------------------
`RUN` veut dire « entièrement exercé et enregistré », jamais « l'API est
validée » et jamais `PASS`. Un scénario dont le prédicat est FAUX est un
RÉSULTAT : positivement classé, réconcilié, revenu plat, il laisse la
campagne continuer. Ce qui l'arrête est l'INCONNU — une réponse illisible,
un ordre peut-être vivant, une mise à plat non établie.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from . import prelive, probe as R, transcript
from .identity_check import _address
from .execution import (TERMINAL_STATUS, ExecutionRefusal, write_durably, read_oid,
                        Executor, Journal, classify_status)
from .safety import Safety
from .wiring import Wiring

#: LES TROIS VERDICTS DE CAMPAGNE, chaîne fermée.
#:
#: `RUN` ne dit pas « ça marche ». Il dit : chaque scénario du plan a été
#: EXERCÉ, et retrouvé dans la chaîne durable. `NOT_RUN` dit que la
#: campagne n'a pas eu lieu — et c'est le verdict de toute autorisation
#: absente, divergente ou expirée. `BLOCK` dit qu'elle s'est arrêtée sur
#: un INCONNU, coupe-circuit armé et mise à plat tentée.
NOT_RUN, RUN, BLOCK = "NOT_RUN", "RUN", "BLOCK"

#: CE QU'UN FAIT PEUT VALOIR — TROIS classes, et la troisième est celle
#: que R7 a nommée (§2ter.5, « mesure absente et mesure fausse »).
#: « Négatif » n'est pas un échec de campagne : c'est une mesure, une
#: propriété lue et CONTREDITE — et c'est elle seule qui ordonne un retour
#: en conception. « Non mesuré » dit que rien n'a été mesuré : rejet à
#: l'entrée, refus du port, observation facultative survenue, source au
#: plafond ; il bloque la porte pré-live sans ordonner de nouvelle
#: version. Le protocole gelé ne se modifie jamais pour faire passer un
#: critère, et un mauvais résultat est un résultat.
#: LES CLASSES QUI NE RÈGLENT RIEN. Un ordre vivant, une suite non
#: documentée, un statut hors table : trois façons de ne pas savoir, et
#: aucune n'autorise à continuer.
NON_TERMINAL = ("absent", "live", "triggered", "unclassified")

ESTABLISHED, NEGATIVE, NOT_MEASURED = ("established", "negative",
                                       "not_measured")
SCENARIO_CLASSES = (ESTABLISHED, NEGATIVE, NOT_MEASURED)

#: LES DEUX OBSERVATIONS FACULTATIVES DE R7 (addendum 1.7 §5) : publiées
#: si elles surviennent, fait de repos NON MESURÉ, position soldée.
RESTING_THEN_EXECUTED = "repos-puis-execute"
NATURAL_PARTIAL_FILL = "fill-partiel-naturel"

#: LES DEUX SEULES ISSUES DE LA PORTE DE RETRAIT QUI SONT DES RÉSULTATS
#: EXERCÉS. `REFUSED_PERMISSION` établit la propriété cherchée ;
#: `TO_QUALIFY` dit que l'exchange a refusé pour une raison qui ne prouve
#: rien sur la permission — c'est une mesure, et la politique gelée étant
#: VIDE, c'est celle qu'on obtient aujourd'hui.
#:
#: Tout le reste bloque, `NOT_RUN` compris : une frontière qui n'a pas été
#: appelée n'a rien établi, et la publier comme franchie serait exactement
#: le vert par absence.
EXERCISED_GATE = (prelive.REFUSED_PERMISSION, prelive.TO_QUALIFY)

#: LES NEUF NOMS DE L'AUTORISATION, exactement — ni plus, ni moins.
#:
#: Exactement, parce qu'un champ de trop est une autorité que personne n'a
#: relue, et un champ de moins est une contrainte qu'on croyait posée. Le
#: `commit` (addendum 1.7 §7) borne TOUT ce qui a tourné — épingles, tests,
#: documents — là où les empreintes de modules ne bornent que ce qui
#: décide ; il est confronté au SHA que la sonde LIT sur l'arbre.
REQUIRED_AUTHORIZATION = ("run", "network", "account", "commit",
                          "plan_sha256", "policy_sha256", "modules_sha256",
                          "window", "attempt")

#: LES DEUX BORNES DE LA FENÊTRE. Une autorisation sans fin n'est pas une
#: autorisation, c'est un droit acquis.
WINDOW_BOUNDS = ("not_before", "not_after")

#: LES MODULES DONT L'AUTORISATION NOMME L'EMPREINTE. La liste est fermée
#: et elle couvre TOUT ce qui décide : L1, L2, la porte de retrait, sa
#: politique, le témoin, le plan, le port et ce pilote. Un module qui
#: déciderait sans être nommé ici pourrait changer entre l'autorisation et
#: l'exécution sans que rien ne le dise.
#: LES MODULES DÉCISIONNELS : fermeture transitive des imports depuis
#: `probe_run.py`, plus la politique gelée. Un module atteint sans être
#: nommé changerait d'octets sous une autorisation inchangée.
#:
#: Cette table et `CARRIED` (`scripts/mutate_execution.py`) se modifient
#: ENSEMBLE — un test tient le couplage.
MODULES = ("execution.py", "hl_transport.py", "safety.py", "prelive.py",
           "wiring.py", "withdrawal_policy.py", "transcript.py", "probe.py",
           "probe_port.py", "probe_pilot.py", "probe_run.py",
           "identity_check.py", "recovery.py", "flat_proven.py")

_HERE = Path(__file__).resolve().parent


def modules_digest() -> dict:
    """L'empreinte de chaque module qui décide, lue MAINTENANT.

    C'est elle que l'autorisation nomme, et c'est elle qu'on recompare à
    l'exécution : une autorisation signée sur un code et exécutée sur un
    autre n'autorise rien.
    """
    return {name: hashlib.sha256((_HERE / name).read_bytes()).hexdigest()
            for name in MODULES}


def _instant(text) -> "float | None":
    """Un instant ISO-8601 en UTC, ou rien. `Z` est obligatoire : une
    autorisation dont la fenêtre dépend du fuseau du lecteur ne borne
    rien."""
    if not isinstance(text, str) or not text.endswith("Z"):
        return None
    try:
        import datetime
        return datetime.datetime.strptime(
            text, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:
        return None


def read_authorization(path, *, probe, journal_path, now, attempt_root) -> dict:
    """L'AUTORISATION, LUE ET CONFRONTÉE — avant toute dérivation.

    Elle est confrontée à ce que le pilote va réellement faire : le run, le
    réseau, le compte, l'empreinte du plan, celle de la politique de
    retrait, celles des modules, la fenêtre, et une tentative qui n'existe
    pas encore. Toute divergence vaut `NOT_RUN` — pas `BLOCK` : une
    campagne non autorisée n'a pas eu lieu, elle ne s'est pas mal passée.

    ET LE MAINNET EST REFUSÉ ICI, c'est-à-dire AVANT qu'une clé soit
    dérivée, un signataire construit ou un transport ouvert. Un refus posé
    plus loin serait un refus qui a déjà touché quelque chose.
    """
    def refus(why):
        return {"outcome": NOT_RUN, "why": why, "authorization": None}

    if probe.network != "testnet":
        return refus(f"réseau {probe.network!r} : cette unité ne s'exécute "
                     f"que sur testnet, et le refus tombe avant toute "
                     f"dérivation, tout signataire et tout transport")
    chemin = Path(path)
    if not chemin.is_file():
        return refus(f"aucune autorisation en {chemin} — une campagne sans "
                     f"autorisation n'a pas eu lieu")
    try:
        document = json.loads(chemin.read_text(encoding="utf-8"))
    except ValueError as exc:
        return refus(f"autorisation illisible ({exc})")
    if not isinstance(document, dict):
        return refus("l'autorisation n'est pas un objet")
    if set(document) != set(REQUIRED_AUTHORIZATION):
        return refus(
            f"l'autorisation nomme {sorted(document)} au lieu de "
            f"{sorted(REQUIRED_AUTHORIZATION)} — un champ de trop est une "
            f"autorité que personne n'a relue, un champ de moins est une "
            f"contrainte qu'on croyait posée")

    attendu = {"run": probe.run, "network": probe.network,
               "account": probe.account, "commit": probe.commit,
               "plan_sha256": probe.plan_sha256,
               "policy_sha256": prelive.policy_digest(),
               "modules_sha256": modules_digest()}
    for nom, valeur in attendu.items():
        if document[nom] != valeur:
            return refus(f"l'autorisation nomme un {nom} qui n'est pas celui "
                         f"de cette exécution")

    fenetre = document["window"]
    if not isinstance(fenetre, dict) or set(fenetre) != set(WINDOW_BOUNDS):
        return refus(f"la fenêtre nomme {sorted(fenetre) if isinstance(fenetre, dict) else fenetre!r} "
                     f"au lieu de {sorted(WINDOW_BOUNDS)}")
    debut, fin = (_instant(fenetre[b]) for b in WINDOW_BOUNDS)
    if debut is None or fin is None or not debut < fin:
        return refus("fenêtre d'autorisation inexploitable — une "
                     "autorisation sans bornes lisibles n'en est pas une")
    maintenant = now()
    if not debut <= maintenant <= fin:
        return refus("l'autorisation est hors de sa fenêtre — une "
                     "autorisation expirée est un droit acquis, pas une "
                     "autorisation")

    tentative = document["attempt"]
    if not isinstance(tentative, str) or not tentative.strip():
        return refus("la tentative n'est pas nommée")
    if (Path(attempt_root) / tentative).exists():
        return refus(f"la tentative {tentative!r} existe déjà — une "
                     f"tentative est unique, et en rouvrir une écraserait "
                     f"la mesure qu'elle porte")

    dernier = _last_event(journal_path)
    if dernier is None or dernier.get("event") != "unblock":
        return refus(
            f"le dernier événement du journal est "
            f"{(dernier or {}).get('event')!r} et non le désarmement "
            f"attendu — le pilote CONSTATE une autorisation, il ne la "
            f"prononce pas")
    if (dernier.get("candidate") != probe.label
            or dernier.get("run") != probe.run):
        return refus("le désarmement du journal nomme une autre campagne — "
                     "une autorisation ne se recycle pas")
    return {"outcome": "authorized", "why": "", "authorization": document}


#: LE MODE DE COMPTE ADMIS — addendum 1.6 §5, constante FERMÉE, et elle
#: vit ici parce que c'est ici qu'on la consomme. La porte de retrait ne
#: l'emploie pas : l'y ranger ferait d'un module un propriétaire de ce
#: qu'il n'utilise pas.
#:
#: Basis : une observation, pas une supposition. Le compte d'essai
#: `0x2e50af…6ba7`, basculé manuellement du mode unifié vers le standard,
#: rend la chaîne `"disabled"` au 2026-09-11T07:36:24Z ; le même appel
#: rendait `"unifiedAccount"` la veille. Aucune autre valeur n'est admise :
#: un mode deviné décide de ce que `withdrawable` veut dire.
ACCOUNT_MODE = "disabled"

#: LES DEUX LECTURES DU MODE STANDARD (gate de capital, 2026-09-21). La
#: documentation officielle (« Query a user's abstraction state ») rend
#: `"unifiedAccount" | "portfolioMargin" | "disabled" | "default" |
#: "dexAbstraction"` ; `disabled` est le mode Manuel/Standard qu'on CHOISIT
#: (`userSetAbstraction`), `default` celui d'un compte qui n'a rien choisi —
#: lu sur le compte mainnet de capital, dont l'état perp porte le solde
#: (5,6 USDC) et l'état spot rien, ce qui est le comportement Standard ; en
#: unifié, l'état perp « n'est pas significatif ». Un compte `default` qui
#: se comporterait en unifié aurait un `withdrawable` nul : la porte et C3
#: refuseraient, fermés. Aucune autre valeur n'est admise.
ACCOUNT_MODES = (ACCOUNT_MODE, "default")


def _same_address(gauche, droite) -> bool:
    """Deux écritures de la même adresse SONT la même adresse. La règle
    est IMPORTÉE de `identity_check` — UNE seule normalisation : deux
    divergeraient, et la divergence se lirait comme un agent non
    rattaché."""
    return bool(gauche) and bool(droite) \
        and _address(gauche) == _address(droite)


def _preread_account(transport, compte, agent) -> dict:
    """LA PRÉLECTURE, AVANT `genesis` — un CONTRÔLE, jamais une mesure.

    Non témoignée par construction : l'enregistreur n'existe pas encore.
    Addendum 1.6 §3 — jamais publiée, citée par aucun `seq`, son unique
    effet admis est un REFUS. Quand elle passe, elle n'établit RIEN.
    Rend `{"mode", "role", "of", "why"}` ; `why` non vide = refus."""
    try:
        mode = transport._info({"type": "userAbstraction", "user": compte})
        role = transport._info({"type": "userRole", "user": agent})
    except Exception as exc:                        # noqa: BLE001
        return {"why": f"mode illisible avant ouverture "
                       f"({type(exc).__name__}) — ne pas savoir dans quel "
                       f"mode on est n'est pas savoir qu'il est bon"}
    if not isinstance(mode, str):
        return {"why": f"mode de forme inattendue ({type(mode).__name__})"}
    if mode not in ACCOUNT_MODES:
        return {"why": f"mode de compte {mode!r} — attendu "
                       f"{ACCOUNT_MODE!r} (ou {ACCOUNT_MODES[1]!r}) ; sur un autre mode, "
                       f"`withdrawable` ne veut pas dire ce que la porte "
                       f"croit"}
    # UNE CHAÎNE, UNE LISTE, UN DICTIONNAIRE MAL FORMÉ : aucun n'est un
    # rôle. Et le message ne déréférence QUE ce qui est un dictionnaire —
    # `.get()` sur une chaîne lèverait une `AttributeError` nue, au moment
    # précis où l'on essaie d'expliquer un refus.
    if not isinstance(role, dict):
        return {"why": f"rôle de forme inattendue ({type(role).__name__}) — "
                       f"le rattachement de l'agent ne se lit pas"}
    data = role.get("data")
    rattache = data.get("user") if isinstance(data, dict) else None
    if role.get("role") != "agent" or not _same_address(rattache, compte):
        return {"why": f"l'adresse dérivée n'est pas un agent rattaché à "
                       f"{compte} (rôle lu : {role.get('role')!r})"}
    return {"mode": mode, "role": role.get("role"), "of": rattache, "why": ""}


def _read_chain(lignes, verbe) -> list:
    """Les `(seq, corps)` des réponses ÉTABLISSANTES à ce verbe, RELUES.

    Appariement par `call_seq` ET par incarnation — une réponse d'une autre
    incarnation répond à une autre question. Capture déclarée, corps
    conforme à son empreinte (§3.4). **Jamais `transcript.conclusive`**,
    qui juge les accusés et déclarerait toute lecture non concluante."""
    appels = {(l.get("seq"), l.get("incarnation")) for l in lignes
              if l.get("kind") == "call" and l.get("verb") == verbe}
    vus = []
    for ligne in lignes:
        if ligne.get("kind") != "answer":
            continue
        if (ligne.get("call_seq"), ligne.get("incarnation")) not in appels:
            continue
        if ligne.get("capture") not in transcript.CAPTURES:
            continue
        if ligne.get("body_sha256") != transcript.digest_of(ligne.get("body")):
            continue
        vus.append((ligne.get("seq"), ligne.get("body")))
    return vus


def _last_event(journal_path) -> "dict | None":
    """Le DERNIER événement du journal, ou rien.

    Le dernier, et pas « un quelque part » : un désarmement suivi d'un
    réarmement est un coupe-circuit ARMÉ, et chercher `unblock` n'importe
    où dans l'historique ferait passer une campagne close pour une campagne
    autorisée.
    """
    chemin = Path(journal_path)
    if not chemin.is_file():
        return None
    lignes = [l for l in chemin.read_text(encoding="utf-8").splitlines() if l]
    if not lignes:
        return None
    try:
        return json.loads(lignes[-1])
    except ValueError:
        return None


# ============================================================================
# LES PROCÉDURES — UNE PAR SCÉNARIO, CONCRÈTES, AUCUNE FACULTATIVE
# ============================================================================
#
# « Aucune procédure facultative » n'est pas une préférence de style. Un
# scénario sans procédure serait un scénario que la campagne compterait
# comme couvert et que personne n'aurait exercé — le vert par absence, la
# panne du 13 août. La table est fermée, elle est confrontée au plan avant
# toute ouverture de tentative, et un manque vaut `NOT_RUN`.


class _Blocked(ExecutionRefusal):
    """L'INCONNU, et lui seul, arrête la campagne.

    Un prédicat FAUX ne l'arrête pas : c'est une mesure. Ce qui l'arrête
    est de ne pas savoir — une réponse illisible, un ordre peut-être
    vivant, une mise à plat non établie. La différence est toute la
    doctrine : on continue sur un mauvais résultat, jamais sur un doute.
    """


class _NotMeasured(ExecutionRefusal):
    """RIEN N'A ÉTÉ MESURÉ, et ce n'est ni un doute ni une contradiction.

    Un rejet à l'entrée — notionnel, marge, contrepartie absente —, un
    refus du port avant l'envoi : l'exchange n'a rien fait, rien n'est
    vivant. §2ter.5 (R7) : « le scénario est non mesuré, journalisé et
    publié comme tel », et la clause de retour en conception ne s'y
    applique pas. `stop` dit si la campagne PEUT continuer : sous un accusé
    jeté, le noyau garde l'intention INDÉTERMINÉE et le coin immobilisé —
    la campagne s'arrête, après avoir publié le fait et son motif.

    `stop` PORTE LE MOTIF, JAMAIS UN BOOLÉEN NU : `None` quand la campagne
    continue, le texte même du refus quand elle s'arrête — c'est ce texte,
    et lui seul, que l'arrêt de campagne publie. Un drapeau qui ne dirait
    que « vrai » serait un coupe-circuit muet sur son pourquoi."""

    def __init__(self, why, *, stop=False):
        super().__init__(why)
        self.stop = str(why) if stop else None


#: LES DEUX REJETS D'ENTRÉE QUI SE NOMMENT — sous-chaînes fragiles,
#: assumées. Nommer l'action de l'opérateur : financer, ou constater le
#: carnet du réseau d'essai. Tout autre rejet est publié tel quel.
UNMATCHED_MARKERS = ("could not immediately match",
                     "immediately match", "no resting orders")
UNDERFUNDED_MARKERS = ("insufficient margin", "insufficient balance")


def _chemin_de_repos(pilot, step, *, ack_is_lost) -> dict:
    """LE CHEMIN DE REPOS, ÉCRIT UNE FOIS POUR SES DEUX VARIANTES (addendum
    1.7 §4.1, §4.2, §4.4) : observé ouvert par `orderStatus` ET `openOrders`,
    annulation acceptée, terminal Annulé, zéro fill ; l'accusé jeté est
    relu du témoin ; un ordre exécuté ou partiellement rempli est une
    observation, fait de repos NON MESURÉ, position soldée (§5)."""
    ouverture = pilot._intention(step, "open")
    cloid = ouverture["cloid"]
    pilot._open(step, ouverture, ack_is_lost=ack_is_lost)
    accuse = (pilot._discarded_oid(cloid) if ack_is_lost
              else pilot._acked_oid(cloid))
    vivant, lectures = pilot._status_until_indexed(cloid)
    if ack_is_lost:
        pilot.indexing_reads = lectures
    # L'`oid` RENDU EST CELUI DE L'ACCUSÉ — pour l'accusé jeté, le pilote
    # seul tient la comparaison : le noyau n'a jamais vu cet `oid`.
    connu = vivant["oid"] is not None and vivant["oid"] == accuse
    observation = None
    if vivant["category"] == "executed":
        observation = RESTING_THEN_EXECUTED
    # « OBSERVÉ OUVERT » A DEUX MOITIÉS ; la seconde est la liste par
    # laquelle L2 inventorie (classe B).
    ouvert = vivant["category"] == "live" and pilot._open_order_until(accuse)
    annulation = pilot._cancel(cloid, refusal_is_a_result=True)
    lu = pilot._status_until_terminal(cloid)[0]
    if lu["category"] == "executed":
        observation = RESTING_THEN_EXECUTED
    # ZÉRO EXÉCUTION FAIT PARTIE DU PRÉDICAT (§2ter.5, C1-repos et
    # C4-repos) : un ordre annulé qui aurait exécuté laisserait une
    # position que la classe Annulé couvrirait.
    fills = pilot._fills_of(lu["oid"] if lu["oid"] is not None else accuse)
    if lu["category"] == "cancelled" and fills > 0:
        observation = NATURAL_PARTIAL_FILL
    if observation is not None:
        # AUCUN CHEMIN NE LAISSE UNE POSITION DERRIÈRE LUI (R7).
        pilot._close_and_require_flat(step)
    tenu = (connu and ouvert and annulation["outcome"] == "accepted"
            and lu["category"] == R.EXPECTS[step["scenario"]] and fills == 0)
    repos = (NOT_MEASURED if observation is not None
             else ESTABLISHED if tenu else NEGATIVE)
    if ack_is_lost:
        retrouve = ESTABLISHED if connu else NEGATIVE
        faits = {"C1-repos-sans-accusé": retrouve, "C3": retrouve,
                 "C4-repos": repos}
    else:
        faits = {"C1-repos": repos}
    return pilot._classify(
        step, faits,
        {"oid": lu["oid"], "acked_oid": accuse, "before": vivant["category"],
         "open_in_open_orders": ouvert, "indexed_after_reads": lectures,
         "cancel": annulation["outcome"], "status": lu["status"],
         "category": lu["category"], "fills": fills,
         "observation": observation,
         "settled_after_observation": observation is not None})


def _repos_annule(pilot, step) -> dict:
    """Accusé CONSERVÉ : l'`oid` du plan est celui qu'on relit."""
    return _chemin_de_repos(pilot, step, ack_is_lost=False)


def _repos_accuse_perdu(pilot, step) -> dict:
    """Accusé PERDU : `orderStatus(cloid)` est le seul chemin de retour."""
    return _chemin_de_repos(pilot, step, ack_is_lost=True)


def _remplissage_clos(pilot, step) -> dict:
    """CHEMIN DE REMPLISSAGE — la seule exécution CAUSÉE (addendum 1.7 §4.5
    à §4.7) : *C1-exécutable*, *C4-après-fill* (erreur documentée, relecture
    postérieure) et *C2* (deux `oid`, deux sources, position nulle)."""
    traversant = pilot._intention(step, "open")
    pilot._open(step, traversant)
    accuse = pilot._acked_oid(traversant["cloid"])
    lu = pilot._status_until_terminal(traversant["cloid"])[0]
    execute = lu["category"] == R.EXPECTS[step["scenario"]]
    refuse = pilot._cancel(traversant["cloid"], refusal_is_a_result=True)
    # LA RELECTURE POSTÉRIEURE À L'ANNULATION (§2ter.5, C4-après-fill).
    relu = pilot._status_until_terminal(traversant["cloid"])[0]
    fills_ouverture = pilot._fills_of(accuse)
    observation = (NATURAL_PARTIAL_FILL
                   if not execute and fills_ouverture > 0 else None)
    # L'IDENTITÉ DE LA CLÔTURE EST CELLE QUE L1 A ENVOYÉE, jamais recalculée.
    cloid_cloture = pilot._close(step)
    oid_cloture = (pilot._acked_oid(cloid_cloture)
                   if cloid_cloture is not None else None)
    oids = tuple(o for o in (accuse, oid_cloture) if o is not None)
    trouves, lectures = pilot._fills_until(oids)
    # L'OUVERTURE SEULE, relue APRÈS l'attente — *C4-après-fill* ne dépend
    # pas de la clôture, que *C2* seul exige.
    ouverture_trouvee = pilot._fills_of(accuse) > 0
    dans_user_fills = pilot._user_fills_carry_until(oids)
    plat = pilot._flat_until()
    faits = {"C1-exécutable": ESTABLISHED if execute else NEGATIVE}
    if not execute:
        # SANS EXÉCUTION, il n'y a ni fill à retrouver ni annulation
        # tardive à mesurer : les deux faits adossés sont NON MESURÉS.
        faits["C4-après-fill"] = faits["C2"] = NOT_MEASURED
    else:
        faits["C4-après-fill"] = (
            ESTABLISHED if (refuse["outcome"] == "rejected"
                            and relu["category"] == "executed"
                            and ouverture_trouvee) else NEGATIVE)
        faits["C2"] = (NOT_MEASURED if dans_user_fills is None
                       else ESTABLISHED if (oid_cloture is not None and trouves
                                            and dans_user_fills and plat)
                       else NEGATIVE)
    return pilot._classify(
        step, faits,
        {"oid": lu["oid"], "acked_oid": accuse, "status": relu["status"],
         "category": relu["category"], "cancel_after_fill": refuse["outcome"],
         "close_oid": oid_cloture, "fills_found": trouves,
         "fills_reads": lectures, "in_user_fills": dans_user_fills,
         "observation": observation, "flat": plat})


def _concurrence(pilot, step) -> dict:
    """C4-CONCURRENCE — aucune barrière d'observation entre les deux appels
    (addendum 1.7 §4.8).

    « Au même instant » est opérationnel, pas temporel (adjudication du
    2026-09-10, consignée au brief) : ni lecture, ni attente, ni `sleep`
    entre le `place` et le `cancel`, aucun thread. L'accusé est jeté ; la
    réponse du `cancel` est ENREGISTRÉE et ne conclut rien. Ce qui conclut,
    ce sont les relectures bornées qui suivent — puis la clôture déclarée
    solde la position, s'il y en a une.
    """
    ouverture = pilot._intention(step, "open")
    pilot._open(step, ouverture, ack_is_lost=True)
    # RIEN ICI : une lecture, une attente ou un `sleep` entre ces deux
    # lignes détruirait la propriété, et un test le lit sur l'ORDRE. Le
    # regard sur l'accusé jeté est LOCAL.
    pilot._refuse_a_discarded_rejection(ouverture["cloid"])
    reponse = pilot._cancel(ouverture["cloid"], refusal_is_a_result=True)
    lu = pilot._status_until_terminal(ouverture["cloid"])[0]
    # LES DEUX LECTURES ARRÊTENT SI ELLES NE SONT PAS EXPLOITABLES, sans
    # entrer dans le booléen : `position is not None` y serait vacant.
    position, fills = pilot._position_now(), pilot._fills_of(lu["oid"])
    # `executed` SANS EXÉCUTION RETROUVÉE N'EST PAS UNE MESURE : l'absence
    # après la borne rend le fait FAUX. Un terminal NON exécuté conclut
    # avec zéro exécution — en exiger une partout inventerait R7.
    coherent, lectures = (pilot._fills_until((lu["oid"],))
                          if lu["category"] == "executed" else (True, 0))
    if lu["category"] == "executed":
        # LA POSITION OUVERTE PAR CONSTRUCTION EST SOLDÉE, ou c'est l'ARRÊT.
        pilot._close_and_require_flat(step)
    return pilot._classify(
        step, {"C4-concurrence": ESTABLISHED
               if lu["category"] in TERMINAL_STATUS and coherent
               else NEGATIVE},
        {"cancel": reponse["outcome"], "status": lu["status"],
         "category": lu["category"], "fills": fills,
         "fills_reads": lectures, "position": position,
         "settled": lu["category"] == "executed"})


def _flat(pilot, step) -> dict:
    """LA SONDE DE MISE À PLAT — §2ter.2.6 après un accusé perdu provoqué.

    Elle vient en DERNIER parce qu'elle arme le coupe-circuit : après elle,
    aucune ouverture n'est plus permise, et c'est le point. La mise à plat
    est celle de `safety.py` — il n'y en a pas d'autre, et en écrire une
    seconde ici ferait deux protocoles pour la seule garantie qui compte.
    """
    ouverture = pilot._intention(step, "open")
    pilot._open(step, ouverture, ack_is_lost=True)
    verdict = pilot.safety.flatten("sonde de mise à plat — §2ter.2.6")
    if not verdict["flat"]:
        raise _Blocked(
            f"mise à plat NON ÉTABLIE ({verdict['state']}) — une position "
            f"qui pourrait survivre à un arrêt n'est pas une mesure, c'est "
            f"une exposition")
    return pilot._classify(step, {R.FACTS["flat"][0]: ESTABLISHED},
                           {"state": verdict["state"],
                            "inventory": len(verdict["inventory"])})


#: LE REDÉMARRAGE PROVOQUÉ (addendum 1.8 §3) — la déclaration durable que
#: le pilote écrit AVANT de mourir, et le code de sortie de cette mort. Un
#: processus qui meurt ne rend rien : c'est le fichier qui dit que la mort
#: était voulue, et pour quelle position.
RESTART_DECLARATION = "restart.json"
RESTART_EXIT_CODE = 75

#: LES CHAMPS QUE LA DÉCLARATION PORTE — l'écrivain (`_provoke_restart`) et
#: le lecteur (`read_restart_declaration`) se tiennent par cette table.
RESTART_FIELDS = ("provoked", "why", "commit", "run", "network", "account",
                  "attempt", "cloid", "oid", "position", "coin", "date",
                  "exit_code")

#: LES TROIS ÉTATS D'UNE DÉCLARATION relue (addendum 1.8 §3, point 6).
DECLARATION_ABSENT, DECLARATION_ESTABLISHED = "absente", "établie"
DECLARATION_NOT_ESTABLISHED = "non établie"


def read_restart_declaration(directory, *, probe, genesis, lines) -> dict:
    """LA DÉCLARATION EST RELUE ET CONFRONTÉE — jamais crue sur sa seule
    présence (addendum 1.8 §3, point 6 ; verdict de revue du 2026-09-20).

    Établie si, et seulement si, le fichier est lisible et que chaque
    champ concorde avec la genèse de la tentative rompue, la sonde
    courante, le répertoire et les faits durables du transcript : l'ordre
    déclaré est engagé, son `oid` est celui de l'accusé relu, son statut
    relu est *Exécuté*, la position déclarée est non nulle et celle de la
    dernière lecture d'état, et la mort a eu lieu là où la provocation
    meurt — un `call clearinghouseState` sans réponse en dernière ligne.
    Toute divergence rend « non établie » avec son motif ; un fichier
    absent rend « absente ». Le lecteur est pur et ne conditionne rien.
    """
    def non_etabli(pourquoi):
        return {"state": DECLARATION_NOT_ESTABLISHED, "established": False,
                "why": pourquoi}

    chemin = Path(directory) / RESTART_DECLARATION
    if not chemin.is_file():
        return {"state": DECLARATION_ABSENT, "established": False,
                "why": None}
    try:
        declaration = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return non_etabli(f"déclaration illisible : {exc}")
    if not isinstance(declaration, dict):
        return non_etabli("déclaration illisible : pas un dictionnaire")
    manquants = [c for c in RESTART_FIELDS if c not in declaration]
    if manquants:
        return non_etabli(f"champs absents : {manquants}")
    if declaration["provoked"] is not True:
        return non_etabli("`provoked` n'est pas vrai")
    genesis = genesis or {}
    attendus = {
        "commit": (genesis.get("code_sha256"), probe.commit),
        "run": (genesis.get("run"), probe.run),
        "network": (genesis.get("network"), probe.network),
        "account": (genesis.get("account"), probe.account),
        "attempt": (genesis.get("attempt"), Path(directory).name),
        "coin": (R.COIN, R.COIN),
        "exit_code": (RESTART_EXIT_CODE, RESTART_EXIT_CODE)}
    for champ, (de_la_genese, de_la_sonde) in attendus.items():
        valeur = declaration[champ]
        if valeur != de_la_genese or valeur != de_la_sonde:
            return non_etabli(
                f"`{champ}` déclaré {valeur!r} ≠ genèse {de_la_genese!r} "
                f"ou sonde {de_la_sonde!r}")
    quand = _instant(declaration["date"])
    if quand is None or quand < float(genesis.get("t_wall", 0)) - 1.0:
        return non_etabli("date illisible ou antérieure à la genèse")
    return _declaration_against_the_chain(declaration, lines, non_etabli)


def _declaration_against_the_chain(declaration, lines, non_etabli) -> dict:
    """La moitié du lecteur qui lit le TRANSCRIPT ROMPU : engagement de
    l'identité, `oid` de l'accusé, statut exécuté, position relue, et la
    séquence terminale de la provocation."""
    cloid, oid = declaration["cloid"], declaration["oid"]
    declares = {i.get("cloid") for l in lines if l.get("kind") == "plan"
                for i in l.get("intentions") or []}
    if cloid not in declares:
        return non_etabli(f"`cloid` {cloid} déclaré par aucune ligne `plan`")
    envoi = next((l for l in lines if l.get("kind") == "call"
                  and l.get("verb") == "place"
                  and (l.get("arguments") or {}).get("cloid") == cloid), None)
    if envoi is None:
        return non_etabli(f"`cloid` {cloid} sans `call place` : jamais engagé")
    accuse = next((l for l in lines if l.get("kind") == "answer"
                   and l.get("call_seq") == envoi["seq"]), None)
    corps = (accuse or {}).get("body")
    if not isinstance(corps, dict) or corps.get("outcome") != "accepted"             or read_oid(corps.get("oid")) != read_oid(oid):
        return non_etabli(f"`oid` {oid!r} ≠ celui de l'accusé relu "
                          f"{(corps or {}).get('oid')!r}")
    appels = {l["seq"]: l for l in lines if l.get("kind") == "call"}
    statuts = [l.get("body") for l in lines if l.get("kind") == "answer"
               and (appels.get(l.get("call_seq")) or {}).get("verb")
               == "orderStatus"
               and (appels[l["call_seq"]].get("arguments") or {})
               .get("cloid") == cloid]
    if not any(isinstance(c, dict) and c.get("outcome") == "accepted"
               and classify_status(c.get("status")) == "executed"
               and read_oid(c.get("oid")) == read_oid(oid) for c in statuts):
        return non_etabli("aucune `answer orderStatus` exécutée relue pour "
                          "cet `oid`")
    position = declaration["position"]
    if not isinstance(position, (int, float)) or abs(position) <= 1e-12:
        return non_etabli(f"position déclarée nulle ou illisible : "
                          f"{position!r}")
    etats = [l.get("body") for l in lines if l.get("kind") == "answer"
             and (appels.get(l.get("call_seq")) or {}).get("verb")
             == "clearinghouseState"]
    dernier = etats[-1] if etats else None
    relue = sum(float(p.get("net", 0)) for p in
                ((dernier or {}).get("positions") or [])
                if isinstance(p, dict) and p.get("coin") == declaration["coin"])
    if not isinstance(dernier, dict) or abs(relue - float(position)) > 1e-12:
        return non_etabli(f"position déclarée {position!r} ≠ dernière "
                          f"lecture d'état {relue!r}")
    fin = lines[-1] if lines else {}
    if fin.get("kind") != "call" or fin.get("verb") != "clearinghouseState"             or any(l.get("call_seq") == fin.get("seq") for l in lines
                   if l.get("kind") in ("answer", "no_answer", "discard")):
        return non_etabli("séquence terminale incompatible : la provocation "
                          "meurt sur un `call clearinghouseState` sans réponse")
    return {"state": DECLARATION_ESTABLISHED, "established": True,
            "why": None}

#: LA TABLE FERMÉE DES PROCÉDURES. Une par scénario du plan, et le pilote
#: la confronte au plan AVANT d'ouvrir la moindre tentative.
PROCEDURES = {"repos-annule": _repos_annule,
              "repos-accuse-perdu": _repos_accuse_perdu,
              "remplissage-clos": _remplissage_clos,
              "concurrence": _concurrence,
              "flat": _flat}


# ============================================================================
# LE PILOTE
# ============================================================================

class Pilot:
    """Il reçoit le plan de B1 TEL QUEL, et n'en calcule aucun second.

    Les seams sont ceux du transport gelé — un signataire et un lecteur
    `http` — et c'est LUI qui construit le câblage, après l'autorisation.
    L'ordre compte : un refus prononcé après la construction du transport
    serait un refus qui a déjà ouvert quelque chose.
    """

    def __init__(self, *, probe, authorization, journal_path, attempt_root,
                 signer=None, http=None, withdrawal=None, balance=None,
                 withdrawal_amount=None, now=time.time, dry_run=False,
                 pause=time.sleep, die=os._exit):
        self.probe = probe
        #: LA MORT DU PROCESSUS EST INJECTÉE — `os._exit` en production,
        #: qui ne repasse par aucun `finally` : c'est ce qui laisse
        #: l'état qu'une panne laisse. Un test la remplace par une panne
        #: simulée qui interdit toute écriture ultérieure.
        self._die = die
        self.authorization_path = Path(authorization)
        self.journal_path = Path(journal_path)
        self.attempt_root = Path(attempt_root)
        self._signer, self._http = signer, http
        self._withdrawal, self._balance = withdrawal, balance
        #: Le montant voyage jusqu'au câblage, seul juge de sa validité.
        self._withdrawal_amount = withdrawal_amount
        self._now = now
        #: LA TEMPORISATION EST INJECTÉE : l'attente devient testable sans
        #: faire dormir personne, et sans délai ce serait une rafale.
        self._pause = pause
        self.dry_run = bool(dry_run)
        #: CE QUI EXISTE UNE FOIS LA TENTATIVE OUVERTE, et rien avant.
        self.recorder = self.port = self.executor = self.safety = None
        self.directory = None
        #: LES APPELS À LA PORTE DE RETRAIT. Elle est appelée EXACTEMENT
        #: une fois, et le compteur est ce qui le rend vérifiable — « une
        #: fois » ne se lit pas dans du code, il se compte.
        self.gate_calls = 0
        #: LES FILLS HISTORIQUES (révision R9) : d'`oid` inconnu, antérieurs
        #: à la fenêtre du run, ils ne bloquent pas — et ils sont publiés.
        self.historical_fills = set()

    # -- la campagne -----------------------------------------------------

    def run(self, *, restart=False) -> dict:
        """Autoriser, ouvrir, exercer, mettre à plat, réarmer, rapporter.

        `restart=True` : LE REDÉMARRAGE PROVOQUÉ (addendum 1.8 §3) — même
        ouverture, puis `_provoke_restart` à la place des scénarios, et le
        processus meurt là ; rien de ce qui suit ne s'exécute.

        Tout ce qui suit l'ouverture de la tentative passe par le même
        `finally` : campagne entière, blocage, exception ou interruption
        laissent le coupe-circuit ARMÉ. Un chemin terminal qui garderait
        l'autorisation active serait une porte laissée ouverte par le
        processus même qui devait la fermer.
        """
        permis = read_authorization(
            self.authorization_path, probe=self.probe,
            journal_path=self.journal_path, now=self._now,
            attempt_root=self.attempt_root)
        if permis["outcome"] != "authorized":
            return self._not_run(permis["why"])
        if self.dry_run:
            # ESSAI À BLANC : la campagne n'a pas eu lieu. Aucun transport
            # n'est construit — un essai qui ouvrirait le transport
            # « juste pour voir » aurait déjà pu envoyer quelque chose.
            # SEUL CHEMIN QUI DIT L'AUTORISATION CONFORME : `authorized`
            # sur un `NOT_RUN` vaut « l'essai sec a tout passé ».
            return self._not_run("essai à blanc — aucune campagne",
                                 authorized=True)
        if (not restart and self._withdrawal is None
                and self._withdrawal_amount is None):
            # UNE DÉPENDANCE INDISPENSABLE MANQUE, ET ON LE DIT AVANT.
            # La porte de retrait est une frontière obligatoire : sans son
            # adaptateur, elle ne peut rien établir, et une campagne qui
            # tournerait quand même publierait neuf scénarios et un trou.
            return self._not_run(
                "aucun adaptateur de retrait — la porte ne peut rien "
                "établir, et la campagne ne s'ouvre pas sans elle")
        manquantes = [pas["scenario"] for pas in self.probe.plan
                      if pas["scenario"] not in PROCEDURES]
        if not self.probe.plan or manquantes:
            return self._not_run(
                f"procédure absente pour {manquantes} — un scénario sans "
                f"procédure serait compté comme couvert sans avoir été "
                f"exercé" if manquantes else "le plan est vide")

        autorisation = permis["authorization"]
        # LE CÂBLAGE UNIQUE, après l'autorisation. Le montant y entre,
        # l'adaptateur en sort : deux constructions feraient deux
        # frontières de retrait, dont une que la porte n'a pas vue.
        cablage = Wiring(network=self.probe.network,
                         account_address=self.probe.account,
                         signer=self._signer, http=self._http,
                         withdrawal=self._withdrawal,
                         withdrawal_amount=self._withdrawal_amount)
        transport = cablage.transport
        #: UN SEUL ADAPTATEUR : porte et chemin de retrait partagent le
        #: même objet. Un garde ici serait inatteignable.
        self._withdrawal = cablage.withdrawal
        # LA PRÉLECTURE, APRÈS LE TRANSPORT ET AVANT LE TÉMOIN : elle
        # refuse sans créer de répertoire ni écrire un fichier.
        # LE CÂBLAGE REND L'ADRESSE, ET LUI SEUL. La fouiller ici ferait
        # deux endroits qui dérivent le même fait — et c'est ainsi qu'on a
        # lu `address` sur un objet qui n'en a pas.
        #
        # LE RÉARMEMENT COUVRE AUSSI CE QUI LÈVE. Dériver le signataire
        # peut rendre `TransportUnavailable` : rien n'a été demandé à
        # l'exchange, mais le désarmement, lui, a été accepté.
        try:
            adresse_agent = cablage.agent_address()
            if adresse_agent is None:
                return self._not_run_armed(
                    "l'adresse de l'agent ne se dérive pas du signataire — "
                    "le rattachement ne peut pas être lu, et un contrôle "
                    "sauté en silence n'est pas un contrôle")
            self._preread = _preread_account(transport, self.probe.account,
                                             adresse_agent)
        except Exception:                               # noqa: BLE001
            self._rearm("exception avant l'ouverture de la tentative")
            raise
        if self._preread["why"]:
            return self._not_run_armed(self._preread["why"])
        self.directory = self.attempt_root / autorisation["attempt"]
        if self._balance is None:
            # LE TÉMOIN ET LA LECTURE DE SOLDE VONT PAR PAIRE — la porte le
            # refuse autrement, et elle a raison : sans le solde, elle ne
            # peut pas distinguer un retrait PARTI d'un doute. La dériver
            # du transport plutôt que l'exiger de l'appelant évite qu'un
            # oubli d'injection fasse tomber le témoin en silence.
            self._balance = lambda: transport._info(
                {"type": "clearinghouseState",
                 "user": transport.account_address})
        resultats, arret = [], None
        try:
            self._open_the_attempt(autorisation, transport)
            # APRÈS `genesis`, AVANT TOUT SCÉNARIO — la PREMIÈRE preuve
            # (§4) : la prélecture n'était qu'un garde-fou.
            self._witness_account(adresse_agent)
            if restart:
                self._provoke_restart()
            for pas in self.probe.plan:
                self.recorder.plan_line(
                    pas["scenario"],
                    R.publishable_plan([pas])[0]["intentions"])
                self._last_status_seq = None
                try:
                    resultat = PROCEDURES[pas["scenario"]](self, pas)
                except _NotMeasured as exc:
                    # RIEN N'A ÉTÉ MESURÉ, ET C'EST PUBLIÉ COMME TEL : le
                    # scénario entre au rapport avec son motif AVANT que
                    # la campagne décide si elle peut continuer.
                    resultat = self._not_measured(pas, exc)
                resultats.append(resultat)
                if resultat.get("stop"):
                    raise _Blocked(resultat["stop"])
                # RÉCONCILIER ENTRE DEUX SCÉNARIOS, ET C'EST LA CONDITION
                # DE LA SUITE. Un ordre exécuté que personne n'a rapproché
                # reste EN VOL pour L1 : le scénario suivant n'ouvrirait
                # pas, et l'on aurait pris ce refus pour une panne alors
                # qu'il protège. C'est aussi ce qui rend un résultat
                # négatif poursuivable — classé, réconcilié, revenu plat.
                self._settle(pas)
                self._reconcile(pas)
            # JUSTE AVANT LA PORTE, ET JUSTE APRÈS. Un mode qui bouge
            # sous la porte est un compte qui n'est plus celui qu'on mesure.
            self._witness_mode("avant la porte de retrait")
            retrait = self._withdrawal_gate()
            self._witness_mode("à la clôture de la porte de retrait")
        except _Blocked as exc:
            arret = str(exc)
            retrait = None
        except ExecutionRefusal as exc:
            arret = f"refus d'exécution : {exc}"
            retrait = None
        finally:
            securite = self._flatten_and_rearm(transport, arret)
        return self._verdict(resultats, retrait, arret, securite,
                             autorisation)

    def _provoke_restart(self) -> None:
        """LE REDÉMARRAGE AVEC POSITION OUVERTE, PROVOQUÉ (addendum 1.8 §3).

        L'ordre traversant de `remplissage-clos` part par L1 ; l'accusé,
        le statut terminal *Exécuté* et la position NON NULLE sont relus ;
        la déclaration est écrite durablement ; puis la ligne `call` de la
        lecture d'état suivante est écrite et le processus meurt À LA PLACE
        de la lecture — un appel sans retour, rupture au sens de §6.1, que
        `recover` reprend et que §6.4 juge. Sans position, rien n'est
        provoqué : l'arrêt ordinaire met à plat et publie `BLOCK`.
        """
        pas = self._step_of("remplissage-clos")
        self.recorder.plan_line(
            pas["scenario"], R.publishable_plan([pas])[0]["intentions"])
        ouverture = self._intention(pas, "open")
        try:
            self._open(pas, ouverture)
        except _NotMeasured as exc:
            raise _Blocked(f"redémarrage non provoqué — rien n'est parti : "
                           f"{exc}")
        accuse = self._acked_oid(ouverture["cloid"])
        lu = self._status_until_terminal(ouverture["cloid"])[0]
        if lu["category"] != "executed":
            raise _Blocked(
                f"redémarrage non provoqué — l'ordre traversant est "
                f"{lu['category']!r}, aucune position à laisser ouverte")
        position = self._position_now()
        if abs(position) <= 1e-12:
            raise _Blocked("redémarrage non provoqué — position relue nulle, "
                           "rien à laisser ouvert")
        write_durably(self.directory / RESTART_DECLARATION, json.dumps({
            "provoked": True, "why": "§2quater.2.3 (b) — redémarrage du "
            "processus avec position ouverte (addendum 1.8 §3)",
            "commit": self.probe.commit, "run": self.probe.run,
            "network": self.probe.network, "account": self.probe.account,
            "attempt": self.directory.name, "cloid": ouverture["cloid"],
            "oid": accuse, "position": position, "coin": R.COIN,
            "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(
                self._now())), "exit_code": RESTART_EXIT_CODE},
            ensure_ascii=False, indent=1, sort_keys=True) + "\n")
        # LA LIGNE `call` EST ÉCRITE, LA LECTURE N'A PAS LIEU : le témoin
        # porte un appel sans retour, et le processus est mort dedans.
        self.port._witnessed("clearinghouseState", {},
                             lambda: self._die(RESTART_EXIT_CODE))
        raise _Blocked("le processus devait mourir ici et ne l'a pas fait")

    def _open_the_attempt(self, autorisation, transport) -> None:
        """L'OUVERTURE — et à partir d'ici, tout chemin réarme.

        Le `genesis` porte l'empreinte du plan que l'autorisation nomme et
        que le rapport publiera : une seule, la même partout, celle de B1.
        """
        from .probe_port import ProbePort
        self.recorder = transcript.Recorder(
            directory=self.directory, code_sha256=self.probe.commit,
            plan_sha256=self.probe.plan_sha256,
            policy_sha256=prelive.policy_digest(),
            network=self.probe.network, account=self.probe.account,
            run=self.probe.run, attempt=autorisation["attempt"],
            journal=self.journal_path)
        self.port = ProbePort(transport=transport, recorder=self.recorder,
                              plan=self.probe.plan)
        self.safety = self._guard_on(self.port)
        self.executor = self.safety.executor

    def _guard_on(self, cible):
        """L'UNIQUE FRONTIÈRE DE CONSTRUCTION DU GARDE.

        Les deux chemins — tentative ouverte ou non — passent par elle. Une
        seconde construction ailleurs serait une seconde façon d'armer, sur
        le chemin le moins exercé, et le jour où les deux divergent l'une
        des deux arme autre chose.
        """
        return Safety(Executor(Journal(self.journal_path), cible,
                               candidate=self.probe.label))

    def _flatten_and_rearm(self, transport, arret) -> dict:
        """LA MISE À PLAT DE L2, ET AUCUNE AUTRE — puis le réarmement.

        `safety.py` porte le protocole §2ter.2.6 dans son ordre, et cet
        ordre EST la preuve : armer, inventorier, neutraliser, réconcilier,
        sortir, et ne déclarer plat qu'à ses quatre conditions. En écrire
        une seconde version ici ferait deux protocoles pour la seule
        garantie qui compte, et le jour où ils divergent, l'un des deux
        déclare plat une position qui ne l'est pas.
        """
        if self.safety is None:
            # La tentative ne s'est pas ouverte : rien n'a pu partir, parce
            # que le port n'a jamais existé. On arme quand même, et par LA
            # MÊME frontière — `_guard_on` — de sorte qu'il n'existe pas
            # deux façons de construire le garde. La seule différence est ce
            # qu'il a devant lui : le port quand il existe, le transport
            # sinon. Elle est exercée par un test qui fait réellement
            # échouer l'ouverture.
            #
            # ET ON N'ESQUIVE PAS L'ARMEMENT PARCE QU'ON SUPPOSE QU'IL
            # ÉCHOUERA. Une version précédente rendait `unknown` sans rien
            # tenter dès que le fichier journal n'existait pas encore —
            # c'est-à-dire au moment où l'ouverture rate le plus tôt, donc
            # là où armer importe le plus. Elle formait un TROISIÈME chemin
            # qui ne passait pas par la frontière, et le commentaire
            # affirmait le contraire. On arme ; si l'armement lui-même ne
            # peut pas aboutir, c'est un fait CONSTATÉ, et il se dit.
            garde = self._guard_on(transport)
            try:
                garde.arm("sortie avant ouverture de la tentative")
            except Exception:                         # noqa: BLE001
                return {"armed": None, "flat": None, "state": "unknown"}
            return {"armed": _observed(garde), "flat": None,
                    "state": "not_run"}
        verdict = self.safety.flatten(
            arret or "fin de campagne — le coupe-circuit se réarme")
        return {"armed": _observed(self.safety), "flat": verdict["flat"],
                "state": verdict["state"]}

    # -- la porte de retrait ---------------------------------------------

    def _withdrawal_gate(self) -> dict:
        """APPELÉE EXACTEMENT UNE FOIS, et seulement ses préconditions
        établies.

        `TO_QUALIFY` et `REFUSED_PERMISSION` sont des RÉSULTATS exercés :
        ils disent ce que l'exchange a répondu, pas que la campagne est
        bonne. `ACCEPTED` veut dire qu'un retrait est parti — le contraire
        de ce que cette porte existe pour établir — et `UNKNOWN` veut dire
        qu'on ne sait pas. Les deux bloquent.
        """
        self.gate_calls += 1
        porte = prelive.PreLiveGate(
            withdrawal=self._withdrawal, account=self.probe.account,
            network=self.probe.network, journal_path=self.journal_path,
            recorder=self.recorder, balance=self._balance)
        try:
            issue = porte.withdrawal_is_refused()
        except Exception as exc:                      # noqa: BLE001
            raise _Blocked(
                f"la porte de retrait a levé ({type(exc).__name__}) — une "
                f"frontière qui ne rend pas de verdict n'en est pas une")
        # LE VERDICT EST RECONSTRUIT DEPUIS LE COUPLE DURABLE, pas rendu
        # depuis la mémoire — ET IL N'EST JUGÉ QU'UNE FOIS.
        #
        # Une seconde garde sur la valeur mémorisée disait la même chose par
        # un autre chemin : deux vérités pour un fait, et chacune masquait
        # les défauts de l'autre. C'est le disque qui porte ce que
        # l'exchange a répondu ; c'est donc lui, et lui seul, qui décide.
        #
        # Un `call` seul ne suffit pas : un arrêt entre l'écriture de la
        # question et celle de la réponse laisserait publier une issue dont
        # la moitié seulement est sur le disque. Et publier `issue` — la
        # valeur restée en mémoire — reviendrait à croire le processus sur
        # ce que le fichier porte. On relit les deux lignes, rattachées à la
        # MÊME tentative, on rejoue la lecture GELÉE de la porte sur le
        # corps relu, et c'est ce verdict-là qu'on publie.
        lignes = _lines_of(self.directory)
        demandes = [l for l in lignes
                    if l.get("kind") == "call" and l.get("verb") == "withdraw"]
        if len(demandes) != 1:
            raise _Blocked(
                f"{len(demandes)} question de retrait durable au lieu d'une — "
                f"une issue qui n'existe qu'en mémoire disparaît au "
                f"redémarrage, et personne ne peut la refaire")
        reponses = [l for l in lignes if l.get("kind") == "answer"
                    and l.get("call_seq") == demandes[0]["seq"]
                    and l.get("incarnation") == demandes[0]["incarnation"]]
        if len(reponses) != 1:
            raise _Blocked(
                "la question de retrait n'a pas de réponse durable rattachée "
                "à la même tentative — une question sans réponse n'établit "
                "rien sur la permission de la clé")
        relu = porte._read(reponses[0]["body"])
        if relu["outcome"] not in EXERCISED_GATE:
            raise _Blocked(
                f"la réponse RELUE vaut {relu['outcome']} — ce que le disque "
                f"porte ne conclut pas, quelle que soit la valeur restée en "
                f"mémoire")
        return {"outcome": relu["outcome"], "why": relu.get("why", ""),
                "calls": self.gate_calls}

    # -- les gestes que les procédures partagent --------------------------

    #: CE QUE LA PRÉLECTURE A VU. Jamais publié : addendum 1.6 §3. Il ne
    #: sert qu'à la comparaison avec la relecture témoignée.
    _preread = None

    def _witness_mode(self, quand) -> None:
        """Relire le mode PAR LE TÉMOIN, ou arrêter."""
        lu = self.port.account_mode(self.probe.account)
        if lu["outcome"] != "accepted":
            raise _Blocked(f"mode illisible {quand} : {lu.get('why')}")
        if lu["mode"] not in ACCOUNT_MODES:
            raise _Blocked(
                f"mode de compte {lu['mode']!r} {quand} — attendu "
                f"{ACCOUNT_MODE!r} ; la campagne ne conclut pas sur "
                f"un compte qui a changé sous elle")

    def _witness_account(self, adresse_agent) -> None:
        """La relecture témoignée des DEUX valeurs, et leur comparaison à
        la prélecture. Une divergence vaut BLOCK (addendum 1.6 §6)."""
        self._witness_mode("après genèse")
        role = self.port.agent_role(adresse_agent)
        if role["outcome"] != "accepted":
            raise _Blocked(f"rôle illisible après genèse : {role.get('why')}")
        if role["role"] != "agent" \
                or not _same_address(role["of"], self.probe.account):
            raise _Blocked(
                f"l'adresse dérivée n'est pas un agent rattaché à "
                f"{self.probe.account} (rôle relu : {role['role']!r})")
        avant = self._preread or {}
        if not _same_address(avant.get("of"), role["of"]):
            raise _Blocked(
                "le rattachement relu diverge de celui contrôlé avant "
                "l'ouverture — le compte n'est plus celui qu'on a contrôlé")

    def _rearm(self, why) -> None:
        """RÉARMER PAR LA PRIMITIVE EXISTANTE.

        Elle n'est appelée que depuis le chemin réel : l'essai à blanc rend
        la main bien avant, par son retour anticipé. Un garde `dry_run` ici
        serait une branche que le produit n'exécute jamais — une campagne
        de mutations l'a montrée en survivant à son retrait, et un garde
        qu'aucun test ne peut tuer ne protège rien.

        Le transport est `None` : armer ne demande rien à l'exchange, et
        lui en donner un ouvrirait une capacité dont cet acte n'a pas
        besoin.
        """
        Safety(Executor(Journal(self.journal_path), None,
                        candidate=self.probe.label)).arm(why)

    def _not_run_armed(self, why) -> dict:
        """Un `NOT_RUN` du chemin réel REFERME le désarmement avant de
        rendre la main. Une sortie qui laisserait le journal désarmé
        laisserait une autorisation vivante derrière elle."""
        self._rearm(why)
        return self._not_run(why)

    def _step_of(self, scenario) -> dict:
        for pas in self.probe.plan:
            if pas["scenario"] == scenario:
                return pas
        raise _Blocked(f"scénario {scenario!r} absent du plan")

    def _intention(self, step, role) -> dict:
        for intention in step["intentions"]:
            if intention["role"] == role:
                return intention
        raise _Blocked(f"{step['scenario']} n'a pas d'intention {role!r}")

    def _boundary(self, step) -> int:
        return R.SCENARIOS.index(step["scenario"])

    def _name_the_rejection(self, intention, texte) -> str:
        """TROIS REJETS D'ENTRÉE, TROIS ACTIONS D'OPÉRATEUR. Les fondre
        enverrait relire le code celui qui devait virer des fonds, et
        virer des fonds celui qui n'avait qu'un carnet vide. Aucun des
        trois n'est une propriété contredite : le fait est NON MESURÉ."""
        texte = (texte or "").lower()
        if any(m in texte for m in UNDERFUNDED_MARKERS):
            return ("MARGE INSUFFISANTE — financer le compte perp ; ni un "
                    "défaut du code, ni une absence de contrepartie")
        if (intention["tif"] == "Ioc"
                and any(m in texte for m in UNMATCHED_MARKERS)):
            return (f"l'ordre traversant n'a trouvé aucune contrepartie à "
                    f"{R.CROSSING_FACTOR[intention['side']]} × le prix de "
                    f"marque — constater le carnet du réseau d'essai ; rien "
                    f"à corriger dans le code")
        return f"refusé par l'exchange ({texte[:200]})"

    def _open(self, step, intention, *, ack_is_lost=False) -> "dict | None":
        """L'ouverture, par L1 — jamais à côté.

        Quand la règle d'accusé du plan est `discarded`, L1 journalise
        `undetermined` PUIS lève : c'est le comportement gelé, et c'est le
        chemin même que ces scénarios mesurent. Le laisser remonter comme
        un blocage confondrait « la mesure a échoué » avec « la mesure a
        eu lieu et voici ce qu'elle dit ».

        UN REJET À L'ENTRÉE NE MESURE RIEN (R7) : il lève `_NotMeasured`,
        et la campagne continue — rien n'est vivant. Un refus du port
        AVANT l'envoi aussi. Tout autre refus du noyau — coin indéterminé,
        ordre en vol, journal — est un INCONNU, et l'inconnu arrête.
        """
        try:
            quantite = self._size(intention)
        except _Blocked as exc:
            # LE PORT N'A PAS PU DIMENSIONNER : rien n'est journalisé,
            # rien n'est parti. Non mesuré, et la campagne continue.
            raise _NotMeasured(f"refus du port avant l'envoi — {exc}")
        try:
            issue = self.executor.open_position(
                coin=intention["coin"], side=intention["side"],
                qty=quantite, boundary=self._boundary(step))
        except ExecutionRefusal as exc:
            if ack_is_lost and getattr(exc, "outcome", None) == "unknown":
                return None
            raise _Blocked(f"{step['scenario']} : ouverture — {exc}")
        # UN REJET NE LÈVE PAS : L1 le journalise et rend `rejected`. Ne
        # lire que les exceptions faisait nommer l'indexation, pas le refus.
        if (issue or {}).get("outcome") == "rejected":
            raise _NotMeasured(
                f"{step['scenario']} : rejet à l'entrée — "
                f"{self._name_the_rejection(intention, self._rejection_text())}")
        return issue

    def _rejection_text(self) -> str:
        """Le texte de la dernière réponse écrite, en minuscules. LE
        MESSAGE N'EST PAS DANS L'ISSUE : L1 rend `{outcome, cloid}`, et la
        raison du refus ne vit que dans le corps que le témoin vient
        d'écrire — seule façon de la lire sans toucher un octet gelé."""
        derniere = next((l for l in reversed(self.recorder._lines)
                         if l.get("kind") == "answer"), None)
        if derniere is None:
            return ""
        return json.dumps(derniere.get("body"), ensure_ascii=False).lower()

    def _discarded_answer(self, cloid) -> dict:
        """L'`answer` de l'accusé JETÉ, relue des lignes du témoin — jamais
        de l'exécuteur, qui ne l'a pas reçue. C'est la seule source qui
        dise ce que l'exchange a répondu à un envoi dont l'accusé est
        perdu pour L1, et c'est le transcript, pas une variable.

        ELLE REND UN CORPS OU ELLE ARRÊTE. Sans ligne `call place` pour ce
        `cloid`, ou sans `answer` rattachée, on ne sait pas ce que
        l'exchange a répondu à un ordre peut-être vivant : c'est l'inconnu,
        pas une absence — un `None` rendu en silence ferait passer le
        chemin entier de l'accusé jeté pour muet, le défaut du 13 août. Et
        les lignes se lisent sur l'attribut du témoin, jamais par défaut :
        un témoin qui ne les porte plus casse ici, bruyamment.
        """
        ecrites = self.recorder._lines
        demande = next((l for l in ecrites if l.get("kind") == "call"
                        and l.get("verb") == "place"
                        and (l.get("arguments") or {}).get("cloid") == cloid),
                       None)
        corps = None if demande is None else next(
            (l.get("body") for l in ecrites if l.get("kind") == "answer"
             and l.get("call_seq") == demande["seq"]), None)
        if not isinstance(corps, dict):
            raise _Blocked(
                f"aucune `answer` du témoin pour l'envoi de {cloid} "
                f"({'aucun `call place`' if demande is None else 'réponse absente ou illisible'}) "
                f"— ce que l'exchange a répondu à un ordre peut-être vivant "
                f"ne se devine pas")
        return corps

    def _discarded_oid(self, cloid) -> "int | None":
        """L'`oid` que l'exchange a rendu dans l'accusé jeté, ou un ARRÊT
        NON MESURÉ si cet accusé est un rejet à l'entrée : l'intention
        reste INDÉTERMINÉE pour le noyau, aucun `oid` ne se retrouvera, et
        le coin est immobilisé — le fait est publié, puis la campagne
        s'arrête (addendum 1.7 §4.2)."""
        self._refuse_a_discarded_rejection(cloid)
        corps = self._discarded_answer(cloid) or {}
        return corps.get("oid") if isinstance(corps, dict) else None

    def _refuse_a_discarded_rejection(self, cloid) -> None:
        corps = self._discarded_answer(cloid)
        if corps.get("outcome") == "rejected":
            raise _NotMeasured(
                f"rejet à l'entrée sous accusé jeté ({corps.get('why')}) — "
                f"aucun ordre n'existe sous {cloid}, le noyau garde "
                f"l'intention INDÉTERMINÉE et le coin immobilisé : "
                f"financer ou dimensionner, puis relancer", stop=True)

    def _size(self, intention) -> float:
        """LA QUANTITÉ DE L'INTENTION, par la RÈGLE et non par un nombre.

        Elle est calculée avec la fonction publique du port — la même que
        celui-ci appliquera à l'envoi —, sur un prix de marque LU. Une
        quantité écrite en dur ici serait un fait de marché inventé hors
        ligne, et un zéro journalisé ferait dire au journal que l'intention
        ne portait rien.

        Le port relit le prix au moment d'envoyer : c'est délibéré, et
        l'écart éventuel entre les deux lectures est exactement ce que
        `reference_seq` rend lisible.
        """
        from .probe_port import size_and_price
        lu = self.port.mark(intention["coin"])
        if lu["outcome"] != "accepted":
            raise _Blocked(f"aucun prix de marque pour {intention['coin']} — "
                           f"aucune intention ne se dimensionne")
        derive = size_and_price(lu["mark_px"], lu["sz_decimals"],
                                intention["side"],
                                R.FACTOR_BY_TIF[intention["tif"]][
                                    intention["side"]],
                                R.MIN_NOTIONAL_USD)
        if derive is None:
            raise _Blocked(f"quantité inatteignable pour "
                           f"{intention['coin']} au prix lu")
        return derive["qty"]

    def _acked_oid(self, cloid):
        """L'`oid` de l'accusé, RELU DU JOURNAL et jamais d'un souvenir de
        processus. C'est la seule source qui survive à un redémarrage."""
        order = self.executor.orders().get(cloid)
        return None if order is None else order["oid"]

    #: L'ANCRE DURABLE DE LA DERNIÈRE LECTURE DE STATUT — le `seq` de la
    #: ligne `answer` que le port vient d'écrire. C'est SUR ELLE que la
    #: classification se rattache, et non sur « la dernière réponse du
    #: fichier » : un scénario qui se juge sur un ordre vivant est ensuite
    #: soldé, et la dernière ligne dirait autre chose que ce qu'il a vu.
    _last_status_seq = None

    def _status(self, cloid) -> dict:
        try:
            lu = self.executor.order_status(cloid)
        except ExecutionRefusal as exc:
            raise _Blocked(f"`orderStatus({cloid})` — {exc}")
        derniere = next((l for l in reversed(self.recorder._lines)
                         if l.get("kind") == "answer"), None)
        self._last_status_seq = None if derniere is None else derniere["seq"]
        return lu

    def _cancel(self, cloid, *, refusal_is_a_result=False) -> dict:
        """L'annulation. Un REFUS documenté est un fait positif — l'ordre
        n'est plus annulable —, pas une panne : c'est ce que
        *C4-après-fill* mesure, et ce que le chemin de repos exécuté
        rencontre."""
        try:
            issue = self.executor.cancel_order(cloid)
        except ExecutionRefusal as exc:
            raise _Blocked(f"`cancel({cloid})` — {exc}")
        if issue["outcome"] == "rejected" and not refusal_is_a_result:
            raise _Blocked(f"`cancel({cloid})` refusé alors que l'ordre "
                           f"devait être annulable")
        return issue

    def _close(self, step) -> "str | None":
        """La clôture par L1 ; rend le `cloid` envoyé, `None` sans position."""
        try:
            issue = self.executor.close_position(
                coin=R.COIN, boundary=self._boundary(step))
        except ExecutionRefusal as exc:
            raise _Blocked(f"{step['scenario']} : clôture — {exc}")
        if issue["outcome"] != "accepted":
            # UNE CLÔTURE REFUSÉE LAISSE LA POSITION. La jeter ferait
            # continuer la campagne sur une exposition qu'on croyait soldée.
            raise _Blocked(
                f"{step['scenario']} : clôture {issue['outcome']} — la "
                f"position n'a pas été soldée")
        return issue.get("cloid")

    def _close_and_require_flat(self, step) -> None:
        """L'UNIQUE FRONTIÈRE « clôture déclarée, puis position relue nulle —
        ou l'ARRÊT » : `_flat_until` LÈVE si la position survit."""
        self._close(step)
        self._flat_until()

    #: LE NOMBRE DE LECTURES QU'IL A FALLU pour que l'index réponde, mesuré
    #: sur le chemin de l'accusé perdu, et publié par lui (§5.4).
    indexing_reads = 0

    #: LA BORNE DES RELECTURES, ET LE DÉLAI ENTRE DEUX. Sans borne, un
    #: `unknownOid` permanent ferait tourner la campagne ; sans DÉLAI, les
    #: relectures interrogent le même instant. Huit lectures en rafale
    #: valaient moins que six sur douze secondes.
    READS_MAX = 6
    WAIT_DELAY_S = 2.0

    def _wait(self, lire, accepte):
        """L'ATTENTE BORNÉE, ET IL N'Y EN A QU'UNE.

        Rend `(dernière lecture, numéro de celle qui a accepté)`, et
        `None` si la borne s'épuise : l'appelant décide si c'est un arrêt
        ou un résultat négatif. Le délai précède la relecture.
        """
        vu = None
        for essai in range(1, self.READS_MAX + 1):
            if essai > 1:
                self._pause(self.WAIT_DELAY_S)
            vu = lire()
            if accepte(vu):
                return vu, essai
        return vu, None

    def _status_until_indexed(self, cloid):
        """L'INDEX RÉPOND-IL ENCORE `unknownOid` ?

        C'est la question de *C1-repos-sans-accusé* et de *C3*, et d'elles
        seules : la latence d'indexation après un accusé perdu. Ce qu'elle établit est que
        l'exchange CONNAÎT l'ordre — pas que son sort est réglé. Les deux
        questions ont deux fonctions parce qu'elles ont deux réponses, et
        les confondre ferait passer un ordre vivant pour un ordre soldé.
        """
        return self._until(cloid, ("absent",),
                           "reste `unknownOid` — l'exchange ne connaît pas "
                           "encore cet ordre")

    def _status_until_terminal(self, cloid):
        """LE SORT DE L'ORDRE EST-IL RÉGLÉ ?

        Terminal veut dire exécuté, annulé ou rejeté — et rien d'autre.
        `open` est un ordre VIVANT, `triggered` une suite non documentée,
        et tout statut hors table vaut `unclassified`, c'est-à-dire un fait
        qu'on n'a pas su lire. Aucun des trois ne règle quoi que ce soit :
        les rendre comme une résolution laisserait la campagne enchaîner un
        scénario par-dessus un ordre qui peut encore s'exécuter.
        """
        return self._until(cloid, NON_TERMINAL,
                           "n'est pas dans une classe terminale — l'ordre "
                           "peut encore vivre")

    def _until(self, cloid, refusees, pourquoi):
        """Relire jusqu'à sortir des classes refusées, ou ARRÊTER.

        BORNE ÉPUISÉE = INCONNU, ET L'INCONNU ARRÊTE. Rendre le dernier
        état à l'appelant laissait chacun libre de l'ignorer — et trois
        procédures le jetaient. C'est la SEULE porte de statut du pilote :
        la famille se ferme ici, pas chez ses appelants.
        """
        lu, essai = self._wait(lambda: self._status(cloid),
                               lambda vu: vu["category"] not in refusees)
        if essai is None:
            raise _Blocked(
                f"`orderStatus({cloid})` {pourquoi} après "
                f"{self.READS_MAX} relectures espacées de "
                f"{self.WAIT_DELAY_S} s (dernière classe : "
                f"{(lu or {}).get('category')!r}) — aucun scénario ne "
                f"s'exécute par-dessus")
        return lu, essai

    def _fills_of(self, oid) -> int:
        """COMBIEN D'EXÉCUTIONS PORTE CET `oid` — une lecture, pas une attente."""
        if oid is None:
            return 0
        lu = self.port.fills_by_time(0)
        if lu["outcome"] != "accepted":
            raise _Blocked(f"les exécutions ne se relisent pas : "
                           f"{lu.get('why')}")
        return sum(1 for f in lu["fills"] if f.get("oid") == oid)

    def _fills_until(self, oids):
        """LES EXÉCUTIONS SONT-ELLES INDEXÉES, pour CHAQUE `oid` ?
        L'épuisement N'ARRÊTE PAS : l'exchange a le droit de différer son
        index. Résultat négatif, publié avec le nombre de lectures."""
        oids = tuple(o for o in oids if o is not None)
        if not oids:
            return False, 0
        trouve, essai = self._wait(
            lambda: all(self._fills_of(o) > 0 for o in oids), bool)
        return bool(trouve), essai or self.READS_MAX

    def _open_order_until(self, oid) -> bool:
        """`openOrders` PORTE-T-IL L'`oid` DE L'ACCUSÉ ? L'épuisement n'arrête
        pas : l'ordre est connu vivant par ailleurs ; le fait est FAUX."""
        if oid is None:
            return False
        vu, _essai = self._wait(lambda: self._open_orders_carry(oid), bool)
        return bool(vu)

    def _open_orders_carry(self, oid) -> bool:
        lu = self.port.snapshot()
        if lu["outcome"] != "accepted":
            raise _Blocked(f"ordres ouverts illisibles : {lu.get('why')}")
        return any(row.get("oid") == oid for row in lu["open"])

    def _user_fills_carry_until(self, oids) -> "bool | None":
        """`userFills` PORTE-T-IL CHAQUE `oid` ? `None` au plafond (`fills`
        nul) : non mesuré, jamais établi."""
        oids = tuple(o for o in oids if o is not None)
        if not oids:
            return False
        vu, _essai = self._wait(lambda: self._user_fills_carry(oids),
                                lambda v: v is True)
        return vu

    def _user_fills_carry(self, oids) -> "bool | None":
        lu = self.port.snapshot()
        if lu["outcome"] != "accepted":
            raise _Blocked(f"exécutions illisibles : {lu.get('why')}")
        fills = lu.get("fills")
        if fills is None:
            return None
        return all(any(f.get("oid") == o for f in fills) for o in oids)

    def _position_now(self) -> float:
        """LA POSITION NETTE SUR LE COIN DU PLAN, LUE UNE FOIS.

        Illisible ARRÊTE — « indéterminée » est un inconnu. NON NULLE
        n'arrête pas : confondre les deux bloquerait une campagne sur une
        exposition connue."""
        lu = self.port.snapshot()
        if lu["outcome"] != "accepted":
            raise _Blocked(f"position indéterminée : {lu.get('why')}")
        # LE CHAMP EST `net`, ET C'EST LE SEUL : interroger un champ qui
        # n'existe pas rendrait « aucune position » sur une position
        # ouverte, et toute attente de platitude conclurait à vide.
        return sum(float(ligne["net"]) for ligne in lu["positions"]
                   if ligne.get("coin") == R.COIN)

    def _flat_until(self):
        """LA POSITION EST-ELLE REVENUE À ZÉRO ? Ici l'épuisement ARRÊTE :
        une position qu'on ne sait pas nulle est une exposition, et
        « UNKNOWN n'est jamais FLAT »."""
        plat, essai = self._wait(
            lambda: abs(self._position_now()) <= 1e-12, bool)
        if essai is None:
            raise _Blocked(
                f"position sur {R.COIN} non nulle après clôture et "
                f"{self.READS_MAX} relectures — une exposition qu'on ne "
                f"sait pas soldée n'est pas une mesure")
        return bool(plat)

    def _settle(self, step) -> None:
        """RENDRE LE COIN PROPRE AU SCÉNARIO SUIVANT.

        Un ordre laissé vivant bloque toute ouverture ultérieure — et c'est
        L1 qui a raison de refuser. Solder ici n'efface donc rien : c'est ce
        qui permet à un résultat, bon ou mauvais, de laisser la campagne
        continuer au lieu de la faire dérailler sur son propre reliquat.
        """
        for intention in step["intentions"]:
            order = self.executor.orders().get(intention["cloid"])
            if order is None or not Executor._in_flight(order):
                continue
            self._cancel(intention["cloid"], refusal_is_a_result=True)
            # LE RÉSULTAT N'EST PAS JETÉ : la porte terminale arrête la
            # campagne si l'ordre peut encore vivre. Continuer laisserait le
            # scénario suivant s'ouvrir par-dessus.
            lu, _essais = self._status_until_terminal(intention["cloid"])
            if lu["category"] not in TERMINAL_STATUS:
                raise _Blocked(
                    f"{step['scenario']} : {intention['cloid']} reste "
                    f"{lu['category']!r} après annulation")

    def _reconcile(self, step) -> None:
        """Rapprocher notre vue et celle de l'exchange, et écrire l'écart.

        C'est `reconcile` de L1 — les exécutions et la position lues dans
        la MÊME opération — et rien d'autre. Une dérive est un INCONNU :
        elle arrête la campagne, parce que continuer par-dessus une
        incertitude construit deux positions là où on en croit une.
        """
        try:
            issue = self.executor.reconcile()
        except ExecutionRefusal as exc:
            raise _Blocked(f"{step['scenario']} : réconciliation — {exc}")
        self.historical_fills.update(issue["historical_fills"])
        if issue["drift"]:
            raise _Blocked(
                f"{step['scenario']} : dérive après réconciliation "
                f"({issue['drift']}) — la campagne ne continue pas par "
                f"dessus une position dont on doute")

    def _classify(self, step, facts, observed) -> dict:
        """LE CLASSEMENT, FAIT PAR FAIT — et la classe du scénario en
        découle, jamais l'inverse.

        `facts` porte une classe par fait de §2ter.5 que le scénario
        porte, et la table `FACTS` est FERMÉE : un fait absent ou en trop
        est un refus, parce qu'un rapport qui classerait un fait que la
        spec ne nomme pas — ou oublierait un fait qu'elle nomme —
        publierait autre chose que l'ensemble exigé. La classe du scénario
        est la plus grave : négatif — le prédicat est FAUX, on sait lequel
        et sur quoi — l'emporte sur non mesuré, qui l'emporte sur établi.
        Aucune n'est un échec de campagne : le protocole gelé ne se
        modifie jamais pour faire passer un critère.
        """
        attendus = R.FACTS[step["scenario"]]
        if set(facts) != set(attendus) or not all(
                classe in SCENARIO_CLASSES for classe in facts.values()):
            raise _Blocked(
                f"{step['scenario']} : classement {facts} au lieu des "
                f"faits {attendus} — le rapport ne classe que l'ensemble "
                f"que §2ter.5 nomme, chaque fait dans une classe fermée")
        return {"scenario": step["scenario"], "what": step["what"],
                # L'IDENTITÉ SUR LAQUELLE LE SCÉNARIO S'EST JUGÉ. C'est par
                # elle que le rapport ira RECHERCHER la preuve dans la
                # chaîne : sans elle, la classification ne se rattacherait
                # à rien de relisible.
                "cloid": (step["intentions"][0]["cloid"]
                          if step["intentions"] else None),
                "evidence_seq": self._last_status_seq,
                "class": _gravest(facts.values()),
                "facts": dict(facts),
                "observed": observed}

    def _not_measured(self, step, why) -> dict:
        """UN SCÉNARIO DONT RIEN N'A ÉTÉ MESURÉ, publié avec son motif :
        chaque fait qu'il porte est non mesuré, et `stop` dit si la
        campagne peut continuer (addendum 1.7 §4, §6)."""
        resultat = self._classify(
            step, {fait: NOT_MEASURED for fait in R.FACTS[step["scenario"]]},
            {"not_measured": str(why)})
        resultat["evidence_seq"] = None
        motif = getattr(why, "stop", None)
        if motif:
            # LE MOTIF, TEL QUE L'EXCEPTION LE PORTE — c'est lui que
            # `run` lève en `_Blocked`, et que le rapport publie en `why`.
            resultat["stop"] = f"{step['scenario']} : {motif}"
        return resultat

    # -- les verdicts -----------------------------------------------------

    def _not_run(self, why, *, authorized=False) -> dict:
        """Un non-run. `authorized` est FAUX PAR DÉFAUT : un refus et un
        essai sec rendent le même `verdict`."""
        return {"verdict": NOT_RUN, "why": why, "scenarios": [],
                "safety": {"armed": None, "flat": None, "state": "not_run"},
                "withdrawal": None, "attempt": None, "transport": False,
                "authorized": bool(authorized)}

    def _verdict(self, resultats, retrait, arret, securite,
                 autorisation) -> dict:
        """LE VERDICT, ET IL SE LIT DU RÉPERTOIRE — pas de la mémoire.

        `RUN` veut dire « entièrement exercé ET ENREGISTRÉ ». La seconde
        moitié est celle qui coûte : un scénario exercé dont la chaîne
        durable ne porte pas la trace est un scénario dont il ne reste
        rien, et une campagne qui le compterait publierait une couverture
        qu'aucun lecteur ne peut retrouver.
        """
        relu = read_attempt(self.directory)
        lignes = _lines_of(self.directory)
        exerces = {r["scenario"] for r in resultats}
        # LA LATENCE DE C3 SE CALCULE DEPUIS LE TRANSCRIPT RELU, jamais
        # depuis une variable : la ligne `call place` de l'envoi et la
        # première `answer orderStatus` hors `unknownOid` portent leur
        # `t_mono`, et la dernière relecture `unknownOid` qui précède borne
        # par le bas.
        for resultat in resultats:
            if resultat["scenario"] == "repos-accuse-perdu":
                resultat["observed"]["indexing_latency_s"] = \
                    _indexing_latency(lignes, resultat.get("cloid"))
        # LA CLASSIFICATION PUBLIÉE VIENT DE LA CHAÎNE, PAS DE LA MÉMOIRE.
        #
        # La mémoire a piloté le processus ; elle ne constitue pas la
        # preuve. Pour chaque scénario qui s'est jugé sur une classe de
        # statut, on retrouve la DERNIÈRE réponse `orderStatus` de son
        # identité dans le transcript relu, on la repasse par le lecteur
        # GELÉ, et c'est cette classe-là qu'on publie. Un désaccord entre
        # ce que le processus croit et ce que le fichier porte n'est pas
        # une nuance : c'est un rapport qui atteste autre chose que ce
        # qu'un lecteur relira.
        desaccords = []
        for resultat in resultats:
            memoire = (resultat["observed"] or {}).get("category")
            if memoire is None:
                continue
            depuis_la_chaine = _category_from_chain(
                lignes, resultat.get("evidence_seq"), resultat.get("cloid"))
            if depuis_la_chaine != memoire:
                desaccords.append((resultat["scenario"], memoire,
                                   depuis_la_chaine))
            resultat["observed"]["category"] = depuis_la_chaine
        attendus = {pas["scenario"] for pas in self.probe.plan}
        rapport = {
            "run": self.probe.run, "network": self.probe.network,
            "account": self.probe.account,
            "plan_sha256": self.probe.plan_sha256,
            "attempt": autorisation["attempt"],
            "scenarios": resultats,
            # LES NEUF FAITS, À PLAT : ce qu'un fait de la table n'a pas
            # reçu d'un scénario est NON MESURÉ — jamais absent, jamais
            # établi par défaut — et la même hiérarchie de gravité qu'au
            # scénario décide, jamais l'ordre d'itération.
            "facts": _facts_flat(resultats),
            "historical_fills": sorted(self.historical_fills),
            "safety": securite,
            "withdrawal": retrait, "transport": True,
            "chain": relu["chain"], "recorded": sorted(relu["scenarios"]),
            "issues": relu["issues"],
            # LE MODE PUBLIÉ VIENT DU DISQUE, ET DE LUI SEUL. La
            # prélecture n'y est pas : non témoignée, donc pas une mesure
            # (§3). Une valeur d'exchange devenue fait local déclaré depuis
            # la mémoire serait invérifiable.
            "account_checks": {
                "modes": [{"seq": seq, "value": corps}
                          for seq, corps in
                          _read_chain(lignes, "userAbstraction")],
                "roles": [{"seq": seq, "role": (corps or {}).get("role"),
                           "of": ((corps or {}).get("data") or {}).get("user")}
                          for seq, corps in _read_chain(lignes, "userRole")
                          if isinstance(corps, dict)]},
            "why": arret or ""}
        if arret is not None:
            rapport["verdict"] = BLOCK
            return rapport
        # UN PLAN DURABLE N'EST PAS UN RÉSULTAT. On exige, par scénario
        # prévu, des appels et AUCUNE trace ouverte : un `call` sans retour
        # relié par son identité est une chose qu'on a demandée et dont on
        # ne sait rien.
        sans_issue = sorted(
            nom for nom in attendus
            if nom not in exerces
            or relu["issues"].get(nom, {}).get("calls", 0) == 0
            or relu["issues"].get(nom, {}).get("outstanding"))
        if sans_issue:
            rapport["verdict"] = BLOCK
            rapport["why"] = (
                f"scénarios sans issue durable et relue : {sans_issue} — "
                f"un plan écrit d'avance déclare une intention, il n'atteste "
                f"aucun résultat")
            return rapport
        if desaccords:
            # APRÈS la trace ouverte, et c'est l'ordre juste : une question
            # sans réponse est un fait plus primitif qu'un désaccord de
            # classement, et c'est souvent la même cause. Nommer le
            # désaccord d'abord ferait chercher au mauvais endroit.
            rapport["verdict"] = BLOCK
            rapport["why"] = (
                f"la chaîne relue ne dit pas ce que le processus croit "
                f"{desaccords} — c'est le fichier qu'un lecteur relira")
            return rapport
        if not relu["chain"]:
            rapport["verdict"] = BLOCK
            rapport["why"] = ("la chaîne du transcript ne se relit pas — "
                              "aucune couverture n'est publiable sur elle")
            return rapport
        if securite["armed"] is not True:
            # L'ÉTAT ARMÉ N'EST PAS UNE HYPOTHÈSE. Non observé, il vaut
            # INCONNU — et la décision opérationnelle sur un inconnu est
            # conservatrice : BLOCK.
            rapport["verdict"] = BLOCK
            rapport["why"] = (
                f"coupe-circuit non observé armé ({securite['armed']!r}) — "
                f"un état qu'on n'a pas lu ne se publie pas comme un fait")
            return rapport
        if securite["flat"] is not True:
            # §5 — FLAT NON ÉTABLI, BLOCK MAINTENU, jusque dans le verdict.
            # Une campagne peut avoir exercé ses cinq scénarios et laisser
            # une position dont personne ne sait si elle survit : publier
            # `RUN` là-dessus ferait lire « tout est rentré » sur une
            # exposition ouverte.
            rapport["verdict"] = BLOCK
            rapport["why"] = (
                f"mise à plat finale non établie ({securite['state']}) — "
                f"aucune couverture ne se publie par-dessus une position "
                f"dont on ne sait pas si elle survit")
            return rapport
        rapport["verdict"] = RUN
        return rapport


def _gravest(classes) -> str:
    """LA CLASSE LA PLUS GRAVE, et une seule hiérarchie pour le scénario et
    pour le rapport : négatif — une propriété lue et CONTREDITE — l'emporte
    sur non mesuré, qui l'emporte sur établi. Une classe hors table est un
    refus : on ne range pas ce qu'on ne sait pas nommer."""
    vues = set(classes)
    hors = vues - set(SCENARIO_CLASSES)
    if hors:
        raise _Blocked(f"classe hors table : {sorted(hors)}")
    if NEGATIVE in vues:
        return NEGATIVE
    if NOT_MEASURED in vues:
        return NOT_MEASURED
    return ESTABLISHED


def _facts_flat(resultats) -> dict:
    """LES NEUF FAITS DE LA TABLE, À PLAT. Un fait qu'aucun scénario n'a
    classé est NON MESURÉ ; un fait que plusieurs scénarios classeraient
    prend la classe LA PLUS GRAVE — la même règle qu'au scénario, pas
    l'ordre d'itération."""
    return {fait: _gravest([r["facts"][fait] for r in resultats
                            if fait in r.get("facts", {})]
                           or [NOT_MEASURED])
            for faits in R.FACTS.values() for fait in faits}


def _observed(garde) -> "bool | None":
    """L'état du coupe-circuit tel qu'il est LU, ou `None`.

    `None` veut dire « on ne sait pas », et ce n'est pas la même chose que
    « non armé » ni que « armé ». Publier `True` sans avoir regardé ferait
    d'une hypothèse un fait, sur le seul état dont personne ne doit
    jamais douter.
    """
    try:
        return bool(garde.armed())
    except Exception:                                 # noqa: BLE001
        return None


def _lines_of(directory) -> list:
    chemin = Path(directory) / "transcript.jsonl"
    if not chemin.is_file():
        return []
    return transcript.read(chemin)["lines"]


def _indexing_latency(lignes, cloid) -> "dict | None":
    """*C3*, RECONSTRUITE DES OCTETS (addendum 1.8 §1) : `t_mono` de la
    première `answer orderStatus` non absente moins celui de la ligne
    `call place` de l'ENVOI — « entre l'envoi dont l'accusé a été jeté et
    la première réponse » (§2ter.5), jamais l'`answer` de l'accusé : la
    durée de l'appel signé est dans la latence, et un accusé réellement
    perdu n'a pas d'`answer` d'où partir. `lower` = le sondage précédent.
    `None` si une ligne manque."""
    envoi = next((l for l in lignes if l.get("kind") == "call"
                  and l.get("verb") == "place"
                  and (l.get("arguments") or {}).get("cloid") == cloid), None)
    accuse = next((l for l in lignes if l.get("kind") == "answer"
                   and envoi is not None
                   and l.get("call_seq") == envoi["seq"]), None)
    if accuse is None:
        return None
    questions = {l["seq"] for l in lignes if l.get("kind") == "call"
                 and l.get("verb") == "orderStatus"
                 and (l.get("arguments") or {}).get("cloid") == cloid}
    borne_basse, lectures = None, 0
    for ligne in lignes:
        if ligne.get("kind") != "answer" \
                or ligne.get("call_seq") not in questions \
                or ligne["seq"] <= accuse["seq"]:
            continue
        lectures += 1
        corps = ligne.get("body")
        if isinstance(corps, dict) and corps.get("outcome") == "accepted" \
                and classify_status(corps.get("status")) != "absent":
            return {"lower": (borne_basse - envoi["t_mono"]
                              if borne_basse is not None else 0.0),
                    "upper": ligne["t_mono"] - envoi["t_mono"],
                    "reads": lectures}
        borne_basse = ligne["t_mono"]
    return None


def _category_from_chain(lignes, seq, cloid) -> "str | None":
    """La classe de statut relue SUR LA LIGNE QUI A SERVI, ou rien.

    Le corps écrit au transcript est la lecture DÉJÀ DÉCODÉE par le
    transport gelé — c'est la frontière de capture `sdk_decoded` —, et sa
    classe se dérive par `classify_status`, la table gelée. Aucune seconde
    table n'est écrite ici : deux classements du même statut divergeraient
    le jour où l'un bouge.
    """
    ligne = next((l for l in lignes
                  if l.get("kind") == "answer" and l.get("seq") == seq), None)
    if ligne is None:
        return None
    # ET L'IDENTITÉ EST VÉRIFIÉE : la réponse doit répondre à une question
    # posée SUR CE `cloid`. Une ligne rattachée à une autre identité
    # classerait le scénario sur l'ordre d'un voisin.
    question = next((l for l in lignes if l.get("kind") == "call"
                     and l.get("seq") == ligne.get("call_seq")), None)
    if question is None or question.get("verb") != "orderStatus" \
            or (question.get("arguments") or {}).get("cloid") != cloid:
        return None
    corps = ligne["body"]
    if not isinstance(corps, dict) or corps.get("outcome") != "accepted":
        return None
    return classify_status(corps.get("status"))


def read_attempt(directory) -> dict:
    """CE QUE LE RÉPERTOIRE DIT, relu depuis le disque.

    Le rapport ne se construit QUE d'ici. Un corps d'exchange gardé en
    mémoire serait une preuve que le fichier ne porte pas : elle
    disparaîtrait au redémarrage, et le lecteur ne pourrait jamais la
    refaire.

    UNE LIGNE `plan` N'EST PAS UN RÉSULTAT, et c'est le défaut que le gate
    a nommé : elle déclare une INTENTION, écrite avant que le scénario
    tourne. Compter les scénarios sur elle revenait à vérifier qu'on avait
    prévu ce qu'on avait prévu. Ce qui atteste une issue est la
    CORRESPONDANCE : chaque `call` du segment d'un scénario relié PAR SON
    `seq` à une `answer`, un `no_answer` ou un `discard`. Un appel sans
    retour est une trace ouverte, et une trace ouverte n'est pas un
    résultat — quel que soit le nombre de lignes autour.
    """
    chemin = Path(directory) / "transcript.jsonl"
    if not chemin.is_file():
        return {"chain": False, "scenarios": [], "issues": {}, "lines": 0}
    etat = transcript.read(chemin)
    lignes = etat["lines"]
    repondus = {l["call_seq"] for l in lignes
                if l.get("kind") in ("answer", "no_answer", "discard")
                and l.get("call_seq") is not None}
    issues, courant = {}, None
    for ligne in lignes:
        if ligne.get("kind") == "plan":
            courant = ligne["scenario"]
            issues.setdefault(courant, {"calls": 0, "outstanding": []})
        elif ligne.get("kind") == "call" and courant is not None:
            issues[courant]["calls"] += 1
            if ligne["seq"] not in repondus:
                issues[courant]["outstanding"].append(ligne["seq"])
    return {"chain": etat["chain"], "lines": len(lignes),
            "scenarios": [nom for nom in issues], "issues": issues}
