# Ce que la CI ne prouve jamais

Adopté le 2026-08-15 (question `consult/2026-08-15-ci-enforcement.md`,
siège Risk et CTO, 3 voix le demandant nommément ; arbitré par
Vincent). Le workflow `tests.yml` exécute 1 400+ tests sur chaque push
— **tous sur doublures**. Un vert CI qui se ferait passer pour une
preuve de production est le défaut « green-by-absence », déjà payé.
Ce fichier fixe la frontière pour qu'elle ne glisse pas.

## Le vert `tests.yml` n'atteste JAMAIS :

- **l'accès aux marchés en live** — Binance, Hyperliquid, Deribit
  géo-bloquent les runners GitHub ; aucun appel réseau ne part de la CI ;
- **la forme réelle des données live** — les fixtures figent des formes
  d'hier ; le tape d'aujourd'hui en a d'autres (le smoke a été créé
  pour exactement ça : prix bucketé des deux côtés du carnet, zone de
  liquidation à +427 %…) ;
- **la latence ni la compatibilité temps réel des API** ;
- **que les crons du VPS tirent** — un crontab effacé laisse la CI
  verte ;
- **que le daemon de flux écrit des octets** — c'est
  `deploy/hlflow_effect.py` ;
- **que Telegram livre** — l'envoi est une doublure dans les tests ;
- **que les décisions armées dans le repo sont armées sur le VPS** —
  c'est `deploy/health_check.py`, exécuté sur la machine de production.

## Comment le contrôle qualité est déclenché — et ce que ça ne prouve pas

Depuis le 2026-09-04, le contrôle qualité n'est plus déclenché par un push
sur `deploy/.qa` : il est **appelé par `tests.yml`** comme workflow
réutilisable, après que le job `tests` a réussi, sur le **même commit**.

```
push touchant deploy/.qa, hors main   ← seul déclencheur
  └─ tests            runner GitHub — la suite, et la décision recalculée
       └─ qa / qa     runner AUTO-HÉBERGÉ (vps) — zéro minute GitHub
```

**Aucun push de travail ne fait tourner un runner.** Le déclencheur est une
liste d'INCLUSIONS (`paths: ["deploy/.qa"]`), pas d'exclusions : une liste
d'exclusions laisse passer tout ce qu'on a oublié d'y écrire. Et
`branches-ignore: [main]` : après un merge, la suite a déjà tourné sur le
SHA jugé.

**Aucun check requis n'est rendu vert par un `if` de job.** Un job sauté par
son filtre rend son check **vert** pour une règle de protection de branche —
« skipped » et « success » sont indiscernables du côté du merge. Les gardes
sont donc des ÉTAPES qui ÉCHOUENT : push forcé, et désaccord entre le
déclencheur et la décision recalculée.

**La frontière du runner auto-hébergé, dite exactement.** Le job `qa`
exécute le workflow de la branche — GitHub le lit depuis le commit poussé,
il n'y a pas moyen d'y échapper. Ce qu'il ne fait pas : il **ne checkout ni
n'exécute les sources Python candidates**. Le risque résiduel n'est pas nul ;
il est accepté pour une raison nommée — le dépôt est privé et ses écrivains
sont de confiance. Écrire « aucun code candidat n'est exécuté » serait faux.

**Le matériel SSH ne touche plus `~`.** Sur un runner éphémère, `~/.ssh`
disparaissait avec la machine ; sur un runner auto-hébergé il PERSISTE. Clé
et `known_hosts` vivent sous `RUNNER_TEMP`, en 600, effacés par un `trap`
même en cas d'échec, plus une étape finale de nettoyage. C'est la seule
`always()` de toute la topologie, et elle ne rend aucun verdict.

**Limite nouvelle : le runner peut FAIRE LA QUEUE au lieu d'échouer.** Si son
service s'arrête, les jobs ne rougissent pas — ils attendent, et un verdict
qui n'arrive jamais ressemble à un verdict qui tarde.
`RUNNER_EXPECTED_SINCE` est armée dans le même commit pour rendre ce mode
visible ; le `timeout-minutes` du job reste la première ligne.

**LA DÉCISION EST CALCULÉE, PAS LUE — et ça a coûté un round.** La première
version la lisait dans la charge utile de l'événement :
`contains(github.event.head_commit.modified, 'deploy/.qa')`. Or **le payload
`push` exposé à GitHub Actions ne porte pas `added`, `removed` ni
`modified`** sur les objets commit. La condition était donc toujours fausse :
le job appelé a été `skipped` sur un commit qui modifiait pourtant le
marqueur, et aucun verdict n'a été rendu.

