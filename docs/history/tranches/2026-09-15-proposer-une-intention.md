---
resultat_executable: Une intention se propose durablement avec son identité vérifiée, une seule reste vivante par stratégie et coin, et une intention consommée sans issue n'est jamais remplacée.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 280
branches_non_nominales: 7
budget_semantique: 4
---

# Tranche — Proposer et identifier une intention

*Première des deux livraisons qui ferment l'étape « Préparer et enregistrer
durablement l'accord » — lot L4a-1 de `MACHINE-V2.md` §2quater.6. Choix A de
Vincent, 2026-09-15 : fermer ce lot avant « Recevoir l'approbation
authentifiée de Vincent dans Telegram ». Aucun contact Telegram, aucun
identifiant réel, aucun appel exchange.*

## Incertitude décisionnelle réduite

**Une intention peut-elle être proposée sans effacer ce qui est en vol, et
identifiée assez précisément pour qu'un clic et un ordre la désignent sans
ambiguïté ?** Aujourd'hui rien n'écrit `proposée` : les scènes des
livraisons précédentes fabriquent la ligne à la main. Le critère d'acceptation
du lot (§2quater.6, ligne 1672) exige pourtant « aucune proposition n'efface
une intention `consommée` sans `issue` », et §2quinquies.4 pose « une seule
intention non terminale par `(strategy_id, coin)` ; une nouvelle proposition
invalide la précédente », `invalidée` écrite **avant** la nouvelle
`proposée`.

Et l'identité manque : aucun code ne vérifie que le `cloid` de la fiche est
« dérivé de l'identifiant par `client_id` » (§2quinquies.2) — alors que la
preuve de non-envoi de la consommation repose sur cette égalité ; et le
récepteur Telegram exige « le nonce d'une intention dont la ligne `proposée`
existe » et « le `message_id` enregistré à la proposition » (§2quinquies.8.3,
conditions *(iii)* et *(iv)*).

## Métrique primaire

Métrique 7 de §2quinquies (`ROADMAP-V5.2` §1.0bis) : aucune intention
augmentant le risque ne part sans fiche proposée, approuvée, publiée et
consommée — et aucune ne part sous une identité autre que celle approuvée.

## Chemin nominal

    Proposer(intentions, strategy_id=…).propose(fiche, boundary=…, message_id=…)

1. l'écrivain n'est pas brisé ; il tient le verrou exclusif
   d'`intentions.jsonl` depuis sa construction ;
2. la fiche est conforme à la liste blanche et **scellée** — son hash se
   recalcule ;
3. son `cloid` est `client_id(strategy_id, coin, boundary, "open")` —
   exactement ce que `Executor.open_position` enverra ;
4. le registre relu est intact ; ni l'`intention_id`, ni le `cloid`, ni le
   `nonce` tiré ne sont déjà utilisés ;
5. sur la clé `(strategy_id, coin)`, l'intention encore vivante — proposée,
   ni consommée, ni expirée, ni invalidée — reçoit une ligne `invalidée`
   (raison « nouvelle proposition », remplacée par la nouvelle) ;
6. la ligne `proposée` est écrite : la fiche, et ses **métadonnées de
   proposition** `strategy_id`, `nonce` et, s'il est fourni, `message_id`.

Ces métadonnées vivent **hors de la fiche et de son hash** : la fiche est
une liste blanche exacte (§2quinquies.2). `consumable` les retire nommément
avant de valider la fiche, et rien d'autre : un vrai champ de trop reste
refusé.

## Chemin d'erreur

Sept branches, sept actions distinctes :

1. **Proposition non identifiable** — fiche non conforme, non scellée,
   frontière non entière, `cloid` non dérivé → refaire la fiche ; rien
   n'est écrit.
2. **`message_id` qui n'est pas un identifiant de message** (entier
   strictement positif) → corriger l'appel ; rien n'est écrit.
3. **Registre des intentions non intact** → reprendre le registre ; on
   n'ajoute pas à une chaîne qu'on ne sait pas lire.
4. **Identité déjà utilisée** — `intention_id`, `cloid` ou `nonce` → une
   nouvelle identité ; deux intentions sous un même identifiant ne disent
   pas laquelle un clic ou un ordre désigne.
5. **Intention en vol sur la clé** — `consommée` sans `issue` → attendre
   son issue ; rien ne l'efface, rien ne la remplace.
6. **Registre incohérent sur la clé** — deux intentions vivantes, une
   `expirée` ou `invalidée` posée sur une `consommée`, une proposition sans
   `strategy_id` → escalade ; aucune écriture.
7. **L'écriture lève** — de `invalidée` ou de `proposée` → l'écrivain se
   brise et garde son verrou ; le processus s'arrête.

## Interruption

Panne entre `invalidée` et `proposée` : l'ancienne intention est invalidée,
la nouvelle n'existe pas — **rien n'est proposé**, rien ne peut être
approuvé ni consommé. Panne pendant `proposée` : fin déchirée, le registre
relu est indéterminé, toute consommation est refusée.

## Reprise

