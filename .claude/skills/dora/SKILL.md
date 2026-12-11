---
name: dora
description: Calculer les cinq lignes DORA de la semaine (skill `livraison`, §7) avec les sources existantes — PR mergées, leurs commits, les preuves complètes des candidats Mainnet, le reflog du dépôt du VPS pour ses mises à jour — et les écrire dans docs/PILOTAGE.md. Sans rappel : à la clôture de chaque chantier livré et au moins une fois par semaine, ou quand Vincent demande la performance de livraison.
---

# DORA de la semaine

```
OI_VPS=<user@host> python3 scripts/dora_week.py --until <AAAA-MM-JJ> [--days 7]
```

Le script ne lit que `gh pr list`, `gh pr view`, `gh run list` (les preuves complètes, `browser-nightly.yml`) et, en lecture seule, le reflog du dépôt du VPS (chaque
mise à jour du dépôt et chaque retour arrière datés — jamais une preuve de mise en service : la mise en service reste
« unknown »). Aucun registre, aucun artefact. Ce qu'il ne sait pas
calculer s'écrit « unknown », jamais zéro. Chaque ligne porte la semaine d'avant entre crochets.

Écrire les cinq lignes, datées, dans `docs/PILOTAGE.md`, section « DORA », en remplaçant celles de la semaine
précédente (PILOTAGE se réécrit, ne s'empile pas). Comparer aux cibles : délai médian sous une heure, 90e percentile sous quatre heures pour les changements sans
capital ; capital réel : livraison en moins d'une journée ouvrée après les autorisations, rétablissement en moins d'une
heure. Les cinq lignes : Change Lead Time (KPI principal, du premier commit au merge, puis au déploiement), Deployment
Frequency, Change Fail Rate, Failed Deployment Recovery Time, Deployment Rework Rate.

Lire la comparaison : la chaîne de qualité réduit-elle les correctifs
après livraison et les reprises sans allonger le délai ? Une dégradation fait corriger le processus, jamais affaiblir une
protection de capital.

Limites dites avec les chiffres : la mise à jour du dépôt VPS n'est pas une mise en service ; sans `OI_VPS` ou VPS
injoignable, « unknown » ; un correctif ne se reconnaît qu'à son titre (fix, correct, revert) ; une reprise est
une preuve complète d'un candidat Mainnet qui ne finit pas verte (rouge ou annulée : un nouveau commit, une nouvelle
preuve ; cadrage 91, lot 3) ; un échec corrigé en avant, sans retour arrière, n'est pas
identifié.
