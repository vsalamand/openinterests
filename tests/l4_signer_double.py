"""LE SIGNATAIRE STRICT DU CÂBLAGE DE L'ORDRE APPROUVÉ — et un second runner.

Brief `docs/tranches/2026-09-17-cabler-l-ordre-approuve.md`. `__slots__` :
tout attribut non déclaré lève. `order` exige un `Cloid` et note
l'expiration posée À L'INSTANT de l'appel. Elle ne prouve pas la FORME du
SDK : la preuve sur l'objet réel est une dette nommée au brief.

Lancé comme programme, c'est un second runner réel ; sa sortie est le fait :
0 issue écrite · 3 verrou déjà tenu · 5 intention déjà terminale · 4 autre.
Arguments : intentions, décisions, journal, identifiant, frontière, instant,
fichier des appels signés (une ligne JSON par appel), fichier-signal.
"""
from __future__ import annotations

import json
import sys
import time
import types
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
COMPTE = "0x" + "c2" * 20
RESEAU = "testnet"


def accepte(oid=7):
    """La forme documentée d'un ordre accepté en carnet."""
    return {"status": "ok", "response": {"type": "order", "data": {
        "statuses": [{"resting": {"oid": oid}}]}}}


def rejete():
    """La forme documentée d'un rejet positif, sans `oid`."""
    return {"status": "ok", "response": {"type": "order", "data": {
        "statuses": [{"error": "Order could not immediately match"}]}}}


class StrictSigner:
    """Le signataire à quatre méthodes, et rien d'autre."""

    __slots__ = ("appels", "expires_after", "reponse", "leve")
    DEFAULT_SLIPPAGE = 0.05

    def __init__(self, reponse=None, leve=None):
        self.appels = []
        self.expires_after = None
        self.reponse = accepte() if reponse is None else reponse
        self.leve = leve

    def set_expires_after(self, valeur):
        if valeur is not None and (isinstance(valeur, bool)
                                   or not isinstance(valeur, int)):
            raise TypeError(f"expires_after en millisecondes : {valeur!r}")
        self.expires_after = valeur

    def order(self, name, is_buy, sz, limit_px, order_type,
              reduce_only=False, cloid=None, builder=None):
        self.appels.append({
            "verbe": "order", "coin": name, "achat": is_buy, "sz": sz,
            "px": limit_px, "type": order_type, "r": reduce_only,
            "c": cloid.to_raw(), "expires_after": self.expires_after})
        if self.leve is not None:
            raise self.leve
        return self.reponse

    def cancel_by_cloid(self, name, cloid):
        self.appels.append({"verbe": "cancel", "coin": name,
                            "c": cloid.to_raw(),
                            "expires_after": self.expires_after})
        return {"status": "ok", "response": {"type": "cancel", "data": {
            "statuses": ["success"]}}}

    def _slippage_price(self, name, is_buy, slippage, px=None):
        return 2100.0 if is_buy else 1900.0


def installer_types_sdk() -> None:
    """Le seam de l'import tardif du `Cloid`, dans CE processus seulement."""
    sys.path.insert(0, str(RACINE))
    from tests.test_wiring_frontier import _Cloid
    racine = types.ModuleType("hyperliquid")
    utils = types.ModuleType("hyperliquid.utils")
    table = types.ModuleType("hyperliquid.utils.types")
    table.Cloid = _Cloid
    utils.types, racine.utils = table, utils
    sys.modules.update({"hyperliquid": racine, "hyperliquid.utils": utils,
                        "hyperliquid.utils.types": table})


def transport(signataire):
    """Le vrai transport signé du câblage, le signataire enveloppé comme en
    production, et aucune lecture permise."""
    from openinterests.research.machine.wiring import (_CloidSigner,
                                                        _SignedTransport)

    def interdit(body):
        raise AssertionError(f"lecture non attendue : {body!r}")

    return _SignedTransport(RESEAU, account_address=COMPTE,
                            signer=_CloidSigner(signataire), http=interdit)


def main(argv) -> int:
    sys.path.insert(0, str(RACINE / "src"))
    installer_types_sdk()
    from openinterests.research.machine.execution import ExecutionRefusal
    from openinterests.research.machine.l4 import approved_order

    intentions, decisions, journal, ident, frontiere, maintenant, appels \
        = argv[:7]
    if len(argv) > 7:
        signal, fin = Path(argv[7]), time.monotonic() + 30
        while not signal.exists() and time.monotonic() < fin:
            time.sleep(0.002)
    signataire = StrictSigner()
    try:
        runner = approved_order.ApprovedOrderRunner(
            intentions, decisions_path=decisions, journal_path=journal,
            transport=transport(signataire), now=lambda: maintenant)
    except ExecutionRefusal as exc:
        print(exc, file=sys.stderr)
        return 3 if "seconde instance" in str(exc) else 4
    try:
        runner.envoyer(ident, boundary=int(frontiere))
    except ExecutionRefusal as exc:
        print(exc, file=sys.stderr)
        return 5 if "déjà terminale" in str(exc) else 4
    finally:
        runner.close()
        with open(appels, "a", encoding="utf-8") as flux:
            for appel in signataire.appels:
                flux.write(json.dumps(appel) + "\n")
    return 0


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main(sys.argv[1:]))
