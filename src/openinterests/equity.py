"""LA COURBE DE CAPITAL FICTIF — 1R = 1 % de ce qu'on a AUJOURD'HUI.

Vincent, 2026-08-15 : capital fictif de 10 000 $, `1R = 1 %`, puis
*« 1% du courant »* une fois la différence posée. C'est du
**fractionnement fixe** : la taille de position se recalcule sur le
capital courant à chaque trade, pas une fois pour toutes.

CE QUE ÇA CHANGE, ET CE QUE ÇA NE CHANGE PAS
--------------------------------------------
Ce que ça change vraiment, et c'est la raison de le choisir :

* **les positions rétrécissent après des pertes** — à 7 400 $, 1R vaut
  74 $ et non plus 100 $. En taille fixe, risquer 100 $ à 7 000 $ serait
  risquer 1,43 %, donc PRENDRE PLUS DE RISQUE au moment le plus faible ;
* **le compte ne peut pas atteindre zéro** : 0,99 multiplié par lui-même
  indéfiniment n'y arrive jamais. La ruine cesse d'être un état
  atteignable, elle devient une asymptote.

Ce que ça NE change PAS, et je l'avais dit de travers à Vincent :
**l'ordre des trades n'affecte pas le capital final.** `equity = start ×
∏(1 + 0,01·r)` est un PRODUIT, donc commutatif. Mélanger les trades
laisse le point d'arrivée identique. L'ordre décide du CHEMIN — le
creux maximal — et de rien d'autre.

POURQUOI LE R RESTE LA NORTH STAR
---------------------------------
Le R s'additionne ; les euros se multiplient. Deux conséquences : un R
gagné tard rapporte moins d'euros qu'un R gagné tôt (à 7 400 $, un +2R
vaut 148 $ contre 200 $ au départ), et « 14R perdus » ne se traduit
jamais par un montant fixe. La courbe en euros est donc une LECTURE, et
le R reste la métrique qui arbitre (clause du 2026-08-12).

CAPITAL FICTIF, ET LE MOT COMPTE
--------------------------------
Aucun euro ne bouge. La clause du 2026-08-07 bannissait les montants
précisément pour ça, et Vincent la rouvre explicitement — donc chaque
surface qui affiche un montant dit **fictif**. Un chiffre en euros qu'on
laisserait passer pour réel serait la fiction que la clause interdisait.
"""
from __future__ import annotations

#: Le capital de départ, en dollars fictifs (Vincent, 2026-08-15).
START_EQUITY = 10_000.0

#: Ce que vaut 1R, en fraction du capital COURANT. C'est ce « courant »
#: qui fait tout le travail : la même fraction d'un capital plus petit
#: est un montant plus petit.
RISK_FRACTION = 0.01


def factor(r: float) -> float:
    """Le multiplicateur d'un trade. Séparé pour être testé seul.

    Un facteur nul ou négatif signifierait un R en dessous de −100, donc
    une carte qui perd cent fois son propre risque : ce n'est pas un
    mauvais trade, c'est une donnée corrompue, et la traiter comme un
    résultat produirait un capital négatif présenté comme un fait.
    """
    f = 1.0 + RISK_FRACTION * float(r)
    if f <= 0:
        raise ValueError(
            f"R = {r} donnerait un capital nul ou négatif : une carte ne "
            "peut pas perdre cent fois son propre risque — c'est une "
            "donnée corrompue, pas un résultat")
    return f


def curve(rows: list, *, start: float = START_EQUITY) -> dict:
    """{start, end, pct, peak, max_drawdown_pct, n, points}.

    `rows` porte `r` et, quand elle existe, une clé de tri temporelle
    (`res_ts` ou `ts`). Le tri ne change PAS le point d'arrivée — le
    produit est commutatif — mais il décide du creux maximal, qui est la
    seule grandeur de ce module que l'ordre gouverne.
    """
    ordered = sorted((x for x in rows if x.get("r") is not None),
                     key=lambda x: str(x.get("res_ts") or x.get("ts") or ""))
    eq = float(start)
    peak = eq
    worst = 0.0
    points = [eq]
    used = 0
    skipped: list = []
    for row in ordered:
        # UNE LIGNE CORROMPUE NE FAIT PAS TOMBER LA PAGE (constat [Q2] du
        # gate QA). `factor` lève, parce qu'une primitive doit dire non à
        # une donnée impossible ; mais faire dépendre TOUT le dashboard
        # d'une seule carte fautive remplacerait un chiffre douteux par
        # une page blanche, ce qui est pire : on perdrait aussi les
        # trente autres cartes, correctes.
        #
        # Sautée, JAMAIS en silence : le compte revient dans le résultat
        # et s'affiche, sinon la page dirait « voici la courbe » sur une
        # population amputée.
        try:
            eq *= factor(row["r"])
        except ValueError:
            skipped.append(row.get("r"))
            continue
        used += 1
        peak = max(peak, eq)
        worst = min(worst, eq / peak - 1.0)
        points.append(eq)
    return {"start": float(start), "end": eq,
            "pct": (eq / start - 1.0) * 100.0 if start else 0.0,
            "peak": peak, "max_drawdown_pct": worst * 100.0,
            "n": used, "skipped": skipped, "points": points}


def unit_value(equity: float) -> float:
    """Ce que vaut 1R au capital donné — le chiffre qui rend la règle
    concrète : à 7 400 $, un trade risque 74 $ et non 100 $."""
    return float(equity) * RISK_FRACTION
