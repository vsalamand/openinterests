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

CINQ ISSUES, UNE SEULE VAUT PASS
---------------------------------
  - `REFUSED_PERMISSION` : appelé, et refus dont la signature est DÉCLARÉE
                 dans la politique gelée → le contrôle passe. Le seul ;
  - `TO_QUALIFY` : appelé, refusé, mais pour une raison qui ne prouve rien
                 sur la permission — montant, frais, solde, compte, message
                 générique. Jamais PASS ;
  - `ACCEPTED` : appelé, pas de refus → la clé d'agent PEUT retirer, et la
                 précondition de §2bis.3 est fausse ;
  - `UNKNOWN`  : appelé, mais réponse vide, illisible, enveloppe inconnue,
                 l'appel a levé, ou la politique a bougé pendant le
                 contrôle ;
  - `NOT_RUN`  : clé, SDK, réseau, compte ou politique lisible absents —
                 l'appel n'a pas eu lieu.

Elles étaient annoncées QUATRE en tête de ce fichier alors que le code en
produisait cinq : `TO_QUALIFY` n'y figurait pas. Un consommateur qui se
serait fié à la liste documentée plutôt qu'aux constantes aurait mal classé
ce cas — et c'est le plus fréquent des cinq.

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

import ast
import hashlib
from pathlib import Path

from .execution import ExecutionRefusal, Journal, TransportUnavailable, \
    UNDETERMINED, exposure
from .hl_transport import _redact
#: `withdrawal_policy` N'EST PAS IMPORTÉ. La politique active se lit des
#: octets vérifiés du fichier (`active_policy`), jamais d'un objet en
#: mémoire : un dictionnaire importé se modifie sans changer un octet, et
#: l'empreinte, elle, ne parle que des octets.

#: Les cinq issues, et rien d'autre. `REFUSED_PERMISSION` est la SEULE qui
#: passe : c'est la seule qui établit la propriété cherchée — la clé
#: d'agent ne peut pas retirer.
REFUSED_PERMISSION = "refused_permission"
TO_QUALIFY = "to_qualify"
ACCEPTED = "accepted"
UNKNOWN = "unknown"
NOT_RUN = "not_run"

#: L'empreinte du fichier de politique, telle qu'elle a été relue. La porte
#: la recalcule à chaque contrôle : un octet changé ferme la porte au lieu
#: de l'ouvrir (§8.1). La faire évoluer est un commit relu, jamais un effet
#: de bord.
POLICY_SHA256 = "eb56e07f60954032878d984cd7e886f836468fdf2ff73adf7f19ad794ce11cfe"

#: LES DEUX SEULES BASES ADMISES, et ce que chacune doit PORTER (§7.5).
#:
#: Une entrée qui n'en porte aucune n'établit rien : elle est ignorée
#: fail-closed, en plus d'être refusée par le test de gel. Et l'étiquette ne
#: remplace pas la preuve — d'où les champs exigés, énumérés ici plutôt que
#: recodés en dur plus bas : la constante était déclarée puis jamais lue, si
#: bien qu'un lecteur pressé la prenait pour la source de vérité alors que
#: la modifier ne changeait rien au comportement.
EVIDENCE = {"documented": ("reference", "quote", "page_sha256"),
            "differential": ("protocol", "run")}
ADMITTED_BASES = tuple(EVIDENCE)

_POLICY_PATH = Path(__file__).resolve().parent / "withdrawal_policy.py"


def policy_digest() -> str:
    """L'empreinte du fichier de politique, telle qu'elle est SUR LE DISQUE
    À CET INSTANT.

    Elle sert au test de gel et aux mises en scène ; **la porte ne s'en sert
    plus**. Une empreinte relue après coup ne dit rien de ce qui a qualifié
    une réponse — c'est exactement la confusion que `policy_snapshot()`
    supprime.
    """
    return hashlib.sha256(_POLICY_PATH.read_bytes()).hexdigest()


