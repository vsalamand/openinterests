---
resultat_executable: Le job qa/qa et l'installation du runner auto-hébergé ciblent un hôte Linux persistant dédié (hors VPS de production) ; le VPS de production n'exécute plus aucun job GitHub Actions.
source_autoritative: docs/CI-LIMITS.md
lignes_production_estimees: 150
branches_non_nominales: 6
budget_semantique: 6
---

# Tranche — Hôte de développement/CI déporté, livraison 1/3

*Contexte du chantier (mandat Vincent 2026-09-16, architecture Fable) : trois
livraisons — (1) cet hôte + le job de tests déporté, (2) campagne distante
traçable et machine éphémère à cœurs dédiés, (3) bascule définitive et refus
des campagnes de mutation complètes sur macOS. Cette tranche ne couvre QUE la
première. Paquet complet estimé, avec ses incertitudes (principe 1 de
`docs/LIVRAISON.md`) : livraison 2 est la plus grande et la plus incertaine —
provisionnement/destruction d'une machine par API, tags, extinction et
balayeur, harnais de calibration du parallélisme — probablement 8 à 12
fichiers et 250 à 400 lignes, potentiellement au-dessus de la cible et
peut-être à redécouper en sous-unités une fois cadrée ; livraison 3
(décommissionnement du runner VPS et garde anti-macOS) estimée à 6-10
fichiers, 150-300 lignes. Ces deux chiffres sont des ordres de grandeur, pas
un engagement — ils seront recadrés à l'ouverture de chaque livraison.

## Incertitude décisionnelle réduite

Le gate QA (`analysis/qa.py`, appelé par `qa.yml`) et l'installation du
runner auto-hébergé (`deploy/setup-runner.sh`, `runner.yml`) tournent
aujourd'hui **sur le VPS de production** (labels `self-hosted, vps`,
`RUNNER_EXPECTED_SINCE` armé depuis le 2026-09-04). C'est exactement ce que
le mandat de Vincent exclut : « VPS de production entièrement exclu ». Cette
tranche ferme l'incertitude « peut-on faire tourner le gate QA et
l'environnement de dev/test ailleurs que sur la machine qui exécute le
trading, sans rien casser dans les garde-fous qui surveillent cette même
machine ? ». Elle ne touche ni au moteur, ni à la stratégie, ni à
`analysis/qa.py` lui-même — seulement à la machine qui l'exécute.

## Métrique primaire

Ce n'est pas une tranche de recherche : elle ne touche à aucune des cinq
métriques primaires du North Star (`ROADMAP-V5.2` §1.0bis). Elle protège la
dimension **capacité** nommée dans le même cap (« sous contraintes de
drawdown, capital, capacité, temps, complexité, overfitting ») : le VPS de
production est une machine à 1 vCPU / 961 Mo qui exécute déjà les crons de
collecte et le shadow M1-C1 ; y faire tourner en plus le gate QA et
l'installation d'un runner est une consommation de capacité de la machine de
production pour un usage qui n'en a pas besoin. Elle réduit aussi la
**complexité** opérationnelle : une panne ou une saturation de la CI ne peut
plus interagir avec les crons de production sur la même machine.

## Chemin nominal

1. Vincent crée manuellement, via la console Hetzner, un serveur CX33 (4
   vCPU / 8 Go, ~8,49 €/mois) — aucune automatisation de provisionnement
   n'est nécessaire pour cet hôte persistant.
2. Vincent pose dans les secrets GitHub du dépôt : `DEV_HOST_SSH_KEY`,
   `DEV_HOST_USER`, `DEV_HOST_HOST` (clé SSH dédiée, distincte de
   `VPS_SSH_KEY`), et `GH_RUNNER_REG_PAT` (jeton à portée fine,
   *Administration* du dépôt seule — remplace `GH_ADMIN_PAT` à portée
   admin générale pour ce canal).
3. Un push touchant `deploy/.runner` (hors `main`) déclenche `runner.yml`,
   qui SSH vers le nouvel hôte et exécute `deploy/setup-runner.sh` : compte
   dédié sans sudo, runner enregistré avec les labels `self-hosted, dev`,
   service systemd `actions.runner.openinterests.dev.service`.
