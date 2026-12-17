# Validation locale et fusion protégée

## Preuve d’une PR ordinaire

Le builder met la tête à jour sur la base qu’il va tester et vérifie que le worktree est propre. Il joue
`python3 scripts/local_tests.py --base <sha-base>` et les tests nommés par le risque du diff. Les tests
navigateur des fichiers concernés y tournent d'office selon son plan : un test changé en entier, un test par fichier
tiré par hachage stable, chacun dit avec le chemin qui le concerne. Il conserve les commandes, les résultats et les
deux SHA dans le reçu de test. La revue indépendante lit le diff du **même couple**, analyse les cas hors sélection,
consigne son verdict et identifie sa session. Le relecteur est une session à contexte neuf, distincte de celle
du builder ; après une correction, il relit le seul delta. La revue indépendante avant fusion se fait avec Claude
Opus. Sonnet est permis pour les relectures intermédiaires de routine pendant l’itération. Codex ne relit pas. Les
règles de livraison communes à tout harness sont dans [`AGENTS.md`](../AGENTS.md), qui porte la même règle.
Chief vérifie les reçus de ces sessions et constitue le fichier de preuve. Les champs du fichier permettent de
vérifier le lien entre les deux reçus et la PR. L’autorité des reçus vient de Chief et de sa lecture des sources.

```json
{
  "repository": "vsalamand/openinterests",
  "pr": 123,
  "head": "<sha complet de tête>",
  "base": "<sha complet de main>",
  "builder": "<session builder>",
  "local": {
    "head": "<même tête>",
    "base": "<même base>",
    "verdict": "pass",
    "commands": ["python3 scripts/local_tests.py --base <sha-base>"],
    "receipt": "<lien stable vers les résultats>"
  },
  "review": {
    "head": "<même tête>",
    "base": "<même base>",
    "verdict": "approve",
    "reviewer": "<session indépendante>",
    "receipt": "<lien stable vers l’approbation>"
  }
}
```

Après deux passes, la troisième étant refusée par `scripts/review_budget.py`, le tri du builder tient lieu
d’approbation (Vincent, 2026-12-07) : `"verdict": "triaged"`, `"passes": 2`, et `"triage"` liste chaque constat de
la dernière passe, `{"finding", "outcome": "fixed", "test"}` ou `{"finding", "outcome": "limit", "line"}`.

Chief lance `scripts/merge_when_green.sh <PR> --proof <json> --check-only` depuis le clone de confiance pour
relire l’état. Avec le jeton d’installation et sans `--check-only`, le garde relit les règles et la paire sous
verrou, puis envoie la tête comme condition GitHub. Si l’un des deux SHA change, le builder actualise sa branche
et rejoue la preuve. La revue approuve ensuite la nouvelle paire. Les changements de production suivent
`python3 scripts/deliver.py <PR> --review "<reçu de la revue>"`, qui compose ce fichier (la tête lue sur GitHub, la
base sur `origin/main`, le reçu local de l’arbre de la tête, le reçu de la revue, qui nomme `head <sha>` et
`base <sha>` lus et est refusé s’ils ne sont plus ceux-là) avant de fusionner ; `--proof <json>`
reste possible (pour un SHA déjà fusionné : `python3 scripts/deliver.py --sha <sha-fusionné>`). La description de la
PR dit « **Result.** », « **Risk.** », « **Proof.** », en mots libres ; rien d’autre n’est exigé (circuit allégé,
Vincent 2026-12-15).

Une PR qui touche une référence validée par Vincent se fusionne avec `--ratified "<ses mots>" --framing <NN-dossier>` : ses mots
dans la conversation valident le cadrage et les maquettes d’un dossier d’`openinterests-reviews`, que la ligne
« **Framing.** » de la PR cite (`scripts/pr_says.py --framing`) ; ils valent pour toutes les PR du chantier, sans tête
(cadrage 89-livraison-continue, 2026-12-08), à condition que ces mots soient écrits dans un `.md` du dossier
(`~/.cache/openinterests/reviews-repo/<dossier>/`) en citation entière entre guillemets français (« <ses mots> »,
contenu comparé exactement, espaces intérieurs tolérés) : un « ok » nu pris dans « book » ne vaut rien. Cela vaut pour les références validées et pour les
garde-fous du travail de l'agent (`BY_FRAMING` de `pr_says.py`, Vincent 2026-12-17) ; les autres garde-fous et le capital
(`pr_says.py --strict`) gardent `--ratified "<ses mots>" --ratified-head <la tête vue>` ; une tête antérieure de la même PR suffit (2026-12-17).

