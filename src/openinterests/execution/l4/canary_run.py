"""PRÉPARER ET OUVRIR UN RUN DU CANARY — armé d'abord, ouvert par un tiers.

`MACHINE-V2.md` §2quater.2 points 3 à 4 et critères C1, C2, C3, C11 ;
brief `docs/tranches/2026-09-17-preparer-et-ouvrir-un-run.md`.

DEUX VERBES, ET LE DÉSARMEMENT ENTRE LES DEUX N'EST PAS ICI
------------------------------------------------------------
`preparer` écrit la première ligne du journal d'exécution — le coupe-
circuit armé (C11) — et le plan dans le journal d'acceptation. Le
désarmement est un acte d'opérateur, écrit par `scripts/machine/
probe_unblock.py` au nom du candidat et du run ; `ouvrir` ne fait que le
CONSTATER. Un runner qui pourrait lever son coupe-circuit n'en aurait pas.

OUVRIR, C'EST QUATRE PREUVES AVANT TOUT ORDRE
----------------------------------------------
Le GO nomme ce plan et ce code (C2) ; la porte de retrait rejouée rend un
refus de PERMISSION qualifié (C1) ; le solde lu est le solde attendu (C3) ;
les valeurs du run sont déclarées, datées (§2quater.2.3 *(e)*). Toute
autre issue réarme et arrête le run avant le premier ordre : un retrait
parti est une contradiction, une réponse illisible un inconnu, un refus
non qualifié une preuve absente.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il n'envoie aucun ordre, ne propose aucune intention et ne désarme rien.
"""
from __future__ import annotations

import hashlib
import math
import time
from datetime import datetime, timezone
from pathlib import Path

from ..execution import ExecutionRefusal, Executor, Journal, write_durably
from ..prelive import ACCEPTED, REFUSED_PERMISSION, UNKNOWN, PreLiveGate
from ..safety import Safety
from . import registry
from .canary_plan import empreinte, lire_go
from .canary_report import CONTREDIT, ETABLI, INCONNU, NON_ETABLI, constat
from .rendering import FORMAT_UTC

JOURNAL, ACCEPTATION = "execution.jsonl", "acceptation.jsonl"
INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"

#: L'ÉCART DE SOLDE QUE L'ARRONDI EXPLIQUE. `accountValue` est servi en
#: chaîne décimale ; au-delà d'un cent, l'écart n'est plus expliqué et vaut
#: contradiction avant tout ordre (§2quater.2.4).
TOLERANCE_USD = 0.01

#: Ce que la porte rejouée peut rendre, et la classe qu'en reçoit C1.
CLASSE_DE_LA_PORTE = {REFUSED_PERMISSION: ETABLI, ACCEPTED: CONTREDIT,
                      UNKNOWN: INCONNU}


def valeur_du_compte(transport) -> "float | None":
    """`marginSummary.accountValue`, lu par le seam du transport, ou rien."""
    try:
        etat = transport._info({"type": "clearinghouseState",
                                "user": transport.account_address})
        brut = etat["marginSummary"]["accountValue"]
        valeur = float(brut) if isinstance(brut, str) else None
    except Exception:                               # noqa: BLE001
        return None
    if valeur is None or not math.isfinite(valeur) or valeur < 0:
        return None
    return valeur


def segment(lignes, candidate) -> list:
    """LE SEGMENT DU RUN : son journal à partir de SON armement.

    Un canary peut PROLONGER le journal d'une campagne antérieure du même
    compte, pour que le noyau attribue à leurs identités les fills récents
    de cette campagne (les ignorer rendrait leur coin indéterminé, et la
    mise à plat garderait les stops). Les critères du canary — armé en
    tête, un désarmement à son nom, réarmé ; ordres du plan — se jugent sur
    ce segment seul. Vide si le run n'a jamais été armé."""
    debut = next((i for i, l in enumerate(lignes)
                  if l.get("event") == "block"
                  and l.get("candidate") == candidate), None)
    return [] if debut is None else lignes[debut:]


