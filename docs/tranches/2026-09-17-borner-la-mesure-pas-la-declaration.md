---
resultat_executable: le contrôle de cadrage borne les lignes de production réellement ajoutées, et non plus le chiffre déclaré au brief
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 40
branches_non_nominales: 2
budget_semantique: 4
base_integree: 6bdf431274b6e18295bec75373914a08ab6074df
fichiers_declares: 6
---

# Tranche — Borner la mesure, pas la déclaration

*Décision Vincent du 2026-09-17, après l'audit des 25 livraisons #485 → #511
et la revue adverse de Fable (verdict NO GO sur le mécanisme à trois champs,
variante minimale retenue). La cible de 300 et le refus dur de 450 ne
bougent pas. Aucun champ nouveau, aucune migration de gabarit, aucun brief
historique réécrit.*

**Deux chiffres, et ce qu'ils deviennent.** Estimation publiée au cadrage :
**40 lignes** de production, toutes dans `scripts/ci/tranche_brief.py` — les
tests, le contrat et les Skills n'en sont pas. Marge sous la cible de 300 :
environ 260 lignes ; sous le plafond de 12 fichiers : 6. Cette estimation
reste en prose quoi qu'il arrive : la mesure du diff fera foi, et l'écart ne
sera ni un refus ni une raison de réécrire ce chiffre.

## Incertitude décisionnelle réduite

Une livraison dont la mesure dépasse son estimation sans que son périmètre
ait bougé doit-elle être refusée ? Aujourd'hui oui : `valider()` refuse dès
que la mesure dépasse le chiffre déclaré. L'audit montre ce que cette règle
produit — **9 briefs sur 25 ont vu leur en-tête réécrit** pour survivre au
contrôle, et **8 premiers commits portant le brief déclarent exactement les
lignes déjà écrites**. Le chiffre déclaré n'est donc pas une prévision : il
est le résultat mesuré, recopié à la main. Cette unité ferme la question en
retirant la comparaison : ce qui est borné est ce qui est livré.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis n'est touchée : cette unité ne
modifie ni le produit, ni la recherche, ni une preuve de trading. Elle
protège la **vitesse d'amélioration** en retirant un round local qui ne
juge rien — les 9 réécritures relevées — sans relâcher aucune borne : la
cible et le refus dur s'appliquent désormais à une grandeur que celui qui
écrit le brief ne peut pas choisir.

## Chemin nominal

Le contrôle mesure les lignes de production du diff scellé, comme
aujourd'hui. Jusqu'à la cible, il conclut sans rien demander de plus, que
le chiffre déclaré soit au-dessus ou en dessous. Le succès publie la mesure
à côté du chemin du brief, pour que le préflight et le journal CI portent
la valeur qui fait foi.

## Chemin d'erreur

Deux refus, chacun nommant sa borne et les deux nombres :

- **mesure au-dessus du refus dur** — la livraison se découpe ; aucune
  justification ne rachète ;
- **mesure entre la cible et le refus dur sans « Justification de
  cohésion »** — la section s'écrit, la livraison n'est pas interdite.

Le refus sur un chiffre *déclaré* hors de `[0, refus dur]` reste : un brief
qui planifie au-delà du refus dur se découpe **avant** que le code existe,
quand couper coûte une minute.

## Interruption

Aucun état, aucun fichier écrit, aucune ressource : le contrôle lit git et
rend un code. Interrompu, il ne laisse rien derrière lui et se relance.

## Reprise

Relancer `python3 scripts/ci/tranche_brief.py` sur le même contenu scellé
rend le même verdict : la mesure est une fonction du diff, pas d'un état
accumulé. Un contenu modifié après le contrôle se rescelle et se
recontrôle — règle inchangée.

## Surfaces jumelles

- `scripts/ci/tranche_brief.py` → **`docs/LIVRAISON.md`**, « Les plafonds
  du découpage » : la table publie la cible et le refus dur que le script
  applique, et `tests/test_livraison_autorite.py` les tient égales. La
  prose qui dit ce que ces chiffres bornent — la déclaration ou la mesure —
  change dans le même diff.
- **`.claude/skills/tranche/SKILL.md`**, document actif modifié : sa
  section « Estimer, et publier la marge » prescrit aujourd'hui de « garder
  les DEUX chiffres » quand la mesure dépasse l'estimation — ce que le
  contrôle rend impossible sans remonter le chiffre déclaré. La
  contradiction se ferme ici.

