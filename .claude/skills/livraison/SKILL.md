---
name: livraison
description: "Avant de créer une branche, ouvrir ou mettre à jour une PR, fusionner, traiter une ratification de Vincent, déployer ou clore un chantier d'OpenInterests : worktree, test d'abord, un lot = une intégration, PR en trois points, fusion autonome par le script (sauf la colonne de Vincent), résumé du jour, déploiement, produit servi relu, DORA. Déclencheurs : « livre », « livrer », « PR », « fusionne », « merge », « je ratifie », « je valide », « déploie », « mets en production », « clôture », « c'est fini »."
---

# Livraison

L'agent intègre jusqu'au résultat livré. Son accord, Vincent ne le donne que pour ce qui ne se défait pas (CLAUDE.md,
« Ce qui revient à Vincent ») ; tout le reste fusionne sur sa preuve, puis se dit dans le résumé du jour.

## 1. Construire

- Un worktree caché depuis `origin/main` (`git worktree add .claude/worktrees/<nom> -b <branche> origin/main`) ; le
  clone visible reste sur `main`. Jamais `git stash` nu, jamais `git checkout` pour annuler : commiter d'abord.
- Le test d'abord : il échoue sans le changement, puis passe. Localement, seulement `python3 scripts/local_tests.py`
  (ciblé, un processus ; les fichiers de test que le changement modifie y tournent entiers, parcours compris) ; la
  suite entière et les autres parcours tournent en CI. Aucune poussée sans lui : le hook `scripts/push_guard.py` refuse
  un `git push` dont l'arbre n'a pas été vert sous `local_tests.py` (Vincent, 2026-11-29 : « de l'assurance et un
  système automatique »).
- La preuve selon le risque :

| niveau | exemples | preuve avant merge | avant usage réel |
|---|---|---|---|
| sans capital | outillage, documents, pages sans ordre, tests | un test qui échoue sans le changement ; la CI verte ; la PR en trois points | rien de plus |
| testnet | ce que Testnet exécute | idem, plus les mutations ciblées du défaut tuées (skill `qualite`, §3) | autorisation permanente Testnet |
| capital réel | ordres, protections, clé, signature, isolation des comptes | idem, plus la revue adverse (agent `relecteur-adverse`, Fable) | la preuve complète du commit verte, puis l'installation par l'agent (skill `deployer-mainnet`) sous le GO en vigueur |

- Les contrôles que le changement appelle : skill `qualite`.
- Le brief d'un agent qui construit ou corrige cite son cadrage (`CADRAGE.md`, `openinterests-reviews/<NN>-…`) ou dit
  « Cause : <ce qui a été lu> », de même tout message qui réoriente un agent déjà lancé — le hook `Agent` et
  `SendMessage` (`scripts/brief_guard.py`) refuse sinon ; une PR de correctif porte
  « **Cause.** », une nouvelle source, un collecteur ou un service « **Framing.** » citant son cadrage (`pr_says.py`).

## 2. Regrouper, et ménager la CI et ce Mac

Plusieurs changements prêts en même temps : une PR d'intégration (`integration/<lot>`), une CI, un merge (le script
refuse une PR seule tant qu'une autre est prête). La CI se demande une fois par tête qui compte : une PR en brouillon
ne paie rien ; la passer prête lance la suite ; une poussée sur une PR prête ne lance rien — `scripts/ci_ask.sh <n>` la
demande (rien si une exécution de ce SHA existe), et `merge_when_green.sh` demande lui-même sur la tête finale. Pousser
d'abord tout ce qui fait la tête, puis demander une fois. Une PR qui attend Vincent porte `stop`. Une PR paie les tests
que son changement concerne (`scripts/ci_select.py`) ; la preuve complète tourne la nuit sur `main`
(`browser-nightly.yml`). Jamais de suite entière sur le Mac ni sur le VPS.

## 3. Ouvrir la PR

Description par `--body-file` : « **Result.** », « **Risk.** » (sans capital, testnet, capital réel), « **Proof.** »
(les tests qui échouent sans le changement, nommés) ; « **Review.** » pour du code (outil, tête, issue) ;
« **Journeys.** » pour ce qu'un utilisateur voit ; « **Marketing review.** » pour une page publique.
`scripts/merge_when_green.sh` la juge au merge, sur la tête fusionnée (`scripts/pr_says.py`). La ligne « Result. » est
celle que le résumé du jour reprend : elle dit ce qui change et pourquoi. Finir par la ligne d'attribution de la session.

## 4. Ce qui revient à Vincent

Une PR qui touche sa colonne — le contrat de capital, une référence validée (`tests/fixtures/` sous un
`VALIDATED.json`, `tests/fixtures/ux/`, `tests/test_ux_coverage.py`), un chemin qui nomme un secret, les garde-fous
eux-mêmes (`.claude/settings.json`, `.claude/auto-mode.json`, les scripts de ses hooks, `pr_says.py`, `merge_when_green.sh`,
`tests/test_harness_rules.py`) — est retenue par le script, qui lit la liste de `pr_says.py` telle que `origin/main`
l'a. Elle se présente une fois :
- la demande dit la tête exacte et les neuf points (skill `qualite`, §7) ; une validation d'écrans se demande sur une
  page publiée, après `python3 scripts/local_tests.py --references` sur cette tête ;
