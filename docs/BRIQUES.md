# Registre des briques réutilisables

Règle d'origine : `REGLE-CONSERVATION-BRIQUES` (Vincent, 2026-08-31).
**Principe : l'abandon d'un candidat ou d'un produit ne décide pas du sort de
ses composants. Inactif ≠ supprimable ; conservé ≠ validé.**
Deux axes indépendants — **Usage** : actif / réserve / retiré-remplacé ·
**Qualité** : vérifié-pour-usage-défini / à-requalifier / quarantaine-défaut.
Consulter CE registre avant toute reconstruction ou achat. Protection
effective : `tests/test_briques_registry.py` (échoue sur suppression ou
déplacement non documenté ici). Version de reprise de l'inventaire : `60f7c5c`.

| Brique | Chemin | Usage | Qualité | Tests | Limites connues (visibles à la reprise) |
|---|---|---|---|---|---|
| Binance spot/perps : klines (taker vol), OI hist, funding, ratios L/S, carnet | `src/openinterests/data/adapters/binance.py` | réserve | à-requalifier | `tests/data/` | sélecteur `market` spot/fapi — le repli spot↔futures des appelants est à re-vérifier par usage ; `openInterestHist` limité ~30 j par l'API (l'historique profond passe par data.binance.vision) |
| Chaîne d'options Deribit (snapshot live) | `src/openinterests/data/adapters/deribit.py` | réserve | à-requalifier | `tests/data/` | **regex épinglée `BTC-…`** : non-BTC non parsé malgré le paramètre `currency` ; pas d'historique (snapshots live seulement, collectés depuis ~2026-07) |
| CVD / calculs de flux (taker delta, divergence spot-perp) | `src/openinterests/data/compute/flow.py` | réserve | à-requalifier | `tests/` | percentiles calibrés sur l'era v4 ; à re-dériver pour tout nouvel usage |
| Volume profile / structure (POC, VAH/VAL, spread profile) | `src/openinterests/data/compute/structure.py` | réserve | à-requalifier | `tests/` | **approximé depuis les bougies** (prix typique (h+l+c)/3, jamais du tick) ; garde `MAX_BINS_PER_CANDLE` documentée |
| Métriques options (gamma-régime, IV) | `src/openinterests/data/compute/options.py` | réserve | à-requalifier | `tests/` | signe dealers = modèle, jamais observé (réserve V5.2 §7b) |
| Assemblage d'état multi-sources | `src/openinterests/data/assemble.py` | réserve | à-requalifier | `tests/` | orienté brief v4 ; les endpoints structurés sont la partie réutilisable |
| Collecteur WS trades HL + effet | `deploy/hlflow_ws.py`, `deploy/hlflow_effect.py`, `deploy/hlflow.service` | **actif (collecte VPS)** | vérifié-pour-usage-défini (couverture mesurée, R-01 discipline) | `tests/test_hlflow_ws.py`, `tests/test_hlflow_effect.py` | échantillonnage partiel documenté ; **collecte irremplaçable — son arrêt est une escalade Vincent** |
| Positions whales HL (liquidationPx réels) | `deploy/hlpos_cron.py`, adapter `hyperliquid.py::fetch_whale_positions` | **actif (collecte VPS)** | à-requalifier | `tests/` | top-N leaderboard seulement |
| Adapter HL (candles, ctx, leaderboard) | `src/openinterests/data/adapters/hyperliquid.py` | actif (exp1 en dépend via archive) | vérifié-pour-usage-défini | `tests/` | `candleSnapshot` = fenêtre glissante ~5 000 (mesuré) |
| Archive substrat + moteur Experiment | `scripts/archive_hl.py`, `src/openinterests/research/exp1/` | **actif** | vérifié-pour-usage-défini (dorés) | `tests/test_exp1_*`, `test_exp2_golden` | voir V5.2/Exp2 |
| Autres adapters (coinbase, defillama, forexfactory, etf, yahoo) | `src/openinterests/data/adapters/` | réserve | à-requalifier | `tests/data/` | era v4 |

**Données accumulées (VPS, gitignorées — rétention explicite requise avant
toute purge)** : `hlflow_5m_*` (flux taker HL), `hlwal_*`, `hlpos_*`,
`scan_5m_*`, `archive_5m_*`, journaux `cards/metrics/…`. Sauvegarde :
branche `vps-data-backup` + workflow `backup.yml`.

**Clarification prospective du périmètre de quarantaine** (ne modifie aucune
règle gelée) : la quarantaine V5.2 restreint l'**usage décisionnel** et
l'**exécution du produit éditorial** — elle n'a jamais rendu les composants
supprimables. Trois couches distinctes : *produit* (décommissionné),
*stratégies* (closes par verdict), *briques* (conservées ici, réutilisables
sur justification). Mises en réserve réversibles : gérées par le builder sans
solliciter Vincent ; escalade uniquement pour perte irréversible, arrêt d'une
collecte irremplaçable, changement substantiel de capacité, ou dépense hors
autorisation.
