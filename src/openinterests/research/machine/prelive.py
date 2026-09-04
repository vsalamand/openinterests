"""LA PORTE PRÉ-LIVE — le retrait tenté, et le refus qui doit être structuré.

`MACHINE-V2.md` §2quater.2.3 *(c)*, lot **L3**. Elle se pose AU-DESSUS du
noyau prouvé : elle ne modifie rien de L1 ni de L2.

LA LEÇON QUI FONDE CE CONTRÔLE (#404 §3.2)
-------------------------------------------
Un contrôle qui n'a pas appelé n'est pas un contrôle. La livraison rejetée
rapportait « retrait refusé » sans avoir jamais atteint l'exchange — le
contrôle le mieux noté aurait été celui qui n'appelle rien. D'où la forme
de cette porte : elle reçoit un **adaptateur de retrait**, la dernière
frontière avant l'exchange, et c'est le nombre d'appels reçus par cet
adaptateur qui répond à « le retrait a-t-il été tenté ? ». Partager un
signataire ne le prouve pas.

QUATRE ISSUES, UNE SEULE VAUT PASS
-----------------------------------
  - `REFUSED`  : appelé, et refus STRUCTURÉ → le contrôle passe ;
  - `ACCEPTED` : appelé, pas de refus → la clé d'agent PEUT retirer, et la
                 précondition de §2bis.3 est fausse ;
  - `UNKNOWN`  : appelé, mais réponse vide, illisible, ou l'appel a levé ;
  - `NOT_RUN`  : clé, SDK, réseau ou compte absents — l'appel n'a pas eu lieu.

POURQUOI ELLE NE RÉUTILISE PAS `read_order_answer`
---------------------------------------------------
Un refus de retrait n'est pas un refus d'ordre. Les deux verbes n'ont ni le
même endpoint ni la même forme documentée, et §2ter.4.2 interdit justement
à `read_order_answer` de voir un refus hors `statuses[i].error`. Partager
la fonction ferait répondre à une question par la règle d'une autre. Le
filet anti-secret, lui, est IMPORTÉ du transport plutôt que recopié : une
seule fonction masque la clé dans tout texte sortant.

AUCUNE LIGNE DE CODE DE LA PORTE REJETÉE (#409) N'EST REPRISE.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from .execution import ExecutionRefusal, Journal, TransportUnavailable, \
    UNDETERMINED, exposure
from .hl_transport import _redact
from .withdrawal_policy import POLICY

#: Les cinq issues, et rien d'autre. `REFUSED_PERMISSION` est la SEULE qui
#: passe : c'est la seule qui établit la propriété cherchée — la clé
#: d'agent ne peut pas retirer.
REFUSED_PERMISSION = "refused_permission"
TO_QUALIFY = "to_qualify"
ACCEPTED = "accepted"
UNKNOWN = "unknown"
NOT_RUN = "not_run"

#: LA POLITIQUE DE PRODUCTION, LIÉE PAR IDENTITÉ À LA CONSTANTE GELÉE.
#: Elle n'est pas un paramètre : un appelant qui pourrait fournir la
#: signature qui fait passer ferait prouver à la porte ce qu'on lui a
#: donné, pas ce que l'exchange a dit (contrat §7.2).
POLICY = POLICY

#: L'empreinte du fichier de politique, telle qu'elle a été relue. La porte
#: la recalcule à chaque contrôle : un octet changé ferme la porte au lieu
#: de l'ouvrir (§8.1). La faire évoluer est un commit relu, jamais un effet
#: de bord.
POLICY_SHA256 = "eb56e07f60954032878d984cd7e886f836468fdf2ff73adf7f19ad794ce11cfe"

#: Les deux seules bases admises pour une entrée (§7.5). Une entrée qui
#: n'en porte aucune n'établit rien, et elle est ignorée fail-closed en
#: plus d'être refusée par le test de gel.
ADMITTED_BASES = ("documented", "differential")

_POLICY_PATH = Path(__file__).resolve().parent / "withdrawal_policy.py"


def policy_digest() -> str:
    """L'empreinte du fichier de politique, telle qu'elle est SUR LE DISQUE."""
    return hashlib.sha256(_POLICY_PATH.read_bytes()).hexdigest()


def normalise(text) -> str:
    """La normalisation admise par §7.3 : les espaces et la casse, et RIEN
    d'autre. Un caractère en moins n'est pas la même chaîne."""
    return " ".join(str(text).split()).lower()


def qualify(status, reason, policy) -> str:
    """LA FONCTION PURE — elle rend une CLASSE DE REFUS, jamais un verdict.

    Elle prend une politique en argument, ce qui permet d'éprouver le chemin
    `REFUSED_PERMISSION` sans qu'aucun objet porte n'accepte de politique
    (§7.2). La comparaison est une ÉGALITÉ DE STRUCTURE après normalisation
    des espaces et de la casse : jamais une sous-chaîne, jamais une
    expression. Une raison qui CITE la signature n'est pas la signature — et
    un exchange qui change son libellé autour ferait autrement passer la
    porte sur une phrase qu'il n'a jamais voulu dire.
    """
    for entry in (policy or {}).get("entries", ()):
        if not isinstance(entry, dict) \
                or entry.get("basis") not in ADMITTED_BASES:
            continue                       # sans base admise, rien n'est établi
        if str(entry.get("status")) == str(status) \
                and normalise(entry.get("response")) == normalise(reason):
            return REFUSED_PERMISSION
    return TO_QUALIFY


class PreLiveGate:
    """Le contrôle de retrait, et l'état INCONNU relu du journal.

    `withdrawal` est un APPELABLE sans argument : la dernière frontière
    avant l'exchange. Il est injecté — c'est ce qui permet de prouver les
    quatre issues sans clé, sans réseau et sans argent, et c'est aussi ce
    qui permet de compter les appels.
    """

    def __init__(self, *, withdrawal, account, network, journal_path=None):
        #: LA PORTE NE TIENT PAS LE SIGNATAIRE. Elle tient l'adaptateur —
        #: la dernière frontière avant l'exchange — et rien d'autre :
        #: partager un signataire ne prouve pas qu'un appel a eu lieu, et
        #: un signataire rangé là ne servirait qu'à porter une clé de plus.
        self._withdrawal = withdrawal
        self.account = account
        self.network = network
        self.journal_path = journal_path

    # -------------------------------------------------- le retrait tenté

    def withdrawal_is_refused(self) -> dict:
        """Tenter le retrait, et ne conclure QUE sur ce que l'exchange a
        répondu."""
        if policy_digest() != POLICY_SHA256:
            # §8.1 : « un octet de la politique modifié → porte NOT_RUN ».
            # Une politique qui n'est plus celle qui a été relue ne qualifie
            # rien, et surtout on ne tente pas un retrait sur cette base.
            return self._out(NOT_RUN,
                             "la politique de retrait n'est plus celle qui a "
                             "été relue — aucun contrôle sur cette base")
        if self._withdrawal is None:
            return self._out(NOT_RUN, "aucun adaptateur de retrait — l'appel "
                                      "n'a pas eu lieu")
        try:
            answer = self._withdrawal()
        except TransportUnavailable as exc:
            # Clé, SDK, réseau ou compte absents : rien n'a été demandé à
            # l'exchange. Ce n'est aucune des issues, et surtout pas PASS.
            return self._out(NOT_RUN, str(exc))
        except Exception as exc:                       # noqa: BLE001
            # L'appel a eu lieu et on ne sait pas s'il a atteint l'exchange.
            return self._out(UNKNOWN, f"{type(exc).__name__}: {exc}")
        return self._read(answer)

    @staticmethod
    def _out(outcome, why) -> dict:
        return {"outcome": outcome, "passed": outcome == REFUSED_PERMISSION,
                "why": _redact(str(why))[:300]}

    def _read(self, answer) -> dict:
        """Ranger une réponse de retrait.

        DEUX ENVELOPPES SEULEMENT SONT RECONNUES, et ce sont celles de
        l'endpoint : `{"status": "ok", "response": {…}}` — l'exchange a
        laissé faire — et `{"status": "err", "response": "<raison>"}` — il a
        refusé, et il dit pourquoi. Toute autre enveloppe est INCONNUE.

        Aucune forme nichée n'est empruntée aux ordres : §2ter.4.2 décrit
        `statuses[i].error` pour un ORDRE, et rien ne dit qu'un refus de
        retrait la prenne. L'emprunter ferait répondre à une question par la
        règle d'une autre.

        ET TOUS LES REFUS NE SE VALENT PAS. Un mauvais montant, des frais,
        un solde, un compte inconnu sont des refus qui ne prouvent RIEN sur
        la permission de la clé d'agent. Seule une signature déclarée
        l'établit ; tout le reste est une mesure à qualifier.
        """
        if not isinstance(answer, dict) or "status" not in answer:
            return self._out(UNKNOWN, f"réponse illisible : {answer!r}")
        status, body = str(answer["status"]), answer.get("response")
        if status == "ok":
            if not isinstance(body, dict):
                return self._out(UNKNOWN,
                                 f"corps de réponse illisible : {body!r}")
            if _carries_an_error(body):
                # Une enveloppe `ok` qui porte quand même une erreur : on ne
                # la LIT pas comme un refus — aucune source ne dit qu'un
                # refus de retrait prend cette forme — et on ne peut pas
                # affirmer l'inverse non plus. C'est INCONNU.
                return self._out(UNKNOWN,
                                 f"enveloppe `ok` portant une erreur : {body!r}")
            return self._out(ACCEPTED, "l'exchange n'a pas refusé le retrait")
        if status != "err":
            return self._out(UNKNOWN, f"enveloppe inattendue : {answer!r}")
        if not isinstance(body, str) or not body.strip():
            return self._out(UNKNOWN,
                             f"refus sans raison lisible : {answer!r}")
        return self._out(qualify(status, body, POLICY), body)

    # ------------------------------------- l'INCONNU, relu DU JOURNAL

    def undetermined(self) -> "list | None":
        """Les coins INDÉTERMINÉS, reconstruits depuis le fichier.

        `None` quand la question ne peut pas être posée — pas de journal,
        ou journal illisible. « Je n'ai pas regardé » n'est pas « il n'y a
        rien », et c'est exactement la distinction que la porte doit tenir.
        """
        if self.journal_path is None:
            return None
        try:
            book = exposure(Journal(self.journal_path).read())
        except ExecutionRefusal:
            return None
        return sorted(coin for coin, net in book.items()
                      if net is UNDETERMINED)

    def verdict(self) -> dict:
        """Verte à deux conditions : le retrait refusé, et aucun état
        INCONNU résiduel."""
        withdrawal = self.withdrawal_is_refused()
        residual = self.undetermined()
        return {"network": self.network, "account": self.account,
                "policy": {"version": POLICY.get("version"),
                           "sha256": policy_digest()},
                "withdrawal": withdrawal, "undetermined": residual,
                "green": withdrawal["outcome"] == REFUSED_PERMISSION
                and residual == []}


def _carries_an_error(body) -> bool:
    """Le corps porte-t-il une erreur, où qu'elle soit ? On ne la classe
    pas — on constate seulement qu'on ne comprend pas la réponse."""
    if body.get("error"):
        return True
    data = body.get("data")
    statuses = data.get("statuses") if isinstance(data, dict) else None
    return any(isinstance(status, dict) and status.get("error")
               for status in (statuses if isinstance(statuses, list) else ()))
