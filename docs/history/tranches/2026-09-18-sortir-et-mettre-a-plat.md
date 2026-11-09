---
resultat_executable: Après l'entrée, le runner sort sur une lecture fraîche, exécute la mise à plat terminale en annulant réellement le stop sur position nulle, prouve l'état final par deux lectures espacées, et rapproche fills, frais et funding de la variation d'accountValue au cent près.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 398
branches_non_nominales: 6
budget_semantique: 6
base_integree: fc276b49760a3824726efb9c5879c78548353dd4
fichiers_declares: 6
---

# Tranche — Sortir et mettre à plat le canary

*Livraison 4a du lot « Runner canary » (L4b), sur le `main` qui contient
« Envoyer l'entrée approuvée et poser sa protection » (#517). Hors ligne :
la doublure d'exchange à carnet, étendue dans le test aux comptes.*

**Découpage.** « Sortir, mettre à plat, rendre compte » dépassait le refus
dur au cadrage : celle-ci, puis « Dérouler un run du canary et en rendre
compte » (constats C4–C14, orchestration, rapport publié).

## Incertitude décisionnelle réduite

**Le run peut-il se déclarer plat avec un stop encore vivant, annuler un
stop sur une position ouverte, conclure sur une seule lecture, ou laisser
un écart comptable inexpliqué ?** C7 à C10 et §2ter.2.6 le jugent.

## Métrique primaire

Métrique 7 : P&L net, frais et funding lus et rapprochés, jamais supposés.

## Chemin nominal

Un module neuf, `l4/canary_exit.py` :

1. `sortir` : `close_position` du noyau, dimensionné par une lecture
   fraîche (C7) ; l'issue est notée.
2. `mettre_a_plat` : `Safety.flatten` (L2, inchangé) ; s'il reste des
   **stops** en vol, aucun coin indéterminé, et une position relue nulle
   sur tous les coins, chaque stop est annulé par `cancelByCloid`, puis la
   mise à plat est rejouée et c'est elle qui juge (C8). L2 ne neutralise
   que les ordres capables de créer une exposition ; le canary exige
   l'annulation réelle du stop, et la fait à la seule condition qui ne
   peut pas augmenter le risque (§2quinquies.6).
3. `deux_lectures` : deux lectures espacées d'un écart fourni — la latence
   que la sonde de classe C mesure —, chacune exploitable, sans position,
   sans ordre ouvert, sans fill d'`oid` inconnu, sans intention en vol
   (C9).
4. `comptabilite` : fills bruts des `oid` du journal (prix, taille,
   `fee`, `closedPnl`), funding du seul instrument, `accountValue` après ;
   P&L net = Σ `closedPnl` − Σ `fee` + funding reçu ; écart à la variation
   de solde au cent près (C10).

## Chemin d'erreur

1. **Sortie refusée** → notée avec sa raison, la mise à plat terminale
   suit.
2. **Coin indéterminé ou position illisible** → aucun stop annulé, la mise
   à plat reste non plate.
3. **Position encore ouverte** (sortie rejetée) → aucun stop annulé.
4. **Lecture finale inexploitable** (dont un historique à son plafond) ou
   **trop proche** → C9 inconnu.
5. **État final non plat** (position, ordre ouvert, fill inconnu, intention
   en vol) → C9 contredit.
6. **Comptes illisibles** → C10 inconnu ; **écart au-delà d'un cent** →
   C10 contredit.

**Aucun échec silencieux.** Chaque stop gardé, chaque annulation refusée,
chaque lecture finale inexploitable et chaque lecture de compte en panne
ou mal formée porte sa cause, dans le rendu et au journal d'acceptation
(`echecs`, `cause`, la preuve du constat).

## Interruption

Chaque étape est une ligne du journal d'exécution ou d'acceptation ; la
mise à plat de L2 est rejouable et armée d'abord.

## Reprise

`Safety.recover` (L2) au redémarrage ; puis la mise à plat terminale se
rejoue.

## Surfaces jumelles

- **Fermée** : le protocole est `Safety.flatten`, appelé deux fois, jamais
  réécrit ; le prédicat de stop est `is_a_stop` du noyau.
- **Fermée** : la tolérance d'un cent et la lecture d'`accountValue` sont
  celles de « Préparer et ouvrir un run », importées.
- **Fermée** : la cause d'un constat n'est écrite qu'une fois — le
  journal reçoit le texte du constat, pas une reformulation.
- **Tenue deux fois, déclarée** : la lecture brute des fills — ici avec
  `fee` et `closedPnl`, dans la 3b avec le seul prix.

## Doubles nécessaires

La doublure du dépôt, étendue dans le test : frais et P&L réalisé par
fill, funding par coin, `accountValue` cohérent, sortie rejetée sur
demande, réponses illisibles sur demande.

## Bloqueur MVP contre dette