La leçon dépasse le champ manquant. Un filtre `paths:` de déclencheur est
calculé par GitHub, **côté serveur, sur tout le push** ; une lecture du
`head_commit` ne l'est pas. Les échanger n'était pas une équivalence — c'est
la même vérité tenue sur une surface et pas sur sa jumelle.

`scripts/ci/qa_marker.sh` calcule donc la décision sur les **objets git**,
après le checkout (`fetch-depth: 2`, la profondeur exacte que la comparaison
au premier parent demande). Sa règle gouvernante : **aucun cas indécidable ne
devient `false`**. Un `false` est une décision — « ce commit ne demande pas
de contrôle ». Le rendre quand on ne sait pas — parent absent, objet
illisible, arbre superficiel — ferait passer une ignorance pour une réponse.
L'ignorance sort en erreur, stdout vide, et le job échoue.

Côté appelant, la condition est `== 'true'`, **jamais `!= 'false'`** : une
sortie manquante veut dire que la décision n'a pas pu être prise, et doit
empêcher le contrôle de démarrer — donc empêcher le merge — au lieu de
contourner l'invariant du marqueur.

Ce qui a motivé le changement est une dépense, pas une preuve : les deux
workflows démarraient ensemble et le contrôle qualité passait 15 à 20
minutes à **attendre** le vert de la suite, sur un second runner facturé.

**Ce que cet enchaînement prouve** : aucun code candidat n'est exécuté sur
le serveur avant `tests=success`, parce que le job appelé ne démarre pas
avant. **Ce qu'il ne prouve pas** : que le verdict soit bon. Le verdict
reste celui du gate lui-même, lu dans le job `qa / qa` du run `tests.yml`.

**Ce qui n'a pas baissé, et qui est vérifié par `tests/test_ci_topology.py`
plutôt que par la relecture :** la défense « check `tests` vert sur ce SHA »
reste dans le workflow appelé — redondante dans le chemin normal, et c'est
précisément pourquoi elle reste ; le verrou d'arbre du serveur, la lecture
du script hors arbre et le SHA explicite ne bougent pas ; les permissions
restent en lecture seule ; les trois secrets sont transmis un par un, jamais
par héritage ; le déclenchement manuel a été RETIRÉ, parce qu'il jugerait un
commit que personne n'a soumis par un marqueur.

**Limite nouvelle, à citer telle quelle :** un run `tests` qui n'atteint
jamais son terme ne produit aucun verdict de qualité — il n'y a plus de
canal indépendant qui pourrait en produire un. C'est voulu : un verdict sans
suite verte est ce que ce dépôt refuse depuis le 2026-08-15. Mais cela veut
dire qu'une suite bloquée bloque tout, et que le diagnostic se fait sur la
suite, pas sur le gate.

## Deux invocations, et la validation historique exécutée UNE fois

Depuis le 2026-09-05, le job de tests décide d'abord **quelle suite cette
livraison paie**, puis l'exécute :

```
scope=normal   pytest -m "not historical"                     (une invocation)
scope=full     pytest -m "not historical"  PUIS  pytest -m historical
```

`pytest tests` suivi de `pytest -m historical` exécuterait la validation
historique **deux fois** — la première l'inclut déjà. La séparation est donc
`not historical` puis `historical`, dans deux processus, et leur somme est
**exactement** la population de référence : sans perte et sans doublon, ce
que des tests vérifient nommément, par comparaison des identifiants de test
et non par comptage.

**La décision est fail-closed, et le sens compte.** La seule réponse qui
économise est `normal`. **Depuis le 2026-09-13 (mandat Vincent), elle
économise le COMPLÉMENT de la carte observée**, et non plus une liste
blanche de quatre fichiers — liste qui faisait payer la suite complète à
chaque brief ajouté sous `docs/tranches/`, donc à chaque livraison. Il faut
que TOUT soit connu : chaque empreinte du manifeste conforme (un fichier
observé qui bouge, une addition dans un répertoire énuméré, et la carte est
périmée), chaque statut une modification ou une addition, aucun chemin parmi
les onze toujours complets, aucune addition qui change la composition d'une
racine de découverte. Suppression, renommage (`--no-renames` le rend en
suppression plus addition), changement de type, chemin cité par git, diff
vide, base de fusion introuvable, erreur git, manifeste périmé →
**`full`**. `TEST_SCOPE_FORCE=full` peut demander plus ; **aucun
interrupteur ne force `normal`** — un interrupteur qui économise est un
interrupteur qui, un jour, économisera la mauvaise fois.

