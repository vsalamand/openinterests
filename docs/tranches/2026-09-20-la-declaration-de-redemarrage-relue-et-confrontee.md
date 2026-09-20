---
resultat_executable: Le verdict publié par `recover` ne dit `restart` établi que si la déclaration de redémarrage est lisible et concorde, champ par champ, avec la genèse de la tentative rompue, la sonde courante, le répertoire et les faits durables du transcript ; toute déclaration absente, illisible, incomplète ou divergente laisse la mesure de redémarrage non établie, sans jamais interrompre la neutralisation ni la preuve de position nulle.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.8-ADDENDUM.md
lignes_production_estimees: 120
branches_non_nominales: 2
budget_semantique: 5
base_integree: 7aad02fed0c4f57d5e6a24efb55f5ee84110b3e7
fichiers_declares: 9
---

# Tranche — La déclaration de redémarrage est relue et confrontée

*Troisième livraison correctrice, après le verdict de revue indépendante
sur `7aad02fed0c4f57d5e6a24efb55f5ee84110b3e7` (BLOCK avant testnet, un
constat unique et borné : `verdict.json["restart"]` valait `is_file()` de
la déclaration, dont aucun champ n'était relu). Constat adjugé **VALID** :
l'addendum 1.8 §3 dit que la déclaration établit le commit, le run, la
tentative, le `cloid`, l'`oid`, la position et la date, et §3.4 que le
verdict publie la mesure ; un fichier vide, altéré ou copié dans une
tentative ordinaire suffisait à publier `restart: true`. Paquet estimé :
120 lignes de production, dont une trentaine de catalogue. Neuf fichiers,
marge de trois. **Mesure du diff scellé : 195 lignes de production** contre
120 estimées — l'écart est le catalogue (onze mutations aux ancres longues,
une par concordance, soit près de 70 lignes) et les deux gardes de
concordance que le contrôle ciblé a fait isoler ; les deux chiffres
restent. Trois morceaux QA mesurés pour cinq déclarés.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une mesure de classe C publiée « établie » sur une
déclaration qui ne décrit pas la tentative jugée, c'est-à-dire une porte
pré-live verte sur un fait que personne n'a mesuré.

## Incertitude décisionnelle réduite

**Le `restart: true` de `verdict.json` atteste-t-il que la tentative
reprise est bien celle qu'un redémarrage provoqué a laissée ?**
Aujourd'hui non : le champ ne dépend que de la présence du fichier. Cette
unité relit la déclaration et la confronte à ce que la chaîne durable
établit ; ce qui ne concorde pas ne qualifie pas.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la mesure du
redémarrage avec position ouverte n'est publiée que sur des faits relus,
jamais sur un fichier dont on ne sait rien.

## Chemin nominal