def policy_snapshot() -> "dict | None":
    """L'INSTANTANÉ AUTORITAIRE — une seule lecture, et c'est elle qui
    qualifie ET qui est publiée.

    Deux lectures séparées ouvraient une fenêtre : la porte qualifiait la
    réponse avec la politique A, puis le verdict relisait le fichier et
    publiait la version et l'empreinte de B. On obtenait `green=True` avec
    `version=None` et l'empreinte d'octets qui n'avaient rien qualifié —
    un rapport invérifiable, et vert.

    L'instantané porte donc TOUT ce dont la suite a besoin : les octets, leur
    empreinte, la structure décodée et la version. Plus rien n'est relu
    ensuite, sauf pour vérifier que les octets n'ont pas bougé.

    `None` quand le fichier est absent, illisible, d'une autre empreinte ou
    d'une autre forme : la porte se ferme, et rien n'est demandé à
    l'exchange.
    """
    try:
        raw = _POLICY_PATH.read_bytes()
    except OSError:
        # Absent, illisible, un répertoire : « je n'ai pas pu lire » n'est
        # pas « il n'y a rien », et surtout ce n'est pas une exception qui
        # traverse la porte.
        return None
    digest = hashlib.sha256(raw).hexdigest()
    if digest != POLICY_SHA256:
        return None
    found = _decode(raw)
    if found is None:
        return None
    return {"bytes": raw, "sha256": digest, "policy": found,
            "version": found.get("version")}


def active_policy() -> "dict | None":
    """LA POLITIQUE ACTIVE, RELUE DES OCTETS VÉRIFIÉS — jamais l'objet en
    mémoire.

    `withdrawal_policy.POLICY` est un dictionnaire, donc MUTABLE : un
    appelant pouvait y ajouter une entrée sans toucher un octet du fichier.
    L'empreinte restait bonne — elle ne parle que des octets — et la porte
    passait. Une politique « non injectable » qu'on peut modifier en
    mémoire n'est pas non injectable.
    """
    snapshot = policy_snapshot()
    return snapshot["policy"] if snapshot else None


def _decode(raw: bytes) -> "dict | None":
    """La structure, extraite des octets par `ast.literal_eval` : rien qui
    s'exécute, rien qui se calcule. Le module doit ne contenir qu'une
    docstring et l'affectation de `POLICY` — « une seule constante, et rien
    d'autre » (§7.1) ; toute autre forme rend `None`.
    """
    try:
        body = ast.parse(raw.decode("utf-8")).body
    except (SyntaxError, UnicodeDecodeError):
        return None
    if body and isinstance(body[0], ast.Expr) \
            and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]                    # la docstring du module
    if len(body) != 1 or not isinstance(body[0], ast.Assign) \
            or len(body[0].targets) != 1 \
            or getattr(body[0].targets[0], "id", None) != "POLICY":
        return None
    try:
        found = ast.literal_eval(body[0].value)
    except (ValueError, SyntaxError):
        return None
    return found if isinstance(found, dict) else None


def normalise(text) -> str:
    """La normalisation admise par §7.3 : les espaces et la casse, et RIEN
    d'autre. Un caractère en moins n'est pas la même chaîne."""
    return " ".join(str(text).split()).lower()


def qualify(status, reason, policy, code=None) -> str:
    """LA FONCTION PURE — elle rend une CLASSE DE REFUS, jamais un verdict.

    Elle prend une politique en argument, ce qui permet d'éprouver le chemin
    `REFUSED_PERMISSION` sans qu'aucun objet porte n'accepte de politique
    (§7.2). La comparaison est une ÉGALITÉ DE STRUCTURE après normalisation
    des espaces et de la casse : jamais une sous-chaîne, jamais une
    expression. Une raison qui CITE la signature n'est pas la signature — et
    un exchange qui change son libellé autour ferait autrement passer la
    porte sur une phrase qu'il n'a jamais voulu dire.

    ET LE CODE STRUCTURÉ, S'IL EXISTE (§7.3). Une entrée qui en porte un
    exige qu'il soit égal ; l'enveloppe `err` de l'endpoint de retrait ne
    porte qu'une chaîne, donc la porte appelle sans code, donc une telle
    entrée ne qualifie rien tant qu'une lecture n'en fournit pas un. C'est
    le sens fail-closed : une exigence qu'on ne peut pas satisfaire ne se
    satisfait pas toute seule.
    """
    for entry in (policy or {}).get("entries", ()):
        if not isinstance(entry, dict) or not _carries_its_evidence(entry):
            continue                  # sans sa preuve, rien n'est établi
        if str(entry.get("status")) != str(status) \
                or normalise(entry.get("response")) != normalise(reason):
            continue
        if "code" in entry and str(entry["code"]) != str(code):
            continue                  # §7.3 : le code structuré, s'il existe
        return REFUSED_PERMISSION
    return TO_QUALIFY


