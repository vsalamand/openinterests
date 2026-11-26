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

## 2 · Position actuelle (2026-11-26)

**La bêta fermée est ouverte sur Mainnet depuis le 2026-11-25.** Elle tourne seule sur sa machine, `104.223.114.59`
(Scaleway VPS-START-2-S), sur `4cd45f62` (servi depuis le 2026-11-25 à 21:39 UTC), sous le GO d'ouverture général de
Vincent : aucune liste de comptes, aucune borne par ordre, fenêtre jusqu'au 2027-11-25. La page d'accueil est sur
`openinterests.trade`, l'application Mainnet sur `app.`, sans mot de passe (amendement 3.7, #1519). **Testnet tourne
seul sur `64.31.63.249`.** Mandat : `docs/machine/BETA-MAINNET-MANDATE.md`, révision 3, complément 3.1, amendements 3.2
à 3.7 ; activation : `docs/machine/MAINNET-GO.md` ; contrat de capital R7.

**Les preuves de l'ouverture** :
- la campagne complète de mutations sur `081181d1` : 1 554 mutations, 1 531 tuées, 23 survivantes fermées par des tests
  nommés ou bornées ;
- le lot d'après l'ouverture, intégré en une PR (#1540 : l'historique du graphique de #1533, #1535 à #1539), passé par
  une campagne ciblée : 43 mutations sur 43 tuées ;
- les vrais trades de Vincent sur Mainnet : BTC, AAVE, ZEC — des entrées, des déplacements du stop et de la Target, une
  réduction, une clôture, l'annulation d'une limite ;
- la dépense de machine éphémère de la phase : 11,91 € TTC.

**Les décisions de Vincent du 2026-11-25** :
- l'ouverture directe, sans essai privé : son premier trade sert de vérification ;
- aucune campagne complète pour les changements suivants (« Non pas la campagne complète ça sert à rien ») ;
- une entrée limite du mauvais côté du prix est refusée (#1539) ;
- l'option A de la séparation des serveurs : Mainnet seul sur sa machine, Testnet seul sur la sienne (#1542).

**Servi depuis l'ouverture** : Markets à la première installation, sans plan ni compte (#1532) ; la page d'accueil et
son image de partage (#1530) ; le lot #1540 (trois défauts du journal du premier jour, l'installation de Mainnet, la
fenêtre de redémarrage, les prix proposés à froid, la limite du mauvais côté) ; l'icône de l'onglet (#1534) ; l'exemption
du copy trade décidée par le serveur (#1541) ; Mainnet seul sur sa machine, son alerte propre (#1542) ; tout l'historique
du graphique et la ligne de liquidation de la position (#1533).

**La déviance du 2026-11-25, enregistrée** (Vincent : « Nous avons à plusieurs reprises ancré les bons process pour
rester agiles. Et régulièrement on perd tous ce que nous avions amélioré » ; « je veux que tu enregistres tes déviances
pour ne plus les reproduire »). Après l'intégration #1540, quatre fusions successives le même soir (#1534, #1541, #1542,
#1533), chacune repayant la CI des autres ; des réépinglages partiels montraient les pages changées une à une ; un test
instable relancé en CI. Une règle écrite dérive : chacune devient un mécanisme qui refuse (PR de clôture du chantier) :
- **une fusion par lot** — `scripts/merge_when_green.sh` refuse de fusionner une PR seule tant qu'une autre est prête
  (ouverte, hors brouillon, sans `stop` ni `checkpoint`, et soit sa vérification `tests` verte sur sa tête, soit un
  fichier en commun) et nomme la branche d'intégration à construire (`integration/<lot>`, règle #1482) ; seule une
  urgence passe, par `--alone "<raison>"`, dite dans son rapport ;
- **une question de validation par lot** — `python3 scripts/local_tests.py --references` joue toutes les références
  épinglées et liste chaque page qui diffère, avant toute question ; `--repin` les réécrit toutes d'un coup ;
- **aucune relance de CI pour `test_exit_latency`** — le décompte des tours de lectures se fait sur ce que le relais
  envoie, plus sur le chronométrage du double (la cause du 5 contre 4 du 2026-11-25 : une pause du runner entre deux
  envois d'une même phase) ; le produit est inchangé.

Les chiffres qui les jugeront : à la DORA, ci-dessous.

**Contraintes actives.** Contrat de capital R7 ; aucune campagne complète de mutations pour les changements suivants
(décision du 2026-11-25), les mutations ciblées du défaut restent exigées ; le déploiement autonome vise Testnet seul
(skill `deployer-testnet`) : jamais Mainnet, ni compte, ni secret ; **GitHub Actions** : une suite par tête qui va
fusionner, les PR liées regroupées en une intégration, `python3 scripts/actions_minutes.py` ; aucun achat ni machine de
plus sans la décision de Vincent.

**DORA, semaine au 2026-11-26** (skill `dora`, `scripts/dora_week.py --until 2026-11-26`, sans lecture du VPS ; la
semaine d'avant entre crochets) :
- Change Lead Time : jusqu'au merge sur `main`, médiane 1,7 h, 90e percentile 9,2 h sur 96 PR [58 min · 10,5 h sur
  100] — **aucune des deux cibles n'est tenue** (médiane sous une heure, 90e percentile sous quatre heures) ; jusqu'à la
  mise à jour du dépôt VPS : inconnu (reflog non lu) ; mise en service : inconnue (aucune preuve gardée) ;
- Deployment Frequency : 96 merges sur `main` [100] ; mises à jour du dépôt VPS : inconnues (reflog non lu) ;
- Change Fail Rate : 2 % (2 PR sur 96 se disent correctif, par leur titre) [0 %] ;
- Failed Deployment Recovery Time : inconnu (reflog non lu) [idem] ;
- Deployment Rework Rate : 57 % (55 PR sur 96 ont relancé leurs tests) [54 %] — **en hausse, l'objectif de la semaine
  d'avant (sous 45 %) n'est pas tenu**. Causes probables, non mesurées une à une : les branches mises à jour derrière chaque fusion successive (le
  soir du 2026-11-25), les réépinglages partiels, les relances d'un test instable (`test_exit_latency`).

**Ce que ces chiffres changent** (`docs/LIVRAISON.md`, « DORA » : une dégradation fait corriger le processus, jamais
affaiblir une protection) : les trois mécanismes ci-dessus — une fusion par lot, toutes les références jouées avant une
question de validation, le décompte de `test_exit_latency` rendu déterministe. Relu à la DORA suivante : fusions par
lot = 1, questions de validation par lot = 1, aucune relance de CI pour `test_exit_latency`, et le taux de reprise sous
45 % sans que la médiane du délai dépasse une heure.

## 3 · Pourquoi cette étape

La bêta est ouverte : chacun trade sur Mainnet avec son wallet, Hyperliquid tient les ordres et leurs protections.
L'étape est de la tenir et de livrer vite sans perdre les process que la convergence avait ancrés : la CI dure cinq fois
sa cible, et le soir de l'ouverture les règles écrites ont cédé sous la pression des correctifs. D'où des mécanismes qui
refusent, plutôt que des règles qu'on relit.

## 4 · Ensuite

| # | Sujet | Qui décide | État |
|---|---|---|---|
| 1 | **La durée de la CI** : `tests` 22 à 28 min, `journeys` 17 min, contre une cible sous cinq minutes | Vincent : découper la suite, au coût de GitHub Actions | Décision attendue |
| 2 | **La règle de marge entre le stop et la liquidation** (#1435 : refuser l'ordre au-delà des deux bornes de l'estimation de liquidation) | Vincent | Décision attendue |
| 3 | **Une entrée breakout** : « acheter quand le prix atteint » | à cadrer | Pas commencé |
| 4 | **Les étiquettes empilées du graphique sur téléphone** | correctif ordinaire | Pas commencé |
| 5 | **Mentions légales et MiCA** | Vincent | Ouvert |

**Ouverts sur GitHub** : #1505 (le budget de lectures, l'entrée avant la tâche de fond ; `tests` rouge) ; #1531
(brouillon sous `stop` : une page publique passe une revue produit et une revue marketing avant sa validation).

**Ouverts, sans urgence, hors de la bêta** — chacun une décision de Vincent : la taille minimale du Short A-B-C ; la
définition du swing failure ; le sort de Momentum dans le Builder ; l'arrêt des services de l'ancien produit (sonde,
canary, pilote paper, spécialistes).

## 5 · Qui agit

**Vincent** : les décisions du §4 ; les gestes de son wallet pour les essais signés ; les validations d'écrans, sur une
page publiée, jamais dans GitHub. **Claude, builder (Opus)** construit, fusionne — un lot, une fusion — et déploie sur
Testnet dans les bornes de `docs/LIVRAISON.md`, sans revenir pour un choix ordinaire. **Codex** tient les revues de code et les revues adverses,
lancé par `scripts/codex_review.py`. **Fable**, avec parcimonie (forfait depuis le 2026-11-20) : seulement les sujets
sensibles et complexes, en amont. **ChatGPT** : revue en lecture seule, à la demande de Vincent, depuis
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
`docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md` · contrat de livraison `docs/LIVRAISON.md` · contrat de capital
`docs/CONTRAT-CAPITAL.md` · histoire de Machine et preuves `docs/README.md` §3 · le récit des phases précédentes :
`git log -p docs/PILOTAGE.md`.*