1. `probe_pilot.py` : `read_restart_declaration(directory, *, probe,
   genesis, lines)` — un lecteur pur, à côté de l'écrivain, une seule
   forme du fichier. Il rend `absent`, `établi` ou `non établi` avec le
   motif. Établi si, et seulement si : le fichier est un JSON lisible, un
   dictionnaire, `provoked` vrai, tous les champs présents ; `commit`,
   `run`, `network`, `account` égaux à la genèse ET à la sonde ;
   `attempt` égal au nom du répertoire et à la genèse ; `coin` celui du
   plan, `exit_code` celui du verbe ; le `cloid` déclaré par une ligne
   `plan` du transcript rompu et engagé par un `call place` ; l'`oid`
   égal à celui de l'`answer` acceptée de ce `call place` ; une `answer
   orderStatus` de classe *Exécuté* portant cet `oid` ; la position
   déclarée non nulle et égale à la dernière lecture d'état du coin avant
   la mort ; la séquence terminale celle de la provocation — la dernière
   ligne est un `call clearinghouseState` sans réponse ; la date lisible
   et postérieure à la genèse.
2. `probe_run._recover` : la neutralisation, les lectures de clôture et le
   verdict §6.4 sont inchangés et viennent d'abord ; la déclaration est
   relue ensuite, depuis le transcript rompu et la genèse déjà lus ;
   `verdict.json` publie `restart` (vrai seulement si établi),
   `restart_declaration` (`absente` / `établie` / `non établie`) et
   `restart_why`. Le code de sortie reste celui de la position nulle
   prouvée.
3. Addendum 1.8 §3, point 6 daté : la publication ne qualifie le
   redémarrage que sur concordance ; plan externe §4.1 (chemin 8) le dit.
4. `scripts/mutate_execution.py` : onze mutations `L3-R7`, une par
   concordance ; artefact régénéré sur la machine de développement.

## Chemin d'erreur

Deux branches, deux actions d'opérateur :

1. **déclaration non établie** — absente, illisible, incomplète ou
   divergente : `restart: false` avec le motif ; la position nulle reste
   prouvée ou non par §6.4 comme avant ; l'opérateur regarde la
   tentative, la mesure de redémarrage n'existe pas ;
2. **reprise non probante** — inchangée : `BLOCK_TERMINAL`, Vincent
   décide ; la déclaration est relue quand même, et publiée telle quelle.

## Interruption

Inchangée : le lecteur est pur et vient après la reprise ; une panne
pendant l'écriture de `verdict.json` laisse le transcript de récupération
et la chaîne intacts, et le lecteur de §6.4 se rejoue des fichiers.

## Reprise

Inchangée : `recover` ne conditionne rien à la déclaration — neutraliser,
réconcilier, sortir, lire la clôture, juger, puis seulement relire la
déclaration.

## Surfaces jumelles

- **La forme du fichier** vit deux fois par nature — l'écrivain
  `_provoke_restart` et le lecteur — et les deux sont dans le même module,
  à côté de la constante ; un test les tient égaux par effet (la
  déclaration réelle d'un redémarrage provoqué est établie).
- **Aucun document actif modifié** : l'addendum 1.8 et le plan externe ne
  sont pas dans la liste des documents actifs ; ils sont nommés ici.
- **Non touché** : les quatre fichiers gelés, `docs/MACHINE-V2.md`,
  `recovery.py`, `flat_proven.py`, `transcript.py`, `probe_port.py`,
  `probe.py`, la doublure, le plan et ses empreintes.

## Doubles nécessaires

`tests/exchange_double.py`, inchangée, stricte ; `crash_harness.py` et la
mort injectée de la livraison précédente ; les scènes altèrent le fichier
de déclaration d'une tentative réellement provoquée, ou en posent un dans
une tentative rompue ordinaire.

## Bloqueur MVP contre dette

**Bloqueur** : sans cette unité, la mesure de classe C « redémarrage avec
position ouverte » se publie sur un fichier dont rien n'est relu.

**Dette nommée** : aucune. La séparation de `Δ = 24 h` entre les deux
runs reste une précondition du plan externe.

## Tests d'effet attendus

Chaque concordance retirée fait publier `restart: true` sur une
déclaration qui ne la satisfait pas, et son cas paramétré tombe : faux
fichier sur une reprise ordinaire, JSON illisible, `provoked` faux, champ
absent, mauvais commit, run, réseau, compte, tentative, `cloid`, `oid`,
position nulle ou divergente, séquence terminale incompatible, date
illisible ou antérieure à la genèse ; et la déclaration réelle reste
établie. Cinq concordances ne s'isolent que sur une chaîne fabriquée
(rechaînée) : statut relu non exécuté, séquence terminale, position nulle
des deux côtés, `cloid` engagé sans ligne `plan`, `oid` de l'accusé
réécrit. Les onze mutations `L3-R7`, chacune tuée au contrôle ciblé avant
la campagne.

## Règle d'arrêt

L'unité s'abandonne si la confrontation exigeait de conditionner la
neutralisation ou la preuve de position nulle à la déclaration, un octet
des quatre fichiers gelés ou de `docs/MACHINE-V2.md`, une modification de
`recovery.py` ou de `flat_proven.py`, si la mesure du diff scellé
dépassait 450 lignes, ou au second `BLOCK` de la même famille en CI.

## Garanties et preuves

### `restart` n'est vrai que sur une déclaration lisible et concordante, et la reprise ne dépend jamais d'elle
- preuve: `tests/test_probe_run.py::test_a_real_provoked_restart_is_established_and_published`, `tests/test_probe_run.py::test_a_tampered_declaration_never_publishes_restart_true`, `tests/test_probe_run.py::test_a_declaration_dropped_into_an_ordinary_broken_attempt_is_not_established`, `tests/test_probe_run.py::test_a_declaration_whose_order_reads_unexecuted_is_not_established`, `tests/test_probe_run.py::test_a_declaration_over_an_incompatible_terminal_sequence_is_not_established`, `tests/test_probe_run.py::test_a_declaration_of_a_null_position_read_null_is_not_established`, `tests/test_probe_run.py::test_a_declaration_whose_cloid_has_no_plan_line_is_not_established`, `tests/test_probe_run.py::test_a_declaration_whose_oid_is_not_the_acknowledged_one_is_not_established`, `tests/test_probe_run.py::test_recover_publishes_its_verdict_on_disk`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `src/openinterests/research/machine/probe_run.py`, `tests/test_probe_run.py`
- autorité: autonome

### Aucune mutation du catalogue ne survit, sur les octets exacts du commit final
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --timeout-seconds 900 --out /root/MUTATION-EXECUTION.json`
- attendu: `survivors` = 0, `measured_on` = les empreintes des modules du commit soumis (tenu par `tests/test_execution_core.py::test_the_mutation_artefact_was_measured_on_this_exact_code`)
- exécution: machine de développement
- fichiers: `docs/machine/MUTATION-EXECUTION.json`, `scripts/mutate_execution.py`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
