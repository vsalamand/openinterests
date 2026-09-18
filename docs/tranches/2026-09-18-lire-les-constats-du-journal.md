---
resultat_executable: Les constats C4, C5, C11 et C12 d'un run, plus ses issues consommées et le décompte de ses intentions, se LISENT dans les journaux écrits — un verdict qu'aucune ligne ne porte n'existe pas, et une lecture absente vaut inconnu, jamais zéro.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 200
branches_non_nominales: 5
budget_semantique: 4
base_integree: 129f1b5dd8d359ec5af5b93fa4e4938f829b6045
fichiers_declares: 6
---

# Tranche — Lire les constats du journal d'exécution

*Première des deux unités de la livraison 4b du lot « Runner canary »
(L4b), sur le `main` qui contient « Sortir et mettre à plat le canary »
(#518) et « Borner la mesure, pas la déclaration » (#516). Des lecteurs
purs : aucun run ouvert, aucune écriture, aucune publication, aucune
fermeture.*

**Pourquoi deux unités.** « Dérouler un run et en rendre compte » a été
bloquée deux fois sur sa séquence terminale ; la reconception autorisée
par Vincent porte le paquet à 516 lignes de production, au-dessus du refus
dur de 450. La coupe qu'il a approuvée sépare **ce qui lit** — ici — de
**ce qui déroule et publie**, unité suivante. Aucune cause n'est séparée de
son écriture : ces lecteurs ne produisent que des constats, à partir de
journaux déjà écrits.

## Incertitude décisionnelle réduite

**Un rapport peut-il affirmer une classe que les journaux du run ne
portent pas ?** §2quater.2.7 juge un run sur ses journaux : C4 (chaque
intention avant son accusé), C5 (accusé avec `oid`), C11 (armé en tête, un
seul désarmement d'opérateur au nom du run, réarmé), C12 (instrument,
taille, nombre d'ouvertures). Et **une lecture manquante peut-elle passer
pour un zéro** — c'est-à-dire pour « aucune exécution » ?

## Métrique primaire

Métrique 6 protégée : le premier fill se date sur des lignes lues, jamais
sur une déclaration. Métrique 7 protégée : rien n'est envoyé ici.

## Chemin nominal

Un module neuf, `l4/canary_account.py`, trois lecteurs :

1. `constats_du_journal(run)` : C4, C5, C11 et C12 lus sur le journal
   d'exécution. Un chemin non parcouru est dit « non exercé » ; C12 reste
   établi sans ordre journalisé, parce que la spec gelée l'exige même sans
   exécution et que sa preuve est « compteur du transport = ordres du
   plan ».
2. `_issues(run, comptes)` : pour chaque intention consommée, son issue,
   son `oid` accusé et la taille de SES fills.
3. `_compter(run)` : propositions, décisions, consommations, non-envois
   prouvés, rejets.

## Chemin d'erreur

1. **Un accusé précède son intention** → C4 contredit.
2. **Journal qui ne commence pas armé, ou qui finit désarmé** → C11
   contredit.
3. **Désarmement d'opérateur au nom d'un autre run** → C11 contredit.
4. **Ordre hors plan** (instrument, taille, plus de deux ouvertures) → C12
   contredit.
5. **Fills illisibles** → `None`, jamais `0` : personne n'a lu « aucune
   exécution ».

## Interruption

Sans objet : ces lecteurs n'écrivent rien et ne tiennent aucun état.

## Reprise

Sans objet pour la même raison.

## Surfaces jumelles

- **Fermée** : les classes sont celles de `canary_report`, importées ; ce
  module n'invente aucun vocabulaire de verdict.
- **Fermée** : le journal d'exécution est lu par `Journal`, les registres
  par `registry.read` — aucun format relu à la main.
- **Tenue deux fois, déclarée** : le nombre d'ouvertures au plus deux est
  compté à l'envoi (livraison « Envoyer l'entrée approuvée ») et vérifié
  ici sur le journal (C12) ; c'est la vérification indépendante que la
  spec demande.

## Doubles nécessaires

Aucun double d'exchange pour les lecteurs : un journal et deux registres
écrits à la main, par les vrais écrivains, suffisent.

## Bloqueur MVP contre dette

**Bloqueur** : chaque classe lue sur une ligne, l'absence distinguée du
zéro.

**Dette nommée** : le déroulé sous garde et la publication du rapport —
unité suivante, « Dérouler un run sous garde et publier son rapport » ;
puis la répétition générale hors ligne.

## Justification de cohésion

Les trois lecteurs partagent leur source — les journaux d'un même run — et
le rapport les consomme ensemble : les séparer ferait relire deux fois le
même format. Mesure : environ 144 lignes de module et 56 de catalogue
(12 mutations), sous la cible de 300.

## Tests d'effet attendus

Un journal bien formé qui établit les quatre classes ; un journal vide ;
un accusé avant son intention ; un journal jamais réarmé ; un désarmement
au nom d'un autre run ; trois formes d'ordre hors plan ; les issues et
fills attribués à leur intention ; des fills illisibles rendus inconnus ;
le décompte des intentions par nature.

## Règle d'arrêt

Une mutation survivante, ou une classe affirmée sans ligne qui la porte →
pas de merge.

## Garanties et preuves

### Les quatre classes se lisent dans le journal d'exécution
- preuve: `tests/test_l4_canary_constats.py::test_a_well_formed_journal_establishes_c4_c5_c11_c12`, `tests/test_l4_canary_constats.py::test_an_empty_journal_leaves_c4_c5_not_exercised`, `tests/test_l4_canary_constats.py::test_a_malformed_journal_is_a_contradiction`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_constats.py`
- autorité: autonome

### Le désarmement d'opérateur doit nommer CE run, et le journal finir armé
- preuve: `tests/test_l4_canary_constats.py::test_the_operator_disarm_must_name_this_run`, `tests/test_l4_canary_constats.py::test_a_journal_that_does_not_start_armed_is_a_contradiction`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_constats.py`
- autorité: autonome

### Chaque intention garde son issue, et une lecture absente n'est pas zéro
- preuve: `tests/test_l4_canary_constats.py::test_each_consumed_intention_keeps_its_own_issue_and_fills`, `tests/test_l4_canary_constats.py::test_unreadable_fills_are_unknown_not_zero`, `tests/test_l4_canary_constats.py::test_the_intentions_are_counted_by_kind`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_constats.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 12 mutations des lecteurs comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