La preuve Mainnet suit le risque, en deux voies (circuit allégé, Vincent 2026-12-15). `deliver.py` lit le commit
servi (la dernière fiche de `~/.cache/openinterests/deliveries/` marquée `served`, ou `--served-commit`) et le diff
jusqu’au commit de fusion, contre `deploy/capital-paths.txt` (les chemins du capital) tel que le commit servi l’a. Si
aucun chemin du diff n’y est listé et que le commit descend du commit servi (voie rapide), il écrit une fiche locale (`"workflow": "local"`, le commit, son
arbre, le reçu local de cet arbre, lu sans écrire, fait sur une base que le commit contient et qui a joué au moins un
test), que `deploy/mainnet-env.sh` (`local_holds`) accepte si le clone de la machine lit le même arbre, si le commit
descend de la version servie, si leur diff ne touche aucun chemin du capital et si aucun retour arrière n’est marqué
sur la machine (`mainnet-env.sh rolled-back`, écrit par `mainnet-swap.sh <sha> --rollback`, retiré par `check` quand la
version servie a sa preuve complète), installe le commit et le marque « preuve due » (`proof_due`), sans déclencher
de preuve (Vincent, 2026-12-17 : « oui si c'est la reco » ; les minutes Actions de décembre à deux ou trois fois le
budget, une preuve d’environ 51 minutes par livraison). La preuve complète quotidienne de la tête de `main`
(`browser-nightly.yml`, 03:00 UTC) couvre toutes les livraisons rapides servies depuis la dernière prouvée, comme une
file de fusion regroupe la suite lourde sur un groupe de changements (documentation de la file de fusion de GitHub ;
Software Engineering at Google, chapitre 23). `deliver.py --resume`, et chaque livraison avant de commencer, la lisent
(`settle`) : une preuve complète verte d’un commit qui les contient les prouve (celle du jour, ou celle d’une livraison
de la voie capital) ; la première réponse rouge d’un commit qui en contient une, sur un test du produit (ou sans test
nommé), remet la dernière version prouvée (`mainnet-swap.sh <sha> --rollback`, le même chemin qu’avant) et aucune
livraison ne part avant ; rouge sur les seuls tests de l’outillage de livraison, elles restent servies. Un run planifié
dont la tête a déjà une réponse (verte, rouge ou en cours) ne rejoue rien (job `due`) et n’est jamais une preuve.
Limite acceptée : un défaut de la voie rapide peut rester servi jusqu’à la preuve du jour, au lieu d’environ une heure.
Règle anti-cliquet : aucun contrôle n’entre, un déclenchement par livraison sort.
Une livraison à la fois (revue 1 du circuit, 2026-12-15) : `~/.cache/openinterests/deliveries/PENDING.json` est écrit
avant l’installation et retiré quand la version rapide est servie, la version capital installée ou une version remise ;
tant qu’il existe, une autre livraison est refusée et `deliver.py --resume` reprend (une bascule jamais lue DONE : ce
que la machine sert décide, jamais une supposition ; seul un run conclu autrement qu’en succès est un rouge ; la preuve de la voie capital, et celle qui efface la marque d’un retour arrière, jouent aussi les tests en quarantaine, `quarantine=play`) ; un retour arrière raté reste `rollback_failed`, dit au démarrage et au
résumé du jour. Après un retour arrière, la livraison suivante prend la voie capital jusqu’à une preuve complète verte.
Sinon (voie capital : un chemin listé, un fichier ajouté sous `src/`, ou le commit servi, sa liste ou le diff
inconnus ; un fichier qui importe seulement le capital n’en est pas, risque accepté par Vincent le 2026-12-15 :
« Non, je préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. »), il déclenche
`browser-nightly.yml` sur le commit de fusion, le suit tâche par tâche, écrit la fiche `scripts/full_suite_green.py
<sha> --record`, puis installe. Chaque geste Mainnet, `deliver.py` le joue lui-même, jugé d’abord par
`scripts/mainnet_guard.py` : une commande que le garde demanderait à Vincent arrête la chaîne sans être jouée. Un test
instable va dans `tests/quarantine.txt`, daté, hors de toute suite pendant 14 jours, dit au résumé du jour ; jamais
un test qui importe directement ou nomme un module listé du capital ou un script garde-fou. Au premier rouge (Vincent, 2026-12-08 : « On laisse pas courir 70 minutes si, tout de suite, on se rend
compte que ça va pas »), il imprime les tests en échec et leur ligne `E` lus dans le journal de la tâche, annule le run
et note dans `~/.cache/openinterests/deliveries/<sha>.json` les tâches vertes, rouges et non finies. Le correctif est un
nouveau commit de `main`, dont la preuve rejoue en entier (une preuve verte dure 9 à 10 minutes).
Personne ne la lance à la main (`scripts/proof_dispatch_guard.py`, hook Bash). La preuve quotidienne tourne chaque
jour à 03:00 UTC sur la tête de `main` (elle remplace celle du lundi) ; un rouge se corrige d’abord et
`scripts/daily_digest.py` le dit, avec les livraisons rapides qui attendent leur preuve.

