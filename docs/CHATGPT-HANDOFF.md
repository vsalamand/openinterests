# CHATGPT-HANDOFF · OpenInterests · état au 2026-08-31

Dérivé du repo réel (commit indiqué en pied). Rôle de ce document : donner à
un reviewer adversarial indépendant un état compact, exact et auditable.
**Ce n'est ni une roadmap ni une analyse — la spec gelée fait foi.**

---

## A. Mission

Construire une machine de trading **directionnel sur Hyperliquid** capable de
générer du R net réel et durable et, à terme, d'améliorer ce R continuellement
**sans permettre au research de contaminer le capital déjà en production**
(vision long terme : architecture champion/challenger — contexte seulement,
rien n'en est construit ni spécifié).

**`ROADMAP-V5.2.md` est l'Experiment #1 / bootstrap** de cette machine, pas son
architecture définitive. Sa mission bornée : déterminer vite et proprement si
deux hypothèses directionnelles simples (H1/H2) produisent un portefeuille
crédible et économiquement viable méritant un petit capital réel.
**Verdict rendu : KILL K1 (voir §E).**

## B. Source of truth

Ordre de priorité en cas de contradiction :

1. **`docs/ROADMAP-V5.2.md`** — spec gelée, sha256 épinglé dans
   `docs/v5/FREEZE.json` (`4632e956…`).
2. **`docs/PREREGISTRATIONS.jsonl`** — registre append-only ; deux entrées
   actives de type `protocol_freeze` : `protocol-v5.2-freeze` et
   `experiment-1-arbitrages` (5 entrées plus anciennes = époque v4, legacy).
3. **`docs/v5/`** — artefacts d'exécution : `FREEZE.json`, `LOOKS.jsonl`
   (registre des regards), `C2-research-readout.json` (lecture complète),
   `EXPERIMENT-1-VERDICT.md`, `ARBITRAGES.md`, `hl-census-2026-08-31.json`.
4. `CLAUDE.md` (mémoire opérationnelle) et `README.md` — dérivés, jamais
   au-dessus de 1-3.

**Historique, jamais décisionnel** : `docs/archive/` (époque v1→v4),
`docs/ROADMAP-V5.md` et `V5.1.md` (trace d'audit des deux revues destructives ;
restent dans `docs/` uniquement parce que FREEZE.json épingle leurs hashes à
ces chemins), et tout le code legacy (§D). Un document qui parle de briefs,
cartes, panel, comex, confluence, veto ou Binance spot est d'époque révolue.

## C. Invariants actifs (dérivés de V5.2, annexe A — libellés abrégés)

1. Zéro LLM dans le chemin de décision ou d'exécution.
2. Une seule fonction de résolution, importée par backtest et live, sans
   branche de mode.
3. Décisions publiées immuables et hachées.
4. Substrat de vérité = Hyperliquid ; donnée exogène seulement sur
   contribution marginale démontrée.
5. **Une feature non backfillable n'entre pas dans une stratégie** (elle se
   collecte en avant et attend son historique).
6. Grandeur primaire unique : `R_an` sur la série des R **journaliers** du
   portefeuille ; l'espérance par trade est descriptive.
7. Instrument d'inférence unique : bootstrap stationnaire, bloc
   `L = 2 × durée de détention mesurée en C1` ; maxDD sur trajectoires 365 j.
8. **La recherche ne connaît pas `r`** (risque/trade) ; `r` dérive de la
   tolérance de drawdown et du maxDD robuste, après l'étape E.
9. La cadence n'est jamais un seuil de kill.
10. Toute contribution marginale se lit contre un témoin, jamais contre zéro.
11. Aucun target fixe sur une stratégie de tendance.
12. Résultats publiés sous 3 modèles de fill × 2 modèles de stop ;
    **`pessimistic` croisé au pire stop décide**.
13. Trois classes d'analyse (confirmatoire / descriptive / validité) ; seule
    la confirmatoire fonde une acceptation et consomme la multiplicité
    (Bonferroni, correction `α/(k×m)`).
