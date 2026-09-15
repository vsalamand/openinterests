"""CONSTATER L'ISSUE LOCALE D'UNE INTENTION CONSOMMÉE — prouvée, ou indéterminée.

`MACHINE-V2.md` §2quinquies.4 (issue locale) et §2quinquies.5.4 (preuve de
non-envoi) ; brief `docs/tranches/2026-09-15-fins-journal-execution.md`.

LES QUATRE CONDITIONS, TOUTES
------------------------------
Pour une intention `consommée`, « aucun envoi » n'est établi que si les
quatre tiennent : le journal d'exécution existe et se lit entièrement sans
refus ; aucune fin tronquée ; il prolonge l'ancrage de la ligne `consommée`
— même empreinte de préfixe sur le même nombre de lignes ; aucune ligne
`target` ne porte le `cloid` de l'intention. Alors l'issue est
`non_envoyée`, chaque condition notée tenue. Sinon elle est
`indéterminée`, et la ligne nomme la première condition qui ne tient pas —
les suivantes restent non établies (`None`). Une issue locale n'est jamais
un refus d'exchange.

LE JOURNAL EST LU, JAMAIS RÉPARÉ
---------------------------------
`quarantine_torn_tail` RÉÉCRIT le journal : ce module ne l'appelle jamais.
Une fin tronquée se constate sur les octets bruts — `Journal.read` accepte
une dernière ligne complète sans saut de ligne, et rend `[]` pour un
fichier absent.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il n'arme aucun coupe-circuit, n'interroge aucun exchange et n'écrit aucune
issue d'exchange : sur une issue `indéterminée`, BLOCK, `orderStatus` et
escalade relèvent du runner (§2quinquies.5.4).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from ..execution import ExecutionRefusal, Journal
from . import registry
from .lifecycle import (CONDITIONS, CONSOMMEE, EN_VOL, INDETERMINEE, ISSUE,
                        LOCALE, NON_ENVOYEE, fin_locale)
from .recording import HaltingWriter


def conditions_de_non_envoi(journal_path, ancrage, cloid) -> dict:
    """Les quatre conditions, dans l'ordre : `True` tenue, `False` non
    tenue, `None` non établie parce qu'une condition précédente ne tient
    pas."""
    tenues = dict.fromkeys(CONDITIONS)
    chemin = Path(journal_path)
    try:
        brut = chemin.read_bytes()
        lignes = Journal(chemin).read()
    except (OSError, ExecutionRefusal):
        tenues["journal_lisible"] = False
        return tenues
    tenues["journal_lisible"] = True
    tenues["aucune_fin_tronquee"] = not brut or brut.endswith(b"\n")
    if not tenues["aucune_fin_tronquee"]:
        return tenues
    nombre = ancrage.get("lignes") if isinstance(ancrage, dict) else None
    decoupe = brut.splitlines(keepends=True)
    tenues["ancrage_prolonge"] = (
        isinstance(nombre, int) and not isinstance(nombre, bool)
        and 0 <= nombre <= len(decoupe)
        and hashlib.sha256(b"".join(decoupe[:nombre])).hexdigest()
        == ancrage.get("empreinte"))
    if not tenues["ancrage_prolonge"]:
        return tenues
    tenues["aucun_target_du_cloid"] = not any(
        ligne.get("event") == "target" and ligne.get("cloid") == cloid
        for ligne in lignes)
    return tenues


class IssueWriter(HaltingWriter):
    """L'écrivain d'`intentions.jsonl` qui constate l'issue locale."""

    def __init__(self, intentions_path, *, journal_path):
        super().__init__(intentions_path)
        self._journal = Path(journal_path)

    def constater_non_envoi(self, intention_id: str, raison: str) -> dict:
        """Écrit l'issue locale — `non_envoyée` prouvée ou `indéterminée` ;
        rend la ligne. Tout refus précède l'écriture."""
        self._refuse_si_brise()
        if not isinstance(raison, str) or not raison:
            raise ExecutionRefusal("raison vide — un non-envoi se motive")
        etat = registry.read(self.path)
        fin = fin_locale(etat, intention_id)
        if fin["fin"] != EN_VOL:
            raise ExecutionRefusal(
                f"{intention_id} {fin['fin']} ({fin['raison']}) — seule une "
                f"intention consommée sans issue reçoit une issue locale")
        consommee = next(l for l in etat["lines"]
                         if l.get("event") == CONSOMMEE
                         and l.get("intention_id") == intention_id)
        tenues = conditions_de_non_envoi(self._journal,
                                         consommee.get("ancrage_l1"),
                                         consommee.get("cloid"))
        prouve = all(tenues[c] is True for c in CONDITIONS)
        ligne = {"event": ISSUE, "intention_id": intention_id,
                 "nature": LOCALE,
                 "issue": NON_ENVOYEE if prouve else INDETERMINEE,
                 "raison": raison, "conditions": tenues}
        if not prouve:
            ligne["condition"] = next(c for c in CONDITIONS
                                      if tenues[c] is not True)
        try:
            return self._writer.append(ligne)
        except Exception as exc:                # noqa: BLE001
            self._brise = f"écriture de l'issue levée ({exc})"
            raise