Le wrapper du clone de confiance doit être octet pour octet celui de `main` (fusion de #1642, 2026-12-07 : un wrapper
ancien extrayait le garde de `main` sans un module qu’il importe, `ModuleNotFoundError`). À chaque passage, un clone
en retard se met à jour seul (Vincent, 2026-12-07 : « Tu me feras toi-même automatiquement. ») : sur `main`, sans
modification suivie, il avance rapidement jusqu’au commit de `main` qu’il vient de lire, sans jamais écraser un
fichier local, même ignoré (`--no-overwrite-ignore` : `.env`, `data/`, `docs/v5/`), puis le wrapper se relance une
fois. Sinon le clone reste intact et le wrapper dit pourquoi (autre branche, modifications locales, divergence, un
fichier local sur le chemin) : il continue si son wrapper est déjà celui de `main`, il refuse sinon, de même s’il
diffère encore de `main` après sa relance. La liste des modules extraits à
côté du garde est tenue par `tests/test_merge_when_green.py` à la fermeture de ses imports.

Le garde exige en plus, sur la machine de fusion, le reçu que `scripts/local_tests.py` a écrit pour l’arbre exact de la
tête (`~/.cache/openinterests/local-green/<tree(head)>`), lu par le lecteur de `main` et fait contre la base revue.
Sans lui, aucune fusion, quel que soit l’outil qui a poussé (aucun hook ne contrôle la poussée). Une base
qui a bougé se rejoue par `git fetch origin` puis `python3 scripts/local_tests.py` : le même arbre ne rejoue que ce
que la nouvelle base exige. Une seule règle, `local_tests.classify`, dit ce que chaque chemin changé exige, lue à
la poussée comme à la fusion :
- les six fichiers qui partent sur Mainnet (`RISKY`) exigent un test qui les vise eux-mêmes : son code, hors
  commentaires et docstrings, donne leur chemin, leur module ou leur nom de fichier quand il est unique ; un test des
  règles de livraison qui nomme des chemins comme données le déclare (`NAMES_FILES_AS_DATA = True`) et ne vise rien ;
- `src/` et `tests/` exigent un test lié ;
- le reste du code passe un contrôle de syntaxe ;
- documents, images, `tmp/`, fichiers témoins de `deploy/` et suppressions n’exigent rien.

À la poussée seulement, `local_tests.py` refuse en plus de tamponner la suppression ou le renommage d’un des six
fichiers tant que `RISKY` le nomme : la liste change avec lui, dans ce script réservé. Le garde de fusion ne refait pas
ce contrôle ; un reçu n’existe que si le script de la tête l’a écrit.

Le garde lit l’historique sans `git replace` ni greffe du clone. Les reçus ne s’écrivent que par
`scripts/local_tests.py` : dans une session Claude Code ouverte sur ce dépôt, une règle `deny` refuse les outils
d’édition sous `local-green` et `scripts/local_tests_guard.py` refuse toute commande shell qui les nomme sans
seulement les lire. Ailleurs (un autre outil, un shell humain, une session ouverte sur un autre dépôt), rien ne
l’empêche : un reçu écrit à la main tromperait le garde de fusion ; restent le nom exact de l’arbre, la base revue et
la revue de la tête. La
preuve Mainnet refuse d’elle-même une relance (`gh run rerun`) et une nouvelle demande sur un SHA déjà répondu sous la
même définition, ou encore en cours. Un run resté en file garde le SHA jusqu’à ce qu’il tourne ou soit annulé :
`gh run cancel <id>`, puis une nouvelle demande.

### Quand la base avance : ré-approbation par `git patch-id`

Chaque fusion dans `main` périme la paire des autres PR prêtes. Le builder actualise sa branche et rejoue la preuve
locale sur la nouvelle paire. Le relecteur compare ensuite le changement de la PR avant et après :

```sh
git diff <ancienne-base>...<ancienne-tête> | git patch-id --verbatim
git diff <nouvelle-base>...<nouvelle-tête> | git patch-id --verbatim
```

Le premier champ de chaque ligne est l’identifiant du changement. `--verbatim` compare à l’octet près : les autres
modes ignorent les espaces et donneraient le même identifiant à une ligne Python passée sous un autre bloc. S’il est
le même, la PR apporte exactement le même changement sur la nouvelle base : le relecteur approuve la nouvelle paire sans relire, et son reçu cite les deux
paires et l’identifiant commun. S’il diffère, il relit le seul delta
(`git range-diff <ancienne-base>..<ancienne-tête> <nouvelle-base>..<nouvelle-tête>`), puis approuve la nouvelle paire.
L’identifiant ne dit rien de ce que `main` a apporté entre les deux bases : c’est la preuve locale rejouée sur la
nouvelle paire qui le couvre.