14. **Budget de regards : 3 évaluations d'issue sur research, sans exemption**,
    toutes journalisées (`docs/v5/LOOKS.jsonl`) avant de toucher `R`.
15. Univers relatif (top-N), point-in-time ; profondeur et listing depuis les
    bougies **1d**, jamais 4h.
16. Contamination point-in-time connue = déclarée, neutralisée, sensibilité
    publiée.
17. Portefeuille = résultat de mesure ; poids **toujours** égaux en risque par
    trade (fragiles à r/2) ; la sélection ne décide que l'appartenance.
18. Hypothèse « fragile » (pire 5 j > R_an) : jamais jambe unique, poids /2.
19. **Le protocole ne se modifie jamais pour faire passer un critère** ; toute
    révision = nouvelle version hashée qui invalide les résultats antérieurs.
20. `UNKNOWN` n'est jamais `FLAT` ; la clé d'exécution n'est jamais la clé
    maître.
21. Aucune dépendance unique à GitHub Actions pour la surveillance.
+ Invariant directeur (partie 0) : toute décision s'arbitre par « augmente-t-elle
matériellement la probabilité de R réel et durable, à coût et risque
d'overfitting donnés ? » — défaut = ne pas faire.

## D. Architecture réellement présente

| Composant | Chemin | Statut |
|---|---|---|
| Ingestion/archive HL (4h/1d/1h, funding, snapshot forward) | `scripts/archive_hl.py` → `data/hl/*.jsonl.gz` | **WORKING** (cron quotidien PAS déployé — manuel) |
| Univers point-in-time hebdo (top-25, profondeur 1d, délistés inclus) | `src/openinterests/research/exp1/universe.py` | **WORKING** (3 tests bloquants verts) |
| Signaux H1/H2/C0 | `exp1/signals.py` | **WORKING** |
| Résolveur unique (fill, stops, funding, marks journaliers) | `exp1/engine.py::resolve_trade` | **WORKING** (golden-pinned) |
| Fills/friction (3 modèles × 2 stops, barème par rang) | `exp1/engine.py` | **WORKING** |
| Stats (bootstrap stationnaire, R_an, SR, maxDD-365j) | `exp1/stats.py` | **WORKING** |
| Recensement C1 (sans R) + évaluation C2/E + registre de regards | `exp1/run.py` | **WORKING** |
| Pré-enregistrement append-only | `src/openinterests/research/prereg.py` | **WORKING** |
| **Portefeuille / découverte (étape E : addition séquentielle, a priori vs sélectionné, stress capacité, dérivation `r`)** | — | **NOT BUILT** (E n'a pas tourné : K1 à C2) |
| **Exécuteur HL / machine à états / réconciliateur / kill switch** | — | **NOT BUILT** (étape F, jamais atteinte) |
| Journalisation exp1 (looks, readouts, verdict) | `docs/v5/` | **WORKING** |
| Monitoring VPS (watchdog, health_check, smoke) | `deploy/` | **WORKING** mais **surveille le pipeline legacy**, pas exp1 |
| CI | `.github/workflows/tests.yml` (+ backup/runner/envsync/notify/run-now) | **PARTIAL** (quota Actions épuisé, retour 2026-09-01 ; schedules du produit legacy retirés) |
| Pipeline v4 (brief, cartes, detect21/22, veto, panel, renderers, analysis/) | reste de `src/`, `analysis/` | **LEGACY — QUARANTAINE** : encore exécuté par les crons du VPS ; ne jamais l'utiliser pour V5.2 ; décommissionnement = décision Vincent en attente |

## E. État d'exécution (chemin V5.2 partie 11)

| Étape | Statut | Gate observé | Artefact / commit |
|---|---|---|---|
| **A** archivage | **DONE (bougies) / IN PROGRESS (funding)** | PASS : 902 840 bougies 4h, 225 coins ≥1000, 0 trou, 0 doublon (critère ≥800k/≥200) | `e1bfdef` ; funding ~29/233 committé, backfill repris après un mort sur HTTP 429 (`0de0ba8`) |
| **B** moteur | **DONE** | Jeu doré écrit AVANT le moteur : 8/8 verts ; un désaccord résolu — la dérivation MANUELLE avait tort (mécanisme R-07, documenté dans le test) | `e1bfdef` |
| **C1** recensement | **DONE** | PASS : H1 621 / H2 655 / C0 462 entrées (≥50) ; aucun pivot ; **C_min = 2 000 $** ; L = 14 j | `21af5a0` |
| **C2** écran | **DONE → KILL K1** | Aucune hypothèse à `R_an>0` et `SR>0,3` ponctuels. H2 **réfutée** (hi90 = −0,19/−0,29 < +0,3 sous les deux stops). H1 éliminée non réfutée (hi90 +0,59). C0 (témoin bêta de régime) : **+100R/an, SR 1,13** | `docs/v5/C2-research-readout.json`, `EXPERIMENT-1-VERDICT.md`, `21af5a0` |
| **D** validité | **NOT STARTED — court-circuitée par K1** (elle valide un C2 positif) | — | — |
| **E / E′ / F / G / H** | **NOT STARTED — KILLED par K1** | — | — |

Chiffres clés C2 (modèle décisionnel = pessimistic × pire stop, research
2024-05-20 → 2025-08-31) : H1 R_an −29,2 / SR −0,34 ; H2 R_an −63,8 / SR
−1,26 ; C0 R_an +100,2 / SR +1,13. **H1 est négative même sous le fill
optimiste** (−4,7 à −13,2) : ce n'est pas une histoire de friction.

## F. Hypothèses et gates (tels que gelés)

**H1 tendance** : clôture 4h au-delà du Donchian-55 (fenêtre PRIOR) **et**
`ret_30j` (1d) de même signe → entrée à l'ouverture 4h suivante ; stop initial
2,5×ATR(14) ; sortie trailing Donchian(20) opposé ; expiration 60 bougies ;
aucun target fixe. **H2 reversal** : `ret_6 < −3×ATR` (long) **et** régime 1d
haussier de l'instrument (`close_1d > SMA50_1d`) ; symétrique short ; sortie
SMA20, stop 2,0×ATR, expiration 12. **C0 témoin** : long à risque égal chaque
instrument dont le régime 1d est haussier ; par instrument ; long-only (limite
déclarée : ne témoigne pas du côté short). Une position par (coin, hypothèse).

**N1 (C2)** : continuer si `R_an > 0` ET `SR > 0,3` en ponctuel ; réfuter si
borne haute 90 % bootstrap de `SR` < 0,3. Caractéristiques opératoires
pré-enregistrées : une bonne hypothèse (SR vrai 0,8) échoue ~29 % du temps ;
une nulle passe 37 %.
**N2 (E)** : signe conservé ; magnitude ≥ 50 % de l'IS ; positif sur ≥ 2 des 3
sous-périodes de 4 mois (datées) ; `R_an/maxDD_robuste ≥ 0,4` ; le
portefeuille bat C0 en ponctuel. `maxDD_robuste = max(Q95 bootstrap research
sur 365 j, maxDD observé validation)`.
**N3** : borne basse 95 % de `R_an` > 0 sur **holdout + forward uniquement**,
Bonferroni sur le registre confirmatoire.
**Kills** : K1 = aucun survivant N1 (observé). K2 = dégradation totale à N2 ou
ratio < 0,4 ou portefeuille ≤ C0. K3 = écart de suivi > 0,10R sur ≥ 60 trades
sans cause corrigée. K4 = DD live > 1,25 × tolérance (25 %). K5 = à 12 mois
live : profit < opex, OU ratio live < 0,3, OU rendement à `C_max` < `J×V+opex`
(= 6,2 %/an aux arbitrages actuels).

**⚠ INCOHÉRENCE MÉCANIQUE CONNUE, NON CORRIGÉE (signes)** : la porte 25 k$
écrit `R_modélisé − R_réalisé < 0,05R` (sous-performance bornée — direction
correcte), mais K3 et la porte H écrivent `R_réalisé − R_modélisé` — **tel
qu'écrit, K3 se déclencherait sur une SURperformance**. L'intention évidente
est l'écart de sous-performance (ou |écart|) partout. Non corrigé parce que la
spec est gelée et que G/H sont à des mois ; la correction exige un amendement
hashé AVANT l'étape G. Un reviewer ne doit pas résoudre ce signe
silencieusement.

## G. Capital et économie (arbitrages Vincent, 2026-08-31, annexe G)

`C_max = 100 000 $` (taille **cible** capacité/viabilité — jamais le capital
d'entrée) · `J = 15 j/an` · `V = 400 $/j` → barre K5(c) = **6,2 %/an net à
`C_max`** · tolérance DD = **20 %** (K4 à 25 %) · H3 reste T2 tant que T1 n'a
pas de survivant · doctrine du pari borné **acceptée**.

**Capital d'entrée** : la spec gelée le nomme **`C_min`** (le handoff de
Vincent dit `C_probe` — même objet, noms différents, pas de conflit de fond) :
plus petit capital, arrondi aux 500 $ sup., où ≥ 90 % des signaux survivent à
la règle d'arrondi (`szDecimals` ≤ 10 % de déplacement de risque), notionnel
min 10 $, `N_max` finançable. **Mesuré en C1 : `C_min` = 2 000 $** (survie
100 % sur toute la courbe 2-10 k$). Échelle : `C_min` → 10 k → 25 k → 50 k →
100 k, preuves par porte inchangées.

## H. Données

- **Rétention HL mesurée** (fenêtre glissante ~5 000 bougies, non paginable —
  une fenêtre ancienne explicite renvoie 0) : 1m 3,5 j · 5m 17,4 j · 15m 52 j ·
  1h 209 j · **4h 833 j** · 1d depuis le listing. **~1 060 bougies 4h de
  l'univers meurent par jour sans archivage quotidien** — cron VPS pas encore
  déployé, c'est la dette d'infra n°1.
- **Archivé** (`data/hl/`, committé) : 902 840 bougies 4h / 223 804 1d /
  1 143 402 1h, 233 perps **délistés inclus** (les délistés servent encore leur
  historique complet — vérifié 10/10 ; l'archive est l'assurance contre une
  purge). Funding horaire : backfill 2023-05→ en cours (~29/233 committés,
  BTC/ETH/SOL complets, ~114 trous horaires/3,3 ans chacun ≈ 0,4 %).
- **Backfillable** : OHLCV 1d/4h, funding horaire. **Non backfillable**
  (instantané seulement — collecte forward démarrée le 2026-08-31,
  `forward_*.jsonl.gz` : OI, mark, funding cross-venue) : OI, carnet L2, mark
  price, bande de trades. Donc CVD/OI-delta/liquidations = « collecter
  maintenant, tester en 2027 », par contrainte de calendrier de données.
- **Point-in-time** : univers relatif top-25 par volume médian 30 j
  **reconstruit des bougies** (`v×close` ; vérifié ≡ `dayNtlVlm` à 1,00) ;
  profondeur/listing depuis les 1d ; l'univers ne gate que les ENTRÉES ;
  délisting = clôture forcée à la dernière bougie. Contaminations déclarées :
  `max_leverage`/`szDecimals` non historiques (filtre levier désactivé,
  sensibilité due) ; **aucun historique de mark → le modèle de stop ne sera
  jamais exact** (borné par « pire des deux modèles décide », `markPx`
  archivé en avant).
- Frais vérifiés : taker 0,045 %, maker 0,015 %, funding horaire. Fenêtres :
  research 2024-05-20→2025-08-31 · validation →2026-05-31 · holdout
  →2026-08-31 (verrou temporel dans `run.evaluate`).

## I. Tests et reproductibilité

- **Exp1 : 8/8 verts** — `python3 -m pytest tests/test_exp1_golden.py
  tests/test_exp1_universe.py -q`. Golden deck dérivé à la main AVANT le
  moteur ; tests bloquants univers (no-future, no-missing-past, replay-stable)
  et invariance par préfixe des features (anti-look-ahead).
- Suite complète : ~1 325 tests collectables ; **sur la machine locale
  (Python 3.9) : 1 191 passent, 95 échouent + 19 erreurs de collection —
  100 % environnemental** (syntaxe `X | None` runtime, suite écrite pour le
  Python du VPS ; vérifié identique sur arbre propre). Ne pas « corriger ».
- Anti-leakage prévus à l'étape D (permutation pipeline + préfixe) : **jamais
  exécutés** — D court-circuitée par K1 (elle valide un C2 positif).
- Reproductibilité : spec hashée (FREEZE.json), prereg append-only avec
  `fixed_by` = sha du commit, regards journalisés, seed bootstrap fixe
  (20260831), archive immuable append-only.
- CI : `tests.yml` actif (quota revient 2026-09-01). Legacy : schedules
  retirés (`d3ff332`).

## J. Risques ouverts

| # | Risque | Impact | Mitigation existante | Statut |
|---|---|---|---|---|
| 1 | **Signes incohérents K3/porte-H vs porte 25 k$** (§F) | Un gate live inversé | Signalé ; G/H à des mois | **CORRIGÉ — amendement hashé 2026-08-31 (autorisation Vincent)** |
| 2 | Cron d'archivage quotidien non déployé sur VPS | ~1 060 bougies 4h/jour perdues définitivement | Runs manuels pendant la session | **OUVERT — dette n°1** |
| 3 | Pipeline legacy VPS encore actif (brief shadow, scans) | Dépense quotidienne pour un produit supprimé par V5.2 ; surface d'accident | Quarantaine documentée ; schedules Actions retirés | OUVERT — décision Vincent |
| 4 | Budget de regards : 4 exécutions journalisées pour 3 | Aucun sur le verdict (K1 : nulle acceptation) ; leçon d'outillage | Anomalie déclarée au verdict ; « 1 évaluation = 1 regard » à coder avant Exp2 | DÉCLARÉ |
| 5 | Funding incomplet au moment de C2 (29/233) | Biais OPTIMISTE (coût manquant) → K1 robuste ; +100R du témoin = borne basse... et surestimée côté coût | Backfill en cours ; sens du biais déclaré | EN COURS |
| 6 | Étape D jamais exécutée | Le verdict K1 n'a pas eu son contrôle anti-fuite (une fuite fabrique des edges POSITIFS — risque faible sur un résultat négatif) | Tests de préfixe verts en continu | ACCEPTÉ (protocole) |
| 7 | Stops backtest sur bougies de transactions, triggers HL sur mark | Backtest prend trop de stops ; irréductible sans historique de mark | Pire-des-deux-modèles décide ; `markPx` archivé forward | DÉCLARÉ, IRRÉDUCTIBLE |
| 8 | C0 sous-exposé (ré-entrée seulement au flip de régime après expiry 60 bougies) | Son +100R/an est une borne BASSE → renforce le verdict, mais chiffre imprécis | Déclaré au verdict | DÉCLARÉ |
| 9 | Suite legacy non exécutable localement (Python 3.9) | Perte de filet sur le code quarantainé | CI VPS/Actions ; exp1 isolé et vert | ACCEPTÉ |
| 10 | `C_min` = 2 000 $ calculé à `r` provisoire 0,5 % | Si `r` dérivé à E diffère, `C_min` bouge | Règle mécanique re-lisible avec le `r` dérivé | DÉCLARÉ (sans objet tant que K1 tient) |

## K. Prochaines actions (déterminées par l'état actuel — rien de nouveau)

1. Terminer le backfill funding (233 coins) et committer l'archive.
2. Déployer le cron VPS quotidien `archive_hl.py` (bloqué : accès VPS/Actions).
3. Décision Vincent : décommissionnement du pipeline legacy VPS.
4. **Décision Vincent : Experiment #2** (retour à l'objectif supérieur ; le
   seul survivant mesuré de C2 est le témoin C0 lui-même — c'est une donnée,
   pas une proposition).