Non concernés, et vérifiés : `docs/CI-LIMITS.md` (la première règle de la
table décide, et c'est `docs/LIVRAISON.md`) ; `analysis/qa.py`,
`deploy/run-qa.sh`, `scripts/cloture_livraison.py`, `.github/workflows/`,
`CLAUDE.md` — aucun n'est touché, et le renvoi de `CLAUDE.md` vers le
contrat reste vrai sans être modifié.

## Doubles nécessaires

Aucun double. Les tests construisent de vrais dépôts git temporaires et
lancent le vrai script en sous-processus — la mécanique existante de
`_depot_avec_code`, qui écrit des fichiers de production d'un nombre de
lignes choisi. Rien n'est simulé : la grandeur mesurée est celle que git
rend.

## Bloqueur MVP contre dette

**Bloqueur** : le refus doit porter sur la mesure, et la justification de
cohésion doit se déclencher sur la mesure — sinon la bande 301–450 resterait
gouvernée par un chiffre auto-déclaré.

**Dettes nommées, non fermées ici :**

1. **La part du catalogue de mutations dans le compte.**
   `scripts/mutate_execution.py` compte comme production : 107/408 (#492),
   104/357 (#495), 171/439 (#504), 149/374 (#508), 185/412 (#509). Un quart
   à la moitié du volume « de production » des grosses livraisons est une
   table de données, pas de la logique à relire. **Fermeture** : au bilan
   des cinq livraisons de la clause de réévaluation, avec le recompte des
   soumissions (2,71 dans la bande 351–450 contre 1,56 sous 350).
2. **L'estimation antérieure au code n'est observable par aucun programme.**
   Les 25 premiers commits portant un brief portent déjà du code. Aucune
   ancre git n'existe ; la règle du Skill — publier l'estimation et la
   marge — reste tenue par celui qui écrit. **Fermeture** : aucune prévue ;
   la rendre mécanique exigerait un commit brief-seul obligatoire, lui-même
   contournable, et Fable l'a écarté.

## Tests d'effet attendus

Chaque test tombe si le correctif est retiré, et tous sont écrits avant lui :

- une mesure **au-dessus de l'estimation mais sous la cible** est acceptée —
  tombe aujourd'hui sur le refus `mesure > déclaré` ;
- une mesure **au-dessus du refus dur** est refusée **quelle que soit** la
  déclaration — sans le correctif, une déclaration généreuse la laisserait
  passer dès que la comparaison à la déclaration disparaît ; c'est le test
  qui empêche la variante de devenir une brèche ;
- une mesure **dans la bande** sans justification est refusée **même
  déclarée sous la cible** — le déclencheur suit la mesure ;
- la même, **avec** sa justification, passe. Ces deux preuves-là ne sont pas
  neuves : c'est la famille des deux niveaux (`PREUVE 2`, `PREUVE 3`) qui
  les portait déjà, pilotée par le chiffre déclaré. Elle est **convertie
  à la mesure** plutôt que doublée — cinq tests réécrits, aucun supprimé ;
- une **déclaration** au-dessus de la cible dont la **mesure** reste
  dessous n'exige plus de justification — le cas #511 (330 déclaré,
  295 mesuré), une section écrite pour rien aujourd'hui ;
- le succès **publie la mesure** sur la sortie standard.

Les cas existants qui ne bougent pas et doivent rester verts : déclaration
hors `[0, refus dur]` refusée, cible incluse, justification trop courte
refusée, plafonds de fichiers et de morceaux inchangés, livraison non
scellée = ignorance.

## Règle d'arrêt

Trois refus locaux du préflight sur cette tranche → retour au cadrage. Et
si le paquet complet dépasse **200 lignes de production**, l'unité s'arrête
avant le code et propose une coupe (borne posée par le mandat du
2026-09-17). Un refus du gate QA portant sur la classe « une borne
auto-déclarée » rouvre le cadrage plutôt que d'ajouter un garde.

## Garanties et preuves

### La mesure borne, la déclaration ne borne plus
- preuve: `tests/test_tranche_brief.py::test_a_measure_above_the_estimate_but_below_the_target_is_accepted`, `tests/test_tranche_brief.py::test_a_declaration_above_the_measure_no_longer_forces_a_justification`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `tests/test_tranche_brief.py`
- autorité: Vincent

### Le refus dur porte sur ce qui est livré
- preuve: `tests/test_tranche_brief.py::test_a_measure_above_the_hard_ceiling_is_refused_whatever_was_declared`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `tests/test_tranche_brief.py`
- autorité: Vincent

### La justification de cohésion se déclenche sur la mesure
- preuve: `tests/test_tranche_brief.py::test_an_extended_delivery_without_justification_is_refused`, `tests/test_tranche_brief.py::test_an_extended_delivery_that_justifies_its_cohesion_passes`
- exécution: suite CI
- fichiers: `scripts/ci/tranche_brief.py`, `tests/test_tranche_brief.py`
- autorité: Vincent

### Le contrat et le Skill disent ce que le script applique
- preuve: `tests/test_livraison_autorite.py::test_les_plafonds_publies_sont_ceux_que_la_ci_applique`, `tests/test_livraison_autorite.py::test_les_cibles_publiees_sont_celles_que_la_ci_applique`
- exécution: suite CI
- fichiers: `docs/LIVRAISON.md`, `.claude/skills/tranche/SKILL.md`, `tests/test_livraison_autorite.py`
- autorité: Vincent

## Clôture

Les chiffres réels — mesure, fichiers, morceaux, minutes, appels au modèle —
sont dans le commentaire de clôture de la PR, jamais ici.
