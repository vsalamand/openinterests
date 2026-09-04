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

from .execution import ExecutionRefusal, Journal, TransportUnavailable, \
    UNDETERMINED, exposure
from .hl_transport import _redact

#: Les cinq issues, et rien d'autre. `REFUSED_PERMISSION` est la SEULE qui
#: passe : c'est la seule qui établit la propriété cherchée — la clé
#: d'agent ne peut pas retirer.
REFUSED_PERMISSION = "refused_permission"
TO_QUALIFY = "to_qualify"
ACCEPTED = "accepted"
UNKNOWN = "unknown"
NOT_RUN = "not_run"

#: LES SIGNATURES QUI PROUVENT L'INTERDICTION — ET ELLE EST VIDE.
#:
#: La documentation dit seulement que les API wallets « servent uniquement
#: à signer » (§2bis.3) ; aucun code stable n'établit qu'un retrait par la
#: clé d'agent est refusé POUR CETTE RAISON. Remplir cette table au jugé
#: ferait passer la porte sur une chaîne que personne n'a documentée, et
#: ouvrirait le canary sur une propriété supposée.
#:
#: Tant qu'elle est vide, aucun refus n'ouvre la porte : le premier
#: résultat testnet est une MESURE À QUALIFIER. La forme admise sera revue
#: et gelée par une révision hashée avant qu'un run puisse passer.
PERMISSION_SIGNATURES: tuple = ()


class PreLiveGate:
    """Le contrôle de retrait, et l'état INCONNU relu du journal.

    `withdrawal` est un APPELABLE sans argument : la dernière frontière
    avant l'exchange. Il est injecté — c'est ce qui permet de prouver les
    quatre issues sans clé, sans réseau et sans argent, et c'est aussi ce
    qui permet de compter les appels.
    """

    def __init__(self, *, withdrawal, account, network, journal_path=None,
                 permission_signatures=PERMISSION_SIGNATURES):
        #: LA PORTE NE TIENT PAS LE SIGNATAIRE. Elle tient l'adaptateur —
        #: la dernière frontière avant l'exchange — et rien d'autre :
        #: partager un signataire ne prouve pas qu'un appel a eu lieu, et
        #: un signataire rangé là ne servirait qu'à porter une clé de plus.
        self._withdrawal = withdrawal
        self.account = account
        self.network = network
        self.journal_path = journal_path
        #: Injectable pour que le chemin PASS soit prouvable ; vide en
        #: production, et déclaré comme tel.
        self.permission_signatures = tuple(permission_signatures)

    # -------------------------------------------------- le retrait tenté

    def withdrawal_is_refused(self) -> dict:
        """Tenter le retrait, et ne conclure QUE sur ce que l'exchange a
        répondu."""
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
        if any(signature in body for signature in self.permission_signatures):
            return self._out(REFUSED_PERMISSION, body)
        return self._out(TO_QUALIFY, body)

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
