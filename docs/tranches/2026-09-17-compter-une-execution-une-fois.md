---
resultat_executable: Le bloc de clôture compte chaque exécution réelle de job une seule fois, y compris après une relance des seuls jobs échoués, et une PR fermée sans merge n'est jamais rendue comme permise ni clôturée avec succès.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 30
branches_non_nominales: 1
budget_semantique: 3
---

# Tranche — Compter une exécution une seule fois

*GO Vincent 2026-09-17, correctif étroit après « Reprendre exactement une
campagne interrompue » (#497). Base réelle : `829c757`. Autorisation
explicite de modifier `scripts/cloture_livraison.py` (exclu du merge
autonome), ses tests, ce brief et le marqueur.*

## Incertitude décisionnelle réduite

**Les minutes du bloc de clôture sont-elles justes ?** Non après une
relance ciblée : le bloc de #497 affiche 17,52 min pour 11,47 réelles. Et
une PR fermée sans merge sort en `0`, comme un succès.

## Métrique primaire

Aucune métrique de la machine : l'exactitude du coût réel publié à la
clôture, dont dépend la clause de réévaluation des seuils.

## Chemin nominal

Après `gh run rerun --failed`, GitHub relisté, dans la nouvelle tentative,
le job réussi qu'il n'a pas relancé : **autre identifiant, même
exécution** — même run, même nom, même runner, même début, même fin
(constaté sur le run `35154311501` : le relisté est même créé après le
début de l'exécution qu'il représente). `cout()` identifie une exécution
par ces cinq valeurs ; une exécution déjà vue est gardée dans la liste,
marquée `reutilise`, et n'entre ni dans les minutes ni dans les appels —
son journal n'est pas relu. Un job réellement réexécuté a un autre début,
ou un autre runner : chacune de ses exécutions compte. Sans relance, rien
ne change.

Une PR ni ouverte ni mergée porte le motif « PR non mergée et non
ouverte » : `merge_autonome.permis` est faux et la sortie vaut `1`.

## Chemin d'erreur

Une seule branche : **PR fermée sans merge, ou état inconnu** → sortie `1`,
motif nommé. Geste : rien à clôturer ; ne pas déposer ce bloc comme une
clôture réussie.

## Interruption

Programme en lecture seule, sans état : rien à défaire.

## Reprise

Relancer le programme relit GitHub et redonne le même bloc.

## Surfaces jumelles

- **Minutes et appels** : les deux sommes lisent la même liste des
  exécutions non réutilisées — un job de gate réutilisé n'est ni relu ni
  recompté.
- **L'ancien bloc de #497** : jamais corrigé à la main. Un nouveau bloc,
  produit par le programme corrigé, est déposé après le merge ; l'ancien
  commentaire reçoit seulement une mention « supersédé » qui pointe vers
  lui.

## Doubles nécessaires

La doublure stricte existante, étendue pour servir plusieurs SHA, plusieurs
runs et plusieurs journaux ; un journal non déclaré fait toujours échouer
la scène, ce qui prouve qu'un gate réutilisé n'est pas relu.

## Bloqueur MVP contre dette

**Bloqueur** : un coût faux publié comme autoritatif, et un faux succès.

**Hors périmètre, inchangé** : délai des appels à GitHub, emplacement du
journal de reprise, règles de merge hors PR fermée.

## Tests d'effet attendus

| garantie | scène |
|---|---|
| sans relance, rien n'est marqué ni écarté | `test_sans_relance_chaque_job_compte_et_aucun_n_est_reutilise` |
| job réussi relisté après relance ciblée : compté une fois | `test_un_job_reussi_reliste_apres_relance_ciblee_ne_compte_qu_une_fois` |
| gate réussi réutilisé : ni relu ni recompté | `test_un_gate_reussi_reutilise_n_est_ni_relu_ni_recompte` |
| exécution réelle de plus (autres heures, autre runner, autre job) : comptée | `test_une_execution_reelle_de_plus_compte_chaque_fois` ×3 |
| mêmes heures dans deux runs : deux exécutions | `test_une_meme_heure_dans_deux_runs_differents_compte_deux_fois` |
| sans heures, jamais fusionnés ; total inconnu | `test_des_jobs_sans_heure_ne_sont_jamais_fusionnes` |
| forme de #497 (durées et horodatages servis par GitHub) : 11,47 min, 15 appels | `test_la_forme_de_497_sur_deux_sha_rend_11_47` |
| PR fermée ou d'état inconnu : sortie `1`, avec ou sans tête | `test_une_pr_fermee_sans_merge_n_est_jamais_un_succes` ×2 |

**Sur les données GitHub réelles**, avant le push : #496 inchangée —
15,28 min, 9 appels, aucun job réutilisé ; #497 ramenée de **17,52 à
11,47 min**, 15 appels, un job `tests` marqué réutilisé.

**Passe de mutations manuelles** : douze défauts injectés (marquage coupé,
marquage sans garde d'heure, exécution non mémorisée, run, runner ou nom
retirés de l'identité, gate réutilisé relu, sommes sur la liste brute,
refus de la PR fermée coupé, sortie `0` sur refus) — **douze tués**.

## Round correctif — constat du gate

Run `35186937696`, tête `a00cdf5` : `tests` vert, gate PASS 2/2, avec un
constat non bloquant et juste : une PR fermée sans merge portait
`rejoue_apres_merge: true`, le fait « mergée » étant tenu à deux endroits
et mis à jour à un seul. Le drapeau se lit désormais sur l'état `MERGED`,
et la scène de la PR fermée l'affirme faux.

## Règle d'arrêt

L'unité s'abandonne si elle exige de toucher un autre fichier que le
programme, ses tests, ce brief et le marqueur, une règle de merge autre que
la PR fermée, un workflow, ou une valeur propre à une PR dans le code.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 30 | 270 sous la cible | mesurée : 30 (31 avant condensation d'un commentaire ; brief écrit après le code, estimation d'une unité trop basse) |
| `branches_non_nominales` | 1 | 7 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | à mesurer par le contrôle |
| fichiers | 4 | 8 sur 12 | programme, tests, brief, marqueur |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
par le bloc de `scripts/cloture_livraison.py`.
