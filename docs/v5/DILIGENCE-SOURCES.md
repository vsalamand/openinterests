# Diligence sources de données · 2026-08-31 · vérifié, pas lu

Réponse à l'objection 1 de la revue (BLOCKER sur le choix « attendre ou
arrêter »). **Tout ce qui suit a été vérifié par requête réelle** — existence,
listing ou échantillon — sauf mention contraire. Contraintes respectées :
zéro achat, zéro téléchargement payant, **aucun échantillon couvrant
Holdout-2** (l'unique échantillon téléchargé date du 2025-03-01).

## Verdict d'une ligne

**La prémisse « le positionnement n'a pas d'historique » est falsifiée.**
De l'OI/mark/funding HL à cadence ~1 s est **documenté depuis 2024-10-29 et
vérifié sur un échantillon réel (BTC, 2025-03-01)** — la couverture par
instrument et par champ sur toute la période reste à auditer. Les archives
S3 officielles HL existent (403 AccessDenied en virtual-host, avec contrôle :
un bucket inexistant répond 404 — corroboration forte, la preuve définitive
étant un HeadBucket authentifié). Le choix n'est plus « attendre 6 mois ou
arrêter ».

## Les quatre sources, qualifiées

### 1. Tardis · Hyperliquid — LA découverte

| | Vérifié |
|---|---|
| Existence + contenu | **OUI — échantillon réel téléchargé** (gratuit, 1er du mois : `derivative_ticker/2025/03/01/BTC.csv.gz`, 712 Ko, 51 362 lignes) |
| Champs | `funding_rate, open_interest, mark_price, index_price, last_price` + `timestamp` ET `local_timestamp` (µs) |
| Cadence mesurée | **médiane 1,1 s** sur l'échantillon |
| Couverture documentée | depuis **2024-10-29** ; canaux `trades`, `l2Book` (20 niveaux, ~5,4 s), `bbo` (tick, dep. 2025-06), `activeAssetCtx`, spot |
| Non vérifié | couverture PAR INSTRUMENT et par champ sur toute la période (la date globale ne garantit pas chaque coin) ; délistés ; trous ; coût de l'accès complet (payant, montant à deviser) |
| Mécanismes débloqués | hypothèses de POSITIONNEMENT (OI-delta, divergences mark/index) et de microstructure (L2, flux) sur **~19 mois utilisables hors Holdout-2** (2024-10-29 → 2026-05-31 ; juin-août 2026 scellé) — la classe que le calendrier de données interdisait |

*Vérification gratuite possible avant tout achat : les 1ers du mois de
2024-11 → 2026-05 sont téléchargeables sans clé — un **audit PONCTUEL** de
couverture par instrument (19 points de sondage), qui ne dit rien de la
continuité intra-mensuelle ni des trous ; hors Holdout-2 (2026-06/07/08
jamais échantillonnés).*

### 2. Hyperliquid S3 officiel

| | Vérifié |
|---|---|
| Existence | **OUI** — `hyperliquid-archive` et `hl-mainnet-node-data` répondent 403 (bucket réel, requester-pays) |
| Contenu documenté | `asset_ctxs/[date].csv.lz4` (contexts = OI/funding/mark), `market_data/.../l2Book`, fills par bloc, événements funding |
| Non vérifié | profondeur réelle, trous (la doc avertit : « data may be missing », mise à jour ~mensuelle), coût de transfert |
| Accès | **nécessite des credentials AWS** (requester-pays) — demande d'accès précise : un compte AWS + `aws s3 cp --request-payer requester`, coût de transfert estimé faible pour `asset_ctxs` (un CSV/jour), significatif pour L2 |

### 3. Deribit options via Tardis

| | Vérifié |
|---|---|
| Couverture documentée | **toutes les options depuis 2019-03-30**, dataset `options_chain` (échantillon gratuit existant) ; brut, double timestamp |
| Non vérifié | champs exacts du chain (OI, IV, grecs — documentés côté types de données, à auditer sur échantillon gratuit) |
| Mécanismes débloqués | conditionneurs de régime par options (la classe 7b de V5.2, jusqu'ici « non rejouable ») — avec la réserve de la revue : l'OI agrégé n'observe pas les expositions dealers |

### 4. Binance archives publiques

| | Vérifié |
|---|---|
| Existence + listing | **OUI — listing S3 réel** : `futures/um/daily/metrics/BTCUSDT/` depuis **2020-09-01** (metrics = OI, ratios long/short), klines 5m um-futures depuis **2020-01** |
| Coût | **gratuit**, checksums fournis |
| Rôle | source EXTERNE d'exploration : ~4,4 ans (2020-01 → **2024-05-19**, veille du début de Research-1) antérieurs à toute fenêtre jamais évaluée par ce projet. Jamais une preuve de transférabilité HL (leçon V5 §2.4, maintenue) |

## Ce que ça change — et ce que ça ne change pas

- **Change** : une troisième voie existe entre « attendre » et « arrêter » —
  qualifier puis acquérir de la donnée de positionnement/microstructure
  historique, et rechercher dessus MAINTENANT.
- **Ne change pas** (objection 2 de la revue, acceptée) : les périodes déjà
  observées par Exp1/Exp2 restent brûlées POUR LA CONFIRMATION, quelle que
  soit la feature ou le fournisseur — une nouvelle colonne ne réinitialise
  pas la connaissance des résultats du marché. Leur usage redevient légitime
  pour l'EXPLORATION tracée (mécanismes, développement de candidats), la
  confirmation exigeant des fenêtres jamais évaluées ou du forward.
- **Ne change pas** : Holdout-2 scellé, y compris pour l'audit de sources.
