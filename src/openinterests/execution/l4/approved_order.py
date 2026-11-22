"""CÂBLER L'ORDRE APPROUVÉ — le port du runner, et ce qui le relie à l'accord.

`MACHINE-V2.md` §2quater.6 (lot « port L4 et câblage ») et §2quinquies.4
(« Consommation », « Envoi », « Issue ») ; brief
`docs/tranches/2026-09-17-cabler-l-ordre-approuve.md`.

L'ACCORD CONSOMMÉ DÉTERMINE SEUL L'ORDRE
-----------------------------------------
Identité, marché, sens, quantité, prix et expiration viennent de la ligne
`proposée` relue — jamais d'un argument. La seule valeur que l'appelant
fournit est la frontière, et elle ne choisit rien : elle doit redonner le
`cloid` durable par `client_id`, sinon refus avant tout effet.

LE PORT PROPRE AU RUNNER
-------------------------
Le transport gelé n'envoie qu'un ordre au marché. Le port construit l'ordre
limite `Ioc` au prix absolu de la fiche, signé par le signataire PARTAGÉ du
câblage L3, avec `expires_after` (la fenêtre courte, bornée par `not_after`) posé avant l'appel signé et
remis à `None` dans un `finally`. Il ne refuse jamais pour une raison de
fenêtre : après `target`, un refus orphelinerait l'intention.

THE SIGNED REQUEST'S EXPIRY IS NOT THE PROPOSAL'S (Builder framing 42, review of 2026-11-01): how long an opportunity
lasts and how fresh an authorization to send must be are two needs. The request is signed with
`min(now + SIGNED_REQUEST_WINDOW_MS, not_after)` — bounded, never past the fiche's `not_after`, so it never extends
the authorization; a proposal without duration (`not_after` 2100, `recommendations.NO_END_MS`) no longer signs a
request valid until 2100.

THE PREPARED ENTRY (Mainnet readiness plan, M3, lot P1): a sheet sealed `limit · Gtc` leaves as one grouped call —
the limit at the sheet's exact price and quantity, and its stop attached (`normalTpsl`), under a cloid derived like
every other. The immediate path is unchanged: one `Ioc` limit, no stop.

L'EXPIRATION SE POSE PAR LA MÉTHODE DU SDK : l'enveloppe du câblage
(`wiring._CloidSigner`) ne délègue que la LECTURE d'attributs. Et le
signataire étant partagé, toute sortie, tout stop et toute annulation
remettent l'expiration à `None` avant le chemin gelé : une expiration
résiduelle ferait rejeter une mise à plat.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il n'envoie rien au réseau par lui-même, ne lit aucune clé, ne construit
aucun signataire ni aucun transport, n'écrit ni `proposée`, ni `expirée`,
ni `invalidée`. Le plan hashé, le GO et le rapport sont le runner canary.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType

from ..execution import (ExecutionRefusal, Executor, Journal, UNKNOWN,
                         client_id, read_quantity)
from ..hl_transport import ORDER, _redact, read_order_answer
from . import registry
from .consumable import _fiche, juger
from .consumption import Consumer
from .decision import dans_la_fenetre
from .intention import BUY, SELL
from .lifecycle import EN_VOL, ISSUE, fin_locale
from .local_issue import IssueWriter
from .rendering import FORMAT_UTC

#: Le sens de la fiche, dans le vocabulaire de l'exécuteur.
SENS = MappingProxyType({BUY: 1, SELL: -1})

#: Le type d'ordre que la fiche lie (§2quinquies.2) : limite, `Ioc`.
IOC = MappingProxyType({"limit": {"tif": "Ioc"}})

#: THE PREPARED ENTRY'S LIMIT (Mainnet readiness plan, M3): a limit that rests, `Gtc`, sent with its stop attached in
#: one grouped call — Hyperliquid places the child at the parent's complete fill (D5, the option to prove).
GTC = "Gtc"
GROUPING = "normalTpsl"
ATTACHED = "attached_stop"

#: LA NATURE d'une issue qui recopie le journal d'exécution, jamais
#: confondue avec une issue locale (§2quinquies.4).
ECHANGE = "exchange"

#: Les trois issues d'exchange, dans l'ordre où elles l'emportent : une
#: indétermination écrite après l'accusé le périme.
ISSUES_ECHANGE = ("undetermined", "closed rejected", "ack")

FENETRE_CLOSE = "fenêtre close"

#: HOW LONG A SIGNED REQUEST MAY STILL BE ACCEPTED, from the instant it is signed. Hyperliquid's `expiresAfter` gates
#: the ACTION's acceptance, not the order's life — SDK `hyperliquid-python-sdk==0.24.0`, `exchange.py`: « expires_after
#: will cause actions to be rejected after that timestamp in milliseconds »; a `Gtc` limit accepted before it rests
#: until filled or cancelled. The send is one local signature (milliseconds) and ONE HTTP round trip from the EU VPS
#: (well under a second), never retried by this port; 30 s covers that, the VPS and exchange clocks' NTP skew and a
#: loaded single-vCPU host, while a request delivered later than that is refused by the exchange instead of acting
#: on an approval read half a minute or more before. No user parameter: a property of the transport, not a choice.
SIGNED_REQUEST_WINDOW_MS = 30_000

#: LE RÉSEAU D'UNE FICHE PAPER (contrat MVP 1). Aucune fiche paper n'est
#: consommée par ce port, quel que soit le réseau que le transport déclare :
#: le refus est EXPLICITE et précède toute écriture et tout appel, au lieu
#: de reposer sur un plan hashé ou sur la comparaison des réseaux — un
#: transport qui se dirait « paper » passerait cette comparaison.
PAPIER = "paper"
REPRISE = "reprise après arrêt"
REMIS = "ordre remis au port"


def millisecondes(horodatage) -> "int | None":
    """L'instant UTC de la fiche en millisecondes, ou `None` s'il ne se lit
    pas exactement au format de la fiche."""
    try:
        lu = datetime.strptime(horodatage, FORMAT_UTC)
    except (TypeError, ValueError):
        return None
    if lu.strftime(FORMAT_UTC) != horodatage:
        return None
    return int(lu.replace(tzinfo=timezone.utc).timestamp()) * 1000


def _ordre_de_la_fiche(fiche) -> dict:
    """L'ordre que la fiche autorise, en valeurs lues ; refus sinon."""
    sens = SENS.get(fiche.get("side"))
    quantite = read_quantity(fiche.get("quantity"))
    prix = fiche.get("limit_px")
    expire = millisecondes(fiche.get("not_after"))
    if sens is None or quantite is None or expire is None \
            or isinstance(prix, bool) or not isinstance(prix, (int, float)) \
            or not math.isfinite(prix) or prix <= 0:
        raise ExecutionRefusal(
            f"fiche {fiche.get('intention_id')} illisible pour un ordre — "
            f"sens {fiche.get('side')!r}, quantité {fiche.get('quantity')!r}, "
            f"prix {prix!r}, expiration {fiche.get('not_after')!r}")
    return {"cloid": fiche["cloid"], "coin": fiche["coin"], "side": sens,
            "qty": quantite, "reduce_only": False, "limit_px": prix,
            "expires_after": expire, "tif": fiche.get("tif") or IOC["limit"]["tif"]}


