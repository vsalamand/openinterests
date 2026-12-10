# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (mandat Vincent 2026-09-18) : le récit des
phases précédentes se lit par `git log -p docs/PILOTAGE.md`.*

## 1 · Cap (pitch de Vincent, 2026-11-08 ; doctrine du 2026-11-30)

**Trade like a machine** (Vincent, 2026-11-30). OpenInterests est un produit de trading systématique : des systèmes
de trading déterministes proposent des idées structurées, que l'utilisateur prend ou non avec son capital et son
risque. Le trading manuel décrit plus bas reste entier. Aucune performance, aucun rendement, aucun avantage
statistique n'est promis : **OpenInterests n'est pas une machine à trouver de l'edge.** Le cycle est celui d'un
produit — Design, Build, Test, Release, Learn, Improve — et un système construit, testé et livré est accessible à tous
dès sa mise en service : ni seuil de trades, ni durée d'observation, ni condition économique, ni ouverture
progressive, ni interrupteur d'exposition. La mesure des résultats, nette de coûts, commence avec le fonctionnement du
système ; l'amélioration continue repose à la fois sur les résultats des systèmes, l'expérience et l'usage réel du
produit, sans infrastructure de recherche. L'administration des systèmes est cadrée dans
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` ; la construction est autorisée (Vincent,
2026-11-30), les maquettes de chaque interface lui reviennent avant leur implémentation.

**La direction produit, arbitrée par Vincent le 2026-11-30 : la direction C** (`openinterests-reviews/82-revue-strategique-produit/CADRAGE.md`) — la machine suit des hypothèses de trade et propose des idées — **sur la spécification Break/Bounce** (`openinterests-reviews/81-trading-intelligence/SPEC-HYPOTHESES.md`), qui remplace RDT Swing (sa version 1 ne proposait aucune idée en 180 jours). L'objet central est l'hypothèse persistante (un marché, un sens, un scénario, un niveau, une invalidation, un objectif, une identité stable), Watching ou Ready ; aucun objet « watchlist intelligente ». **La première sortie publique de la Home porte les Watching et les Ready** (Vincent, 2026-11-30 : « je ne veux pas livrer une Home vide ou redondante avec Markets et Portfolio […] Les Watching et Ready constituent le cœur de cette proposition de valeur »). Market Intelligence (Market outlook, lecture d'un marché en une ligne, Markets ouvert sur les marchés liquides) et la Home se construisent d'abord, sans sortir seules ; la sortie publique réunit la Home, les hypothèses Watching et Ready, le niveau et le plan sur la page d'un actif ; Library, Builder, Follow et les profils publics retirés de l'interface à ce moment, après vérification des dépendances (code et données gardés ; favoris et trading manuel gardés). Le registre des hypothèses et son graphique en tête de l'Admin. Conventions initiales : rapport minimal de 1 net de frais, validité Ready de six bougies de 4 heures, sous réserve de conformité des calculs ; objections O56 à O58 à traiter avant la validation du moteur (`81-trading-intelligence/REPRISE.md`). Maquettes haute fidélité validées par Vincent avant chaque interface.

**Une app pour aider les traders à suivre facilement un process de trading de
bout en bout, de la découverte des opportunités à l'exécution, en passant par
la préparation du trade et la gestion du risque.** Le parcours prioritaire :
découvrir des assets dans Markets (colonnes et métriques combinables) ; ouvrir
la page d'un asset ; préparer un trade Long ou Short, Market ou Limit, avec
Entry, Stop et Target en saisie libre ou par les aides de prix ; le
dimensionner selon Capital and Risks du Profil ; envoyer l'ordre sur décision
de l'utilisateur ; suivre l'ordre et la position, modifier les prix, réduire
ou clôturer ; retrouver les résultats dans le Journal.

L'utilisateur décide toujours : aucun ordre ne part de la seule initiative de
l'app, et l'exécution reste bornée par `docs/CONTRAT-CAPITAL.md`. Aucun edge
n'est prétendu ni promis ; un rejeu d'un système sert de test, jamais d'outil de
réglage ; TradingView ne sert qu'au backtest ponctuel, hors production. Les graphiques du produit sont ceux de
TradingView, jamais un graphique construit par OpenInterests.

Hyperliquid est notre première venue d'exécution et notre première source de
données, pas une limite permanente. Binance spot et perps et Deribit peuvent
apporter des observations distinctes, notamment sur le positionnement et les
options ; leurs connecteurs sont des capacités recensées dans
`docs/BRIQUES.md`. Derive, notamment v3, reste une venue stratégique
envisagée ; aucun connecteur n'en existe. Toute intégration est un arbitrage
de Vincent (précision du 2026-09-28).

Les stratégies reviennent **pour les idées** (mandat Trade Ideas, ratifié par
Vincent le 2026-11-12, `docs/machine/IDEAS-MANDATE.md`) : une stratégie active
dit, à la clôture de son déclencheur, quel trade elle propose, pourquoi et avec
quel plan ; l'utilisateur prend le plan ou non. Aucune proposition, aucune
carte Approve, aucun ordre ne part d'une stratégie ; les trois stratégies de
départ ne sont pas évaluées.

Ce que le cap n'est plus : un produit éditorial (roadmaps v1 → v4) ; une
machine de recherche d'edge (décision Vincent 2026-09-24 : V5.2 K1, E2-K1 et
M1-C1 sont clos et ne se rouvrent pas) ; un catalogue de spécialistes
recrutés, créés par conversation (2026-09-24 → 2026-09-29, abandonné). Le
récit de ces caps se lit par `git log -p docs/PILOTAGE.md`.

## 2 · Position actuelle (2026-12-10)

**La nouvelle Home et la watchlist sont servies sur Mainnet, chantier 90 livré et clos (lots 1 à 5)**
(`openinterests-reviews/90-home-watchlist/CADRAGE.md`, cadrage et maquettes v9 validés par Vincent le 2026-12-09 :
« OK, c'est tout bon pour moi. ») : la Home montre l'open interest de Hyperliquid en dollars (Total, Crypto, TradFi,
BTC, en cartes et en graphique, l'infobulle au survol), puis la watchlist du compte, puis Markets par thème, chaque
colonne en carte de ses trois premières lignes ; l'étoile de la page d'actif ajoute un marché à la watchlist ; sur la page d'actif, les tuiles qu'un marché ne
peut pas avoir sont retirées (C24 à C26) et, sur ordinateur, Positions, Orders et History passent sous le ticket.
Les lots 1 à 4 servis par `daa691e0` (2026-12-09 17:31 UTC), puis `42d103df` (#1685, niveaux clés des marchés de
builders et outil Long / Short, livré par une autre session, 18:59 UTC), puis `5f5365e9` (lot 5, 2026-12-09 20:18
UTC), puis `5c186771` (le Total sans trou, #1691, avec le correctif de test #1693 d'une autre session, 2026-12-10 08:28
UTC, preuve complète 48502776058), puis **`467ca3f0`, servi depuis le 2026-12-10 à 10:55 UTC** (août à mi-novembre,
#1694, preuve complète 48527614650 verte du premier coup), trading ouvert sous son GO ; les tâches arrêtées par les
bascules réussissent au passage suivant, chacune analysée dans le registre. **Ce qu'a coûté le 2026-12-09** : 5 mises en
service Mainnet (`29a9594f`, `83ac0b03`, `daa691e0`, `42d103df`, `5f5365e9`), 5 preuves
complètes rouges, toutes venues des tests (portée des services, budget de poids de 12 octets, un test de captures sans
navigateur, puis le soir le budget de poids de la page d'actif de #1689, 48419345860, réparé par #1690, et un test de
l'outil du graphique sous Linux, 48421668580, réparé le lendemain par #1693), aucune du produit. Le 2026-12-10 : une
preuve rouge (48500791226, le même test de la page d'actif de #1689 sous Linux, corrigé par #1693), aucune du produit.

**Lot 5 servi : l'open interest de la Home depuis le 20 mai 2023, gratuit** (Vincent, 2026-12-09 : « pas de nouveau
compte, ni AWS […] Il faut une solution gratuite », puis sur l'écran : « Sinon, OK, c'est bon. ») : `5f5365e9` servi
le 2026-12-09 à 20:18 UTC (#1687, preuve complète 48394042257 verte du premier coup). Source : le jeu public
d'Ironflow sur Hugging Face (par heure et par marché, sans clé, licence CC BY-NC 4.0, même définition que notre capture,
−0,14 % sur BTC contre CloudFront), jusqu'au 2026-07-31 ; une ligne toutes les quatre heures dans
`src/openinterests/market/home_oi_history.csv`, écrite par `scripts/home_oi_history.py`.

**Le 2026-12-10, deux compléments servis.** Le Total sans trou (Vincent : « tu fais le total du reste », puis « go
total pour terminer ce chantier ») : du 2025-10-13 au 2026-04-29, où la source n'a pas les marchés HIP-3, le Total est
la somme des marchés connus et TradFi reste vide, jamais 0 ; le Total est tracé plus large sous Crypto (#1691). Août à
mi-novembre (Vincent : « ok, livre-le jusqu'à Mainnet », sans 15 Go gardés sur le Mac ni les VPS) : 654 lignes du
2026-08-01 au 2026-11-17, recalculées depuis le jeu public de Hydromancer sur Hugging Face (CC BY 4.0, révision
`6b40203b` épinglée) : l'état des positions à cinq dates, avancé par les exécutions, lues par plages sans fichier brut
gardé (9 Mo de sommes en cache). Raccord au 1er août : −0,7 % sur le Total ; recalcul exact d'un état au suivant sur les
marchés ouverts, sauf xyz:KIOXIA en septembre (3,1 M$, moins de 0,1 % de TradFi, cause non lue) (#1694). Trou restant,
dit dans le ⓘ : du 2026-11-18 au 2026-11-30, aucune source gratuite sans compte ; le novembre d'Ironflow (vers mars
2027) le comblera, les lignes de sources du ⓘ mises à jour dans la même PR. Le lien « Hydromancer » du ⓘ a l'air d'un
texte : le changer modifierait les références validées de la Home.

**La bêta fermée est ouverte sur Mainnet** depuis le 2026-11-25, sous le GO d'ouverture général de Vincent (aucune liste
de comptes, aucune borne par ordre, fenêtre jusqu'au 2027-11-25). Elle tourne seule sur sa machine, **Dedibox VPS
`vps-mainnet` (VPS-START-2-S), `104.223.114.59`**, installée par l'agent à chaque commit prouvé
(`deploy/mainnet-swap.sh`, bascule sans retrait du site, dossier 80). La page d'accueil est sur `openinterests.trade`, l'application sur `app.`. **Testnet tourne seul sur
`vps-fr`, `64.31.63.249`** (Dedibox VPS-START-2-XS). Mandat : `docs/machine/BETA-MAINNET-MANDATE.md` ; activation :
`docs/machine/MAINNET-GO.md` ; contrat de capital R8.

**L'incident du 2026-11-26 : l'accès root à Mainnet perdu, la machine réinstallée.** Entre 12:42 et 13:38 UTC, `sshd`
a cessé d'accepter la clé root ; l'app, elle, servait normalement. La console Dedibox d'un VPS n'offre ni console ni
mode secours, et la connexion par mot de passe était coupée. Cause **non prouvée** (les journaux sont partis avec la
réinstallation) ; piste la plus probable : l'agent invité de l'hébergeur (`qemu-guest-agent`), qui lit chaque heure
`/root/.ssh/authorized_keys` et un `99-admin-access.conf` (vu sur Testnet, dont un passage à 13:06). Sur décision de
Vincent : réinstallation avec une clé neuve, puis remise en place par la procédure de bascule — l'état restauré depuis la
copie de l'ancienne machine (2026-11-25 17:45 UTC, empreintes identiques des deux côtés ; un seul compte, celui de
Vincent, à plat chez Hyperliquid), puis `4cd45f62` sous le GO du 25, puis `041e683f`. Coupures : 4 min (redémarrage
d'essai), ~13 min (réinstallation), ~4 min (remplacement). Perdu : ce que Mainnet avait écrit depuis le 25 à 17:45 UTC.
**Ce qui change** : une seconde porte (utilisateur `oi-rescue`, sa propre clé), les clés privées d'accès dans le Drive
privé de Vincent, l'agent invité en lecture seule (écriture, exécution, clés et mot de passe bloqués), SSH par clé
seulement. Dedibox réécrit `authorized_keys` sans retour à la ligne final : tout ajout commence par un saut de ligne.

**La sauvegarde et le signal de Mainnet, en service** (#1545) : chaque nuit, l'état est archivé sur la machine sous
`oi-mainnet`, restauré pour vérification, chiffré pour la clé de sauvegarde (Mac + Drive de Vincent, jamais GitHub),
gardé 14 jours dans `state-backup-mainnet`. **Preuve** : la première archive, téléchargée depuis GitHub, déchiffrée et
restaurée hors de Mainnet le 2026-11-26 — 1 085 fichiers, 1 084 identiques à la machine, 1 réécrit depuis, 0 absent.
Le signal toutes les cinq minutes vers healthchecks.io est en service. **Preuve** : le 2026-11-26, l'e-mail « DOWN » est arrivé à Vincent pour un échec signalé par Mainnet (16:21 UTC) puis pour un silence du signal, minuteur arrêté (vers 16:41 UTC) ; « UP » au retour. Le contrôle était resté sur sa période par défaut (1 jour, 1 h de grâce) : réglé à 5 min et 10 min.

**Validation locale et preuve Mainnet à la demande.** Une PR ordinaire joue ses tests concernés localement,
puis une revue indépendante approuve les SHA de tête et de base. Le garde de `main` vérifie la paire avant de
fusionner. La preuve complète reste liée au SHA fusionné du candidat Mainnet et à sa fiche lue par
`deploy/mainnet-env.sh`. La sauvegarde quotidienne et son signal de restauration restent en service. Les étapes
de bascule, les preuves GitHub et la cible de 500 min/mois de validation sont dans [le mode opératoire](ci-pilote.md).

**Le process remis à plat** (#1545, ratifiée par Vincent) : la page de livraison en une page (retirée ensuite par l'alignement sur Anthropic) ; les skills de phase
`cadrage`, `livraison`, `qualite` ; un rappel de phase à chaque message (essai : 5 sur 5 au chargement en session
neuve, non mesuré en cours de session) ; `superpowers` coupé pour ce projet ; une PR ratifiée encore ouverte dite à
chaque démarrage. **Ratifier** : un « ok » de Vincent sur la tête présentée suffit — l'agent l'inscrit sur la PR.

**Le 2026-11-27, trois fusions** : #1552, le contrôle de Mainnet lit le trading ouvert sous son GO comme servi — la
marque « servi ici » gagnée sur `vps-mainnet` le 2026-11-27 ; #1553, les règles alignées sur les pratiques d'Anthropic,
l'accord de Vincent seulement pour ce qui ne se défait pas ; #1554, les relecteurs, trois agents en lecture seule
(`.claude/agents/`, sur Sonnet, Opus et Fable), Codex en second avis facultatif.

**Contraintes actives.** Contrat de capital R8 ; mutations ciblées du défaut exigées, campagne complète seulement sur
demande de Vincent ; déploiement autonome Testnet seul, Mainnet par l'agent dès la preuve complète d'un commit de `main`, sous le GO en vigueur (Vincent, 2026-11-29) ;
**GitHub Actions, décembre au 2026-12-10 11 h UTC** : 5 853 min facturées (environ 17 $ au-delà des 3 000 incluses),
412 par jour sur les cinq derniers jours, environ 14 917 projetées (environ 72 $) : **au-dessus du budget, et du plafond
d'alerte de 30 $ par mois** (Vincent : alertes seulement, jamais d'arrêt) ; aucun achat sans Vincent.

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
fait bouger change. Le changement à faire : que `local_tests.py` les tire dès qu'un module servi ou un fichier de
`web/` change. Chiffre qui le jugera : les PR de réparation par semaine (11 cette semaine), et les minutes par jour d'ici
la fin du mois. En vigueur depuis le 2026-12-09 : `local_tests.py` refuse, en quelques secondes, une branche qui ne
contient pas `main` (#1682).

## 3 · Pourquoi cette étape

La bêta est ouverte et la machine Mainnet vient d'être reconstruite. L'étape est de la tenir — accès qui ne se perd
plus, état sauvegardé et relisible, alerte qui prévient — et de livrer vite avec un process court, déclenché au moment
où chaque phase commence.

## 4 · Ensuite

| # | Sujet | Qui décide | État |
|---|---|---|---|
| 0 | **Construire la direction C** (§1). D'abord : O56 à O58 ; le moteur Break/Bounce sur les fondations gardées (mesure théorique, coûts, registre) ; la passe à chaque clôture de 4 heures ; Market Intelligence câblée (lot 1). En parallèle : les maquettes de la Home sur quatre journées réelles du prototype (normale, riche, sans Ready, peu de Watching), avec les hypothèses visibles en même temps, puis Markets et l'Admin (registre des hypothèses). Puis l'implémentation des écrans validés, Testnet, Mainnet. **Estimation** : la sortie publique deux à trois semaines après la reprise. **Chemin critique** : le moteur Break/Bounce et la validation des maquettes de la Home | maquettes et retrait des surfaces : Vincent ; le reste autonome | Moteur et maquettes |
| 0a | **Home et watchlist (chantier 90)** : clos, `467ca3f0` servi le 2026-12-10 (lots 1 à 5, le Total sans trou, août à mi-novembre). Reste : du 18 au 30 novembre 2026, à combler par le novembre d'Ironflow (vers mars 2027), les lignes de sources du ⓘ mises à jour avec ; limites dites : le badge du dex masqué à côté d'un chiffre large dans les cartes Markets, la tablette à 768 px en mise en page de téléphone, le lien « Hydromancer » du ⓘ stylé comme du texte | autonome | Clos ; un reste daté |
| 0b | **Page d'actif (chantier 88)** : livrée, `943ee165` servi le 2026-12-08. Reste : la tuile Liquidations (attend une source gratuite) ; nettoyer le code mort de l'ancienne liste de la barre (`lineNow`, `oiList`, `.apc`) | autonome | Livré ; deux restes |
| 0c | **Badges combinés sans contradiction** (Vincent, 2026-12-08 : « le genre de combinaison badge qu'il faudrait arriver à reporter sur toutes les combinaisons d'indicateurs ») : la règle de C19 (un mot ne contredit aucune tuile) portée à chaque badge combiné, et aux mots « Short covering » encore employés par les idées (`condition_words`) | cadrage puis maquettes : Vincent | À cadrer |
| 1 | **Livrer vite sans perdre la preuve** (Vincent, 2026-11-30 ; discovery `openinterests-reviews/79`, aucune machine louée) : la preuve complète répartie sur 11 machines GitHub (#1586 : 9 à 14 min au lieu de 23, 64 à 68 min facturées au lieu de 60, chaque test requis vérifié joué) ; une chaîne de livraison (`scripts/deliver.py`) ; la bascule Mainnet sans retrait du site (#1589, dossier 80) ; la veille quotidienne des dérives (tâche planifiée, 7 h Paris). Reste : le premier résultat d'une PR (9 à 18 min, complet 27 à 40) | le parallélisme des tests de PR (Vincent, au vu des mesures) | Lot 1 livré |
| 1b | **Le budget GitHub en alertes seulement** (30 $/mois, 75 et 90 %, jamais d'arrêt) | autonome (décidé) | Le 1er décembre |
| 2 | **Alerte si les clés SSH acceptées par Mainnet changent** : l'unité `openinterests-mainnet-ssh-keys` compare toutes les cinq minutes les empreintes épinglées à l'installation ; un écart la fait échouer, et le signal envoie `/fail` | autonome | Installé et actif sur Mainnet depuis le 2026-11-28 (1184537c) ; après le retrait de l'ancienne clé (4), `mainnet-env.sh keys` |
| 3 | **Seconde clé de secours sur Testnet** (même risque d'accès ; porte la seule copie de l'état Mainnet d'avant le 26) | autonome | À faire |
| 4 | **Retirer de Mainnet l'ancienne clé partagée avec Testnet** (reposée par Dedibox) | autonome | À faire |
| 5 | **Mise en production Mainnet reproductible** (`deploy_mainnet.sh <sha>`, lot B du plan `openinterests-reviews/71`) | ratification | À faire |
| 7 | **La règle de marge entre le stop et la liquidation** (#1435) | Vincent | Décision attendue |
| 8 | **Correctifs du produit en un lot** (lot C) et **preuves en usage réel** (lot D) | autonome, une validation d'écrans | À faire |
| 9 | **Mentions légales et MiCA** | Vincent | Ouvert |

**Ouverts sur GitHub** : #1505 (budget de lectures, `tests` rouge).

## 5 · Qui agit

**Vincent** : les décisions du §4 ; les gestes de son wallet pour les essais signés ; les validations d'écrans, sur une
page publiée, jamais dans GitHub. **Claude, builder (Opus)** construit, fusionne — un lot, une fusion — et déploie sur
Testnet dans les bornes de `CLAUDE.md` (« Ce qui revient à Vincent »), sans revenir pour un choix ordinaire. La revue indépendante avant fusion se fait avec
Claude Opus. Sonnet est permis pour les relectures intermédiaires de routine pendant l'itération. Codex ne relit pas.
**Fable**, avec parcimonie (forfait depuis le 2026-11-20) : seulement les sujets sensibles et complexes, en amont, et la
revue adverse de ce qui touche la colonne de Vincent (skill `qualite`, §3). **ChatGPT** : revue en lecture seule, à la demande de Vincent, depuis
`openinterests-reviews`.

**Choix du modèle (règle Vincent, 2026-09-01).** Claude ne peut pas changer son propre modèle : `/model` est une
commande de Vincent. Défaut : Opus. Fable seulement pour la conception adverse — figer un protocole, chercher ce qui
invaliderait un résultat, arbitrer une décision structurante —, entre deux tâches.

**Revue indépendante — format (convention Vincent, 2026-09-01).** Le relecteur est en lecture seule ; une revue = un
message consolidé, annotations avec chemin, ligne et SHA ; il ne propose pas de correctif ; Claude répond à chaque
objection (VALID → correction et preuve ; INVALID → contradiction et preuve ; UNCERTAIN → escalade) ; sévérités BLOCKER /
IMPORTANT / MINOR. Le retour d'un relecteur, même transmis par Vincent, n'est pas sa décision : seuls ses mots ratifient.

---
*Sources : carte de `docs/` `docs/README.md` · mandat en cours `docs/machine/BETA-MAINNET-MANDATE.md` · plan Mainnet
`docs/machine/MAINNET-READINESS-PLAN.md` · mandats du produit `docs/machine/STRATEGIES-IDEAS-MANDATE.md`,
`docs/machine/IDEAS-MANDATE.md`, `docs/machine/METRICS-MANDATE.md`, `docs/machine/PORTFOLIO-MANDATE.md`,
`docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md` · process `CLAUDE.md` et `.claude/skills/` · contrat de capital
`docs/CONTRAT-CAPITAL.md` · histoire de Machine et preuves `docs/README.md` §3 · le récit des phases précédentes :
`git log -p docs/PILOTAGE.md`.*
