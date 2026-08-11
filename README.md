# OpenInterests

Système automatisé de veille et de recherche de trading BTC/ETH. Un
seul lecteur (Vincent, trader swing) ; l'agent est l'apprenant — le but
n'est pas de rendre Vincent meilleur trader, c'est de construire un
agent qui trouve et mesure des edges. Ce document explique CE QUE le
système fait, COMMENT une idée de trade devient une preuve (ou une
mort comptée), et où trouver le détail. Les décisions produit datées
et leur contexte complet vivent dans `CLAUDE.md` — ce README est la
carte, pas le territoire.

## Les deux produits

- **Brief** (`briefs/{date}-{ASSET}.md`, Telegram) : lecture de marché
  générée par un LLM à partir d'un état de marché déterministe
  (`assemble_state`), gardée par un lint et un gate d'intégrité avant
  envoi. Deux horizons sur le même bot par actif : Swing (lundi/jeudi,
  + check-in quotidien à $0) et Day Trade (13:00 UTC, jours ouvrés).
  Chaque brief publié émet des **Setup Cards** — voir plus bas.
- **Agent de trading** (bot Telegram séparé, un seul, les deux actifs) :
  événementiel — il parle quand une card se résout (post-mortem) ou
  qu'une nouvelle card entre en conflit avec une position portée.
  Aucun capital n'est engagé pendant la calibration ; l'exposition se
  lit en R (unités de risque), jamais en euros.
- **Dashboard** (page HTML servie par le VPS) : le seul endroit qui
  affiche l'ÉTAT complet — livre de positions, track record, coûts,
  santé opérationnelle. Écrit à chaque run, lu par Vincent quand il
  veut, jamais poussé.

## Comment un brief est généré

```
assemble_state()        # récupère prix, funding, OI, IV, murs de carnet…
      ↓                 # — TOUT déterministe, zéro LLM ici
generate_read()          # un LLM (Sonnet) structure une Lecture à partir de l'état
      ↓
gate = provenance + brief_lint   # chaque nombre du texte doit exister dans l'état
      ↓
render_long_form()        # le rendu (Decision Box, ladder, plan) est du CODE, jamais le LLM
      ↓
telegram.send             # envoi
      ↓
judge (Sonnet, ne bloque jamais)  # note qualité, mesure le produit dans le temps
```

Principe qui traverse tout le projet : **tout ce qui est calculable
est calculé en code, jamais généré** — le LLM lit l'état et raconte,
il ne décide ni les niveaux, ni les ratios, ni le plan.

## Les Setup Cards — la couche de mesure

Chaque brief publié émet des cartes de prédiction **immuables et
hashées** (`data/cards.jsonl`) : déclencheur, invalidation, cible,
tout chiffré au moment de l'émission — jamais extrait après coup par
un LLM, toujours dérivé de la Lecture structurée. Une carte se résout
automatiquement contre les bougies Hyperliquid/Binance, sans
intervention humaine. Le résultat s'exprime en **R** (le multiple du
risque initial : stop = 1R de perte, cible = xR de gain).

C'est la seule chose qui compte pour juger si une idée « marche » :
pas l'apparence du setup, pas qui l'a proposé — son R mesuré,
forward, sur des cartes qu'on ne peut pas retoucher après coup.

## La boucle de recherche — comment une idée devient une preuve

C'est la partie que Vincent a trouvée opaque. Voici le chemin complet,
avec l'exemple réel du sweep-reclaim (2026-08-11) qui illustre à la
fois la méthode ET ses pièges.

### 1. L'idée — n'importe quelle source

Un pattern classique de trading, une étude on-chain (comptes
Hyperliquid), un consult multi-IA (Fable/Grok/Gemini/ChatGPT), une
idée vue sur X. **La source est indifférente** — voir
`docs/IDEA-POOL.md`. Ce qui compte : peut-on la rendre falsifiable ?

### 2. La spécification — code, jamais discrétionnaire

L'idée devient un détecteur déterministe : déclencheur chiffré,
invalidation, cible, régime cible, débit attendu. Exemple : *sweep-reclaim*
— le prix balaie un extrême de session (veille/Asie/Londres), puis la
première clôture 5 min qui revient à l'intérieur du niveau est le
signal. Ce code est le MÊME qui tournera en production — le replay ne
teste jamais une version simplifiée.

### 3. Le veto backtest — un filtre, jamais une preuve

Le detecteur tourne sur l'historique (bougies 5 min, ~200 jours,
$0, une après-midi). Ligne de veto pré-enregistrée : **R net moyen <
-0.15R à N≥20 → la famille est gelée.** Doctrine (Vincent,
2026-08-09) : à N=20 hors-échantillon, l'intervalle de confiance est
d'environ ±0.4R — un backtest peut tuer un perdant évident ou une
fuite de données, il ne peut JAMAIS certifier un edge fin. Un backtest
qui ne tue pas ne prouve rien.