def expiration_signee(ordre: dict, maintenant_ms: int) -> int:
    """The `expiresAfter` signed with the order: the short window from now, never later than the fiche's
    `not_after` — the authorization is bounded by the fiche, the request by its own freshness."""
    return min(int(maintenant_ms) + SIGNED_REQUEST_WINDOW_MS, ordre["expires_after"])


def _horloge_systeme() -> str:
    return datetime.fromtimestamp(time.time(), timezone.utc).strftime(FORMAT_UTC)


def dans_les_plafonds(ordre: dict, within) -> dict:
    """L'ordre de la fiche, ou — `within` fourni — l'ordre à la quantité et
    au prix limite donnés, À L'INTÉRIEUR des plafonds que la fiche scelle :
    quantité positive au plus celle de la fiche, prix au plus celui de la
    fiche pour un achat (au moins pour une vente). Refus sinon, avant tout
    effet. Momentum Breakout, règle de taille du 2026-10-04 (Vincent) : la
    taille se calcule à la limite IOC réellement envoyée — le prix lu au
    carnet Testnet à l'envoi — et la fiche approuvée en porte les bornes."""
    if within is None:
        return ordre
    if ordre["tif"] == GTC:
        if (read_quantity(within.get("qty")), within.get("limit_px")) != (ordre["qty"], ordre["limit_px"]):
            raise ExecutionRefusal(f"ordre {within!r} : a limit leaves at the confirmed price and quantity, exactly "
                                   f"({ordre['limit_px']}, {ordre['qty']}) — aucun ordre")
        return ordre
    quantite = read_quantity(within.get("qty"))
    prix = within.get("limit_px")
    if quantite is None or quantite <= 0 or isinstance(prix, bool) \
            or not isinstance(prix, (int, float)) or not math.isfinite(prix) or prix <= 0:
        raise ExecutionRefusal(f"ordre {within!r} illisible — aucun ordre")
    if quantite > ordre["qty"]:
        raise ExecutionRefusal(f"quantité {quantite} au-delà du plafond {ordre['qty']} de "
                               f"l'accord {ordre['cloid']} — aucun ordre")
    if (prix > ordre["limit_px"]) if ordre["side"] > 0 else (prix < ordre["limit_px"]):
        raise ExecutionRefusal(f"prix {prix} au-delà de la limite {ordre['limit_px']} de "
                               f"l'accord {ordre['cloid']} — aucun ordre")
    return dict(ordre, qty=quantite, limit_px=prix)


