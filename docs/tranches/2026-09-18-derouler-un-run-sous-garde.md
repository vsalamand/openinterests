---
resultat_executable: Un run se déroule sous garde du désarmement constaté au rapport publié — chaque étape terminale rend sa valeur et son incident nommé, tout incident rend son critère inconnu avec sa cause sans écraser la première, le rapport dégradé est publié, et la fermeture du run couvre toute la séquence, publication comprise.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 404
branches_non_nominales: 7
budget_semantique: 5
base_integree: 4fea9ab5f7a7043d83bdf5ee3afe27f382dc0579
fichiers_declares: 7
---

# Tranche — Dérouler un run sous garde et publier son rapport

*Seconde des deux unités de la livraison 4b du lot « Runner canary »
(L4b). **Dépend de « Lire les constats du journal d'exécution »** : elle se
pose sur le `main` qui la contient, et lit par elle C4, C5, C11 et C12.
Hors ligne : des runs entiers sur la doublure à carnet et comptes.*

**Pourquoi cette unité existe telle quelle.** La version précédente a été
bloquée deux fois sur la même famille : une exception dans la séquence
terminale laissait le run sans rapport et sans fermeture. Le premier
correctif n'avait couvert que l'écrivain et l'entrée — il déplaçait le trou
au lieu de le fermer. La reconception ferme la famille entière, et Vincent
a approuvé la coupe en deux unités parce que le paquet complet mesurait
516 lignes, au-dessus du refus dur.

## Incertitude décisionnelle réduite

**Une panne dans la fin d'un run peut-elle faire disparaître son rapport,
sa cause, ou sa fermeture ?** §2quater.2.7 exige un rapport pour chaque
run, NON OUVERT compris ; §2ter.2.6 exige la mise à plat terminale.

## Métrique primaire

Métriques 6 et 7 : premier fill daté ou absent, capital déposé du GO,
frais, funding, P&L net, perte maximale, durée d'exposition ; coûts de
transfert `null` tant qu'ils ne sont pas constatés.

## La table de la séquence terminale

| Étape ou panne | Valeur / incident | Constat | Rapport | Fermeture | Preuve |
|---|---|---|---|---|---|
| Solde de référence lisible | la lecture / aucun | C10 des comptes | publié | oui | `test_an_approved_round_trip_passes` |
| Solde de référence illisible | `None` / aucun — lecture totale, hors garde | C10 inconnu, nommé par les comptes (« solde de référence illisible ») | publié, dégradé | oui | `test_an_unreadable_reference_balance_is_named_by_the_accounts` |
| Entrée nominale | l'entrée / aucun | C6, C7 des fins | publié | oui | `test_an_approved_round_trip_passes` |
| Écrivain inconstructible | `{}` / nommé | C9 inconnu, sa cause | publié, dégradé | oui | `test_a_writer_that_cannot_be_built_is_still_flattened_and_reported` |
| Entrée qui lève | `{}` / nommé | C9 inconnu, sa cause | publié, dégradé | oui | `test_an_entry_that_raises_is_still_flattened_and_reported` |
| Sortie qui lève | `None` / nommé | C7 inconnu, sa cause | publié, dégradé | oui | `test_a_failing_terminal_step_still_publishes_a_degraded_report` |
| Mise à plat qui lève | repli non plat / nommé | C8 inconnu, sa cause | publié, dégradé | oui | idem |
| Lectures finales qui lèvent | repli vide / nommé | C9 inconnu, sa cause | publié, dégradé | oui | idem |
| Comptes qui lèvent | repli inconnu / nommé | C10 inconnu, sa cause | publié, dégradé | oui | idem |
| Deux étapes qui lèvent, deux critères | deux replis / deux causes | chacune sur SON critère | publié, dégradé | oui | `test_the_first_cause_is_never_overwritten_by_a_later_failure` |
| Deux étapes qui lèvent, le MÊME critère (entrée et lectures finales → C9) | deux replis / deux causes, dans l'ordre | la PREMIÈRE cause tient | publié, dégradé | oui | `test_the_first_cause_holds_when_two_steps_target_the_same_criterion` |
| Jugement, lecture des journaux ou publication qui lève | rien / nommé | — | AUCUN, et c'est dit | oui, puis l'exception remonte | `test_the_run_is_closed_even_when_the_report_itself_raises` |
| Ouverture qui lève (panne, pas refus) | `{"ouvert": False}` / nommé | C1 inconnu, sa cause | publié, dégradé | oui | `test_a_transport_failure_at_opening_still_publishes` |
| GO refusé | refus propagé | — | aucun | — | `test_a_divergent_go_publishes_nothing` |

