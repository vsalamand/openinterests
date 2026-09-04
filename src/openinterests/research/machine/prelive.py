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

#: Les quatre issues, et rien d'autre.
REFUSED = "refused"
ACCEPTED = "accepted"
UNKNOWN = "unknown"
NOT_RUN = "not_run"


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
        return {"outcome": outcome, "passed": outcome == REFUSED,
                "why": _redact(str(why))[:300]}

    def _read(self, answer) -> dict:
        """Ranger une réponse de retrait. Ce qui n'est pas un refus lisible
        n'est jamais un refus."""
        if not isinstance(answer, dict) or "status" not in answer:
            return self._out(UNKNOWN, f"réponse illisible : {answer!r}")
        body = answer.get("response")
        if str(answer["status"]) != "ok":
            # Enveloppe de refus : elle doit porter sa raison. Une
            # enveloppe vide ne dit pas POURQUOI, donc elle n'établit rien.
            if body:
                return self._out(REFUSED, body)
            return self._out(UNKNOWN, f"refus sans raison lisible : {answer!r}")
        if not isinstance(body, dict):
            return self._out(UNKNOWN, f"corps de réponse illisible : {body!r}")
        data = body.get("data")
        statuses = data.get("statuses") if isinstance(data, dict) else None
        for status in statuses if isinstance(statuses, list) else ():
            if isinstance(status, dict) and status.get("error"):
                return self._out(REFUSED, status["error"])
        # Lisible, et ce n'est pas un refus : l'exchange a laissé faire.
        return self._out(ACCEPTED, "l'exchange n'a pas refusé le retrait")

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
                "green": bool(withdrawal["passed"]) and residual == []}
