---
name: dora
description: Calculer les cinq lignes DORA de la semaine (docs/LIVRAISON.md, « DORA ») avec les sources existantes — PR mergées, leurs commits, leurs runs tests.yml, le reflog du dépôt du VPS pour la mise en service — et les écrire dans docs/PILOTAGE.md. Sans rappel : à la clôture de chaque chantier livré et au moins une fois par semaine, ou quand Vincent demande la performance de livraison.
---

# DORA de la semaine

```
OI_VPS=<user@host> python3 scripts/dora_week.py --until <AAAA-MM-JJ> [--days 7]
```

Le script ne lit que `gh pr list`, `gh pr view`, `gh run list` et, en lecture seule, le reflog du dépôt du VPS (chaque
avance et chaque retour arrière datés : la mise en service). Aucun registre, aucun artefact. Ce qu'il ne sait pas
calculer s'écrit « unknown », jamais zéro. Chaque ligne porte la semaine d'avant entre crochets.

Écrire les cinq lignes, datées, dans `docs/PILOTAGE.md`, section « DORA », en remplaçant celles de la semaine
précédente (PILOTAGE se réécrit, ne s'empile pas). Comparer aux cibles de `docs/LIVRAISON.md` : délai médian sous une
heure, 90e percentile sous quatre heures pour les changements sans capital.

Lire la comparaison (`docs/LIVRAISON.md`, « DORA », « Sans rappel ») : la chaîne de qualité réduit-elle les correctifs
après livraison et les reprises sans allonger le délai ? Une dégradation fait corriger le processus, jamais affaiblir une
protection de capital.

Limites dites : la mise en service est celle de Testnet (le VPS) ; sans `OI_VPS` ou VPS injoignable, « unknown » ; un
correctif se reconnaît à son titre (fix, correct, revert) ; un échec corrigé en avant, sans retour arrière, n'est pas
identifié.
