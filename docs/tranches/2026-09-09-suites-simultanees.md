---
resultat_executable: la suite normale et la validation historique sont payées simultanément dans le même job
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 90
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — les deux suites paient en même temps

## Incertitude décisionnelle réduite

*Les deux suites peuvent-elles tourner ensemble sans que l'une salisse
l'autre ?* Mesuré avant d'écrire une ligne : la suite normale laisse
l'ensemble observé par le manifeste **octet pour octet identique**
(empreinte `8fc1bd2b…` avant et après). La question restante est
l'interférence entre deux processus, pas l'écriture dans l'ensemble
observé.

Le chemin `full` paie aujourd'hui les deux suites l'une **après** l'autre :
sur le dernier run vert, 16 min 31 s pour la somme. La validation
historique ne gagne rien à attendre la normale.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Ce qui est protégé : **aucune preuve
n'est retirée, sautée ni affaiblie**, la population de tests ne bouge pas,
et les deux codes de sortie restent bloquants.

## Chemin nominal

Le job `tests`, en mode `full`, lance **deux processus** : la suite normale
et la validation historique, chacun dans son interpréteur. `pytest-xdist`
n'est pas utilisé, aucune matrice n'est ajoutée, aucun runner de plus n'est
loué, et la validation historique n'est pas parallélisée en interne — les
tests patchent un module partagé, et l'isolation vient du **processus**.
`OI_HISTORICAL_AUDIT` n'est posé que sur le processus historique.

Les journaux sont écrits séparément puis restitués dans un ordre
**déterministe** : la normale, puis l'historique. Les deux codes de sortie
sont lus, et **chacun bloque**.

## Chemin d'erreur

Cinq actions correctives distinctes :

1. **corriger le test fautif** — l'ensemble observé par le manifeste a
   changé entre le début et la fin des deux processus. Une écriture
   persistante dans cet ensemble invalide la carte qui décide du
   périmètre : tout écart bloque, et le test qui écrit se corrige **avant**
   que la simultanéité soit activée ;
2. **corriger la suite normale** — code de sortie non nul ;
3. **corriger la validation historique** — code de sortie non nul ;
4. **revenir au séquentiel** — la validation historique simultanée dépasse
   **14 min 30** sur GitHub. Abandon de la simultanéité dans cette même
   livraison, sans rouvrir une phase de conception ;
5. **réparer l'environnement** — manifeste illisible, cible historique
   absente, chromium manquant.

Un skip « no headless chromium » reste un échec, comme aujourd'hui.

## Interruption

Le job attend explicitement ses deux processus avant de conclure. Interrompu
avant, aucun code de sortie n'est lu et le job échoue : l'absence de
verdict n'est jamais un vert. Aucun état n'est laissé dans l'arbre — c'est
exactement ce que l'empreinte de fin vérifie.

## Reprise

Relancer le job rejoue les deux suites du même SHA, sans mémoire entre deux
passages et sans cache. Le coût d'une reprise est celui de la plus longue
des deux suites, pas de leur somme.

## Surfaces jumelles

- **l'ensemble observé par le manifeste et l'arbre réel** — c'est
  précisément le fait que l'empreinte avant/après confronte ;
- **le périmètre décidé (`scope`) et les suites réellement lancées** — un
  seul endroit décide, et la simultanéité ne s'applique qu'au mode `full` ;
- **les deux codes de sortie et le verdict du job** — deux faits, un seul
  résultat : perdre l'un des deux rendrait vert un job à moitié rouge.

## Doubles nécessaires

Aucune doublure pour la mesure : les deux suites sont les vraies. Les tests
du contrôle d'empreinte montent de **vrais arbres** en `tmp_path` et lisent
de vrais fichiers ; ce qui est vérifié est le comportement observable —
code de sortie et sortie standard.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : les deux processus simultanés, `OI_HISTORICAL_AUDIT`
isolé, les deux codes de sortie bloquants, l'ordre déterministe des
journaux, et le contrôle d'empreinte avant/après.

**Hors périmètre** : le routage ciblé du périmètre historique, qui est sa
propre livraison, et tout cache historique, explicitement exclu.

## Tests d'effet attendus

- `tests/test_observed_state.py::test_an_untouched_tree_gives_the_same_fingerprint` ;
- `tests/test_observed_state.py::test_a_written_observed_file_changes_the_fingerprint` ;
- `tests/test_observed_state.py::test_a_new_file_in_an_observed_directory_changes_it` ;
- `tests/test_observed_state.py::test_an_unreadable_manifest_is_an_ignorance_not_a_pass` ;
- `tests/test_observed_state.py::test_bytecode_noise_does_not_move_the_fingerprint` —
  un garde qui crie à chaque run est débranché ;
- `tests/test_ci_topology.py::test_the_full_scope_runs_both_suites_simultaneously` —
  la concurrence est **mesurée**, pas lue : la doublure marque son début et
  sa fin, et le second début doit tomber avant la première fin ;
- `tests/test_ci_topology.py::test_a_changed_observed_set_fails_the_job` ;
- `tests/test_ci_topology.py::test_an_unreadable_observed_set_fails_the_job` ;
- `tests/test_ci_topology.py::test_the_short_path_pays_no_fingerprint_and_no_second_process` ;
- les scènes déjà là et conservées : deux codes de sortie bloquants, hook
  d'audit armé seulement sur l'historique, validation historique exécutée
  **exactement une fois**, ni `xdist` ni matrice.

## Ce que la mesure locale ne peut PAS dire

L'audit historique observe ce que le PROCESSUS touche, et cet ensemble
dépend de l'interpréteur : en 3.9 sur ce Mac, `scripts/e2_diagnostics.py`
n'est jamais atteint, et l'audit rend un écart — à froid comme à chaud, en
séquentiel comme en simultané. Ce n'est donc pas un signal sur la
simultanéité. La CI, en 3.12, reste l'autorité, comme pour toute la suite.
Ce qui a été mesuré ici et qui vaut : la suite normale laisse l'ensemble
observé **octet pour octet identique** (`8fc1bd2b…` avant et après).

## Règle d'arrêt

Si la validation historique simultanée dépasse 14 min 30 sur GitHub, la
simultanéité est abandonnée **dans cette livraison** et le séquentiel
revient. Si un test de la suite normale écrit réellement dans l'ensemble
observé, il est corrigé avant activation — pas contourné.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)
