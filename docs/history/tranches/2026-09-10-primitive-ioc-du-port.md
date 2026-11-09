---
resultat_executable: Le port sait construire un ordre traversant — un `Ioc` prixé du côté du carnet — et la doublure le représente comme l'exchange le rend, jamais comme un ordre au repos.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 40
branches_non_nominales: 2
budget_semantique: 1
---

# Tranche — La primitive `Ioc` du port

> **Pourquoi cette tranche existe séparément.** Elle a d'abord été cadrée
> dans la tranche de dimensionnement, sous le titre « construction d'un
> ordre valide par le port ». Le facteur traversant qu'elle exige **n'a
> aucun appelant** tant qu'aucun plan ne déclare une intention `Ioc`, et ce
> plan appartient à la tranche suivante. L'embarquer dans le
> dimensionnement aurait glissé une dépendance morte sous une tranche dont
> le résultat annoncé était autre. Elle est donc nommée pour ce qu'elle
> est : une **primitive**, dont le premier appelant arrive au merge
> suivant. Ordre des livraisons : dimensionnement → cette tranche → plan.

## Incertitude décisionnelle réduite

**Le port peut-il envoyer un ordre qui s'exécute ?** Aujourd'hui non. Il
transmet déjà le `tif` que l'intention déclare — c'est acquis — mais il
prixe **tout** avec `PASSIVE_FACTOR`, qui éloigne délibérément le prix du
côté qui ne traverse pas. Un `Ioc` envoyé à `0,5 × markPx` ne peut par
construction apparier quoi que ce soit : il revient annulé à tout coup.

Cette unité ferme la question du **prix**, et rien d'autre. Elle ne crée
aucun scénario, ne touche ni l'attente, ni l'orchestration, ni aucun texte
normatif.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : sans ordre capable de s'exécuter, aucune mesure
portant sur une exécution — retrouver un fill par `oid`, annuler après
exécution, clôturer — n'est atteignable.

## Chemin nominal

`CROSSING_FACTOR` est l'exact inverse du passif : `1,02` à l'achat, `0,98`
à la vente. `FACTOR_BY_TIF` dit lequel des deux s'applique, **à un seul
endroit**, et le port le **lit** au lieu de le choisir : `Alo` et `Gtc`
renvoient au facteur passif, `Ioc` au traversant.

Côté doublure, un `Ioc` **ne repose jamais** : il s'exécute dans la
réponse — accusé `filled`, position déplacée, fill portant son `cloid` —
ou il revient **non apparié** sous l'erreur documentée que la scène
déclare. Rendre `resting` sur un `Ioc`, comme elle le faisait, prouverait
H sur une forme que l'exchange ne produit pas.

**Rien ne peut encore l'atteindre en production, et c'est voulu.** Le
constructeur de plan refuse tout `tif` qui ne repose pas ; aucun scénario
ne déclare d'ordre traversant. La capacité existe, la porte reste fermée,
et elle s'ouvrira dans la tranche du plan. Fail-closed par construction :
il n'y a pas d'état intermédiaire où un ordre traversant partirait sans
que personne l'ait déclaré.

## Chemin d'erreur

1. **`tif` sans facteur déclaré** — `FACTOR_BY_TIF` ne le connaît pas :
   refus nommé, l'intention ne part pas. Retomber sur le facteur passif
   enverrait un ordre à un prix que personne n'a déclaré et qu'aucun
   relecteur ne pourrait recalculer depuis les lignes.
2. **Ordre traversant non apparié** — l'exchange rend son erreur
   documentée ; le port la relaie telle quelle. Ce n'est ni un accusé, ni
   un inconnu : rien n'est vivant, rien n'est ouvert, l'exchange a
   répondu. La convertir en `UNKNOWN` immobiliserait le coin pour une
   réponse parfaitement claire.

## Interruption

Aucune surface nouvelle. Le choix du facteur est un accès à une table, à
l'intérieur du chemin `place` déjà couvert par §6.2 : la porte du témoin
est demandée **avant** la lecture de prix, donc avant ce choix. Une
interruption ne laisse rien de plus derrière elle qu'auparavant.

## Reprise