4. Une livraison normale pousse `deploy/.qa` : `tests` tourne comme
   aujourd'hui sur `ubuntu-24.04` (runner GitHub) ; `qa / qa` tourne
   désormais sur `[self-hosted, dev]`, via SSH vers le nouvel hôte avec les
   secrets `DEV_HOST_*`. Le VPS de production n'est sollicité par aucun des
   deux jobs.
5. `deploy/health_check.py`, exécuté sur le VPS, ne vérifie plus la présence
   d'un runner local (il n'y en a plus à vérifier là) et ne signale pas de
   faux BLOCKER du fait que `qa.yml` cite désormais un label `dev` et non
   `vps`.

## Chemin d'erreur

- Secrets `DEV_HOST_*` absents ou faux → l'étape SSH de `runner.yml` ou de
  `qa.yml` échoue explicitement (motif déjà en place : pas de silence).
- `GH_RUNNER_REG_PAT` absent ou sans le droit *Administration* →
  `runner.yml` refuse avec un message nommé (motif déjà en place pour
  `GH_ADMIN_PAT`, conservé à l'identique sous le nouveau nom).
- Un `.env` existerait quand même sur le nouvel hôte et serait lisible par
  l'utilisateur runner → `setup-runner.sh` refuse l'installation (défense en
  profondeur conservée, jamais désarmée).
- L'hôte est injoignable au moment d'un `qa / qa` → le job échoue rouge,
  aucun verdict n'est rendu, aucun merge (même doctrine que l'actuel : un
  verdict absent n'est jamais un vert).

## Interruption

`deploy/setup-runner.sh` reste idempotent (propriété déjà documentée et
testée) : une installation interrompue en cours de route (coupure réseau
pendant le téléchargement du runner, par exemple) se corrige par un
deuxième lancement, qui ne ré-enregistre rien s'il est déjà fait et reprend
ce qui manque.

## Reprise

Relancer `deploy/setup-runner.sh` sur le nouvel hôte (même marqueur
`deploy/.runner`, même script) ; pour une livraison dont `qa / qa` a échoué
parce que l'hôte n'était pas encore prêt, relancer UNIQUEMENT le job échoué
du même run une fois l'hôte confirmé actif (`gh run rerun --failed`), jamais
un nouveau push sur un SHA qui a déjà payé `tests`.

## Surfaces jumelles

1. **Le nom de l'unité systemd.** Il vit une seule fois dans
   `deploy/setup-runner.sh` (`UNIT=...`) et est LU, jamais recopié, par
   `deploy/health_check.py::runner_unit()` (discipline déjà en place,
   constat [Q6] du 2026-08-23). Le renommer en `.dev.service` ne casse pas
   cette discipline ; il faut seulement vérifier qu'aucun troisième endroit
   ne le recopie (aucun trouvé par grep à ce jour).
2. **Le garde `runner_armed_coherently()`.** Il scanne aujourd'hui TOUT
   `runs-on:` contenant la sous-chaîne `self-hosted`, sans distinguer quel
   hôte. Si on se contente de mettre `RUNNER_EXPECTED_SINCE = None` sans
   corriger cette détection, `qa.yml` passant à `[self-hosted, dev]`
   déclenchera un faux BLOCKER (« un workflow tourne sur le runner
   auto-hébergé mais le garde n'est pas armé »), exactement le défaut que ce
   garde existe pour éviter — retourné contre lui-même. La détection doit
   devenir spécifique au label `vps`, pas à `self-hosted` en général : c'est
   le VPS que ce garde surveille, jamais une autre machine.
3. **La constante `SECRETS` de `tests/test_ci_topology.py` (ligne 41).**
   Elle doit changer dans le même commit que `qa.yml`, sinon le test que
   « les trois secrets déclarés et transmis sont exactement les mêmes »
   échoue honnêtement — ce qui est le comportement voulu si l'un des deux
   fichiers change sans l'autre, mais les deux DOIVENT changer ici.
4. **`docs/CI-LIMITS.md` répète la topologie à plusieurs endroits** (le
   diagramme ASCII, puis plusieurs paragraphes qui disent « (vps) », « sur
   cette machine », « SSH sur CETTE machine »). Un seul endroit corrigé et
   les autres laissés à « vps » referait exactement le défaut que ce
   fichier documente lui-même comme la classe d'erreur payée en boucle par
   ce dépôt.

## Doubles nécessaires

Stricts, comme le reste de la suite : aucune valeur plausible sans
interaction déclarée.

- `tests/test_health_check.py` — le nouveau cas (workflow `[self-hosted,
  dev]`, `RUNNER_EXPECTED_SINCE = None`, attendu OK) doit construire un
  fichier YAML réel sous `tmp_path`, exactement comme le fait déjà le cas
  `vps` existant : pas de mock de la fonction de scan elle-même, seulement
  du contenu de fichier.
- `tests/test_setup_runner.py` — lit le texte réel du script
  (`SRC = ...read_text()`) et affirme sur des motifs regex, jamais sur un
  comportement bash exécuté ; les deux nouveaux cas (`PRODUCTION_ENV_CHECK`
  absent vs posé à `1`) suivent le même principe.

## Bloqueur MVP contre dette

**Bloqueur (cette livraison) :** `setup-runner.sh` générique (utilisable
sur un hôte qui n'a jamais de `.env` de production), `qa.yml`/`runner.yml`
repointés avec des identifiants neufs et nommés pour ce qu'ils sont,
`health_check.py` corrigé pour ne plus produire de faux BLOCKER, les trois
surfaces jumelles ci-dessus fermées et testées.

**Dette, nommée avec son checkpoint :**
- Le nouvel hôte n'a aucune surveillance équivalente à
  `deploy/health_check.py` (qui ne tourne que sur le VPS). Fermeture visée :
  à l'ouverture de la livraison 2, décider explicitement si l'outillage de
  la machine éphémère doit aussi surveiller l'hôte persistant, ou si la
  visibilité native de GitHub sur l'état du runner suffit.
- Le service `actions.runner.openinterests.vps.service` reste installé et
  enregistré sur le VPS, orphelin (plus aucun workflow ne lui envoie de
  job). Sa désinscription et son arrêt sont explicitement l'objet de la
  livraison 3 (« bascule définitive ») — nommé ici pour qu'il ne soit pas
  oublié entre les deux.

## Tests d'effet attendus

- `test_health_check.py::...dev_label...` (neuf) : tombe si la détection de
  `runner_armed_coherently()` redevient « toute sous-chaîne `self-hosted` »
  au lieu de « spécifiquement `vps` ».
- `test_health_check.py::...vps_label...` (existant, conservé) : tombe si le
  garde spécifique au VPS est supprimé au lieu d'être précisé — preuve que
  la correction n'a pas juste effacé le contrôle pour faire disparaître le
  faux positif.
- `test_setup_runner.py::...env_check_default...` (neuf) : tombe si le
  script redevient FATAL par défaut sur un hôte sans `.env`.
- `test_setup_runner.py::...env_check_production...` (neuf) : tombe si le
  comportement fail-closed d'origine (FATAL si absent OU lisible) régresse
  quand `PRODUCTION_ENV_CHECK=1`.
- `test_ci_topology.py::test_the_three_secrets_declared_and_passed_are_exactly_the_same`
  (existant) : tombe si `qa.yml` et la constante `SECRETS` divergent — sa
  raison d'être inchangée, sur les nouveaux noms.

## Règle d'arrêt

Si l'implémentation révèle qu'un fichier supplémentaire non anticipé porte
une assertion en dur sur `vps`/`self-hosted` (au-delà des onze déjà
identifiés par grep), et que l'ajouter dépasserait le plafond de douze
fichiers, la tranche s'arrête et se redécoupe — elle ne se pousse pas au-delà
du plafond. Le budget sémantique est estimé à 6, la borne exacte : si la
mesure réelle du découpeur du gate dépasse 6 morceaux sur ce diff, c'est un
signal à publier dans la clôture, pas une raison de retirer un test pour
faire baisser le compte. L'hôte et les secrets n'ont pas besoin d'exister
pour écrire et faire passer la suite (tout est testé contre des doublures) ;
ils sont nécessaires seulement pour le premier `qa / qa` réel sur la nouvelle
machine, qui reste la confirmation pratique de cette livraison — pas une
condition pour la merger.
