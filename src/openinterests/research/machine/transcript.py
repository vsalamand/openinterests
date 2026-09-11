"""L'ENREGISTREUR DE TENTATIVE — le témoin, et ce qu'il refuse d'écrire.

`MACHINE-V2.md` §2ter.5 ; contrat de preuve L3 v1.2 + addendum 1.3, tranche
**L3-2** (§9.2) : schéma fermé §3, ancrage §4, règle de retrait §6.2.

POURQUOI CE MODULE EXISTE
--------------------------
La tranche précédente a RETIRÉ la moitié « preuve » du runner de sonde
plutôt que de la réparer : un validateur de dictionnaires valide ce que
l'appelant a bien voulu écrire — il vérifie une rédaction, il ne mesure
rien. La seule source qui puisse porter une preuve est un répertoire de
tentative écrit par un enregistreur posé SUR LES VERBES DU TRANSPORT, là
où les faits d'exchange passent réellement (§4.4).

D'où la forme : l'enregistreur enveloppe les quatre verbes et l'adaptateur
de retrait PAR INJECTION — `execution.py`, `hl_transport.py` et
`safety.py` restent gelés octet pour octet (§9). Lui seul écrit des lignes
d'origine `exchange`.

CE QU'IL TIENT
--------------
1. le schéma est FERMÉ : sept `kind`, une provenance par `kind`, aucun
   champ hors table, aucun booléen hors `reduce_only` d'une intention,
   aucun nom de prédicat en entrée ;
2. la chaîne se relit : `seq` depuis 0, `prev_sha256` de la ligne
   précédente, `genesis` pour la première ;
3. l'incarnation est TIRÉE, jamais fournie ;
4. la règle §6.2 : ce qui passe malgré une panne d'écriture, ce qui ne
   part pas, et ce qui arrive après la première panne ;
5. un redémarrage ne lave rien, et **une réponse n'est pas une
   conclusion**.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import time
from pathlib import Path

from .execution import (STATUS_ABSENT, STATUS_CLASSES, STATUS_UNCLASSIFIED,
                        ExecutionRefusal, write_durably)

SCHEMA = 1

#: Les sept événements de la table 3.2, et leur PROVENANCE. Une ligne
#: `answer` d'origine locale serait une mesure fabriquée par le processus ;
#: une ligne `plan` d'origine exchange serait une intention dictée par
#: l'exchange.
KINDS = {"genesis": "local", "incarnation": "local", "plan": "local",
         "call": "local", "discard": "local",
         "answer": "exchange", "no_answer": "exchange"}

#: LES NEUF VERBES ADMIS (§3.2, tel que l'addendum 1.4 le fixe). Un verbe
#: hors table est un appel que personne n'a spécifié, donc un appel qu'on ne
#: sait pas lire.
#:
#: `metaAndAssetCtxs` est entré parce que la table de huit rendait la spec
#: INEXÉCUTABLE : elle exige un prix de marque LU pour dimensionner une
#: intention, et aucun des huit ne rend un prix — la lecture validée du
#: noyau jette `px`, et `clearinghouseState` ne porte un prix d'entrée que
#: s'il existe déjà une position, ce que la borne §5.1 interdit. Un pilote
#: qui pose un ordre ne pouvait donc pas témoigner le prix dont il se sert.
#: La table reste FERMÉE : neuf, et un dixième exigerait un addendum de
#: plus.
VERBS = ("place", "cancel", "orderStatus", "openOrders",
         "clearinghouseState", "userFills", "userFillsByTime",
         "metaAndAssetCtxs", "withdraw",
         # ADDENDUM 1.6 — deux lectures PUBLIQUES, table fermée à onze.
         # Sur un compte unifié, `withdrawable` vaut zéro alors que le
         # collatéral existe : la condition de §7.4 devient insatisfiable.
         "userAbstraction", "userRole")

#: Les deux frontières de capture admises (§3.2, limite 2.3).
CAPTURES = ("sdk_decoded", "http_bytes")

#: §6.2, « ce qui passe malgré la rupture » — annulation et lectures. Elles
#: servent la mise à plat L2, et L2 n'a besoin d'aucune ligne de transcript
#: pour s'exécuter. Les bloquer transformerait une panne de TÉMOIN en
#: exposition maintenue.
REDUCING = ("cancel", "orderStatus", "openOrders", "clearinghouseState",
            "userFills", "userFillsByTime",
            # ADDENDUM 1.6 §2.1 — aucun risque ajouté, donc elles passent
            # malgré la rupture : les bloquer ferait d'une panne de témoin
            # un refus de savoir dans quel mode on est.
            "userAbstraction", "userRole")

#: §3.4 — les noms de prédicats et de classes interdits EN ENTRÉE. Écrire
#: un prédicat, c'est le DÉCLARER au lieu de le dériver.
FORBIDDEN = ("partial", "total", "concurrent", "block", "residual_unknown",
             "concluded_before", "ack", "cancel", "status", "latency_s",
             "first_seen_at", "terminal_oids", "oids", "fills")

#: LES STATUTS INDÉTERMINÉS SONT DÉRIVÉS DE LA TABLE GELÉE, jamais recopiés.
#: `unknownOid` est `STATUS_ABSENT` — « ordre absent » n'est pas « ordre qui
#: n'a jamais existé ». Une seconde copie de cette vérité divergerait le
#: jour où la table bouge, et c'est la classe de défaut de ce projet.
INDETERMINATE = tuple(sorted(
    raw for raw, klass in STATUS_CLASSES.items()
    if klass in (STATUS_ABSENT, STATUS_UNCLASSIFIED)))

#: §3.1 — les champs communs à toute ligne.
COMMON = ("seq", "incarnation", "t_mono", "t_wall", "journal_len",
          "journal_sha", "prev_sha256", "origin", "kind")

#: §3.2 — les champs propres à chaque `kind`. Le schéma est FERMÉ : la
#: réunion de `COMMON` et de la ligne correspondante est l'ensemble EXACT
#: des clés admises, donc une clé inconnue est refusée sans qu'on ait à
#: nommer chaque mot interdit.
OWN = {
    "genesis": ("schema", "code_sha256", "plan_sha256", "policy_sha256",
                "network", "account", "run", "attempt"),
    "incarnation": (),
    "plan": ("scenario", "intentions"),
    "call": ("verb", "arguments"),
    "discard": ("call_seq",),
    "answer": ("call_seq", "capture", "body", "body_sha256"),
    "no_answer": ("call_seq", "exception", "text"),
}

#: `nonce` n'est signé QUE pour les verbes qui signent (§3.2, « nonce signé
#: le cas échéant ») : il est admis, il n'est pas exigé.
OPTIONAL = {"call": ("nonce",)}


def digest_of(line) -> str:
    """L'empreinte d'une ligne, sur sa forme canonique."""
    return hashlib.sha256(
        json.dumps(line, sort_keys=True, ensure_ascii=False)
        .encode("utf-8")).hexdigest()


# ============================================================================
# LE SCHÉMA EST FERMÉ — un champ en trop refuse l'écriture
# ============================================================================

def _forbidden_key(value):
    """Le premier nom de prédicat rencontré, à n'importe quelle profondeur.

    En profondeur, parce qu'un prédicat glissé dans `arguments` fait dire
    au transcript la conclusion qu'on voulait en tirer aussi sûrement qu'à
    sa racine. Ce sont les CLÉS qui sont interdites, jamais les valeurs :
    `verb: "cancel"` est un verbe de la table, pas une conclusion.
    """
    if isinstance(value, dict):
        for key, sub in value.items():
            if key in FORBIDDEN:
                return key
            found = _forbidden_key(sub)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for sub in value:
            found = _forbidden_key(sub)
            if found is not None:
                return found
    return None


def _stray_boolean(value, *, intention=False):
    """La première clé booléenne inadmissible (§3.1).

    Un booléen est une conclusion déguisée en donnée. Le seul admis est le
    `reduce_only` d'une intention — sans lui, une clôture ne se distingue
    pas d'une ouverture. Il n'est admis QUE là : `intention` n'est vrai que
    pour les éléments d'`intentions` d'une ligne `plan`.
    """
    if isinstance(value, dict):
        for key, sub in value.items():
            if isinstance(sub, bool):
                if intention and key == "reduce_only":
                    continue
                return key
            found = _stray_boolean(sub)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for sub in value:
            found = _stray_boolean(sub, intention=intention)
            if found is not None:
                return found
    elif isinstance(value, bool):
        return "(valeur nue)"
    return None


def _validate(kind, line) -> None:
    """Refuse une ligne que le schéma n'admet pas. Le refus est STRUCTUREL."""
    if kind not in KINDS:
        raise ExecutionRefusal(f"`kind` hors table : {kind!r}")
    admitted = set(COMMON) | set(OWN[kind]) | set(OPTIONAL.get(kind, ()))
    unknown = sorted(set(line) - admitted)
    if unknown:
        raise ExecutionRefusal(
            f"champ hors table sur une ligne `{kind}` : {unknown}")
    missing = sorted((set(COMMON) | set(OWN[kind])) - set(line))
    if missing:
        raise ExecutionRefusal(
            f"champ de la table absent sur une ligne `{kind}` : {missing}")
    if line["origin"] != KINDS[kind]:
        raise ExecutionRefusal(
            f"provenance `{line['origin']}` pour un `{kind}` : la table 3.2 "
            f"en déclare une seule, `{KINDS[kind]}`")
    if kind == "call" and line["verb"] not in VERBS:
        raise ExecutionRefusal(f"verbe hors table : {line['verb']!r}")
    if kind == "answer" and line["capture"] not in CAPTURES:
        raise ExecutionRefusal(
            f"capture hors table : {line['capture']!r} ; §3.2 en déclare "
            f"deux, {CAPTURES}")
    if KINDS[kind] != "local":
        # UNE LIGNE EXCHANGE NE SE POLICE PAS. Son `body` est ce que
        # l'exchange a dit ; y interdire un booléen ou un nom de prédicat
        # reviendrait à refuser d'enregistrer une réponse parce qu'elle
        # nous déplaît. Ce qui est vérifié d'elle est ailleurs : que son
        # corps EST la capture déclarée (§3.4), et qu'elle a sa question.
        return
    name = _forbidden_key({k: v for k, v in line.items() if k not in COMMON})
    if name is not None:
        raise ExecutionRefusal(
            f"nom de prédicat en entrée : {name!r} — un prédicat se dérive "
            f"de lignes, il ne se déclare pas (§3.4)")
    for key, value in line.items():
        if key in COMMON:
            continue
        found = (_stray_boolean(value, intention=True)
                 if kind == "plan" and key == "intentions"
                 else _stray_boolean(value))
        if found is not None:
            raise ExecutionRefusal(
                f"booléen hors `reduce_only` d'une intention : {found!r} "
                f"(§3.1)")