Aucune reprise nouvelle. `CROSSING_FACTOR` est une constante ; aucune
identité, aucun `cloid`, aucune ligne de plan ne change. **Le
`plan_sha256` ne bouge pas** et aucune campagne antérieure n'est
invalidée.

## Surfaces jumelles

- **Le facteur par posture.** `FACTOR_BY_TIF` **renvoie** aux deux
  dictionnaires ; elle n'en recopie aucune valeur. Deux copies
  divergeraient le jour où l'une bouge — un test tient l'identité des
  objets, pas seulement l'égalité des nombres.
- **Le choix du facteur.** Il vit dans la table, jamais dans une condition
  écrite au port. Une condition dupliquerait le fait, et le jour où un
  `tif` s'ajoute, l'un des deux endroits l'ignorerait.
- **La forme d'un `Ioc`.** La doublure la produit à un seul endroit
  (`_immediate_or_cancel`) ; le chemin `resting` reste intact et
  n'apprend rien de l'`Ioc`.

## Doubles nécessaires

`tests/exchange_double.py`, **strict par défaut** : une interaction ou une
identité non déclarée fait ÉCHOUER le double. Une seule capacité neuve, et
elle ne le rend pas permissif — un `Ioc` s'exécute dans la réponse, ou
revient non apparié **si et seulement si la scène l'a déclaré** par
`unmatched={cloid}`. Aucun ordre ne devient non apparié tout seul.

Les tests du prix appellent la fonction publique sur des nombres
**choisis** ; ceux du port passent un plan **écrit à la main**, parce que
le constructeur de plan refuse encore l'`Ioc` — et c'est précisément ce
que cette tranche laisse fermé.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** le facteur traversant, sa table, le refus nommé
d'un `tif` sans facteur, la forme `Ioc` de la doublure et les cinq tests
d'effet.

**Dette nommée, checkpoint de fermeture :**
- *Aucun appelant en production* — la capacité n'est atteignable que par
  les tests tant que le plan refuse l'`Ioc`. **Fermeture : au merge de la
  tranche du plan**, qui déclare le premier scénario traversant. C'est la
  dette que cette tranche assume en existant, et elle est bornée à un
  merge.
- *Le facteur `1,02` n'est justifié par aucune mesure* — c'est un choix,
  pas un fait de marché, et il ne garantit pas l'appariement. Fermeture :
  à la première campagne réelle, qui tranche par l'observation.

## Tests d'effet attendus

1. **Les deux postures vont en sens contraires, par sens d'ordre** — un
   achat qui repose se place sous le prix de marque, un achat traversant
   au-dessus ; pour une vente, l'inverse. Le test tombe si le facteur
   traversant est posé du mauvais côté.
2. **Le port lit le `tif`, il ne devine pas** — l'ordre part sous le `tif`
   du plan ET sous le facteur que ce `tif` commande, à un prix supérieur
   au prix de marque. Le test tombe si le port revient au facteur passif
   pour tout.
3. **Un `Ioc` ne repose jamais** — il ne laisse aucun ordre au carnet et
   la position bouge. Le test tombe si la doublure rend `resting`.
4. **Non apparié est une réponse** — un ordre est bien parti, l'issue est
   `rejected`, et rien ne reste derrière. Le test tombe si le refus est
   converti en accusé ou en inconnu ; l'assertion sur l'ordre parti
   empêche qu'un refus venu d'ailleurs le fasse passer.
5. **Un `tif` sans facteur refuse par son nom** — le test tombe si le
   port retombe silencieusement sur le facteur passif.
6. **La table ne recopie aucun facteur** — identité des objets, et
   couverture exacte des `tif` connus. Le test tombe à la première copie.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- rendre l'`Ioc` envoyable exigeait de toucher l'un des **quatre fichiers
  gelés** (`execution.py`, `hl_transport.py`, `safety.py`,
  `withdrawal_policy.py`) — le défaut remonterait en adjudication ;
- elle exigeait d'ouvrir le constructeur de plan, de déclarer un scénario
  ou de toucher un texte normatif — ce serait la tranche du plan, et elle
  existe ;
- les bornes de l'en-tête sont franchies — la tranche se découpe avant
  d'être écrite ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
