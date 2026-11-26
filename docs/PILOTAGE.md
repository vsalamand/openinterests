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

## 2 · Position actuelle (2026-11-26, fin d'après-midi)

**La bêta fermée est ouverte sur Mainnet** depuis le 2026-11-25, sous le GO d'ouverture général de Vincent (aucune liste
de comptes, aucune borne par ordre, fenêtre jusqu'au 2027-11-25). Elle tourne seule sur sa machine, **Dedibox VPS
`vps-mainnet` (VPS-START-2-S), `104.223.114.59`**, sur **`041e683f`** (fusion de #1545), trading rouvert le 2026-11-26 à
15:54 UTC. La page d'accueil est sur `openinterests.trade`, l'application sur `app.`. **Testnet tourne seul sur
`vps-fr`, `64.31.63.249`** (Dedibox VPS-START-2-XS). Mandat : `docs/machine/BETA-MAINNET-MANDATE.md` ; activation :
`docs/machine/MAINNET-GO.md` ; contrat de capital R7.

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

**Le process remis à plat** (#1545, ratifiée par Vincent) : `docs/LIVRAISON.md` en une page ; les skills de phase
`cadrage`, `livraison`, `qualite` ; un rappel de phase à chaque message (essai : 5 sur 5 au chargement en session
neuve, non mesuré en cours de session) ; `superpowers` coupé pour ce projet ; une PR ratifiée encore ouverte dite à
chaque démarrage. **Ratifier** : un « ok » de Vincent sur la tête présentée suffit — l'agent l'inscrit sur la PR.

**Contraintes actives.** Contrat de capital R7 ; mutations ciblées du défaut exigées, campagne complète seulement sur
demande de Vincent ; déploiement autonome Testnet seul, Mainnet sur un GO qui nomme le commit ; **GitHub Actions** :
18 333 min facturées ce mois (~24 800 projetées, ~131 $), une suite par tête qui va fusionner ; aucun achat sans
Vincent.

**DORA, semaine au 2026-11-26** (`scripts/dora_week.py --until 2026-11-26` ; la semaine d'avant entre crochets) :
- Change Lead Time : jusqu'au merge, médiane 1,7 h, 90e percentile 9,2 h sur 98 PR [58 min · 10,5 h] — **cibles non
  tenues** (1 h, 4 h) ; jusqu'au dépôt du VPS Testnet : médiane 2,7 h, 90e percentile 10,6 h ; mise en service : inconnue ;
- Deployment Frequency : 98 merges sur `main` [100], 49 mises à jour du dépôt Testnet [71] ;
- Change Fail Rate : 2 % (2 PR sur 98) [0 %] ;
- Failed Deployment Recovery Time : aucun retour arrière ; l'incident Mainnet n'est pas un déploiement défaillant ;
- Deployment Rework Rate : 57 % (56 sur 98) [54 %] — objectif (sous 45 %) **non tenu**.

**Ce que ces chiffres changent.** La CI elle-même ralentit (la suite rapide : 12 min la nuit, 31 à 35+ min l'après-midi,
coupée deux fois par son plafond de 35 min sur #1545) : elle pèse sur le délai et sur les reprises plus que nos
relances. Décision à prendre (§4, n° 1). Chiffre qui jugera : la durée de `tests` et le taux de reprise à la DORA
suivante.

## 3 · Pourquoi cette étape

La bêta est ouverte et la machine Mainnet vient d'être reconstruite. L'étape est de la tenir — accès qui ne se perd
plus, état sauvegardé et relisible, alerte qui prévient — et de livrer vite avec un process court, déclenché au moment
où chaque phase commence.

## 4 · Ensuite

| # | Sujet | Qui décide | État |
|---|---|---|---|
| 1 | **La durée de la CI** (`tests` 12 à 35+ min selon l'heure, plafond 35 min) : découper la suite ou relever le plafond | Vincent (coût GitHub Actions) | Décision attendue |
| 2 | **Alerte si les clés SSH acceptées par Mainnet changent** (touche `deploy/`) | ratification | À faire |
| 3 | **Seconde clé de secours sur Testnet** (même risque d'accès ; porte la seule copie de l'état Mainnet d'avant le 26) | autonome | À faire |
| 4 | **Retirer de Mainnet l'ancienne clé partagée avec Testnet** (reposée par Dedibox) | autonome | À faire |
| 5 | **Mise en production Mainnet reproductible** (`deploy_mainnet.sh <sha>`, lot B du plan `openinterests-reviews/71`) | ratification | À faire |
| 6 | **Le parcours Watchlist instable** (`test_common_pages_browser.py:442`) rendu déterministe | correctif ordinaire | À faire |
| 7 | **La règle de marge entre le stop et la liquidation** (#1435) | Vincent | Décision attendue |
| 8 | **Correctifs du produit en un lot** (lot C) et **preuves en usage réel** (lot D) | autonome, une validation d'écrans | À faire |
| 9 | **Mentions légales et MiCA** | Vincent | Ouvert |

**Ouverts sur GitHub** : #1505 (budget de lectures, `tests` rouge) ; #1544 (non ratifiée, gardée comme trace).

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
