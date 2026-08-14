# Décision — recalibrer le gate QA, et découper la livraison

**Statut : soumis au siège CTO et au rôle QA. Rien n'est modifié.**

Vincent, 2026-08-14 : *« As tu un plan solide pour corriger la
situation ? As tu validé le plan avec le CTO et le head of qa ? On est
inefficace là. »* Il a raison sur le constat. Voici le diagnostic, le
plan, et ce sur quoi je veux être contredit.

---

## 1. Le fait mesuré

Huit passages du gate en une soirée. **Zéro merge.** ~40 constats.

Répartition des trois derniers rounds :

| Round | Constats | Perte de données ? | Casse prod ? | Défaut invisible ? |
|---|---|---|---|---|
| 6 | 6 | 0 | 0 | 1 (chemin quotidien sans garde) |
| 7 | 6 | 0 | 0 | 1 (cron mort = vert) |
| 8 | 6 | 0 | 0 | 0 |

Le round 8 n'a trouvé **aucun** des trois motifs qui justifient un
blocage selon le contrat du gate. Il a bloqué quand même.

## 2. Le contrat que le gate ne respecte pas — le sien

`QA_PROMPT` dit, littéralement :

> `BLOCK` uniquement si au moins un constat ferait PERDRE DES DONNÉES,
> casserait la production, ou laisserait un défaut invisible (vert alors
> qu'il est cassé). Tout le reste est `PASS` avec les constats listés —
> le gate protège la production, il ne fait pas la police du goût.

Or les blocages récents portent sur des constats [Q5] de qualité de
preuve : « ce test assère du texte source », « cette valeur attendue
utilise le même repli que le code testé ». **Ce sont de vrais constats,
et ils ne sont pas bloquants selon le contrat.**

**Cause racine, et elle est de moi** : le verdict est rendu
HOLISTIQUEMENT par le modèle, en fin de réponse. Rien ne le lie aux
constats qu'il vient d'écrire. Un relecteur consciencieux dérive
naturellement vers la sévérité quand il vient de lister six problèmes.

## 3. Le second facteur, aussi de moi

Je réponds à chaque constat en CONSTRUISANT. Le diff grossit (5 morceaux
maintenant), donc la surface de revue grossit, donc le round suivant
trouve davantage. J'ai enfreint la règle BATCH de ma propre boucle de
ship — un thème par loop — en empilant une nuit entière sur une branche.

## 4. Le plan proposé

**P1 — Verdict DÉRIVÉ, plus jugé.** Le relecteur étiquette chaque
constat `BLOQUANT` ou `NON-BLOQUANT` avec la raison (perte de données /
casse prod / défaut invisible). `verdict_of` calcule : `BLOCK` ssi au
moins un `BLOQUANT`. Le modèle ne rend plus de verdict global.

**P2 — Les non-bloquants vont au registre.** `docs/PANEL-FINDINGS.md`
existe exactement pour ça, avec sa règle : une ligne ne quitte `open`
que fixée (avec son test), refusée (avec sa raison) ou différée (avec ce
qui la débloque). Les constats non bloquants y entrent et reviennent au
round suivant étiquetés RÉGRESSION s'ils reviennent. La règle
« corrigé dans la même boucle » reste, pour les BLOQUANTS.

**P3 — Découper par risque.** Deux lots :
  - **A, prouvé en production** : les correctifs du collecteur vérifiés
    hier soir (flush, SIGTERM, redémarrage, `env`/flock, plafonds de
    workflow). Ils tournent depuis 19:39 et ont produit de la donnée.
  - **B, jamais exécuté** : archive de positioning, garde de venue RWA,
    gate QA lui-même. Diff propre, plus petit, même gate.

**P4 — Un thème par passage**, comme la règle BATCH le dit déjà.

## 5. Ce que je ne propose PAS

Baisser l'exigence. Les constats étaient justes à chaque round, y
compris ceux qui portaient sur mes propres gardes. P1 ne rend pas le
gate plus permissif : il le rend **conforme à son propre contrat**, et
il rend le verdict AUDITABLE — aujourd'hui personne ne peut vérifier
qu'un `BLOCK` est mérité.

## 6. Le risque que P1 introduit, et que je veux voir challengé

Si le relecteur étiquette tout `NON-BLOQUANT`, le gate devient
décoratif — exactement le défaut R-10 que ce rôle existe pour fermer.
Trois gardes possibles, et je ne sais pas lequel est le bon :

  (a) un constat non étiqueté compte comme BLOQUANT (fail closed) ;
  (b) le registre est OBLIGATOIRE : un non-bloquant non journalisé fait
      échouer le gate ;
  (c) un audit périodique : les non-bloquants qui reviennent trois fois
      deviennent bloquants automatiquement.

---

## Questions

**Au siège CTO :**
1. P3 est-il le bon découpage ? Merger le lot A séparément, c'est
   admettre que « prouvé en production » vaut mieux que « relu » — ce
   qui contredit « rien ne merge sans passage QA ». Où est la ligne ?
2. P1 déplace le pouvoir de blocage du jugement vers une règle. Qu'est-ce
   que ça casse en silence ?
3. Manque-t-il un facteur au diagnostic ? Huit passages sans merge peut
   aussi vouloir dire que le travail n'était PAS prêt à être soumis, et
   que le vrai correctif est de ne soumettre qu'un travail fini.

**Au rôle QA :**
4. (a), (b) ou (c) pour empêcher que P1 rende le gate décoratif ?
5. Quels constats des rounds 6-8 aurais-tu étiquetés BLOQUANTS, et
   pourquoi ? C'est le test de la calibration proposée.
6. Note /5 sur ce plan, et ce qui manque pour 5.