5. Avant toute étape G future : amendement hashé du signe K3 (risque n°1).

---

## Protocole Claude ↔ Vincent ↔ ChatGPT

**Vincent** — owner. Décisions de capital, drawdown, arbitrages métier,
GO/STOP quand la spec exige un humain.
**Claude/Fable** — builder principal. Repo, code, données, tests, exécution ;
applique la spec gelée ; produit résultats et artefacts ; **évalue
indépendamment chaque objection du reviewer**.
**ChatGPT** — reviewer adversarial indépendant + conseiller stratégique/risque.
Cherche : erreurs logiques, contamination, leakage, degrés de liberté cachés,
erreurs statistiques, divergences spec/code, risques d'exécution,
interprétations abusives. Ne modifie pas la spec ; ne propose pas de nouvelle
stratégie en reviewant un résultat V5.2.

> **La spec gelée et les données ont autorité. Ni Claude ni ChatGPT n'ont
> autorité par eux-mêmes.**

Toute objection ChatGPT est instruite par Claude :
`VALID → correction` · `INVALID → justification écrite` · `UNCERTAIN →
escalade à Vincent`.

## Format des checkpoints (à transmettre tel quel)

```
### CHECKPOINT
Stage: <A..H | clean | amendement>
Commit: <sha>
Status: DONE / BLOCKED / KILL

### RESULT      <chiffres, pas d'adjectifs>
### GATE        <règle gelée citée + observé + verdict>
### CHANGES     <fichiers/diff résumé>
### TESTS       <commande + résultat exact>
### ANOMALIES   <toutes, même sans conséquence>
### DECISIONS REQUIRED   <uniquement ce qui exige Vincent>
### ARTIFACTS TO REVIEW  <chemins exacts pour revue indépendante>
### NEXT        <déterminé par la spec, pas proposé>
```

