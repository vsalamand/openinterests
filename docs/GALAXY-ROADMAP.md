# La galaxie d'agents — feuille de route de référence

Adoptée le 2026-08-09 (Vincent : *"une galaxie d'agents qui track
bitcoin et altcoins à la recherche de setups pour trader en quasi
autonomie avec un edge positif"* — « Ok pour ton plan. Go. »). Ce
document est LA source de vérité de l'avancement : sa section
**Statut** est mise à jour à chaque batch shippé et le dashboard la
rend telle quelle — l'état du plan est lisible à tout moment à l'URL
du dashboard, sans rien demander à personne.

## La doctrine (les 4 leçons, gravées)

1. **L'avantage de données d'abord** : un setup ne se dessine que là
   où nous avons un angle que le marché n'a pas (archive liquidations
   baleines HL, murs de carnet échantillonnés, funding croisé,
   calendrier+IV). Le savoir public sur données publiques est arbitré.
2. **Multi-instruments par défaut** : toute famille naît
   symbole-paramétrée ; un backtest mono-instrument est une
   simplification à justifier, plus l'inverse.
3. **L'usine avant la stratégie** : le pipeline
   fetch → détecte → replay → gate → journal forward teste une thèse
   en une après-midi pour ~0 $. On investit dans son débit, pas dans
   la perfection d'une idée.
4. **Le volume d'idées** : 1-5 % des hypothèses survivent chez les
   meilleurs. Un backlog d'hypothèses vivant, des morts rapides et
   comptées (le registre des recherches), zéro attachement.
5. **Le backtest est un VETO, jamais une preuve** (Vincent,
   2026-08-09 : *"on change l'objectif des backtests. Ils ne servent
   plus à valider des setups et le plan. C'est un outil de veto mais
   pas central dans la prise de décision"*). Le calcul de puissance
   est la raison : à n=20 OOS, l'IC est ±0,4R — le replay peut tuer
   les gros perdants et les fuites, il ne peut certifier aucun edge
   fin. Ce qui valide : le FORWARD (groupes témoins massifs en parallèle,
   $0, lectures pré-enregistrées) + les données qu'on contrôle de bout
   en bout. Un gate qui « passe » n'autorise plus un lancement à lui
   seul ; un gate qui échoue lourdement reste un veto.

Posture temps/capital (Vincent, 2026-08-09) : le temps est l'actif le
plus rare ; un lancement avec un PETIT capital est un coût
d'apprentissage acceptable le moment venu — CAPITAL-RULES.md reste le
cadre (taille minuscule, kill-switch), la lenteur cérémonielle n'en
fait pas partie.

## Les instruments (verrou levé 2026-08-09)

- **Actifs** : BTC, ETH (maintenant) → SOL et les alts les plus
  liquides de Binance (même API, coût d'ajout ~nul) — le refus SOL du
  gel de périmètre est LEVÉ par Vincent.
- **Watchlist RWA** (Vincent : *"on peut même aller sur les RWA —
  stocks et commodities onchain"*) : actions et matières premières
  tokenisées — en exploration ; exige de nouveaux adaptateurs de
  données et une étude de liquidité/oracles avant toute famille.

## Les étapes

| # | Étape | Contenu | Sortie |
|---|---|---|---|
| 1 | **Usine sur 2 instruments** (en cours) | swing-2.2 live ; expérience intraday-2.1 parallèle BTC+ETH (candidat funding_fade sans gestion + témoins par régime) ; runner de détection $0 | cartes forward qui s'accumulent |
| 2 | Débit d'idées + alts | backlog d'hypothèses auto-replayées par le gate ; ajout SOL + alts liquides ; familles temporelles par instrument | 2-3 candidats de plus |
| 3 | Familles à avantage de données | cascade liquidations sur l'archive HL, événementiel CPI/FOMC, carnet d'ordres ; RWA si l'étude passe | l'edge défendable |
| 4 | Exécution + autonomie | app exécuteur (CAPITAL-RULES), petit capital par stratégie forward-prouvée, autonomie croissante par la clause de gouvernance | la galaxie |

## Statut (mis à jour à chaque batch — rendu sur le dashboard)

- Étape courante : **1**
- swing-2.2 : ruleset actif, premier run produit lundi 2026-08-11
  06:30 UTC (filtre + BE-only 15m + scratch 48h + groupes témoins).
- **intraday-2.2 forward lab : SHIPPÉ** (go Vincent sur la proposition
  v2.2, comex 4/4/3) — sélection-first, tout-témoin, rien ne se
  publie. Triggers **T3 capitulation fade + T4 impulse-pullback**
  (T4 ajouté 2026-08-10 : 2 rounds comex notés — 4/4/2 au round 2 —
  puis veto pass NON-veto ; son doublon selected est noté sur le
  MIROIR momentum des 6 axes gelés — deux couches de sélection,
  chacune mesurée contre son propre groupe raw) × BTC/ETH ×
  raw/selected + groupe null hash-seedé. Holds 2-8h, expiry 8h, aucun
  add, SELECT_MIN 4, axe injugeable = défavorable. Vetos du registre :
  **T1 sweep-reclaim** (−0.166R net n=85, mort n°7) et **T2
  absorption-à-structure** (−0.213R net n=24, négatif même brut —
  2e mort de la famille range, n°8). Lecture honnête de T4 au replay :
  −0.082R net n=97 ≈ groupe null, MAIS slice trending +0.049R — le pari
  mesuré, c'est le lift de la sélection momentum, en forward. Détection intraday/detect22.py,
  runner scripts/intraday_scan.py (cron */5 existant, stamp
  intraday-2.2), résolution Binance 5m via le walk partagé. Première
  fenêtre active : lundi 2026-08-11 07:00 UTC. Lecture PRIMAIRE
  pré-enregistrée : lift selected-vs-raw poolé à N≥40 fills ;
  promotion = N≥15/groupe + mean R > 0 + lift > 0 + go Vincent ; −8R
  par groupe auto-stop. Le candidat 2.1 (funding_fade) est retiré
  SANS avoir journalisé une carte (cron jamais actif — funding jugé
  le moins fiable des indicateurs).
- **Archiveur smart-money : DÉMARRÉ** — la watchlist des scalpers HL
  profitables (analysis/hl_traders.py → data/hl_watchlist.json) est
  pollée toutes les 15 min (clearinghouseState) vers
  data/hl_smart.jsonl (heartbeat + positions). Axe de sélection par
  ablation pré-enregistrée seulement, après ~4 semaines d'archive.
- Registre des recherches : 2.0 (2 familles mortes au gate) ; 2.1
  it.1-3 (4 familles, 2 fuites brûlées) ; it.4 audit de cadre
  (gestion retirée, barre R:R et routeur acquittés) ; 2.1 candidat
  retiré pré-lancement (doctrine sélection-first) ; T1 hold-hours
  veto au replay 2.2 (mort n°7) ; T2 absorption-à-structure veto
  (mort n°8 — la famille range meurt une 2e fois ; T3 couvre les
  jours ranging par son groupe raw, la couverture se mesure au lieu
  de se décréter).
- Alts : verrou levé — l'extension SOL+ arrive avec l'étape 2.
- Prochain jalon visible : premiers fills témoins 2.2 dans la semaine ;
  première lecture de lift à N≥40 (~2-3 semaines) ; refresh
  hebdomadaire de la watchlist smart-money.
