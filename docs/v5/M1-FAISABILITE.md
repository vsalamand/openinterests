# M1 · Contrôle de faisabilité contre les seuils pré-déclarés

Ouvert 2026-08-31 sur GO conditionnel de Vincent (plafond données : 100 $,
dépensé à ce jour : **0 $**). Document vivant jusqu'au verdict
faisable/renversé. Décompte d'effort (seuil ≤ 3 j) : **~0,5 j consommé**.

| Seuil pré-déclaré | Verdict | Preuve |
|---|---|---|
| **1a. Funding continu ≥ 15 instruments** (2024-10-29 → 2026-05-31) | **PASS — 152 instruments à ≥ 99 %** | Notre propre archive (`data/hl/funding.jsonl.gz`), zéro coût |
| **1b. OI continu ≥ 15 instruments** | **PASS — 15 instruments à 100 %** (+ 7 partiels depuis leur listing) | **Binance archives publiques, gratuit** (proposition de Vincent, vérifiée) : listing réel S3, fenêtre 2024-10-29 → 2026-05-31, 580/580 jours pour 15 des instruments de l'univers HL ; champs vérifiés sur fichier réel (2024-11-05) : `sum_open_interest`, `sum_open_interest_value`, ratios long/short top-traders et takers, **pas 5 min mais un point/5 min sur 288 lignes/jour** |
| **2. Marge fraîcheur/demi-vie ≥ 10×** | **PASS — marge ≥ 60×** | Benchmark réel : `metaAndAssetCtxs` = 0,33 s médian pour les 233 instruments en un appel → cadence minute triviale vs demi-vie ≥ 1 h |
| **3a. Coût récurrent ≤ 250 $/an** | **PASS — coût d'acquisition : 0 $** (Binance gratuit ; Tardis hors seuils : Solo 700 $/mois, one-off min 300 $ ; **S3 HL : DIFFÉRÉ-OPTIONNEL**, plafond 100 $ autorisé mais NON consommé) | tardis.dev, data.binance.vision |
| **3b. Effort ≤ 3 j jusqu'au premier dataset exploitable** | EN COURS (0,5 j) | ce document |

## VERDICT DE FAISABILITÉ : **PASS sur 1a, 1b, 2, 3a — 3b EN DÉCOMPTE** (2026-08-31, précision après revue DOSSIER-003 : un seuil en cours ne se déclare pas PASS)

Les quatre seuils vérifiables tiennent, à coût d'acquisition **nul** ; le
seuil d'effort 3b (≤ 3 j jusqu'au premier dataset exploitable) reste en
décompte (0,7 j consommé) et se solde au téléchargeur — la proposition de
Vincent (OI Binance gratuit) a remplacé la voie S3 :

**Substrat d'exploration M1** = OI + ratios Binance (5 min, 15 instruments
pleins + 7 partiels, 2024-10→2026-05) + funding HL (notre archive, 152
instruments) + forward HL minute (notre collecte).

**Caveats déclarés, tous testables** : *(i)* l'OI Binance est une feature
EXOGÈNE mesurant le positionnement global — l'invariant 4 de V5.2 exige que
sa contribution marginale soit démontrée, et la correspondance OI
Binance ↔ OI HL sera mesurable contre notre collecte forward ; *(ii)* les
natifs HL (HYPE partiel, PONS absent…) ne sont couverts que depuis leur
listing Binance ou pas du tout ; *(iii)* fenêtres 2023+ Binance = brûlées
pour la confirmation (exploration tracée seulement, comme tout le reste).

**AWS : plus nécessaire — DIFFÉRÉ-OPTIONNEL.** Ne redevient utile que si la
divergence OI HL-spécifique se révèle matérielle, ou si un candidat exige
les natifs HL. Le plafond 100 $ reste autorisé, dépensé : 0 $.

## Prochaine étape (déterminée par le mémo)

Faisabilité PASS → **rédaction du protocole M1** : exploration tracée
(registre des essais) sur le substrat ci-dessus, confirmation forward,
témoins, budget de regards — un tour de revue, gel, exécution.

## Ce qui renverse (rappel des conditions gelées)

Couverture OI < 15 instruments continus → M1 s'affaiblit (bascule non
automatique — M2 exigerait sa propre justification) · coût S3 > plafond ET
Tardis hors seuils → M1 inaccessible à nos moyens · effort > 3 j → idem.
