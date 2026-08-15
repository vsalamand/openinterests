# OpenInterests

Système automatisé de recherche et de veille de trading crypto (BTC,
ETH, SOL + altcoins liquides + actifs du monde réel tokenisés). Un seul
lecteur : Vincent, trader swing. **L'agent est l'apprenant** — le but
n'est pas de rendre Vincent meilleur trader, c'est de construire un
agent qui trouve, mesure et améliore des edges. La métrique qui arbitre
tout : **le R cumulé** (unités de risque, jamais des euros pendant la
calibration).

Ce README est la carte, pas le territoire. Les décisions produit
datées, avec leur contexte complet, vivent dans `CLAUDE.md`.

## État actuel (2026-08-15)

- **Le produit lecteur est en shadow** : il tourne entièrement
  (génération, gate, cartes, résolution, dashboard) mais ne publie plus
  de brief. Décision du 2026-08-15 (comex unanime, arbitrée par
  Vincent) : le produit perd −0,47R par trade et un contrôle mécanique
  2R fait mieux. Armé par `OI_SHADOW=1` dans les trois runners de
  `deploy/` — dans le repo, pas dans un `.env`, pour que la décision se
  lise. Condition de sortie : la sélection mesurée proprement
  (`docs/PLAN-FINIR.md`), arbitrage de Vincent.
- **Le laboratoire forward continue** : détection toutes les 5 minutes
  sur 13 instruments, journalisation, résolution, décomposition du R.
  C'est là que le R s'accumule et que le premier verdict se prépare.

## Le produit est un cycle quotidien de sept étapes

Définition de Vincent (2026-08-12), plan de référence :
`docs/INTRADAY-CYCLE.md`.

