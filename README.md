# OpenInterests

**Une app pour aider les traders à suivre facilement un process de trading de
bout en bout, de la découverte des opportunités à l'exécution, en passant par
la préparation du trade et la gestion du risque.**

L'utilisateur décide toujours : l'app cherche, calcule, prépare et suit ;
aucun ordre ne part sans sa confirmation. Hyperliquid est la première venue
d'exécution et la première source de données.

---

## Le parcours

| Étape | Dans l'app |
|---|---|
| Découvrir | **Markets** : les assets en colonnes et métriques combinables |
| Comprendre | la **page de l'asset** : graphique, faits, niveaux |
| Préparer | un trade **Long ou Short**, **Market ou Limit** ; **Entry, Stop et Target** en saisie libre ou par les aides de prix |
| Dimensionner | la taille découle des réglages **Capital and Risks** du **Profil** |
| Exécuter | l'ordre part après la décision de l'utilisateur, sur Hyperliquid |
| Suivre | ordres et positions : modifier les prix, réduire, clôturer |
| Retrouver | les résultats dans le **Journal** |

**Où on en est** : Testnet est l'environnement de test permanent ; seuls les
trades manuels sont présentés, les stratégies sont en pause ; Mainnet garde
ses propres protections et son propre GO. Ce qui est en service, daté, et la
prochaine décision : **[`docs/PILOTAGE.md`](docs/PILOTAGE.md)**.

---

## Ce qui fait autorité

| Question | Source |
|---|---|
| Où en est le produit, quelle est la prochaine décision ? | [`docs/PILOTAGE.md`](docs/PILOTAGE.md), le seul document de l'état courant |
| Que doit faire le chantier en cours ? | le mandat que PILOTAGE désigne, sous [`docs/machine/`](docs/machine/) — aujourd'hui [`MANUAL-TRADE-PROCESS-MANDATE.md`](docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md) |
| Comment livrer, tester, merger, déployer ? | [`docs/LIVRAISON.md`](docs/LIVRAISON.md) |
| Ce qui protège le compte et le capital | [`docs/CONTRAT-CAPITAL.md`](docs/CONTRAT-CAPITAL.md) (protégé par empreinte) · [`docs/machine/MOMENTUM-TESTNET.md`](docs/machine/MOMENTUM-TESTNET.md) (exécution sur Testnet) · [`docs/machine/MAINNET-READINESS-PLAN.md`](docs/machine/MAINNET-READINESS-PLAN.md) |
| Les règles de travail des agents | [`CLAUDE.md`](CLAUDE.md) |
| Puis-je supprimer ou dois-je reconstruire ce composant ? | [`docs/BRIQUES.md`](docs/BRIQUES.md) |
| La carte complète de `docs/` | [`docs/README.md`](docs/README.md) |

---

## Le code en 30 secondes

```
src/openinterests/research/momentum_breakout/   l'app : pages (Markets, asset, Positions, Journal, Profil),
                                                 préparation du trade, risque, négociant, Telegram
src/openinterests/research/strategies/          faits de Markets, aides de prix, moteur et Builder des
                                                 stratégies (en pause)
src/openinterests/research/machine/             noyau d'exécution Hyperliquid et chaîne d'approbation, hérités
                                                 de Machine (l'ancien produit, voir l'histoire)
src/openinterests/research/manual.py            le trade manuel, sans stratégie
scripts/machine/                                points d'entrée des services (serveur web, négociant, faits…)
deploy/                                         unités systemd du VPS et deploy/update.sh
tests/                                          la suite ; tests/fixtures/ porte les écrans et textes validés
```

Les noms `research` et `momentum_breakout` viennent d'époques antérieures et
ne décrivent plus le produit ; leur renommage est un chantier distinct.

---

## L'histoire

Le projet a été successivement un produit éditorial (briefs, cartes), une
machine de recherche d'edge sous protocole gelé (V5.2, expériences 1 à 3,
toutes closes) et son exécuteur, **Machine** (« Machine V2 »), puis un
catalogue de spécialistes. L'app réutilise des composants de Machine — le
noyau d'exécution, la chaîne d'approbation — mais Machine n'est ni un cadrage
produit ni une autorité : [`docs/README.md`](docs/README.md) §3 sépare ce qui
est réutilisé de ce qui est histoire. Ces époques ne décrivent
plus le produit.

- Tout ce que le produit n'utilise plus — la recherche d'edge, Machine, les
  chantiers abandonnés — est rangé dans [`docs/history/`](docs/history/),
  sans gel depuis le 2026-11-09.
- Le **code abandonné retiré de `main` le 2026-11-09** (moteur d'expérience,
  harnais de Machine, ancienne détection Momentum, Range Reclaim) se lit au
  tag `code-before-cleanup-2026-11-09`.
- Les **documents retirés de `main` le 2026-11-08** se lisent au tag
  `docs-before-cleanup-2026-11-08` :
  `git show docs-before-cleanup-2026-11-08:docs/<chemin>`.
- Le **produit éditorial v4 et ses collecteurs** vivent au tag
  `legacy-v4-2026-09-21`.
