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

## 2 · Position actuelle (2026-11-21 au soir)

**Testnet est l'application partagée de la bêta depuis le 2026-11-19** (bascule d'un coup, décision de Vincent du
2026-11-18) : chacun se connecte avec son wallet, active le trading (« Enable trading » : une clé d'agent dans son
navigateur), signe ses ordres dans son navigateur ; Hyperliquid tient les ordres et leurs protections. Le négociant
n'agit plus pour le compte de Vincent. Les deux modes de compte sont servis, standard compris (amendement 3.5). Adresse
publique : `https://testnet.openinterests.trade`, derrière un mot de passe (#1442). Mandat :
`docs/machine/BETA-MAINNET-MANDATE.md`, révision 3, complément 3.1 et amendements 3.2 à 3.6, ratifiés — le 3.6
(2026-11-20) allège ce qui doit être observé avant l'ouverture (§1 quinquies).

**En service sur le VPS : `c2c51f18`** (2026-11-21 au soir, Testnet, par `scripts/deploy_testnet.sh`, parcours relu) :
la révision R7 du contrat de capital (ratifiée pour Testnet sur `39b99d8a`) ; #1466 (une entrée interrompue garde le
stop qui protège la position tenue) ; la vague validée par Vincent — #1474 (les chiffres de la page d'un actif, sa
colonne aux prix Mainnet dite « Mainnet prices »), #1476 (une page ouverte depuis une idée), #1477 (« Liq. price »,
plus de « On the book », une stratégie active dès sa création, Delete sans durée), #1478 (Markets sur « All », sans
filtre actif, le champ « Asset ») — intégrée en une PR (#1482) ; #1479 (la barre du bas sur Safari iOS) ; #1483 (une
suite complète par tête qui va fusionner, les tests lourds par périmètre, les tests locaux ciblés, la dépense GitHub
Actions dite à chaque session).

**Fait depuis le 2026-11-15** :
- maquettes UX-B1 validées (2026-11-16) puis vrais écrans UX-B2 validés (« Le reste est OK pour moi après les
  correctifs », 2026-11-18) ;
- le compte comme donnée (fichiers, routes et sessions par adresse), la connexion par wallet, le rendu commun des
  pages ;
- le trading signé, lots L1 à L6 et L8 — L1 « Enable trading » et la clé d'agent, L2 l'entrée et la clôture, L3 la
  limite et l'annulation, L4 les gestes de gestion, L5 les états d'une protection, L6 « Disable trading », le
  renouvellement et Settings, L8 le journal par compte ; scène S-A validée (« ok pour tout », 2026-11-19) ;
