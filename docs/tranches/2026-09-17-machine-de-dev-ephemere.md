---
resultat_executable: Depuis le terminal du Mac, `scripts/devbox/oi-dev.sh` crée une machine Scaleway éphémère isolée de la production, y installe le dépôt au SHA de GitHub avec Python 3.12, Chromium et Claude Code, et la supprime avec son IP et son volume — garantie par une garde locale et un balayeur Scaleway indépendant.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 393
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — La machine de développement éphémère (Scaleway)

*Mandat Vincent 2026-09-16 et 2026-09-17 : « Développer et valider
OpenInterests à distance, sans charger le Mac ». Scaleway retenu par décision
définitive, sans comparaison. La PR « Sortir le runner CI et le gate QA du
VPS de production » (#493, serveur permanent) a été refusée et fermée sans
merge. Base réelle : `9dad756`. Aucun workflow, rien sous `deploy/` ni sous
`scripts/ci/`. Brief écrit après la preuve distante, AVANT le push : la
preuve est ce que la configuration versionne.*

## Incertitude décisionnelle réduite

**Peut-on faire tourner la suite complète et la campagne de mutations hors
du Mac, pour 0 à 5 € par mois, sans machine permanente ni secret de
production ?** Mesuré le 2026-09-17 sur une PRO2-S du projet
`openinterests-dev` : installation en 66 s, test ciblé 26/26, suite complète
3 960 réussis (6 sautés, tous facultatifs par conception), campagne complète
sur 6 travailleurs. La question restante était la reproductibilité et
l'arrêt garanti : c'est ce que cette livraison fixe.

## Métrique primaire

Aucune métrique de la machine de trading : le coût et la disponibilité des
validations (`docs/LIVRAISON.md`, « Sceller, contrôler, puis seulement
payer »), sans charge lourde sur le Mac.

## Chemin nominal

`up` crée l'instance (PRO2-S, Paris 1, Ubuntu 24.04, disque bloc 40 Go,
IPv4) étiquetée `expires=<epoch>`, attend qu'elle tourne, écrit une
configuration SSH qui ne propose que la clé de développement et ne transfère
jamais l'agent, puis arme la garde locale. `provision` lit le SHA que GitHub
sert pour la branche, transfère exactement ce commit, vérifie le SHA sur la
machine, puis lance `provision.sh` : `/tmp` en mémoire, hôtes Hyperliquid
vers une adresse morte, uv et Python 3.12, un interpréteur de campagne au
chemin fixe, Chromium de Playwright 1.62.0 derrière `OI_CHROMIUM`, Claude
Code. `fetch` rapatrie une branche committée sur la machine ; le Mac pousse.
`down` supprime l'instance avec son IP et son volume, attend sa
disparition, puis inventorie le projet. `cost` rend la durée et le coût à
l'heure entamée. Le balayeur, lancé toutes les 10 minutes par une tâche
Scaleway, supprime ce qui a dépassé son bail.

## Chemin d'erreur

Sept branches, sept gestes distincts :

1. **projet non vide au `up`** → `up` refuse ; geste : `down` ou
   `inventory`, puis décider ;
2. **bail demandé au-delà de 240 min** → refus ; geste : un bail plus court ;
3. **branche absente de GitHub au `provision`** → refus ; geste : la
   pousser d'abord ;
4. **inventaire non vide après `down`** → sortie 1 avec la liste ; geste :
   supprimer à la main ce qui reste (console) ;
5. **suppression refusée par le balayeur** (API en erreur) → les autres
   suppressions continuent, la tâche sort en échec ; geste : lire l'échec,
   le passage suivant réessaie ;
6. **balayeur inopérant** — sans projet ni clé (sortie 2), absent, premier
   passage en échec au déploiement, ou dernier passage en échec : `up`
   refuse de créer une machine ; geste : réparer ou réinstaller la tâche
   avant toute session ;
7. **instance qui ne disparaît pas** après `TRIES × POLL` secondes (cinq
   minutes par défaut) → `down` s'arrête en le disant, sans inventaire ;
   geste : la supprimer dans la console.

Une instance éteinte, que « terminate » refuse, est supprimée directement :
ce n'est pas une branche pour l'opérateur, le passage suivant reprend son
volume et son IP.

## Interruption

Terminal fermé ou Mac endormi pendant la session : la garde locale tourne
sous `caffeinate` et lance `down` à l'échéance ; si le Mac est éteint, le
balayeur supprime l'instance au plus tard dix minutes après son bail. Une
campagne coupée sur la machine se relance par la même commande, qui la
reprend grâce à l'interpréteur au chemin fixe.

## Reprise

`inventory` dit l'état réel du projet ; `down` est idempotent ; `cost` se
calcule depuis les instants enregistrés sous
`~/.cache/openinterests/devbox/`.

## Surfaces jumelles

- La commande de la suite existe dans `.github/workflows/tests.yml` et dans
  `docs/DEVBOX.md` : la seconde recopie la sélection de la première
  (`not historical and not sdk_contract`, Playwright 1.62.0). Un changement
  de sélection en CI doit se reporter dans `docs/DEVBOX.md`.
- La consigne de lancement de la campagne (Python 3.12 sans SDK,
  `PYTHONPATH=src`) est tenue par `scripts/mutate_execution.py` et par
  `docs/DEVBOX.md`.
- Les prix de l'IPv4 et du disque sont écrits dans `oi-dev.sh` et dans
  `docs/DEVBOX.md` ; celui de l'instance est lu à l'API.

## Doubles nécessaires