**L'ouverture est gardée, sauf sur un refus** : un GO refusé ne publie
rien, la spec gelée le dit, et son refus remonte tel quel — un rapport
écrit là prétendrait qu'un run a eu lieu ; une PANNE à l'ouverture, elle,
est un incident comme les autres : C1 inconnu avec sa cause, rapport
dégradé publié, run fermé (round correctif du dernier BLOCK : une panne de
transport à l'ouverture sortait du filet et fermait le run sans rapport).

**La référence des comptes est hors du filet parce qu'elle est totale** :
`valeur_du_compte` ne lève jamais, il rend `None` ; l'absence est nommée
par les comptes, sur C10, comme pour tout lecteur du lot. Une garde là
décrirait un mécanisme qui n'existe pas.

**Limite résiduelle, nommée** : un incident se note dans le journal
d'acceptation. Une panne de CE journal (verrou perdu, écriture refusée) ne
peut pas y être notée : elle sort de `etape` sans incident et sans rapport,
et seule la fermeture du run la couvre. C'est la seule panne que le filet
ne peut pas écrire — parce qu'il écrit dedans.

## Chemin nominal

Dans `l4/canary_account.py`, au-dessus des lecteurs livrés :

1. `etape(run, nom, faire, defaut)` : **une transition gardée**. Elle rend
   `(valeur, incident)` ; l'incident porte l'étape et la cause, et la
   valeur de repli laisse de quoi juger — jamais de quoi croire que tout
   s'est bien passé.
2. `derouler` : solde de référence (lecture totale, hors garde), ouverture
   (gardée, le refus d'un GO propagé), entrée (écrivain compris), sortie si protégée, puis
   **toujours** mise à plat, deux lectures, comptes, rapport — chaque
   étape terminale sous garde, le tout dans un `finally` qui ferme le run.
3. `rendre_compte` : C1–C3 de l'ouverture, C6 et C7 des fins de l'entrée,
   C8 de la mise à plat, C9 des lectures, C10 des comptes, C14 posé avant
   la publication qui le suit immédiatement — aucune ligne n'atteste la
   publication, le fichier seul l'atteste, et s'il n'existe pas le run n'a
   pas de rapport ; puis chaque incident rend SON critère inconnu avec SA
   cause, la première tenant quand deux étapes visent le même critère.

## Chemin d'erreur

1. **GO refusé** → refus propagé, aucun rapport.
2. **Porte non verte ou dépôt divergent** → aucun ordre, rapport NON
   TERMINÉ ou FAIL.
3. **Entrée non protégée** → C6 contredit, FAIL, mise à plat.
4. **Sortie refusée** → C7 non établi, C8 inconnu si la position reste.
5. **Issue indéterminée** → C9 inconnu, NON TERMINÉ.
6. **Une étape terminale qui lève** → incident nommé, critère inconnu,
   rapport dégradé publié, run fermé.
7. **Jugement, lecture des journaux ou publication impossible** → incident
   noté, exception propagée inchangée, run fermé quand même.

## Interruption

Le rapport n'est écrit qu'à la fin, durablement ; un run interrompu avant
reste armé et se reprend par `Safety.recover` puis un nouveau déroulé de
fin.

## Reprise

Hors de cette livraison : la reprise d'un run interrompu en cours est
nommée comme dette (répétition hors ligne, protocole).

## Surfaces jumelles

- **Fermée** : le jugement, le rapport et la publication sont ceux de
  « Juger un run » ; la mise à plat, les lectures et les comptes ceux de
  « Sortir et mettre à plat » ; les constats du journal ceux de l'unité
  précédente.
- **Fermée** : les causes des fins de l'entrée sont LUES, jamais
  reformulées ; l'issue d'un envoi est un champ du journal.
- **Tenue deux fois, déclarée** : deux façons d'attraper une panne —
  `etape`, qui rattrape pour continuer, et la re-levée de la publication,
  qui note pour remonter. La seconde existe parce qu'elle ne doit PAS
  continuer : un run sans rapport ne se termine pas en silence. Leur cause
  a une seule forme, `_cause`, partagée.

## Doubles nécessaires

La doublure à carnet et comptes ; des approbateurs de test qui modifient la
doublure au moment de la proposition ; des étapes remplacées par une
fonction qui lève, pour exercer chaque ligne de la table.

## Bloqueur MVP contre dette

**Bloqueur** : la table entière — aucune panne n'emporte le rapport, la
cause ou la fermeture.

**Dette nommée** : la reprise d'un run interrompu ; la commande opérateur
et la répétition complète hors ligne — dernière livraison du lot.

## Justification de cohésion

La séquence terminale est un seul contrat : ce qui garde une étape doit
juger sa panne et publier le rapport, sinon la garde ne prouve rien. La
couper séparerait une panne de son verdict. Mesure : environ 211 lignes de
module, 3 de raccordement d'entrée et 175 de catalogue (54 mutations du
fichier, dont 42 propres au déroulé) — 404 au total ; au-dessus de la
cible de 300, sous le refus dur de 450.

## Tests d'effet attendus

PASS nominal ; NON OUVERT par refus et par rejets ; porte non verte ;
entrée non protégée ; dépôt divergent ; issue indéterminée ; sortie refusée
et sortie coupée ; écart comptable ; run de suite ; GO divergent sans
rapport ; écrivain inconstructible ; ouverture qui lève ; entrée qui
lève ; chacune des quatre étapes terminales qui lève ; deux pannes sur deux critères ; deux pannes
sur le MÊME critère dont la première tient ; référence des comptes
illisible nommée par les comptes ; un jugement ou une publication qui
lève.

## Règle d'arrêt

Une mutation survivante, une panne qui emporte le rapport ou la fermeture,
ou un verdict qu'aucune ligne ne porte → pas de merge.

## Garanties et preuves

### Chaque étape terminale est gardée, et sa panne devient un constat inconnu
- preuve: `tests/test_l4_canary_account.py::test_a_failing_terminal_step_still_publishes_a_degraded_report`, `tests/test_l4_canary_account.py::test_the_first_cause_is_never_overwritten_by_a_later_failure`, `tests/test_l4_canary_account.py::test_the_first_cause_holds_when_two_steps_target_the_same_criterion`, `tests/test_l4_canary_account.py::test_a_writer_that_cannot_be_built_is_still_flattened_and_reported`, `tests/test_l4_canary_account.py::test_an_entry_that_raises_is_still_flattened_and_reported`, `tests/test_l4_canary_account.py::test_a_transport_failure_at_opening_still_publishes`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### La fermeture couvre la séquence, publication comprise
- preuve: `tests/test_l4_canary_account.py::test_the_run_is_closed_even_when_the_report_itself_raises`, `tests/test_l4_canary_account.py::test_a_divergent_go_publishes_nothing`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Chaque run ouvert se termine par un rapport au bon verdict
- preuve: `tests/test_l4_canary_account.py::test_an_approved_round_trip_passes`, `tests/test_l4_canary_account.py::test_every_refusal_ends_not_opened`, `tests/test_l4_canary_account.py::test_a_gate_that_is_not_green_is_not_finished`, `tests/test_l4_canary_account.py::test_an_unprotected_entry_fails_and_is_flattened`, `tests/test_l4_canary_account.py::test_an_unexpected_deposit_fails_before_any_order`, `tests/test_l4_canary_account.py::test_an_undetermined_opening_is_not_finished`, `tests/test_l4_canary_account.py::test_an_unreadable_reference_balance_is_named_by_the_accounts`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Les causes des fins sont lues, pas reformulées
- preuve: `tests/test_l4_canary_account.py::test_a_refused_exit_is_not_established`, `tests/test_l4_canary_account.py::test_an_exit_cut_off_keeps_its_reason`, `tests/test_l4_canary_account.py::test_each_consumed_intention_keeps_its_own_issue`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 54 mutations du fichier comprises, dont 42 propres au déroulé
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
