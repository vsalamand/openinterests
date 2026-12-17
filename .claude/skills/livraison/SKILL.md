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
  (ciblé, quatre processus au plus ; les tests navigateur des fichiers concernés y tournent d'office : un test changé
  en entier, et un test par fichier tiré par hachage stable, dits avec le chemin qui les concerne), aucune CI ne les
  joue avant la fusion, et la suite entière ne tourne jamais sur ce Mac (quand elle tourne : `AGENTS.md`). La fusion
  exige le reçu vert de l'arbre exact de la tête ; aucun hook ne contrôle la poussée (circuit allégé, 2026-12-15). Un
  test instable (rouge, puis vert quand son fichier rejoue) va dans `tests/quarantine.txt`, daté (`AAAA-MM-JJ <id>`),
  pour 14 jours ; jamais un test qui importe directement ou nomme un module listé du capital ou un script garde-fou.
- La preuve selon le risque :

| niveau | exemples | preuve avant merge | avant usage réel |
|---|---|---|---|
| sans capital | outillage, documents, pages sans ordre, tests | un test qui échoue sans le changement ; la preuve locale ; la revue indépendante ; la PR en trois points | rien de plus |
| testnet | ce que Testnet exécute | idem, plus les mutations ciblées du défaut tuées (skill `qualite`, §3) | autorisation permanente Testnet |
| capital réel | ordres, protections, clé, signature, isolation des comptes ; pour la preuve Mainnet, tout chemin listé dans `deploy/capital-paths.txt` | idem, plus la revue adverse (agent `relecteur-adverse`, Fable) | la preuve complète du commit verte, puis l'installation sous le GO en vigueur |

- Les contrôles que le changement appelle : skill `qualite`.
- Le brief d'un agent qui construit ou corrige cite son cadrage ou dit ce qui a été lu ; la PR dit la cause dans
  « **Result.** » ou « **Proof.** », en mots libres.

## 2. Regrouper, et ménager la CI et ce Mac

Une PR ordinaire joue les tests concernés sur le Mac avec `python3 scripts/local_tests.py --base <sha-base>`,
en priorité basse et sur quatre processus au plus. Le relecteur indépendant approuve les SHA complets de tête et de base.
Une PR qui attend Vincent porte `stop`. Les PR prêtes qui touchent les mêmes fichiers se regroupent en une PR
d’intégration (`integration/<lot>`). La preuve complète est réservée à un candidat Mainnet fusionné.

## 3. Ouvrir la PR

Description par `--body-file` : « **Result.** », « **Risk.** » (sans capital, testnet, capital réel), « **Proof.** »
(les tests qui échouent sans le changement, nommés), en mots libres ; rien d'autre n'est exigé (circuit allégé,
2026-12-15). `scripts/merge_when_green.sh` vérifie ces trois lignes au merge (`scripts/pr_says.py`). La ligne « Result. » est
celle que le résumé du jour reprend : elle dit ce qui change et pourquoi. Finir par la ligne d'attribution de la session.

## 4. Ce qui revient à Vincent

Une PR qui touche sa colonne — le contrat de capital, une référence validée (`tests/fixtures/` sous un
`VALIDATED.json`, `tests/fixtures/ux/`, `tests/test_ux_coverage.py`), un chemin qui nomme un secret, les garde-fous
eux-mêmes (`.claude/settings.json`, `.claude/auto-mode.json`, les scripts de ses hooks, `pr_says.py`, `merge_when_green.sh`,
`tests/test_harness_rules.py`) — est retenue par le script, qui lit la liste de `pr_says.py` telle que `origin/main`
l'a. Les garde-fous du travail de l'agent (`BY_FRAMING` : `session_rules.py`, `daily_digest.py`, `actions_minutes.py`,
`review_budget.py`, `test_impact_guard.py`) se libèrent par ses mots sur le cadrage du chantier, comme une référence
validée (Vincent, 2026-12-17). Pour les autres garde-fous et le capital (`pr_says.py --strict` : contrat, chemin de secret, `settings.json`,
`auto-mode.json`, scripts des autres hooks, `pr_says.py`, `merge_guard.py`, `merge_when_green.sh`, `tests/test_harness_rules.py`,
`deploy/mainnet-swap.sh`, `deploy/mainnet-env.sh`, `deploy/capital-paths.txt`, `scripts/deliver.py`,
`tests/conftest.py`), ses mots portent sur la tête
exacte : `merge_when_green.sh <n> --proof <fichier> --ratified "<ses mots>" --ratified-head <sha vu>`. Pour les
références validées, ses mots se recueillent une fois par chantier, sur le cadrage et les maquettes, jamais sur une
tête (cadrage 89-livraison-continue, 2026-12-08 : « je ne veux pas avoir à ratifier chaque PR ») :
- la demande présente le cadrage et les maquettes, un dossier d'`openinterests-reviews` (`<NN>-…`), avec les trois
  points (skill `qualite`, §7) ; une validation d'écrans se demande sur une page publiée ; un chantier qui touche le
  capital, les clés, le GO ou une dépense le dit dans son cadrage ;