- ses mots seuls valident (« ok », « go », « je valide » sur la tête présentée) ; un relecteur ne valide jamais ;
- dès ses mots, la fusion part le jour même : retirer `stop`, sortir du brouillon, réépingler et nommer ses mots en un
  seul commit (`local_tests.py --repin`, `scripts/name_validation.py`), puis
  `merge_when_green.sh <n> --ratified "<ses mots>" --ratified-head <sha de la tête qu'il a vue>` — ils couvrent les
  chemins réservés vus au départ et cette tête : un chemin réservé ajouté ensuite, ou modifié depuis cette tête
  (comparée en local, sans plafond), est retenu à nouveau ; le classifieur du mode automatique ne laisse passer cet appel que sur ses mots écrits
  dans la conversation (`.claude/auto-mode.json`), et `scripts/mainnet_guard.py` ne demande aucun clic pour une fusion : il ne retient qu'une action destructrice sur
  Mainnet (Vincent, 2026-11-30 : « je ne veux pas de garde, sauf si c'est une action destructrice de »). Une PR ratifiée ne reste jamais ouverte (le hook de démarrage la signale).

Tout le reste — code, tests, workflows, CLAUDE.md, skills, règles, documents, scripts de `deploy/` — ne lui est pas
demandé.

Le script de fusion se relance lui-même tel que `main` l'a (récupéré par `refs/heads/main`, refus si la récupération
échoue) et juge avec le `pr_says.py` de `main`. Ces garde-fous rattrapent les erreurs et la dérive, pas un agent qui
chercherait à les contourner : l'agent tient le jeton GitHub et les clés SSH de Vincent ; les vraies séparations sont
son GO (sa portée, sa fenêtre) et son contrat de capital, et les contrôles sur la machine (fiche de preuve, interrupteur
de commerce, fichier GO lu à chaque entrée).

## 5. Fusionner

`/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh <n>` — par son chemin absolu, en arrière-plan si
long. Il refuse un brouillon, `stop` ou `checkpoint` et la colonne de Vincent (au départ et juste avant de fusionner),
met la branche à jour, puis classe le diff réel de la tête finale. Le circuit complet exige la dernière preuve de
`main` verte et démarrée dans la fenêtre hebdomadaire de 180 heures. En cas de rouge, l'exception existante couvre
la PR qui le répare (`--repairs-night "<raison>"`). Une preuve de remplacement se demande avec
`gh workflow run browser-nightly.yml --ref main`. Le garde attend la CI sur la tête finale, juge la description
et indique le délai, les relances et les minutes. `gh pr merge` à la main et `--admin` sont des
règles deny. Un second rouge de la même cause : arrêt et rapport. Un test instable n'est pas relancé (`gh run rerun` refusé par `scripts/push_guard.py`) : il est rendu
déterministe dans le lot suivant.

## 6. Déployer et relire le produit servi

- Testnet : skill `deployer-testnet` (autorisation permanente) ; le parcours du produit servi suit (sortie 3 sur tout
  constat nouveau).
- Mainnet : le dernier commit d'un chantier livré, dès sa preuve complète verte, sans le demander, en suivant les
  étapes du skill `deployer-mainnet` (invocable à la main seulement ; `deploy/mainnet-swap.sh`) ; le résumé du jour le dit.
- **Un seul enchaînement pour le candidat** (discovery 79) : `python3 scripts/deliver.py <PR>` fusionne (par
  `merge_when_green.sh`), lance aussitôt la preuve complète sur le commit de fusion et l'attend, écrit la fiche et le
  paquet, puis imprime les gestes Mainnet exacts, lancés un à un et visibles (le garde les juge ; aucun enveloppeur).
  Chaque étape est horodatée dans `~/.cache/openinterests/deliveries/<sha>.json` ; `--served <sha>` date la mise en
  service, après les contrôles.
- Après chaque déploiement : le SHA servi relu, les incidents (Testnet : `incidents.py check` ; Mainnet :
  `mainnet-env.sh inspect`, qui lit son propre registre — skill `deployer-mainnet`), les
  parcours touchés relus en lecture seule.

## 7. Le résumé du jour, et clore un chantier

- `python3 scripts/daily_digest.py [--day <AAAA-MM-JJ>]` : ce qui a fusionné, la ligne « Result. » de chaque PR, ses
  minutes. Le hook de démarrage l'imprime pour la veille et le jour ; il remplace la ratification avant.
- DORA, standard permanent (Vincent, 2026-09-21) : cinq lignes par semaine et à chaque clôture (skill `dora`), dites à
  Vincent avec ce qu'elles changent au process et le chiffre qui jugera ce changement.
- `docs/PILOTAGE.md` réécrit (position, ensuite) ; `CLAUDE.md` seulement si une décision ou une convention a changé.
- Worktrees fusionnés retirés après la fusion relue (`git worktree remove`, branche supprimée, `git fetch --prune`).
- Le rapport commence par le résultat, en français ; la dépense GitHub Actions dite contre son budget
  (`python3 scripts/actions_minutes.py budget`).

## Trace

Dans la PR et le rapport : tête fusionnée, CI (nombre de passes), ratification seulement pour sa colonne (ses mots, la
tête), déploiement (SHA servi, parcours), DORA.
