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

| Simulation / P&L (recherche) | `src/openinterests/research/exp1/engine.py` (`resolve_trade`, `resolve_hold`), `src/openinterests/research/exp1/stats.py` | **actif** | vérifié (dorés) | `tests/test_exp*_golden.py` | réutilisable tel quel ; les POLITIQUES (stops, targets, sizing) sont propres à chaque protocole — jamais reconduites |
| Simulation legacy (fills, gestion) | `analysis/paper_executor.py`, `analysis/management_replay.py`, `src/…/intraday/replay.py` | réserve | à-requalifier | `tests/` | modèles v4 (touch-fill, FRICTION_R plat) : **seuils et modèles d'exécution NON reconductibles** — la mécanique de replay l'est |
| **Moteur d'ordres LIVE** | — | **N'EXISTE PAS** | — | — | jamais construit (étape F jamais atteinte, Exp1/2/3). Les simulateurs ci-dessus n'en tiennent pas lieu — distinction exigée par la règle de conservation |
| Univers historique point-in-time | `src/openinterests/research/exp1/universe.py` (spec V5.2 §7) | **actif** | vérifié (3 tests bloquants) | `tests/test_exp1_universe.py` | critère top-N relatif réutilisable ; `N=25` est un choix de protocole, pas une constante de brique |
| Qualité / intégrité des données | `scripts/archive_hl.py verify`, discipline de couverture `src/openinterests/intraday/hlflow.py`, `deploy/smoke.py` | actif / réserve | vérifié pour l'archive ; smoke = à-requalifier (orienté v4) | `tests/` | le pattern « couverture mesurée, champ absent plutôt que faux » (R-01) est la partie réutilisable |
| Portefeuille / capital simulés | `src/openinterests/equity.py`, `src/openinterests/intraday/book.py` | réserve | à-requalifier | `tests/test_intraday_book.py` | **cap5, PERSIST_N, seuils : morts avec v4 — aucun seuil reconduit** ; la tenue de livre est réutilisable |
| Traçabilité expérimentale | `src/openinterests/research/prereg.py`, LOOKS (docs/v5), hash de cartes `src/openinterests/cards/journal.py` | **actif** (prereg, LOOKS) / réserve (cartes) | vérifié | `tests/test_prereg.py` | le hash append-only des cartes est réutilisable pour tout journal d'ordres futur |
| Tests de référence (jeux dorés) | `tests/test_exp1_golden.py`, `tests/test_exp2_golden.py`, `tests/test_no_reimplementation.py`, doré v4 `tests/test_golden_deck.py` | actif / réserve | vérifié | eux-mêmes | discipline « déck dérivé à la main, jamais du résolveur » (R-07) — transversale |
| Surveillance / alertes | `deploy/watchdog.py`, `deploy/health_check.py`, `src/…/notify/telegram.py` | **actif (VPS)** | vérifié pour v4 ; à étendre à exp3 (le monitoring actuel surveille le legacy, pas les nouvelles collectes) | `tests/test_watchdog.py`, `test_health_check*.py` | pattern « dernier effet observable, rouge > 48 h » réutilisable tel quel |
| Sauvegarde / déploiement | `.github/workflows/backup.yml` + branche `vps-data-backup`, `runner.yml`, `envsync.yml`, `deploy/vps-setup.sh` | actif | **corrigé 2026-08-31** : backup.yml ne couvrait QUE les journaux — familles de collecte ajoutées au tar ; dernier backup effectif : 2026-08-24 (quota Actions) ; reprise attendue au retour du quota | — | rétention = 1 commit écrasé par run (pas d'historique de versions) ; restauration = `cp` depuis la branche (documentée en tête de backup.yml) |
| Candidat M1-C1 canonisé (signaux gelés) | `src/openinterests/research/exp1/m1candidate.py` | **actif** | vérifié (parité 394 entrées avec le run gelé) | `tests/test_m1_candidate_parity.py` | constantes GELÉES par prereg — toute modification est une violation de protocole |
| Collecteur shadow M1-C1 + dataset/runner exploration | `scripts/shadow_m1c1.py`, `src/openinterests/research/exp1/m1data.py`, `src/openinterests/research/exp1/m1run.py` | **actif** | vérifié (dry-run réel complet 2026-08-31) | parité + dorés exp | journaux `shadow_m1c1.jsonl`/`shadow_oi_binance.jsonl` = **collecte irremplaçable** (OI 30j glissants) — arrêt = escalade Vincent ; couverts par backup.yml |
| Boucle de revue adversariale | `scripts/review_loop.sh`, `docs/v5/review-loop/TEMPLATE.md` | **actif** | vérifié (3 dossiers réels) | garanties exécutables dans le wrapper | sha épinglé, dossier isolé, un tour |
| Maîtrise des coûts IA | `src/openinterests/cost.py`, `src/openinterests/gen_budget.py` | réserve | à-requalifier | `tests/test_cost.py`, `tests/test_gen_budget.py` | tarifs datés à rafraîchir ; la discipline « un appel non prixé se déclare » est la partie réutilisable ; N.B. exp1-3 : zéro LLM en production |
| **Batterie de stress S2 (harnais Machine V2)** | `src/openinterests/research/machine/stress.py` | **actif** | vérifié sur fixtures synthétiques UNIQUEMENT — jamais exécutée sur donnée réelle | `tests/test_machine_stress.py` | KILL-ONLY par construction (MACHINE-V2 §S2) ; moteur INJECTÉ (`measure(variant)`), aucun import exp1, aucun accès disque — garanties vérifiées sur l'AST ; hash des seuils T0 OBLIGATOIRE (aucun appel possible sans déclarer son gel) ; comparaison « battu » en **Decimal exact**, jamais un epsilon ; **puissance inconnue, jamais calibrée** (les morts connus H1/H2/H-R1 sont des contrôles diagnostiques différés, jamais une cible — §7.4) |
| **Registre state machine + Control Tower (harnais Machine V2)** | `src/openinterests/research/machine/registry.py`, `src/openinterests/research/machine/facts.py`, `src/openinterests/research/machine/appendonly.py`, `src/openinterests/research/machine/control_tower.py`, `scripts/control_tower.py` | **actif** | vérifié (les deux sources committées valident ; `--check` conforme) | `tests/test_machine_registry.py`, `tests/test_machine_control_tower.py` | append-only prouvé par test d'octets, pas par hash par ligne (la ligne seedée M1-C1 est antérieure à l'outil et n'est pas réécrite) ; entrée hors `EXPLORING` réservée aux candidats NOMMÉS dans `GRANDFATHERED` ; `sha_bundle` requis et immuable par candidat (§1.1) ; append REFUSÉ au-dessus d'un registre déjà invalide (escalade Vincent) ; page **entièrement régénérable**, zéro fait injecté à la main — les vérités hors-transition vivent dans `docs/machine/MACHINE-FACTS.jsonl` (append-only, validé) ; garantie append-only PARTAGÉE (`appendonly.append_validated` : valider l'état RÉSULTANT complet, jamais les parties) ; **deux familles de compteurs à ne pas confondre** — pression de sélection = machine-wide et agnostique au protocole (M1-C1 dedans), santé du pipeline = strictement V2 (M1-C1 dehors) ; dates de gel ancrées sur des ÉVÉNEMENTS IMMUABLES qui figent les règles (commits de prereg cités), jamais sur des fins de fenêtres de données ; toute date illisible ou toute borne indécidable ARRÊTE le rendu au lieu d'être ignorée ; horloge de la page (`as_of`) DÉCLARÉE par un fait dédié — aucune grandeur décisionnelle ne se déduit d'un maximum sur des faits sans rapport |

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
