---
resultat_executable: Une intention vivante dont la fenêtre est close se constate expirée par une ligne que tout lecteur du seul registre peut redériver, et la fin d'une intention n'a plus qu'une seule dérivation.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 260
branches_non_nominales: 5
budget_semantique: 4
---

# Tranche — Expirer une intention dont la fenêtre est close

*Deuxième des trois livraisons qui ferment l'étape « Préparer et enregistrer
durablement l'accord » — lot « registre d'intentions et fiche » (L4a-1) de `MACHINE-V2.md` §2quater.6. Choix de Vincent de fermer d'abord les fins locales (choix A), 2026-09-15. Le résultat « Enregistrer toutes les fins locales d'une
intention » se découpe, sans rien retirer : ici l'expiration de fenêtre et la
dérivation unique ; ensuite les fins qui lisent le journal d'exécution —
l'expiration au redémarrage et l'issue locale d'une intention consommée.
Aucun contact Telegram, aucun appel exchange, aucun ordre.*

## Incertitude décisionnelle réduite

**Une intention dont la fenêtre est close peut-elle être déclarée expirée
d'une façon que les seuls fichiers prouvent ?** Aujourd'hui rien n'écrit
`expirée`, et « intention vivante » est dérivé une seule fois, dans la
proposition. Le critère du lot (§2quater.6, ligne 1672) exige « chaque fin
locale — expirée, invalidée, non envoyée — relue et dérivable des seuls
fichiers ». La table de §2quinquies.4 précise : `expirée`, raison `fenêtre`,
est **dérivée** — « `proposée` sans `consommée`, et `not_after` dépassé ; le
runner écrit une ligne `expirée` (raison `fenêtre`) qui **constate** le fait,
ne le crée pas » ; preuve « reproductible par tout lecteur des deux
fichiers, sur les seuls horodatages des lignes ».

## Métrique primaire

Métrique 7 de §2quinquies (`ROADMAP-V5.2` §1.0bis) : silence, erreur ou
expiration = aucun ordre (§2quinquies.1.3), et tout est conservé
(§2quinquies.1.6).

## Chemin nominal

1. **`lifecycle.fin_locale(état, intention_id)`**, pur, rend la fin :
   `vivante`, `en_vol` (consommée sans issue), `terminée` (issue, expirée,
   invalidée), `inconnue`, `illisible` ou `incohérente` — avec sa raison.
2. **`Proposer`** lit cette fin pour décider quoi invalider : il ne tient plus
   sa propre dérivation.
3. **`Expirer.expire_fenetre(intention_id, maintenant)`** : l'écrivain n'est
   pas brisé ; la fin est `vivante` ; `maintenant > not_after` ; il écrit
   `expirée` avec la raison `fenêtre`, l'instant de constat et le `not_after`
   de la proposition.
4. Relue, la ligne rend l'intention `terminée` ; `juger` la refuse déjà comme
   fin terminale.

## Chemin d'erreur

Cinq branches, cinq actions distinctes :

1. **Intention non vivante** — en vol, terminée, inconnue → rien à expirer ;
   rien n'est écrit.
2. **Fenêtre encore ouverte** (bornes incluses) ou instant incomparable →
   attendre ; une expiration ne se crée pas.
3. **Registre illisible** → le reprendre ; rien ne se constate sur un
   registre qu'on ne sait pas lire.
4. **Registre incohérent** — transition écrite deux fois, fin locale sur une
   consommée, issue sans consommation, expirée et invalidée, expiration de
   fenêtre que le registre ne prouve pas → escalade ; aucune écriture.
5. **L'écriture lève** → l'écrivain se brise et garde son verrou.

## Interruption

Panne pendant l'écriture de `expirée` : fin déchirée, registre indéterminé,
toute consommation refusée ; l'intention reste non consommée.

## Reprise

Un écrivain neuf relit le registre : une `expirée` présente rend
l'intention terminale ; absente, l'intention est encore vivante et se
constate à nouveau. Aucune reprise automatique.

## Surfaces jumelles

- **Fermée** : « la fin d'une intention » n'a plus qu'une dérivation,
  `lifecycle.fin_locale`, lue par la proposition et par l'expiration. Les
  constantes d'événement y vivent aussi.
- **Nommée, non fermée** : `juger` garde sa liste `TERMINALES` et ses propres
  décomptes de proposition ; il sera aligné sur `fin_locale` quand le
  récepteur lira la même fin — checkpoint : le récepteur Telegram.
- **Nommée, non fermée** : `Proposer`, `Consumer` et `Expirer` sont trois
  écrivains d'`intentions.jsonl` ; le runner les portera sous un seul verrou —
  checkpoint : le câblage de l'ordre approuvé.

## Doubles nécessaires

Aucun double : registres réels dans des répertoires temporaires ; l'instant
est fourni, jamais lu.

## Bloqueur MVP contre dette

**Bloqueur** : la dérivation unique, l'expiration de fenêtre constatée et
redérivable.

**Dette nommée** : l'expiration au redémarrage (référence à la ligne `block`
« reprise après arrêt » du journal de la couche d'exécution (L1)) et l'issue locale `non_envoyée` ou
`indéterminée` : livraison suivante, « Constater les fins qui lisent le
journal d'exécution ».

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une intention vivante hors fenêtre expire, et la ligne redérive | scène nominale : ligne écrite, `fin_locale` → terminée, `juger` refuse |
| une approuvée non consommée expire aussi | scène avec décision publiée |
| rien ne s'expire dans la fenêtre, bornes incluses | scènes `maintenant == not_after`, instant antérieur, instant incomparable |
| rien ne s'expire hors vivante | scènes en vol, issue, invalidée, déjà expirée, inconnue |
| chaque incohérence est nommée | scènes : doublon, fin sur consommée, issue sans consommation, expirée et invalidée, expiration non dérivable |
| un registre illisible ne s'expire pas | scène fin tronquée |
| panne d'écriture | écrivain brisé, verrou gardé |
| la proposition lit la même dérivation | les scènes de `test_l4_proposal.py`, inchangées et vertes |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de mise à plat et de sonde testnet (L1–L3), une horloge lue, un
changement de la fiche, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 240, puis **260** | 40 sur 300 | estimé ~75 `lifecycle.py`, ~55 `expiry.py`, ~30 `proposal.py`, ~80 mutations ; **mesuré 254** : 74, 61, 18 et 101 |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 4 | 2 sur 6 | ~35 000 caractères |
| fichiers | 8 | 4 sur 12 | brief, marqueur, `lifecycle.py`, `expiry.py`, `proposal.py`, `test_l4_expiry.py`, `mutate_execution.py`, artefact |

**Recalibré 240 → 260 avant le premier push, sans comportement ajouté.**
Mesure 254 : les mutations pèsent 101 lignes et non ~80 — dix-sept
nouvelles (onze sur `lifecycle.py`, six sur `expiry.py`) et trois de la
proposition réécrites sur la lecture de `fin_locale` —, `expiry.py` 61
lignes au lieu de ~55, `proposal.py` 18 au lieu de ~30. Résultat,
fichiers autorisés et plafonds inchangés ; rien n'est retiré pour faire
baisser le compteur.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
