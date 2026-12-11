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

**Le parcours servi** : la Home (l'open interest de Hyperliquid en dollars, la watchlist du compte, Markets par thème) ;
Markets (colonnes et métriques combinables) ; la page d'un actif (graphique TradingView, niveaux, tuiles de lecture) ;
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

## 2 · Position actuelle (2026-12-11)

- **Mainnet** sert `5ed5aaf3` depuis le 2026-12-11 à 15:16 UTC (reprise en main, lots 1 à 6), preuve complète verte
  (run 48809095283) ; la politique de scripts y est appliquée (aucune violation sur sept pages, à 400 et 1 280 px). « Enable trading » et toute entrée sont gardés par le GO d'essai du 2026-12-11 : ses deux comptes
  seulement (`0x8e99…cdd9`, `0x2e50…a7`), sans borne par ordre, fenêtre jusqu'au 2027-11-25 ; un autre compte lit
  « Trading is not open for this account. » ; « Disable trading » et les sorties ne demandent jamais le GO.
  Machine : Dedibox `vps-mainnet`, `104.223.114.59`, installée par l'agent à chaque commit prouvé
  (`deploy/mainnet-swap.sh`). Page d'accueil `openinterests.trade`, application `app.`.
- **Testnet** : `vps-fr`, `64.31.63.249`, sert `818a5c49` (2026-12-11) ; il surveille Mainnet de l'extérieur toutes
  les cinq minutes (les deux sites, les sauvegardes), alerte Telegram après deux contrôles ratés, prouvée par une
  coupure provoquée.
- **Sauvegarde et signal** : archive chiffrée chaque nuit (14 jours dans `state-backup-mainnet`), signal toutes les
  cinq minutes vers healthchecks.io ; alerte SSH si les clés acceptées changent.
- **Reste daté du chantier 90** : l'open interest du 18 au 30 novembre 2026, à combler par le novembre d'Ironflow (vers
  mars 2027).
- **L'audit du 2026-12-11** (conversation) : le chemin du capital est solide ; l'effort n'allait plus au produit
  (62 % des PR depuis le 3 décembre sur le process ou la réparation de tests ; 0 fiche locale sur 47 livraisons ;
  59 % des preuves complètes rouges au premier essai ; dépense Actions projetée vers 75 $ en décembre).

## 3 · Pourquoi cette étape

Vincent veut un projet « beaucoup plus fluide », sans ce qui ne sert à rien, où l'on prend et suit les bonnes
décisions (2026-12-11), avant de redécider ensemble la suite. L'étape retire des coûts mesurés, sans nouvelle
fonction.

## 4 · Ensuite : la reprise en main (cadrage `openinterests-reviews/91-reprise-en-main`)

| # | Lot | Qui décide | État |
|---|---|---|---|
| 1 | **Cap et décisions** : ce fichier réécrit, le registre du §6 | autonome | Servi (#1698) |
| 2 | **Landing** : retirer ce qui n'existe plus (Library, Follow, Builder, « scans all markets ») | autonome (Vincent : « tu peux le faire ») | Servi (#1700) |
| 3 | **Livraison fluide** : la fiche locale pour tout chemin sans capital, les tests d'inventaire joués en local, les indicateurs justes | ses mots sur la tête (garde-fous) | Servi (#1707, ses mots « ok, continue ») ; les ordres refusés dans le résumé du jour restent à faire (il faut un accès en lecture au journal de Mainnet depuis le Mac) |
| 4 | **Ce qui ne sert à rien** : le scan du Builder retiré de Mainnet (l'API `strategy-editor` reste : elle sert les aides Stop et Target du ticket et les niveaux du graphique), l'assistant des spécialistes et les données figées de la recherche close retirés (tag `code-before-cleanup-2026-12-11`) | ses mots sur la tête (`units.py`) | Servi (#1703, #1707) |
| 5 | **Mainnet surveillé** : une sonde extérieure du site et des sauvegardes, depuis Testnet | autonome ; ses mots sur les textes | Servi (#1702, #1708) ; Testnet la fait tourner |
| 6 | **Sécurité web** : la politique de scripts appliquée partout, les en-têtes manquants | autonome, revue adverse | Servi (#1710) |

Puis : décider ensemble la suite du produit (Vincent, 2026-12-11 : « Ensuite, on redécidera ensemble »).

**Décisions qui attendent Vincent** :
- la règle de marge entre le stop et la liquidation (#1435) ;
- les tâches de clés : une seconde clé de secours sur Testnet, l'ancienne clé partagée retirée de Mainnet ; le fichier
  PEM de l'App de fusion retiré de `~/Documents` ;
- la dépense GitHub Actions au-delà de 30 $ par mois.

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

## 7 · DORA

Le standard permanent de performance technique (Vincent, 2026-09-21), écrit ici par le skill `dora`.

**DORA, semaine au 2026-12-10, clôture du chantier 90** (`scripts/dora_week.py --until 2026-12-10` ; la semaine
d'avant entre crochets) :
- Change Lead Time : jusqu'au merge, médiane 12 min, 90e percentile 3,3 h sur 63 PR [52 min · 13,2 h] ; jusqu'au dépôt
  Testnet : inconnu (aucune des 63 n'y est) ; mise en service Mainnet : #1694 servie environ 14 min après sa fusion (preuve
  complète comprise), #1691 environ 26 min après la sienne (sa première preuve rouge d'un autre changement, corrigé par
  #1693) ;
- Deployment Frequency : 63 merges sur `main` [63], 0 mise à jour du dépôt Testnet [14], 10 mises en service Mainnet
  du 2026-12-08 au 2026-12-10 ;
- Change Fail Rate : 2 % par les titres (1 sur 63) [2 %] ; en comptant les PR qui réparent une preuve complète rouge
  après la fusion, 11 sur 63 (17 %) : les neuf comptées le 2026-12-09 (fusionnées les 8 et 9) plus #1690 et #1693, toutes venues des tests ; aucun
  commit servi n'a été repris : la preuve complète les arrête avant service ;
- Failed Deployment Recovery Time : aucun retour arrière ;
- Deployment Rework Rate : 0 % (0 sur 63) [35 %] ; ne mesure plus les reprises (le script compte les passages de
  `tests.yml`, qui ne tourne plus sur une PR).

**Ce que ces chiffres changent.** Le délai est bon (médiane 12 min) ; le coût est dans les preuves complètes rouges
après fusion, toutes venues des tests, jamais du produit : onze PR de réparation en une semaine, chacune une preuve de
plus (environ 65 min). Deux causes reviennent : la portée des services (`tests/service_modules.json`, #1665, #1681) et
le budget de poids de la page d'actif (#1668, #1684, #1690), deux tests que le plan local ne joue pas quand le fichier qui les
fait bouger change. Le changement à faire (lot 3 du §4) : que `local_tests.py` les joue. Chiffre qui le jugera : les PR
de réparation par semaine (11 cette semaine), et les minutes par jour d'ici la fin du mois.

---
*Sources : carte de `docs/` `docs/README.md` · mandat en cours `docs/machine/BETA-MAINNET-MANDATE.md` · activation
`docs/machine/MAINNET-GO.md` · process `CLAUDE.md` et `.claude/skills/` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
le récit des phases précédentes : `git log -p docs/PILOTAGE.md`.*
