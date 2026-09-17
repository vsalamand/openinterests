---
resultat_executable: Un run ouvert propose au plus trois fiches datées, annonce chacune et attend la décision sous une borne, et chaque fin — accord, refus, expiration, attente, marque, fiche, annonce, garde, budget, imprévu — porte UNE cause, produite à sa transition, rendue et écrite telle quelle, sans jamais rien envoyer à l'exchange.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 294
branches_non_nominales: 8
budget_semantique: 5
base_integree: 323a86d6630401dc65949c1cb95e0ac39a448f60
fichiers_declares: 6
---

# Tranche — Proposer l'entrée du canary et obtenir son accord

*Seconde unité de la livraison 3b du lot « Runner canary » (L4b), sur le
`main` qui contient « Lire le plan, la marque et la fiche » (#513). Hors
ligne : la doublure d'exchange et un approbateur de test qui écrit par le
vrai publieur.*

**Pourquoi deux unités.** Le remplacement de la PR #512, close sans
fusion, pesait 482 lignes de production, au-dessus du refus dur de 450. Il
est coupé sur une ligne qui ne sépare aucune cause de son écriture : les
lecteurs, qui PRODUISENT les causes sans rien écrire, sont livrés ; cette
unité les transporte au journal sans les recomposer.

## Incertitude décisionnelle réduite

**Entre l'ouverture et l'accord, une fin de fiche peut-elle porter une
cause fausse, recomposée au point d'écriture, absente, ou déguisée en
exception technique ?** §2quater.2.2 et §2quinquies.4 fixent le budget de
propositions et la fenêtre ; §2quater.2.7 juge un run sur ses journaux, et
un journal qui ment ne se rattrape pas après coup.

## Métrique primaire

Métrique 6 : le chemin vers le premier fill commence par une fiche
approuvée, publiée, et par une fin traçable. Métrique 7 protégée : rien
n'est envoyé ici, donc aucune exposition n'est créée.

## La table des fins — exhaustive, et tenue par les tests

| Fin ou panne | Origine UNIQUE de la cause | Résultat rendu | Événement durable | Preuve |
|---|---|---|---|---|
| Accord | la transition de consommabilité | `accord` vrai, fiche, rang | `fin_de_fiche` (accord) | `test_an_approved_fiche_gives_an_accord_and_sends_nothing` |
| Refus | le juge de consommabilité | fiche suivante | `fin_de_fiche` (refus) | `test_a_refused_fiche_leads_to_a_new_proposal` |
| Expiration de fenêtre | la transition d'expiration, à l'instant où elle a lieu | fiche suivante | `fin_de_fiche` (expiration) | `test_silence_expires_each_fiche_with_its_own_cause` |
| Attente au-delà de la borne | la borne de tours | `accord` faux | `fin_de_proposition` (attente) | `test_a_clock_that_does_not_move_ends_the_wait` |
| Marque absente, mal formée, ou panne de lecture | `lire_marque` (livré) | `accord` faux | `fin_de_proposition` (marque) | `test_without_a_readable_mark_nothing_is_proposed`, `test_a_malformed_mark_response_is_a_named_cause` |
| Prix non représentable, ou taux inutilisable | `fiche_du_canary` et `taux_stop` (livrés) | `accord` faux | `fin_de_proposition` (fiche) | `test_an_unrepresentable_price_gives_a_named_cause`, `test_an_unusable_stop_rate_is_a_named_cause` |
| Annonce impossible | la transition d'annonce | `accord` faux | `fin_de_proposition` (annonce) | `test_an_impossible_announcement_is_a_named_cause` |
| Approbateur humain sans annonce | la garde d'entrée | `accord` faux | `fin_de_proposition` (garde) | `test_a_human_approver_needs_an_announcement` |
| Budget de propositions épuisé | la boucle de propositions | `accord` faux | `fin_de_proposition` (budget) | `test_the_proposal_budget_ends_the_series`, `test_the_budget_counts_the_fiches_of_this_series` |
| Erreur imprévue | la frontière, DERNIER filet | exception propagée inchangée | `fin_de_proposition` (imprévue) | `test_an_unforeseen_error_is_named_and_propagated` |

**La règle qui tient la table** : la cause est produite UNE fois, à la
transition ; `_fin` l'écrit au journal et la rend au résultat sans la
recalculer ni la traduire. Chaque scène relit la ligne durable ET le
résultat, et exige le même texte. La frontière ne remplace aucune cause
métier : elle n'existe que pour ce qu'aucune transition n'a nommé.

## Chemin nominal

Dans `l4/canary_entry.py`, au-dessus des lecteurs livrés :

1. **Un seul écrivain** : `EcrivainCanary` hérite des écrivains livrés —
   proposer, expirer — sous un verrou ; la livraison suivante y ajoutera
   l'envoi, sur la même instance.
2. **`attendre_la_decision`** relit les registres à la cadence, **bornée**
   à une fenêtre plus deux cadences, et rend `(fin, cause)`.
3. **`_fin`** écrit la ligne durable et rend le résultat, du même texte.
4. **`proposer`** enchaîne les fiches du rang demandé au budget du plan,
   sous la frontière. Le rang de départ est un paramètre : la livraison
   suivante reprend la série après une ouverture consommée.

## Chemin d'erreur

Les huit fins non nominales de la table : refus, expiration, attente,
marque, fiche, annonce, garde, budget. La dernière ligne, l'imprévu, n'est
pas une branche du chemin : c'est le filet.

## Interruption

Chaque transition est une ligne durable des registres ou du journal
d'acceptation. Arrêté pendant l'attente, le run laisse une fiche vivante
que la reprise expire.

## Reprise

Aucune reprise n'est ajoutée ici : les fins locales et la reprise de
l'écrivain sont celles des livraisons L4a.

## Surfaces jumelles

- **Fermée** : la cause d'une fin n'a qu'une origine, et le point
  d'écriture ne la recompose pas — c'est l'objet même de la livraison.
- **Fermée** : les causes des lecteurs sont celles de `taux_stop`,
  `lire_marque` et `fiche_du_canary`, livrés ; l'orchestration les
  transporte, elle n'en fabrique aucune.
- **Fermée** : les méthodes d'écriture sont celles des écrivains livrés,
  héritées, jamais recopiées.
- **Hors de ce module, déclarée** : la construction de l'écrivain précède
  la frontière ; le refus d'une seconde instance relève de l'appelant
  (livraison « Rendre compte d'un run »).

## Doubles nécessaires

La doublure d'exchange du dépôt, étendue dans le test au seul
`accountValue` que l'ouverture lit. Un approbateur de test qui décide par
le vrai publieur. Chaque scène vérifie qu'aucun ordre n'est passé.

## Bloqueur MVP contre dette

**Bloqueur** : la table entière, chaque ligne observée ensemble dans le
résultat rendu (ou l'exception propagée) et dans la ligne durable relue.

**Dette nommée** : la consommation de l'accord, l'envoi IOC, le prix
exécuté, le stop et sa repose — livraison suivante, « Envoyer l'entrée
approuvée et poser sa protection » ; sortie, mise à plat, comptes et
rapport ensuite.

## Justification de cohésion

Une fin, sa cause et sa ligne durable ne se prouvent qu'ensemble : couper
l'attente de l'orchestration, ou le journal des transitions, séparerait
une origine de son écriture — le défaut exact qui a fait reconcevoir la
livraison précédente. Mesure : environ 145 lignes de module et 150 de
catalogue (37 mutations). Sous la cible de 300.

## Tests d'effet attendus

Les dix lignes de la table, chacune observant le résultat ET la ligne
durable ; le rang de départ ; le budget compté sur les fiches de la série ;
l'écrivain unique.

## Règle d'arrêt

Une mutation survivante, une cause recomposée au point d'écriture, ou un
ordre passé à la doublure → pas de merge.

## Garanties et preuves

### Chaque fin porte la cause de sa propre transition, rendue et écrite
- preuve: `tests/test_l4_canary_fins.py::test_an_approved_fiche_gives_an_accord_and_sends_nothing`, `tests/test_l4_canary_fins.py::test_a_refused_fiche_leads_to_a_new_proposal`, `tests/test_l4_canary_fins.py::test_silence_expires_each_fiche_with_its_own_cause`, `tests/test_l4_canary_fins.py::test_a_clock_that_does_not_move_ends_the_wait`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_fins.py`
- autorité: autonome

### Les causes des lecteurs arrivent au journal sans recomposition
- preuve: `tests/test_l4_canary_fins.py::test_without_a_readable_mark_nothing_is_proposed`, `tests/test_l4_canary_fins.py::test_a_malformed_mark_response_is_a_named_cause`, `tests/test_l4_canary_fins.py::test_an_unrepresentable_price_gives_a_named_cause`, `tests/test_l4_canary_fins.py::test_an_unusable_stop_rate_is_a_named_cause`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_fins.py`
- autorité: autonome

### L'annonce, la garde, le budget et l'imprévu ont chacun leur cause
- preuve: `tests/test_l4_canary_fins.py::test_an_impossible_announcement_is_a_named_cause`, `tests/test_l4_canary_fins.py::test_a_human_approver_needs_an_announcement`, `tests/test_l4_canary_fins.py::test_the_proposal_budget_ends_the_series`, `tests/test_l4_canary_fins.py::test_the_budget_counts_the_fiches_of_this_series`, `tests/test_l4_canary_fins.py::test_an_unforeseen_error_is_named_and_propagated`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_fins.py`
- autorité: autonome

### Le rang de départ et l'écrivain unique tiennent
- preuve: `tests/test_l4_canary_fins.py::test_the_proposals_start_where_asked`, `tests/test_l4_canary_fins.py::test_the_run_has_a_single_intentions_writer`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_fins.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée, origine, transmission et persistance séparées
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 37 mutations des fins comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
