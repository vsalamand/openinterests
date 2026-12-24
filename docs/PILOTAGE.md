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
28 trades au stop connu ; second compte, −15,08 R sur 30. Relu le 2026-12-23 : premier compte (`0x2e50…a7`), +0,74 R ;
second (`0x8e99…cdd9`), −10,50 R, chacun sur 30. Mesure, pas protocole : un mauvais chiffre est un résultat.

**Le parcours servi** : un bandeau de marchés sur chaque page ; la Home (« Trending », les marchés à ouvrir maintenant ;
l'open interest de Hyperliquid en dollars, la watchlist du compte, un aperçu de chaque thème de Markets) ; Markets, qui s'ouvre sur Levels (les grands marchés à 1 %
au plus du plus haut ou du plus bas de la veille, de la semaine, du mois, du trimestre ou de l'année), puis Movers,
Trend, Positioning, Flows (colonnes et conditions combinables) ; la page d'un actif (graphique TradingView, niveaux, tuiles de lecture) ;
le ticket Long ou Short, Market ou Limit, avec Entry, Stop et Target, dimensionné par Capital and Risks du Profil ;
l'ordre signé dans le navigateur de l'utilisateur ; Positions, Orders, History et le Journal.

**La direction C est en attente** (Vincent, 2026-12-11 : « je les ai enlevés parce que les recommandations et les
parcours ne sont pas bons et ne me permettent pas de repérer de bons trades à prendre. Donc, je voudrais qu'on garde
ça, qu'on retravaille cette partie ultérieurement. Pour l'instant, mets en standby. ») : le moteur Break/Bounce, ses
hypothèses Watching et Ready, Trade Signals et l'Admin des hypothèses restent tels quels, code et données compris ;
leurs services sont arrêtés sur Mainnet (Vincent, 2026-12-18 : « il calcule pour personne ») ; aucune construction ni maquette tant que la reprise n'est pas cadrée avec Vincent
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

## 2 · Position actuelle (2026-12-24)

- **Mainnet** sert `f74d1421` depuis le 2026-12-24 à 00:50 UTC, par la voie rapide ; la dernière preuve complète verte
  est celle de `65adff53`, juste avant. « Enable trading » et toute entrée restent gardés par le GO d'essai du 2026-12-11 : ses deux
  comptes seulement, sans borne par ordre, fenêtre jusqu'au 2027-11-25 ; « Disable trading » et les sorties ne demandent
  jamais le GO. Machine : Dedibox `vps-mainnet`, `104.223.114.59` ; page d'accueil `openinterests.trade`, application
  `app.`.
- **Servi depuis le 2026-12-15** (initiative « desk autour du trader », dépôt `openinterests-reviews`,
  `bmad/initiative-trading-agent/`) :
  - le bilan de l'historique : trades reconstruits, net avec funding, R, profils, sur Portfolio et la page d'actif ;
  - la mesure de la valeur : fins de mois et rapport mensuel sur Portfolio ;
  - les alertes horaires de la watchlist par Telegram, pour chaque compte, silencieuses aux limites du jour ;
  - **le repérage** (cadrage 109, maquettes validées le 2026-12-23) : la Home s'ouvre sur « Trending », les marchés crypto
    puis TradFi dont les dernières heures sortent le plus de l'ordinaire ; Telegram dit le marché à ouvrir, un message au
    plus par classe et par heure (dans le rejeu, 3,8 par jour en crypto, 2,1 en TradFi, avec des jours sans aucun) ;
  - la relecture avant l'ordre, tranches S1 à S9 (catalogue v0007) : elle dit ce qui joue contre l'ordre, ne bloque
    jamais ;
  - toutes les pages de l'app redessinées (cadrage 107) ; la page d'actif, tous ses lots (cadrage 106).
- **Le moteur Break / Bounce ne tourne plus sur Mainnet** (#1755 ; Vincent, 2026-12-18) ; la Watchlist tenue par l'agent est éteinte.
- **Testnet** ne sert plus le produit : il surveille Mainnet de l'extérieur et sert aux essais d'ordres sans argent.
- **Sauvegarde et signal** : archive chiffrée chaque nuit, signal toutes les cinq minutes vers healthchecks.io, alerte
  avant que le disque soit plein (20 % occupés le 2026-12-23).
- **Reste daté du chantier 90** : l'open interest du 18 au 30 novembre 2026, à combler par le novembre d'Ironflow (vers
  mars 2027).
- **La dépense GitHub Actions** de décembre : 12 892 minutes facturées au 2026-12-24 pour 3 000 incluses (environ 59 $
  au-delà), projetée vers 19 983 (environ 102 $).

## 3 · Pourquoi cette étape

« C'est le marché qui vient à toi quand ses métriques bougent » (Vincent, 2026-12-23) : le repérage est servi, sur la Home
et sur Telegram. Ce qui manque est l'usage : quelles lignes et quels messages il ouvre. C'est lui qui décidera des
changements, pas un nouveau rejeu.

## 4 · Ensuite

- **Le repérage** (cadrage `109-spotting`) : reste la raison d'un mouvement sur une action, résultats ou dépôt
  réglementaire (lot 4, maquettes d'abord). Vers le 31 décembre, le seuil des messages se règle seul sur ses propres
  heures ; vers le 24 janvier 2027, relire ce qui a été ouvert. La Watchlist remplie d'après ses trades est refusée sur
  le fond (2026-12-23) ; sa branche `watchlist/home-8-2b` ne fusionne pas.
- **La page d'actif** (cadrage 106, session à part) : reste « OI profile » allumé par défaut, à partir du 2026-12-29 si
  la collecte n'a pas eu de trou.
- **La relecture avant l'ordre** : son catalogue validé est construit en entier. « Liquidations near stop » s'affiche sur
  les deux horizons ; mesuré par approximation sur ses vrais stops (3 à 10 % en intraday, 11 à 17 % en swing), à relire sur
  les relectures réelles.
- **Début janvier 2027** : premier rapport mensuel des alertes horaires, à rapprocher de ses vrais trades.
- **L'ordre des chantiers après le repérage et la relecture** (Vincent, 2026-12-23) : positionnement de tout le marché,
  stop à remonter, contexte d'entrée, alerte pendant le trade, coupe-circuit (il demande une révision du contrat de
  capital), coach, plan armé ; le brief du matin est reporté (2026-12-24).
- **Positionnement** (cadrage 110, maquettes validées le 2026-12-23) : la page d'actif et Markets > Positioning disent de
  quel côté sont les top traders, les whales et le retail, teneurs de marché exclus ; Mainnet garde chaque heure depuis le
  2026-12-23. Ensuite, maquettes d'abord : le changement sur 24h, puis la ligne de la relecture vers le 22 janvier 2027.
- **Stop à remonter** (cadrage 111, maquettes et règle validées le 2026-12-23) : un seul message Telegram, quand un trade
  intraday touche +1R avec son stop encore côté perte ; « Move stop » s'ouvre rempli à l'entrée, il signe. Rien en swing, rien
  sous chaque creux (126 de ses trades rejoués). À relire après 30 messages : combien suivis, combien de R gardés ou coupés.
- **Alertes pendant le trade** (cadrage 114, maquettes validées le 2026-12-24) : deux messages Telegram de plus, « no stop »
  après deux minutes, et le risque à 1,5 fois la perte prévue ; « Set stop » et « Move stop » s'ouvrent, il signe. Un
  interrupteur, « Trade alerts », activé par défaut, coupe ces deux-là et le +1R. À relire après 15 messages : suivis ou non.
- **Contexte d'entrée** (étude 112) : chaque nuit, la carte du marché de chaque nouvelle position à l'heure de son entrée, d'où que
  vienne l'ordre, et ses anciens trades peu à peu ; montrée nulle part avant 30 trades de chaque côté, maquettes d'abord.
- **Restes** : les ordres refusés dans le résumé du jour (cadrage 91, lot 3) ; les badges combinés sans contradiction
  (Vincent, 2026-12-08), avec la reprise des idées.

**Ce qui reste à Vincent, sans urgence** : la dépense GitHub Actions au-delà de 30 $ par mois (alertes seulement, jamais
d'arrêt) ; la règle de marge entre le stop et la liquidation (#1435) ; une seconde clé de
secours sur Testnet, l'ancienne clé partagée retirée de Mainnet, le fichier PEM de l'App de fusion retiré de
`~/Documents`.

Hors de cette étape : la direction C (§1) ; la restructuration du chemin des ordres, à cadrer après mesure ;
l'analytique d'usage (Vincent, 2026-12-14).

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
| 2026-12-16 | Un outil personnel dont le but est de maximiser le R ; premier palier : bilan, repérage, mesure, coupe-circuit | « oui ok avec tout » | `bmad/initiative-trading-agent/` |
| 2026-12-17 | Il ne valide que les maquettes | « Je veux juste valider les maquettes » | `CLAUDE.md`, « Ce qui revient à Vincent » |
| 2026-12-17 | Une preuve complète par jour couvre la voie rapide | « oui si c'est la reco » | `scripts/deliver.py` |
| 2026-12-18 | La relecture avant l'ordre, cœur de la valeur, avant le coupe-circuit | « C'est le cœur de la proposition de valeur » | cadrages 97 à 99 |
| 2026-12-18 | Le moteur Break / Bounce arrêté sur Mainnet, code et données gardés | « Ok go » | `deploy/mainnet/units.py` |
| 2026-12-23 | Repérer les marchés dont les métriques bougent, jamais une stratégie ni ses trades passés | « On doit les reperer car il y a des metrics qui bougent » | cadrage `109-spotting` |
| 2026-12-23 | Les écrans du repérage, Home et Telegram | « Oui » | cadrage `109-spotting`, `mock4` |

## 7 · DORA

Le standard permanent de performance technique (Vincent, 2026-09-21), écrit ici par le skill `dora`.

**DORA, semaine du 2026-12-16 au 2026-12-22** (`scripts/dora_week.py --until 2026-12-22` ; la semaine d'avant entre
crochets) :
- Change Lead Time : jusqu'au merge, médiane 50 min, 90e percentile 5,6 h sur 118 PR [18 min · 1,8 h sur 47] ; du premier
  commit au produit servi sur Mainnet (`~/.cache/openinterests/deliveries/`), médiane 22 min par la voie rapide
  (18 livraisons), 37 min par la voie capital (58) ;
- Deployment Frequency : 118 merges sur `main` [47], 78 mises en service Mainnet, 4 mises à jour du dépôt Testnet [6] ;
- Change Fail Rate : 3 % par les titres (3 sur 118) [0 %] ;
- Failed Deployment Recovery Time : cinq retours arrière sur Mainnet, sept livraisons retirées, toutes de la voie rapide,
  aucune en cause (la preuve rouge était celle d'une livraison du capital posée au-dessus et jamais installée) ;
  de la dernière installation retirée au retour, 30 min à 1,4 h (médiane 41 min) ;
- Deployment Rework Rate : 33 % (31 preuves complètes de candidat Mainnet rouges sur 95) [41 %, 9 sur 22].

**Ce que ces chiffres changent.** Le débit a plus que doublé, mais 7 des 18 livraisons de la voie rapide ont été retirées,
et regrouper les demandes, décidé la semaine d'avant, n'a pas tenu : 95 preuves complètes en sept jours, et le 90e percentile a triplé. Les rouges relus du
22 et du 23 décembre viennent surtout de tests navigateur périmés ou fragiles que la suite locale échantillonne. Le
changement : une livraison par lot et par jour sur la voie capital, et avant la PR les tests navigateur de la page
touchée joués en entier, budget de poids compris. Chiffre qui le jugera : les minutes facturées par jour (799 sur les
cinq derniers jours), la part de preuves rouges et les livraisons retirées.

---
*Sources : carte de `docs/` `docs/README.md` · mandat en cours `docs/machine/BETA-MAINNET-MANDATE.md` · activation
`docs/machine/MAINNET-GO.md` · process `CLAUDE.md` et `.claude/skills/` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
le récit des phases précédentes : `git log -p docs/PILOTAGE.md`.*
