---
resultat_executable: La quantité dérivée atteint le notionnel minimal au prix RÉELLEMENT envoyé autant qu'au prix de marque, et non plus au seul prix de marque.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 25
branches_non_nominales: 2
budget_semantique: 1
---

# Tranche — La quantité tient le minimum au prix envoyé

> **Recadrage du périmètre, décidé AVANT le premier push.** L'estimation
> initiale de cet en-tête est conservée telle qu'écrite. Cette tranche a
> d'abord été cadrée comme « construction d'un ordre valide par le port »,
> dimensionnement **et** support de l'`Ioc`. Le support de l'`Ioc` en a été
> retiré et porté par une tranche propre, **A2 « primitive IOC du port »** :
> le facteur traversant qu'il exige n'a aucun appelant tant qu'aucun plan ne
> déclare une intention `Ioc`, et ce plan appartient à la tranche suivante.
> L'embarquer ici aurait glissé une dépendance morte sous une tranche dont
> le résultat annoncé est le dimensionnement. Ordre des livraisons :
> A → A2 → B. Ce recadrage tient aussi le plafond de douze fichiers de B,
> qu'un lot unique dépassait.

## Incertitude décisionnelle réduite

**L'ordre que la sonde envoie atteint-il le minimum de l'exchange ?**
Aujourd'hui non, et cela se prouve hors ligne. `size_and_price` dérive la
quantité pour que `qty × mark_px ≥ MIN_NOTIONAL_USD` (10 USD), puis calcule
le prix limite comme `mark_px × PASSIVE_FACTOR[side]`. Côté achat le
facteur vaut **0,5** : l'ordre **soumis** vaut ≈ 5 USD, sous le minimum
documenté, et il serait **rejeté à l'entrée**.

Le défaut a un jumeau symétrique, et le corriger d'un seul côté le
créerait : côté vente le facteur vaut **1,5**, et dimensionner au seul
prix limite ferait ouvrir une **position** dont le notionnel au prix de
marque passerait sous le minimum — la clôture `reduce_only` partirait
alors sur une position sous-dimensionnée.

Cette unité ferme la question dans les deux sens, et rien d'autre. Elle ne
touche ni les scénarios, ni l'attente, ni aucun texte normatif.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : une campagne dont chaque ouverture est rejetée
à l'entrée ne mesure pas une opérabilité faible — elle ne mesure rien.

## Chemin nominal

`size_and_price(mark_px, sz_decimals, side, factor, min_notional)` calcule
**d'abord** le prix limite, puis prend comme prix de référence
`min(mark_px, limit_px)`, et dérive la quantité comme le plus petit
multiple du pas `szDecimals` dont le notionnel **à ce prix** atteint le
minimum. La quantité rendue est donc la **plus petite** qui satisfasse la
contrainte des deux côtés : l'exposition reste bornée.

L'ordre des deux calculs s'inverse — le prix avant la quantité — parce que
la quantité en dépend désormais. Rien d'autre ne change : ni la signature,
ni les appelants, ni l'arrondi de prix.

## Chemin d'erreur

1. **Prix inatteignable** — `_round_price` rend `None` ou une valeur nulle :
   la fonction rend `None` **avant** de dériver la moindre quantité, et
   l'intention ne part pas. Ce chemin remonte d'un cran : il précède
   maintenant le calcul de quantité au lieu de le suivre.
2. **Quantité inatteignable** — le plus petit multiple du pas n'atteint pas
   le minimum au prix de référence : `None`, l'intention ne part pas.
   L'appelant, inchangé, refuse nommément.

## Interruption

Aucune. `size_and_price` est un **calcul pur** : ni journal, ni transcript,
ni réseau, ni état. Une interruption pendant son exécution ne laisse rien
derrière elle, et il n'y a rien à reprendre.

## Reprise

Aucune reprise nouvelle. La fonction est déterministe : mêmes entrées,
même sortie. Aucune identité, aucun `cloid`, aucune ligne de plan ne
change — donc **le `plan_sha256` ne bouge pas** et aucune campagne
antérieure n'est invalidée par cette tranche.

## Surfaces jumelles

- **Le minimum de notionnel** est tenu par la constante `MIN_NOTIONAL_USD`
  et par la règle nommée `"minimum_notional"` de la table d'intentions.
  Elles disent le même fait ; la seconde reste un **renvoi**, jamais un
  second nombre.
- **Le prix de référence** : il n'y en a qu'un, calculé une fois et
  réutilisé pour la dérivation ET pour la vérification finale. Écrire
  `mark_px` dans l'une et `reference` dans l'autre laisserait passer
  exactement ce que cette tranche corrige.
- **Le facteur de prix** reste lu dans `PASSIVE_FACTOR`, à un seul
  endroit ; cette tranche ne l'y ajoute ni ne l'y duplique.

## Doubles nécessaires

Aucun double nouveau. Les tests d'effet appellent la fonction publique sur
des nombres **choisis** — prix de marque et `szDecimals` déclarés dans le
test — et non sur une réponse d'exchange. Le double existant
(`tests/exchange_double.py`, strict par défaut) sert les tests de bout en
bout déjà écrits et n'est pas modifié.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** la règle du `min` et ses deux tests d'effet ;
la régénération de l'artefact de mutation, sans laquelle un résultat
mesuré sur l'ancien code passerait pour actuel ; la régénération du
manifeste historique, mécanique.

**Dette nommée, checkpoint de fermeture :**
- *Confirmation de `szDecimals` d'ETH* — se lit sur l'endpoint public
  `meta`, non lu ici. Fermeture : à la vérification en lecture seule qui
  précède tout financement.
- *Exemption du minimum pour un ordre `reduce_only`* — non vérifiée dans
  le dépôt. La règle du `min` la rend sans objet ici, mais le fait reste
  inconnu. Fermeture : à la même vérification.

## Tests d'effet attendus

1. **Le minimum tenu aux deux prix, dans les deux sens** — pour
   `side ∈ {+1, −1}`, donc pour un facteur inférieur ET supérieur à 1 :
   `qty × limit_px ≥ 10` et `qty × mark_px ≥ 10`. Le test tombe si l'on
   rétablit le dimensionnement sur l'un des deux prix seul : côté achat la
   valeur envoyée retombe à ≈ 5 USD, côté vente la position ouverte passe
   sous le minimum.
2. **C'est bien le `min` qui décide, et la quantité est la plus petite** —
   la quantité rendue est exactement celle qu'impose le plus petit des deux
   prix, et **un pas de moins ne suffirait pas**. Le test tombe si l'on
   dimensionne sur le plus grand des deux prix (quantité trop petite) comme
   si l'on arrondissait vers le haut sans nécessité (exposition inutile).

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- corriger le dimensionnement exigeait de toucher l'un des **quatre
  fichiers gelés** (`execution.py`, `hl_transport.py`, `safety.py`,
  `withdrawal_policy.py`) — le défaut remonterait en adjudication ;
- corriger le dimensionnement exigeait de modifier un scénario, une
  attente, une identité ou un texte normatif — ce serait une autre tranche,
  et elle existe ;
- les bornes de l'en-tête sont franchies — la tranche se découpe avant
  d'être écrite ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
