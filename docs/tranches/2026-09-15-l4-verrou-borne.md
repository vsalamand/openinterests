---
resultat_executable: Toute attente de verrou dans les scènes L4 est bornée et ne laisse aucun processus ni écrivain vivant derrière elle.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 1
branches_non_nominales: 2
budget_semantique: 2
---

# Tranche — Borner les attentes de verrou des scènes L4

*Première des deux livraisons issues du découpage de C2 (« Consommer un
accord une seule fois »). La PR #478 portait 13 fichiers pour un plafond de
12 du gate QA : elle se découpe sans rien retirer. Celle-ci porte la
consolidation des attentes de verrou ; la seconde porte la consommation.*

## Incertitude décisionnelle réduite

**Une scène L4 peut-elle attendre un verrou sans fin ?** Oui, aujourd'hui :
sous la mutation « le verrou attend son tour au lieu de refuser »
(`l4/registry.py`, `LOCK_NB` retiré), les scènes attendaient le second
écrivain jusqu'à 30 s chacune, sans rien tuer — la mutation coûtait déjà
230,4 s sur une borne de 300 s dans l'artefact courant. Deux campagnes de C2
se sont arrêtées INDÉTERMINÉES sur elle, dont une sur une construction
**dans le même processus** que rien ne bornait (plus de 900 s).

Cette unité ferme la question pour toute la famille : une seule définition
de l'attente de verrou, bornée, qui tue et moissonne ce qui attend.

## Métrique primaire

Protège la campagne de mutations elle-même (`docs/LIVRAISON.md`) : une
mutation qui bloque rend la campagne indéterminée, et une campagne
indéterminée ne mesure rien.

## Chemin nominal

`tests/l4_verrou.py` porte les seules manières d'attendre un verrou :

- `attendre_borne` / `lancer_borne` — un processus, au plus 10 s ;
- `attendre_tous_bornes` — plusieurs processus ; aucun ne survit si l'un
  échoue ;
- `construction_bornee` — une construction dans le processus, sur un fil
  borné.

Les scènes de registre, d'enregistrement et de publication qui lancent un
second écrivain passent par `lancer_borne`. Le refus normal est immédiat —
le verrou est pris en non bloquant — et la scène reste verte.

## Chemin d'erreur

Deux branches, deux actions distinctes :

1. **Une attente dépasse sa borne** → le processus qui attend est tué et
   moissonné, la scène ÉCHOUE en disant que le verrou ATTEND au lieu d'être
   refusé : corriger le verrou, pas la scène.
2. **Une construction dans le processus ne rend pas la main** → le verrou
   tenu est libéré, l'écrivain obtenu tardivement est refermé par le fil
   lui-même, la scène échoue.

## Interruption

Un `KeyboardInterrupt` pendant une attente passe par la même moisson : aucun
processus enfant ne reste lié au verrou. Les fils de construction sont des
démons : ils ne retiennent pas la fin du processus de test.

## Reprise

Aucune reprise : ce sont des scènes. Une scène relancée repart d'un
répertoire temporaire neuf.

## Surfaces jumelles

**Fermée par cette unité** : dix attentes de verrou, écrites chacune dans
sa scène avec `subprocess.run(..., timeout=30)` ou sans borne, deviennent
une seule définition. La recopier dans une scène de plus rouvrirait la
classe de défaut.

## Doubles nécessaires

Aucun. Les seconds écrivains sont de vrais processus
(`tests/l4_second_writer.py`), les verrous de vrais `flock`.

## Bloqueur MVP contre dette

**Bloqueur** : C2 ne peut pas être mesurée par une campagne tant que ses
scènes de verrou peuvent bloquer.

**Dette nommée** : la campagne complète voit l'arbre muté par ordre de
collecte (`test_execution_core.py` et `test_execution_journal.py` insèrent
`<arbre>/src` en tête de `sys.path`), pas par construction. Hors de cette
unité, aucun chantier d'outillage n'est ouvert pour elle.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| un second écrivain est refusé, pas attendu | sous « le verrou attend son tour au lieu de refuser », `test_a_second_writer_does_not_start_even_after_several_appends`, `test_a_second_writer_is_refused_through_an_alias_to_the_same_file`, `test_the_lock_is_released_only_when_the_writer_closes`, `test_a_concurrent_reader_in_another_process_is_never_blocked`, `test_a_broken_writer_keeps_its_lock_even_when_closed`, `test_closing_that_descriptor_does_not_release_the_lock`, `test_that_writer_is_broken_and_keeps_its_lock` échouent en 10 s chacune au lieu de bloquer |
| la ligne `CARRIED` | sans elle, l'arbre de campagne n'importe pas `tests.l4_verrou` : la suite de référence n'est pas verte et la campagne refuse de commencer |

**Mesuré sur l'arbre final des deux livraisons** : la mutation du verrou,
rejouée seule sur la suite portée complète, est détectée en **113,0 s** ;
dans la campagne complète unique, en **124,7 s** (230,4 s avant), sans
descendant survivant. Contrôle ciblé : 87 mutations L4, 0 survivante.

**Aucune campagne due pour cette livraison** : aucun fichier de production
mesuré n'est modifié ; l'artefact reste mesuré sur ce code exact.

## Règle d'arrêt

L'unité s'abandonne si borner une attente exige de changer le verrou de
production, de relever `DELAI_SUITE`, ou de retirer une scène.

## Estimation, mesure et marge

| grandeur | déclaré | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 1 | 1 (`CARRIED`) | 299 sur 300 |
| `branches_non_nominales` | 2 | 2 | 6 sur 8 |
| `budget_semantique` | 2 | 1 (découpeur du gate, contenu scellé) | 1 sur 2 |
| fichiers | 8 | 8 | 4 sur 12 |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