- la réorganisation du code, étapes 3 et 4 (`app/`, `orders/`, `account/`) ;
- le 2026-11-20 : un marché que Testnet n'a pas dit « Not traded on Testnet », visiteur compris (#1446, #1447) ; une
  Target à zéro ou en dessous refusée ; Settings dans le menu du compte, validé (#1448) ;
- la charge simulée et le budget de lectures (#1444, #1445) : au plafond réel de Hyperliquid, 30 comptes, fermetures et
  protections en 3,5 s au 95e centile au lieu de 24,4 s, aucune refusée au lieu de 10 ; les entrées au-delà du budget
  refusées et dites « Busy — try again in N s » ; chaque geste sur une position n'agit que sur la position confirmée.
  Mesures et limites : `openinterests-reviews/57-beta-mainnet-cadrage/charge-results/2026-11-20-read-budget/`.

**Mémoire du service d'ordres sur le VPS** (relevé du 2026-11-20) : `openinterests-approval` 85 Mo, limite effective
150 Mo, pics de 54 à 71 Mo sur 30 jours, aucun arrêt par manque de mémoire. Sous la charge de la bêta : non mesuré sur
une machine de la taille du VPS.

**Contraintes actives.** Aucun ordre Mainnet ; aucun risque Mainnet accepté, aucun GO d'ouverture (Vincent, 2026-11-19
et 2026-11-21) ; contrat de capital R7 (`90ce87e6`, ratifié pour Testnet) ; le seuil de cinq secondes des sorties
inchangé, toute exception étant une décision explicite sur le mandat (Vincent, 2026-11-21) ; **GitHub Actions** : budget
de 50 $ atteint, aucune dépense de plus autorisée — une suite par tête qui va fusionner, les PR liées regroupées,
`python3 scripts/actions_minutes.py` ; `deploy/` ratifié par Vincent ; aucun achat ni second VPS sans sa décision ; les essais signés sur Testnet
dans le GO borné du 2026-11-18 (comptes D1 et D2, 20 $ par ordre, 150 ordres, jusqu'au 2026-12-31).

**DORA, semaine au 2026-11-20** (skill `dora`, `scripts/dora_week.py` ; la semaine d'avant entre crochets) :
- Change Lead Time : jusqu'au merge sur `main`, médiane 58 min, 90e percentile 10,8 h sur 100 PR [21 min · 3,2 h sur
  84] — **la cible du 90e percentile (4 h) n'est pas tenue** ; jusqu'à la mise à jour du dépôt VPS, 1,6 h · 11,4 h
  [1,8 h · 13,2 h] ; mise en service : inconnue (aucune preuve gardée) ;
- Deployment Frequency : 100 merges sur `main`, 66 mises à jour du dépôt VPS en sept jours [84 · 37] ;
- Change Fail Rate : 1 % (1 PR sur 100 se dit correctif, par son titre) [4 %] ;
- Failed Deployment Recovery Time : aucun retour arrière ; un échec corrigé en avant n'est pas identifié [idem] ;
- Deployment Rework Rate : 54 % (54 PR sur 100 ont relancé leurs tests) [45 %] — **en hausse**. Causes vues : les PR
  du chemin des ordres passent plusieurs têtes au fil des revues adverses (#1445 : douze passes Codex) ; les branches
  en retard sur `main` refont leur CI à la fusion ; les PR retenues pour une validation d'écran.

**Ce que ces chiffres changent dès cette semaine** (`docs/LIVRAISON.md`, « DORA » : une dégradation fait corriger le
processus, jamais affaiblir une protection) :
- **Une série de revue adverse se pousse une fois** : les corrections de chaque passe Codex sont testées en local et
  poussées ensemble à la fin de la série, pas après chaque passe (le 2026-11-20, #1445 : quatre têtes poussées en
  quelques heures, trois CI annulées).
- **Un écran se valide avant que sa PR s'ouvre** : la page de validation d'abord, la PR ouverte avec les mots de
  Vincent déjà nommés (#1448 : retenue, puis passée derrière #1447, trois CI pour un changement d'affichage).
- **Aucune poussée sans le code de sortie des tests lu** : un filtre de sortie a laissé partir une tête rouge le
  2026-11-20 (règle déjà écrite, appliquée de travers).
- **Le délai se lit en deux populations** : les PR qui attendent une ratification de Vincent (chemin des ordres,
  `deploy/`, écrans validés) et les autres. Le 90e percentile de 10,8 h mêle les deux (#1444 : 605 min, en attente de
  ratification par conception) ; `scripts/dora_week.py` les séparera, pour juger la cible des 4 h sur les changements
  sans capital seulement.
- Relu à la DORA suivante : le taux de reprise doit redescendre sous 45 % sans que le délai médian dépasse une heure.

## 3 · Pourquoi cette étape

Vincent veut ouvrir la bêta sur Mainnet : l'app partagée, chacun signant ses ordres, Hyperliquid les tenant. Objectif
posé le 2026-11-18 : une ouverture vers début décembre (leviers d'accélération acceptés, sauf le report de la
réorganisation du code). Testnet porte déjà le produit complet ; ce qui reste est ce que le mandat exige d'observer
avant d'exposer du capital réel (§11), et les décisions qu'il réserve à Vincent (§12).

## 4 · Ce qui reste pour la bêta Mainnet

**Fait le 2026-11-20, servi sur Testnet** (`44487012`) :
- **La vitesse de la page d'un actif** (#1450) : le gain côté serveur mesuré ; le délai complet pour un compte connecté
  reste à mesurer sur des vues réelles.
- **Le verrou par compte** (lot L2, #1453) : 17 entrées simultanées, 95e de 32,9 s à 8,2 s.
- **Le rapprochement des trades fermés en l'absence de l'utilisateur** (lot L4) : le Journal retire la fiche d'un trade
  que ses remplissages prouvent à plat (#1454, 14 → 0) ; le relais retire, au geste suivant sur le marché, celle que
  Hyperliquid ne détient plus, limites comprises (#1455, 2 → 0, avec l'hypothèse du simulateur qu'un ordre « reduce
  only » sans position est annulé — statut `reduceOnlyCanceled` documenté, comportement précis non observé sur
  Testnet ; tout ordre réellement restant garde la fiche). Le seuil de 5 s des sorties reste non tenu sur les essais
  avec une réponse perdue (environ 15 s), sans assouplissement.

**Fait la nuit du 20 au 21 novembre** :
- **La barrière à cookie** (#1460, ratifiée, servie, `refresh` vert) : la fenêtre du mot de passe ne revient plus.
- **Le signataire sur les vrais noms, dans Chrome** (L10, #1461) : les essais de L1 et la clé gardée à Chrome rouvert,
  passés contre le signataire servi (`reviews/57-beta-mainnet-cadrage/l10-signataire/`).
- **La reprise après incident** (point 4) : sauvegarde du jour restaurée, services puis machine redémarrés (25 s),
  état des comptes identique, porte publique verte (`…/reprise-incident/`).
- **La révision R7 du contrat de capital**, rédigée (#1463), vérifiée contre le code par Codex.

**Fait le 2026-11-21 — la revue d'ensemble** (demandée par Vincent : « une review complète du produit en prenant de
la hauteur ») : https://claude.ai/artifact/VQwbWGYmzbxQd1LUgUrC5T, copie `57-beta-mainnet-cadrage/revue-ensemble-2026-11-21/`.
Parcours en visiteur et avec son compte, chiffres recalculés contre Hyperliquid et Binance (justes, quatre défauts
démontrés), colonnes et défauts comparés aux produits de référence, 39 scènes signées rejouées vertes, une revue
indépendante (3,5/5). Sept décisions pour Vincent ; la vague de corrections en PR (#1466 à #1471, la branche visiteur,
les chiffres de la page d'un actif). **Les règles qui se déclenchent seules** (#1469, accord de Vincent du 2026-11-21) :
chaque déploiement parcourt le produit servi ; chaque PR dit ce qu'elle a vérifié, sinon pas de fusion ; chaque
session démarre avec l'état du produit servi (`docs/LIVRAISON.md`, « Ce qui se déclenche seul »).

**Fait le 2026-11-21, après la revue d'ensemble** : les sept décisions de Vincent construites et validées (pages de
validation, versions 4 et 5), réépinglées sous ses mots ; #1466 et R7 ratifiés pour Testnet ; tout servi
(`c2c51f18`). **Les règles qui se déclenchent seules**, étendues (#1483) : chaque PR en brouillon ou sous `stop` ne paie
aucune suite ; sur ce Mac, seulement les tests ciblés (un hook refuse une suite entière) ; la dépense Actions dite à
chaque session et à chaque merge.

**Fait le 2026-11-22** : la charge à 30 comptes sur la machine éphémère (`025d6e10` ; rapport
`57-beta-mainnet-cadrage/charge-results/2026-11-22-devbox-025d6e10/`) ; l'étape 5 de la réorganisation (#1488,
ratifiée : `research/` vidé, l'organisation cible du §10.3 en place), avec la mémoire du banc corrigée (le cache de
l'empreinte du code : 145 → 10,5 Mo) et l'outil de mutations vérifié avant d'être payé ; l'essai de l'outil sur
`495608e0` (8/8 tuées, 0 erreur ; la campagne complète projetée à 13,9 h à six travailleurs).

**La convergence vers la bêta fermée** (Vincent, 2026-11-22 : « une phase de convergence […] sans nouveau chantier
produit ou d'outillage. Fige le périmètre ») — la liste finie des blocages, le reste fermé ou reporté :

| # | Blocage | État |
|---|---|---|
| 1 | **Le seuil de cinq secondes des sorties** (critère inchangé) | Démontré non tenu sur `025d6e10` (charge à 30 comptes, R2b : 8,1 s ; une réponse retenue + l'attente de 10 s du relais = 12,7 s). Corrigé par la piste P2 dans la PR de convergence (`orders/relay.py` : 3 s d'attente pour une sortie ; une fermeture, une réduction, un « Set stop » ou une annulation décidés aussitôt sur ce que Hyperliquid tient) ; un stop ou une Target déplacés dont la réponse se perd attendent encore leur échéance (rien ne prouve que c'est notre modification qui a eu lieu — revue Codex). À prouver par la charge finale |
| 2 | **L'environnement Mainnet** (#1443 : utilisateur dédié, `ProtectSystem=strict` — la condition « hors root » de A3) | Dans la PR de convergence, un constat de sécurité corrigé (un lien à la place d'un dossier de données) |
| 3 | **L'arrêt de Testnet à l'ouverture** | Script fusionné (#1486), appliqué le jour de l'ouverture |
| 4 | **La campagne d'essais signés réduite** (Vincent presse les boutons, ~45 min) | Sur le candidat ; elle lit aussi les temps de réponse réels de Hyperliquid qui confirment les 3 s de P2 |
| 6 | **L'activation du trading Mainnet sur le GO de Vincent** (objection de Vincent sur #1489 : `relay.network` refusait `mainnet` ; une activation ultérieure aurait changé le candidat qualifié) | `orders/mainnet_go.py` : un seul mécanisme, deux portées — l'essai privé (comptes et plafond du GO) puis l'ouverture ; la version installée prouvée fichier par fichier, l'autorisation hors de portée du service (`docs/machine/MAINNET-GO.md`). Rien n'est posé : ni GO, ni `trading.env` |
| 5 | **La qualification finale** sur le candidat : charge à 30 comptes (R2b), campagne complète de mutations (outil éprouvé, ~14 h, ≤ 3,92 € TTC), revue adverse, dossier des risques relu | Après 1 à 4, sur la fenêtre de dépense de Vincent |

**Hypothèses tranchées par la qualification, sans essai de plus** : la mémoire du service (226 Mo mesurés sur le banc,
~166 Mo du banc lui-même, corrigé par #1488) ; les quatre « Not placed » de la charge (le journal du service désormais
gardé) ; #1480 (ouvert jusqu'à explication) ; une instabilité de parcours de la CI (3/3 localement).
**Fermés comme invalides** : les fils sans contexte de compte (`orders/relay.py`, `orders/journal.py` — lectures
publiques au budget de la machine, passe horaire qui nomme chaque compte) ; deux fermetures « Busy » en fin de charge
(aucune position, annulations faites) ; la première charge du 2026-11-22 (mesure vide, remplacée par R2b) ; l'arrêt au
premier échec de l'outil de mutations (il ferait passer pour pannes des mutations tuées : non retenu, l'outil éprouvé
gardé).

**Le candidat à l'ouverture** : le commit de `main` qui porte la PR de convergence ; la charge, la campagne de mutations
et la revue adverse le nomment, et le dossier des risques est relu sur lui.

**Planning** (2026-11-22, mis à jour avec l'activation) : convergence fusionnée et servie (`5b276c21`) ; l'activation
ratifiée le 23 ; campagne signée le 24 ; qualification le 25–26 ; bilan final le 26–27. Un défaut trouvé par la qualification se corrige et se rejoue (un jour
par boucle) ; aucune garantie réduite pour tenir la date.

**Décisions de Vincent** (mandat §12) : la ratification de la PR de convergence ; la fenêtre de dépense de la
qualification (≤ 14 h facturées, 3,92 € TTC) ; la surveillance externe ; son propre trade Mainnet par la page publique,
après la qualification (§11.9) ; l'acceptation des risques ligne par ligne, sur le dossier relu sur le candidat — sans
effet sur le seuil de cinq secondes ; le GO d'ouverture, nommant le commit et le nom.

**Ouverts, sans urgence, hors de la bêta** — chacun une décision de Vincent : la taille minimale du Short A-B-C ; la
définition du swing failure ; le sort de Momentum dans le Builder ; l'arrêt des services de l'ancien produit (sonde,
canary, pilote paper, spécialistes).

## 5 · Qui agit

**Vincent** : les décisions du §4 ; les gestes de son wallet pour les essais signés ; les validations d'écrans, sur une
page publiée, jamais dans GitHub. **Claude, builder (Opus)** construit, fusionne et déploie sur Testnet dans les bornes
de `docs/LIVRAISON.md`, sans revenir pour un choix ordinaire. **Codex** tient les revues de code et les revues adverses,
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