Un proposant neuf relit le registre : une `invalidée` présente rend
l'ancienne intention terminale, et la nouvelle proposition se refait sous une
nouvelle identité. **Aucune reprise automatique n'est introduite.**

## Surfaces jumelles

- **Les métadonnées de proposition** sont définies une fois
  (`proposal.METADONNEES`) et importées par `consumable` : une liste
  recopiée laisserait un jour passer une clé que la fiche refuse, ou refuser
  une clé que la proposition écrit.
- **La dérivation du `cloid`** est `execution.client_id`, importée — jamais
  recopiée : c'est l'identifiant sous lequel l'ordre partira.
- **La discipline de rupture** est celle de `HaltingWriter`, héritée.
- **Nommée, non fermée** : `Proposer` et `Consumer` sont deux écrivains
  d'`intentions.jsonl` ; le verrou exclusif interdit qu'ils vivent ensemble.
  Le runner devra les porter sous un seul verrou — checkpoint : le câblage de
  l'ordre approuvé.

## Doubles nécessaires

- **La panne entre les deux écritures** : l'`append` de l'écrivain enveloppé
  dans la scène, qui laisse passer la PREMIÈRE écriture et lève à la SECONDE,
  et rien d'autre. Le double `fsync` de `tests/l4_fs_double.py` lève à chaque
  appel : il ne sait pas viser la seconde écriture, et une écriture durable
  appelle `fsync` plus d'une fois.
- **Identifiant de message** : une valeur de doublure déclarée comme telle
  dans les scènes. Aucun vrai identifiant Telegram n'est inventé ; le vrai
  sera fourni par le récepteur.
- **Nonce** : un générateur injecté dans les scènes ; `secrets` en
  production.

## Bloqueur MVP contre dette

**Bloqueur** : l'écrivain de proposition, l'invalidation préalable, le refus
de l'intention en vol, l'identité vérifiée et enregistrée.

**Dette nommée** :
- `juger` n'exige pas encore que le `nonce` de la décision soit celui de la
  proposition — le récepteur, qui écrira la décision à partir du nonce du
  bouton, livrera cette liaison ;
- l'écriture de `expirée`, de l'issue `non_envoyée` et `indéterminée` :
  livraison suivante, « Enregistrer toutes les fins locales d'une
  intention » ;
- un seul écrivain d'intentions pour le runner : checkpoint du câblage.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une fiche scellée se propose, avec ses métadonnées, et reste consommable une fois approuvée et publiée | scène nominale bout en bout avec `juger` |
| chaque refus d'identité n'écrit rien | scènes fiche non conforme, non scellée, frontière non entière, `cloid` non dérivé, `message_id` invalide |
| identité unique | scènes `intention_id`, `cloid`, `nonce` réutilisés |
| l'intention vivante est invalidée AVANT la nouvelle | scène : `invalidée` puis `proposée`, dans cet ordre de chaîne ; l'ancienne n'est plus consommable |
| une approuvée non consommée est invalidée aussi | scène avec décision publiée sur l'ancienne |
| une intention en vol n'est jamais remplacée | scène `consommée` sans `issue` → refus, registre inchangé à l'octet |
| une intention terminale ne s'invalide pas | scènes `consommée` + `issue`, `expirée`, `invalidée` → aucune ligne `invalidée` de plus |
| la clé est `(strategy_id, coin)` | scènes autre coin, autre stratégie : rien d'invalidé |
| incohérences refusées | deux vivantes, fin posée sur une consommée, proposition sans `strategy_id` |
| panne entre les deux écritures | `fsync` qui lève à la seconde : brisé, ancienne invalidée, nouvelle absente, rien de consommable |
| un vrai champ de trop reste refusé par `juger` | scène existante, et scène avec une clé hors fiche et hors métadonnées |

Et une mutation par garde dans la campagne, qui tombe sous ces scènes.

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet de L1–L3, un changement de la
liste blanche de la fiche, un contact Telegram, un vrai identifiant, une
reprise automatique, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 260, puis **280** | 20 sur 300 | estimé ~150 `proposal.py`, ~5 `consumable.py`, ~90 mutations ; **mesuré 275** : 157, 6 et 112 |
| `branches_non_nominales` | 7 | 1 sur 8 | marge faible, publiée : sept actions correctives distinctes |
| `budget_semantique` | 4 | 2 sur 6 | ~40 000 caractères, artefact de campagne retiré par le gate |
| fichiers | 7 | 5 sur 12 | brief, marqueur, `proposal.py`, `consumable.py`, `test_l4_proposal.py`, `mutate_execution.py`, artefact |

**Recalibré 260 → 280 avant le premier push, sans comportement ajouté.**
Mesure 275 : les mutations pèsent 112 lignes et non ~90 — une par garde,
vingt et une au lieu de la quinzaine estimée (vingt sur `proposal.py`, une
sur l'exclusion nommée de `consumable.py`) — et `proposal.py` 157 lignes
au lieu de ~150. Résultat, fichiers autorisés et plafonds inchangés ;
rien n'est retiré pour faire baisser le compteur.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
