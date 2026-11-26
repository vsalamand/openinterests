---
name: livraison
description: "Phase de livraison d'OpenInterests — à charger avant de créer une branche, ouvrir ou mettre à jour une PR, fusionner, traiter une ratification de Vincent, déployer, ou clore un chantier. Déclencheurs : « livre », « livrer », « PR », « fusionne », « merge », « je ratifie », « je valide », « déploie », « mets en production », « clôture », « c'est fini ». Étapes : worktree, test d'abord, un lot = une intégration, PR en trois points, ratification puis fusion le jour même, déploiement, produit servi relu, DORA."
---

# Livraison

Autorité : `docs/LIVRAISON.md` (« Trois niveaux de risque », « Merger »). Ce skill en est le déroulé.

## 1. Construire

- Un worktree caché depuis `origin/main` (`git worktree add .claude/worktrees/<nom> -b <branche> origin/main`) ; le
  clone visible reste sur `main`.
- **Le test d'abord** : il échoue sans le changement, puis passe. Localement, seulement
  `python3 scripts/local_tests.py` (ciblé, un processus) ; la suite entière et les parcours tournent en CI.
- Les contrôles que le changement appelle : skill `qualite`.

## 2. Regrouper

Plusieurs changements prêts en même temps : **une PR d'intégration** (`integration/<lot>`), une CI, un merge.
**La CI se demande, une fois par tête qui compte** (lot 2 du budget CI) : une PR en brouillon ne paie rien ; la
passer prête lance la suite ; une poussée sur une PR prête ne lance rien et laisse le check `tests` absent sur la
nouvelle tête — `scripts/ci_ask.sh <n>` la demande (rien si une exécution de ce SHA existe déjà), et
`merge_when_green.sh` demande lui-même sur la tête finale. Pousser d'abord tout ce qui fait la tête, puis demander une
fois. Une PR qui attend Vincent porte `stop` : le script de fusion la refuse lui-même, sans rejouer la suite ; `stop`
retiré, la CI verte de cette tête vaut toujours. Une PR paie les tests que son changement concerne
(`scripts/ci_select.py`) ; la preuve complète tourne la nuit sur `main`.

## 3. Ouvrir la PR

Description par `--body-file` (jamais de corps entre guillemets doubles) : **Result.**, **Risk.** (sans capital,
testnet, capital réel), **Proof.** (les tests qui échouent sans le changement, nommés) ; **Review.** pour du code
(outil, tête, issue) ; **Journeys.** pour ce qu'un utilisateur voit ; **Marketing review.** pour une page publique.
`scripts/merge_when_green.sh` la juge au merge, sur la tête fusionnée (`scripts/pr_says.py`). Finir par la ligne d'attribution donnée par la session.

## 4. Ratifier quand c'est requis

Une PR qui touche une exclusion de « Merger », change un parcours validé ou un écran visible attend Vincent :
- la demande dit la tête exacte et les neuf points ; une validation d'écrans se demande sur une page publiée, après
  `python3 scripts/local_tests.py --references` sur cette tête ;
- ses mots seuls valident (« Je ratifie #<n> à <tête> », « je valide ») ; un relecteur ne valide jamais ;
- **dès ses mots, la fusion part le jour même** : retirer `stop`, sortir du brouillon, réépingler et nommer ses mots en
  un seul commit (`local_tests.py --repin`, `scripts/name_validation.py`), puis fusionner. Une PR ratifiée ne reste
  jamais ouverte (le hook de démarrage la signale).

## 5. Fusionner

`/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh <n>` — par son chemin absolu, en arrière-plan si
long. Il met la branche à jour, attend la CI sur la tête finale, refuse une PR seule tant qu'une autre est prête et dit
le délai et les relances. Jamais `gh pr merge` à la main, jamais `--admin`. Un second rouge de la même cause : arrêt et
rapport. Un test instable n'est pas relancé : il est rendu déterministe dans le lot suivant.

## 6. Déployer et relire le produit servi

- **Testnet** : skill `deployer-testnet` (autorisation permanente) ; le parcours du produit servi suit (sortie 3 sur
  tout constat nouveau).
- **Mainnet** : seulement sur un GO de Vincent qui nomme le commit. Avant : la preuve complète de CE commit —
  `python3 scripts/full_suite_green.py <sha>` sort 0 (« PROVEN »). Sinon la lancer et l'attendre :
  `gh workflow run browser-nightly.yml --ref main -f sha=<sha>`. `tests.yml` lancé à la main ne prouve pas un commit :
  il ne joue pas tous les tests navigateur. La fiche (`full_suite_green.py <sha> --record`) est déposée sur la
  machine ; `deploy/mainnet-env.sh replace <sha>` (machine déjà servie) ou `apply <sha>` (première installation)
  refuse sans elle, et laisse servie la version en place. Jamais de compte, de clé ni de secret par l'agent.
- Après chaque déploiement : le SHA servi relu, `python scripts/machine/incidents.py check` sur la machine, les
  parcours touchés relus en lecture seule.

## 7. Clore un chantier

- Les cinq lignes DORA (skill `dora`) dans `docs/PILOTAGE.md`, **dites à Vincent** avec ce qu'elles changent au process
  et le chiffre qui jugera ce changement.
- `docs/PILOTAGE.md` réécrit (position, ensuite) ; `CLAUDE.md` seulement si une décision ou une convention a changé.
- Worktrees fusionnés retirés après la fusion relue (`git worktree remove`, branche supprimée, `git fetch --prune`).
- Le rapport commence par le résultat, en français ; la dépense GitHub Actions dite contre son budget
  (`python3 scripts/actions_minutes.py budget`, sortie 1 au-delà de la part du mois).

## Trace

Dans la PR et le rapport : tête fusionnée, CI (nombre de passes), ratification (ses mots, la tête), déploiement (SHA
servi, parcours), DORA.