## Autorité d’écriture

Deux rulesets GitHub actifs visent exactement `refs/heads/main`. Un troisième limite la cible du jeton de fusion.

| Règle | Contenu |
|---|---|
| Protections de fusion | Exiger une PR (zéro approbation GitHub, la revue étant vérifiée par Chief), autoriser les merge commits, garder les interdictions de suppression et de force-push. Liste de bypass vide. |
| Écrivain exclusif | `update` uniquement. Un acteur `Integration` désigne l’App privée avec `bypass_mode: pull_request`. |
| `Merge App target fence` | `update` sur `~ALL` avec exclusion de `refs/heads/main`. Les écrivains des autres branches gardent leur accès actuel par bypass de cette seule règle. L’App de fusion est absente de la liste. Une PR reciblée après la dernière lecture échoue côté GitHub. |

L’App autorisée émet un jeton d’installation limité à ce dépôt, à usage de fusion, avec `Contents: write`.
Tester les fichiers de workflow avec l’App avant la bascule et ne lui donner que les droits nécessaires.
Chief garde la clé sur un seul compte système d’une seule machine de fusion. Il ne distribue ni clé ni jeton à
un workflow, une interface utilisateur, un constructeur, un autre exécuteur ou un deuxième compte système.
Le garde reçoit `OI_MERGE_APP_ID` et le jeton éphémère `OI_MERGE_APP_TOKEN` depuis le gestionnaire de secrets.
Le compte `gh` ordinaire sert aux lectures de configuration et ne figure dans aucun bypass final. Désactiver
l’auto-merge et n’avoir aucune merge queue. Les modifications administratives aux protections relèvent de Chief et
se font pendant une fenêtre sans fusion. Les participants laissent cible, description, labels et état de la PR
stables une fois celle-ci remise à Chief.

