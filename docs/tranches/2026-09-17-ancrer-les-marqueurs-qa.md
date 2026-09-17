---
resultat_executable: `scripts/cloture_livraison.py` ne reconnaît `QA-APPELS:` et `QA:` qu'en tête du message utile d'une ligne de journal, après son horodatage, et recompte la clôture réelle de #507 à six appels.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 10
branches_non_nominales: 1
budget_semantique: 3
base_integree: 5375d2adb1915db95882f17a6ed7d692f3c5182f
fichiers_declares: 5
---

# Tranche — Ancrer les marqueurs QA lus par la clôture

*GO Vincent 2026-09-17 pour une livraison corrective étroite du parseur de
clôture, après le merge de « Reprendre une abstention QA » (#507,
`d96b44f`). Aucun autre chantier workflow. `scripts/cloture_livraison.py`
et ses tests sont exclus du merge autonome : le merge attend Vincent.*

## Incertitude décisionnelle réduite

**La clôture de #507 peut-elle être rendue ?** Non : `cloture_livraison.py
507` sort en ignorance. Dans le journal du job `105240949685` (`623cd4f`),
la ligne 83 est une phrase du relecteur qui cite « writes QA-APPELS: n ...
just before its QA: line » ; les motifs `(?:^|\s)QA-APPELS:` et
`(?:^|\s)QA: ` la prennent pour deux marqueurs.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la livraison rend
de nouveau mesurable le coût réel d'une livraison (appels au modèle).

## Chemin nominal

Un seul préfixe, `PREFIXE` : l'horodatage d'une ligne de journal GitHub,
facultatif. `LIGNE_QA` et `APPELS` exigent le marqueur immédiatement
après lui, en début de ligne. Le reste d'`appels_du_gate` est inchangé.

## Chemin d'erreur

Une branche, inchangée : une valeur nouvelle absente, multiple, invalide,
mal placée ou contradictoire reste une ignorance. Ce que la livraison
retire, c'est la fausse multiplicité créée par une citation.

## Interruption

Programme en lecture seule : un arrêt ne laisse rien.

## Reprise

Relancer `python3 scripts/cloture_livraison.py <pr>`.

## Surfaces jumelles

- le format des marqueurs : écrit par `analysis/qa.py` (`_terminer`), lu
  par `scripts/cloture_livraison.py`, décrit dans `docs/LIVRAISON.md`
  (« Ce qui reste vrai de la mécanique CI », `appels_modele`) — le document
  dit désormais que les marqueurs ne se lisent qu'en tête du message utile ;
- les journaux de test fabriqués de `tests/test_cloture_livraison.py`
  portent un vrai horodatage GitHub au lieu du préfixe `x ` : même
  population, même sens.

## Doubles nécessaires

La doublure stricte existante de GitHub, servant des extraits RÉELS des
journaux des trois jobs `qa / qa` de #507, recopiés à l'octet.

## Bloqueur MVP contre dette

**Bloqueur** : le bloc `cloture/1` de #507 ne peut pas être déposé.

**Dette** : les trois dettes non bloquantes consignées dans la clôture de
#507 restent ouvertes, hors de ce correctif étroit.

## Tests d'effet attendus

| comportement | test |
|---|---|
| marqueurs réels reconnus, citation réelle ignorée | `test_les_marqueurs_reels_sont_reconnus_et_les_citations_ignorees` |
| compteur, verdict, ou les deux cités dans une phrase | `test_une_citation_n_est_jamais_un_marqueur` |
| ancien journal compatible | `test_un_ancien_journal_garde_son_decompte_meme_avec_une_citation` |
| clôture réelle de #507 | `test_la_cloture_reelle_de_507_compte_six_appels` |

Six scènes rouges avant le correctif. Vérification réelle, en lecture
seule, avec le programme de cette branche : `cloture_livraison.py 507`
rend le bloc, `appels_modele = 6` (1 + 2 + 3) ; les clôtures de #503,
#505 et #506 se rendent toujours.

## Estimation et marge

10 lignes de production déclarées ; 5 fichiers ; 3 morceaux QA. Marge large
sous la cible de 300.

**Intégration de `main` après STOP de Vincent (2026-09-17)** : la tête
`018e572`, verte, était devenue `CONFLICTING / DIRTY` après le merge de
« Juger un run du canary » (#509, `a7e0f76`). Intégration par fusion, sans
réécriture : seul `deploy/.qa` était en conflit, résolu sur la valeur de
`main` puis renouvelé dans le commit de soumission postérieur ; le
correctif du parseur, ses tests et `docs/LIVRAISON.md` sont inchangés.

**Seconde et dernière intégration (GO Vincent, 2026-09-17)** : `7da8028`,
verte, redevenue `CONFLICTING` après « Préparer et ouvrir un run du
canary » (#511, `5375d2a`). Merges produit suspendus le temps de la
clôture ; même intégration, seul `deploy/.qa` en conflit, correctif
inchangé.

## Règle d'arrêt

Arrêt et rapport si l'ancrage exige de toucher le gate ou le format de ses
lignes ; ou au second blocage de la même famille.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`) ; puis le bloc définitif
de #507, son commentaire provisoire marqué supersédé.

## Garanties et preuves

### Une citation n'est jamais un marqueur, et un marqueur réel est lu
- preuve: `tests/test_cloture_livraison.py::test_les_marqueurs_reels_sont_reconnus_et_les_citations_ignorees`, `tests/test_cloture_livraison.py::test_une_citation_n_est_jamais_un_marqueur`, `tests/test_cloture_livraison.py::test_un_ancien_journal_garde_son_decompte_meme_avec_une_citation`
- exécution: suite CI
- fichiers: `scripts/cloture_livraison.py`, `tests/test_cloture_livraison.py`
- autorité: Vincent

### La clôture réelle de #507 compte six appels
- preuve: `tests/test_cloture_livraison.py::test_la_cloture_reelle_de_507_compte_six_appels`
- exécution: suite CI
- fichiers: `scripts/cloture_livraison.py`, `tests/test_cloture_livraison.py`
- autorité: Vincent