**Les onze chemins toujours complets** — ce que la carte ne peut pas
observer, ce qui la produit, et ce qui la prouve : `pyproject.toml`,
`uv.lock`, `.github/workflows/tests.yml`, `tests/conftest.py`,
`scripts/ci/historical_manifest.py`, `scripts/ci/test_scope.sh`,
`tests/HISTORICAL-MANIFEST.json`, `tests/test_test_scope.py`,
`tests/test_historical_manifest.py`,
`tests/test_historical_manifest_writes.py`, `tests/test_ci_topology.py`.
Des chemins, jamais un répertoire ni un motif, et **pas forcément des
fichiers présents** : `uv.lock` n'existe pas sur `main`, et c'est son
AJOUT qui changerait la résolution des dépendances de la suite. Déclarés
dans le générateur, ils voyagent dans le manifeste ; un test les épingle en
toutes lettres.

**Les racines de découverte — ce que la carte ne voit pas.** Une entrée
NEUVE directement à la racine du dépôt (`python -m` y place le répertoire
courant, et le hook range cette racine dans le bruit) ou sous `src`
(`pythonpath`, énuméré avant l'armement du hook) change ce que la session
historique découvre sans qu'aucune empreinte ne bouge : un `conftest.py`,
un `pytest.ini` qui l'emporte sur `pyproject.toml`, un `sitecustomize.py`,
un module ou un paquet homonyme d'une dépendance. Une addition dont
l'entrée sous `.` ou `src` n'existe pas à la base rend donc `full`. Une
MODIFICATION à la racine (`README.md`) ne change aucune composition et
reste économisable. `tests/` n'est pas une racine de découverte : il est
énuméré, donc tenu par sa composition.

**Les tests d'existence de la clôture, relus une fois.** `exists()` ne
lève aucun événement d'audit, et une ouverture ratée n'a pas d'empreinte :
un test d'existence visant un fichier ABSENT serait invisible à la carte,
et sa création deviendrait économisable. Une relecture ciblée de la clôture
de `main` `1caee80` — pas un analyseur, et pas une preuve d'exhaustivité —
n'en a trouvé aucun : `data/hl/funding.jsonl.gz`, `data/hl/meta.json` et
`docs/v5/LOOKS.jsonl` existent et sont empreints ; le `glob` et la marche
`-INVALID-{n}` visent `docs/machine/e2`, énuméré. Un test les épingle. Une
livraison qui ajoute un test d'existence à la clôture modifie un fichier
observé, paie `full`, et refait cette relecture.

**Le manifeste `tests/HISTORICAL-MANIFEST.json` est OBSERVÉ, pas déduit.**
Il porte quatre ensembles, chacun avec ses empreintes :

| ensemble | ce que c'est | angle mort qu'il ferme |
|---|---|---|
| `historical` | les modules de la validation | — |
| `closure` | les modules de production **réellement chargés**, lus dans `sys.modules` en fin de session | l'AST ne voit pas les imports dynamiques ni les `__init__.py` de paquet : il annonçait 11 fichiers, la session en observe **13** |
| `data` | les **fichiers** d'archive réellement touchés, avec leur SHA-256 | le manifeste ne portait qu'un préfixe, `data/hl/`, présenté comme une preuve : un préfixe ne bouge pas quand le contenu change |
| `anchors` | le hook d'audit et son générateur | sans eux, on affaiblit l'observation sans qu'une empreinte ne bouge |

Le complément est disjoint des quatre par construction : ce qui s'économise
est DÉFINI comme ce qu'ils ne tiennent pas. C'est pourquoi le refus « liste
blanche touchée » du hook a disparu avec la liste — il gardait une
disjonction qui ne peut plus être rompue.

**Le manifeste est produit et vérifié DANS le processus qui a fait le
travail.** Un hook d'audit Python, armé *seulement* pour l'invocation
historique par une variable d'environnement — jamais par une inspection des
marqueurs, qui dépendrait de l'ordre de collecte —, capte **trois**
événements : `open`, `os.listdir` et `os.scandir`. `open` seul manquait tout
ce qui passe par un parcours de répertoire.

Chaque chemin observé est **normalisé** (`realpath` depuis le répertoire
courant) avant toute comparaison : l'événement rend le chemin tel que
l'appelant l'a écrit, relatif ici, absolu là, et la liste blanche était
comparée en absolu — une même lecture échappait au contrôle selon sa forme.
Un chemin qu'on ne sait pas résoudre ne devient jamais silencieusement
« aucune lecture » : il fait échouer la session.

**La collecte historique est CIBLÉE sur les modules déclarés.**
`pytest tests -m historical` collecte toute la suite avant de désélectionner,
donc importe tout : `sys.modules` contenait alors **103** modules de
production — la clôture du *processus*, pas celle de la validation. Cibler
est sûr parce qu'une autre preuve le tient : un test compare nommément les
tests désélectionnés par `not historical` à l'ensemble déclaré.

**Régénérer le manifeste coûte une validation historique complète**
(`scripts/ci/historical_manifest.py --write`). C'est ce que « observé » veut
dire : on ne peut pas lire dans un fichier ce qu'un processus chargera.

**La définition d'« historique », écrite pour qu'elle ne dérive pas.** Est
historique un module qui rejoue **l'archive committée** (`data/hl/`) à
travers le moteur de recherche, et dont le coût est donc réellement payé en
intégration continue. `tests/test_m1_adapter.py` lit une archive
d'exploration absente du dépôt (`data/binance/`) : ses deux contrôles de
parité **sautent** partout où l'archive manque, et le fichier entier coûte
4,4 s. Il reste dans la suite normale.

**Ce que cette séparation n'accélère pas.** Elle ne réduit d'aucune seconde
le coût de la validation historique elle-même, et rien n'a été retiré, sauté
ni allégé pour faire baisser un chiffre. Une livraison qui touche le code
paie exactement ce qu'elle payait avant.

## La carte des dépendances historiques — observée, pas déduite

Le job de tests met une vingtaine de minutes, dont l'essentiel dans **une**
validation historique : `tests/test_e2_adapter.py` rejoue l'archive
committée `data/hl/` à travers le moteur de recherche. Économiser cette
validation quand une livraison ne la touche pas suppose de savoir
exactement ce dont elle dépend. `tests/HISTORICAL-MANIFEST.json` est cette
carte, et le décideur ci-dessus la lit.

| ensemble | ce que c'est | angle mort qu'il ferme |
|---|---|---|
| `historical` | le module de la validation | — |
| `closure` | les modules de production **réellement chargés**, lus dans `sys.modules` en fin de session | l'AST ne voit ni les imports dynamiques ni les `__init__.py` de paquet : il annonçait 11 fichiers, la session en charge **13** |
| `files` | **tous** les fichiers du dépôt réellement ouverts, avec leur SHA-256 — 24 | deux filtres successifs mentaient : d'abord un simple préfixe `data/hl/` présenté comme une preuve, puis un filtre `data/` qui laissait dehors les **20** autres fichiers ouverts (rapports `docs/machine/e2/`, registres, lectures `docs/v5/`) |
| `dirs` | les répertoires **énumérés**, empreints par leur **composition** — 6 | `docs/machine/e2/` est parcouru par un `glob("*INVALID*.json")` dont le résultat EST le sujet de l'assertion : ajouter ou retirer un fichier là change ce que la validation observe, sans qu'aucun contenu n'ait bougé. Une empreinte de contenu ne peut pas voir ça |
| `anchors` | le hook d'audit et son générateur | sans eux, on affaiblit l'observation sans qu'une empreinte ne bouge |

**Une limite, nommée plutôt qu'ignorée.** L'observation commence quand
`tests/conftest.py` est importé : ce que pytest lit AVANT — `pyproject.toml`,
sa propre configuration — est hors de portée du hook et n'entre pas dans la
carte. Le couvrir demanderait d'armer le hook avant pytest.

**Conséquence, et ce qui l'a changée (arbitrage A, Vincent 2026-09-15).**
Six répertoires étaient empreints par leur composition, dont `tests` et
quatre paquets de `src/` : y **ajouter** un fichier périmait la carte et
faisait payer la suite complète — 10 des 14 raisons `full` relevées sur 21
runs. Le hook attribue désormais chaque énumération à son **appelant**.
Celles de l'import Python (`importlib._bootstrap_external`) et de la
collecte pytest (`_pytest`) rangent leur répertoire dans `mechanical_dirs`,
**nommé sans empreinte** : un fichier ajouté n'y est lu par la session
historique que si un module de la clôture l'importe par son nom — donc en
changeant — et un test épingle que la clôture ne contient aucun import
dynamique. Tout autre appelant reste comparé par composition :
`docs/machine/e2`, parcouru par le `glob` du test, reste dans `dirs`.

Le décideur juge ces additions lui-même, fail-closed : une addition qui
change la composition d'un répertoire de `mechanical_dirs` n'est économisée
que si l'entrée neuve est **le fichier lui-même**, un module `.py` qui n'est
pas un `conftest.py`. `pytest.ini`, `tox.ini`, `setup.cfg`, tout fichier
non-`.py`, tout `conftest.py` et **tout sous-répertoire neuf** y paient
`full` — un paquet neuf masquerait un module du même nom, le chargeur
préférant le paquet (constat du gate QA, 2026-09-15). Les caches (`__pycache__`, `.pytest_cache`, `.git`) restent
exclus des compositions — sans quoi la carte serait périmée selon que la
suite a tourné ou non, et le chemin rapide inatteignable. La liste de ces
noms vit dans le générateur et VOYAGE dans le manifeste : le hook qui
l'écrit et le décideur qui la relit lisent la même.

**`pyproject.toml` est toujours `full`.** Le hook démarre à l'import de
`conftest.py` ; pytest lit ce fichier avant. Une dépendance qu'on ne sait
pas observer n'appartient jamais au complément — le complément est fait de
ce qu'on SAIT ne pas lire. C'est la raison de l'ensemble des onze chemins
toujours complets, dont il est le premier. Un test discriminant l'impose,
même contre `TEST_SCOPE_FORCE=normal`.

**Le manifeste est produit dans le processus qui fait le travail.** Un hook
d'audit Python, armé *seulement* par une variable d'environnement — jamais
par une inspection des marqueurs, qui dépendrait de l'ordre de collecte —,
capte **trois** événements : `open`, `os.listdir` et `os.scandir`. `open`
seul manquait tout ce qui passe par un parcours de répertoire.

Chaque chemin observé est **normalisé** avant toute comparaison : l'événement
rend le chemin tel que l'appelant l'a écrit, relatif ici, absolu là. Un
chemin qu'on ne sait pas résoudre ne devient jamais silencieusement
« aucune lecture » : il fait échouer la session.

**La collecte historique est ciblée sur les modules déclarés.**
`pytest tests -m historical` collecte toute la suite avant de désélectionner,
donc importe tout : `sys.modules` contenait alors **103** modules de
production — la clôture du *processus*, pas celle de la validation.

**Régénérer coûte une validation historique complète**
(`scripts/ci/historical_manifest.py --write`). C'est ce que « observé » veut
dire : on ne peut pas lire dans un fichier ce qu'un processus chargera. La
régénération est déterministe — deux passes rendent le même fichier à
l'octet près.

**La définition d'« historique », écrite pour qu'elle ne dérive pas.** Est
historique un module qui rejoue **l'archive committée** (`data/hl/`) à
travers le moteur de recherche, et dont le coût est donc réellement payé en
intégration continue. `tests/test_m1_adapter.py` lit une archive
d'exploration absente du dépôt (`data/binance/`) : ses deux contrôles de
parité **sautent** partout où l'archive manque, et le fichier entier coûte
4,4 s. Il reste dans la suite normale.

## Le navigateur des tests de rendu — et ce qu'il ne prouve pas

Depuis le lot **CI-D1**, la suite ne télécharge plus de navigateur et
n'exécute plus aucune commande `apt` : elle prend **le navigateur que
l'image `ubuntu-24.04` porte déjà**. Ce que le lot supprime est nommément la
**panne APT** de cette préparation — `--with-deps` installait depuis des
dépôts tiers, hors de notre contrôle, les paquets que Chromium réclame
(`libnss3`, `libgbm1`, `libasound2`, `libcups2`, polices Liberation), que le
`.deb` de Google Chrome présent sur l'image déclare lui aussi en dépendances.

**Ce qui est établi.** `_find_chromium`
(`src/openinterests/renderers/plan_chart.py`) interroge, dans cet ordre :
`OI_CHROMIUM`, puis `shutil.which` sur `chromium`, `chromium-browser`,
`google-chrome`, `chrome`, et **seulement ensuite**
`~/.cache/ms-playwright`. Le cache de Playwright est donc le **dernier**
recours, jamais le premier.

**Ce qui est documenté.** L'image installe `/usr/bin/chromium` et
`/usr/bin/chromium-browser` (liens vers
`/usr/local/share/chromium/chrome-linux/chrome`) ainsi que
`/usr/bin/google-chrome` — script `install-google-chrome.sh` du dépôt
`actions/runner-images`.

**Ce qui reste une inférence, et n'est pas affirmé ici.** Que le binaire
téléchargé par `playwright install` n'ait jamais servi, ou que le navigateur
lancé après ce lot soit le même qu'avant : les deux se *déduisent* de ce qui
précède, aucun run ne les a mesurés. Le prochain run établira le chemin et
les versions réellement utilisés.

### Ce que le vert n'atteste toujours pas, de ce côté

- **que la production rende avec le même navigateur.** Le VPS installe
  Playwright *et* son chromium (`deploy/vps-setup.sh`), et `_find_chromium`
  y répond selon ce que cette machine porte. La CI répond du rendu **sur
  l'image du runner**, jamais de celui du VPS ;
- **que l'image continue de porter un navigateur.** `ubuntu-24.04` fixe la
  version d'Ubuntu, **pas le contenu de l'image** : GitHub la reconstruit,
  et le navigateur qu'elle porte, sa version et ses chemins peuvent changer.
  L'étiquette retire seulement le saut d'une LTS à la suivante que
  `ubuntu-latest` imposait. Le jour où le navigateur disparaîtrait, tout job
  qui requiert le rendu **échoue** — il ne saute pas : des tests de rendu qui
  passent par absence sont la classe V-57 ;
- **que le rendu soit identique d'une version de navigateur à l'autre.**
  L'image met à jour son Chrome/Chromium à son rythme ; les tests de rendu
  mesurent des pixels et des extents de texte. Un écart de rendu est un
  échec de test, pas un faux vert — mais il n'est pas prévisible ici ;
- **que Chromium soit découplé du moteur.** D1 ne fait pas cela : c'est
  l'objet de CI-D2, section suivante.

### Ce que le job publie, et pourquoi

Trois faits atterrissent dans le journal du run, **mesurés et non recopiés** :
le chemin exact de l'exécutable, la version du navigateur (celle que
Playwright rapporte du binaire qu'il vient de lancer) et la version de
Playwright. Une étape dédiée exige que le chemin **publié** soit exactement
celui que `_find_chromium` **résout**, et que ce soit lui qui soit passé à
`launch` : un job qui publierait un chemin et en lancerait un autre ferait
du journal une fiction. `tests/test_ci_topology.py` exécute ces deux étapes
avec un PATH de doublure et un Playwright de doublure — la propriété est de
comportement, une lecture de sous-chaîne ne la tiendrait pas.

Playwright est épinglé à la version que la **production** déclare
(`deploy/requirements.txt`). Le test ne recopie pas ce numéro : il le lit
là-bas, pour qu'un pin de CI qui s'écarterait du VPS rougisse.

### Revenir en arrière

Le lot CI-D1 ne touche que trois fichiers, et **aucun code métier** :
`.github/workflows/tests.yml`, `tests/test_ci_topology.py`, ce fichier.
Aucun test du moteur ni du renderer n'est modifié ; la population de la
suite est inchangée.

```bash
# le lot est un commit unique : l'annuler suffit
git revert --no-edit <SHA du lot CI-D1>
```

**Et rien d'autre.** Restaurer ces trois fichiers depuis une base antérieure
(`git checkout <ancien SHA> -- …`) écraserait tout changement qui leur serait
arrivé entre-temps : le revert n'annule que ce que CE lot a écrit.

Effet de ce retour : le job réinstalle chromium par `playwright install
--with-deps` et repasse sur `ubuntu-latest`. Rien d'autre ne bouge — ni le
nom du check `tests`, ni l'enchaînement `needs: tests` → `qa / qa`, ni le
décideur de périmètre, ni la règle de protection de branche.

## Le navigateur n'est requis que si le rendu l'est (CI-D2)

Depuis **CI-D2**, une livraison qui ne touche que le moteur ne résout, ne
lance et n'installe aucun navigateur, et **désélectionne** les tests de
rendu. Toute autre livraison garde le comportement de CI-D1 en entier. Le but
est l'isolation : une panne du navigateur de l'image ne bloque plus une
livraison moteur. Aucun gain de minutes n'est revendiqué.

**Deux décisions indépendantes.** `scope` (`scripts/ci/test_scope.sh`) dit si
la validation historique est payée ; `render` (`scripts/ci/render_scope.sh`)
dit si le navigateur est préparé et si les tests de rendu tournent. Aucune ne
lit l'autre ; l'invocation historique et le contrat de forme du SDK reçoivent
la même commande sur les deux chemins.

**La décision est prise avant toute installation**, juste après le cadrage,
et elle est fail-closed. `render=not_required` exige que **chaque** chemin du
diff de la branche entière, ajouté ou modifié, soit un chemin moteur reconnu :

- `src/openinterests/research/…` et `docs/…` ;
- exactement `deploy/.qa`, `scripts/mutate_execution.py`,
  `tests/HISTORICAL-MANIFEST.json` ;
- un module `tests/<nom>.py` de premier niveau, hors `conftest.py` et
  `__init__.py`, qui ne cite ni `renderers`, ni `playwright`, ni `chromium`.

Tout le reste rend `render=required` : le renderer et ce qu'il importe
(`read.py`, `cards/`, `pointer_index.py`, le paquet racine), ses données
(`exemplars/`, `tests/fixtures/`, le JS vendu), les dépendances partagées
(`pyproject.toml`, `uv.lock`, `deploy/requirements.txt`, le workflow, le
script lui-même), un chemin inconnu, une suppression, un renommage, un nom
cité par git, un diff vide ou illisible. `RENDER_FORCE=required` ne peut que
demander plus.

**Pourquoi ces chemins-là.** Les tests de rendu, exécutés contre un vrai
navigateur le 2026-09-13, ont chargé douze modules de production et ouvert
trois fichiers de données : aucun n'est un chemin moteur. Rejouées par le
script, les huit livraisons moteur parmi les douze dernières mergées rendent
`not_required` ; les quatre qui touchaient le workflow, le gate ou le routage
rendent `required`.

**Désélectionné n'est pas sauté.** Les tests de rendu portent le marqueur
`render`, posé avec le skip « no headless chromium » par un **seul**
décorateur (`needs_browser`, `tests/test_plan_chart.py`). Sur le chemin
moteur, la suite normale tourne sans Playwright avec `-m "… and not render"`.
Partout, un skip qui cite le navigateur ou Playwright est un échec ; quand le
rendu est requis, **tout** skip de `tests/test_plan_chart.py` en est un.

### Ce que `tests/test_ci_topology.py` recontrôle à chaque run

- la **population** : tout l'arbre est collecté avec un Playwright qui ÉCHOUE
  à l'import, sous les deux sélections que le workflow passe réellement ;
  marqueur `render` = skip navigateur, chemin requis = suite normale de
  référence, chemin moteur = référence moins exactement les tests de rendu.
  Aucun nombre n'est recopié ;
- la **clôture** : chaque module importé par les tests de rendu (imports
  imbriqués compris), le collecteur et un fichier de chaque racine de
  données sont modifiés seuls, et le vrai script doit rendre `required` ;
  aucun import dynamique n'est permis dans cette clôture ;
- le **câblage** : les étapes sont exécutées avec des doublures — aucun
  navigateur lancé ni `uv` appelé sur le chemin moteur ; toute valeur de
  `render` autre que `not_required`, absente comprise, garde D1.

### Ce que CI-D2 n'atteste pas

- **les lectures de données futures.** Les fichiers ouverts par les tests de
  rendu ont été observés une fois, localement ; en CI, seule la clôture
  d'imports est recontrôlée. Un test de rendu qui se mettrait à lire sous
  `docs/` ne serait pas vu par ce contrôle ;
- **l'effet d'un module de test moteur sur la session.** Un module qui
  altérerait un état global à l'import ne casserait les tests de rendu qu'à
  la prochaine livraison qui les exécute ;
- **l'environnement historique.** L'invocation historique garde sa roue
  Playwright à l'identique, sur les deux chemins : c'est une roue, jamais un
  navigateur, et la changer toucherait une validation observée.

### Revenir en arrière

```bash
# le lot est un commit unique : l'annuler suffit
git revert --no-edit <SHA du lot CI-D2>
```

**Ou réarmer le navigateur sans revert** : poser `env: RENDER_FORCE: required`
sur l'étape « Decide whether this delivery needs the browser ». Chaque
livraison repasse alors par le comportement de CI-D1. Le marqueur `render`
est inerte sans la sélection `-m` : aucun test n'est perdu dans les deux
cas, et ni le check `tests`, ni `qa / qa`, ni le routage historique ne
bougent.

## Le contrat de forme du SDK — des identités citées, jamais découvertes

Le job `tests` exécute, hors de la suite normale et avec le SDK épinglé
(`deploy/probe-requirements.txt`), les tests marqués `sdk_contract` : ils
construisent le vrai `Exchange` du SDK, hors réseau, et traversent sa
sérialisation réelle. Leurs identités sont **nommées une à une** dans
l'étape — une collecte par marqueur interromprait la collecte sur la
première dépendance absente —, et `tests/test_ci_topology.py` exige que la
liste de l'étape soit **égale** aux tests du fichier : un test ajouté sans
être nommé ne tournerait nulle part.

Ce qu'ils tiennent : la conversion du `cloid`, la traduction de
`market_open` et de la mise à plat, le retrait délégué tel quel, et, depuis
le 2026-09-17 (« Câbler l'ordre approuvé », #504), l'expiration de l'ordre
approuvé — `expiresAfter` présent dans le message signé, retiré de l'objet
après l'appel, absent d'une sortie qui suit.

Ce qu'ils n'attestent pas : ce que l'exchange répond. La forme d'un rejet
pour `expiresAfter` périmé reste une mesure de classe C du runner canary.

## Qui répond de quoi

| preuve | instrument | où |
|---|---|---|
| le code fait ce que les tests décrivent | `tests.yml` (CI) | runner GitHub, chaque push |
| les invariants tiennent sur les données live du jour | `deploy/smoke.py` | VPS, 05:30 UTC |
| le câblage déclaré est le câblage réel | `deploy/health_check.py` | VPS, via `report.yml` quotidien |
| le diff mérite de merger | gate QA (`analysis/qa.py`), appelé par `tests.yml` | VPS, chaque livraison, après `tests` vert |

Un raisonnement qui invoque « la CI est verte » pour l'une des lignes
2-4 est une erreur de catégorie — le vert cité ne mesure pas la chose
affirmée.

## Les workflows à marqueur ignorent les push forcés — pourquoi ce
## n'est pas une porte dérobée

Chaque canal à marqueur (`deploy/.qa`, `.probe`, `.report`, `.trigger`…)
porte `!github.event.forced` : le force-push du rebase post-merge ne
re-tire jamais un workflow (décision du 2026-08-01 — un merge ne doit
pas double-tirer les canaux). Conséquence assumée : après un force-push,
le gate QA ne tourne PAS tant que le marqueur n'est pas retouché par un
push normal.

Ce que ce saut ne peut PAS produire : du code mergé sans review. Trois
raisons, chacune vérifiable :

1. **Rien ne merge par push.** Un force-push réécrit la BRANCHE de
   travail ; `main` n'avance que par pull request, et l'opérateur ne
   merge qu'après avoir LU un PASS du gate sur le SHA de tête (clause
   « rien ne merge sans passage QA », 2026-08-13).
2. **Le gate refuse de juger un SHA sans check `tests` vert** — la
   ceinture ; la protection de branche exigeant `tests` est la
   bretelle (le geste manuel de Vincent, Settings → Branches).
3. **Le fichier marqueur n'atteste rien.** `deploy/.qa` est le
   DÉCLENCHEUR d'un run de review, jamais la preuve qu'une review est
   passée : le verdict vit dans le job `qa / qa` du run `tests.yml`
   (exit 0/1), pas dans le contenu du fichier. Avancer son horodatage à la main ne « valide »
   rien — cela demande un run, dont l'exit code décide.

Le risque résiduel réel est opérationnel, pas mécanique : un opérateur
qui mergerait SANS avoir lu de PASS. C'est une discipline de processus,
du même ordre que « la protection de branche est le geste de Vincent »
— documentée ici pour que la limite soit citable, jamais présentée
comme un vert automatique.

## Le workflow `backup` ne tourne plus qu'à la main (2026-09-18)

*Décision Vincent 2026-09-18, à la clôture de la collecte legacy et du
shadow de la Stratégie Positionnement.* La planification quotidienne est
retirée : la copie du 18/09 échouait sur un fichier de plus de 100 Mo
(`hlwal_HYPE.jsonl`), et rien de ce qu'elle copiait ne croît plus. La copie
de référence est le tag immuable `copie-froide-2026-09-17`, sur le commit
`648fd99` de `vps-data-backup` ; son message déclare ce qui y manque, les
snapshots forward `data/hl/forward_*`, que l'ancienne copie non récursive
n'a jamais portés.

Ce que le workflow garde et ce qu'il refuse :

- **charge utile explicite** (`PAYLOAD`), vide tant que les journaux de
  Machine V2 n'existent pas sur le VPS ; **un lancement à vide échoue**,
  un succès qui ne sauvegarde rien n'est pas un succès ;
- **aucune lecture ignorée** : un fichier déclaré et absent fait échouer
  l'archive, plus de `--ignore-failed-read` ;
- **copie récursive** (`cp -r`) : un sous-dossier voyage avec son
  arborescence.

Ce vert n'atteste toujours pas qu'une restauration fonctionne : elle
s'exerce à part, dans un emplacement propre.
