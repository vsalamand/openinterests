# OpenInterests — mémoire projet

Machine de trading **directionnel Hyperliquid**. Un lecteur : Vincent
(français — répondre en français ; code, commits et docs techniques en
anglais). Le VPS UE exécute la production ; ce repo est tout le système.

## LA SOURCE DE VÉRITÉ — ne pas se tromper de spécification

**`docs/ROADMAP-V5.2.md` (gelée, sha256 dans `docs/v5/FREEZE.json`) et le
registre `docs/PREREGISTRATIONS.jsonl` sont les SEULES sources
décisionnelles actives.** Rien d'autre. En particulier :

- `docs/archive/` = histoire, **jamais décisionnelle**, jamais un argument.
- `docs/ROADMAP-V5.md` / `V5.1.md` restent dans `docs/` uniquement parce
  que FREEZE.json épingle leurs hashes à ces chemins — trace d'audit des
  deux revues destructives, pas des specs.
- Tout document parlant de briefs, cartes, panel, comex, harvest X,
  confluence, veto, Binance spot = **époque révolue** (roadmaps v1→v4).
  Le produit éditorial est mort ; l'objectif est un bot directionnel HL.
- Invariant 10/19 : le protocole gelé ne se modifie jamais pour faire
  passer un critère — toute révision est une nouvelle version hashée qui
  invalide les résultats antérieurs.

## État au 2026-08-31

- **V5.2 gelée + pré-enregistrée** (commits 4e5c1f5 → 221c155). Arbitrages
  rendus (annexe G) : C_max=100 k$, J=15, V=400 $, tolérance DD 20 %,
  H3 en T2, doctrine du pari borné acceptée. C_min = 2 000 $ (lu en C1).
- **Experiment #1 : CLOS — KILL K1 à C2** (`docs/v5/EXPERIMENT-1-VERDICT.md`).
  H2 réfutée (hi90 < +0,3), H1 éliminée (négative même sous fill
  optimiste), le témoin C0 (bêta de régime : long panier quand
  close_1d>SMA50) a fait +100R/an SR 1,13. Regards journalisés dans
  `docs/v5/LOOKS.jsonl` (4 exécutions, anomalie de comptage documentée
  dans le verdict). **Un K1 ne prouve pas l'absence d'edge** (une bonne
  hypothèse échoue C2 ~25-30 % du temps) — mais les points négatifs sous
  trois modèles de fill ne sont pas un problème de puissance.
- **En attente de Vincent : le choix d'Experiment #2** (retour à l'objectif
  supérieur — architecture champion/challenger ; candidat le plus évident
  mesuré : C0 discipliné lui-même). Et : décommissionnement des crons VPS
  legacy (le VPS exécute encore le pipeline v4 en shadow — dépense
  quotidienne pour un produit que V5.2 partie 13 supprime).

## Le code actif

- `src/openinterests/research/exp1/` — moteur Experiment #1 : univers
  point-in-time hebdo (top-25, profondeur **1d** jamais 4h), signaux
  H1/H2/C0 figés, résolution unique (`engine.resolve_trade`), 3 modèles
  de fill × 2 modèles de stop (le pire décide), bootstrap stationnaire,
  recensement C1 sans R, `run.evaluate()` qui écrit le registre de
  regards AVANT de toucher une issue. Autonome : zéro import legacy.
- `scripts/archive_hl.py` — étape A : archive append-only gz des fenêtres
  glissantes HL (4h ~5 000 bougies = 833 j ; 5m = 17 j, inutilisable en
  recherche), funding backfillé depuis 2023-05, snapshot forward.
  **~1 060 bougies 4h de l'univers meurent par jour sans ce cron** —
  cron VPS quotidien à déployer (dette).
- `data/hl/` — l'archive (committée : c'est l'assurance contre une purge
  amont, les délistés servent encore leur historique — vérifié 10/10).
- `tests/test_exp1_golden.py` — le jeu doré, écrit avant le moteur, dérivé
  à la main ; un désaccord résolu : la MAIN avait tort (mécanisme R-07).
- `research/prereg.py` — le registre append-only (actif, utilisé).
- `deploy/watchdog.py`, `health_check`, smoke — surveillance VPS (actifs).

## Le code legacy — QUARANTAINE

Tout le reste de `src/`, `analysis/`, la plupart de `deploy/` et leurs
docs référencées (RULESET, INTRADAY-*, LEXICON, SHADOW-CARDS, consult/,
exemplars/…) sont le pipeline v4 **encore exécuté par les crons du VPS**.
Règles : *(1)* ne pas l'utiliser pour V5.2+ ; *(2)* ne pas le supprimer
tant que les crons VPS pointent dessus (le VPS fait `git reset --hard
origin/main` à chaque run) ; *(3)* son sort = décision Vincent en
attente. Les schedules Actions legacy (intraday/eventcheck/report) sont
déjà retirés (2026-08-31) ; les workflows restent déclenchables à la main.

## Environnement

- Ce Mac : Python 3.9 → **95 échecs legacy pré-existants** (syntaxe
  `X | None` runtime, suite écrite pour le Python du VPS). Les tests exp1
  passent en 3.9. Ne pas « corriger » ces échecs ici.
- Quota GitHub Actions épuisé depuis le 25/08, retour attendu 2026-09-01.
- Frais HL vérifiés 2026-08-31 : taker 0,045 %, maker 0,015 %, funding
  horaire. `v` des bougies = unités de base (vérifié : v×close ≡ dayNtlVlm).

## Discipline (inchangée)

Affirmation → observable → preuve → horodatage. Tout bug corrigé devient
un test avant d'être corrigé. Une position par (coin, hypothèse). UNKNOWN
n'est jamais FLAT. La clé d'exécution n'est jamais la clé maître. Un
mauvais résultat économique est un résultat — jamais une raison de
modifier le protocole.