def _attached_stop(ordre, stop, child_cloid) -> "dict | None":
    """THE STOP ATTACHED TO A LIMIT (Mainnet readiness plan, M3, D5): required with a limit, refused with the
    immediate path; a readable price on the closing side of the limit — under it for a Long, above it for a Short."""
    if ordre["tif"] != GTC:
        if stop is not None or child_cloid is not None:
            raise ExecutionRefusal(f"{ordre['cloid']} : the immediate path takes no attached stop — aucun ordre")
        return None
    if stop is None or not isinstance(child_cloid, str) or not child_cloid:
        raise ExecutionRefusal(f"{ordre['cloid']} : a limit leaves with its attached stop (price and cloid) "
                               f"— aucun ordre")
    if isinstance(stop, bool) or not isinstance(stop, (int, float)) or not math.isfinite(stop) or stop <= 0:
        raise ExecutionRefusal(f"attached stop {stop!r} unreadable — aucun ordre")
    if ordre["side"] > 0 and not stop < ordre["limit_px"]:
        raise ExecutionRefusal(f"attached stop {stop} not under the limit {ordre['limit_px']} of a Long — aucun ordre")
    if ordre["side"] < 0 and not stop > ordre["limit_px"]:
        raise ExecutionRefusal(f"attached stop {stop} not above the limit {ordre['limit_px']} of a Short "
                               f"— aucun ordre")
    return {"cloid": child_cloid, "trigger_px": stop}


def _grouped(ordre, stop) -> list:
    """The parent, a limit Gtc at the sheet's price and quantity, and its child: a stop-loss trigger at market, the
    same size, the other side, reduce-only, under our own cloid."""
    buys = ordre["side"] > 0
    return [
        {"coin": ordre["coin"], "is_buy": buys, "sz": ordre["qty"], "limit_px": ordre["limit_px"],
         "order_type": {"limit": {"tif": GTC}}, "reduce_only": False, "cloid": ordre["cloid"]},
        {"coin": ordre["coin"], "is_buy": not buys, "sz": ordre["qty"], "limit_px": stop["trigger_px"],
         "order_type": {"trigger": {"triggerPx": stop["trigger_px"], "isMarket": True, "tpsl": "sl"}},
         "reduce_only": True, "cloid": stop["cloid"]}]


def _grouped_answer(brut, child_cloid) -> dict:
    """The parent's answer read ALONE, as every order answer is (`read_order_answer`: one verb, one order, one
    status); the child's status reported as given, never judged beyond a refusal — before the fill it is not
    documented, and the P1 measurement establishes it. Not exactly two statuses: UNKNOWN, never a guess."""
    data = (brut.get("response") or {}).get("data") if isinstance(brut, dict) else None
    statuses = data.get("statuses") if isinstance(data, dict) else None
    if not isinstance(statuses, list) or len(statuses) != 2:
        if isinstance(brut, dict) and str(brut.get("status")) != "ok":
            return read_order_answer(brut, verb=ORDER)
        return {"outcome": UNKNOWN,
                "why": _redact(f"grouped answer without its two statuses : {statuses!r}")[:300]}
    parent = read_order_answer({**brut, "response": {**brut["response"], "data": {**data, "statuses": statuses[:1]}}},
                               verb=ORDER)
    child = statuses[1]
    return {**parent, ATTACHED: {"cloid": child_cloid, "status": _redact(str(child))[:300],
                                 "refused": isinstance(child, dict) and bool(child.get("error"))}}


