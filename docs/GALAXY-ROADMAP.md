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
   fin. Ce qui valide : le FORWARD (bras témoins massifs en parallèle,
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
  06:30 UTC (filtre + BE-only 15m + scratch 48h + bras témoins).
- intraday-2.1 : **runner de détection SHIPPÉ** (scripts/intraday_scan
  .py, cron */5 auto-installé au prochain run-daily, asserté par
  health_check) — candidat funding_fade@95 BTC+ETH sans gestion,
  entrées POST-settlement uniquement (la revue du runner a brûlé un
  2e lookahead : chiffre de lancement **+0.073R/fill OOS n=20, 8/9
  grille** — les 2/3 du +0.23 précédent étaient la fuite), fill au
  close du signal, résolution Binance 5m via le walk partagé ; témoins
  absorption/vwap-causal/funding@92/SLA ; première fenêtre active :
  lundi 07:00 UTC. ~4 candidats/semaine ; lectures pré-enregistrées
  N=30 / gel +0.10R@N=40 (désormais AU-DESSUS de l'attente rejouée :
  le live doit battre son replay pour survivre) / −8R famille.
- Registre des recherches : 2.0 (2 familles mortes au gate) ;
  2.1 it.1-3 (4 familles, 1 fuite brûlée) ; it.4 audit de cadre
  (gestion retirée, barre R:R et routeur acquittés).
- Alts : verrou levé — l'extension SOL+ arrive avec l'étape 2.
- **Pivot sélection-first (2026-08-09 soir)** : candidat funding
  DÉGRADÉ en témoin (rien ne se publie) ; doctrine backtest=veto
  actée ; étude on-chain des scalpers HL profitables (PF 1.90 à 31 %
  de win rate, holds de 2-8h, entrées CONTRE le flux court terme) →
  proposition **intraday-2.2 forward lab** (docs/INTRADAY-2.2-
  SELECTION.md) notée 4/4/3 par le comex, amendements pliés (6 bras,
  hiérarchie de lectures + multiplicité, bras nul, carte spécifiée,
  smart-money par ablation). **"Go sur les 3" (Vincent, 2026-08-09)** :
  lab construit et branché le jour même — T1 sweep-reclaim + T3
  capitulation fade (`openinterests.intraday.detect22`), score de
  confluence à 6 axes + bras nul déterministe (`selection22`),
  archiveur smart-money HL toutes les ~15 min (`smart_money`),
  positionnement funding/OI/L-S en cache quotidien (`positioning`) —
  tout tourne dans `scripts/intraday_scan.py` sur le cron 5 min
  existant, tout WITNESS (rien ne se publie sur le bot agent). Lecture
  de promotion pré-enregistrée (`analysis.intraday22_read`) encore à
  construire — pas de données avant N≥40.
- Prochain jalon visible : accumulation des bras 2.2 (raw/selected/
  null, ~15-25 remplissages témoins/semaine visés) vers N=40 pour la
  première lecture de sélection ; en parallèle les témoins 2.1
  journalisent et swing-2.2 tourne.
