---
resultat_executable: Le lecteur final de la sonde (`flat_proven`), le canary et le rapport de campagne lisent la fenêtre des fills d'`oid` inconnu définie une seule fois par le noyau, ne tiennent jamais une date illisible pour historique, et publient les fills historiques qu'ils comptent.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 45
branches_non_nominales: 0
budget_semantique: 5
base_integree: A_REMPLIR
fichiers_declares: 11
---

# Tranche — Le lecteur final et le canary suivent la même fenêtre

*Troisième des livraisons de la révision R9 de la spécification Machine V2
(« Un fill ancien ne bloque pas le coin », #541, inscription
`machine-v2-r9-freeze`), après « Le noyau date les fills ». R9 exige une
seule définition de la fenêtre pour la sonde, le canary et les runs
d'acceptation (point 7) ; après la livraison du noyau, deux copies
restaient : `flat_proven.DELTA_MS` et le compte sans fenêtre du canary.*

**Capital directement financé : aucun. Impact maximal plausible : non
borné** — le lecteur final est le seul chemin qui quitte `ARMED`, et la
lecture finale du canary décide si un run d'acceptation s'est fini plat.

## Incertitude décisionnelle réduite

**Le verdict de position nulle et la fin propre du canary jugent-ils les
fills comme le noyau ?** Avant : non. Le lecteur final avait sa propre
constante et sa propre origine (la genèse du transcript de reprise), et il
tenait pour historique un fill SANS date — un vert par défaut. Le canary
comptait tout fill d'`oid` inconnu, même de 2023. Après : les deux importent
`fill_window_start` et `historical_fill` du noyau, une date illisible bloque,
et les historiques sont comptés à part.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : un compte qui a
un passé peut finir une campagne et un canary sans que le passé passe pour
une exposition, ni l'inverse.

## Chemin nominal

1. `flat_proven.py` : `DELTA_MS` supprimé ; `_orphans` prend `start` =
   `fill_window_start(journal entier)` ; un fill d'`oid` non attribué est
   historique si `historical_fill`, sinon orphelin — date illisible
   comprise ; le verdict `FLAT_PROVEN` publie `historical_fills`.
2. `l4/canary_exit.py` : `lecture_finale` sépare `fills_oid_inconnu`
   (dans la fenêtre ou sans date) de `fills_historiques` ; la classe de C9
   ne lit que le premier, comme avant.
3. `probe_pilot.py` : chaque réconciliation verse ses `historical_fills`
   au pilote, et le rapport de campagne les publie.
4. Docstrings du canary alignées sur §2quater.2.7 *(b)* révisée.

## Chemin d'erreur

Aucune branche nouvelle : une date illisible prend le chemin existant de
l'orphelin (lecteur final) ou du fill inconnu (canary).

## Interruption

Rien de nouveau : aucun des trois n'écrit de ligne pour un fill historique.

## Reprise

La fenêtre du lecteur final part de la première ligne du journal du run,
comme celle du noyau : la reprise et la campagne jugent la même fenêtre.

## Surfaces jumelles

- **La fenêtre** : définie une fois, `execution.py` ; le lecteur final et
  le canary l'importent (test d'identité, `FP.fill_window_start is
  X.fill_window_start`).
- **Le compte des fills inconnus du canary** est lu par
  `canary_report.execution_etablie` : même champ, même sens restreint.
- **Documents actifs modifiés** : aucun ; addendum du contrat de preuve,
  plan externe et pilotage sont la livraison documentaire suivante.

## Doubles nécessaires

Existants et stricts : le transcript de reprise réécrit (chaîne
recalculée) pour le lecteur final ; `Comptes` (sous-classe
d'`ExchangeDouble`) pour le canary ; `ExchangeDouble` pour le pilote.

## Bloqueur MVP contre dette

**Bloqueur** : sans cette livraison, une campagne passerait la
réconciliation du noyau mais son verdict de position nulle, sur le même
compte, garderait une autre fenêtre ; et le canary contredirait tout run
sur un compte ayant un passé.

**Dette nommée** : addendum 1.9 du contrat de preuve (§5.6 aligné,
nouvelle épingle des fichiers gelés) et précondition du plan externe —
livraison documentaire suivante ; puis revue indépendante et GO.

## Tests d'effet attendus

| chemin | le test qui tombe si on retire le correctif |
|---|---|
| une seule définition | `tests/test_machine_flat_proven.py::test_the_final_reader_has_no_window_of_its_own` |
| historique compté, non bloquant | `tests/test_machine_flat_proven.py::test_a_foreign_fill_before_the_window_is_historical_and_counted` |
| la borne vient du journal et bloque | `tests/test_machine_flat_proven.py::test_the_window_starts_at_the_first_line_of_the_journal` |
| date illisible = orphelin | `tests/test_machine_flat_proven.py::test_a_foreign_fill_without_a_readable_date_proves_nothing` |
| le canary compte l'historique à part | `tests/test_l4_canary_exit.py::test_an_unknown_fill_before_the_window_is_counted_not_contradicting` |
| le fill inconnu dans la fenêtre contredit toujours | `tests/test_l4_canary_exit.py::test_a_final_state_that_is_not_flat_is_a_contradiction` |
| le rapport publie les historiques | `tests/test_probe_pilot.py::test_a_historical_fill_is_published_in_the_campaign_report` |

Mutations R9 (quatre de plus) : date illisible tenue pour historique par
le lecteur final, historiques non comptés, fill historique qui contredit la
fin du canary, historiques non publiés au rapport — tuées au contrôle
ciblé ; l'ancre existante « un fill inconnu ne compte pas » suit la
nouvelle ligne.

## Règle d'arrêt

L'unité s'abandonne si elle exige une seconde définition de la fenêtre, de
toucher aux ordres ouverts, aux positions ou à la dérive, ou si un fill
sans date lisible finit historique ; au second BLOCK de la même famille au
gate.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 45 | 255 sur 300 | commentaires compris |
| `branches_non_nominales` | 0 | 8 sur 8 | — |
| `budget_semantique` | 5 | 1 sur 6 | trois fichiers de tests |
| fichiers | 11 | 1 sur 12 | lecteur final, canary (deux fichiers), pilote, trois tests, catalogue de mutations, artefact, brief, marqueur — la documentation part à part |

## Garanties et preuves

### Le lecteur final lit la fenêtre du noyau et ne tient jamais une date illisible pour historique
- preuve: `tests/test_machine_flat_proven.py::test_a_foreign_fill_without_a_readable_date_proves_nothing`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/flat_proven.py`, `tests/test_machine_flat_proven.py`
- autorité: autonome

### Le canary ne compte en contradiction que les fills inconnus de la fenêtre
- preuve: `tests/test_l4_canary_exit.py::test_an_unknown_fill_before_the_window_is_counted_not_contradicting`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_exit.py`, `tests/test_l4_canary_exit.py`
- autorité: autonome

### Le rapport de campagne publie les fills historiques
- preuve: `tests/test_probe_pilot.py::test_a_historical_fill_is_published_in_the_campaign_report`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Toutes les mutations sont tuées sur les octets finaux
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --timeout-seconds 900 --out /root/MUTATION-EXECUTION.json`
- attendu: zéro survivante, `measured_on` égal aux empreintes des fichiers mutés
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
