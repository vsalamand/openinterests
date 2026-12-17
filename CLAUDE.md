# OpenInterests — mémoire projet

[@AGENTS.md](AGENTS.md) : les règles de livraison communes à tout harness (Claude Code, Codex, Cursor, shell humain),
leurs commandes et leurs limites ; importé ici, ce fichier n'ajoute que ce qui est propre à Claude Code.

Trade like a machine : un produit de trading sur Hyperliquid, lire les marchés, préparer, dimensionner et suivre un
trade ; les idées des systèmes déterministes sont en attente (Vincent, 2026-12-11) ; l'utilisateur décide toujours,
avec son capital et son risque. Ce n'est pas une machine à trouver de l'edge ; aucune performance n'est promise (cap : `docs/PILOTAGE.md` §1).
Un lecteur : Vincent. Répondre en français ; code, commits et docs techniques en anglais. Mainnet et Testnet tournent
chacun sur sa machine ; ce dépôt est tout le système.

## Se situer

- `docs/PILOTAGE.md` : l'état courant, les prochaines décisions, qui agit. Lu d'abord ; il se réécrit, ne s'empile pas ;
  son format en cinq points ouvre chaque conversation et chaque décision importante.
- `README.md` : l'app et le code en 30 secondes ; `docs/README.md` : la carte de `docs/`. Cadrages, maquettes et revues :
  le dépôt `openinterests-reviews` (poussé sur `main`, sans PR, par `scripts/push_reviews.py`), une décision par échange.

## Ce qui fait foi

| Chemin | Rôle |
|---|---|
| `docs/PILOTAGE.md` et le mandat qu'il désigne sous `docs/machine/` | l'état courant ; le chantier en cours, ratifié par Vincent, révisions datées en tête |
| `docs/CONTRAT-CAPITAL.md` | le contrat de capital, révision R8, protégé par son empreinte (plus bas) |
| `docs/machine/MOMENTUM-TESTNET.md`, `MAINNET-READINESS-PLAN.md`, `BETA-MAINNET-MANDATE.md`, `MAINNET-GO.md` | Testnet ; le chemin vers Mainnet ; la bêta ouverte |
| `tests/fixtures/` sous un `VALIDATED.json`, `tests/fixtures/ux/` | les écrans et textes validés par Vincent |
| `.claude/rules/` | les règles d'un domaine, chargées avec ses fichiers : `ci.md`, `mainnet.md`, `capital.md`, `ecrans.md` |
| `.claude/skills/` | les procédures : `cadrage`, `livraison`, `qualite` (les trois phases), `deployer-testnet`, `deployer-mainnet`, `dora`, `revue-produit-ux`, `verification-contradictoire`, `capture-ecrans`, `checkpoint` |
| `docs/history/`, les roadmaps v1 à v4, Machine | ce que le produit n'utilise plus ; jamais une autorité ni un argument pour l'app |

Machine est un ancien produit : l'app réutilise son noyau d'exécution et sa chaîne d'approbation, jamais ses documents.
La recherche d'edge est close (2026-09-24), le catalogue de spécialistes abandonné (2026-09-29). Le registre du
patrimoine technique, `docs/BRIQUES.md` (protégé par `tests/test_briques_registry.py`), se consulte avant toute
reconstruction, tout achat ou toute suppression : le code retiré se lit par `git show <tag>:<chemin>` aux tags
`code-before-cleanup-2026-12-11`, `code-before-cleanup-2026-11-09`, `docs-before-cleanup-2026-11-08`,
`legacy-v4-2026-09-21`. L'ancienne page de process (retirée le 2026-11-27) : `git show 2efad1c5:docs/LIVRAISON.md`.

## Ce qui revient à Vincent

Son accord seulement pour ce qui ne se défait pas (Vincent, 2026-11-27). Le reste, l'agent le fait seul, puis le dit
dans le résumé du jour (`scripts/daily_digest.py`, imprimé à chaque démarrage).

