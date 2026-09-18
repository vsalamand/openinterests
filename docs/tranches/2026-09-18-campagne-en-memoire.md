---
resultat_executable: Une campagne de la session réutilisable travaille en mémoire et rend l'échec de sa commande, même caché derrière un tuyau.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 13
branches_non_nominales: 1
budget_semantique: 3
base_integree: 129f1b5dd8d359ec5af5b93fa4e4938f829b6045
fichiers_declares: 5
---

# Tranche — La campagne travaille en mémoire, et son échec se voit

*Deux défauts trouvés par la PREMIÈRE utilisation réelle de la session
réutilisable (#520), rapportés par la session produit le 2026-09-18 avec
leurs mesures. Aucun ne se voyait sur les doublures : l'un est une
propriété du disque de la machine, l'autre du shell distant.*

## Incertitude décisionnelle réduite

**La session réutilisable est-elle utilisable ?** Non, en l'état : la
première campagne réelle a rendu `[13/793 · écoulé 5m56 · reste ~356m03
estimé]` — cinq mutants par 90 s, contre 781 mutations en 1 575 s la
veille sans la session. Et une campagne **morte** sur interruption a été
enregistrée `succes`.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la vitesse
d'amélioration, qu'une campagne neuf fois plus lente annulait, et
l'honnêteté du registre.

## Chemin nominal

1. Le `TMPDIR` d'une campagne devient `/tmp/oi-campagne-<nom>`, sur le
   **tmpfs**, créé et supprimé par campagne. Le disque du serveur est un
   volume réseau : `docs/DEVBOX.md` disait déjà qu'une campagne y « attend
   ses écritures et tourne douze fois plus lentement » — l'isolation
   déplaçait le travail sur le mauvais disque.
2. Le script distant tourne en **`set -eo pipefail`** : sans lui, un
   `| tee | tail` chez l'appelant ne rend que le statut du dernier maillon.
3. `up` annonce son échéance en **UTC**, à côté des horodatages qui le sont.

## Chemin d'erreur

Une branche : **la commande de campagne échoue, tuyau compris** → l'issue
la nomme (`echec`, composée avec les autres causes), et la campagne rend
un code non nul.

## Interruption

Inchangée : le piège relâche le registre et tue le battement. Le `TMPDIR`
en mémoire disparaît avec la machine, comme le reste.

## Reprise

Inchangée. Le journal de reprise vit hors du `TMPDIR`, dans le cache de
l'utilisateur : le déplacer en mémoire ne le touche pas.

## Surfaces jumelles

- l'emplacement du travail temporaire et le mode du shell distant :
  `scripts/devbox/oi-dev.sh` ↔ `docs/DEVBOX.md`, document nommé ici ;
- les deux pièges d'usage constatés (sortie tamponnée sous `tee`, `pkill
  -f` qui tue son propre shell) sont écrits dans `docs/DEVBOX.md`, pas
  dans un message d'échange.

## Doubles nécessaires

Le plateau existant. La preuve du `pipefail` **rejoue le script émis** avec
une commande qui meurt dans un tuyau : elle observe l'effet de l'option,
pas sa présence.

## Bloqueur MVP contre dette

**Bloqueur** : la session réutilisable est inutilisable pour une campagne
de mutations tant que son `TMPDIR` est sur le disque réseau.

**Dette nommée** : le clone de campagne reste sur le disque du serveur —
il est lu, pas écrit, et la mesure ne l'incrimine pas ; checkpoint : la
première campagne dont la cadence resterait anormale avec le `TMPDIR` en
mémoire.

## Tests d'effet attendus

| comportement | test |
|---|---|
| `TMPDIR` en mémoire, purgé par campagne | `test_une_campagne_place_son_tmpdir_en_memoire` |
| un tuyau ne masque plus la mort de la commande | `test_un_tuyau_dans_la_commande_ne_masque_pas_son_echec` |
| l'arbre neuf et le `TMPDIR` propre restent vrais | `test_chaque_campagne_recoit_un_arbre_neuf_et_un_tmpdir_propre` |

## Estimation et marge

13 lignes de production, 5 fichiers, 3 morceaux QA déclarés. 83 scènes
devbox vertes, trois exécutions sans variation.

## Règle d'arrêt

Arrêt et rapport si la cadence réelle reste anormale avec le `TMPDIR` en
mémoire : la cause serait ailleurs, et ce correctif ne la fermerait pas.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`), puis la cadence réelle
mesurée par la session produit sur sa campagne suivante.

## Garanties et preuves

### Une campagne travaille en mémoire, et son temporaire ne survit pas
- preuve: `tests/test_devbox_campagne.py::test_une_campagne_place_son_tmpdir_en_memoire`, `tests/test_devbox_campagne.py::test_chaque_campagne_recoit_un_arbre_neuf_et_un_tmpdir_propre`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `docs/DEVBOX.md`
- autorité: autonome

### Un tuyau ne fait plus mentir le registre
- preuve: `tests/test_devbox_campagne.py::test_un_tuyau_dans_la_commande_ne_masque_pas_son_echec`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `tests/test_devbox_campagne.py`
- autorité: autonome
