# Trois arbitrages — avis demandé au CPO

**Statut : soumis au comex, réponse du CPO attendue en priorité. Rien
n'est modifié.**

Vincent, 2026-08-14 : *« Pour les arbitrages, demande au CPO. »* Les
trois qui suivent lui reviennent normalement (clause du 2026-08-12 :
toute règle qui REFUSE quelque chose est son arbitrage). Il demande
l'avis produit avant de trancher ; la décision reste la sienne.

**Le fil rouge des trois** : la north star est le R cumulé. Aujourd'hui
il vaut **zéro**, et pas parce que les trades perdent — parce que
**rien n'est mesurable**. Chaque arbitrage ci-dessous décide si une
mesure devient lisible ou reste muette.

---

## Arbitrage 1 — deux clauses se contredisent, et le R est bloqué derrière

**Les faits.** 45 résolutions existent, toutes avec leur R, bras
estampillés. `LINK_MIN_N = 8` par maillon. Le ruleset a bougé **cinq
fois en cinq jours**, et l'instrument refuse de pooler deux versions.
Résultat : aucune cohorte ne porte 8 résolutions dans deux bras, donc
**aucun maillon n'est lisible — pas aujourd'hui, jamais, à ce rythme**.

**Les deux clauses.**
- 2026-08-09 : *« le journal ne redémarre jamais… l'évidence s'accumule
  À TRAVERS les versions. »*
- L'instrument : *« un nombre qui moyenne deux versions n'est pas une
  mesure plus faible, c'est une AUTRE grandeur, sans signification. »*

Les deux sont défendables. Leur conjonction produit zéro mesure.

**Ce que le siège CTO a répondu (2/5 sur mon plan)** : versionner les
composants plutôt que le ruleset entier est refusé en l'état —
*« comparabilité `raw` entre versions de sélecteur non prouvée ; casse
silencieuse probable »*. Il exige la preuve d'indépendance AVANT tout
code. Je la construis ; elle ne dira pas quelle clause cède.

**Question au CPO** : du point de vue de la valeur produit, qu'est-ce
qui coûte le plus cher — une mesure impure qui oriente les décisions,
ou pas de mesure du tout pendant des semaines ? Le CFO a déjà dit que
l'instrument actuel ne produit *« aucune métrique exploitable »*.

## Arbitrage 2 — le rythme de bump

Cinq versions en cinq jours garantit qu'aucune n'atteindra son plancher.
Proposition : **un bump par semaine et par composant, maximum**.

Le coût est réel et il est produit : la boucle d'amélioration ralentit.
Vincent a déjà refusé une fois d'attendre (*« Je n'ai pas le temps
d'attendre des semaines »*, 2026-08-09), et il avait raison contre un
panel unanime.

**Question au CPO** : itérer vite sans jamais mesurer, ou mesurer en
itérant moins vite ? Existe-t-il une troisième voie — par exemple
mesurer sur une branche gelée pendant que le produit continue de bouger ?

## Arbitrage 3 — deux seuils qui affament ce qu'ils protègent

- **`SELECT_MIN`** : le bras `selected` porte **2 résolutions sur 45**.
  L'étape 4 (bien choisir), l'une des deux seules qui peuvent produire
  du R, est affamée par son propre filtre.
- **`MIN_COVERAGE = 0.80`** : refuse environ les deux tiers des buckets
  mesurés (médianes observées 0,457–0,737).

**Je ne demande PAS de niveau aujourd'hui.** Je dois d'abord valider les
dénominateurs — un seuil jugé contre la mauvaise référence est la faute
du 13 août (une règle d'apparence objective inventée pour justifier un
choix). Ce que je demande est en amont.

**Question au CPO** : un filtre de sélection qui laisse passer 4 % de ce
qu'il examine est-il un filtre, ou un refus déguisé de l'étape qu'il
prétend servir ? À partir de quel taux de passage la sélection cesse-t-
elle d'être mesurable en pratique ?

---

## Ce que je veux du CPO, précisément

1. Une réponse à chacune des trois questions ci-dessus, du point de vue
   de la valeur lecteur et du R.
2. **Ce que je n'ai pas vu.** Les trois arbitrages sont posés comme des
   arbitrages de MESURE. Est-ce le bon cadrage, ou est-ce que le produit
   a un problème antérieur qui les rend secondaires ?
3. Note /5 sur ce cadrage, et ce qui manque pour 5.
