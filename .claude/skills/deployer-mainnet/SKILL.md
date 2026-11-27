---
name: deployer-mainnet
disable-model-invocation: true
description: "Installer ou remplacer un commit de main sur la machine Mainnet d'OpenInterests, après le GO de Vincent qui nomme ce commit : preuve complète du commit, sa fiche déposée, deploy/mainnet-env.sh replace ou apply, contrôles. Invocation manuelle seulement : une installation Mainnet ne se défait pas."
---

# Déployer sur Mainnet

Une installation ou un remplacement sur Mainnet revient à Vincent (CLAUDE.md, « Ce qui revient à Vincent ») : ce skill
ne part que sur son GO qui nomme le commit, ses mots cités dans le rapport. Toute commande SSH vers la machine Mainnet
lui est demandée par le harnais (règle `ask` de `.claude/settings.json`). Jamais de compte, de clé, de secret, ni
l'interrupteur de commerce ou le fichier GO par l'agent : ce sont ses gestes (`docs/machine/MAINNET-GO.md`).

## Entrées

1. le GO de Vincent, ses mots, nommant le commit (sha) ;
2. ce commit sur `origin/main` ;
3. la machine (`docs/PILOTAGE.md` la nomme).

Une entrée manquante arrête. On ne la déduit pas.

## Étapes

1. La preuve complète de ce commit : `python3 scripts/full_suite_green.py <sha>` sort 0 (« PROVEN »). Sinon la lancer
   et l'attendre : `gh workflow run browser-nightly.yml --ref main -f sha=<sha>`. `tests.yml` lancé à la main ne prouve
   pas un commit : il ne joue pas tous les tests navigateur.
2. Sa fiche : `python3 scripts/full_suite_green.py <sha> --record`, déposée sur la machine ; `deploy/mainnet-env.sh`
   l'exige (`proof_holds`).
3. `deploy/mainnet-env.sh replace <sha>` (machine déjà servie) ou `apply <sha>` (première installation) ; il refuse
   sans la fiche et laisse servie la version en place.
4. Contrôles : le SHA servi relu, `python scripts/machine/incidents.py check`, les parcours touchés relus en lecture
   seule, sans aucun ordre.

## Sortie

Le SHA servi, la preuve et sa fiche, les contrôles, les mots du GO ; `docs/PILOTAGE.md` mis à jour (position, ensuite).
Un contrôle qui échoue : la version précédente reste ou revient (`replace` sur le commit précédent), et cela se dit.