| L'agent seul | À Vincent |
|---|---|
| code, tests, CLAUDE.md, skills, règles, documents, scripts de `deploy/`, déploiements Testnet, fusions ; l'installation sur Mainnet d'un commit de `main` prouvé selon le risque (fiche locale si aucun chemin de `deploy/capital-paths.txt` n'a changé depuis le commit servi, preuve complète verte sinon), bascule comprise : fermer le commerce, remplacer, porter le commit du fichier GO sur la version servie (portée, fenêtre et origine inchangées), rouvrir, contrôler (`deploy/mainnet-swap.sh` ; Vincent, 2026-11-28 : « Nous avions revu les process pour que je ne sois pas sollicité à chaque go ») | décider d'ouvrir ou de fermer le commerce ; la portée, la fenêtre et l'origine du GO ; les clés et secrets ; le contrat de capital ; les dépenses et la facturation ; la suppression de données ; les écrans validés (les références qui changent ce que voit l'utilisateur) ; les garde-fous eux-mêmes et les scripts qui décident des effets de la bascule (la liste : ce que `scripts/pr_says.py --strict` retient ; ceux qui n'encadrent que le travail de l'agent, résumé du jour, message de démarrage, budget des relectures et des minutes, garde des tests rares, `BY_FRAMING`, se libèrent par ses mots sur le cadrage du chantier, comme les écrans validés ; Vincent, 2026-12-17 : « arrêter ce cinéma afin que tu puisses livrer de bout en bout sans validation, jusqu'à la livraison complète du cadrage validé ») |

Ce qui l'applique, sans dépendre de ce texte :
- règles `deny` de `.claude/settings.json` : `gh pr merge` à la main, `--admin`, l'édition du contrat de capital, des
  références validées et des reçus de tests (`local-green`, écrits par `local_tests.py` seul, le garde shell refusant
  aussi), la suppression d'un dépôt, la poussée sur `main`, la lecture de `.env` ;
- règles `ask` : la machine éphémère payante, le budget GitHub ; `scripts/mainnet_guard.py` : seulement une action
  destructrice sur Mainnet — données effacées, service arrêté ou relancé, GO, interrupteur ou clé écrits, secret lu, commit hors `main` (Vincent, 2026-11-30 : « je ne veux pas de garde, sauf si c'est une action destructrice de ») — et, fermé par défaut (2026-12-01), du code inline que le garde ne sait pas lire, un programme inconnu sur les dossiers de Mainnet ; `.claude/auto-mode.json` (`scripts/auto_mode.py install`) : le reste, sans clic ;
- `scripts/merge_when_green.sh <n> --proof <fichier>`, seul chemin d'une fusion, tel que `main` l'a, retient une PR qui touche la colonne de
  droite ; pour les écrans validés, `--ratified "<ses mots>" --framing <NN-dossier>` la libère, ses mots dans la conversation écrits dans ce dossier d'`openinterests-reviews` (cadrage et maquettes), cité par la ligne « Framing. » de la PR, pour toutes les PR du chantier, sans tête (cadrage 89, 2026-12-08), et de même pour les garde-fous du travail de l'agent (`BY_FRAMING`, 2026-12-17) ; pour les autres garde-fous et le capital, `--ratified "<ses mots>" --ratified-head <la tête vue>`, ses mots valant pour la demande jusqu'à sa livraison (une tête antérieure de la même PR suffit, `main` reçu et corrections de revue comprises ; Vincent, 2026-12-17) ; Mainnet accepte une fiche locale (commit, arbre, reçu local) si aucun chemin du capital (`deploy/capital-paths.txt`) n'a changé depuis le commit servi, sinon la preuve complète verte ; celle-ci part par `scripts/deliver.py` seul (`scripts/proof_dispatch_guard.py`) et chaque jour à 03:00 UTC sur la tête de `main` ; `deliver.py` joue chaque commande Mainnet sous le jugement de `scripts/mainnet_guard.py` ;
- `tests/test_harness_rules.py` échoue si l'une de ces règles ou un mécanisme de la colonne de droite disparaît.

GitHub réserve les fusions dans `main` à l’App dédiée. Chief contrôle seul son jeton et le garde sérialise ses appels
sur la machine de fusion. Le GO, le contrat de capital et les contrôles de service s’appliquent aux opérations Mainnet.

Vincent ne valide aucune commande : seul un geste destructeur réellement exécuté sur Mainnet lui demande un clic (`scripts/mainnet_guard.py`, test `test_cited_mainnet_commands_never_ask_run_ones_do`). Les fichiers s'écrivent par les outils d'édition, jamais par un heredoc.
Une demande à Vincent se présente une fois, avec la liste du skill `qualite` (§7) ; ses mots seuls valident, un
relecteur jamais. Changer cette ligne de partage ou ajouter un plugin Claude Code ou un serveur MCP : présenté une fois (2026-11-26 ;
restreint le 2026-12-09).

Le contrat de capital, `docs/CONTRAT-CAPITAL.md`, et son empreinte en vigueur — toute modification est une révision
hashée que Vincent décide ; `tests/test_harness_rules.py` la compare au fichier :

```
sha256 4b064e45f8f36590cda5fbab848468dd5bab91c5c308ca4997550e4187d504f5
```

## Décider et avancer

- Alignement, au début d'une session, avant et après un lot, avant un choix d'architecture ou une release, sans rapport
  ni accord à demander : la tâche sert-elle la promesse, existe-t-il plus simple, réutilise-t-on l'existant, le problème
  est-il réel, se rapproche-t-on d'une livraison utilisable ? Cycle : Design, Build, Test, Release, Learn, Improve.
- Dérives à corriger soi-même dès qu'on les voit : recherche d'edge, architecture générique prématurée, gates et
  autorisations inutiles, paramètres, services, documents ou process en trop, attente artificielle, perfection.
- Vérifier vite l'hypothèse qui invaliderait un gros chantier. Choisir soi-même, annoncer « Approche retenue : …, parce
  que … », avancer ; jamais un menu d'options. Solliciter Vincent seulement pour ce qui lui revient (plus haut).
- Un test réel se prépare : chaque geste demandé à un humain a d'abord été joué par l'agent. Une seule présentation à
  la livraison ; le rapport commence par le résultat ; une date se vérifie par `date -u`.

## Discipline

- La chaîne de preuve : affirmation, observable, preuve, horodatage. La preuve est proportionnée au risque (skill
  `livraison`, §1).
- Tout bug du capital ou d'un parcours essentiel devient un test avant d'être corrigé ; un cas rare de mise en page,
  jamais : une limite (Vincent, 2026-12-07 : « N'optimise pas pour les edge cases » ; `scripts/test_impact_guard.py`).
- Un mauvais résultat économique est un résultat, jamais une raison de modifier le protocole.
- Une position par `(coin, hypothèse)` ; `UNKNOWN` n'est jamais `FLAT` ; la clé d'exécution n'est jamais la clé maître.
- Aucun code sans son nom dans un texte qu'un humain lit : chaque étiquette (« R9 », « L4a-1 ») donne son nom
  compréhensible à sa première occurrence.
- DORA est le standard permanent de performance technique (Vincent, 2026-09-21) : skill `dora`.

## Livrer

Branche, `scripts/local_tests.py` vert, PR qui dit Result, Risk, Proof (mots libres), revue indépendante de la tête et de la base, puis `scripts/deliver.py <n> --review "<reçu qui nomme head <sha> et base <sha>>"` : preuve de fusion composée, `merge_when_green.sh`, puis une des deux voies, choisie par les fichiers (skill `livraison`).
- Voie rapide, aucun chemin de `deploy/capital-paths.txt` changé depuis le commit servi : fiche locale, installation, aucune preuve par livraison ; la preuve complète quotidienne de la tête de `main` (03:00 UTC) couvre toutes les livraisons rapides servies depuis la dernière prouvée (Vincent, 2026-12-17 : « oui si c'est la reco ») : verte, elles sont prouvées ; rouge sur un test du produit, `deliver.py --resume` remet la dernière version prouvée (`mainnet-swap.sh <sha> --rollback`), aucune livraison avant. Limite acceptée : un défaut de la voie rapide peut rester servi jusqu'à la preuve du jour, lue par `deliver.py --resume` ou la livraison suivante (une session qui démarre la dit) ; une preuve perdue ou annulée avant ses tests ne répond rien, celle du lendemain rejoue la tête. Une livraison à la fois pendant son installation : `deliveries/PENDING.json` ; `deliver.py --resume` la poursuit ; un retour arrière raté est dit à chaque démarrage.
- Voie capital (ordres, exécution, compte, signature, clés, `deploy/`, `scripts/machine/`, dépendances, configurations des stratégies, `deliver.py`, tout fichier ajouté sous `src/`, la livraison qui suit un retour arrière) : preuve complète verte avant l'installation, revue adverse. Seuls les chemins listés : un fichier qui importe le capital passe en voie rapide, risque accepté par Vincent le 2026-12-15 (« Non, je préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. »).
- Cible : 20 min de la demande au produit servi sur la voie rapide, mesurée par `~/.cache/openinterests/deliveries/*.json`, lue chaque semaine avec DORA. Un test instable va dans `tests/quarantine.txt` (daté, 14 jours, jamais un test du capital ni des garde-fous), hors des suites sauf la preuve de la voie capital, dit au résumé du jour.
- Règle anti-cliquet : un contrôle n'entre que si un autre sort, par les mots de Vincent ; un contrôle qui n'a arrêté aucun défaut du produit en 30 jours est retiré à la revue hebdomadaire.

Les contrôles : skill `qualite`. Le hook de démarrage (`scripts/session_rules.py`) dit les règles en vigueur, la livraison, le dernier parcours du produit servi et le résumé du jour. Testnet se déploie en autonomie (skill `deployer-testnet`), sans compte, clé ni capital. GitHub porte tout travail durable ; un seul clone visible (`~/Claude/openinterests`), worktrees cachés sous `.claude/worktrees/`, retirés après la fusion relue.

## Environnement

- Python de ce Mac : 3.9 par défaut ; la suite se lance en 3.12 (`~/.cache/openinterests/venv312`). Ne pas « corriger »
  pour 3.9 une syntaxe écrite pour le Python des machines.
- Campagnes de mutations : jamais sur le Mac ; machine éphémère (`docs/DEVBOX.md`), seulement quand Vincent la demande.
- GitHub Actions : ce qui tourne et quand, `AGENTS.md`. Un job qui échoue en quelques secondes sans journal donne sa cause dans l’annotation.
- Frais Hyperliquid (2026-08-31) : taker 0,045 %, maker 0,015 %, funding horaire. Bougies : `v` en unités de base ;
  `v × close` n'estime le volume en dollars qu'à −3,5 % à +6,7 % près.
- Node : celui de nvm, dans le `PATH` de tout shell par `~/.zshenv` (Codex et les serveurs MCP en dépendent).

```
PYTHONPATH=src:. nice -n 19 ~/.cache/openinterests/venv312/bin/python -m pytest <tests nommés> -m render
python3 scripts/daily_digest.py [--day <AAAA-MM-JJ>]                   # ce qui a fusionné, pourquoi, minutes
python3 scripts/name_validation.py --entry <clé> --words "« ses mots »" --head <tête> --from "<PR, écrans>"
```
