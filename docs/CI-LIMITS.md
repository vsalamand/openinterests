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
économise est `normal`, et elle exige que TOUT soit connu : chaque chemin du
diff dans la liste blanche, chaque statut une simple modification, chaque
empreinte du manifeste conforme. Renommage, suppression, diff vide, base de
fusion introuvable, erreur git, manifeste périmé, chemin inconnu →
**`full`**. `TEST_SCOPE_FORCE=full` peut demander plus ; **aucun
interrupteur ne force `normal`** — un interrupteur qui économise est un
interrupteur qui, un jour, économisera la mauvaise fois.

**La liste blanche ne préautorise aucun fichier absent.** Elle ne contient
que des fichiers qui existent, jamais un répertoire ni un motif. Un fichier à
venir n'y figure pas : une liste fermée n'accorde pas aujourd'hui une
permission à un contenu que personne n'a lu, et sa création rend `full`.

**Le manifeste `tests/HISTORICAL-MANIFEST.json`** porte les trois ensembles
et leurs empreintes : les modules historiques, la **fermeture transitive** de
leurs imports du projet, et les préfixes de données qu'ils lisent. La liste
blanche est disjointe des trois — si un fichier autorisé était lu par la
validation historique, le modifier sauterait précisément le contrôle qui en
dépend.

**Le manifeste est vérifié dans le processus qui a fait le travail.** Un hook
d'audit Python, armé *seulement* pour l'invocation historique par une
variable d'environnement — jamais par une inspection des marqueurs, qui
dépendrait de l'ordre de collecte —, observe ce que ce processus ouvre
réellement et refuse la session s'il a lu un fichier de la liste blanche, ou
si une empreinte a bougé.

**Ce que cette séparation n'accélère pas.** Elle ne réduit d'aucune seconde
le coût de la validation historique elle-même, et rien n'a été retiré, sauté
ni allégé pour faire baisser un chiffre. Une livraison qui touche le code
paie exactement ce qu'elle payait avant.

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