Aux checkpoints critiques, fournir à ChatGPT : le diff des fichiers touchés,
le readout JSON complet (pas un résumé), l'entrée LOOKS correspondante, et la
section de spec qui définit le gate invoqué.

## Quoi envoyer, par type de conversation (guide opérateur)

**Base du Project ChatGPT** — chargée une fois, à RAFRAÎCHIR seulement quand
l'un d'eux change (un gel, un verdict, un amendement) :
`CHATGPT-HANDOFF.md` · `ROADMAP-V5.2.md` · le protocole d'expérience gelé en
cours · `PREREGISTRATIONS.jsonl` · `docs/v5/FREEZE.json` · les
`EXPERIMENT-*-VERDICT.md` · `docs/PILOTAGE.md`. Fichiers **vivants** (se périment
vite) : `PILOTAGE.md`, `LOOKS.jsonl`, `FREEZE.json`, `PREREGISTRATIONS.jsonl`.

| Situation | À envoyer | À NE PAS envoyer |
|---|---|---|
| **Checkpoint d'étape** (readout C1/C2/E…) | Le bloc `### CHECKPOINT` fourni par Claude, verbatim + le readout **JSON complet** + `LOOKS.jsonl` + le census amont + la section §gate du protocole gelé | Un résumé du readout ; toute interprétation |
| **Revue d'un nouveau protocole** (proposition ExpN) | Le seul document de proposition + une ligne : « la base du Project est à jour au commit `<sha>` » | Les vieilles roadmaps, `docs/archive/` |
| **Retour d'instruction** (après VALID/INVALID/UNCERTAIN de Claude) | Le texte d'instruction de Claude, verbatim + le diff des fichiers modifiés (`git show <sha>`) | Une reformulation |
| **Question stratégique/risque** (hors protocole, ex. « Exp3 ou clôture ? ») | `docs/PILOTAGE.md` frais + la question + le rappel de rôle : « conseil stratégique, pas de nouveau protocole ni d'accès aux outcomes scellés » | Les readouts scellés (Holdout-2) |
| **Anomalie/incident** | Description factuelle + commit + artefact concerné + le sens du biais si connu | Un correctif déjà décidé (l'instruction vient après la revue) |
| **Amendement de spec** | Le diff exact avant/après + la justification + le nouveau hash | — |

**Trois règles transverses** : toujours citer le commit sha ; toujours le JSON
complet plutôt qu'un résumé ; jamais rien de `docs/archive/` ni des readouts
de fenêtres scellées.