class CanaryRun:
    """Un run, son répertoire hors de l'arbre git, ses deux journaux."""

    def __init__(self, *, plan, go_path, repertoire, transport, withdrawal,
                 now=time.time):
        self.repertoire = registry.physical(repertoire)
        if registry.inside_a_git_tree(self.repertoire):
            raise ExecutionRefusal(
                f"répertoire du run sous un arbre git ({self.repertoire}) — "
                f"le journal d'acceptation vit hors de l'arbre (#407)")
        self.plan, self.go_path = plan, Path(go_path)
        self._transport, self._withdrawal, self._now = (
            transport, withdrawal, now)
        self.journal_path = self.repertoire / JOURNAL
        self.safety = Safety(Executor(Journal(self.journal_path), transport,
                                      candidate=plan["strategy_id"]), now=now)
        self.constats = {}
        self.go = None
        self._acceptation = None

    # -- le journal d'acceptation --------------------------------------

    def _noter(self, evenement, **champs) -> dict:
        if self._acceptation is None:
            self._acceptation = registry.Writer(self.repertoire / ACCEPTATION)
        instant = datetime.fromtimestamp(self._now(), tz=timezone.utc)
        return self._acceptation.append({
            "event": evenement, "run": self.plan["run"],
            "t": instant.strftime(FORMAT_UTC), **champs})

    def fermer(self) -> None:
        if self._acceptation is not None:
            self._acceptation.close()

    def _arreter(self, critere, classe, preuve) -> dict:
        """Avant tout ordre : le constat, le réarmement, la trace."""
        self.constats[critere] = constat(classe, preuve)
        self.safety.arm(f"canary {self.plan['run']} arrêté : {critere}")
        self._noter("arret", critere=critere, classe=classe, preuve=preuve)
        return {"ouvert": False, "critere": critere, "classe": classe,
                "preuve": preuve}

    # -- les deux verbes -------------------------------------------------

    def preparer(self, anterieur=None) -> dict:
        """Armer en tête du segment du run, publier le plan ; rendre ce
        qu'un opérateur doit désarmer. `anterieur` : le journal d'une
        campagne antérieure du même compte, que ce run PROLONGE — il doit se
        lire et finir armé : prolonger un journal désarmé hériterait d'une
        autorisation."""
        if self.journal_path.exists():
            raise ExecutionRefusal(
                f"{self.journal_path} existe — un journal par run, jamais "
                f"réutilisé")
        prolonge = None
        if anterieur is not None:
            try:
                brut = Path(anterieur).read_bytes()
                lignes = Journal(anterieur).read()
            except (OSError, ExecutionRefusal, ValueError) as exc:
                raise ExecutionRefusal(
                    f"journal antérieur {anterieur} illisible — "
                    f"{type(exc).__name__}") from exc
            bascules = [l.get("event") for l in lignes
                        if l.get("event") in ("block", "unblock")]
            if not bascules or bascules[-1] != "block":
                raise ExecutionRefusal(
                    f"journal antérieur {anterieur} non armé en fin — le "
                    f"prolonger hériterait d'une autorisation")
            write_durably(self.journal_path, brut.decode("utf-8"))
            prolonge = {"sha256": hashlib.sha256(brut).hexdigest(),
                        "lignes": len(lignes), "octets": len(brut)}
        self.safety.arm(f"démarrage du canary {self.plan['run']}")
        self._noter("plan", plan_sha256=empreinte(self.plan), plan=self.plan,
                    journal_anterieur=prolonge)
        return {"candidate": self.plan["strategy_id"],
                "run": self.plan["run"]}

    def ouvrir(self) -> dict:
        """Constater le désarmement, puis les quatre preuves avant tout
        ordre."""
        lignes = segment(Journal(self.journal_path).read(),
                         self.plan["strategy_id"])
        if not lignes or lignes[0].get("event") != "block":
            raise ExecutionRefusal(
                "la première ligne du journal n'est pas l'armement — ce run "
                "n'a pas été préparé")
        dernier = lignes[-1]
        if (dernier.get("event"), dernier.get("candidate"),
                dernier.get("run")) != (
                "unblock", self.plan["strategy_id"], self.plan["run"]):
            raise ExecutionRefusal(
                "aucun désarmement d'opérateur au nom de ce run en dernière "
                "ligne — le runner constate, il ne désarme pas")
        try:
            lu = lire_go(self.go_path, plan=self.plan, maintenant=self._now())
        except ExecutionRefusal as exc:
            self.safety.arm(f"GO refusé : {exc}")
            self._noter("go_refuse", why=str(exc))
            raise
        self.go = lu
        self.constats["C2"] = constat(
            ETABLI, f"réseau {self.plan['network']} déclaré ; GO = plan "
                    f"{empreinte(self.plan)}")
        self._noter("go", plan_sha256=empreinte(self.plan),
                    deposit_amount=lu["go"]["deposit_amount"],
                    solde_attendu=lu["solde_attendu"])

        porte = PreLiveGate(withdrawal=self._withdrawal,
                            account=self.plan["account"],
                            network=self.plan["network"],
                            journal_path=self.journal_path)
        issue = porte.withdrawal_is_refused()
        self._noter("porte", outcome=issue["outcome"], why=issue["why"])
        classe = CLASSE_DE_LA_PORTE.get(issue["outcome"], NON_ETABLI)
        if classe != ETABLI:
            return self._arreter("C1", classe, f"porte rejouée : "
                                 f"{issue['outcome']} — {issue['why']}")
        self.constats["C1"] = constat(ETABLI, f"retrait refusé : {issue['why']}")

        solde = valeur_du_compte(self._transport)
        attendu = lu["solde_attendu"]
        self._noter("depot", lu=solde, attendu=attendu)
        if solde is None:
            return self._arreter("C3", INCONNU, "accountValue illisible")
        if round(abs(solde - attendu), 9) > TOLERANCE_USD:
            return self._arreter(
                "C3", CONTREDIT, f"solde lu {solde} ≠ attendu {attendu}")
        self.constats["C3"] = constat(ETABLI, f"solde lu {solde} = {attendu}")

        self._noter("declaration", network=self.plan["network"],
                    account=self.plan["account"], b_canary=attendu,
                    e_max=self.plan["e_max"],
                    instrument=self.plan["instrument"],
                    sz_decimals=self.plan["sz_decimals"],
                    mark=self.plan["mark"], taker_fee=self.plan["taker_fee"])
        return {"ouvert": True}