class ApprovedOrderPort:
    """Le port injecté dans l'`Executor` gelé, lié à UNE fiche consommée."""

    def __init__(self, transport, fiche, within=None, *, stop=None, child_cloid=None, announce=None, now=None):
        self._transport = transport
        #: THE CLOCK THE SIGNED REQUEST'S EXPIRY IS MEASURED FROM — the runner's own (UTC, fiche format); the system
        #: clock when a port is built alone.
        self._now = now or _horloge_systeme
        self._ordre = MappingProxyType(dans_les_plafonds(_ordre_de_la_fiche(fiche), within))
        self._stop = _attached_stop(self._ordre, stop, child_cloid)
        #: THE CHILD IS AN INTENTION OF ITS OWN, JOURNALED BEFORE THE NETWORK like every order (Mainnet readiness
        #: plan, M3): listed with its own oid from the placing (measured, 2026-10-20), an unjournaled child would hold
        #: the market undetermined at the first reconciliation; journaled, its oid is learned by `orderStatus(cloid)`
        self._announce = announce
        #: UN ACCORD, UN APPEL SIGNÉ AU PLUS. Le port ne relance pas, et il
        #: n'attend pas que L1 le lui interdise.
        self._emis = False

    @property
    def quantite(self):
        """La quantité de l'ordre que ce port enverra."""
        return self._ordre["qty"]

    def _sans_expiration(self):
        signataire = self._transport._signing()
        signataire.set_expires_after(None)

    def place(self, order: dict) -> dict:
        if order.get("reduce_only"):
            # LE CHEMIN GELÉ, pour une sortie comme pour un stop — après
            # avoir retiré toute expiration du signataire partagé.
            self._sans_expiration()
            return self._transport.place(order)
        ordre = self._ordre
        recu = {k: order.get(k) for k in ("cloid", "coin", "side", "qty")}
        if set(order) != {"cloid", "coin", "side", "qty", "reduce_only"} \
                or recu != {k: ordre[k] for k in recu}:
            raise ExecutionRefusal(
                f"ordre {recu} hors de l'accord {ordre['cloid']} — le port "
                f"n'envoie que l'ouverture de la fiche consommée")
        if self._emis:
            raise ExecutionRefusal(
                f"{ordre['cloid']} déjà émis — un accord, un appel signé")
        maintenant = millisecondes(self._now())
        if maintenant is None:
            raise ExecutionRefusal(f"{ordre['cloid']} : clock unreadable — no signed request")
        expire = expiration_signee(ordre, maintenant)
        signataire = self._transport._signing()
        if self._stop is not None and self._announce is not None:
            self._announce({"event": "target", "cloid": self._stop["cloid"], "coin": ordre["coin"],
                            "side": -ordre["side"], "qty": ordre["qty"], "intent": ATTACHED, "reduce_only": True,
                            "kind": "stop"})
        self._emis = True
        try:
            try:
                signataire.set_expires_after(expire)
                if self._stop is not None:
                    brut = signataire.bulk_orders(_grouped(ordre, self._stop), None, GROUPING)
                else:
                    brut = signataire.order(
                        ordre["coin"], ordre["side"] > 0, ordre["qty"],
                        ordre["limit_px"], {"limit": dict(IOC["limit"])},
                        reduce_only=False, cloid=ordre["cloid"])
            except Exception as exc:            # noqa: BLE001
                # Après l'appel, une exception ne distingue plus « rien
                # n'est parti » de « parti, réponse perdue » : inconnu.
                return {"outcome": UNKNOWN,
                        "why": f"{type(exc).__name__} sur l'ordre approuvé"}
        finally:
            signataire.set_expires_after(None)
        if self._stop is not None:
            return _grouped_answer(brut, self._stop["cloid"])
        return read_order_answer(brut, verb=ORDER)

    def cancel(self, cloid: str, coin: str) -> dict:
        self._sans_expiration()
        return self._transport.cancel(cloid, coin)

    def order_status(self, cloid: str) -> dict:
        return self._transport.order_status(cloid)

    def snapshot(self) -> dict:
        return self._transport.snapshot()


def issue_d_echange(lignes, cloid) -> "tuple | None":
    """L'état L1 du `cloid` : `None` sans `target` ; `(issue, numéro de
    ligne)` quand L1 en porte une ; `(None, None)` si `target` est seul."""
    if not any(l.get("event") == "target" and l.get("cloid") == cloid
               for l in lignes):
        return None
    for issue in ISSUES_ECHANGE:
        evenement, _, raison = issue.partition(" ")
        numeros = [n for n, l in enumerate(lignes, 1)
                   if l.get("cloid") == cloid and l.get("event") == evenement
                   and (not raison or l.get("reason") == raison)]
        if numeros:
            return issue, numeros[-1]
    return None, None