# ============================================================================
# UNE RÉPONSE N'EST PAS UNE CONCLUSION
# ============================================================================

def _body_concludes(body) -> bool:
    """Le corps d'une réponse dit-il quelque chose qu'on sache lire ?

    §6.1 nomme les résultats négatifs ou indéterminés : réponse vide,
    enveloppe inconnue, `unknownOid`, dictionnaire d'erreur du SDK. Aucun
    d'eux ne referme la question posée par le `call`.
    """
    if body is None or body == {} or body == [] or body == "":
        return False                      # réponse vide
    if isinstance(body, list):
        return True                       # une liste de fills lue est lue
    if not isinstance(body, dict):
        return False                      # corps illisible
    status = body.get("status")
    if status is None:
        return False                      # enveloppe inconnue
    if str(status) in INDETERMINATE:
        return False                      # `unknownOid` : INDÉTERMINÉ
    if str(status) != "ok":
        return False                      # enveloppe inattendue, ou erreur
    inner = body.get("response")
    if inner is None:
        return True
    if not isinstance(inner, dict):
        return False
    data = inner.get("data")
    if data is None:
        return True
    if not isinstance(data, dict):
        return False
    statuses = data.get("statuses")
    if statuses is None:
        return True
    if not isinstance(statuses, list) or len(statuses) != 1:
        # Un verbe, un ordre, un statut. Zéro n'accuse rien ; deux ne
        # disent pas lequel des deux est le nôtre — la lecture gelée dit
        # la même chose, et pour la même raison.
        return False
    one = statuses[0]
    return not (isinstance(one, dict) and one.get("error"))


