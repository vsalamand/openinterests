# Registre décision → code → preuve (phase 0b/0c)

Balayage exigé par la roadmap (docs/PRODUIT-ROADMAP.md, phase 0c) :
pour chaque décision consignée depuis la clôture du round 1
(2026-08-08), **quelle ligne qui s'exécute l'applique, et qu'est-ce qui
le prouve à l'exécution**. Le format suit le principe de preuve :
affirmation → observable → preuve → horodatage.

Règle 0b, qui vaut pour toute décision FUTURE : une décision consignée
sans assertion d'effet (health_check, watchdog, ou journal daté) est un
trou par défaut, pas une exception à découvrir plus tard. L'assertion
s'écrit dans la même livraison que la décision.

Colonnes : **État** = `OK` (ligne exécutante + preuve d'effet),
`TROU` (rien ne l'exécute ou rien ne le prouve), `DIFFÉRÉ` (la roadmap
assigne le branchement à une phase précise — le trou est daté et
assumé, pas oublié).

## Les cinq trous mesurés par la roadmap (partie 3), et leur sort

| Décision | Ligne exécutante | Preuve à l'exécution | État |
|---|---|---|---|
| Coupure panels 2026-08-16 (cran zéro) | `analysis/panel.py::main` — garde `shadow.zero_cost(env)` au seuil de la dépense (posé phase 0a, 2026-08-29 ; avant : AUCUNE — 3 chemins d'appel sans garde dont un `if true`) | `health_check.panel_spend_after_cut` : aucune ligne `product: "panel"` datée ≥ 2026-08-30 dans data/metrics.jsonl tant que le cran est armé | OK (réparé en 0a) |
| t5-t8 tournent en production | `scripts/…scan` émet leurs cartes témoin | **rien ne prouve qu'elles méritent de tourner : `analysis/veto22.py::DETECTORS` ne couvre que t1-t4 — quatre familles jamais jugées** | DIFFÉRÉ → phase 4b |
| `include_weekends` (2026-08-23) | `src/openinterests/intraday/context.py::build_states21(include_weekends=True)` — construit, **jamais appelé en production** | aucune | DIFFÉRÉ → phase 4b (le veto t5-t8 le lance) |
| Revue hebdo livrée sur Telegram (2026-08-17) | Routine claude.ai du dimanche + Routine watchdog du lundi (`git log -- deploy/.notify`) | ligne « revue hebdo livrée (deploy/.notify) » du watchdog VPS, budget 9 j — rouge lundi si le dimanche n'a pas commité | OK (instrumenté en 0d ; dernier effet : commit 71c08fd, 2026-08-23) |
| « Aucun ordre jamais envoyé » — le R papier est un estimateur non calibré | néant, par construction | néant | DIFFÉRÉ → phases 8-9 (c'est le plan lui-même) |

## Décisions depuis le round 1 — la table

| Décision (date) | Ligne exécutante | Preuve à l'exécution | État |
|---|---|---|---|
| Shadow du produit lecteur (08-15) | `shadow.wrap_send`, posé une fois dans `daily_brief` (~l. 2049) ; `export OI_SHADOW=1` dans les 3 runners | health_check : parité des 3 runners + bannière sur la page servie (`shadow_is_visible`) | OK |
| Fuite du chart fermée (08-23) | `shadow.wrap_send_photo` (`daily_brief` ~l. 2056) | test qui capture le `send_photo` reçu par `_run_asset`, prouvé rouge sans le fix | OK |
| Cran zéro génération (08-16) | garde `shadow.zero_cost(env)` dans `_run_asset`, AVANT build_prompts, APRÈS market_history | `test_the_guard_sits_at_the_generation_threshold` (l'ORDRE est le contrat) + ligne métriques `shadow_zero: true, cost_usd: 0` | OK |
| cap5 politique vive (08-15) | `src/openinterests/intraday/book.py::LIVE_POLICY = "cap5"` | marqueur « ← VIVE » rendu depuis la constante — la page ne peut pas dire autre chose que le code | OK |
| 1R = 1 % du courant, équity fictive (08-15) | `src/openinterests/equity.py` | mot FICTIF asserté par test sur toute surface monétaire | OK |
| Cadence hebdo N-gated, barre de persistance B (08-16) | `analysis/optimise.py::PERSIST_READS=3 / PERSIST_N=16` | journal immuable `data/stage7_reads.jsonl`, une ligne par dimanche, scellé au hash du journal de cartes | OK |
| Étape 7 + calibration + recensement du dimanche (08-16) | `deploy/run-daily.sh` bloc `%u = 7`, sans `\|\| true` | `stage7_has_a_reader` (FAIL si > 8 j) + « ETAPE 7 EN ECHEC » greppé + watchdog (budget 9 j) | OK |
| Pré-enregistrement branché, sel-axes-inverted-v1 (08-23) | `analysis/prereg_apply.py` (déclaration git-trackée), rejoué chaque matin par run-daily | `health_check.prereg_applied` : candidat déclaré absent du registre = trou visible ; `prereg_read` sort non-nul si registre altéré | OK |
| Flux x-setups 2 tirs/jour (08-23) | `analysis/x_setups.py` — run-daily `--window 0633`, run-intraday `--window 1300` | rows `xs-*` dans filtered_cards.jsonl ; WARN health_check à 2 j de silence (les rows mesurent le RENDEMENT — une trace d'exécution datée reste à poser) | OK |
| Moisson X quotidienne + fenêtre lundi week-end (08-12/08-23) | `analysis/harvest_x.py` dans run-daily (semaine + `--focus weekend` le lundi) | compteurs dans cron.log ; traceback non lu = FAIL quotidien (`unread_tracebacks`) | OK |
| KPI gate quotidien (08-14) | `analysis/gate_failures.py --days 30` dans run-daily | `health_check` : « run-daily prints the gate quality KPI » + tracebacks | OK (réparé le 08-17 — né cassé, 3 j muet) |
| QA gate obligatoire, sans fallback Fable (08-13/08-15) | `analysis/qa.py --base origin/main`, `(QA_MODEL,)` tuple à un élément | le gate échoue FERMÉ (verdict illisible = bloque) ; qa.yml refuse un SHA sans `tests` vert | OK |
| Tracebacks non lus = FAIL (08-17) | `health_check.unread_tracebacks`, appelé dans vps_checks | FAIL quotidien du report tant qu'un traceback traîne dans cron.log | OK |
| Verrous runners « attendre, pas mourir », 300 s, cron décalé hors grille (08-21) | `flock -w 300` + crons 06:33/13:03 dans les deux runners | `daily_skips`/`intraday_skips` : 2 sauts en 3 j = FAIL, sortie 75 journalisée | OK |
| Marqueur `.qa` dans le commit de code (08-23) | règle du skill ship | — (règle de méthode, pas un mécanisme runtime) | OK |
| Dashboard 7 étapes, rapports rendus verbatim (08-16) | `dashboard._cycle_reports()` — relit le DERNIER fichier scellé, ne recalcule jamais | `north_star_is_displayed` (effet sur la page servie, conditionnel aux résolutions) + mtime index.html au watchdog | OK |
| Smoke réel 05:30 (08-07) | cron auto-installé par run-daily (`SMOKE_LINE`) | trace datée `data/smoke_last.json` (posée en 0d — avant : sortie non horodatée dans cron.log, invérifiable) | OK (instrumenté en 0d) |
| Monitoring sans dépendance unique GitHub Actions (roadmap, invariant 6) | `deploy/watchdog.py`, cron VPS 07:40, alerte bot AGENT | trace `data/watchdog_state.json` < 48 h, contrôlée par health_check ; table rejouée par health_check à chaque report | OK (posé en 0d) |

## Ce que le balayage n'a PAS couvert

Les décisions antérieures au round 1 (produit lecteur : lint, lexique,
charts, check-ins) vivent derrière le shadow et le cran zéro — leur
chemin d'exécution est coupé par décision, un balayage les rejugera à
la sortie du shadow. Les décisions de MÉTHODE (comex, modèle par tâche,
batch par thème) n'ont pas de ligne exécutante par nature ; la roadmap
en supprime plusieurs (panel/comex) — voir sa partie 6.

Taux de trouvaille du balayage initial de la roadmap : 5 trous sur 5
décisions testées. État après phase 0 : 2 trous réparés et instrumentés
(panel, monitoring), 1 instrumenté en attente de son échéance (revue
hebdo — verdict lundi), 2 différés à la phase 4b par le plan lui-même
(veto t5-t8, include_weekends).