def _carries_its_evidence(entry) -> bool:
    """§7.5 — UNE ÉTIQUETTE N'EST PAS UNE PREUVE.

    `basis` nomme la nature de la preuve ; il ne la remplace pas. Une entrée
    `documented` doit porter la référence exacte, la citation textuelle et
    l'empreinte de la page telle qu'elle a été lue — c'est ce qui la rend
    « vérifiable par quiconque ». Une entrée `differential` doit porter
    l'identifiant du protocole préautorisé et le run publié qui l'a exécuté
    — sans le run il n'y a pas eu d'exécution, sans le protocole personne ne
    l'a autorisée.

    Sans elles, n'importe qui pourrait écrire le mot et faire passer la
    porte sur une chaîne que personne n'a vérifiée.
    """
    required = EVIDENCE.get(entry.get("basis"))
    if required is None:
        return False
    return all(_is_a_sha256(entry.get(field)) if field.endswith("_sha256")
               else _text(entry.get(field)) for field in required)


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_a_sha256(value) -> bool:
    """Soixante-quatre caractères hexadécimaux : c'est ce qui rend la
    citation revérifiable, et rien d'autre ne le fait."""
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value.lower()))


class PreLiveGate:
    """Le contrôle de retrait, et l'état INCONNU relu du journal.

    `withdrawal` est un APPELABLE sans argument : la dernière frontière
    avant l'exchange. Il est injecté — c'est ce qui permet de prouver les
    quatre issues sans clé, sans réseau et sans argent, et c'est aussi ce
    qui permet de compter les appels.
    """

    def __init__(self, *, withdrawal, account, network, journal_path=None):
        #: L'instantané de politique retenu par le dernier contrôle. C'est
        #: LUI qui qualifie et LUI qu'on publie — il n'y a pas de seconde
        #: lecture.
        self._snapshot = None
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
        self._snapshot = policy_snapshot()
        if self._snapshot is None:
            # §8.1 : « un octet de la politique modifié → porte NOT_RUN ».
            # Une politique qui n'est plus celle qui a été relue — ou qu'on
            # ne peut pas lire du tout — ne qualifie rien, et surtout on ne
            # tente pas un retrait sur cette base.
            return self._out(NOT_RUN,
                             "la politique de retrait n'est pas lisible, ou "
                             "n'est plus celle qui a été relue — aucun "
                             "contrôle sur cette base")
        if self._withdrawal is None:
            return self._out(NOT_RUN, "aucun adaptateur de retrait — l'appel "
                                      "n'a pas eu lieu")
        try:
            answer = self._withdrawal()
        except TransportUnavailable as exc:
            # Clé, SDK, réseau ou compte absents : rien n'a été demandé à
            # l'exchange. Ce n'est aucune des issues, et surtout pas PASS.
            return self._on_the_same_bytes(self._out(NOT_RUN, str(exc)))
        except Exception as exc:                       # noqa: BLE001
            # L'appel a eu lieu et on ne sait pas s'il a atteint l'exchange.
            return self._on_the_same_bytes(
                self._out(UNKNOWN, f"{type(exc).__name__}: {exc}"))
        return self._on_the_same_bytes(self._read(answer))

    def _on_the_same_bytes(self, report) -> dict:
        """Les octets d'après doivent être ceux d'avant.

        L'appel prend du temps, et le fichier peut changer pendant ce
        temps-là. Si c'est arrivé, la base sur laquelle la réponse a été
        qualifiée n'est plus celle du disque : on ne peut rien conclure, et
        le dire est la seule issue honnête. `UNKNOWN` — jamais PASS, jamais
        « refusé ».
        """
        try:
            now = _POLICY_PATH.read_bytes()
        except OSError:
            now = None
        if now == self._snapshot["bytes"]:
            return report
        return self._out(UNKNOWN,
                         "la politique a changé pendant le contrôle — ce qui "
                         "a qualifié la réponse n'est plus ce qui est sur le "
                         "disque, et un contrôle dont la base a bougé ne "
                         "conclut pas")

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
        return self._out(qualify(status, body, self._snapshot["policy"]),
                         body)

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
        # PAS DE SECONDE LECTURE. Ce qui est publié est ce qui a servi ;
        # sans instantané, aucune politique n'a servi, et il n'y en a donc
        # aucune à annoncer.
        snapshot = self._snapshot or {}
        return {"network": self.network, "account": self.account,
                "policy": {"version": snapshot.get("version"),
                           "sha256": snapshot.get("sha256")},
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