Une API Scaleway **stricte** pour le balayeur : une lecture non déclarée
fait échouer le test ; les écritures sont enregistrées, et une panne se
déclare par chemin. Aucun appel réel à Scaleway dans la suite.

## Bloqueur MVP contre dette

**Maintenant** : création, installation au SHA de GitHub, suppression
prouvée, garde locale, balayeur indépendant, coût de session.

**Dette nommée** :

- **les deux tests du contrat de forme du SDK qui contactent le testnet**
  (`tests/test_probe_pilot.py`, fonction `_exchange_reel`, construite sans
  `meta` ni `spot_meta`) : sur la machine, où Hyperliquid est bloqué, ils
  tombent ; en CI, ils joignent `api.hyperliquid-testnet.xyz` alors que
  leur docstring dit « hors réseau ». Hors de ce chantier, à trancher par
  Vincent avant la prochaine livraison qui touche ce fichier ;
- **la clé du balayeur** est posée en variable de la tâche, lisible par les
  membres de l'organisation ; le gestionnaire de secrets Scaleway la
  cacherait, au prix d'un droit de plus. À revoir si l'organisation compte
  un jour un autre membre.

## Tests d'effet attendus

- supprimer la comparaison `expires < now` → le test du bail dépassé tombe ;
- supprimer le repli sur l'âge → le test de l'instance sans étiquette tombe ;
- supprimer la branche « instance éteinte » → son test tombe (terminate au
  lieu de DELETE) ;
- garder un volume ou une IP attachés → le test des orphelins tombe ;
- laisser une panne interrompre la boucle, ou rendre 0 malgré elle → le test
  de la panne isolée tombe ;
- balayer sans projet ou sans clé → le test du refus tombe ;
- une faute de syntaxe dans `oi-dev.sh` ou `provision.sh` → le test
  d'analyse tombe ;
- `cost` qui lit le prix de l'API comme un nombre, ou refuse une date à
  cinq décimales → le test du coût tombe ;
- `down` lancé par la garde qui tue son propre pid → le test de la garde
  tombe (le processus meurt par SIGTERM) ;
- `up` qui crée sans balayeur sain → le test du balayeur absent ou en échec
  tombe (le faux `scw` refuse la création) ;
- une attente sans borne dans `down` → le test de l'instance bloquée tombe
  (il pend jusqu'au délai du test) ;
- `sweeper-deploy` qui annonce un succès sans exécution réussie → le test
  du premier passage tombe ;
- un balayeur qui ignore les snapshots d'instance classiques, ou qui prend
  une liste illisible pour un projet vide → le test du snapshot classique
  tombe ;
- `sweeper-deploy` qui refuse une tâche existante, ou qui en crée une
  seconde → le test de la mise à jour en place tombe (le faux `scw` n'a
  pas de création à offrir quand la tâche existe).

Le côté Mac est éprouvé contre un faux `scw` **strict** : un appel non
déclaré sort en 99 et fait échouer la scène.

Les commandes `up`, `provision`, `down` et `cost` sont prouvées par la
session réelle du 2026-09-17 (identifiant d'instance, SHA, inventaire vide
et coût dans le rapport de livraison), pas par des doublures : leur objet
est l'API réelle.

## Règle d'arrêt

Si la machine ne peut pas être supprimée par l'API avec la clé limitée au
projet, ou si une garantie d'arrêt exige un droit hors du projet, l'unité
s'arrête et remonte à Vincent.

## Justification de cohésion

**Un seul contrat** : « une machine qui naît et meurt sans rien laisser
facturé ». La création sans la suppression, ou la suppression sans le
balayeur, laisserait précisément la fenêtre d'une instance oubliée.

**Des preuves inséparables** : la session réelle prouve ensemble la
création, l'installation au SHA, les validations, la suppression et le
coût ; le balayeur est la seule partie hors ligne, testée ici même.

**Une coupe n'enlèverait aucun risque** : deux livraisons paieraient deux
suites et deux gates pour le même outil, et la première laisserait une
commande qui crée sans garantie de suppression.

## Estimation et marges

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **393** (332 au premier envoi, 381 au round correctif) | 57 sous le refus dur de 450 | **Troisième soumission, par adjudication explicite de Vincent (2026-09-17)** après l'arrêt réglementaire : le compteur des rounds reste à deux, la correction se limite aux deux constats fondés du second passage du gate (le balayeur supprime aussi les snapshots d'instance classiques ; `sweeper-deploy` met à jour une tâche existante au lieu de refuser), environ 25 lignes annoncées, **+12 mesurées en net** (29 ajoutées, 17 retirées : la spécification de la tâche est mise en commun entre création et mise à jour). Avant elle : 216 la commande, 51 l'installation, 114 le balayeur. **L'écart de 49 lignes** : les trois constats fondés du gate QA (exécution vérifiée du balayeur, balayeur sain exigé par `up`, attente bornée de `down`) et trois défauts trouvés par la session réelle (prix lu comme objet monétaire, date à cinq décimales, garde qui se tuait elle-même). **Au-dessus de la cible de 300, d'où la justification de cohésion** |
| `branches_non_nominales` | **7** (6 au premier envoi) | 1 sur 8 | la septième, l'instance qui ne disparaît pas, est un constat du gate QA |
| `budget_semantique` | 4 | 2 sur 6 | trois fichiers de code et un test ; la documentation pèse peu |
| fichiers | 8 | 4 sur 12 | brief, marqueur, trois scripts, test, `docs/DEVBOX.md`, `docs/README.md` ; plus le manifeste historique si l'ajout d'un test le périme |

Livraison menée sous le régime recalibré de la cible 300 / refus 450.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
