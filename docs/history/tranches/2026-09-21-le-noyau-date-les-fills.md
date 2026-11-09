---
resultat_executable: Le transport porte l'horodatage d'exchange de chaque fill, et le noyau ne rend un coin indéterminé pour un fill d'`oid` inconnu que s'il est daté dans la fenêtre du run, publiant les fills antérieurs comme historiques ; le rejeu de la campagne `testnet-l3-20260921` passe sa première réconciliation.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 70
branches_non_nominales: 1
budget_semantique: 6
base_integree: aa44e953390a3bcbcd1c704907792d6b54b99e27
fichiers_declares: 11
---

# Tranche — Le noyau date les fills

*Deuxième des trois livraisons de la révision R9 de la spécification
Machine V2 (« Un fill ancien ne bloque pas le coin », #541, inscription
`machine-v2-r9-freeze`), décidée par Vincent le 2026-09-21. Elle porte le
code du noyau d'exécution et du transport, gelés par empreinte et
réépinglés sous cette révision. La suivante, « Le lecteur final et le
canary suivent la même fenêtre », aligne `flat_proven`, le canary et le
rapport de campagne ; une livraison documentaire aligne ensuite le contrat
de preuve et le plan externe.*

**Capital directement financé : aucun. Impact maximal plausible : non
borné** — le noyau est la couche qui décide si une exposition est
mesurable ; une fenêtre fausse ferait croire plat un coin qu'un fill récent
expose. La proportionnalité ne réduit donc aucune preuve ici.

## Incertitude décisionnelle réduite

**Le noyau peut-il distinguer un fill ancien d'un fill du run ?** Avant : non —
le transport jetait le champ `time` des fills (`hl_transport._fills` ne
gardait que `oid`, `coin`, `qty`), et §2ter.3.3 bloquait tout fill d'`oid`
inconnu. Après : le transport porte `time` et refuse une ligne sans date
lisible ; le noyau classe historique le seul fill d'`oid` inconnu daté
strictement avant `T0 − Δ`, `T0` étant la première ligne du journal du
run ; tout le reste bloque comme avant.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la sonde et le
canary peuvent tourner sur un compte qui a un passé, sans relâcher la
détection d'une exposition présente.

## Chemin nominal

1. `hl_transport._fills` : chaque ligne normalisée porte `time`, lu par
   `_instant` (entier positif, sinon ligne illisible).
2. `execution.py` : `FILL_WINDOW_DELTA_MS` (Δ = 24 h, la seule définition),
   `read_instant`, `fill_window_start(lines)` (`T0 − Δ` depuis la première
   ligne du journal, `None` si une ligne n'a pas d'instant lisible),
   `historical_fill(when, start)` ; dans `Executor.reconcile`, étape 4, un
   fill d'`oid` inconnu et historique est publié dans `historical_fills`
   et n'entre pas dans `murky`. Ordres ouverts, dérive, `_row_key`, plafond :
   inchangés.
3. `tests/test_probe.py` : `FROZEN` réépinglé sur les nouvelles empreintes
   de `execution.py` et `hl_transport.py`.
4. Mutations R9 au catalogue, rejeu porté par la campagne, artefact
   régénéré sur les octets finaux.

## Chemin d'erreur

Une seule branche non nominale : un fill sans date lisible. Au transport,
la ligne est illisible, donc la lecture entière est inutilisable (UNKNOWN,
comme un `oid` illisible) ; au noyau, une date illisible n'est jamais
historique, donc le coin est indéterminé. Même action corrective pour
l'opérateur : la lecture ne conclut pas.

## Interruption

Rien de nouveau : la réconciliation écrit après avoir tout validé, et un
fill historique n'écrit aucune ligne de journal.

## Reprise

`T0` est la première ligne du journal du run : une reprise par un autre
processus relit la même fenêtre, et une tentative rompue du même run reste
dedans (R9, point 6).

## Surfaces jumelles

- **La fenêtre** : `FILL_WINDOW_DELTA_MS` dans `execution.py` ; le lecteur
  final garde encore `flat_proven.DELTA_MS` jusqu'à la livraison suivante,
  qui l'importe d'ici. Dette nommée, fermée par cette livraison suivante.
- **Le canary** compte encore tout fill d'`oid` inconnu dans sa lecture
  finale (`canary_exit.lecture_finale`) : même livraison suivante.
