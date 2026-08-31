# Experiment #3 · M1 — pression de positionnement · PROTOCOLE · DRAFT

2026-08-31. Suite du GO conditionnel (faisabilité PASS, 4 seuils tenus,
coût d'acquisition 0 $). **DRAFT : un tour de revue, puis gel + prereg par
Vincent. Aucune évaluation d'issue avant gel.**

## 1. Question décisionnelle

> La pression de positionnement sur perps — encombrement de levier lisible
> dans OI, funding et prix — porte-t-elle un R directionnel exploitable sur
> Hyperliquid, net de coûts, confirmable en forward ?

Chaînon manquant attaqué (étude de fond) : passer du PHÉNOMÈNE documenté à
une CAPTURE datée — y compris trancher l'ambiguïté centrale *accompagner la
cascade vs acheter son épuisement*, qui est une question d'exploration, pas
un présupposé.

## 2. Architecture en deux étages — la leçon des kills

**Étage E (exploration, fenêtres brûlées, TRACÉE)** : développer UN candidat.
**Étage C (confirmation, forward uniquement)** : le juger, gelé, sans retouche.

Exp1/Exp2 ont montré ce que vaut un candidat figé a priori sur ce substrat :
deux kills en deux jours. M1 inverse : l'exploration précède le gel, ET la
confirmation est structurellement hors d'atteinte de l'exploration (les
données de jugement n'existent pas encore). Le risque d'overfit
d'exploration est ASSUMÉ et borné par : le registre des essais, la
confirmation forward-only, et le pari borné (perte max = kill à 25 % de
`C_min`).

## 3. Substrat et features — déclarés, tous gratuits, briques réutilisées

| Donnée | Source | Rôle mécanique | Brique (registre) |
|---|---|---|---|
| OI 5 min + ratios L/S (15 instruments pleins, 2024-10→2026-05) | archives publiques Binance (téléchargeur à écrire — le seul manque) | l'encombrement et son évolution | — (nouveau, ~0,5 j) |
| Funding horaire HL (152 instruments, 2023-05→) | notre archive | le prix payé par le côté encombré | `data/hl/funding.jsonl.gz` |
| Klines perp Binance (taker volume → **CVD**) | archives publiques | trancher cascade-vs-épuisement (flux réalisé) | `adapters/binance.py`, `compute/flow.py` |
| Prix/volume | klines Binance (exploration) ; bougies HL 4h (contrôle croisé) ; HL minute (forward) | résolution, contexte | archive exp1 + `structure.py` (profil, contexte seulement) |
| OI/mark HL minute | notre collecte forward (depuis 2026-08-31) | correspondance OI Binance↔HL + confirmation | `scripts/archive_hl.py` |

**Déclaration de substrat** (taxonomie gelée) : l'exploration vit sur données
Binance (où vivent l'OI historique et le positionnement global) — usage
EXPLORATOIRE de fenêtres brûlées, tracé ; **la confirmation et le live vivent
sur HL forward** — c'est là que l'invariant 4 (contribution d'une feature
exogène) et la transférabilité se jugent, pas avant. Exclus : options (M2),
carnet L2 (M3), tout achat (aucun manque documenté ne l'exige).

## 4. Étage E — règles d'exploration

1. **Registre des essais** (`docs/v5/M1-TRIALS.jsonl`, append-only) : chaque
   essai regardé = une ligne AVANT le regard {hypothèse de l'essai, features,
   fenêtre, ce qui invaliderait}. Les essais morts restent visibles. Aucun
   essai hors registre.
2. **Budget d'exploration : ≤ 2 jours de travail et ≤ 20 essais**, un seul
   candidat en sortie. Le candidat final est justifié par son MÉCANISME et
   son comportement à travers les essais — jamais « le meilleur des N » (le
   nombre d'essais est publié à côté du candidat : la pénalité de sélection
   est déclarée, pas cachée).
3. **Témoins présents dès l'exploration** : T-BH (panier long, code Exp2
   réutilisé) et **jumeau prix-seul** (même logique de déclenchement, features
   OI/funding retirées) — un candidat qui ne bat pas son jumeau prix-seul en
   exploration ne sort même pas de l'étage E (c'est la contribution marginale
   de l'invariant 10, appliquée AVANT le gel).
4. Outillage hérité tel quel : univers PIT, série journalière de portefeuille,
   bootstrap stationnaire, 3 modèles de fill (pessimiste décide),
   `resolve_hold`/`resolve_trade` selon la forme du candidat, une position
   par (coin, candidat).
5. **Aucune lecture au-delà de 2026-05-31.** Holdout-2 scellé.

## 5. Étage C — confirmation forward, gelée

À la sortie de E : le candidat (règles, features, paramètres, signe attendu,
témoins) est **hashé + pré-enregistré**, puis :

1. **Shadow forward sur le VPS** : signaux journalisés en temps réel, zéro
   ordre, parité signal-backtest vérifiée (l'étape G de V5.2, inchangée).
2. **Regards forward pré-calés à la double condition** (leçon de l'objection
   « calendrier ≠ verdict ») : regard k autorisé quand `N_trades ≥ 40` **et**
   `T ≥ 8 semaines` depuis le gel (puis par tranches équivalentes). Chaque
   regard journalisé dans LOOKS. Télémétrie opérationnelle (ça tourne ?)
   lisible en continu, performances scellées entre les regards.
3. **Gates au premier regard** : réfutation si borne haute 90 % du SR < 0 ;
   continuation sinon ; « indéterminé » = continuer le shadow (il ne coûte
   rien), avec la règle des re-tests héritée (2 max par tranche nouvelle).
4. **Micro-live** : conditions V5.2 §12.1 inchangées (validité verte, parité
   shadow, testnet, pre-live gate) + `R_an > 0` ponctuel ET jumeau prix-seul
   battu au même regard. Capital = `C_min` re-dérivé (~1 000 $ indicatif,
   perte max au kill 25 % = ~250 $). Échelle et K3/K4/K5 : V5.2, signes
   amendés.

## 6. Kills propres à Experiment #3

| | Condition | Quand |
|---|---|---|
| **E3-K1** | L'exploration ne produit aucun candidat battant son jumeau prix-seul ET T-BH en Calmar robuste, dans le budget (2 j / 20 essais) | fin étage E |
| **E3-K2** | Réfutation au premier regard forward (hi90 SR < 0) | étage C |
| **E3-K3/K4/K5** | Suivi/DD/économie — hérités V5.2 | live |

**E3-K1 est le STOP rapide** : coût total ~3 jours si le mécanisme ne
s'exprime pas. Un candidat mort en forward est un résultat ; le protocole ne
se modifie jamais pour le sauver (invariant 10).

## 7. Effort, coût, prochain résultat décidable

Téléchargeur Binance 0,5 j · features + exploration ≤ 2 j · gel + shadow
0,5 j → **≤ 3 j de travail** jusqu'au shadow qui tourne. Coût données : 0 $.
Dépense : rien sans manque documenté (plafond 100 $ intact).
**Prochain résultat décidable** : soit E3-K1 (~jour 3), soit un candidat gelé
+ shadow actif, premier regard forward à `N≥40 & T≥8 sem`.

## 8. Rôles

Builder : tout ce qui précède. Reviewer (un tour avant gel) : logique,
contamination, degrés de liberté. **Vincent : gel + prereg, et le GO
micro-live le moment venu.** Aucune autre sollicitation prévue.
