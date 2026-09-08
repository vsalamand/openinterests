---
resultat_executable: rien de non cadré ni de non vérifié n'atteint la CI, et le gate juge en six morceaux au plus sans lire un artefact généré
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 300
branches_non_nominales: 8
budget_semantique: 6
---

# Tranche — le gate cesse de payer ce qu'il ne peut pas juger

## Incertitude décisionnelle réduite

*Le contrôle qualité peut-il rendre un verdict utile sans lire 1 308 lignes
d'artefact généré ni consommer 25 appels ?* Mesuré sur l'unité B2 : 25
morceaux, dont **neuf** sont des fragments de `MUTATION-EXECUTION.json` —
153 278 caractères, 47 % du volume envoyé au modèle, sur lesquels neuf
verdicts « PASS, mais je ne peux rien conclure de ce fragment » ont été
rendus et payés.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Cibles du mandat : morceaux 25 → 6,
lignes d'artefact envoyées 1 308 → 0, appels −70 % au moins, contrôle
qualité 16 min → 6 min. Ce qui est protégé et ne bouge pas : capital,
secrets, ordres indéterminés, mise à plat, récupération — aucun de ces
invariants n'est touché par un changement de découpage.

## Chemin nominal

`analysis/qa.py` retire du découpage les artefacts d'un **registre nommé**
et rend au plus six morceaux — au-delà, refus sur la forme. Le journal dit **ce qui n'a pas été envoyé et qui le vérifie à la
place**. Chaque constat porte sa classe, BLOCKER ou DETTE ; seul BLOCKER
rend le check rouge.

Et **avant le push**, le même script qui valide le brief refuse un test
d'effet nommé mais absent, une forme de secret dans le diff, et un nombre
de morceaux réels supérieur au budget déclaré — comptés par le découpeur
du gate lui-même.

## Chemin d'erreur

Huit actions correctives distinctes, et toutes bloquent :

1. **régénérer l'artefact** — son garde a disparu du fichier de tests ;
2. **tuer une survivante** — un `detected: false` publié ;
3. **découper la livraison** — plus de six morceaux après groupement ;
4. **corriger un BLOCKER** — le verdict du modèle ;
5. **réparer le gate** — verdict illisible, réponse vide, API morte ;
6. **alléger le lot** — plus de douze fichiers, ou une ligne qu'aucun
   découpage ne fait tenir ;
7. **reclasser** — un `[BLOCKER]` suivi d'un `PASS` est une contradiction,
   lue comme un blocage ;
8. **écrire le test pour de vrai** — un garde ou un test d'effet qui
   n'existe que dans un commentaire, qu'un décorateur désactive, ou dont
   le corps ne fait rien.

Les quatre premières tombent **avant le premier appel modèle** : c'est le
seul endroit où l'économie se joue encore.

## Interruption

Le gate n'écrit rien dans l'arbre de production (propriété déjà tenue par
`test_the_gate_never_writes_the_production_tree`). Interrompu entre deux
morceaux, il ne laisse aucun verdict partiel : le verdict n'existe qu'à la
dernière ligne, et son absence est lue comme un blocage.

## Reprise

Relancer le gate sur le même SHA rejuge le même diff : aucune mémoire
entre deux passages, aucun cache de verdict (explicitement hors périmètre
par le mandat). Le coût d'une reprise est donc connu d'avance : le nombre
de morceaux publié au passage précédent.

## Surfaces jumelles

- le registre des artefacts mécaniques (`qa.py`) et les tests qui les
  gardent (`tests/test_execution_core.py`) — le registre **nomme** ses
  gardes et refuse d'exclure un artefact dont un garde a disparu ;
- `budget_semantique` déclaré dans le brief et morceaux réellement produits
  — le préflight confronte les deux ;
- le plafond de douze fichiers (`qa.py`) et la spec gelée
  (`MACHINE-V2.md` §2quater.6) — **inchangés**.

## Doubles nécessaires

Le modèle est doublé par une fonction `call` injectée, **stricte** : elle
enregistre chaque appel, et un appel non déclaré par le scénario fait
échouer le test au lieu de rendre un PASS plausible. Aucun appel réel à
l'API dans la suite.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : exclusion et vérification mécanique des
artefacts, plafond de six morceaux, classes BLOCKER/DETTE,
préflight déterministe avant le push (tests d'effet, secrets, morceaux
réels), clôture non bloquante, `CLAUDE.md` sans état périmé, suppression
du fichier `ship` et repointage de ses **trois** lecteurs mécaniques.

