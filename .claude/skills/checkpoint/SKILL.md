---
name: checkpoint
disable-model-invocation: true
description: Exécute UNE mesure externe déjà autorisée par Vincent (réseau, compte public, clé qualifiée). Invocation manuelle seulement.
---

# Checkpoint externe

**Ce Skill ne se charge jamais tout seul.** Il s'invoque à la main, après
un **GO explicite de Vincent**, et il exécute **exactement une** mesure
externe déjà autorisée.

Ce qui revient à Vincent : `CLAUDE.md`, section du même nom ; Mainnet : skill `deployer-mainnet`.

## Entrées — les sept, ou rien

1. le plan externe autorisé (chemin du document) ;
2. le **commit épinglé** (sha 40) ;
3. le réseau ;
4. le compte public ;
5. la clé qualifiée (quelle clé, quel porteur) ;
6. les scénarios déclarés, nommés un par un ;
7. les bornes et les conditions d'arrêt.

Une entrée manquante arrête le checkpoint. On ne la déduit pas.

## Interdits

- modifier le code ou le plan ;
- improviser un scénario qui n'est pas déclaré ;
- charger une clé **avant** le GO ;
- poursuivre sur `UNKNOWN` — `UNKNOWN` n'est jamais `FLAT` ;
- présenter le testnet comme MVP 0.

## Sortie

- commit, run, réseau, compte public, date ;
- le résultat **relu** — jamais la valeur de retour d'un appel ;
- l'état final des ordres et des positions ;
- une mise à jour **minimale** de `docs/PILOTAGE.md` (position courante,
  prochaine décision) — pas un récit.
