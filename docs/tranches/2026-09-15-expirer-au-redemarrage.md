---
resultat_executable: Une intention non consommée au redémarrage se constate expirée en référence à la reprise écrite dans le journal d'exécution, que tout lecteur retrouve.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 150
branches_non_nominales: 4
budget_semantique: 3
---

# Tranche — Expirer une intention au redémarrage

*Troisième des quatre livraisons qui ferment l'étape « Préparer et enregistrer
durablement l'accord » — lot « registre d'intentions et fiche » (L4a-1) de `MACHINE-V2.md` §2quater.6. Choix de Vincent de fermer d'abord les fins locales (choix A), 2026-09-15. « Constater les fins qui lisent le journal d'exécution »
mesurait 327 lignes de production pour un plafond de 300 : elle se découpe
avant d'être scellée, sans rien retirer — ici l'expiration au redémarrage,
ensuite l'issue locale d'une intention consommée. Aucun contact Telegram,
aucun appel exchange, aucun ordre.*

## Incertitude décisionnelle réduite

**Une intention approuvée mais non consommée avant un redémarrage peut-elle
encore partir après ?** Aujourd'hui oui, tant que sa fenêtre est ouverte :
rien n'écrit l'expiration de reprise. §2quinquies.4 l'interdit : « `en_attente`
et `approuvée` non consommées → `expirée (restart)`, jamais envoyées plus
tard », la ligne référençant « la ligne `block` "reprise après arrêt" que
`Safety.recover` écrit dans le journal de la couche d'exécution (L1) ». C'était le résiduel nommé de
« Consommer un accord une seule fois ».

## Métrique primaire

Métrique 7 de §2quinquies (`ROADMAP-V5.2` §1.0bis) : jamais envoyée plus tard
après un redémarrage (§2quinquies.1.3).

## Chemin nominal

1. **`Expirer(intentions, journal_path=…).expire_restart(intention_id)`** :
   l'écrivain n'est pas brisé ; la fin est `vivante`
   (`lifecycle.fin_locale`) ;
2. le journal d'exécution est **LU, jamais réparé**, et porte au moins une
   ligne `block` « reprise après arrêt » ;
3. la ligne `expirée`, raison `restart`, référence la **dernière** — son
   numéro de ligne et son horodatage `t` — que la fenêtre soit close ou non ;
4. `fin_locale` n'admet une expiration de reprise que si elle référence une
   ligne `block` (numéro entier positif), et déclare incohérente toute raison
   d'expiration inconnue.

## Chemin d'erreur

Quatre branches, quatre actions distinctes :

1. **Intention non vivante** → rien à expirer ; rien n'est écrit.
2. **Journal d'exécution absent ou illisible** → le reprendre ; sans lui, rien
   ne prouve le redémarrage.
3. **Aucune ligne de reprise** → pas de redémarrage prouvé ; l'expiration de
   fenêtre reste possible.
4. **L'écriture lève** → l'écrivain se brise et garde son verrou.

## Interruption

Panne pendant l'écriture : fin déchirée, registre indéterminé, aucune
consommation ne suit. Le journal d'exécution n'a jamais été touché.

## Reprise

Un écrivain neuf relit : une `expirée` présente est terminale ; absente,
l'intention se constate à nouveau. Aucune reprise automatique.

## Surfaces jumelles

- **Fermée** : la raison « reprise après arrêt » est lue dans la ligne que
  `Safety.recover` écrit ; rien ne l'écrit ailleurs.
- **Fermée** : la fin d'une intention reste dérivée par `lifecycle.fin_locale`
  seule.
- **Nommée, non fermée** : quatre écrivains d'`intentions.jsonl` à terme ; un
  seul verrou pour le runner — checkpoint : le câblage de l'ordre approuvé.

## Doubles nécessaires

Aucun double : journaux écrits par le vrai `Journal`, registres réels ; les
pannes de lecture sont de vrais fichiers.

## Bloqueur MVP contre dette

**Bloqueur** : l'expiration de reprise référencée et redérivable.

**Dette nommée** : « la `proposée` précède la ligne `block` » n'est pas
vérifiable sans horloge commune aux deux fichiers — l'expiration de reprise se
constate sur les intentions encore vivantes quand le runner redémarre ;
l'issue locale d'une intention consommée : livraison suivante.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une vivante expire au redémarrage, fenêtre ouverte, en référençant la reprise | scène nominale |
| la dernière reprise est référencée | scène « deux reprises » |
| sans chemin, journal absent, illisible ou sans reprise → rien n'est écrit | quatre scènes, registre inchangé à l'octet |
| une intention consommée n'expire jamais | scène en vol |
| une expiration de reprise non dérivable est incohérente | scènes sans `block`, `ligne` 0, `ligne` booléenne, raison inconnue |
| panne d'écriture | écrivain brisé, verrou gardé |
| une fixture d'expiration porte sa raison et sa preuve | `test_l4_proposal.py` — une `expirée` sans raison serait incohérente |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de mise à plat et de sonde testnet (L1–L3), une réparation du
journal d'exécution, une horloge lue, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 150 | 150 sur 300 | ~80 `expiry.py` (réécrit autour de `_vivante` et `_ecrire`), ~12 `lifecycle.py`, ~35 mutations ; mesurées sur le contenu scellé |
| `branches_non_nominales` | 4 | 4 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | ~25 000 caractères |
| fichiers | 8 | 4 sur 12 | brief, marqueur, `lifecycle.py`, `expiry.py`, `test_l4_restart_expiry.py`, `test_l4_proposal.py`, `mutate_execution.py`, artefact |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