L’API de fusion conditionne la tête seulement. La stabilité de la base repose sur le refus des autres
écrivains par GitHub, puis sur le verrou commun à toutes les invocations autorisées. Le garde vérifie que
`main` est l’ancêtre de la tête et que le merge effectif a les deux parents attendus. La vérification des parents
détecte une dérive après réponse. Si l’appel ou sa lecture reste incertain, l’enregistrement dans
`~/.cache/openinterests/merge-main.lock` bloque toute nouvelle tentative. Les administrateurs disposant du droit
de modifier les protections font partie du périmètre de confiance. [Rulesets et bypass PR](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) · [API de fusion](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request) · [Jeton d’installation](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys#github-app-installation-access-tokens)

## Preuves disponibles au 4 décembre

- Dans le **dépôt privé de test**, rulesets `28688782` (protections) et `28688785` (restriction des mises à jour),
  l’API sans bypass a refusé la fusion (405) et l’écriture directe (422). La branche est restée à
  `61a9d5bf383e00efc209ce8fccd51f66147e9a97`.
- En donnant temporairement au rôle administrateur existant le bypass PR seulement, l’écriture directe par API
  a encore été refusée (422), et Git a refusé un push direct fast-forward (`GH013`). L’API a refusé un faux SHA
  de tête (409). L’appel autorisé a ensuite répondu 200 et le commit
  `f9db763e0deba2f8971e51c7f05db0f60e4a4ca6` a été lu avec les parents
  `61a9d5bf383e00efc209ce8fccd51f66147e9a97` et `41ff4989426cf77cb105e4ffb20bc7fa6ac71b72`.
  [PR du dépôt de test](https://github.com/vsalamand/openinterests-validation-sandbox-20261203/pull/1)
- Le compte disponible est administrateur. GitHub a rejeté l’App intégrée GitHub Actions comme acteur de bypass
  dans le dépôt d’essai (422). Aucune autre App exclusivement consacrée à cette fusion n’a été identifiée.
  L’interface Web n’a pas pu être vérifiée en session authentifiée. Orca a reçu la 404 d’un dépôt privé,
  et le navigateur de bureau était verrouillé. L’App finale et l’interface authentifiée restent à vérifier.
- Le ruleset d’essai `28704599` a été accepté avec la forme `~ALL` et une exclusion de la branche protégée.
  La lecture des règles effectives a confirmé `update` sur `candidate` par ce ruleset et son absence sur
  `proof`. Le push du compte autorisé sur `candidate` a réussi et la branche a avancé à
  `d0e0da859cd41e75471b38d001d11059a620df10`. Le refus après reciblage avec le jeton de l’App finale reste à jouer.
- Le compteur existant `scripts/actions_minutes.py` a lu **0 run, 0 minute** pour l’essai sur le dépôt isolé.
  Les tests ciblés locaux consomment zéro minute Actions. Les deux preuves manuelles déjà présentes sur le
  dépôt principal, runs `47111703633` et `47175867233`, coûtaient 75 et 83 minutes arrondies. Au 3 décembre
  le compteur lisait 3 562 minutes, dont 2 463 pour `tests`. Le mois en cours est déjà au-dessus de 3 000.
  [Preuve à 75 min](https://github.com/vsalamand/openinterests/actions/runs/47111703633) · [Preuve à 83 min](https://github.com/vsalamand/openinterests/actions/runs/47175867233)

### Répétition du circuit historique

Sur `proof` dans le dépôt isolé, le ruleset `28688782` exigeait `tests` de GitHub Actions (15368), base à jour,
sans bypass. Le ruleset `28688785` limitait les mises à jour au rôle administrateur en mode PR seulement.

| Cas | Observation |
|---|---|
| PR 3 prête, check absent | `gh pr merge --merge --match-head-commit` refuse. Le PUT REST répond 405 et exige `tests`. |
| PR 3 à jour, check `tests` vert confirmé sur la tête, App 15368 | GitHub CLI 2.93.0 voit `BLOCKED` et refuse avant fusion. Le transport REST confirme `0b90f39d7ee5d92aff7e5a5d352b44b76c4c69f0` et ses deux parents. |
| PR 4 avec check vert devenu périmé après le merge de la PR 3 | Le CLI dit que la tête n’est plus à jour. Le PUT REST répond 405. |
| Gel puis retour de la PR 5 | Avec la liste de bypass temporairement vide, le PUT REST de la PR au check vert répond 405. Après restauration du rôle en mode PR, le CLI refuse encore. Le transport REST confirme `d9ce5b10af35c95f7108765be8a0092152f9026a` et ses deux parents. L’arbre `88b33d7352a77cb466a8ccb9d1f9c221932df8cc` est identique à celui qui précédait l’installation. |
| PR 6 passée à prête pendant la désactivation du workflow | Zéro exécution GitHub par branche et SHA. Le workflow a ensuite été réactivé pour la PR de retour. |

Trois jobs inertes, runs `47226832246`, `47226848382` et `47227305345`. Le compteur existant a lu
**3 minutes arrondies** au total, avec une collecte complète. Aucune exécution lourde. Les PR 3 à 6 sont
reconsultables dans le dépôt isolé. [Installation](https://github.com/vsalamand/openinterests-validation-sandbox-20261203/pull/3) · [Tête périmée](https://github.com/vsalamand/openinterests-validation-sandbox-20261203/pull/4) · [Retour](https://github.com/vsalamand/openinterests-validation-sandbox-20261203/pull/5) · [Déclencheur désactivé](https://github.com/vsalamand/openinterests-validation-sandbox-20261203/pull/6)

La preuve via l’App dédiée attend l’ID de l’App et un jeton d’installation éphémère limité au dépôt isolé, fourni
depuis le gestionnaire de secrets après installation. L’authentification `gh` disponible est celle d’un humain
et l’API de lecture des installations lui répond 403. La preuve UI attend une session navigateur authentifiée du
compte de test. L’Orca intégré affiche la page de connexion et le bureau est verrouillé. Vérifier la permission
`Contents: write` sur une PR qui change un workflow inerte avant d’envisager une permission supplémentaire.

### Accès à préparer par Vincent pour le dépôt isolé

1. Se connecter à GitHub avec le compte `vsalamand`. Dans **Settings → Developer settings → GitHub Apps**, ouvrir
   l’App privée dédiée ou en créer une réservée à ce compte. Pour une création, choisir un nom unique et utiliser
   l’URL du dépôt isolé comme **Homepage URL**. Laisser webhook et autorisation OAuth désactivés.
   Donner **Repository permissions → Contents → Read and write** pour l’essai de fusion. [Enregistrer une App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app)
2. Dans **Install App**, choisir **Only select repositories** et sélectionner uniquement
   `openinterests-validation-sandbox-20261203`. Relever l’App ID et l’ID d’installation. Depuis **Credentials →
   Key pairs**, déposer la clé privée directement dans le coffre local du poste de fusion, ou utiliser la clé
   déjà dans ce coffre. Transmettre à Chief uniquement le nom et les deux IDs. Garder la clé, le JWT et le
   jeton hors du chat, du terminal visible et des workflows. Le poste de confiance émet un jeton d’installation
   d’une heure limité à ce dépôt et à `Contents: write`. [Installer une App](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app) · [Clés privées](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps) · [Jeton d’installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation)
3. Dans la même session **humaine**, ouvrir la PR d’essai que Chief indiquera une fois la règle isolée
   configurée. Cette session sert à vérifier les boutons de fusion. La clé de l’App reste dans le coffre.

## Bascule coordonnée par Chief

1. **Avant toute modification de `main` ou de ses protections.** Faire relire les deux commits par une session indépendante
   (le relecteur que nomme [`AGENTS.md`](../AGENTS.md)) et obtenir les mots de Vincent sur la tête qui change les garde-fous. Choisir l’App existante seulement si elle
   vérifie la séparation des accès. À défaut, provisionner l’App dédiée. Sur le dépôt de test, configurer
   `Integration` / `pull_request` avec cet ID et prouver les points suivants avec un fichier de workflow inerte
   et un diff de test : bouton de fusion standard et éventuel bouton admin indisponibles pour le compte
   authentifié, refus API pour ce compte, refus du push Git et de l’écriture de ref pour les deux identités,
   réponse 409 sur tête périmée, fusion positive par l’App (200 et parents relus), puis refus local sur base
   devenue périmée. Tester aussi le refus de l’App sur une PR dirigée vers une autre branche et le push positif
   de l’auteur autorisé sur cette branche. Vérifier le refus d’un brouillon et les options de fusion.
   Mesurer tout job réellement exécuté avec le compteur existant. Les preuves UI et App sont des prérequis.
2. **Ouvrir une fenêtre de transition et garder l’ancien check.** Chief gèle les autres fusions et les changements
   administratifs. Il relève les options du dépôt, les rulesets effectifs, la protection classique éventuelle,
   les workflows et leurs états avec les commandes ci-dessous. Sauvegarder l’export avant tout changement. Créer
   le ruleset exclusif avec la seule identité de transition contrôlée par Chief, rôle administrateur 5 en mode
   PR seulement, comme dans l’essai. Conserver `Merga`, sa fraîcheur et son exigence `tests` strict, relire les
   deux rulesets. La fenêtre impose de réserver les usages de l’identité de transition à Chief.
3. **Premier lot, installer le garde.** Ouvrir la PR de la première tête depuis la base relevée et conserver le
   workflow historique. Le CLI historique a refusé en isolé avec les deux règles et un check vert. Faire relire
   le [transport REST temporaire](#transport-rest-de-transition) et son branchement au garde historique avant
   toute fusion. Le garde historique reste la source des décisions sur ce couple ratifié. La preuve complète verte déjà lue sur
   `5a4c29c4` (run `47175867233`) peut servir à la fraîcheur historique si elle satisfait encore la fenêtre.
   Le check requis de cette PR sur sa propre tête est la seule exécution supplémentaire nécessaire à ce lot,
   estimation 76–89 min. Attendre la fenêtre budgétaire ou une décision de dépense avant de passer cette PR à
   prête. Obtenir aussi le verdict historique `journeys` et relire les deux parents après fusion. Éviter
   toute mise à jour automatique de cette PR en contrôlant base, tête et check avant d’appeler le garde historique.
   Dès l’installation du garde, geler la file jusqu’à la fin de l’étape 4. Le nouveau garde refuse le ruleset
   historique, et le compte ordinaire est retiré du bypass à l’étape suivante.
4. **Réserver l’écriture à l’App puis changer le mécanisme de preuve.** Installer le `Merge App target fence`
   sur les autres branches avec les seules identités d’écriture déjà utilisées sur celles-ci. Remplacer l’acteur
   du ruleset exclusif par l’App seule, maintenir le check strict pendant ces mutations, puis relire l’état. Dans une même mise à
   jour de `Merga`, retirer le check `tests` (et son option strict) et ajouter la règle `pull_request`
   sans bypass. Garder `deletion` et `non_fast_forward`. Relire l’état effectif, les protections et l’absence
   d’auto-merge. Garder la file gelée.
5. **Second lot, supprimer les déclencheurs.** Reporter le deuxième commit sur le **SHA du merge du premier lot**,
   produire la preuve locale, la revue sur ce nouveau couple et la ratification de la tête finale. Désactiver `tests.yml` et l’ancienne
   `tests-parallel.yml` au niveau du dépôt après la suppression du check requis, pour que les anciennes branches
   qui héritent d’un ancien déclencheur restent silencieuses. Passer la deuxième PR à prête puis appeler
   le garde de `main` avec `--check-only` et le reçu du couple. Après propagation de l’événement, lire la
   liste GitHub des exécutions par branche et par SHA, mesurer leur coût avec le compteur, puis fusionner via le
   garde avec l’App si aucun run PR n’apparaît. Relire la configuration de
   la sauvegarde et les déclencheurs, et garder le dispatch Mainnet disponible. La définition manuelle de
   `tests.yml` reste versionnée comme diagnostic à réactiver explicitement si une campagne l’exige.
6. **Fin de fenêtre.** Relire la tête, les parents, les règles, les états des workflows et l’absence de jobs PR
   déclenchés. Le premier dispatch complet après migration accompagne une vraie livraison Mainnet et vise
   son SHA fusionné. Maintenir la sauvegarde et ses signaux au rythme courant.

Commandes de lecture et opérations GitHub, réservées à Chief pendant la fenêtre. La charge JSON de
`exclusive.json` contient seulement `update`, la cible exacte et l’acteur unique. `merga-new.json` reprend
le snapshot des protections et applique l’étape 4. Pour une restauration, conserver les propriétés modifiables
`name,target,enforcement,conditions,rules,bypass_actors` du snapshot.

```sh
repo=vsalamand/openinterests
gh api repos/$repo/rulesets/20905392 > merga-before.json
gh api repos/$repo/rules/branches/main
gh api repos/$repo/branches/main/protection # 404 observée: aucune protection classique
gh api repos/$repo --jq '{default_branch,allow_merge_commit,allow_auto_merge}'
gh api repos/$repo/actions/workflows --jq '.workflows[] | {id,path,state}'

gh api --method POST repos/$repo/rulesets --input exclusive.json
gh api --method POST repos/$repo/rulesets --input target-fence.json
gh api --method PUT repos/$repo/rulesets/$exclusive_id --input exclusive-app.json
gh api --method PUT repos/$repo/rulesets/20905392 --input merga-new.json
gh workflow disable --repo "$repo" tests.yml
gh workflow disable --repo "$repo" tests-parallel.yml
gh run list --repo "$repo" --branch "$pr_branch" --event pull_request
gh run list --repo "$repo" --commit "$pr_head" --event pull_request
python3 scripts/actions_minutes.py budget
python3 scripts/actions_minutes.py pr "$pr_number" # avant et après toute tentative
```


## Transport REST de transition

Le rôle de transition est autorisé à fusionner par PR et reste soumis au check GitHub strict. Le CLI historique
s’arrête sur l’état GraphQL `BLOCKED`, même avec le check vert. Le transport direct permet à GitHub d’appliquer
les deux règles. Dans l’essai, il a d’abord refusé une tête sans check et une tête devenue périmée, puis accepté
une tête courante verte avec les parents attendus.

Sur le poste de confiance, Chief archive le garde, ses scripts, les workflows et les fichiers `VALIDATED.json`
depuis le SHA historique approuvé. Pour l’installation, c’est la base de la première PR. Pour le retour dans la
fenêtre intermédiaire, c’est le premier parent du merge d’installation. Dans cette copie temporaire, remplacer
uniquement la ligne finale `if gh pr merge "$PR" --merge --match-head-commit "$head" >/dev/null 2>&1; then` par
`if "$OI_TRANSITION_TRANSPORT" "$PR" "$head"; then`. Vérifier que la ligne existe une fois et relire le diff.
Le transport a fusionné sur la branche protégée isolée. Le garde historique complet de `5a4c29c4` a été rejoué
avec GitHub simulé après correction. L’installation et le retour ont chacun émis un PUT. Un autre numéro de PR
a été refusé avant tout appel du transport à GitHub ou écriture de reçu. Le garde historique a bloqué le
transport sur `tests`, `journeys` ou preuve complète au rouge, description incomplète, ratification manquante
et label `stop`. Faire relire le nouveau SHA avant la bascule principale.

Déclarer `OI_TRANSITION_REPO`, `OI_TRANSITION_REF=main`, `OI_TRANSITION_PR`, `OI_TRANSITION_BASE` et
`OI_TRANSITION_HEAD` à partir de la PR approuvée. `OI_TRANSITION_TRANSPORT` est le chemin absolu de la copie
exécutable ci-dessous. `OI_TRANSITION_RECEIPT` est un chemin absent dans un dossier privé réservé à cette
tentative. Depuis le clone de confiance, après avoir contrôlé les règles et les checks, appeler la copie historique
avec `OI_MERGE_AS_MAIN=1`, `OI_MERGE_SELF` pointant sur le dossier temporaire et `OI_MERGE_REPO` sur le clone.
Passer le numéro de PR, **un seul tour** (`1`) et les options de ratification requises. Le garde historique nettoie
son dossier temporaire. Conserver le transport et le reçu ailleurs. Garder la file gelée et relire la PR et la
ref si le transport a écrit un reçu sans confirmer les parents. Une tentative ultérieure exige un nouveau reçu
après réconciliation.

```bash
#!/usr/bin/env bash
# Temporary transport for the reviewed historical guard.
set -euo pipefail
if [ "$#" -ne 2 ]; then
  printf 'Transition refused: expected a PR number and a head SHA\n' >&2
  exit 2
fi
if [ "$1" != "$OI_TRANSITION_PR" ]; then
  printf 'Transition refused: expected PR #%s, got #%s\n' "$OI_TRANSITION_PR" "$1" >&2
  exit 2
fi
if [ "$2" != "$OI_TRANSITION_HEAD" ]; then
  printf 'Transition refused: head differs from the approved SHA\n' >&2
  exit 2
fi
endpoint="repos/$OI_TRANSITION_REPO"
pr="$endpoint/pulls/$1"
gh api "$pr" | jq -e --arg repo "$OI_TRANSITION_REPO" --arg ref "$OI_TRANSITION_REF" \
  --arg base "$OI_TRANSITION_BASE" --arg head "$OI_TRANSITION_HEAD" '
    .state == "open" and (.draft | not) and .base.repo.full_name == $repo
    and .base.ref == $ref and .base.sha == $base and .head.sha == $head
    and ([.labels[].name] | index("stop") == null and index("checkpoint") == null)
  ' >/dev/null
base_ref="$endpoint/git/ref/heads/$OI_TRANSITION_REF"
[ "$(gh api "$base_ref" --jq .object.sha)" = "$OI_TRANSITION_BASE" ]
# Keep the receipt even on timeout, a rejected request or inconclusive reread.
( set -o noclobber; printf '%s %s %s\n' "$1" "$OI_TRANSITION_BASE" "$2" > "$OI_TRANSITION_RECEIPT" )
merged=$(gh api "$pr/merge" --method PUT -f "sha=$2" -f merge_method=merge |
  jq -er 'select(.merged == true) | .sha')
gh api "$endpoint/git/commits/$merged" |
  jq -e --arg base "$OI_TRANSITION_BASE" --arg head "$2" '[.parents[].sha] == [$base, $head]' >/dev/null
[ "$(gh api "$base_ref" --jq .object.sha)" = "$merged" ]
printf 'Confirmed merge %s\n' "$merged"
```

## Arrêt, réconciliation et retour arrière

- Si une protection, un acteur ou une preuve ne correspond plus, geler la file. Le ruleset exclusif peut être
  passé à bypass vide pour suspendre toute écriture. Si un appel était en cours, attendre son état terminal avant
  de redonner un droit de fusion. Sur l’exécuteur unique, lire l’enregistrement sous verrou, l’état de la PR,
  `refs/heads/main` et les parents du merge, plus les traces de l’API. Chief vide **le contenu** du même fichier
  en tenant le verrou exclusif seulement si le résultat est confirmé. Conserver l’inode du verrou.
- **Avant le premier merge**, restaurer les réglages exportés et retirer la restriction supplémentaire après
  confirmation du check strict sans bypass.
- **Entre les deux merges, même si l’App est indisponible.** Geler la file et, en cas de doute, retirer les bypass
  de la règle exclusive. Restaurer les états nécessaires des workflows et `Merga` avec `tests` strict sans bypass,
  puis remettre temporairement le seul rôle administrateur en mode PR sur la règle exclusive. Depuis le SHA
  réellement fusionné, créer un revert par `git revert -m 1 "$install_merge"` sur une branche suivie d’une
  PR. Refaire la ratification, la revue du couple, les checks historiques et les parcours applicables. Exécuter
  le garde historique archivé au premier parent avec le transport ci-dessus, sous la même fenêtre. Relire les
  deux parents et l’arbre de retour, puis relire les règles et la fraîcheur historique avant de rouvrir.
  Prévoir un check historique sur la tête du revert, avec une enveloppe du même ordre que pour l’installation.
  Si la preuve complète n’est plus fraîche, sa nouvelle exécution reste une dépendance à budgéter séparément.
- **Après les deux merges**, remettre les deux lots par un revert en PR avec l’App et le garde actif. Une fois
  le revert confirmé, réactiver les états de workflow exportés et restaurer le check historique strict et
  la restriction de transition dans cet ordre. Si l’App est indisponible, garder la file gelée jusqu’à
  décision de Chief. La sauvegarde, les gardes de service et les fiches de preuve se relisent après tout retour.
- Le budget est de 3 000 minutes facturées par mois (`AGENTS.md`), seul chiffre qui fait règle. Dépense estimée
  après bascule, dans un mois avec cinq preuves à 90 min et 50 min de marge de diagnostic,
  **500 min** de validation. La sauvegarde consommait 45 min en novembre. Avec ce rythme et une réserve de
  200 min pour les opérations de service, l’ordre de grandeur est **745 min/mois**. Le nombre de preuves et
  la fréquence des opérations manuelles déterminent le réel. Lire la dépense avec le compteur existant après
  les tentatives et lors du suivi mensuel. Cette projection ne corrige pas le dépassement déjà constaté.
