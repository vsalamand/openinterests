# SPEC — Setup Card v1 (OpenInterests)

> Statut : IMPLÉMENTÉ (v1) — voir « Notes d'implémentation » en fin de document.
> Aucune exécution de capital dans ce scope.

## 1. Contexte

OpenInterests génère un brief (Swing Brief 2×/semaine + check-ins) : analyse narrative du marché BTC, gouvernée par un LEXICON.md versionné.

Problème : un brief narratif n'est pas falsifiable. Impossible de mesurer sa performance sans biais rétrospectif.

Solution : chaque brief émet, en plus du narratif, une **setup card** : un objet JSON structuré, immuable, horodaté, qui se résout automatiquement contre le prix. C'est la seule interface entre l'analyse et toute mesure de performance future.

La card ne déclenche aucun trade. Elle est une prédiction journalisée, rien d'autre.

## 2. Goals

1. Chaque brief émet 1 à N cards valides au moment de la génération (jamais rétroactivement).
2. Chaque card se résout automatiquement (invalidation, cible, expiration) sans intervention humaine.
3. Un rapport de scoring par cohorte est générable à la demande.
4. Le journal est append-only et vérifiable (hash).

## 3. Non-goals (v1)

- Aucune exécution d'ordre, aucun sizing, aucun capital.
- Aucune modification automatique du LEXICON par le système.
- Pas de dashboard web. CLI + fichiers suffisent.
- Pas de backtest historique du LEXICON. On mesure forward uniquement.

## 4. Schéma de la card

Format : JSON, validé par Pydantic (`cards/schema.py`). Une card est **immuable après émission**.

