# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (mandat Vincent 2026-09-18) : le récit des
phases précédentes se lit par `git log -p docs/PILOTAGE.md`.*

## 1 · Cap (pitch de Vincent, 2026-11-08)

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
n'est prétendu ; pas de moteur de backtest maison, TradingView ne sert qu'au
backtest ponctuel, hors production. Les graphiques du produit sont ceux de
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

## 2 · Position actuelle (2026-11-15)

**Testnet est l'environnement de test permanent du produit** (décision de Vincent du 2026-11-02 ; les campagnes de
qualification sont abandonnées). Mécanisme (#1169, `docs/machine/MOMENTUM-TESTNET.md` §6) :
- une autorisation permanente `testnet-standing-2026-11-02`, sur le réseau Testnet et le compte `0x…6ba7` seulement ;
- le négociant n'ouvre que sur un commit intact, journalise `code_running` et n'ouvre plus rien si son code change.

Inchangés : la confirmation par l'utilisateur de chaque ordre, le risque du Profil, les protections, le disjoncteur et
le contrôle de retrait. Mainnet garde son propre GO.

**Seuls les trades manuels sont présentés** (Vincent, 2026-11-03) ; les propositions des stratégies sont masquées.
Le mandat Trade Ideas (ratifié le 2026-11-12) lève la pause pour les idées seulement : une idée n'est jamais une
proposition, l'utilisateur prend son plan et confirme son ordre.

**En service sur le VPS : `a5fa7e57`** (2026-11-15, Testnet, par `scripts/deploy_testnet.sh`) : **Strategies › Ideas**
(#1329, validé à UX-S2), ses correctifs réseau et téléphone (#1332), **les retours de l'essai idée → trade de Vincent**
(#1334, « ok validé ») — Ideas montre les stratégies suivies, colonnes au modèle de Markets, « Copy trade », résultat
d'une idée terminée en R, temps restant —, la marge de démarrage du pilote paper (#1335, `deploy/` ratifié) et un
format compact corrigé dans le navigateur (#1336) — voir §4. Avant eux, `dfb5d90f` (2026-11-13) : **la revue des
parcours** (#1297, #1298, #1299). Avant elle,
`97366b44` (2026-11-12 ~21:10 UTC) : **Trade Ideas**, validé par Vincent sur les vrais écrans le 2026-11-12 (« Écrans validés, avec le raccord du Stop en pourcentage
décrit sur eff86e6c. », #1294 ; mandat `docs/machine/IDEAS-MANDATE.md` rév. 7 et son amendement du soir) — voir §4.
Avant lui, `53664c5a` (lots A et B, le juge des idées) puis `32d2b879` (métriques) ; et `83775b67` (2026-11-10, Testnet, par `scripts/deploy_testnet.sh`) : **Portfolio**, validé par Vincent sur les vrais
écrans le 2026-11-10 (#1267, mandat `docs/machine/PORTFOLIO-MANDATE.md` rév. 3.4, contrat de capital R6 #1264) :
- Markets · Portfolio, la puce du compte ; Positions en une liste (« Not managed », « Pending order ») ; Stats ;
  Trade journal par trades fermés ; Risk et Set my risk ; Playbook ; Settings ;
- la taille au minimum de trois (perte max, capital, mouvement du jour visé par le drawdown toléré), chaque réglage
  appliqué quand il existe ; jamais bloquée par un profil incomplet ni par une volatilité illisible ;
- le risque et le levier choisis par trade, le levier jusqu'au maximum de l'actif sur Hyperliquid ; « Liquidation
  before stop », « Insufficient margin » ;
- Volatility dans Markets ;
- négociant, approbation, admin, tableau de bord, suivi et éditeur relancés sur ce commit, rien en vol ; pages servies
  vérifiées sur le compte réel (profil à 2 réglages sur 3 : capital 500 $, perte max 1 %, sans drawdown).

Avant Portfolio, `cc701852` (2026-11-08) portait, en plus de `1db51e00` (page de l'actif sur place #1185, #1187 ;
défauts d'exécution du premier vrai trade #1188) :
- D1 (#1190) : Telegram réservé aux recommandations sur Testnet, registre d'incidents, anomalies dans Trade et Positions ;
- D2 (#1191) : un format de prix, Markets en Long / Short / Order, colonne de gauche au réseau de l'ordre ;
- D3, la vitesse, sur le serveur actuel (#1194 – #1209) : une page d'actif servie en 0,06–0,11 s au lieu de 1,0 s,
  affichée en 0,2–0,4 s ; une modification du plan en 0,1 s ; l'exécution paper à 7 s de calcul au lieu de 14–17 s ;
- D5, le bloc de trade permanent et l'envoi en un appui (#1212, #1213, #1214) : la cotation affichée est celle qui part,
  sinon les nouveaux chiffres s'affichent et l'appui suivant envoie ; le même bloc de la préparation à la position, ses
  protections telles que l'exchange les tient ; Move stop, Move Target et Reduce en un appui revérifié ; Market sans
  ligne Entry (commentaire de Vincent à C2). Les onglets Position et Orders restent : leur retrait, recommandé par la
  revue GPT et jamais demandé par Vincent, a été annulé (#1216).
- Les prix proposés compris (#1218, décisions D1 à D4 de Vincent du 2026-11-07, `openinterests-reviews/46-levels-clarity`) :
  un marché que Testnet ne traite pas (ZEC retiré, XRP absent) garde son bloc grisé, « Not traded on Testnet » sur son
  bouton, une seule source de prix ; les fenêtres disent l'ordre, le Fib sous ses deux extrémités datées et tracé sur le
  graphique, une ligne par prix ; le Fib sur les sommets et creux du ZigZag de TradingView (10 bougies, 3 × ATR de
  Wilder), du dernier creux intact au plus haut depuis, cinq niveaux standard ; niveaux lus une fois, bougies de chaque
  unité gardées ; changer de sens vide entrée, stop et Target. Page servie en 0,12 s à chaud, 0,36–0,47 s au premier
  actif ; la recote d'un Market toutes les 10 s coûte 15 ms.
- Choisir un prix en le voyant (#1221, décisions R1 à R10 de Vincent du 2026-11-07, `openinterests-reviews/47-fib-anchors`,
  mandat du trade manuel §0nonies) : jusqu'à trois mouvements pour le Fib ; un prix pris ne bouge jamais tout seul (son
  côté vérifié à chaque clôture, jamais recalculé), un Fib pris garde son mouvement ; une seule liste par distance, Fib
  compris, noms normaux dans la liste et courts sur le graphique ; RR sous chaque prix dès que les deux autres sont
  posés ; inutilisables repliés par raison ; Stop et Target aux bornes du mouvement, le stop au niveau exact ;
  « Confirm » ; sur le graphique les bornes et le seul prix visé. Vrais écrans :
  https://claude.ai/artifact/J7yLsjx9deoDs31y3v3jFB.
- Modifier un ordre au carnet (#1225 et #1233, décisions M1 à M7 de Vincent du 2026-11-08,
  `openinterests-reviews/48-modify-order`, mandat du trade manuel §0decies) : Entry, Stop et Target d'un ordre au carnet
  s'ouvrent dans la fenêtre de prix, la taille du Profil dite sous le champ ; Confirm charge, puis une notification
  « Order updated » ou, en rouge, « Order not updated » et sa raison ; Orders est l'historique de l'actif (l'ancienne
  version « Cancelled », la nouvelle « Open ») ; Move stop et Move Target en un appui, même notification. Mécanique :
  la modification native de Hyperliquid, mesurée par l'essai Testnet `modify-attached` du 2026-11-08 (même cloid,
  nouvel oid ; le stop attaché modifié dans le même appel). Issues partielles (M4 bis) : une jambe seule acceptée
  revient en arrière ; un remplissage pendant le changement l'abandonne, ce qui est rempli gardé et protégé d'abord ;
  un stop au-delà de la liquidation refusé ; la Target seule n'envoie rien.

**Le premier vrai trade manuel** est passé le 2026-11-03 : BTC long, limite remplie en huit parts. La position a été
vérifiée ensuite sur Testnet : un stop, une Target.

**La passe horaire des faits de Markets, observée en réel** (nuit du 2026-11-03 au 04, observateur retiré ensuite) :
- Markets n'a montré aucune valeur périmée ni en attente entre 00:00 et 02:00 UTC ;
- la passe lourde de 00:20 a pris 54 min et s'est arrêtée à sa limite avec 345 marchés sur 347 ; elle a surtout
  attendu le plafond de lectures, pour 37 s de calcul ;
- les deux marchés restants ont été repris par la passe suivante (347 sur 347 en 645 s) ;
- les passes ordinaires durent environ 13 min ;
- la fenêtre élargie (#1176) est en service.

**Le VPS ne sature plus** (1 vCPU, 961 Mo ; mesures du 2026-11-04 après D3) : charge sous 0,6, aucun échange avec le
disque (300 à 500 pages par seconde avant), environ 200 Mo disponibles, aucune tâche en échec depuis 14:04 UTC.
**Le changement de VPS est reporté** (Vincent, 2026-11-04) : dernier recours, aucun achat ni changement d'offre. Les
lenteurs restantes viennent du réseau vers Hyperliquid (0,23–0,35 s par réponse depuis le VPS), que la taille du VPS ne
change pas. Bilan : `openinterests-reviews/45-trade-block/` et https://claude.ai/artifact/G9Ysj5AwvVfxKGDmNM3Qbc.

**Incidents ouverts : 1, corrigé, à fermer** (`scripts/machine/incidents.py check`, 2026-11-15) :
`openinterests-paper.service`, deux exécutions tuées par leur limite de démarrage de 50 s au changement de jour UTC
(depuis le 2026-11-08) ; rien de perdu. Marge portée à 110 s, ratifiée par Vincent le 2026-11-15 et installée à
`a5fa7e57` ; l'incident se ferme après un passage de minuit propre (2026-11-16 00:00:10 UTC).

Ce qui est en service depuis les phases précédentes :
- **« Key level » automatique** (#1093 moteur, #1094 Builder, #1096 couverture) : le niveau franchi à la
  clôture, sinon le plus proche devant ; ordre de la stratégie conservé (option B) ; une période non couverte
  ou une bougie manquante = « Unknown », jamais une absence prouvée. **Limite produit conservée** : environ
  27 % de l'échantillon (12 marchés sur 45, cotations récentes) ne peut pas utiliser le choix automatique ; ce
  n'est ni un délai général ni une conclusion économique ;
- **l'onglet « Playbook »** (#1099) et la **page Playbook v15** (#1101, validée par Vincent ; maquettes
  `openinterests-reviews/39-playbook-rules-mockups`) ;
- **le temps de chaque étape de l'ouverture d'une carte Telegram** (#1100) : la lenteur de « Open trade » se
  mesure à la prochaine ouverture réelle ;
- **l'aperçu du Builder au prix réel de l'ordre** (#1102) : taille, risque, RR et verdict au prix de la limite ;
  une limite incohérente avec le stop est refusée avec sa raison ; présentation = le bloc Trade validé ;
- **les quatre parcours d'entrée** (#1103 – #1105, validation groupée de Vincent le 2026-10-29, revue 4/5) :
  immédiat, limite à Confirm, autorisation puis immédiat, autorisation puis limite, distingués dans la liste,
  la confirmation, l'en-tête, le suivi et le graphique (prix prévus, seuil, ordre au carnet, remplissages) ;
  références figées, un test refuse tout candidat restant (`tests/test_no_pending_candidate.py`) ;
- **les Notifications** (#1108 envoi, #1109 page ; validées par Vincent le 2026-10-30, revue 4/5 ; cadrage
  `openinterests-reviews/40-notifications`) : récapitulatifs d'opportunités « At each close » (défaut, le
  comportement d'avant) ou « At chosen times » (heures et jours de Paris choisis, au plus un récapitulatif par
  créneau, jamais expiré, vide ni non décidable) ; une stratégie peut être retirée des récapitulatifs sans
  toucher son activation ; ordres, remplissages, protections et alertes restent immédiats. Aucun réglage
  enregistré à ce jour : le service suit « At each close » ;
- **« Watching seul » à chaque clôture** (#1112) et **la Target d'une entrée limite mesurée en R depuis son prix
  limite**, « 2 R bruts au prix limite », pour A et C (#1113 ; B depuis le remplissage, l'entrée immédiate depuis
  le prix maximum) : décisions de Vincent du 2026-10-30.

**Le chemin d'ordre n'est pas encore vu sur un compte réel.** Le plan chiffré, la page d'attente, les quatre
parcours et le trade manuel n'ont été vus que sur des scènes de test ; ils se constatent désormais sur Testnet, au
choix de Vincent, sans campagne.

**Déployé le 2026-11-01 (`0a3dcdf0`) — le chantier Builder, clos** (cadrage
`openinterests-reviews/42-builder-cadrage`, règles R1 – R5 ratifiées le 2026-11-01, auto-revues dans `lot-b/` et
`lot-c/`, lot D retiré par Vincent) :
- la divergence proposée à un Setup Daily (#1116) ;
- **lot A** (#1118, #1119) : « Rename » dans le menu ⋯ ; un interrupteur Active / Inactive sur chaque ligne du
  Playbook ;
- **lot B** (#1120 – #1128, #1130 – #1134, #1136) : EMA sur tout l'historique ; divergence sans borne de 60 bougies ;
  longueurs reconnues nommées ; l'entrée choisie au trade (Market buy · Limit buy, chaque limite avec son RR, sa
  taille et son levier), décision fixe au défilement ; les fins du contrat, « Cancelled if », dans le négociant ;
  Telegram Approve Market · Define Entry · Reject ; le cycle sans durée (marque de compatibilité « sans fin »
  2100 sur `valid_until_ms`, aucune échéance affichée) ; une proposition dépassée retirée à la passe suivante ;
  conventions sans champ (plus de « Wait up to » ni de sortie au temps, invalidation facultative) ; section
  Confirmation à plusieurs règles et page Watching. Mutations ciblées tuées : 11 (#1124), 8 (#1130), 17 (#1134) ;
- **lot C** (#1129) : Spot CVD et Spot volume change sur Binance spot ; le CVD d'une nouvelle divergence lu sur
  Binance spot.

Les écrans de ces lots n'ont encore été vus que sur des scènes de test.

**Contraintes actives.** Aucun ordre Mainnet, aucune bascule automatique :
le Mainnet est une décision distincte de Vincent. Contrat de capital R6, ratifié par Vincent le 2026-11-10 (#1264),
sans aucun montant (paramètres économiques au Profil) ; `deploy/` ratifié par Vincent ; aucun achat ni second VPS
sans décision explicite.

**Depuis Portfolio, sur la même tête** : « Pending » en un mot et « Data delayed » en pastille grise (#1273) ; un même
cadre sur toutes les pages, la carte du profil de risque à jour sans recharger (#1274) ; les corrections ordinaires de la
revue d'ensemble 52 — Set my risk revient d'où on l'a ouvert, l'onglet d'origine reste allumé, Search garde prix et
volume à l'ordinateur, les fenêtres sont modales au clavier (#1275).

**La refonte ordinateur de la revue d'ensemble 52** (maquettes validées par Vincent le 2026-11-10,
`openinterests-reviews/53` ; vrais écrans : `openinterests-reviews` et l'artefact « Portfolio livré à l'ordinateur ») :
- fondations : une garde contre les collisions de classes CSS, la palette en variables `--oi-*` (#1276, #1278) ;
- un seul vert et un seul rouge, graphique compris, six tailles de texte (#1279) ;
- Portfolio en onglets — Positions, Open orders, Trade history, Funding —, la liquidation et le ROE sur chaque position ;
  le seul pourcentage de l'app est le ROE de Hyperliquid (décision de Vincent) ; la carte Risk à droite ; une seule
  pastille Long/Short ; l'onglet Position de l'actif avec les colonnes de Portfolio (#1280) ;
- Risk, Set my risk, Settings et Notifications en une colonne centrée à l'ordinateur (#1281) ;
- les gestes Close, Stop et Target dans la ligne de Portfolio : abandonnés (Vincent) — la ligne ouvre la page de
  l'actif, où ils sont ;
- le téléphone inchangé, hormis le pourcentage du P&L (le ROE).

**DORA, semaine au 2026-11-15, clôture de Strategies › Ideas et de l'essai idée → trade** (skill `dora`,
`scripts/dora_week.py` ; la semaine d'avant entre crochets) :
- Change Lead Time : jusqu'au merge sur `main`, médiane 22 min, 90e percentile 3,0 h sur 87 PR [13 min · 2,9 h sur 77]
  (cibles sans capital tenues) ; jusqu'à la **mise à jour du dépôt VPS**, 1,4 h · 11,6 h [1,3 h · 13,6 h] ; **mise en
  service : inconnue** (aucune preuve gardée) ;
- Deployment Frequency : 87 merges sur `main`, 41 mises à jour du dépôt VPS en sept jours [77 · 40] ;
- Change Fail Rate : 3 % (3 PR sur 87 se disent correctifs, par leur titre) [1 %] ;
- Failed Deployment Recovery Time : aucun retour arrière ; un échec corrigé en avant n'est pas identifié [idem] ;
- Deployment Rework Rate : 41 % (36 PR sur 87 ont relancé leurs tests ; réépinglages et relances instables compris)
  [35 %] — **toujours haut**. Cause vue cette semaine : une PR qui attend une validation d'écran passe plusieurs
  têtes (commentaires de Vincent intégrés, puis réépinglage et nommage en un commit) ; et trois tests `render` sans
  `journey`, qu'aucune voie CI ne joue, avaient pourri sur `main` (#1336). À corriger dans le processus : une voie CI
  qui joue tous les tests `render`, au moins chaque nuit.

## 3 · Pourquoi cette étape

Le premier vrai trade manuel (BTC #323, 2026-11-03) a fait apparaître ce que les scènes de test ne montraient pas :
- des défauts d'exécution sur un remplissage partiel, corrigés et déployés ;
- une page qui change de forme à chaque état du trade ;
- des prix écrits de quatre façons ;
- une lenteur liée au serveur ;
- un Telegram encombré d'alertes techniques.

Vincent a tranché six points le 2026-11-03. La phase rend la page de l'actif fiable et lisible pour trader tous les
jours, avant de reprendre les stratégies.

## 4 · Prochaines décisions, et le livrable qui les permet

**Décisions attendues de Vincent (2026-11-15)** — page https://claude.ai/artifact/1kTpDyhTL8Q3fUhyArzTz5,
`openinterests-reviews/65-rapidite-correctifs/` :
- **trois correctifs d'interface** à valider sur les écrans (« Market data · Mainnet » et « Mainnet funding », le tableau
  Position à 1 280 px, la légende du graphique au téléphone ; branche `fix/ui-mainnet-data-position-legend`) ;
- **la rapidité**, mesurée sur le produit servi : une page d'actif attend 3,4 s le premier prix du flux Hyperliquid,
  chaque geste du ticket fait un aller-retour au serveur (0,15 à 1,2 s), le rendu de la minute occupe le seul vCPU,
  Markets pèse 1,4 Mo. Trois lots proposés : 1 le prix tout de suite et vivant (+ priorité basse du rendu, `deploy/` à
  ratifier) ; 2 des pages légères ; 3 un ticket recalculé dans le navigateur (touche le ticket d'ordre, décision
  séparée) ;
- **bêta Mainnet** : mandat révision 3 **ratifié par Vincent le 2026-11-16** à la tête `0c7f7ab5` et fusionné
  (#1295, `ead8cc7b`, `docs/machine/BETA-MAINNET-MANDATE.md`) — application partagée, signature dans le navigateur,
  ordres tenus par Hyperliquid ; il autorise la construction de ses deux chantiers, jamais un essai signé, un ordre
  Mainnet ni une ouverture ; premier checkpoint réservé : UX-B1 ; son complément 3.1 — parité fonctionnelle, stratégies
  personnelles publiables, 8 950 – 16 000 lignes au total — **ratifié le 2026-11-16** à la tête `d3149c86` (#1356) ;
  amendement 3.2 (décisions UX-B1 : arrivée sur Markets, profil public, aide de la limite, aucun quota visible, notre
  fenêtre « Connect », toast et bandeau) **ratifié le 2026-11-16** (#1363). **UX-B1 validé** le 2026-11-16 (v3,
  `openinterests-reviews/57…/ux-b1`) ; design system ratifié (#1360). **Construit, mergé et déployé sur Testnet
  (2026-11-16/17)** : l'empreinte des ordres refuse un fichier absent (#1359) ; la connexion côté serveur (#1364) ;
  « le compte comme donnée » — compte par requête (#1362), fichiers sous l'adresse avec la migration jouée sur le VPS
  (#1366, 591 fichiers), routes par session en modes « single »/« session » (#1367) ; A3 lots 1 et 4a — la part du
  compte par sa route, le comptage des lectures des pages (#1368, #1369) ; A5 lot L1 — les routes de connexion et les
  en-têtes d'encadrement (#1370). Chaque lot : plan revu par Fable, revue adverse Codex jusqu'à convergence. **En
  attente de Vincent** : le budget des postes (A2 ≈ 3 100 lignes réelles, A3 680 – 1 020, A5 2 240 – 2 720, charge
  simulée 810 – 1 300, contre les enveloppes du mandat) ; `wagmi` ou le module sans bibliothèque, après une séance
  d'essai avec ses wallets ; le poste « pages de compte par session » (Portfolio, Settings… pour un autre compte) ; le
  plafond de lectures des pages après le rapport du comptage ; les sources fixes de la passe des faits ; le partage du
  budget de lectures entre la copie Testnet et la bêta. Plans : `openinterests-reviews/57…/a2-compte-donnee`, `a3-rendu-commun`,
  `a5-connexion`, `a8-charge-simulee` ;
- toujours ouverts : « Close above B » dans « + Add » de Confirmation
  (#1330).

**Livré et déployé le 2026-11-14/15 : Strategies — découvrir des trades et choisir ses méthodes.** Mandat
`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rév. 1 (#1321), construit et validé par Vincent au checkpoint UX-S2 (#1329,
`openinterests-reviews/62`, `63`), clos le 2026-11-14. Puis l'essai idée → trade de Vincent (`openinterests-reviews/64`,
#1334, validé « ok validé » le 2026-11-15), qui amende le mandat : Ideas, la liste à gauche d'Asset et les cartes
montrent les stratégies **suivies** (une adresse peut en nommer une autre) ; chaque colonne d'Ideas porte l'en-tête des
colonnes de Markets, son menu de stratégies de son sens ; une idée terminée dit son **résultat en R** (Target : le R du
plan, stop : −1R, sinon aucun), son plan et son Why ; la validité se lit en **temps restant** ; le bouton de la carte
s'appelle **« Copy trade »** ; le ticket et « Copy trade » en rouge pour un Short, en vert pour un Long. **Ensuite** :
la suite de l'essai de Vincent (Builder, premier ordre réel ; marge libre perps ≈ 27 $, le transfert depuis Spot est
sa décision).

**Livré et déployé le 2026-11-13 : la revue des parcours** (#1297, #1298, #1299 ; validées par Vincent, relues en lecture
seule sur le produit servi, `openinterests-reviews/58-revue-parcours`, `59-conditions-check`, `60-chaine-qualite`). La
chaîne de qualité est sur `main` (`docs/LIVRAISON.md`, « La chaîne de qualité ») ; une session neuve l'a retrouvée et
appliquée à la clôture réelle de ce chantier (`60-chaine-qualite/REVIEW.md`). **Limites** : le Check ne dit pas
« jugée » pour une clôture jugée avant le déploiement (l'enregistrement existe dès la clôture de 12:00 UTC) ; le message
Telegram de fin de trade reste à observer au prochain trade clos ; la revue Codex d'un cadrage n'a pas encore tourné sur
un vrai cadrage. **Ensuite** : ces observations ; aucune décision de Vincent attendue sur ce chantier.

**Livré et déployé le 2026-11-12 : Trade Ideas** — « Quels sont mes prochains trades, pourquoi, et qu'est-ce que
j'attends pour agir ? » Mandat `docs/machine/IDEAS-MANDATE.md`, révision 7, ratifié le 2026-11-12, et son amendement du
soir (garde à l'envoi ratifiée, Builder du §6.4 sur les composants du Builder validé, onglets de Portfolio, heures).
Lots A–G : #1292, #1293, #1294 ; **validés par Vincent à UX-I2** (vrais écrans `openinterests-reviews/56-trade-ideas-ux-i2/`,
page https://claude.ai/artifact/ExYuiZ4rZfHdgpn2wdWiNm) ; **en service sur Testnet `97366b44`**. Ce qui est en service :
- trois stratégies simples actives, non évaluées (Spot bid · Breakout, Short build-up · Breakdown, Volume spike ·
  Breakout), jugées par la passe horaire à la clôture que cette passe couvre (75 min) ; leurs idées dans Markets
  (Explore, Trade Ideas), sur la page de l'actif (carte, « Why »), dans le récapitulatif Telegram ;
- « Use this plan » : un ordre limite à la borne du plan, confirmé par l'utilisateur ; l'origine portée jusqu'à la
  position ; **la garde à l'envoi** refuse un ordre dont le dernier carnet lu a passé le stop (elle ne couvre pas un
  mouvement après cette lecture) ; Funding en un montant signé ;
- Data : « Readings », un résumé par famille ; Price en dernier ; moyennes 1D et 1W, VWAP 1D/7D/30D, volatilité contre
  ses 90 jours ; la période dite une fois ;
- Portfolio : des onglets sur chaque page (plus de bouton retour) ; le Playbook (liste, fiche, Builder des quatre
  temps sur les composants du Builder validé : Context et Setup sur les familles, mesures, lectures et niveaux de Data,
  Plan du §6.4, aperçu calculé comme les idées produites) ;
- vérifié après déploiement : six services actifs, pages servies à 200 (Playbook, fiche, Builder, Notifications,
  Markets, Journal, Settings), aucune idée tardive affichée, l'aperçu servi (350 marchés jugés), registre d'incidents
  sans nouvel incident ; **première passe horaire du nouveau code** (21:20 UTC) : 350/350 marchés en 804 s, poids 7 371
  (référence 797 s, 7 313 : +1 %), 0 idée née, les 2 idées tardives encore ouvertes terminées « late », récapitulatif
  sans erreur.

**Limites, dites à la mise en service** : les 3 idées réelles de la première passe (GOLD, MSTR, NATGAS) ont été jugées
trop tard — elles ne s'affichent nulle part ; aucune idée réelle n'est à l'écran avant la prochaine clôture qui en
donne une ; la profondeur du carnet n'est pas une condition (lue en direct par le navigateur) ; l'ancienne liste du
Playbook reste dans le code, non servie, pour un nettoyage séparé ; deux défauts visuels antérieurs restent pour une
correction séparée — le tableau Position coupé à 1 280 px, la légende du graphique au téléphone.

**Ensuite** : observer les premières idées réelles recevables (à chaque clôture 4H et Daily) ; la correction séparée des
deux défauts visuels ; le nettoyage de l'ancienne liste ; le cadrage de la bêta Mainnet reste séparé.

**Livré et déployé le 2026-11-11 : mieux comprendre et utiliser les métriques** (mandat
`docs/machine/METRICS-MANDATE.md`, révision 4 ; cadrage et maquettes `openinterests-reviews/54-metrics-cadrage/`,
vrais écrans `54-metrics-cadrage/m2/`, page https://claude.ai/artifact/2uS5hV9CLgJEyPrgusGySH). Lots A (#1285) et B
(#1286) en service depuis 93f75d7e ; lots C et D (#1287) **validés par Vincent à UX-M2 le 2026-11-11** avec les écarts
déclarés (Data sur une colonne à cette largeur, périodes explicites dans les critères, onglets au-dessus du titre, vue
gardée par une page ouverte), le filtre initial à 1 M$ maintenu, plus le raccord demandé (« $40.0M · 24h » sous
Volume × et Volume % à une autre période) ; mergés et **en service sur Testnet 32d2b879**. Ce qui est en service :
- Markets : cinq familles et leur ⓘ ; « Volume × », le volume rapporté à l'habituel de l'actif ; quatre vues — « My
  columns » (les colonnes enregistrées, intactes), Overview, Price × open interest, Flows — ; sur téléphone, les
  colonnes d'une vue en onglets ; un filtre initial « Volume Perps $ ≥ $1M » sur 24h pour un profil neuf ;
- page d'actif : l'onglet Data sur sa propre période, CVD Spot $ et CVD Perps $ chacun avec sa part de volume, une
  fiche ⓘ par famille, des lectures pour les cryptos seulement ; « Open interest % » en contrats sur toute venue.
Mise en service vérifiée : profil réel de Vincent identique à l'octet (« My columns » s'ouvre), `code_running` au
redémarrage du négociant. Charge mesurée le même jour, avant → après : passe horaire ordinaire 837–915 s, poids
7 486–8 396 → 797 s, poids 7 313 ; rendu de la minute 2,1–3,1 s (médiane 2,3) → 2,1–3,2 s (médiane 2,3) ; Markets
servi en 3 ms, 1 029 → 1 100 Ko (218 → 241 Ko compressés) ; page BTC servie 0,11–0,33 s → 0,12 s, 1 038 → 1 132 Ko.
Limites : temps au téléphone non mesuré ; mémoire de la passe non enregistrée par systemd ; un profil neuf voit OTHERS
en tête de Volume × (seuil gardé par Vincent). Reportés : le contexte historique du funding, l'open interest contre son
historique, le spread, les métriques d'entrée d'un trade dans le Journal.

**Livré et déployé le 2026-11-10 : Portfolio** (§2 ; cadrage, maquettes v9, revues et vrais écrans :
`openinterests-reviews/51-portfolio-cadrage/`, page https://claude.ai/artifact/KvsCgfM3uGy8uPJGjXBbw8). Ce qui reste :
- **la nuit** : la passe des faits lit d'abord la queue journalière (#1266, en service depuis le 2026-11-10 06:42 UTC).
  Référence d'avant : la nuit du 9 au 10, le dernier marché a eu sa bougie de la veille à 01:31 UTC (passe de 00:20
  incomplète à 01:14). Mesure réelle sur trois nuits à partir de celle du 10 au 11, dite telle quelle à Vincent ;
- l'usage réel sur Testnet : Set my risk sur le compte (le drawdown manque), un trade dimensionné par le profil.
Aucune décision de Vincent n'est attendue sur ce chantier.

**Livré et déployé le 2026-11-09 : les filtres globaux de Markets** (cadrage, maquettes et vrais écrans
`openinterests-reviews/50-markets-global-filters`, ratifiés par Vincent ; #1245 – #1247, main d5b2a34b, VPS d5b2a34b).
Une barre de filtres (types d'actif, unité de temps commune 1h · 4h · 24h · 7d, critères liés par ET), Volume Perps $ et
Volume Spot $, les données de plus de 15 minutes jamais montrées comme actuelles. Migration du profil réel écrite au
déploiement (une condition sur 1h retirée), sauvegarde gardée. Passe des faits mesurée : 848 s, poids 7 669 (avant :
843 s, 7 538). Volume % 7d se remplit d'ici le 2026-11-10 ~07:30 UTC (séries 1h gardées de 320 à 340 bougies, une par
heure). En attente : Market cap (CoinMarketCap Basic, clé à créer par Vincent) ; recommandé : la même règle de fraîcheur
pour Search et l'en-tête de la page d'actif, avec ses maquettes.

**Phase en cours (depuis le 2026-11-03) : les six décisions de Vincent après le premier vrai trade**, intégrées au
mandat du trade manuel (révision 8, §0septies, #1189) :
- prix au format Hyperliquid partout ;
- envoi en un seul appui, sans ordre sur des chiffres changés ;
- bloc de trade permanent ;
- Markets en « Long » / « Short » dès le premier remplissage, « Order » sinon ;
- VPS en 2 vCPU et 4 Go, **reporté** par Vincent le 2026-11-04 (dernier recours) ;
- Telegram réservé aux recommandations, et les erreurs techniques suivies jusqu'à leur résolution.

Revue de référence : `openinterests-reviews/44-asset-page-ux-review`.

Avancement :
- **D1 (#1190) et D2 (#1191)** : ratifiés, mergés et déployés.
- **D3, la vitesse sur le serveur actuel** : faite et déployée (`e0279b80`).
- **D4, maquettes du bloc permanent et de l'envoi en un appui** : ratifiées par Vincent au checkpoint C1 le 2026-11-05,
  avec les choix A, B et C (mandat révision 9, §0octies).
- **D5, construction** : vrais écrans ratifiés au **checkpoint C2** le 2026-11-05 (tête 7855effa ; page
  https://claude.ai/artifact/J1KfCVbXqxeZYNxMaB9Ts5, `openinterests-reviews/45-trade-block/` §10), mergée et déployée
  sur Testnet (`66a581ae`, puis `41c48f93` avec les onglets). Limites dites à C2 : après Move Target, le ✓ peut viser l'ancienne vente quelques
  secondes ; après un stop déplacé pendant un partiel, ce qui se remplit ensuite est couvert au cycle suivant du
  négociant (environ 11 s) ; l'écart du carnet ne se voit qu'en réel.
- **Modifier un ordre au carnet (§0decies, M1 à M7)** : lots A (#1225) et B (#1233) ratifiés, mergés et déployés
  sur Testnet le 2026-11-08 (`cc701852`). Limites : prouvé sur la doublure Testnet et par l'essai `modify-attached`,
  pas encore par un ordre modifié depuis la page sur Testnet ; l'expiration signée de 30 s par un test unitaire ;
  pendant un cycle du négociant, le reste d'un ordre abandonné peut encore se remplir, protégé.
- **Méthode (Vincent, 2026-11-08)** : avant de présenter, la vérification contradictoire (skill
  `verification-contradictoire`, #1234 ; `docs/LIVRAISON.md`, « Ce que vaut une preuve »).
- **Ensuite** : l'usage réel sur Testnet, dont la première modification d'un ordre depuis la page ; les six décisions
  du 2026-11-03 sont toutes traitées (la cinquième, le VPS, reportée).

Ligne d'arrêt du chantier : le 2026-11-29.

**Prises par Vincent le 2026-11-01 et intégrées** : les règles R1 – R5 du Builder (lots A et B mergés).
**Ratifié par Vincent le 2026-11-01 : le mandat « Processus de trading manuel »** (révision 5, base 512cc276,
`docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md` ; cadrage `openinterests-reviews/43-manual-trade-process/`) : Markets en
lectures, page de l'asset en trois volets (hypothèse à valider aux maquettes), trade manuel sans stratégie dans le
circuit d'ordre existant, prix assistés, filtres Context ; 3 550 – 4 700 lignes, 21 – 27 PR, ligne d'arrêt au jour 28.
Opus construit le lot 1 (contrat, sans écran) et présente d'abord les maquettes des parcours complets ; **précision de
Vincent du 2026-11-01** : l'UX est validée (UX-M1) **avant la construction** de toute interface (Markets, page de
l'asset, préparation, filtres, nouvelles interactions), prototypes sur scène isolée, puis construction autonome et
vrais écrans en une validation groupée (UX-M2) ; GO Testnet de déploiement après la campagne ; rien de déployé sans ce GO.
**Avancement (2026-11-01)** : **lot 1 mergé** (#1140, #1141, #1143 ; `main` 15fedb20) — l'enregistrement manuel sans
stratégie (`research/manual.py`), l'admissibilité à deux branches aux trois points, le dimensionnement sur le max du
Profil, la fiche « manual <id> », la preuve de bout en bout sur la doublure (quatre combinaisons, remplissage partiel,
cas de la revue), les fins d'une limite au repos, Journal et Performance « Manual », Notifier aveugle ; 11 mutations
ciblées tuées ; rien de déployé. **UX-M1 validé par Vincent le 2026-11-02** (https://claude.ai/artifact/4xGrJNt5SdYiDVHRoZfXEP, dossier
`openinterests-reviews/43-manual-trade-process/ux-m1/` ; arbitrages A – L ratifiés ; deuxième revue indépendante 4,5/5,
sa correction faite) : Markets en colonnes (combinaison dans le menu, nom pour une colonne combinée, mémoire serveur),
une seule page par asset, wizard des gestes, Performance supprimée, aucun Telegram pour un manuel — reportés au mandat,
révision 6 (§0quinquies). **Budget révisé ratifié par Vincent le 2026-11-02** (4 500 – 5 750 lignes, 23 – 27 PR,
15,5 – 20 jours, arrêt au jour 29 compté du 2026-11-01 : le 2026-11-29 ; §6). Opus construit les interfaces (lots 0, 2,
2b, 3, 4, 5), PR en brouillon, puis présente les vrais écrans en une validation groupée (UX-M2) ; rien de déployé.
**UX-M2 validé par Vincent le 2026-11-02** (« ok validé ») après deux passes de revue indépendante fermées :
- les vrais écrans en PR brouillon #1146 → #1164, page https://claude.ai/artifact/S9C4dvdU55SrthHFn48kWs, dossier
  `openinterests-reviews/43-manual-trade-process/ux-m2/` ;
- les arbitrages A à I sont reportés au mandat (révision 7, §0sexies) ;
- **mergé** : PR consolidée #1166, tête 6942c25b ratifiée par Vincent (« Ok go »), merge 9015e663 ; elle porte
  l'alignement « Review order → Place order » (H) et les références réépinglées une fois ; les brouillons #1147 →
  #1164 sont fermés comme intégrés ;
- **rien de déployé** ;
- **ensuite** : « 2.3% » mergé (#1168) ; tout est déployé le 2026-11-02 avec la passe horaire (G).
**Prises par Vincent le 2026-10-30 et intégrées** : la Target d'une limite depuis son prix limite (#1113) ;
signaler les attentes seules en « At each close » (#1112).

**Testnet, environnement permanent (depuis le 2026-11-02)** : Vincent y choisit ses trades et ses gestes ; aucun
trade forcé pour démontrer. Prochaine décision : la suite du plan Mainnet, quand Vincent la reprend.

**Gardés derrière leur propre GO :** la suite
du plan Mainnet (`docs/machine/MAINNET-READINESS-PLAN.md` : scénarios V8 – V13, campagne complète de
mutations, dossier ; ligne d'arrêt 2026-11-10) ; le Mainnet lui-même.

**À vérifier au premier ordre Testnet :** la requête signée expire 30 s après la signature, jamais
après la fiche (#1136, découplée de la durée de la proposition ; prouvée avec le SDK réel sans clé, jamais vue sur un
vrai ordre).

**Notés, sans chantier :** l'accès aux pages hors du Wi‑Fi de la maison (en attente, Tailscale refusé) ;
« Duplicate » dans le menu ⋯ ; les manques du Journal
(affichage côte à côte non vérifié, aucune recherche des écarts récurrents) ; finitions : graphique 1H
compressé sur téléphone, deux formulations du Why d'un déclenchement, le libellé « the allocated capital not
read: no size ».

**Nettoyage du dépôt (Vincent, 2026-10-21 ; mandat du 2026-11-08) :** la documentation est rangée
(`docs/README.md`, PR de nettoyage du 2026-11-08) ; les documents retirés se relisent au tag
`docs-before-cleanup-2026-11-08` ; ce que le produit n'utilise plus est rangé dans `docs/history/`, sans gel
(2026-11-09) ; le code abandonné (moteur d'expérience, harnais de Machine, ancienne détection Momentum) quitte `main` pour
le tag `code-before-cleanup-2026-11-09`. Restent sur `main`, liés à des services encore en marche ou à des
protections : la sonde et le canary de Machine (empreinte du négociant, campagne de mutations), le pilote paper
et les spécialistes, Range Reclaim compris (deux services de l'ancien produit, dont l'arrêt est une décision
distincte ; Range Reclaim n'est pas une stratégie en attente). Le renommage de `research` et
`momentum_breakout` reste un chantier distinct.

**Ouverts, sans urgence, chacun une décision de Vincent :** la taille minimale du Short A-B-C ; la définition
du swing failure (checkpoint réservé) ; le sort de Momentum dans le Builder ; une reprise automatique quand une
détection échoue (l'alerte existe, #714).

### La métrique qui manquait

**Jours écoulés entre une décision et le fait réel qui la teste.**

| décision | prise le | testée par le réel le | jours |
|---|---|---|---|
| premier aller-retour réel (MVP 0) | 2026-09-03 | 2026-09-22 (canary mainnet PASS, #567) | 19 |
| MVP 1 paper : l'expérience de décision | 2026-09-22 | 2026-09-24 (UX validée sur le parcours réel) | 2 |
| MVP 2 tranche 1 : construire un spécialiste dans l'admin | 2026-09-24 | 2026-09-25 (capacité prouvée ; v1 non activée — **pas un spécialiste au catalogue**) | 1 |
| MVP 2 tranche 2 : créer et faire évoluer un spécialiste | 2026-09-25 | — (formulaire rejeté comme UX cible le 2026-09-28) | **non testée** |
| MVP 2 tranche 3 : création conversationnelle | 2026-09-28 | 2026-09-28 (jugée inutilisable, abandonnée) | 0 |
| Momentum Breakout Swing : un spécialiste déterministe de bout en bout | 2026-09-29 (mandat ratifié) | — (en production depuis le 2026-09-30 ; aucun plan réel encore émis) | **en attente du marché** |
| parcours Telegram liste + carte à la demande | 2026-09-30 | 2026-10-02 (premier plan réel HBAR ; contrat mobile #711) | 2 |
| exécution Testnet à Confirm | 2026-10-02 | — (campagne ouverte le 2026-10-02 16:54 UTC, rouverte le 2026-10-03 13:54 UTC sur le code #715 ; premier trade en attente d'un plan) | **en attente du marché** |

## 5 · Qui agit

**Vincent** : les décisions nommées au §4. **Claude, builder (Opus)**
tient les stratégies actives en production et déploie le code de `main`,
dans les bornes de `docs/LIVRAISON.md`, sans revenir pour un choix ordinaire. **Fable** a cadré l'éditeur (2026-10-07), l'unité de temps (2026-10-17), l'expérience du swing trader (2026-10-17) Portfolio (2026-11-09, mandat `docs/machine/PORTFOLIO-MANDATE.md`) les métriques (2026-11-11, mandat `docs/machine/METRICS-MANDATE.md`) et Strategies (2026-11-14, mandat `docs/machine/STRATEGIES-IDEAS-MANDATE.md`) et sort de ces boucles : aucune revue Fable systématique sur les corrections ordinaires du chantier. **ChatGPT (SOL6, Astra)** : revue en lecture seule sur
demande de Vincent, à partir des artefacts de `openinterests-reviews`.

**Choix du modèle — bascule Fable (règle Vincent, 2026-09-01).** Claude ne
peut pas changer son propre modèle : `/model` est une commande de Vincent.
Défaut = **Opus** (exécution, code, chaîne de preuve). **Fable** ne se
justifie que sur la conception adverse : figer un protocole, chercher ce qui
invaliderait un résultat, arbitrer une décision structurante. La bascule se
fait entre deux tâches et avant la question de fond ; Fable n'est pas
délégable.

**Revue indépendante — format (convention Vincent, 2026-09-01).** ChatGPT
est strictement READ-ONLY ; une revue = un message consolidé, annotations
avec chemin, ligne et SHA ; le reviewer ne propose jamais de correctif ;
Claude répond à chaque objection (VALID → correction + preuve ; INVALID →
contradiction + preuve ; UNCERTAIN → escalade) ; sévérités BLOCKER /
IMPORTANT / MINOR ; verdict et prochaine action autorisée.

---
*Sources : carte de `docs/` `docs/README.md` · mandats en cours
`docs/machine/STRATEGIES-IDEAS-MANDATE.md`, `docs/machine/METRICS-MANDATE.md`, `docs/machine/PORTFOLIO-MANDATE.md` et `docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md` · plan Mainnet `docs/machine/MAINNET-READINESS-PLAN.md`
· mandat unité de temps `docs/machine/TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md`
· mandat Momentum `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`
· mandat de l'éditeur de stratégies `docs/machine/STRATEGY-EDITOR-MANDATE.md`
· cadrage des niveaux clés `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
· services encore en marche de l'ancien produit `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
histoire de Machine et preuves `docs/README.md` §3.*
