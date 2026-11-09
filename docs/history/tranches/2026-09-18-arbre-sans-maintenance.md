---
resultat_executable: L'arbre de campagne est un dépôt git sans maintenance automatique, donc son nettoyage ne court plus contre un processus détaché qui écrit dans `.git/objects`.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 10
branches_non_nominales: 1
budget_semantique: 3
base_integree: a267c82aecfa66530db1507789e18fa3084280ac
fichiers_declares: 5
---

# Tranche — Un arbre de campagne n'a rien à maintenir

*Rouge de CI rapporté par la session produit le 2026-09-18 : cinq échecs
sur le même SHA, jamais sur le même test, tous de la même classe. Le
défaut est dans le harnais de campagne, pas dans sa livraison ; je le
prends plutôt que de la laisser porter un correctif chez moi.*

## Incertitude décisionnelle réduite

**Pourquoi la suite rougit-elle en CI sans rien changer du code mesuré ?**
Cinq tentatives sur `7312c5e4` ont rendu
`OSError: [Errno 39] Directory not empty: '/tmp/…/arbre/.git/objects'`,
une fois `.git/objects/info`, sur quatre tests différents, tandis que
4 444 passaient. La cause n'est ni le diff ni un test : c'est une course.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la vitesse
d'amélioration, qu'un rouge non reproductible arrête net.

## Chemin nominal

Le dépôt jetable de l'arbre de campagne est créé avec
`maintenance.auto=false`, `gc.auto=0` et `gc.autoDetach=false`. Depuis
git 2.50, un `commit` peut lancer `git maintenance run --auto --detach`,
qui écrit dans `.git/objects` APRÈS la fin de la commande ; le nettoyage
du répertoire temporaire court alors contre ce processus. Le runner porte
git 2.55 et le déclenche ; la machine de développement, en 2.43, ne le
faisait pas — d'où un rouge qui ne se reproduisait qu'en CI.

## Chemin d'erreur

Une branche : **la création du dépôt échoue** → le harnais refuse avec la
commande fautive et son message, comme avant ce correctif.

## Interruption

Sans objet : la création du dépôt est immédiate et sans état durable.

## Reprise

La clé de reprise porte le harnais dans ses six familles : ce correctif
change ses octets, donc une campagne interrompue AVANT lui repart de zéro
en nommant la famille `harnais`. C'est le comportement voulu, pas une
régression.

## Surfaces jumelles

- la création du dépôt de campagne : `scripts/mutate_execution.py` ↔
  `docs/DEVBOX.md`, qui dit désormais pourquoi la maintenance y est
  désactivée — famille cartographiée, document nommé ici.

## Doubles nécessaires

Aucun : la scène lit la liste d'options que le harnais passe à git.

## Bloqueur MVP contre dette

**Bloqueur** : deux livraisons produit sont arrêtées par ce rouge.

**Dette nommée** : la scène observe les options passées, pas la course
elle-même — la course ne se reproduit pas à volonté, et
`ignore_cleanup_errors` masquerait le symptôme au lieu de fermer la
cause. Checkpoint : le premier run CI de la session produit, qui doit
repasser au vert sur le même contenu.

## Tests d'effet attendus

| comportement | test |
|---|---|
| aucune maintenance automatique dans l'arbre de campagne | `test_un_arbre_de_campagne_desactive_la_maintenance_automatique` |

## Estimation et marge

10 lignes de production, 5 fichiers, 3 morceaux QA. 70 tests des deux
fichiers de campagne verts sous Python 3.12 (les 17 échecs locaux de ce
Mac viennent de son Python 3.9 : `entry_points() got an unexpected
keyword argument 'group'`, hors diff).

## Règle d'arrêt

Arrêt et rapport si le rouge revient après ce correctif : la cause serait
ailleurs, et la course resterait ouverte.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`), puis le premier run
vert de la session produit sur son contenu inchangé.

## Garanties et preuves

### Un arbre de campagne ne laisse aucun processus écrire après lui
- preuve: `tests/test_mutation_frontier.py::test_un_arbre_de_campagne_desactive_la_maintenance_automatique`
- exécution: suite CI
- fichiers: `scripts/mutate_execution.py`, `docs/DEVBOX.md`
- autorité: autonome