def conclusive(line) -> bool:
    """Cette ligne `answer` RÉCONCILIE-T-ELLE son `call` ?

    Une ligne `answer` atteste qu'une réponse est ARRIVÉE ; elle n'atteste
    pas qu'on sait ce qu'elle dit. Rouvrir une exposition sur sa seule
    présence traiterait la FORME d'une preuve pour la preuve.

    Trois conditions, et les trois sont fermées : la capture est l'une des
    deux déclarées ; le corps EST la capture déclarée, ce que son empreinte
    atteste (§3.4) ; et le corps conclut.
    """
    if not isinstance(line, dict) or line.get("kind") != "answer":
        return False
    if line.get("capture") not in CAPTURES:
        return False
    if line.get("body_sha256") != digest_of(line.get("body")):
        return False
    return _body_concludes(line.get("body"))


# ============================================================================
# LE LECTEUR — il ne fait confiance à rien, et surtout pas au fichier
# ============================================================================

def _chain_holds(lines) -> bool:
    """La chaîne se relit-elle, maillon à maillon ?

    C'est ce qui rend une troncature ou une insertion détectables sans
    faire confiance à personne.
    """
    if not lines:
        return False
    first = lines[0]
    if first.get("kind") != "genesis" or first.get("seq") != 0:
        return False
    if first.get("prev_sha256") != "genesis":
        return False
    for index, line in enumerate(lines):
        if not isinstance(line, dict):
            return False
        if line.get("seq") != index:
            return False
        if KINDS.get(line.get("kind")) != line.get("origin"):
            return False
        if index and line.get("prev_sha256") != digest_of(lines[index - 1]):
            return False
    return True


