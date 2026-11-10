---
name: dora
description: Calculer les cinq lignes DORA de la semaine (docs/LIVRAISON.md, « DORA ») avec les sources existantes — PR mergées, leurs commits, leurs runs tests.yml — et les écrire dans docs/PILOTAGE.md. Une fois par semaine, ou quand Vincent demande la performance de livraison.
---

# DORA de la semaine

```
python3 scripts/dora_week.py --until <AAAA-MM-JJ> [--days 7]
```

Le script ne lit que `gh pr list`, `gh pr view` et `gh run list`. Aucun registre, aucun artefact. Ce qu'il ne sait pas
calculer s'écrit « unknown », jamais zéro.

Écrire les cinq lignes, datées, dans `docs/PILOTAGE.md`, section « DORA », en remplaçant celles de la semaine
précédente (PILOTAGE se réécrit, ne s'empile pas). Comparer aux cibles de `docs/LIVRAISON.md` : délai médian sous une
heure, 90e percentile sous quatre heures pour les changements sans capital.

Limites dites : le délai court jusqu'au merge sur `main`, pas jusqu'au déploiement sur le VPS (non journalisé sur
GitHub) ; un correctif se reconnaît à son titre (fix, correct, revert) ; le temps de rétablissement reste inconnu tant
qu'un correctif ne nomme pas la PR qu'il répare.