| # | Étape | Code principal |
|---|---|---|
| 1 | Découverte d'idées | `analysis/harvest.py` (anomalies du journal), `analysis/harvest_x.py` (source X) → `data/idea_pool.jsonl` |
| 2 | Catégorisation | familles T1–T8 dans `src/openinterests/intraday/detect22.py`, `docs/COVERAGE-MAP.md` |
| 3 | Plans de trades | géométrie des détecteurs + `cards/emit.py` (cartes hashées) |
| 4 | Sélection | `detect22.select_verdict` (veto de structure + minimum d'axes évaluables + part de 4/6) |
| 5 | Exécution simulée | `intraday/book.py` (5 politiques de portefeuille en parallèle, la vive = `cap5`), `intraday/execution.py` |
| 6 | Analyse | `cards/resolver.py`, `analysis/r_attribution.py` (la chaîne du R) |
| 7 | Optimisation | `analysis/optimise.py`, le dimanche : au plus UN changement de règles par semaine, motivé par un terme de la chaîne |

La chaîne de l'étape 6 décompose le R réalisé en maillons qui se
somment exactement : `R(null) → R(détecté) → R(sélectionné) → R(pris)
→ R(rempli) → R(géré)`. Chaque maillon dit ce que son étape ajoute par
rapport à la précédente. Un maillon sous 8 résolutions par côté est un
chiffre, pas une lecture — le rapport le dit à chaque fois.

## Les surfaces (qui lit quoi)

- **Brief** (`briefs/{date}-{ASSET}.md`, bot Telegram par actif — en
  shadow aujourd'hui) : lecture de marché générée par LLM depuis un
  état déterministe, gardée par un lint et un gate d'intégrité. Deux
  horizons sur le même bot : Swing (lundi/jeudi + check-in quotidien à
  $0) et Day Trade (13:00 UTC, jours ouvrés).
- **Bot agent de trading** (un seul, tous actifs) : événementiel — il
  parle quand une carte se résout (post-mortem) ou qu'une émission
  entre en conflit avec une position portée. Il n'est PAS en shadow.
- **Dashboard** (page HTML sur le VPS, HTTPS + auth basique) : l'ÉTAT
  complet — bannière shadow, exposition en R, livre de positions,
  courbe du compte en paper trading (10 000 $ fictifs, 1R = 1 % du
  capital COURANT), track record, statut du plan, coûts. Écrit à
  chaque run ; une page n'a pas de cadence.
- **Rapport hebdo** (vendredi, Telegram) : produits, agent, ops, coûts.
- **Rapport étape 7** (`briefs/{date}-stage7.md`, dimanche) : lecture
  des sept étapes et proposition de la semaine (une ou zéro).

## Comment un brief est généré

```
assemble_state()          # prix, funding, OI, IV, murs de carnet… — déterministe, zéro LLM
      ↓
generate_read()           # un LLM (Sonnet 5) structure une Lecture depuis l'état
      ↓
gate = provenance + lint  # chaque nombre du texte doit exister dans l'état
      ↓
render_long_form()        # le rendu (Decision Box, plan, ratios) est du CODE
      ↓
telegram.send             # coupé par le shadow au point d'entrée, par destination
      ↓
judge (Sonnet, ne bloque jamais)   # note la qualité dans le temps
```

Principe transversal : **tout ce qui est calculable est calculé en
code, jamais généré**. Le LLM lit l'état et raconte ; il ne décide ni
les niveaux, ni les ratios, ni le plan.

## Les cartes — la couche de mesure

Chaque signal émet une **Setup Card** immuable et hashée : entrée,
stop, cible, contexte de marché (~20 champs), version du ruleset —
tout figé à l'émission. Une carte se résout seule contre les bougies
(Hyperliquid/Binance). Résultat en **R** : stop touché = −1R, cible =
+xR. C'est la seule preuve admise qu'une idée « marche » : son R
mesuré forward, sur des cartes qu'on ne peut pas retoucher.

Trois journaux, trois populations — ne jamais les mélanger :

| Journal | Contenu |
|---|---|
| `data/cards.jsonl` | le produit lecteur (les briefs publiés — en shadow, l'émission continue) |
| `data/shadow_cards.jsonl` | le contrôle mécanique 2R (jamais publié, la référence du produit) |
| `data/filtered_cards.jsonl` | le laboratoire : triplets `raw` (signal brut) / `selected` (doublon émis si la sélection passe) / `null` (bras de référence déterministe, un par jour et par actif) |

S'y ajoute `data/dropped_axis_gate.jsonl` : les setups tués faute de
donnée, journalisés pour que « pas d'alpha » et « pas de données »
restent discernables. Un setup non journalisé n'existe pas.

La clé de cohorte est `(ruleset, model_id, timeframe, asset)` : changer
un modèle ou une règle ouvre une cohorte neuve, l'évidence s'accumule
par version, le journal ne redémarre jamais. Le seul péché nommé : un
changement de règle sans bump de version daté dans `docs/RULESET.md`.

## La boucle de recherche — d'une idée à une preuve

1. **L'idée** — n'importe quelle source (pattern classique, étude
   on-chain, consult multi-IA, X). Voir `docs/IDEA-POOL.md`. Le seul
   critère : peut-on la rendre falsifiable ?
2. **La spécification** — l'idée devient un détecteur déterministe,
   chiffré. Le code du test est LE code de production, jamais une
   version simplifiée.
3. **Le veto backtest** — un backtest peut tuer (perte nette évidente,
   fuite de données), il ne peut jamais certifier un edge fin (à N=20
   hors-échantillon, l'intervalle de confiance est ±0,4R). Ligne de
   veto dérivée de constantes déclarées, jamais choisie.
4. **Le bras témoin** — la famille survivante détecte et journalise en
   continu sur le marché réel, sans publication ni capital. Le pari
   mesuré est souvent le LIFT de la sélection (selected vs raw), pas le
   déclencheur brut.
5. **La promotion** — seuils pré-enregistrés AVANT les données
   (`docs/PREREGISTRATIONS.jsonl`, la date d'inscription est la coupure
   train/test), et l'aval de Vincent. Rien n'est automatique.

Une mort est révisable UNIQUEMENT sur défaut démontré de l'instrument
(protocole P3, `docs/RESEARCH-INTEGRITY.md`) — reparamétrer jusqu'au
vert reste interdit. Chaque mort est comptée au changelog : un registre
qui ne compte que les survivants ment sur ses chances.

## Le portefeuille simulé (étape 5)

- **`cap5`** est la politique vive : au plus cinq positions ouvertes,
  une position fermée rend sa place. Quatre autres politiques (dont
  `unlimited`, la référence obligatoire) se rejouent en parallèle sur
  le même flux — le jour où une autre bat la vive, le chiffre existe
  déjà.
- **Compte en paper trading** : 10 000 $ fictifs, 1R = 1 % du capital
  courant (taille qui décroît après les pertes ; le compte ne peut pas
  atteindre zéro). Tout montant affiché porte le mot FICTIF. Le R reste
  la north star ; l'exposition se lit en R.

## Gouvernance et garde-fous

- **Revue QA** (`analysis/qa.py`) : rien ne merge sans elle. Six
  questions dérivées d'incidents réels ; la seule question de fond :
  « la preuve que ça marche est-elle RÉELLE ou seulement affirmée ? »
  Elle échoue fermé (verdict illisible, réponse vide, API morte =
  bloqué) et tourne sur Sonnet sans repli de modèle.
- **Comex multi-IA** (`analysis/consult.py`) : sept sièges (CEO, CPO,
  CTO, Risk, CRO, CDO, CFO) joués par chaque vendor. Le siège
  compétent est consulté AVANT qu'une solution soit proposée ; les
  verdicts sont persistés à côté de la question (`docs/consult/`).
  Toute décision d'architecture passe par le siège CTO. Le panel
  valide, il ne décide jamais.
- **Panel quotidien** (`analysis/panel.py`) : quatre voix
  (Claude/Grok/Gemini/ChatGPT) relisent chaque produit publié ; les
  findings vivent dans `docs/PANEL-FINDINGS.md` et n'en sortent que
  fixés (avec le test qui garde), refusés (avec la raison) ou différés.
- **`deploy/health_check.py`** : invariants de câblage (workflows ↔
  runners, décisions armées partout ou nulle part, journaux protégés
  par DATA_KEEP). Il grep le texte source — il ne voit pas l'exécution.
- **`deploy/smoke.py`** (05:30 UTC, une heure avant le produit) : le
  chemin complet de publication sur données RÉELLES du jour, plus les
  invariants du laboratoire. C'est lui qui voit ce que les tests à
  doublures ne voient pas.
- **Règles d'arbitrage** : tout seuil qui refuse quelque chose, le
  périmètre des instruments, et toute règle restrictive sont les
  arbitrages de Vincent — l'agent construit la machinerie et chiffre,
  il ne choisit pas le niveau.

## Opérations

- Le pipeline tourne **uniquement sur un VPS EU** (les API de marché
  géo-bloquent ce conteneur de dev et les runners GitHub). Ne jamais
  « tester » une API de marché ailleurs que sur le VPS.
- Crons : smoke 05:30, brief 06:30, scan du laboratoire toutes les
  5 minutes (07:00–21:00 UTC jours ouvrés + fenêtre funding), day
  trade 13:00. Chaque runner fait `git reset --hard origin/main`
  (DATA_KEEP préserve les journaux) — c'est le seul mécanisme de
  déploiement.
- **Fichiers marqueurs** (`deploy/.trigger`, `.report`, `.qa`,
  `.probe`, `.panel`, `.preview`…) : un push qui touche le marqueur
  déclenche le workflow correspondant. Le canal `.probe` est en
  lecture seule et NE synchronise PAS l'arbre — un script de
  diagnostic qui dépend de code fraîchement mergé doit se resynchroniser
  explicitement, sinon il exécute une version périmée en silence.
- Les journaux (`data/*.jsonl`) vivent sur le VPS, hors git, sauvegardés
  quotidiennement sur la branche `vps-data-backup`.

## Dev

- Tests : `uv run --with pytest --with playwright python -m pytest
  tests -q` — `--with playwright` obligatoire, sinon 19 tests de rendu
  passent par absence.
- Boucle de ship : commit par tâche → push branche → PR → revue QA →
  merge → rebase. Voir `.claude/skills/ship/SKILL.md`.
- Un chiffre annoncé doit sortir d'une commande exécutée, jamais de
  tête. Deux comptes voisins qui ne se réconcilient pas valent tous
  les tests verts du monde.

## Glossaire

| Terme | Sens |
|---|---|
| **R** | Unité de risque : 1R = la perte si le stop est touché. Le R s'additionne ; l'argent se multiplie. |
| **net / gross** | gross = ratio avant coûts ; net = après friction (0,2R intraday, 0,1R swing). |
| **cohorte** | Population de cartes sous une même clé `(ruleset, model_id, timeframe, asset)`. |
| **raw / selected / null** | Signal brut / doublon émis si la sélection passe / bras de référence déterministe. |
| **groupe test / groupe contrôle** | Les deux côtés d'une comparaison (l'ex-« bras »). |
| **lift** | Ce que la sélection ajoute, en R par trade, mesuré selected vs raw. |
| **witness (témoin) / candidat** | Un témoin journalise sans publier ; un candidat a franchi un seuil pré-enregistré et l'aval de Vincent. |
| **veto** | Un backtest qui tue une famille ; l'absence de veto ne prouve rien, seul le forward valide. |
| **régime** | Tendance / range, classé par un routeur déterministe — jamais par le LLM. |
| **n minimum** | Taille d'échantillon sous laquelle un chiffre n'est pas une lecture (8 par côté pour la chaîne du R). |
| **référence** | Le R du groupe null — le zéro de la décomposition. |
| **frontier** | Les setups au bord du seuil de sélection — les seuls sur lesquels les bras sont en désaccord ; le N qui compte pour le verdict. |
| **shadow** | Le produit tourne mais ne publie pas. Une décision affichée (bannière), jamais une panne. |

## Où trouver le détail

- `CLAUDE.md` — le journal de décisions daté : le POURQUOI de tout.
- `docs/INTRADAY-CYCLE.md` — le cycle en sept étapes, plan de référence.
- `docs/PLAN-FINIR.md` — le plan en cours (réparer la mesure de la
  sélection), avec la condition de sortie du shadow.
- `docs/RULESET.md` — les règles versionnées + le changelog des
  naissances et morts de familles.
- `docs/RESEARCH-INTEGRITY.md` — les protocoles P1–P4 (calibration,
  findings exécutables, re-mesure, revue adversariale).
- `docs/SURFACES.md` — quel rendu affiche quel fait (anti-divergence
  entre surfaces).
- `docs/GALAXY-ROADMAP.md` — la feuille de route ; sa section Statut
  est rendue telle quelle sur le dashboard.