def read(path) -> dict:
    """Relit un transcript et rend ce qu'on peut en dire, rien de plus.

    Une ligne tronquée en fin de fichier est un FAIT, pas une erreur à
    corriger (§6.2) : la lecture s'arrête là et le dit.
    """
    lines, truncated = [], False
    raw = Path(path).read_text(encoding="utf-8").splitlines()
    for one in raw:
        if not one.strip():
            continue
        try:
            lines.append(json.loads(one))
        except ValueError:
            truncated = True
            break
    chain = (not truncated) and _chain_holds(lines)
    reconciled = {line["call_seq"] for line in lines
                  if line.get("kind") == "answer" and conclusive(line)}
    outstanding = [line for line in lines
                   if line.get("kind") == "call"
                   and line.get("seq") not in reconciled]
    return {"lines": lines, "truncated": truncated, "chain": chain,
            "outstanding": outstanding,
            "owed_reread": any(line.get("verb") == "withdraw"
                               for line in outstanding),
            "settled": chain and not outstanding and bool(lines)
            and conclusive(lines[-1])}


# ============================================================================
# L'ENREGISTREUR
# ============================================================================

class Recorder:
    """Le témoin. Il n'est JAMAIS une condition de la neutralisation."""

    def __init__(self, *, directory, code_sha256, plan_sha256, policy_sha256,
                 network, account, run, attempt, journal=None):
        self.directory = Path(directory)
        self.path = self.directory / "transcript.jsonl"
        if self.path.exists():
            # Un genesis s'écrit UNE fois. Un second sur le même fichier
            # ferait deux origines pour une chaîne : c'est `reopen` qu'il
            # faut, et lui écrit une ligne `incarnation`.
            raise ExecutionRefusal(
                f"un transcript existe déjà en {self.path} ; un redémarrage "
                f"passe par `Recorder.reopen`, jamais par un second genesis")
        self.journal = Path(journal) if journal is not None else None
        # §3.1 — 128 bits TIRÉS à l'ouverture, jamais fournis par un
        # appelant. Un appelant qui la fournirait pourrait faire passer
        # deux processus pour un seul, et une horloge monotone d'avant le
        # redémarrage pour une mesure d'après.
        self.incarnation = secrets.token_hex(16)
        self.broken = False
        self.owed_reread = False
        self._frozen = False
        self._gate = True            # un enregistreur neuf n'hérite de rien
        self._seq = 0
        self._last = None
        self._lines = []
        self._write("genesis", {
            "schema": SCHEMA, "code_sha256": code_sha256,
            "plan_sha256": plan_sha256, "policy_sha256": policy_sha256,
            "network": network, "account": account, "run": run,
            "attempt": attempt})

    # -- ouverture d'une incarnation nouvelle sur un transcript existant ----

    @classmethod
    def reopen(cls, path):
        """UN REDÉMARRAGE NE LAVE RIEN.

        C'est la tentation la plus naturelle du lot : un processus qui
        repart avec une incarnation neuve repart avec un enregistreur neuf,
        donc « non brisé », donc autorisé à rouvrir. Une panne de traçage
        deviendrait alors un SUCCÈS CERTAIN — il suffirait de redémarrer
        pour effacer le témoin.

        La porte ne s'ouvre donc que sur une PREUVE, et la preuve est
        étroite : la chaîne se relit, aucun `call` n'est resté sans réponse
        concluante, et la dernière ligne EST cette réponse concluante.

        Pourquoi la dernière ligne, et pas seulement « aucun appel en
        suspens » : un transcript qui s'arrête sur une ligne locale ne
        distingue pas « le processus s'est arrêté sans rien tenter » de
        « il a tenté et n'a pas pu écrire ». Les deux laissent le même
        fichier. Indiscernables, donc refusés — « je ne peux pas relire ce
        qui s'est passé » n'est pas « il ne s'est rien passé ».
        """
        neuf = object.__new__(cls)
        neuf.path = Path(path)
        neuf.directory = neuf.path.parent
        neuf.journal = None
        neuf.incarnation = secrets.token_hex(16)
        neuf.broken = False
        state = read(neuf.path)
        neuf._lines = list(state["lines"])
        neuf._gate = state["settled"]
        neuf.owed_reread = state["owed_reread"]
        if not state["chain"]:
            # §6.2 — le transcript brisé reste IMMUABLE : jamais rouvert en
            # écriture, ni complété, ni réparé. On ne lui ajoute donc même
            # pas sa ligne `incarnation`.
            neuf._frozen = True
            neuf._gate = False
            neuf._seq = len(neuf._lines)
            neuf._last = None
            return neuf
        neuf._frozen = False
        neuf._seq = neuf._lines[-1]["seq"] + 1
        neuf._last = neuf._lines[-1]
        # §3.3 — un redémarrage est une ligne `incarnation` dont la valeur
        # diffère de toutes les précédentes. Il ne se DÉCLARE pas.
        neuf._write("incarnation", {})
        return neuf

    # -- l'écriture ---------------------------------------------------------

    def _journal_prefix(self):
        """Longueur et empreinte du préfixe EXACT du journal L1 (§3.1)."""
        if self.journal is not None and self.journal.exists():
            raw = self.journal.read_bytes()
            return len(raw), hashlib.sha256(raw).hexdigest()
        return 0, hashlib.sha256(b"").hexdigest()

    def _write(self, kind, own):
        """Rend la ligne écrite durablement, ou `None` si elle ne l'a pas été.

        `None` n'est pas un détail de style : une ligne qui n'a pas atteint
        le disque n'existe pas, et l'appelant doit pouvoir agir sur ce fait
        sans lire un message.
        """
        if self._frozen:
            return None
        journal_len, journal_sha = self._journal_prefix()
        line = {"seq": self._seq, "incarnation": self.incarnation,
                "t_mono": time.monotonic(), "t_wall": time.time(),
                "journal_len": journal_len, "journal_sha": journal_sha,
                "prev_sha256": ("genesis" if self._last is None
                                else digest_of(self._last)),
                "origin": KINDS[kind], "kind": kind, **own}
        _validate(kind, line)
        try:
            write_durably(self.path,
                          json.dumps(line, ensure_ascii=False) + "\n",
                          append=True)
        except OSError:
            # §6.2 — après la première écriture impossible, l'enregistreur
            # se déclare BRISÉ pour le reste de son incarnation. Avaler
            # l'échec ferait disparaître le témoin en silence, et tout
            # continuerait comme si de rien n'était.
            self.broken = True
            return None
        self._seq += 1
        self._last = line
        self._lines.append(line)
        return line

    def _still_writes(self) -> bool:
        """Le disque répond-il ENCORE ?

        La sonde s'écrit à côté du transcript, jamais dedans : une ligne
        qui ne serait pas de la table 3.2 salirait la chaîne pour répondre
        à une question qui n'est pas un événement.
        """
        if self.broken or self._frozen:
            return False
        try:
            write_durably(self.directory / "durability-probe",
                          f"{self.incarnation}\n")
        except OSError:
            self.broken = True
            return False
        return True

    # -- les événements -----------------------------------------------------

    def plan_line(self, scenario, intentions):
        return self._write("plan", {"scenario": scenario,
                                    "intentions": intentions})

    def call(self, verb, arguments, **extra):
        return self._write("call", {"verb": verb, "arguments": arguments,
                                    **extra})

    def discard(self, call_seq):
        return self._write("discard", {"call_seq": call_seq})

    def _require_question(self, call_seq) -> None:
        """Une réponse sans question n'atteste rien (§6.2).

        La question doit être un `call` de `seq` INFÉRIEUR et de la MÊME
        incarnation : une réponse rattachée à l'appel d'un autre processus
        comparerait deux horloges sans rapport.
        """
        for line in self._lines:
            if (line.get("kind") == "call" and line.get("seq") == call_seq
                    and line.get("incarnation") == self.incarnation
                    and line.get("seq") < self._seq):
                return
        raise ExecutionRefusal(
            f"réponse sans sa question : aucun `call` de seq {call_seq} dans "
            f"cette incarnation — transcript refusé en bloc (§6.2)")

    def answer(self, *, call_seq, capture, body):
        self._require_question(call_seq)
        return self._write("answer", {"call_seq": call_seq,
                                      "capture": capture, "body": body,
                                      "body_sha256": digest_of(body)})

    def no_answer(self, *, call_seq, exception, text):
        self._require_question(call_seq)
        return self._write("no_answer", {"call_seq": call_seq,
                                         "exception": exception,
                                         "text": text})

    # -- la porte §6.2 ------------------------------------------------------

    def may_call(self, verb, *, reduce_only=False) -> bool:
        """Ce verbe peut-il partir ?

        §6.2, et les trois parties sont fermées. Ce qui RÉDUIT le risque
        passe toujours : annulation, lectures, sortie reduce-only. Ce qui
        AJOUTE du risque — une ouverture non reduce-only, un retrait — ne
        part que si l'enregistreur peut encore écrire et si la porte n'est
        pas fermée par ce qu'un redémarrage a relu.
        """
        if verb not in VERBS:
            raise ExecutionRefusal(f"verbe hors table : {verb!r}")
        if verb in REDUCING or (verb == "place" and reduce_only):
            return True
        return self._gate and self._still_writes()

    def withdrawal(self, attempt) -> dict:
        """§6.2 — un retrait ne part JAMAIS sans sa trace.

        `withdraw` est exclu explicitement de l'exception : ce n'est ni une
        lecture ni une neutralisation de position, c'est un mouvement de
        fonds. L'ordre des faits EST la garantie — la ligne `call` est
        écrite durablement, PUIS l'appel est émis, PUIS la réponse est
        écrite. Une trace posée après coup ne prouve rien d'un appel déjà
        parti.
        """
        if self.broken or self._frozen or not self._gate:
            return {"outcome": "not_run", "body": None,
                    "why": "traçage impossible : l'enregistreur ne peut pas "
                           "attester ce retrait",
                    "reread_required": False}
        asked = self._write("call", {"verb": "withdraw", "arguments": {}})
        if asked is None:
            # Première ligne du tableau 6.2 : aucun appel n'a lieu, l'issue
            # est NOT_RUN, jamais UNKNOWN, jamais PASS.
            return {"outcome": "not_run", "body": None,
                    "why": "traçage impossible : la ligne `call withdraw` "
                           "n'a pas pu être écrite durablement",
                    "reread_required": False}
        try:
            body = attempt()
        except Exception as exc:                       # noqa: BLE001
            # §3.2 — une observation INDÉTERMINÉE s'écrit `no_answer`, et
            # l'exception CONTINUE SA ROUTE. Le témoin note ce qu'il a vu ;
            # il ne décide pas de ce que l'appelant doit en conclure. Une
            # clé absente et un timeout ne sont pas la même issue, et c'est
            # la porte qui tient cette distinction, pas l'enregistreur.
            self.no_answer(call_seq=asked["seq"],
                           exception=type(exc).__name__, text=str(exc)[:300])
            raise
        answered = self._write("answer", {"call_seq": asked["seq"],
                                          "capture": "sdk_decoded",
                                          "body": body,
                                          "body_sha256": digest_of(body)})
        if answered is None:
            # Seconde ligne : l'appel est POSSIBLEMENT parti et sa réponse
            # n'a pas pu s'écrire. Relecture obligatoire du solde ; aucun
            # nouvel appel automatique — un second retrait est une décision
            # de Vincent, dans le plan externe.
            self.owed_reread = True
            return {"outcome": "unknown", "body": None,
                    "why": "appel possiblement parti, réponse non écrite",
                    "reread_required": True}
        # `recorded`, ET PAS `accepted`. L'enregistreur atteste que l'aller
        # ET le retour sont écrits durablement ; il ne dit RIEN de ce que
        # l'exchange a répondu. Qualifier ce corps est le travail de la
        # porte, sur les règles §7 de la politique gelée — et `conclusive`
        # ne s'applique pas ici : elle répond à l'autre question, « un
        # redémarrage peut-il rouvrir ? », qui est fail-closed pour une
        # raison qui ne vaut pas là. Une seule fonction pour deux questions
        # serait la même vérité tenue sur deux surfaces.
        return {"outcome": "recorded", "why": "", "reread_required": False,
                "body": body}