**Dette déclarée, à fermer avant le premier checkpoint externe** : porter
les contrôles de préflight AVANT le push (correspondance chemin → test
d'effet, doubles stricts, tests non vacuaires, scan de secrets, morceaux
réels ≤ `budget_semantique`, compteur des trois échecs). Mesuré : ils
demandent plus de 300 lignes de production à eux seuls, donc **une tranche
à eux**. Les y forcer ici ferait dépasser le plafond que cette livraison
fait justement appliquer. Aujourd'hui ces propriétés sont tenues par les
six questions du gate APRÈS le push ; `.claude/skills/preflight/SKILL.md`
le dit en clair plutôt que de les promettre.

## Tests d'effet attendus

**Le gate** — `tests/test_qa_gate.py`, 11 scènes ajoutées :

- `tests/test_qa_gate.py::test_a_generated_artefact_never_reaches_the_model`
  tombe si l'artefact repart au modèle ;
- `tests/test_qa_gate.py::test_an_artefact_whose_guard_vanished_is_refused_before_any_call`
  tombe si on exclut sans garde — et il vérifie qu'**aucun appel** n'a été payé ;
- `tests/test_qa_gate.py::test_a_surviving_mutation_blocks_before_any_call`
  tombe si un `detected: false` passe ;
- `tests/test_qa_gate.py::test_more_than_six_chunks_is_refused_on_shape_before_any_call`
  tombe si le plafond ne refuse plus ;
- `tests/test_qa_gate.py::test_a_guard_named_only_in_a_comment_does_not_guard`
  tombe si un commentaire tient lieu de garde ;
- `tests/test_qa_gate.py::test_a_disabled_guard_does_not_guard`
  tombe si un garde `@pytest.mark.skip` autorise l'exclusion ;
- `tests/test_qa_gate.py::test_a_blocker_finding_that_concludes_pass_is_read_as_a_block`
  tombe si la contradiction passe pour un vert ;

**Le préflight** — `tests/test_tranche_brief.py`, 15 scènes ajoutées,
chacune vérifiée en cassant sa propriété :

- `tests/test_tranche_brief.py::test_a_brief_naming_a_test_that_does_not_exist_is_refused` ;
- `tests/test_tranche_brief.py::test_a_named_test_function_that_is_missing_is_refused` ;
- `tests/test_tranche_brief.py::test_a_brief_that_names_no_effect_test_at_all_is_refused` ;
- `tests/test_tranche_brief.py::test_more_real_chunks_than_the_declared_budget_is_refused` ;
- `tests/test_tranche_brief.py::test_a_private_key_in_the_diff_is_refused` ;
- `tests/test_tranche_brief.py::test_an_api_key_assignment_is_refused` ;
- `tests/test_tranche_brief.py::test_a_sha256_in_a_manifest_is_not_a_secret` — le
  garde doit se TAIRE sur ce dépôt, sinon il sera débranché ;
- `tests/test_tranche_brief.py::test_the_scan_covers_tests_too` — aucune
  exemption de répertoire : une vraie clé collée dans un test est une
  vraie clé dans le dépôt ;
- `tests/test_tranche_brief.py::test_filling_an_older_briefs_closure_is_not_a_second_result` ;
- `tests/test_tranche_brief.py::test_two_added_briefs_are_still_two_results` ;
- `tests/test_tranche_brief.py::test_a_test_named_only_in_a_comment_does_not_count` ;
- `tests/test_tranche_brief.py::test_a_disabled_effect_test_does_not_count` ;
- `tests/test_tranche_brief.py::test_an_emptied_effect_test_does_not_count` ;
- `tests/test_tranche_brief.py::test_an_unquoted_env_style_key_is_refused`.

## Règle d'arrêt

Si les cibles chiffrées exigeaient de retirer, sauter ou affaiblir un test,
la tranche s'arrête. Si le plafond de 300 lignes de production est atteint
avant que les contrôles de préflight décidables soient tous écrits, ils
partent en dette nommée — la tranche ne se découpe pas en une troisième PR
sans arbitrage de Vincent.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne, Claude ne les invente pas.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
