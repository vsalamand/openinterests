---
name: deployer-mainnet
disable-model-invocation: true
description: "Installer ou remplacer un commit de main sur la machine Mainnet d'OpenInterests prouvé selon le risque (preuve complète verte, ou fiche locale de scripts/deliver.py) : sa fiche déposée, deploy/mainnet-swap.sh (fermer le commerce, remplacer, porter le commit du GO, rouvrir, contrôler) ou deploy/mainnet-env.sh apply, contrôles. Le geste de l'agent depuis le 2026-11-28 ; invocable à la main par Vincent."
---

# Déployer sur Mainnet

Installer sur Mainnet un commit de `main` prouvé selon le risque (preuve complète verte, ou fiche locale de
`scripts/deliver.py` si tout le diff depuis le commit servi est listé sans capital) est le geste de l'agent (Vincent,
2026-11-28 : « Nous avions revu les process pour que je ne sois pas sollicité à chaque go ») ; le résumé du jour le dit.
Les commandes SSH vers la machine Mainnet ne demandent plus de clic : les règles du mode automatique
(`.claude/auto-mode.json`) laissent passer lectures et installation d'un commit de `main` ; `scripts/mainnet_guard.py`
ne demande son clic que pour une action destructrice (Vincent, 2026-11-30 : « je ne veux pas de garde, sauf si c'est
une action destructrice de ») : données supprimées ou écrasées, service arrêté ou relancé hors bascule, écriture de
l'interrupteur, d'un fichier GO ou d'une clé, secret lu, commit hors `main` ; et, fermé par défaut, du code inline que
le garde ne sait pas lire (un Python qui ne fait que lire et imprimer passe), un programme inconnu sur les dossiers de
Mainnet. Restent à Vincent :
décider d'ouvrir ou de fermer le commerce, écrire un GO ou changer sa portée, sa fenêtre ou son origine, les comptes, clés
et secrets, le contrat de capital (`docs/machine/MAINNET-GO.md`).

## Entrées

1. un commit sur `origin/main`, le dernier d'un chantier livré ;
2. la machine (`docs/PILOTAGE.md` la nomme) et son accès (`~/.cache/openinterests/mainnet-gestes/acces/ssh_config`).

Une entrée manquante arrête. On ne la déduit pas.

## Étapes

Les étapes 1 à 4 s'enchaînent seules : `python3 scripts/deliver.py <PR> --review "<reçu>"` (ou `--sha <sha>`) joue
lui-même les gestes Mainnet, un à un, chacun jugé d'abord par `scripts/mainnet_guard.py` ; ce qui suit dit ce qu'il fait
et se rejoue à la main si la chaîne s'arrête. Arrêtée après l'installation, elle laisse
`~/.cache/openinterests/deliveries/PENDING.json` : `python3 scripts/deliver.py --resume` la poursuit, rien d'autre
n'est livré entre-temps.


1. La preuve de ce commit, selon le risque (circuit allégé, 2026-12-15), choisie par `deliver.py` sur le diff depuis
   le commit servi : aucun chemin de `deploy/capital-paths.txt`, la fiche locale (commit, arbre, reçu local), la
   preuve complète quotidienne de la tête de `main` après l'installation, la dernière version prouvée remise sur un
   test du produit rouge (`deliver.py --resume`) ; un chemin
   du capital, la preuve complète d'abord, que `deliver.py` lance et attend, jamais à la main
   (`scripts/proof_dispatch_guard.py`). `tests.yml` lancé à la main ne prouve pas un commit. Une preuve rouge : sa
   cause lue d'abord (skill `qualite`).
2. Sa fiche, déposée sur la machine sous `/etc/openinterests-mainnet/proofs/<sha>.json` ; `deploy/mainnet-env.sh`
   l'exige (`proof_holds` : la complète toute verte, ou la locale si le clone lit le même arbre, si le commit descend
   de la version servie et si aucun chemin de leur diff n'est un chemin du capital).
3. Le commit sur la machine : un paquet git déposé sous `/root/` (`scp … mnew:/root/`), `git -C /root/openinterests fetch -q
   /root/<nom>.bundle …`, puis `git -C /root/openinterests merge --ff-only <sha>` — sans clic (`scripts/mainnet_guard.py`).
4. Machine déjà servie, commerce ouvert : `bash /root/openinterests/deploy/mainnet-swap.sh <sha>` — la copie du clone,
   jamais une copie déposée ailleurs (le garde demande alors le clic de Vincent) —, lancé détaché
   (`systemd-run --unit=oi-swap-<stamp> --property=StandardOutput=file:/root/oi-swap-<stamp>.log …`), son journal lu
   jusqu'à `DONE` ou `STOP`. Ses sorties : 0 servi et rouvert ; 1 rien fait ; 2 rouvert sur la version d'avant ;
   3 commerce laissé fermé (Mainnet peut-être non servi, GO changé par Vincent pendant la bascule, version qui ne répond
   pas) ; 4 réouverture échouée, commerce refermé : lire les unités ; 3 et 4 se disent à Vincent aussitôt ; 5 rouvert, mais remplacement refusé ou contrôle en échec. Commerce fermé : `deploy/mainnet-env.sh replace <sha>`, sans le rouvrir. Première
   installation : `apply <sha>`. Chacun refuse sans la fiche et laisse servie la version en place. Sans clic : la
   bascule, `check`, `inspect`, et `replace`, `prepare`, `landing` sur un commit de `main` ; `apply`, `rollback`, `keys`,
   `switch`, `site` demandent le clic de Vincent (`scripts/mainnet_guard.py`).
5. Contrôles : le SHA servi relu, le GO lu par la bascule elle-même dans son journal (« a GO for the commit served » ;
   le fichier GO se lit aussi sans clic, jamais `trading.env`, `approval.env` ni `paper.env`, des secrets),
   les incidents de Mainnet par `bash /root/openinterests/deploy/mainnet-env.sh inspect` (sans clic ; il lit `/var/lib/openinterests-mainnet-alerts`, le registre de l'alerte Mainnet ;
   un `incidents.py check` nu lit le registre de Testnet : « 0 open » n'y dit rien de Mainnet, relevé le 2026-11-30),
   les pages servies relues en
   lecture seule, sans aucun ordre.

## Sortie

Le SHA servi, la preuve et sa fiche, le journal de la bascule, les contrôles ; `docs/PILOTAGE.md` mis à jour (position,
ensuite). Un contrôle qui échoue : la version précédente reste ou revient (`deploy/mainnet-swap.sh` sur le commit
précédent), et cela se dit. Une sortie 3 ou 4 laisse le commerce fermé, sans sortie par nos pages jusqu'à ce que Vincent le rouvre : elle se dit
à Vincent aussitôt, avec sa cause lue dans le journal.