- ses mots seuls valident (« ok », « go », « je valide » sur le cadrage présenté) ; un relecteur ne valide jamais ;
  ils s'écrivent tels quels dans un `.md` du dossier, en citation entière entre guillemets français (« ses mots ») :
  le garde ne compte qu'une citation dont le contenu est exactement ses mots, jamais un mot pris dans le texte ;
- ensuite chaque PR du chantier part sans lui : sa ligne « **Framing.** » cite le dossier, puis réépingler et nommer
  ses mots (`local_tests.py --repin`, `scripts/name_validation.py`) et
  `merge_when_green.sh <n> --proof <fichier> --ratified "<ses mots>" --framing <NN-dossier>`. Le réépinglage, la
  fusion et la livraison Mainnet suivent sans nouvelle demande. Le classifieur de mode automatique applique les mots
  de Vincent écrits dans la conversation.

Tout le reste — code, tests, CLAUDE.md, skills, règles, documents, scripts de `deploy/` — ne lui est pas
demandé.

## 5. Fusionner

Chief exécute `scripts/merge_when_green.sh <n> --proof <fichier>` depuis le clone de confiance. Le garde et la
liste des chemins réservés viennent de la base exacte de `main`. Le contrat de preuve et le fonctionnement du
jeton de fusion figurent dans le [mode opératoire](../../../docs/ci-pilote.md). Le garde refuse une revue ou
une preuve périmée par un changement de tête ou de base, un brouillon, `stop`, `checkpoint` et une description
incomplète. `gh pr merge` à la main et `--admin` restent des règles deny.

## 6. Déployer et relire le produit servi

- Testnet : skill `deployer-testnet` (autorisation permanente) ; le parcours du produit servi suit (sortie 3 sur tout
  constat nouveau).
- Mainnet : le dernier commit d'un chantier livré, dès sa fiche écrite, sans le demander, en suivant les
  étapes du skill `deployer-mainnet` (invocable à la main seulement ; `deploy/mainnet-swap.sh`) ; le résumé du jour le dit.
- **Un seul enchaînement** (circuit allégé, Vincent 2026-12-15) : `python3 scripts/deliver.py <PR> --review "<reçu de
  la revue, qui nomme head <sha> et base <sha> lus>"` (refusé s'ils ne sont plus la tête et `origin/main`) compose la preuve de fusion (tête, base, reçu local de l'arbre de la tête, reçu de la revue), fusionne
  par `merge_when_green.sh`, puis prend une des deux voies, choisie par les fichiers. Voie rapide, aucun chemin de
  `deploy/capital-paths.txt` changé depuis le commit servi : la fiche locale (le commit, son arbre, son reçu local),
  l'installation, sans preuve par livraison (Vincent, 2026-12-17 : « oui si c'est la reco ») ; la preuve complète
  quotidienne de la tête de `main` (03:00 UTC) couvre toutes les livraisons rapides servies depuis la dernière prouvée :
  `deliver.py --resume` la lit, verte elles sont prouvées, rouge sur un test du produit (ou sans test nommé) la
  dernière version prouvée est remise (`mainnet-swap.sh <sha> --rollback`) et aucune livraison ne part avant. Une
  livraison à la fois (revue 1 du circuit) : `PENDING.json` sous `~/.cache/openinterests/deliveries/` la tient pendant
  son installation ou un retour arrière ; toute autre est
  refusée et `deliver.py --resume` la poursuit (une bascule jamais lue DONE : la machine est lue, jamais devinée ; un échec de déclenchement ou de lecture de la preuve n'est pas un rouge ; la preuve de la voie capital joue la quarantaine) ; un retour arrière raté reste
  `rollback_failed`, dit à chaque démarrage, et la machine garde la marque du retour arrière (`mainnet-swap.sh <sha>
  --rollback`) jusqu'à une preuve complète verte. Voie capital (un chemin listé, un fichier ajouté sous `src/`, la
  livraison qui suit un retour arrière, ou le commit servi, sa liste ou le diff inconnus ; un fichier qui importe
  seulement le capital n'en est pas : risque accepté par Vincent le 2026-12-15, « Non, je préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. ») : la preuve complète d'abord, suivie tâche par tâche jusqu'à sa fin, jamais annulée, puis
  l'installation. Jamais à la main (`scripts/proof_dispatch_guard.py`) ; elle tourne aussi chaque jour sur la tête de `main`.
  `deliver.py` joue lui-même chaque geste Mainnet, un à un et visible, chacun jugé d'abord par
  `scripts/mainnet_guard.py` dans son propre processus : une commande que le garde demanderait à Vincent n'est jamais
  jouée, la chaîne s'arrête (aucun enveloppeur).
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

Dans la PR et le rapport : tête fusionnée, CI (nombre de passes), ratification seulement pour sa colonne (ses mots, le
dossier de cadrage), preuve Mainnet (locale ou complète, et pourquoi), déploiement (SHA servi, parcours), DORA.
