---
resultat_executable: Un run du canary se déroule du désarmement constaté au rapport publié — entrée, sortie, mise à plat terminale même à vide, deux lectures, comptes — et se juge sur des constats C4 à C14 lus dans ses journaux, y compris quand il s'arrête avant son premier ordre.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 434
branches_non_nominales: 6
budget_semantique: 4
base_integree: 6bdf431274b6e18295bec75373914a08ab6074df
fichiers_declares: 7
---

# Tranche — Dérouler un run du canary et en rendre compte

*Livraison 4b du lot « Runner canary » (L4b), sur le `main` qui contient
« Sortir et mettre à plat le canary » (#518). Hors ligne : des runs
entiers sur la doublure à carnet et comptes.*

## Incertitude décisionnelle réduite

**Un run peut-il publier un verdict que ses journaux ne portent pas, sauter
sa mise à plat terminale, ou disparaître sans rapport quand il s'arrête
tôt ?** §2quater.2.7 exige des classes tirées du chemin exercé et un
rapport pour chaque run, NON OUVERT compris.

## Métrique primaire

Métriques 6 et 7 : premier fill daté ou absent, capital déposé du GO,
frais, funding, P&L net, perte maximale, durée d'exposition ; coûts de
transfert `null` tant qu'ils ne sont pas constatés.

## Chemin nominal

Un module neuf, `l4/canary_account.py` :

1. `derouler` : lecture d'`accountValue` de référence ; `ouvrir` ;
   si ouvert, `entrer` par l'écrivain unique ; si protégé, `sortir` ; puis
   **toujours** `mettre_a_plat`, `deux_lectures`, `comptabilite` et
   `rendre_compte`.
2. `constats_du_journal` : C4 (chaque intention avant son accusé), C5
   (accusé avec `oid`), C11 (armé en tête, un seul désarmement d'opérateur
   au nom du run, dernier basculement = armement), C12 (instrument, taille
   au plus celle du plan, ouvertures au plus deux).
3. `rendre_compte` : C1–C3 de l'ouverture ; C6 et C7 selon l'entrée
   accusée ; C8 selon la mise à plat ; C9 des lectures, rendu inconnu si
   l'exécution est indéterminée ; C10 des comptes ; C14 par la publication
   (PILOTAGE et PR restent à l'opérateur, et la preuve le dit) ;
   `juger`, `rapport`, `publier` de la livraison 2 ; le rapport est noté au
   journal d'acceptation.

La référence des comptes est une lecture, pas le solde attendu du GO : un
écart de dépôt appartient à C3 et ne se recompte pas en C10.

## Chemin d'erreur

1. **GO refusé** → aucun rapport, refus propagé (rien n'a eu lieu).
2. **Porte non verte ou dépôt divergent** → aucun ordre, mise à plat,
   rapport NON TERMINÉ ou FAIL.
3. **Entrée non protégée** → C6 contredit, FAIL, mise à plat.
4. **Sortie refusée** → C7 non établi, C8 inconnu si la position reste.
5. **Issue indéterminée** → C9 inconnu, NON TERMINÉ.
6. **Entrée qui lève** → notée, puis mise à plat, lectures, comptes et
   rapport comme tout run ouvert ; C9 inconnu, NON TERMINÉ.

**Aucun échec silencieux** : un constat C6, C7, C8 ou C9 non établi porte
dans sa preuve la cause notée au journal (arrêt de l'entrée, raison de la
sortie, échecs de la mise à plat, issues indéterminées).

## Interruption

Le rapport n'est écrit qu'à la fin, durablement ; un run interrompu avant
reste armé et se reprend par `Safety.recover` puis un nouveau déroulé de
fin.

## Reprise

Hors de cette livraison : la reprise d'un run interrompu en cours est
nommée comme dette (livraison 5, protocole).

## Surfaces jumelles

- **Fermée** : le jugement, le rapport et la publication sont ceux de la
  livraison 2 ; la mise à plat, les lectures et les comptes ceux de la 4a.
- **Tenue deux fois, déclarée** : le nombre d'ouvertures au plus deux —
  compté à l'envoi et vérifié ici sur le journal (C12).
- **Fermée** : les causes des fins ne sont pas recomposées ici ; le compte
  rendu reprend le texte écrit par la transition qui l'a produit.

## Doubles nécessaires

La doublure à carnet et comptes de la 4a ; des approbateurs de test qui
modifient la doublure au moment de la proposition (sortie rejetée, dérive
de solde).

## Bloqueur MVP contre dette

**Bloqueur** : un rapport pour chaque run ouvert ; aucune classe
affirmée sans lecture du journal.

**Dette nommée** : la reprise d'un run interrompu ; la commande opérateur
et la répétition complète — livraison 5.

## Justification de cohésion

Dérouler sans rendre compte ne produit aucun verdict ; rendre compte sans
dérouler n'a pas de journal à lire. Mesure : environ 230 lignes de module
et 150 de catalogue (28 mutations au cadrage initial).

**Aligné sur la règle des causes** (établie par les blocages successifs de
la livraison 3b) : les constats C6 à C9 portent les causes telles qu'elles
ont été écrites par les fins de l'entrée — le compte rendu les LIT, il ne
les reformule pas et ne les déchiffre pas ; l'issue d'un envoi est un
champ du journal, pas un mot dans une phrase. Une entrée qui lève est
notée comme incident du déroulé, puis la mise à plat, les lectures, les
comptes et le rapport suivent quand même. 12 mutations de plus (40).
Mesure : 434 lignes de production pour 400 au cadrage — 410 avant le round
correctif ci-dessous —, dont le champ
`issue` ajouté à la fin d'envoi et ses deux mutations ; sous le refus dur
de 450.

**Round correctif 1** (BLOCK du gate, run 35292489566). Deux constats :

- **Fondé, corrigé** : la CONSTRUCTION de l'écrivain était hors du filet du
  déroulé. Si elle levait — verrou déjà pris —, le run s'arrêtait sans
  mise à plat, sans lectures, sans comptes et sans rapport, c'est-à-dire
  exactement dans le cas que cette livraison promet de publier. Le filet
  englobe désormais la construction, et l'écrivain n'est fermé que s'il a
  été construit. Trois mutations de plus (43).
- **Invalide, réfuté** : « C12 devrait être non exercé quand aucun ordre
  n'est journalisé ». La spécification gelée exige C12 **même sans
  exécution** (§2quater.2.7, table des verdicts ; `REQUIS_SANS_EXECUTION`
  du juge), et sa preuve est « compteur du transport = ordres du plan » —
  zéro ordre la satisfait. Le marquer non exercé rendrait NON TERMINÉ tout
  run NON OUVERT, verdict que la spec prévoit explicitement. La preuve du
  constat dit maintenant ce qu'elle a compté, pour qu'elle ne se lise pas
  comme une vérité vide, et une scène l'exige mot pour mot.

**Correctif préventif avant le premier push** (famille « échec
silencieux », BLOCK de la 3b) : causes portées par les constats, entrée
qui lève terminée quand même ; 10 mutations de plus (38). Mesure : 394
lignes de production pour 400 au cadrage.

## Tests d'effet attendus

PASS nominal ; NON OUVERT par refus et par rejets ; porte non verte ;
entrée non protégée ; dépôt divergent ; issue indéterminée ; sortie
refusée ; entrée qui lève ; écart comptable ; run de suite ; issues propres à chaque
intention ; GO divergent sans rapport ; chaque forme de journal.

## Règle d'arrêt

Une mutation survivante, ou un PASS possible avec un constat non lu → pas
de merge.

## Garanties et preuves

### Chaque run ouvert se termine par un rapport au bon verdict
- preuve: `tests/test_l4_canary_account.py::test_an_approved_round_trip_passes`, `tests/test_l4_canary_account.py::test_every_refusal_ends_not_opened`, `tests/test_l4_canary_account.py::test_a_gate_that_is_not_green_is_not_finished`, `tests/test_l4_canary_account.py::test_an_unprotected_entry_fails_and_is_flattened`, `tests/test_l4_canary_account.py::test_an_unexpected_deposit_fails_before_any_order`, `tests/test_l4_canary_account.py::test_an_undetermined_opening_is_not_finished`, `tests/test_l4_canary_account.py::test_an_entry_that_raises_is_still_flattened_and_reported`, `tests/test_l4_canary_account.py::test_a_writer_that_cannot_be_built_is_still_flattened_and_reported`, `tests/test_l4_canary_account.py::test_a_refused_exit_is_not_established`, `tests/test_l4_canary_account.py::test_an_exit_cut_off_keeps_its_reason`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Les constats se lisent dans les journaux
- preuve: `tests/test_l4_canary_account.py::test_a_well_formed_journal_establishes_c4_c5_c11_c12`, `tests/test_l4_canary_account.py::test_a_malformed_journal_is_a_contradiction`, `tests/test_l4_canary_account.py::test_a_journal_that_does_not_start_armed_is_a_contradiction`, `tests/test_l4_canary_account.py::test_each_consumed_intention_keeps_its_own_issue`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Un GO refusé ne publie rien
- preuve: `tests/test_l4_canary_account.py::test_a_divergent_go_publishes_nothing`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_account.py`, `tests/test_l4_canary_account.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 43 mutations du déroulé comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
