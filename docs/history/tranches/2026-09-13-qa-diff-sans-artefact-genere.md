---
resultat_executable: le contrôle qualité ne soumet plus au modèle le contenu de MUTATION-EXECUTION.json, dont le chemin reste visible et compté
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 40
branches_non_nominales: 2
budget_semantique: 3
---

# Tranche — le diff QA sans l'artefact généré

## Incertitude décisionnelle réduite

*Le contrôle qualité paie-t-il des appels modèle pour relire ce qu'un
programme vérifie déjà ?* Oui : `docs/machine/MUTATION-EXECUTION.json` pèse
environ 68 000 caractères de diff à chaque régénération de campagne, soit
quatre morceaux de 18 000 caractères, pour un contenu dont la suite tient
déjà la fraîcheur et la cohérence. Cette unité ferme la question pour ce
seul chemin (mandat Vincent du 2026-09-13, livraison 2 du mandat CI/coût).

## Métrique primaire

Métrique 2, *time-to-first-real-risk* : chaque livraison qui régénère
l'artefact attend et paie quatre morceaux de moins. Ce qui est protégé et
ne bouge pas : le plafond de douze fichiers, la forme du changement, le
découpeur, le modèle, les prompts et le verdict sur tous les autres
fichiers.

## Chemin nominal

`run_qa` lit le diff brut comme aujourd'hui. `n_files` est compté sur ce
diff brut, artefact compris. `sans_artefact_genere` retire la seule section
dont l'en-tête est exactement `diff --git a/docs/machine/MUTATION-EXECUTION.json
b/docs/machine/MUTATION-EXECUTION.json` ; le reste passe à `split_diff` à
l'octet près. Quand un retrait a eu lieu, une phrase l'annonce dans
l'introduction de chaque appel, sous la forme du changement qui porte
toujours le chemin.

## Chemin d'erreur

Deux actions correctives distinctes :

1. **alléger le lot** — l'artefact compte dans les douze fichiers ; un lot
   de douze autres fichiers plus lui est refusé avant tout appel,
   inchangé ;
2. **ajouter du contenu jugeable** — un diff fait du seul artefact ne
   laisse rien à soumettre : zéro morceau, zéro verdict, donc BLOCK, jamais
   un PASS par absence.

Un en-tête qui ne correspond pas exactement (homonyme, renommage détecté
par git, préambule collé) n'est pas une erreur : la section part au modèle,
comme avant.

## Interruption

Le filtrage est une fonction pure sur une chaîne en mémoire : rien n'est
écrit, rien n'est ouvert. Une interruption du job laisse le même état
qu'aujourd'hui — aucun verdict, check non vert.

## Reprise

Relancer le gate sur le même SHA recalcule le même corps filtré depuis le
même diff : aucune mémoire entre passages, aucun état à réparer.

## Surfaces jumelles

- **Le chemin de l'artefact** est écrit dans `analysis/qa.py`
  (`ARTEFACT_GENERE`), dans `scripts/mutate_execution.py` (`ARTEFACT`) et
  dans `tests/test_execution_core.py`. Un renommage de l'artefact ferait
  simplement repartir son contenu au modèle — la dérive coûte des morceaux,
  jamais une relecture perdue.
- **Le comptage des fichiers** et **le découpage** lisent deux corps
  différents (brut et filtré) : c'est voulu et tenu par un test qui prouve
  que l'artefact compte encore dans le plafond.

## Doubles nécessaires

Le modèle est une doublure stricte par fonction `call` injectée : elle
enregistre chaque brief et rend un verdict déclaré. `diff_of` est remplacé
par une fonction qui rend une forme et un corps choisis. Aucun appel réel,
aucune clé.

## Bloqueur MVP contre dette

Bloqueur, fait maintenant : retrait exact d'un chemin, conservation à
l'octet des autres, comptage inchangé, annonce du retrait au relecteur.
Hors périmètre, et non une dette : un second validateur du contenu JSON
(la preuve mécanique existante suffit, mandat explicite) ; tout autre
fichier généré (aucune liste extensible).

## Tests d'effet attendus

Dans `tests/test_qa_gate.py` :

- `test_the_generated_mutation_artefact_is_withheld_from_the_model_only`
  — tombe si le retrait disparaît (témoin présent, quatre morceaux au lieu
  d'un) ou si la phrase d'annonce disparaît ; succède au test
  `..._is_not_exempted`, dont la règle a changé ;
- `test_every_other_file_is_submitted_byte_for_byte` — tombe si un octet
  d'un autre fichier est perdu ou réordonné ;
- `test_the_withheld_artefact_still_counts_against_the_file_cap` — tombe
  si le comptage passe sur le corps filtré ;
- `test_a_namesake_elsewhere_is_still_submitted` — tombe si le filtre
  devient un motif ;
- `test_a_diff_made_only_of_the_artefact_is_not_a_silent_pass` — tombe si
  un corps vidé devient un PASS.

La preuve mécanique du contenu reste
`tests/test_execution_core.py::test_the_mutation_artefact_was_measured_on_this_exact_code`
et `::test_every_mutated_file_is_a_measured_file`.

## Règle d'arrêt

Si le scope de cette livraison rend `full` avant push sans cause
expliquée, ou si retirer le contenu exige de toucher au découpeur, au
plafond de fichiers ou à la forme du changement, l'unité s'arrête et
revient au mandat.
