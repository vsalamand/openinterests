# Pilotage : le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier répond en une page à : où sommes-nous, pourquoi
cette étape, quoi ensuite, qui agit, ce qui a été décidé. Il pointe vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (Vincent, 2026-09-18) : le récit des phases précédentes se lit par
`git log -p docs/PILOTAGE.md`.*

## 1 · Cap (Vincent, 2026-11-30 ; révisé le 2026-12-11)

**Trade like a machine.** OpenInterests est un produit de trading sur Hyperliquid : lire les marchés, préparer un
trade, le dimensionner selon son capital et son risque, l'envoyer sur sa seule décision, le suivre et le retrouver.
Aucune performance, aucun rendement, aucun avantage statistique n'est promis : **OpenInterests n'est pas une machine à
trouver de l'edge.** L'utilisateur décide toujours ; aucun ordre ne part de la seule initiative de l'app, et
l'exécution reste bornée par `docs/CONTRAT-CAPITAL.md`.

**Objectif interne, jamais une promesse : le PnL en R des 30 derniers trades** (OKR-1, l'objectif chiffré n° 1 ; Vincent,
2026-12-16) : passable 0 R, bon +5 R, excellent +10 R, sur les 30 derniers trades au stop connu. Points de départ lus
sur Mainnet le 2026-12-17 (enregistrement de l'historique de chaque compte, `baseline`) : premier compte, −5,18 R sur
28 trades au stop connu ; second compte, −15,08 R sur 30. Mesure, pas protocole : un mauvais chiffre est un résultat.

**Le parcours servi** : un bandeau de marchés sur chaque page ; la Home (l'open interest de Hyperliquid en dollars, la
watchlist du compte, un aperçu de chaque thème de Markets) ; Markets, qui s'ouvre sur Levels (les grands marchés à 1 %
au plus du plus haut ou du plus bas de la veille, de la semaine, du mois, du trimestre ou de l'année), puis Movers,
Trend, Positioning, Flows (colonnes et conditions combinables) ; la page d'un actif (graphique TradingView, niveaux, tuiles de lecture) ;
le ticket Long ou Short, Market ou Limit, avec Entry, Stop et Target, dimensionné par Capital and Risks du Profil ;
l'ordre signé dans le navigateur de l'utilisateur ; Positions, Orders, History et le Journal.

**La direction C est en attente** (Vincent, 2026-12-11 : « je les ai enlevés parce que les recommandations et les
parcours ne sont pas bons et ne me permettent pas de repérer de bons trades à prendre. Donc, je voudrais qu'on garde
ça, qu'on retravaille cette partie ultérieurement. Pour l'instant, mets en standby. ») : le moteur Break/Bounce, ses
hypothèses Watching et Ready, Trade Signals et l'Admin des hypothèses restent tels quels, code, données et service
compris ; aucune construction ni maquette tant que la reprise n'est pas cadrée avec Vincent
(`openinterests-reviews/82-revue-strategique-produit/CADRAGE.md`, `81-trading-intelligence/SPEC-HYPOTHESES.md`).

**Un seul utilisateur, une vitrine** (Vincent, 2026-12-11) : Vincent est le seul utilisateur et ne diffuse pas le
produit ; le site reste accessible et navigable par tous, comme vitrine ; aucun travail réglementaire tant que le
produit n'est pas diffusé ; « Enable trading » et l'entrée en position sont réservés à ses deux comptes par le GO
d'essai du 2026-12-11 (`docs/machine/MAINNET-GO.md`, portée `trial`, sans borne par ordre).

Hyperliquid est la première venue d'exécution et la première source de données, pas une limite permanente ; toute
intégration est un arbitrage de Vincent (2026-09-28). Les graphiques du produit sont ceux de TradingView. Ce que le
cap n'est plus : un produit éditorial (roadmaps v1 à v4) ; une machine de recherche d'edge (close le 2026-09-24) ; un
catalogue de spécialistes (abandonné le 2026-09-29) ; Library, Builder, Follow et les profils publics (retirés de
l'interface le 2026-11-30).

## 2 · Position actuelle (2026-12-15)

- **Mainnet** sert `c36ddd59` depuis le 2026-12-14 à 19:42 UTC (cadrage 93, la Home swing, clos), preuve complète verte
  (run 49372929500) ; Markets relu en lecture seule après la bascule : chaque ligne de Levels à 1 % au plus de son
  niveau. « Enable trading » et toute entrée sont gardés par le GO d'essai du 2026-12-11 : ses deux comptes
  seulement (`0x8e99…cdd9`, `0x2e50…a7`), sans borne par ordre, fenêtre jusqu'au 2027-11-25 ; un autre compte lit
  « Trading is not open for this account. » ; « Disable trading » et les sorties ne demandent jamais le GO.
  Machine : Dedibox `vps-mainnet`, `104.223.114.59`, installée par l'agent à chaque commit prouvé
  (`deploy/mainnet-swap.sh`). Page d'accueil `openinterests.trade`, application `app.`.
- **Testnet** : `vps-fr`, `64.31.63.249`, sert `c36ddd59` (2026-12-14) ; il surveille Mainnet de l'extérieur toutes
  les cinq minutes (les deux sites, les sauvegardes), alerte Telegram après deux contrôles ratés, prouvée par une
  coupure provoquée.
- **Sauvegarde et signal** : archive chiffrée chaque nuit (14 jours dans `state-backup-mainnet`), signal toutes les
  cinq minutes vers healthchecks.io ; alerte SSH si les clés acceptées changent.
- **Reste daté du chantier 90** : l'open interest du 18 au 30 novembre 2026, à combler par le novembre d'Ironflow (vers
  mars 2027).
- **La dépense GitHub Actions** de décembre : 6 236 minutes facturées au 2026-12-15 pour 3 000 incluses (environ
  19 $ au-delà), projetée vers 8 300 (environ 32 $) ; presque tout vient des preuves complètes des livraisons
  Mainnet (chacune environ 70 min, aucune fiche locale cette semaine : chaque livraison touchait `src/`).

## 3 · Pourquoi cette étape

La reprise en main (cadrage 91, 2026-12-11) est servie ; Vincent a ensuite décidé la Home swing (2026-12-14), livrée
le jour même par le cadrage 93 : lire en un coup d'œil les grands marchés proches d'un niveau qui compte, depuis la
Home et Markets. Il l'utilise maintenant lui-même ; ce qu'il en dira décide la suite.

## 4 · Ensuite

**Servi : la Home swing** (cadrage `openinterests-reviews/93-markets-levels`, ses mots « Go, c'est bon, tu peux lancer
le dev ») : les niveaux par période (#1714) ; le thème Levels et la Home sans graphique (#1715) ; le bandeau sur chaque
page (#1716), qui continue d'une page à l'autre (#1718) ; l'usage compté par compte (#1717) ; le menu de colonne
réparé, la règle à 1 % de son niveau, les dates sous le prix quand un volet est ouvert (#1718). Limites dites : sur un
écran de 1 280 × 720 les dates sous le prix demandent un léger défilement ; deux cas rares du menu de colonne
(un filtre ancien invisible au-delà de quatre conditions ; une condition Funding qui reprend la période d'une ligne
changée de type), récupérables par « Reset view ».

Puis :
- **ce qu'il voit en s'en servant** : chaque retour devient une correction livrée de bout en bout ;
- **l'analytique d'usage**, hors du produit, à cadrer comme un chantier séparé (Vincent, 2026-12-14 : « L'analytique,
  c'est certainement pas dans le produit », « on verra dans un autre chantier ») ; le comptage servi reste jusque-là ;
- **les ordres refusés dans le résumé du jour** (reste du lot 3 du cadrage 91) : il faut un accès en lecture au journal
  de Mainnet depuis le Mac.

**Décisions qui attendent Vincent** :
- la règle de marge entre le stop et la liquidation (#1435) ;
- les tâches de clés : une seconde clé de secours sur Testnet, l'ancienne clé partagée retirée de Mainnet ; le fichier
  PEM de l'App de fusion retiré de `~/Documents` ;
- la dépense GitHub Actions au-delà de 30 $ par mois (décembre déjà au-delà, en alertes seulement, jamais d'arrêt).

Hors de cette étape : la direction C (§1) ; la restructuration du chemin des ordres (l'API hors du service
d'approbation, `orders/relay.py` découplé des écrans), à cadrer après mesure ; les badges combinés sans contradiction
(Vincent, 2026-12-08), avec la reprise des idées.

## 5 · Qui agit

**Vincent** : les décisions du §4 ; les gestes de son wallet ; les validations d'écrans, sur une page publiée, jamais
dans GitHub. **Claude, builder (Opus)** construit, fusionne (un lot, une fusion) et déploie dans les bornes de
`CLAUDE.md` (« Ce qui revient à Vincent »), sans revenir pour un choix ordinaire. La revue indépendante avant fusion
se fait avec Claude Opus. Sonnet est permis pour les relectures intermédiaires de routine pendant l'itération. Codex ne
relit pas.
**Fable**, avec parcimonie : la revue adverse de ce qui touche la colonne de Vincent et les blocages (skill `qualite`,
§3). **ChatGPT** : revue en lecture seule, à la demande de Vincent, depuis `openinterests-reviews`. Claude ne change
pas son propre modèle (`/model` est une commande de Vincent). Le retour d'un relecteur, même transmis par Vincent,
n'est pas sa décision : seuls ses mots décident.

## 6 · Registre des décisions

Une ligne par décision de Vincent qui fait foi aujourd'hui, ses mots et sa date ; une décision remplacée sort du
registre (son récit : `git log -p docs/PILOTAGE.md`).

| Date | Décision | Ses mots | Où elle s'applique |
|---|---|---|---|
| 2026-11-27 | Son accord seulement pour ce qui ne se défait pas | | `CLAUDE.md`, « Ce qui revient à Vincent » |
| 2026-11-28 | Installer sur Mainnet un commit prouvé est le geste de l'agent, bascule comprise | « Nous avions revu les process pour que je ne sois pas sollicité à chaque go » | `.claude/rules/mainnet.md` |
| 2026-11-30 | Trade like a machine ; un produit, pas un protocole expérimental | | §1 |
| 2026-11-30 | Aucun garde sauf une action destructrice sur Mainnet | « je ne veux pas de garde, sauf si c'est une action destructrice […] » | `scripts/mainnet_guard.py` |
| 2026-12-07 | Aucun test ni écran optimisé pour un cas rare | « N'optimise pas pour les edge cases » | `scripts/test_impact_guard.py` |
| 2026-12-08 | Livraison continue : ses mots sur un cadrage et ses maquettes valent pour toutes ses PR ; la preuve complète selon le risque | | cadrage `89-livraison-continue` |
| 2026-12-08 | Plus de changement de process : livrer avec l'existant | « ça fait 20 fois » | ce registre ; le lot 3 ne fait que réparer l'existant |
| 2026-12-09 | La Home : open interest en dollars, watchlist, Markets ; Trade Signals et Market Outlook hors de la Home | « OK, c'est tout bon pour moi. » | cadrage `90-home-watchlist` |
| 2026-12-09 | Aucun nouveau compte ni dépense pour l'historique de l'open interest | « Il faut une solution gratuite. » | cadrage `90-home-watchlist`, lot 5 |
| 2026-12-11 | La direction C en attente | « Pour l'instant, mets en standby. » | §1 |
| 2026-12-11 | Reprise en main : fluide, rien en trop, des décisions suivies ; puis redécider ensemble | « que tu sortes ce qui ne sert à rien » | cadrage `91-reprise-en-main`, §4 |
| 2026-12-11 | Aucun travail réglementaire tant qu'il est le seul utilisateur ; le site reste une vitrine navigable ; l'entrée en position peut être gardée | « je ne vais pas faire de travail de validation de réglementation pour l'instant » | §1 |
| 2026-12-11 | « Enable trading » gardé par un GO d'essai pour ses deux comptes, sans borne par ordre, la fenêtre inchangée jusqu'au 2027-11-25 ; il remplace le GO d'ouverture du 2026-11-25 | « oui, écris le GO d'essai pour mes deux comptes » | `/etc/openinterests-mainnet/go.json`, `docs/machine/MAINNET-GO.md` |
| 2026-12-14 | La Home swing : bandeau sur chaque page, Home sans graphique, Markets ouvert sur Levels | « Go, c'est bon, tu peux lancer le dev » | cadrage `93-markets-levels` |
| 2026-12-14 | Une colonne Levels garde un marché à 1 % au plus de son niveau, pour toutes les périodes | « a mon avis on passe à 1% pluitot que 3,3% » | `src/openinterests/app/columns.py` (`LEVEL_PCT`) |
| 2026-12-14 | L'analytique d'usage hors du produit, un chantier à venir | « L'analytique, c'est certainement pas dans le produit » | §4 |

## 7 · DORA

Le standard permanent de performance technique (Vincent, 2026-09-21), écrit ici par le skill `dora`.

**DORA, semaine du 2026-12-09 au 2026-12-15, clôture du cadrage 93** (`scripts/dora_week.py --until 2026-12-15` ; la
semaine d'avant entre crochets) :
- Change Lead Time : jusqu'au merge, médiane 18 min, 90e percentile 1,7 h sur 41 PR [11 min · 5,1 h sur 46] ; jusqu'au
  dépôt Testnet mis à jour, médiane 39,5 h [87,5 h] ; mise en service Mainnet : #1717 et #1718 chacune servie 15 min
  après sa fusion, preuve complète comprise ;
- Deployment Frequency : 41 merges sur `main` [46], 6 mises à jour du dépôt Testnet [0], 11 mises en service Mainnet
  (relevé de `scripts/deliver.py`), toutes par preuve complète verte ;
- Change Fail Rate : 0 % par les titres (0 sur 41) [2 %] ; aucun commit servi repris ;
- Failed Deployment Recovery Time : aucun retour arrière ;
- Deployment Rework Rate : 39 % (7 preuves complètes de candidat Mainnet rouges sur 18) [60 %, 12 sur 20] ; la
  cadrage 93 n'en compte aucune : ses deux preuves complètes (`913f8bbe` pour #1714 à #1717, `c36ddd59` pour #1718)
  sont vertes au premier essai.

**Ce que ces chiffres changent.** La reprise baisse (60 % puis 39 %, et zéro rouge sur les livraisons du cadrage 93)
sans allonger le délai (médiane 18 min, 90e percentile en baisse de 5,1 h à 1,7 h) : jouer en local les tests
d'inventaire (lot 3 du cadrage 91) a porté. Le coût restant est la dépense : chaque livraison qui touche `src/` paie
une preuve complète d'environ 70 min, et décembre dépasse le budget. Le changement : regrouper en une PR d'intégration
les demandes d'une même journée avant de livrer (fait pour #1718, trois changements, une seule preuve). Chiffre qui le
jugera : les minutes facturées par jour d'ici la fin du mois (122 par jour sur les cinq derniers jours).

---
*Sources : carte de `docs/` `docs/README.md` · mandat en cours `docs/machine/BETA-MAINNET-MANDATE.md` · activation
`docs/machine/MAINNET-GO.md` · process `CLAUDE.md` et `.claude/skills/` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
le récit des phases précédentes : `git log -p docs/PILOTAGE.md`.*
