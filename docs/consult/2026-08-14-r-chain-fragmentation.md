# Décision — la chaîne R ne peut pas se lire, et ce n'est pas un manque de données

**Statut : soumis au siège CTO. Rien n'est modifié.**

Vincent, 2026-08-14 : *« Go pour le R, valide avec le CTO. »* Le plan
annoncé commençait par un fait à établir plutôt que par une hypothèse à
choisir. Le fait est établi, et il contredit ce que le readout affiche.

---

## 1. Ce que le readout dit, et ce que la donnée dit

Le readout quotidien imprime `R cumulé : null +0.000R · raw +0.000R ·
selected +0.000R` et *« aucune résolution de cette cohorte ne porte
d'estampille de bras »*. J'en avais conclu que rien ne se résolvait.

**C'est faux.** `data/filtered_cards.jsonl` porte 56 cartes émises, 53
remplies, **45 résolutions, toutes avec leur R**, et les bras sont bien
estampillés à l'émission. Lues par le parseur de `r_attribution`
lui-même :

| ruleset | null | raw | selected | total |
|---|---|---|---|---|
| intraday-2.2 | 4 | 2 | 1 | 7 |
| intraday-2.4 | 1 | 0 | 0 | 1 |
| intraday-2.5 | 4 | 1 | 0 | 5 |
| intraday-2.6 | 5 | 7 | 1 | 13 |
| intraday-2.8 | 10 | 5 | 0 | 15 |
| swing-2.1 | — | — | — | 3 |
| swing-2.2 | — | — | — | 1 |
| **total** | **24** | **15** | **2** | **45** |

## 2. Le fait, en une phrase

`LINK_MIN_N = 8` par maillon, et **aucune cohorte ne porte 8 résolutions
dans DEUX bras**. La plus grosse (`intraday-2.8`, n=15) a `selected` à
zéro. Le maillon détection demande null≥8 ET raw≥8 : jamais atteint.

Ce n'est donc pas « pas encore assez de données ». C'est **structurel** :
le ruleset a bougé **cinq fois en cinq jours** (2.2 → 2.4 → 2.5 → 2.6 →
2.8), et `cohorts()` refuse de pooler — délibérément, avec un bon
argument que je ne conteste pas :

> *« Le premier vrai run a poolé `intraday-2.2`, `intraday-2.4` ET
> `swing-2.1` dans des moyennes de maillon uniques : deux produits et
> trois versions de grille moyennés en un seul nombre. C'est R-01 un
> cran plus haut. Un nombre qui moyenne deux produits n'est pas une
> mesure plus faible, c'est une AUTRE grandeur, sans signification. »*

**Les deux règles sont justes et leur conjonction rend la lecture
impossible** — pas aujourd'hui, jamais, à ce rythme de bump.

Et ce n'est pas seulement une question de temps : **le bras `selected`
porte 2 résolutions sur 45**. Même pooled, le maillon SÉLECTION — celui
qui mesure si bien choisir ajoute du R, c'est-à-dire l'étape 4, l'une
des deux qui peuvent produire du R — reste illisible.

## 3. Le conflit doctrinal, nommé

La clause du 2026-08-09 (itération versionnée) dit : *« le journal ne
redémarre jamais — chaque carte est estampillée de la VERSION DE RULESET
qui l'a produite, les règles peuvent changer chaque semaine, **l'évidence
s'accumule à travers les versions** »*.

`cohorts()` fait l'inverse : elle interdit toute accumulation à travers
les versions. L'une des deux se trompe, et je ne veux pas trancher seul
lequel — c'est une décision d'architecture au sens de la clause du
2026-08-13 : elle change la façon dont la donnée est agrégée et ce qui a
le droit de compter comme preuve.

## 4. Ce que je propose

**P1 — VERSIONNER LES COMPOSANTS, PAS LE RULESET ENTIER.** Le maillon
détection compare `raw` à `null` : les deux sortent du **détecteur**. Le
maillon sélection compare `selected` à `raw` : du **sélecteur**. Un bump
qui ne touche QUE le sélecteur n'invalide pas le maillon détection — et
c'est le cas de la plupart des bumps de cette semaine. Chaque carte
porterait donc `detector_version` et `selector_version` en plus du
ruleset, et un maillon poolerait à travers les versions qui n'ont pas
touché le composant qu'il mesure.

C'est la seule option qui **ajoute de l'information** au lieu
d'affaiblir un garde-fou : la stratification reste stricte, elle devient
simplement exacte sur ce qu'elle stratifie.

**P2 — LE PLAFOND DE BUMP.** Tant que P1 n'est pas là, un bump par
semaine au maximum sur un composant donné. Un bump quotidien garantit
qu'aucune version n'atteindra jamais son plancher.

**P3 — CE QUE JE NE PROPOSE PAS.** Baisser `LINK_MIN_N`. Descendre le
plancher pour obtenir une lecture est du reparamétrage jusqu'au vert,
interdit par la clause du 2026-08-11. Le plancher n'est pas le problème.

**P4 — L'ENTONNOIR, EN ATTENDANT.** Le funnel (combien de cartes à
chaque étage) ne demande aucun plancher et se lit dès aujourd'hui. Il ne
donne pas le R par maillon, mais il dit où la population s'effondre —
et avec `selected` à 2 sur 45, elle s'effondre visiblement à la
sélection.

---

## Questions au siège CTO

1. **P1 casse quoi en silence ?** Deux versions de sélecteur sur un même
   détecteur produisent-elles vraiment des `raw` comparables — le
   sélecteur peut-il rétroagir sur ce qui est détecté ?
2. **Le conflit du §3 : laquelle des deux clauses cède ?** « L'évidence
   s'accumule à travers les versions » ou « la stratification refuse de
   pooler » ? Elles ne peuvent pas être vraies ensemble.
3. **Manque-t-il un facteur au diagnostic ?** Cinq bumps en cinq jours
   peut aussi vouloir dire que le rythme d'itération, et non
   l'instrument de mesure, est ce qu'il faut corriger.
4. **`selected` à 2 sur 45** est un seuil (`SELECT_MIN`) qui refuse,
   donc l'arbitrage du NIVEAU appartient à Vincent. Mais la question qui
   la précède est technique : le dénominateur est-il le bon — combien de
   `raw` ont été SOUMIS à la sélection, et non seulement combien en sont
   sortis ?
5. Note /5 sur ce plan, et ce qui manque pour 5.