- **Documents actifs modifiés** : aucun ; la spécification est déjà
  révisée (#541).

## Doubles nécessaires

Stricts, existants : `FakeExchange` du noyau (fills normalisés, avec ou
sans `time`), `fake_http` du transport, `ExchangeDouble` (fills bruts
horodatés), et un transport minimal du rejeu qui ne sait que rendre la
lecture de la ligne 15.

## Bloqueur MVP contre dette

**Bloqueur** : sans date au transport et sans fenêtre au noyau, aucune
campagne ne dépasse sa première réconciliation sur le compte d'essai.

**Dette nommée** : le lecteur final (`flat_proven`), le canary, l'addendum
du contrat de preuve et la précondition du plan externe — livraison
suivante ; puis revue indépendante du SHA final et GO de Vincent avant
toute campagne.

## Tests d'effet attendus

| chemin | le test qui tombe si on retire le correctif |
|---|---|
| le transport porte `time` | `tests/test_hl_transport.py::test_each_fill_carries_its_exchange_timestamp` |
| une date illisible rend la lecture inutilisable | `tests/test_hl_transport.py::test_a_fill_without_a_readable_timestamp_makes_the_reading_undetermined` |
| un fill antérieur est historique, publié, non bloquant | `tests/test_order_identity.py::test_an_unknown_fill_dated_before_the_window_is_historical_not_blocking` |
| la borne `T0 − Δ` bloque | `tests/test_order_identity.py::test_an_unknown_fill_dated_inside_the_window_makes_the_coin_undetermined` |
| une date illisible n'est jamais historique | `tests/test_order_identity.py::test_an_unknown_fill_without_a_readable_date_is_never_historical` |
| les ordres ouverts restent stricts | `tests/test_order_identity.py::test_an_unknown_open_order_stays_undetermined_whatever_its_age` |
| la dérive attrape la position portée par l'ancien | `tests/test_order_identity.py::test_a_position_carried_only_by_historical_fills_is_caught_by_the_drift` |
| la fenêtre part de la première ligne du journal | `tests/test_order_identity.py::test_the_window_starts_at_the_first_line_of_the_journal_of_the_run` |
| le rejeu passe la réconciliation | `tests/test_replay_testnet_l3_20260921.py::test_the_replayed_campaign_goes_past_the_first_reconciliation` |

Mutations R9 (huit) : fenêtre retirée, borne exclue, date illisible tenue
pour historique, ordre ouvert fenêtré, fenêtre depuis la dernière ligne,
ligne sans instant tolérée, historique non publié, transport sans date —
toutes tuées au contrôle ciblé avant la campagne.

## Règle d'arrêt

L'unité s'abandonne si elle exige de toucher le traitement des ordres
ouverts, `_drift`, `_row_key` ou le plafond ; si un fill sans date lisible
finit historique ; si le rejeu du transcript publié ne passe pas la
réconciliation ; au second BLOCK de la même famille au gate.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 70 estimées, **120 mesurées** | 180 sur 300 | écart : les docstrings des quatre fonctions nouvelles (`read_instant`, `fill_window_start`, `historical_fill`, `_instant`) et les commentaires de l'étape 4 pèsent plus que prévu ; aucun code n'a été ajouté hors du périmètre annoncé |
| `branches_non_nominales` | 1 | 7 sur 8 | — |
| `budget_semantique` | 6 | 0 sur 6 | tests et fixture pèsent ; l'artefact de mutations est retiré du corps |
| fichiers | 11 | 1 sur 12 | noyau, transport, trois tests, fixture, épingle, catalogue de mutations, artefact, brief, marqueur |

## Garanties et preuves

### Un fill d'`oid` inconnu antérieur à la fenêtre est historique et ne bloque pas
- preuve: `tests/test_order_identity.py::test_an_unknown_fill_dated_before_the_window_is_historical_not_blocking`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/execution.py`, `tests/test_order_identity.py`
- autorité: autonome

### Un fill daté dans la fenêtre ou sans date lisible bloque, les ordres ouverts restent stricts
- preuve: `tests/test_order_identity.py::test_an_unknown_fill_without_a_readable_date_is_never_historical`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/execution.py`, `tests/test_order_identity.py`
- autorité: autonome

### Le transport porte la date d'exchange et refuse une ligne sans date
- preuve: `tests/test_hl_transport.py::test_a_fill_without_a_readable_timestamp_makes_the_reading_undetermined`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/hl_transport.py`, `tests/test_hl_transport.py`
- autorité: autonome

### Le rejeu de la campagne du 2026-09-21 passe la première réconciliation
- preuve: `tests/test_replay_testnet_l3_20260921.py::test_the_replayed_campaign_goes_past_the_first_reconciliation`
- exécution: suite CI
- fichiers: `tests/test_replay_testnet_l3_20260921.py`, `tests/fixtures/testnet-l3-20260921-historical-fills.json`
- autorité: autonome

### Les fichiers gelés sont réépinglés sous R9
- preuve: `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
- exécution: suite CI
- fichiers: `tests/test_probe.py`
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
