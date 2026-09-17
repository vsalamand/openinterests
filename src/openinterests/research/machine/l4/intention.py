"""LA FICHE D'INTENTION — sa forme close, son prix, son identité.

`MACHINE-V2.md` §2quinquies.2. Lot L4a-1, morceau T1a ; brief
`docs/tranches/2026-09-12-l4a1-t1a-fiche-fermee.md`.

CE QUE CE MODULE FAIT, ET CE QU'IL NE FERA JAMAIS
--------------------------------------------------
Il rend une fiche close, scellée par un hash canonique. Il ne lit aucun
fichier, n'ouvre aucun socket, ne regarde aucune horloge : une fiche est
une valeur, et tout ce qui la date lui est FOURNI. C'est ce qui rend ce
morceau séparable de la durabilité (T1b) et de la consommation (T2).

Il ne dit donc **rien** de l'approbation ni de la durabilité d'une fiche.
Une fiche valide et scellée n'autorise aucun ordre : rien ne sait encore
la consommer, et c'est voulu.
"""
from __future__ import annotations

import hashlib
import json
import math
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

#: LES CHAMPS DE LA FICHE, liste blanche EXACTE (§2quinquies.2, canary).
#:
#: « Tout champ hors liste est un refus. » Un champ de trop serait une
#: autorité que personne n'a relue ; un champ de moins, une contrainte
#: qu'on croyait posée. Et « perte maximale » N'EST PAS dans la liste :
#: §2quinquies.2 l'exclut expressément du schéma, ce n'est pas un oubli.
FIELDS = (
    "account", "cloid", "coin", "exposure_after", "expected_return",
    "fees", "funded_capital", "funding", "hash", "intention_id",
    "limit_px", "network", "not_after", "not_before", "notional_estimate",
    "objective", "order_type", "quantity", "reason", "risk_to_stop",
    "side", "stop_rule", "unbounded_residual",
)

#: L'écart de proposition, §2quinquies.2 : le prix de marque daté ± 0,5 %.
#: CE QUE LE REGISTRE AJOUTE À UNE LIGNE `proposée`, HORS DE LA FICHE.
#: La définition vit ICI, dans le seul module de la couche qui n'importe que
#: la bibliothèque standard : l'écrivain des propositions l'écrit, le
#: jugement d'accord et le rendu l'enlèvent, et aucun d'eux n'a besoin
#: d'importer un écrivain pour la connaître.
METADONNEES = ("strategy_id", "nonce", "message_id")

SPREAD = Decimal("0.005")
ONE = Decimal(1)

#: Les deux sens admis, et le sens de l'arrondi que chacun impose.
BUY, SELL = "buy", "sell"

#: LA RÈGLE OFFICIELLE DE PRÉCISION (classe A, lue le 2026-09-10) : au
#: plus cinq chiffres significatifs, au plus `6 − szDecimals` décimales.
SIGNIFICANT = 5
DECIMAL_BUDGET = 6


def representable_price(mark_px, *, side, sz_decimals, ecart=SPREAD):
    """Le prix de la fiche, rendu représentable UNE FOIS, à la proposition.

    Marque datée × `(1 + 0,5 %)` à l'achat, × `(1 − 0,5 %)` à la vente,
    puis la règle de précision. L'écart est celui de la fiche ; le stop du
    canary emprunte la même règle avec son propre écart (le taux de son
    plan, vente), pour
    qu'il n'existe qu'un arrondi de prix dans la couche.

    L'ARRONDI A UN SENS, ET CE SENS EST LA SÛRETÉ : vers le BAS à l'achat,
    vers le HAUT à la vente, de sorte que le prix envoyé reste DANS la
    borne que l'écart vient de poser. Arrondir au plus proche la
    franchirait d'un pas de cotation, au moment précis où la fiche promet
    une borne.

    Rend `None` sur tout ce qui n'est pas exploitable — une valeur qu'on
    ne sait pas lire ne devient pas un prix plausible.
    """
    if side not in (BUY, SELL):
        return None
    if isinstance(mark_px, bool) or not isinstance(mark_px, (int, float)):
        return None
    if not math.isfinite(mark_px) or mark_px <= 0:
        return None
    if isinstance(sz_decimals, bool) or not isinstance(sz_decimals, int):
        return None
    if not 0 <= sz_decimals <= DECIMAL_BUDGET:
        return None
    achat = side == BUY
    brut = Decimal(str(mark_px)) * (ONE + ecart if achat else ONE - ecart)
    # LES DEUX CONTRAINTES SE COMPOSENT, elles ne se remplacent pas : le
    # nombre de décimales admis est le plus SERRÉ des deux, et un entier
    # passe toujours — c'est ce que `max(..., 0)` dit.
    entiers = len(str(int(brut))) if brut >= ONE else 0
    decimales = min(max(SIGNIFICANT - entiers, 0), DECIMAL_BUDGET - sz_decimals)
    # DECIMAL, PAS UN FLOTTANT AVEC UNE TOLÉRANCE. Un `floor` sur un
    # binaire descend d'un pas entier quand la valeur exacte s'y trouve
    # déjà, et une tolérance qui corrige ce cas en casse un autre. Ici
    # l'arrondi est exact, et son SENS est la sûreté : vers le bas à
    # l'achat, vers le haut à la vente, pour rester dans la borne.
    px = brut.quantize(Decimal(1).scaleb(-decimales),
                       rounding=ROUND_FLOOR if achat else ROUND_CEILING)
    return float(px) if px > 0 else None


def canonical_hash(fiche) -> str:
    """Le sha256 de la fiche PRIVÉE de son champ `hash`.

    Sans cette exclusion, une fiche ne peut pas porter son propre hash, et
    l'approbation ne se lie à rien. La sérialisation est celle que
    `plan_sha256` emploie déjà : clés triées, séparateurs fixes, sans
    échappement ASCII.
    """
    corps = {k: v for k, v in fiche.items() if k != "hash"}
    return hashlib.sha256(
        json.dumps(corps, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode("utf-8")).hexdigest()


def validate(fiche) -> tuple:
    """Les refus de la fiche ; un tuple vide vaut conforme.

    DEUX REFUS DISTINCTS, jamais fondus en un seul message : un champ de
    trop et un champ manquant ne se corrigent pas de la même façon, et
    l'opérateur qui les reçoit ne fait pas le même geste.
    """
    if not isinstance(fiche, dict):
        return (f"la fiche n'est pas un objet ({type(fiche).__name__})",)
    vus = set(fiche)
    attendus = set(FIELDS)
    refus = []
    for nom in sorted(vus - attendus):
        refus.append(f"champ hors liste blanche : {nom!r}")
    for nom in sorted(attendus - vus):
        refus.append(f"champ absent de la fiche : {nom!r}")
    return tuple(refus)


def sealed(fiche) -> dict:
    """La fiche scellée : validée, puis portant son hash canonique.

    Lève `ValueError` sur une fiche non conforme — un refus de forme n'est
    pas une fiche dégradée, c'est l'absence de fiche. Le prix n'est PAS
    recalculé ici : il a été rendu représentable à la proposition, et le
    refaire donnerait deux prix pour une décision.
    """
    refus = validate(fiche)
    if refus:
        raise ValueError("; ".join(refus))
    scellee = dict(fiche)
    scellee["hash"] = canonical_hash(scellee)
    return scellee