class ApprovedOrderRunner(Consumer):
    """L'écrivain d'`intentions.jsonl` qui consomme, prépare l'ordre et
    écrit son issue. Il hérite du verrou du consommateur."""

    #: LA PREUVE DE NON-ENVOI, EMPRUNTÉE ET NON RECOPIÉE : elle lit
    #: `path`, `_journal` et `_writer`, que le consommateur porte déjà.
    constater_non_envoi = IssueWriter.constater_non_envoi

    def __init__(self, intentions_path, *, decisions_path, journal_path,
                 transport, now):
        super().__init__(intentions_path, decisions_path=decisions_path,
                         journal_path=journal_path, now=now)
        self._transport = transport

    def envoyer(self, intention_id: str, *, boundary: int, within=None, stop=None) -> dict:
        """Consomme l'accord, remet l'ordre de la fiche au port, et rend la
        ligne d'issue. Tout refus d'accord précède toute écriture. `within`
        ({qty, limit_px}) : un ordre dans les plafonds de la fiche
        (`dans_les_plafonds`), refusé avant toute écriture sinon."""
        self._refuse_si_brise()
        verdict = juger(registry.read(self.path),
                        registry.read(self._decisions), intention_id,
                        self._now())
        if not verdict["consommable"]:
            raise ExecutionRefusal(f"{verdict['raison']} — aucun ordre")
        proposition = verdict["proposition"]
        fiche = _fiche(proposition)
        if fiche.get("network") in (PAPIER, "demo"):
            raise ExecutionRefusal(
                f"{intention_id} est une fiche {fiche['network']} — aucun ordre "
                f"réel ne consomme une fiche paper ni une démonstration")
        strategie = proposition.get("strategy_id")
        if fiche["cloid"] != client_id(strategie, fiche["coin"], boundary,
                                       "open"):
            raise ExecutionRefusal(
                f"frontière {boundary!r} ou stratégie {strategie!r} ne "
                f"redonnent pas le cloid {fiche['cloid']} — aucun ordre")
        if (fiche["network"], fiche["account"]) != (
                self._transport.network, self._transport.account_address):
            raise ExecutionRefusal(
                f"accord {intention_id} lié à {fiche['network']} "
                f"{fiche['account']}, transport sur "
                f"{self._transport.network} — aucun ordre")
        child = client_id(strategie, fiche["coin"], boundary, ATTACHED) if fiche.get("tif") == GTC else None
        journal = Journal(Path(self._journal))
        port = ApprovedOrderPort(self._transport, fiche, within, stop=stop, child_cloid=child, announce=lambda line:
                                 journal.append({**line, "boundary": boundary, "candidate": strategie}),
                                 now=self._now)
        self._transport._signing()
        self.consume(intention_id)
        if not dans_la_fenetre(fiche, self._now()):
            return self.constater_non_envoi(intention_id, FENETRE_CLOSE)
        executeur = Executor(Journal(self._journal), port,
                             candidate=strategie)
        erreur, raison = None, REMIS
        try:
            executeur.open_position(coin=fiche["coin"],
                                    side=SENS[fiche["side"]],
                                    qty=port.quantite, boundary=boundary)
        except Exception as exc:                # noqa: BLE001
            erreur, raison = exc, str(exc)
        issue = self._constater(intention_id, fiche["cloid"], raison)
        if issue is not None:
            return issue
        #: UN `target` SANS ISSUE LISIBLE N'EST JAMAIS UN SUCCÈS, que
        #: l'exécuteur ait levé ou rendu la main : l'intention reste en vol.
        if erreur is not None:
            raise erreur
        raise ExecutionRefusal(
            f"{intention_id} : target sans issue lisible — en vol, réconcilier")

    def reprendre(self, intention_id: str) -> "dict | None":
        """Écrit l'issue d'une intention en vol, sans jamais rien envoyer ;
        `None` si L1 ne porte encore qu'un `target`."""
        self._refuse_si_brise()
        fin = fin_locale(registry.read(self.path), intention_id)
        if fin["fin"] != EN_VOL:
            raise ExecutionRefusal(
                f"{intention_id} {fin['fin']} ({fin['raison']}) — seule une "
                f"intention en vol se reprend")
        return self._constater(intention_id, fin["proposition"]["cloid"],
                               REPRISE)

    def _constater(self, intention_id, cloid, raison) -> "dict | None":
        try:
            lignes = Journal(Path(self._journal)).read()
        except (OSError, ExecutionRefusal):
            lignes = None
        etat = None if lignes is None else issue_d_echange(lignes, cloid)
        if etat is None:
            return self.constater_non_envoi(intention_id, raison)
        issue, numero = etat
        if issue is None:
            return None
        try:
            return self._writer.append({
                "event": ISSUE, "intention_id": intention_id,
                "nature": ECHANGE, "issue": issue, "cloid": cloid,
                "ligne_l1": numero})
        except Exception as exc:                # noqa: BLE001
            self._brise = f"écriture de l'issue levée ({exc})"
            raise