**Bloqueur** : aucun « plat » avec un stop vivant ; aucun stop annulé sur
une position ouverte ; C9 à deux lectures ; C10 rapproché.

**Dette nommée** : l'écart entre les deux lectures est un paramètre ; sa
valeur viendra de la mesure de latence de classe C (protocole testnet de
la livraison 5).

## Justification de cohésion

La sortie, la mise à plat, la preuve de l'état final et les comptes forment
la fin d'un aller-retour : les couper laisserait un run qui sort sans se
déclarer plat, ou se déclare plat sans compter. Mesure : environ 170 lignes
de module et 160 de catalogue (30 mutations).

**La règle des causes, appliquée avant le premier push** : les blocages
successifs de la livraison 3b ont établi qu'une cause doit être vraie,
nommée, durable — et écrite UNE fois. Ici : chaque stop gardé, chaque
annulation refusée, chaque lecture ou compte illisible porte sa cause ;
une sortie d'issue inconnue n'est jamais dite refusée ; et **la cause
écrite au journal est celle du constat rendu**, jamais une seconde
formulation. 19 mutations de plus (49).
Mesure : 398 lignes de production pour 330 au cadrage initial — l'écart
vient de ces causes et de leurs mutations ; sous le refus dur de 450. Le
budget sémantique passe de 4 à 6 morceaux QA, mesuré par le découpeur sur
ce diff exact : le plafond est atteint, pas dépassé, et le périmètre n'a
pas changé.

## Tests d'effet attendus

Sortie et mise à plat nominales, stop réellement annulé après la sortie ;
mise à plat avec position ; position illisible ; inventaire vide ; sortie
refusée ; ordre reduce-only non stop laissé tel quel ; coin indéterminé ;
position restante ; deux lectures plates, trop proches, illisibles,
historique plafonné ; chaque cause d'état non plat ; comptes rapprochés,
funding du seul instrument, écart au cent, comptes illisibles, fills
étrangers ignorés.

## Règle d'arrêt

Une mutation survivante, ou une annulation de stop possible sur une
position ouverte → pas de merge.

## Garanties et preuves

### La mise à plat terminale annule réellement le stop, et seulement sur position nulle
- preuve: `tests/test_l4_canary_exit.py::test_the_nominal_exit_flattens_and_really_cancels_the_stop`, `tests/test_l4_canary_exit.py::test_flattening_with_a_position_exits_before_cancelling`, `tests/test_l4_canary_exit.py::test_an_unreadable_position_never_cancels_a_stop`, `tests/test_l4_canary_exit.py::test_no_stop_is_cancelled_on_an_undetermined_coin`, `tests/test_l4_canary_exit.py::test_no_stop_is_cancelled_while_a_position_remains`, `tests/test_l4_canary_exit.py::test_only_stops_are_cancelled_beyond_the_frozen_protocol`, `tests/test_l4_canary_exit.py::test_an_empty_inventory_is_still_flattened`, `tests/test_l4_canary_exit.py::test_a_refused_exit_is_named`, `tests/test_l4_canary_exit.py::test_a_refused_stop_cancellation_is_named`, `tests/test_l4_canary_exit.py::test_an_exit_of_unknown_outcome_is_not_a_refusal`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_exit.py`, `tests/test_l4_canary_exit.py`
- autorité: autonome

### L'état final se prouve par deux lectures
- preuve: `tests/test_l4_canary_exit.py::test_two_flat_readings_establish_the_final_state`, `tests/test_l4_canary_exit.py::test_readings_too_close_are_unknown`, `tests/test_l4_canary_exit.py::test_an_unreadable_final_reading_is_unknown`, `tests/test_l4_canary_exit.py::test_a_final_state_that_is_not_flat_is_a_contradiction`, `tests/test_l4_canary_exit.py::test_an_order_still_in_flight_contradicts_the_final_state`, `tests/test_l4_canary_exit.py::test_a_capped_fill_history_is_not_a_final_reading`, `tests/test_l4_canary_exit.py::test_an_intention_in_flight_alone_contradicts_the_final_state`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_exit.py`, `tests/test_l4_canary_exit.py`
- autorité: autonome

### Les comptes se rapprochent au cent
- preuve: `tests/test_l4_canary_exit.py::test_the_accounts_reconcile_to_the_account_value`, `tests/test_l4_canary_exit.py::test_two_flat_readings_establish_the_final_state`, `tests/test_l4_canary_exit.py::test_funding_of_this_coin_counts_and_others_do_not`, `tests/test_l4_canary_exit.py::test_an_unexplained_gap_is_a_contradiction`, `tests/test_l4_canary_exit.py::test_unreadable_accounts_are_unknown`, `tests/test_l4_canary_exit.py::test_only_the_fills_of_this_run_are_counted`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_exit.py`, `tests/test_l4_canary_exit.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 49 mutations de la sortie comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