Champs : `card_id` (uuid4), `created_at`, `source` {brief_id, brief_hash sha256, lexicon_version, model_id}, `asset` (BTC|ETH), `timeframe` (swing|intraday), `direction` (long|short|flat), `entry_zone` {min,max}, `invalidation`, `targets` [1-2], `horizon_expiry`, `confidence` (low|mod|high), `status` ("open" à l'émission).

Règles de validation à l'émission :
- `flat` : entry_zone/invalidation/targets null ; résolution par expiration uniquement.
- `long` : invalidation < entry_zone.min ≤ entry_zone.max < min(targets).
- `short` : ordre inversé.
- `horizon_expiry` : swing = +2 à 7 jours ; intraday = +4 à 24 h — borné par le validateur.
- Card invalide → rejet à l'émission avec log explicite ; le brief narratif est publié quand même.

## 5. Règles de résolution

Source de prix : Hyperliquid Info API, endpoint `candleSnapshot` (intervalles 1m…1M disponibles, ~5 000 chandelles/requête). Granularité : 1h pour swing, 5m pour intraday.

Machine à états : `open` → `no_fill | invalidated | target_hit | expired`.
(Extension swing-2.2, 2026-08-10 : état terminal `scratched` — time-scratch
48h ; sémantique d'entrée/BE sur clôture 15m. Le contrat de version est
docs/RULESET.md ; ce spec reste la référence v1.)

1. **no_fill** : la zone n'est jamais touchée avant expiry. Exclue de l'expectancy, taux rapporté séparément.
2. Fill : `entry_ref` = borne défavorable de la zone (long → max, short → min). Conservateur.
3. **invalidated** : le prix touche l'invalidation après fill.
4. **target_hit** : premier target touché (v1 : résolution au premier des 1-2 targets).
5. **expired** : horizon atteint ; sortie au close de la dernière chandelle avant expiry.
6. **Règle du même-candle** : invalidation ET target dans le range d'une même chandelle → `invalidated`. Idem si fill et invalidation partagent la chandelle du fill. Toujours conservateur (documenté dans `resolver.py`).
7. `flat` : résolue `expired` avec R = 0, métrique séparée.

## 6. Scoring

`R = direction_sign × (exit − entry_ref) / |entry_ref − invalidation|`
`invalidated` → R = −1.0 par construction (vérifié par test d'intégrité).

Cohorte = (lexicon_version, model_id, timeframe, asset). Rapport : n résolues, taux de no_fill, hit rate, expectancy moyenne ± écart-type, distribution (min/med/max), breakdown par confidence (test de calibration).

## 7. Journal

- `data/cards.jsonl` append-only : une ligne par événement (emitted, filled, resolved).
- Miroir SQLite jetable, reconstruit du JSONL (`--sqlite`).
- Hash SHA-256 du JSON canonique à l'émission = preuve d'antériorité, vérifiable (`journal.verify_hash`).
- Aucune mutation : une correction = nouvel événement.

## 8. Modules livrés

1. `src/openinterests/cards/schema.py` — modèles Pydantic + validateur + hash canonique.
2. `src/openinterests/cards/emit.py` — dérivation des cards depuis le read gaté (voir notes).
3. `src/openinterests/cards/resolver.py` — fetch candles Hyperliquid + machine à états pure + journalisation.
4. `src/openinterests/cards/journal.py` — JSONL + SQLite + hashing.
5. `src/openinterests/cards/report.py` — CLI : `python -m openinterests.cards.report [--journal …] [--sqlite]`.
5b. `src/openinterests/cards/shadow.py` — cohorte contrôle mécanique 2R (ajout 2026-08-02, règles pré-enregistrées dans docs/SHADOW-CARDS.md).
6. `tests/test_cards.py` — les 7 critères d'acceptance (§9), chandelles synthétiques.

## 9. Acceptance criteria — tous couverts par tests

- [x] Card invalide rejetée à l'émission avec erreur explicite.
- [x] Invalidation + target même chandelle → `invalidated` (R = −1 vérifié).
- [x] Card `flat` → `expired` à l'horizon, R = 0.
- [x] Taux de no_fill dans le rapport, séparé de l'expectancy.
- [x] Rejouer le resolver sur les mêmes chandelles → mêmes résolutions (déterminisme), zéro doublon d'événement.
- [x] Hash vérifiable a posteriori contre le JSONL (test de falsification inclus).
- [x] `report.py` produit le rapport par cohorte en une commande.

---

## Notes d'implémentation (écarts assumés vs la spec initiale)

1. **Émission par dérivation, pas par extraction LLM** (§8.2). Le pipeline force déjà le trade plan dans un schéma structuré et gaté (Level.trigger / first_target / invalidation, provenance vérifiée contre le facts file). Les cards sont donc dérivées déterministiquement du read : zéro divergence possible entre narratif et card, zéro extraction fragile. Les deux branches (haussière/baissière) deviennent deux cards conditionnelles — la branche non déclenchée se résout `no_fill` (métrique, pas échec). `entry_zone` = trigger (zone ponctuelle) en v1.
2. **Cadence du resolver** : la résolution étant une fonction pure de l'historique de chandelles, la fréquence du cron n'affecte que la latence, jamais le résultat. v1 : le resolver tourne à chaque run quotidien (06:30). Un cron VPS horaire peut être ajouté sans changement de code (`python -c "from openinterests.cards.resolver import run_resolver; ..."`).
3. **`confidence`** : depuis le 2026-07-30, dérivée du grade de setup déclaré par le read (A→high, B→mod, C→low ; rubrique fixe dans le prompt — confluence structurelle, R:R ≥ 2, confirmation de flux). Le breakdown de calibration du rapport de cohorte teste donc désormais : les A performent-ils mieux que les C ? Les reads sans grade retombent sur "mod".
4. **Divergence de sémantique assumée** : les triggers du brief sont à la CLÔTURE (daily candle close) ; le fill des cards est au TOUCHER (règle de la spec). Les deux mesures coexistent : `Previous call` (levels_tracker) mesure la règle du brief, les cards mesurent le plan exécuté au toucher.

## Réponses aux open questions (§10)

1. **Granularité HL** : `candleSnapshot` sert 1m/5m/15m/1h/4h/1d (≈5 000 chandelles max/req) → 1h swing et 5m intraday OK. À confirmer en conditions réelles au premier run VPS (l'API est geo-inaccessible depuis l'environnement de dev).
2. **Cards intraday** : LIVE depuis le 2026-08-02 — le Day Trade Brief (13:00 UTC, jours de semaine) émet dans la cohorte "intraday" (expiry 12h, résolution 5m), protocole pré-enregistré dans docs/VALIDATION-intraday.md. (v1 était swing-first ; ce paragraphe est historisé.)
3. **ETH** : BTC only (le pipeline est BTC only). Le schéma accepte déjà ETH.
4. **Publication** : privé pendant la calibration (journaux dans `data/`, gitignorés — sauvegardés par backup.yml). Décision publique à reprendre avec 2-3 semaines d'historique hashé — l'antériorité sera prouvable rétroactivement.
