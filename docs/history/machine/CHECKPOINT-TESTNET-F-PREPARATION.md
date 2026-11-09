# Checkpoint Testnet sur `F` — préparation (2026-10-21)

*Préparation seulement. Ce document propose les sept entrées du Skill `checkpoint` et l'état des preuves ; il ne
vaut ni GO de déploiement, ni GO de campagne, ni GO de machine éphémère, ni GO de capital. Autorité : le plan
`docs/machine/MAINNET-READINESS-PLAN.md` (révision 4), §4 (provenance et report), §5 (scénarios), §7 (dossier),
§8 (ordre et autorisations).*

## 1 · Les sept entrées proposées

| # | Entrée | Proposition |
|---|---|---|
| 1 | Plan externe autorisé | `docs/machine/MAINNET-READINESS-PLAN.md` §5 (V1 – V13), et ce document pour l'état des preuves |
| 2 | Commit épinglé | `35641282f82d82425bf35c48897fb43d0cc258cd` (`main` après #1090 ; code identique à `04aea140`, #1089) — à relire au moment du GO : toute tête plus récente se re-propose |
| 3 | Réseau | Testnet (`OI_NETWORK=testnet`, les douze unités) |
| 4 | Compte public | `0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7` (lu dans le GO en cours et l'état du négociant) |
| 5 | Clé qualifiée | la clé d'agent du service `openinterests-momentum-trader`, jamais la clé maître : rôle `agent` relu sur l'exchange, porte de retrait `refused_permission` relue à l'ouverture, comme au checkpoint du 2026-10-20 |
| 6 | Scénarios déclarés | V1 – V13 (§3 ci-dessous), chacun nommé, aucun trade forcé, un événement absent rapporté non exercé |
| 7 | Bornes et arrêts | fenêtre de sept jours au plus depuis le GO ; tailles par le Profil (aucun montant fixe) ; arrêt sur tout état `UNKNOWN` ou marché indéterminé, jamais lu `FLAT` ; arrêt si l'épreuve du stop attaché échoue (V8 – V9), sans repli automatique, puis décision de Vincent (§8) ; retour arrière par le répertoire du checkpoint |

Le déploiement de `F` ré-épingle la campagne : le GO en cours (`gestures-exits-testnet-2026-10-20`, sur
`500daee7`, jusqu'au 2026-10-27 08:36:44 UTC) est archivé comme les précédents ; un GO prolongé ou distinct
couvre V8 – V13 (§5 du plan).

## 2 · Ce que la campagne en cours a exercé sur `E` (relu le 2026-10-21, lecture seule)

Journal et registre des trades du négociant Testnet, depuis l'ouverture du 2026-10-20 08:36 UTC :

| Heure (UTC) | Fait | Code d'alors | Scénario |
|---|---|---|---|
| 08:37 | campagne ouverte (GO Vincent) | `9ead07a7` | — |
| 09:04 | BNB Long 0,199 à 729,09, stop 705,18 posé, Target posée (« Expansion after compression · Long », entrée 4h) | `9ead07a7` | aucun (l'entrée 4h n'est pas V6) |
| 10:42 | campagne ré-épinglée | `500daee7` | — |
| 10:43 – 10:44 | mesure P1 sans remplissage (ETH, GTC loin du prix, relu puis annulé) | `500daee7` | mesure P1 |
| 12:02 | sortie par l'invalidation de la thèse (règle « broken high » 4h, 730,51) : close reduce-only rempli, « Closed · Thesis exit », net −0,01 $ | `500daee7` | **V5** |

Aucun Move stop, Move Target, Reduce ou Close par Vincent ; aucune entrée 1H ; aucune sortie à la Target. Le compte
est à plat depuis 12:02 (état du négociant : aucun marché occupé).

## 3 · La règle de report de `E` à `F` (§4 du plan)

**Dans l'empreinte du chemin d'ordre** (`campaign.modules_digest()`, 186 fichiers sur `E`, 187 sur `F`),
29 fichiers diffèrent, dont `momentum_breakout/trader.py`, `testnet.py`, `quotes.py`, `web_decide.py`,
`machine/l4/approved_order.py`, `reponse.py`, `service.py`, `strategies/engine.py`, `arming.py`, et le nouveau
`momentum_breakout/prepared.py`. **Hors de l'empreinte**, `market.py`, `pages.py`, `trades.py` et `web.py` ont
changé.

**Conséquence** : le négociant, qui exerce chaque scénario, a changé. **Aucune preuve obtenue sur `E` ne se reporte
sur `F`** — pas même V5 de 12:02, qui garde sa provenance (`500daee7`) et reste au dossier comme preuve de son code.
Sur `F`, chaque scénario se joue (ou se rapporte non exercé) avec son SHA.

| Scénario | Sur `E` | Sur `F` | Dépend |
|---|---|---|---|
| V1 Move stop, resserré | non exercé | à jouer | geste de Vincent |
| V2 Move Target | non exercé | à jouer | geste de Vincent |
| V3 Reduce 25 % | non exercé | à jouer | geste de Vincent |
| V4 Close | non exercé | à jouer | geste de Vincent |
| V5 Sortie par la thèse | **exercé** (`500daee7`, 12:02) | à rejouer | marché |
| V6 Entrée sur une unité 1H | non exercé | à jouer | marché, une version 1H active |
| V7 Sortie à la Target | non exercé | utile, non exigée | marché |
| V8 Limite qui repose, Long et Short | — (M3) | à jouer | Approve et Confirm de Vincent |
| V9 Fill d'un ordre au carnet, partiel ou complet | — | à jouer ; mesure du délai fill → stop et de la pose de l'enfant au fill complet | marché |
| V10 Entrée après le déclencheur | — | à jouer | marché, jamais forcé |
| V11 Close ou stop avec un reliquat vivant | — | à jouer | geste ou marché |
| V12 Redémarrage du négociant avec un ordre au carnet | — | à jouer | un redémarrage pendant la fenêtre |
| V13 Cassure puis retest, limite posée après le déclencheur | — | à jouer, Long et Short | marché, jamais forcé |

Une version qui porte un niveau identifiable (révision 4) peut jouer V10 ou V13, sans scénario ajouté.

## 4 · Les preuves, distinctes, et la ligne d'arrêt

- **Le catalogue de mutations réancré** (`check_anchors()` vide sur `F` : 1 113 mutations, dont 140 du chemin
  d'ordre) garantit que la campagne reste rejouable sur ce code. **Ce n'est pas la campagne complète de mutations**
  (§6), qui reste à faire sur `F`, sur la machine éphémère, sous le GO de Vincent.
- **La ligne d'arrêt** reste le 2026-11-10, et la règle du plan s'applique telle qu'écrite (§3 et §8) : si elle est
  atteinte, l'extension « niveaux identifiables » est retirée la première, jamais P5 ni les preuves finales, jusqu'à
  une décision explicite de Vincent.

## 5 · Le dossier final (§7 du plan), état des pièces

| Pièce | État au 2026-10-21 |
|---|---|
| 1. Contrat de capital R5 (A1), hashé dans `docs/v5/FREEZE.json` | **attend la décision de Vincent** (`docs/CONTRAT-CAPITAL.md` inchangé, sha256 `44fa3dfe…`) |
| 2. Rapport de mutations sur `F` | à faire : GO machine éphémère |
| 3a. Bilan de la campagne close (2026-10-18) | fait (#1043), garde ses commits |
| 3b. Rapport de la validation ciblée (`campaign_review.py`) | à produire après V1 – V13 sur `F` |
| 3c. Règle de report `E` → `F` par l'empreinte | faite ci-dessus : rien ne se reporte |
| 4. État Mainnet relu, sans clé (compte, agent `0x7f13…d941` et sa validité, clé d'exécution ≠ clé maître) | à relire au moment du dossier |
| 5. Revue indépendante de `F` et du dossier | après les pièces 1 – 4 |
| 6. GO de capital, puis `/checkpoint` Mainnet | Vincent |

Les écrans Mainnet (libellés du réseau) se valident sur captures avant le dossier (§8).