**Ce qui a mal tourné avec sweep-reclaim, et pourquoi c'est réparé
maintenant** : le détecteur calcule sa propre confirmation de flux
(delta CVD) et étiquette chaque setup confirmé ou non — exactement la
séparation que la version 2.0 du produit utilisait (`+0.38R` confirmé
vs `-0.38R` non confirmé, deux populations très différentes). La passe
de veto 2.2 a testé le tout comme UNE SEULE population poolée
(-0.166R) sans jamais lire cette étiquette — un bug de méthode, pas un
verdict de marché. Une fois les deux populations séparées : la
confirmée seule est VIVANTE (7 cellules de grille sur 9 passent le
seuil, positive sur la plupart), la non-confirmée seule est morte sans
appel (0/9). Détail complet : `docs/RULESET.md`, entrée du 2026-08-11.

Leçon générale : **le pooling silencieux de populations différentes
est le bug le plus dangereux dans ce genre de mesure** — c'est pour ça
que chaque veto affiche maintenant le détail par régime (tendance/range)
et, quand ça existe, par confirmation de flux.

### 4. Le bras témoin — mesure forward, zéro capital

Une famille qui survit au veto ne devient PAS un produit — elle
rejoint le laboratoire forward comme **bras témoin** : elle détecte et
journalise en continu sur le marché réel (`data/filtered_cards.jsonl`),
sans jamais être publiée ni engager de capital. Chaque déclenchement
génère une paire RAW (le signal brut) + SELECTED (le signal filtré par
les 6 axes de sélection : régime, structure, funding, OI, CVD perp,
divergence spot/perp) — le pari mesuré est souvent le LIFT de la
sélection, pas juste le déclencheur brut.

### 5. La promotion — jamais automatique

Seuil de lecture pré-enregistré : N≥15-20 par bras, R moyen positif ET
lift positif, ET l'aval de Vincent. Rien ne devient candidat (encore
moins produit publié) sans franchir cette barre — et le seuil est
défini AVANT de voir les résultats, jamais après.

### Le registre des recherches — compter les morts honnêtement

Chaque idée testée qui échoue est comptée (`docs/RULESET.md`,
changelog) : mort #7, #8… Doctrine (`docs/GALAXY-ROADMAP.md`) : 1-5%
des idées survivent chez les meilleurs chercheurs — un registre qui ne
compte que les survivants ment sur ses chances. `docs/IDEA-POOL.md`
est la file d'attente des idées PAS ENCORE testées, organisée par
convergence entre voix IA indépendantes (un signal de qualité faible
mais réel).

## Glossaire rapide

| Terme | Sens |
|---|---|
| **R** | Unité de risque : 1R = la perte si le stop est touché. Toute performance se lit en R, jamais en €, pendant la calibration. |
| **net / gross** | gross = R:R avant coûts ; net = après friction (slippage + fees estimés, en R). |
| **N** | Nombre d'échantillons (setups résolus). En dessous de 20, aucune lecture n'est fiable. |
| **OOS** | Out-of-sample — testé sur des données hors de la fenêtre qui a servi à choisir les paramètres. |
| **witness / candidat** | Un bras témoin journalise et se mesure sans jamais être publié ; un candidat a franchi le seuil de promotion et peut un jour porter du capital. |
| **raw / selected** | raw = le déclencheur brut ; selected = le même setup filtré par les axes de sélection. La paire mesure le lift de la sélection. |
| **grade** | Étiquette de qualité posée AU MOMENT de la détection (ex : confirmation de flux B/C) — distincte de la sélection, qui s'applique après. |
| **régime** | Tendance / range, classé par un routeur déterministe — jamais par le LLM. |
| **veto** | Un backtest qui tue une famille ; l'absence de veto ne prouve rien, seul le forward valide. |

## Où trouver le détail

- `CLAUDE.md` — le journal de décisions daté, la source de vérité sur
  le POURQUOI de chaque choix produit.
- `docs/GALAXY-ROADMAP.md` — la feuille de route et son état d'avancement.
- `docs/RULESET.md` — les règles versionnées + le changelog qui
  enregistre chaque naissance/mort de famille de setup.
- `docs/IDEA-POOL.md` — la file d'idées de trade en attente de test.
- `docs/INTRADAY-2.2-SELECTION.md` — la spec du laboratoire forward en cours.
- `docs/SURFACES.md` — quel rendu affiche quel fait (utile pour éviter
  les incohérences entre surfaces).

## Opérations, en bref

Le pipeline tourne UNIQUEMENT sur un VPS EU (les API de marché
bloquent géographiquement ce conteneur de dev et les runners GitHub).
Crons quotidiens (brief 06:30 UTC, day trade ~13:00 UTC) font un
`git reset --hard` vers `origin/main` avant de lancer — c'est le seul
mécanisme qui synchronise le code déployé. Le canal `deploy/.probe`
sert aux diagnostics en lecture seule (jamais pour des actions de
production) ; toute sonde doit se resynchroniser explicitement au
dernier `main` si elle veut exécuter du code fraîchement mergé, sinon
elle tourne silencieusement sur une version périmée.
