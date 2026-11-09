# Experiment #3 · M1 — pression de positionnement · PROTOCOLE · GELÉ (amendé A1)

2026-08-31. Gelé au commit 4c69157 (revue Codex DOSSIER-003 : 6/6 VALID).
**Amendement A1 (même jour, PRÉ-OUTCOME — aucune issue lue) : les trois
conditions de la revue stratégique ChatGPT, 3/3 VALID, intégrées ci-dessous
(§5.3bis, §5.2). GO d'exécution acquis sous ces conditions.**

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
confirmation est postérieure au gel par construction. **Découpage temporel
exact (corrigé après revue — la collecte forward pré-gel EXISTE déjà)** :

| Zone | Bornes | Usage |
|---|---|---|
| Exploration | ≤ 2026-05-31 | étage E, tracé |
| Holdout-2 | 2026-06-01 → 2026-08-31 | **scellé, aucun usage** |
| **Zone morte** | 2026-09-01 → **T0** | **aucun usage, ni E ni C** (données existantes au gel) |
| Confirmation | **strictement > T0 = horodatage du commit de gel** | étage C uniquement |

Le risque d'overfit d'exploration est ASSUMÉ et borné par : le registre des
essais, la confirmation strictement post-T0, et le pari borné (perte max =
kill à 25 % de `C_min`).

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
   OI/funding retirées). **Définition opérationnelle de « battre », unique
   pour tout le protocole** : sur la fenêtre d'exploration COMPLÈTE
   (2024-10-29 → 2026-05-31), même univers, mêmes coûts (modèle pessimiste),
   agrégation = série journalière de portefeuille,
   `Calmar_robuste = R_an / max(Q95 bootstrap-365j du maxDD, maxDD observé)`
   calculé par bras ; le candidat bat un témoin ssi son Calmar_robuste
   dépasse celui du témoin de **plus de 0,05** (égalité ou moins = non
   battu). Un candidat qui ne bat pas ses DEUX témoins ainsi définis ne sort
   pas de l'étage E — quelle que soit sa place parmi les ≤ 20 essais.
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
2. **Regards forward : 4 au maximum, OBLIGATOIRES dès leur double condition
   atteinte** (jamais « autorisés » — pas d'arrêt optionnel après observation) :
   le regard k (k = 1..4) se déclenche quand `N_trades ≥ 40×k` **et**
   `T ≥ 8×k semaines` depuis T0 — ou, à défaut, à `T = 52 semaines` quoi
   qu'il arrive (horizon terminal). Chaque regard est journalisé dans LOOKS
   et publié. Télémétrie opérationnelle lisible en continu ; performances
   scellées entre les regards.
3. **Gates, définis aux deux bouts** :
   - **Réfutation (E3-K2)** à tout regard : borne haute 90 % bootstrap du
     SR < 0.
   - **Confirmation positive (GO micro-live)** au regard k : SR ponctuel
     ≥ 0,5 **et** borne basse 90 % > −0,5 **et** jumeau prix-seul ET T-BH
     strictement battus (au sens du §6) **et** validité/parité vertes.
   - **Ni l'un ni l'autre au regard 4 / au regard terminal** → **E3-K2′ :
     clôture, verdict « indéterminé définitif »** — pas de prolongation.
   - **Regard terminal (amendement A1, point 3)** : si à T = 52 semaines
     tous les déclencheurs k n'ont pas été atteints, il y a **UN SEUL regard
     terminal** sur l'ensemble des données post-T0 disponibles — jamais
     plusieurs « regards manquants » exécutés sur le même échantillon — puis
     GO, réfutation, ou E3-K2′.

**3bis. Comparaison aux témoins EN FORWARD — figée avant T0 (amendement A1,
point 1)** : à chaque regard k, pour chacun des deux témoins (jumeau
prix-seul, T-BH), calculés sur la MÊME fenêtre (tout le forward accumulé
T0 → regard k), même univers, même agrégation journalière, même modèle de
coûts (`pessimistic`) : **métrique = SR de la série journalière** — pas le
Calmar : sur une fenêtre forward courte, le maxDD est un épisode observé une
fois, l'argument exact qui a déplacé le Calmar de C2 vers N2 dans V5.2 —
**battu ssi `SR(candidat) − SR(témoin) > 0,10` ; égalité ou moins = non
battu.** Aucun choix après observation.

**3ter. Statut du gate GO et regards répétés — figé avant T0 (amendement A1,
point 2)** : le gate GO micro-live est **délibérément un gate ÉCONOMIQUE de
pari borné** (doctrine V5.2 §3.5/§5.5), PAS une confirmation statistique :
le franchir n'affirme aucune preuve — il autorise l'engagement de `C_min`
sous perte plafonnée (~250 $). Le candidat a jusqu'à 4 occasions de le
franchir, et ce repeated-looking est traité ainsi : **toute revendication
CONFIRMATOIRE** (échelle de capital au-delà de `C_min`, verdict N3) utilise
la borne basse 95 % de `R_an` sur données strictement post-T0 **avec α
corrigé du nombre de regards effectivement pris** (`α/m`, m ≤ 4, journalisé
dans LOOKS). Sémantique cohérente : GO = pari borné ; preuve = N3 corrigé.
4. **Micro-live** : le GO ci-dessus + les préconditions V5.2 §12.1, citées
   pour que ce document soit autonome : validité verte (permutation,
   préfixe), 14 j de parité shadow sans écart inexpliqué, 7 j testnet sans
   intervention, pre-live gate haché (retrait refusé par l'agent wallet,
   `UNKNOWN` reconstruit, redémarrage VPS avec position ouverte). Capital =
   `C_min` re-dérivé (~1 000 $ indicatif → perte max au kill = 25 % ≈
   250 $). Kills live hérités, cités : **K3** = `R_modélisé − R_réalisé`
   > 0,10R sur ≥ 60 trades sans cause corrigée (signe amendé 2026-08-31) ;
   **K4** = DD live > 25 % ; **K5** = à 12 mois, profit < opex OU ratio
   live < 0,3 OU rendement extrapolé à `C_max` < `J×V+opex` (6,2 %/an).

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

Trois bornes DISTINCTES (la revue a relevé leur conflation) : *(a)* le
seuil gelé 3b du mémo — « ≤ 3 j jusqu'au premier dataset exploitable » —
se consomme au téléchargeur + chargement features (~0,5-1 j restant sur son
décompte, actuellement 0,7 j consommé, seuil **EN COURS**, pas PASS) ;
*(b)* budget d'exploration propre à ce protocole : ≤ 2 j / ≤ 20 essais ;
*(c)* gel + mise en shadow : ≤ 0,5 j. Coût données : 0 $.
Dépense : rien sans manque documenté (plafond 100 $ intact).
**Prochain résultat décidable** : soit E3-K1 (~jour 3), soit un candidat gelé
+ shadow actif, premier regard forward à `N≥40 & T≥8 sem`.

## 8. Rôles

Builder : tout ce qui précède. Reviewer (un tour avant gel) : logique,
contamination, degrés de liberté. **Vincent : gel + prereg, et le GO
micro-live le moment venu.** Aucune autre sollicitation prévue.
