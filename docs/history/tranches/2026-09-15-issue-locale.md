---
resultat_executable: Une intention consommée reçoit une issue locale non_envoyée seulement si les quatre conditions de non-envoi tiennent, sinon indéterminée avec la condition fautive, et la ligne se redérive de ses conditions.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 230
branches_non_nominales: 4
budget_semantique: 4
---

# Tranche — Constater l'issue locale d'une intention consommée

*Quatrième et dernière des livraisons qui ferment l'étape « Préparer et
enregistrer durablement l'accord » — lot « registre d'intentions et fiche » (L4a-1) de `MACHINE-V2.md` §2quater.6.
Choix de Vincent de fermer d'abord les fins locales (choix A), 2026-09-15. Seconde moitié du découpage de « Constater les
fins qui lisent le journal d'exécution » (327 lignes pour un plafond de 300),
après « Expirer une intention au redémarrage ». Aucun contact Telegram, aucun
appel exchange, aucun ordre.*

## Incertitude décisionnelle réduite

**Peut-on écrire qu'une intention consommée n'a pas été envoyée sans rien
affirmer que les fichiers ne prouvent ?** Aujourd'hui rien n'écrit d'issue. La
table de §2quinquies.4 exige une issue locale `non_envoyée` « avec la raison et
les quatre conditions de §2quinquies.5.4 chacune notée tenue, ou
`indéterminée` quand l'une d'elles ne tient pas ». §2quinquies.5.4 : le journal de la couche d'exécution (L1) existe et se lit sans refus ; aucune fin tronquée ; il prolonge l'ancrage de
la `consommée` ; aucune ligne `target` ne porte le `cloid`. Le critère du lot
(§2quater.6, ligne 1672) exige « chaque fin locale — expirée, invalidée, non
envoyée — relue et dérivable des seuls fichiers ».

## Métrique primaire

Métrique 7 de §2quinquies (`ROADMAP-V5.2` §1.0bis) : un non-envoi jamais
affirmé sans ses quatre preuves — « aucune approbation ne résout un inconnu »
(§2quinquies.1.5).

## Chemin nominal

1. **`IssueWriter(intentions, journal_path=…).constater_non_envoi(intention_id,
   raison)`** : l'écrivain n'est pas brisé ; la raison est motivée ; la fin est
   `en_vol` — consommée sans issue ;
2. **`conditions_de_non_envoi`** calcule les quatre conditions sur le journal en
   **lecture seule**, dans l'ordre — la fin tronquée sur les octets bruts,
   jamais par `quarantine_torn_tail`, qui réécrit le journal ;
3. toutes tenues → `issue` de nature `locale`, `non_envoyée`, chaque condition
   notée `True` ; sinon `indéterminée`, la première condition fautive nommée
   (`False`), les suivantes non établies (`None`) ;
4. **`lifecycle.fin_locale`** relit : une issue locale n'est admise que si elle
   se redérive de ses conditions ; une issue d'exchange n'est pas jugée ici.

## Chemin d'erreur

Quatre branches, quatre actions distinctes :

1. **Intention hors vol** — vivante, terminée, inconnue → rien à constater ;
   rien n'est écrit.
2. **Raison vide** → motiver le non-envoi.
3. **Une condition ne tient pas** → **ce n'est pas un refus** : l'issue
   `indéterminée` est écrite ; le runner arme, sonde `orderStatus` et escalade
   (§2quinquies.5.4) — hors de ce module.
4. **L'écriture lève** → l'écrivain se brise et garde son verrou.

## Interruption

Panne pendant l'écriture : fin déchirée, registre indéterminé ; l'intention
reste consommée sans issue, donc en vol : rien ne la remplace. Le journal
d'exécution n'a jamais été touché.

## Reprise

Un écrivain neuf relit : une issue présente est terminale ; absente, les quatre
conditions se recalculent sur les mêmes fichiers. Aucune reprise automatique.

## Surfaces jumelles

- **Fermée** : les quatre conditions sont nommées une fois
  (`lifecycle.CONDITIONS`), calculées par l'écrivain, relues par la dérivation.
- **Nommée, non fermée** : la fin tronquée se constate ici sur les octets bruts,
  comme dans la consommation, et non par `quarantine_torn_tail` qui réécrit —
  deux lectures de la même règle, dont aucune ne répare.
- **Nommée, non fermée** : quatre écrivains d'`intentions.jsonl` ; un seul
  verrou pour le runner — checkpoint : le câblage de l'ordre approuvé.

## Doubles nécessaires

Aucun double : journaux écrits par le vrai `Journal`, registres réels ; les
pannes de lecture sont de vrais fichiers absents, tronqués ou illisibles.

## Bloqueur MVP contre dette

**Bloqueur** : l'issue locale prouvée ou indéterminée, et sa relecture.

**Dette nommée** : l'issue d'**exchange** (recopie de l'état du `cloid` dans la couche d'exécution (L1)) et
l'armement sur `indéterminée` : câblage de l'ordre approuvé.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| les quatre tiennent → `non_envoyée`, toutes notées | scène nominale, journal prolongé de lignes étrangères |
| chaque condition fautive → `indéterminée`, nommée, suivantes non établies | scènes journal absent, ligne illisible, fin tronquée complète, ancrage non prolongé, `target` du `cloid` |
| le journal n'est jamais réparé | octets du journal identiques après chaque issue |
| hors vol → aucune issue | scènes vivante, terminée, inconnue |
| raison vide refusée | scène |
| issue locale non dérivable → incohérente | scènes condition fausse, sans condition, condition tenue, conditions incomplètes, issue inconnue |
| une issue d'exchange n'est pas jugée ici | scène |
| panne d'écriture | écrivain brisé, verrou gardé |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de mise à plat et de sonde testnet (L1–L3), une réparation du
journal, un armement ou un appel exchange, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 230 | 70 sur 300 | ~111 `local_issue.py`, ~25 `lifecycle.py`, ~70 mutations ; mesurées sur le contenu scellé |
| `branches_non_nominales` | 4 | 4 sur 8 | — |
| `budget_semantique` | 4 | 2 sur 6 | ~35 000 caractères |
| fichiers | 7 | 5 sur 12 | brief, marqueur, `lifecycle.py`, `local_issue.py`, `test_l4_local_issue.py`, `mutate_execution.py`, artefact |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
