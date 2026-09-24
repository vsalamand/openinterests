# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas.*

**Ce fichier se réécrit, il ne s'empile pas** (mandat Vincent
2026-09-18). Il avait atteint 579 lignes, dont 320 pour la seule section
« position actuelle » tenue en ajout perpétuel : un état qu'on ne peut plus
lire d'un trait ne pilote plus rien. Le récit détaillé des phases jusqu'au
2026-09-18 reste intégralement lisible par `git log -p docs/PILOTAGE.md` ;
les dossiers de preuve, eux, n'ont jamais vécu ici — ils sont en §Sources.

## 1 · Cap (stable)

Machine de trading directionnel Hyperliquid maximisant la probabilité
raisonnable de R net réel et durable ET la vitesse d'amélioration de ce R —
sous contraintes de drawdown, capital, capacité, temps, complexité,
overfitting. La machine s'améliore par **champion/challenger** : production
protégée, recherche séparée, validation sur données admissibles, promotion
pré-enregistrée. Jamais de réoptimisation automatique du champion sur ses
propres données ; jamais de recherche « jusqu'au premier résultat positif ».

## 2 · Position actuelle (2026-09-22)

**Phase : MVP 1 paper — l'expérience de décision, sans capital.** Canary
mainnet PASS le 2026-09-22 (#567). GO de Vincent le même jour sur le plan
technique révision 2 : trois livraisons (#568 modèle, stratégie, lectures,
simulateur ; #569 pilote, Telegram, rejeu ; livraison 3 dashboard et VPS),
contrat `docs/machine/MVP1-PAPER-CONTRACT.md`, `DRIVER.json` pré-enregistré,
deux cellules « en paper » de `MACHINE-V2.md` §2quater.3. Le pilote tourne
chaque minute sur le VPS, propose les signaux `driver-ema-v1` dans Telegram
(aucune PR par signal), simule par un seul moteur depuis le signal et depuis
l'approbation ; le dashboard se lit sur `http://localhost:8787` par tunnel
SSH (`deploy/dashboard-tunnel.sh`). Aucune clé, aucun ordre. **2026-09-23** : la séance a échoué sur l'UX (dashboard trop dense, pas
mobile, pas de take profit, journal insuffisant). Refonte UX validée le même
jour (prototype mobile-first), puis ratification par Vincent de la **règle de
sortie v2** : cible de take profit à 2 R, sortie au premier événement
constaté (cible, stop, croisement opposé), stop prioritaire dans la même
bougie, ratio et gain potentiel planifiés avant coûts. Implémentée comme
`driver-ema-v2`, journal en **segments versionnés** — les trades de la v1
restent sans cible et ne sont jamais recalculés.

**2026-09-24** : le parcours Telegram et le dashboard sont refondus par
soustraction (Positions · Journal · Performance, texte courant, format
monétaire `−$10.00`, R net en tête du Journal et de l'analyse), la latence
des appuis est tombée de 9,4 s à 0,3 s (route IPv6 annoncée mais non routée
sur le VPS, corrigée dans `deploy/install-paper.sh`). **Décision de Vincent
le même jour : le contrat de risque du MVP 1 ne bouge pas** — budget fixe
1 R = 10 $, R et historique inchangés. Le **portefeuille paper capitalisé**
(taille dérivée d'un capital et d'une fraction risquée, 1 R = perte
planifiée du trade, rendement en % à part) devient une **livraison
économique distincte placée au début du MVP 2**, après la validation UX ;
ses conditions sont écrites dans `docs/machine/MVP1-PAPER-CONTRACT.md` §7.
**Prochaine décision** : le checkpoint de clôture du MVP 1, sur la séance
guidée des huit parcours conduite par Vincent.

### Contexte antérieur (2026-09-18)

**Phase : premier aller-retour réel (MVP 0), et rien d'autre.** La
Stratégie Positionnement (M1-C1) **est close comme voie de promotion**
(décision Vincent 2026-09-18) : son shadow est arrêté, son forward n'est
pas lu, et tout réexamen serait un nouveau candidat avec un nouveau T0.

**Incident matériel journalisé le 2026-09-18.** Le forward de la Stratégie
Positionnement était **incomplet depuis le 14 septembre** : les runners du
produit v4 faisaient `git reset --hard` avant leur drapeau de décommission
et ramenaient chaque jour l'archive 1d suivie à sa version du 31 août ;
l'univers hebdomadaire, qui exige une bougie de moins de huit jours,
devenait vide sur quatre cycles sur six les jours ouvrés (entrées bloquées,
sorties traitées). Les observations produites sont conservées (journal
`shadow_m1c1.jsonl` sur le VPS, copie du 17/09 dans le tag
`copie-froide-2026-09-17`) ; aucune entrée manquée n'est reconstruite,
aucune performance n'est lue, aucune conclusion économique n'est tirée. Le
registre de la machine porte la ligne (`docs/machine/REGISTRY.jsonl`,
event `block`). Sur le VPS, collecte legacy, archivage HL et shadow sont
retirés de la crontab par cette décision, leur code et leurs données
conservés — l'état effectif de la machine avant et après est relevé dans
la clôture de « Retirer la chaîne legacy du VPS » (#529) ; la mise à jour
du code passe par `deploy/update.sh`.

**Les trois autorisations manquantes sont données (Vincent, 2026-09-18).**

| autorisation | portée |
|---|---|
| plan d'exécution externe | testnet Hyperliquid, clé d'exécution dédiée, **aucun capital réel** |
| premier contact Telegram réel | jeton, bot dédié, service en long polling sur le VPS |
| financement du canary | dépôt `≤ 50 $`, plafond `B_acc` inchangé |

Elles lèvent le blocage d'**autorisation**, et rien d'autre. Le GO de
financement est **acquis mais pas encore exerçable** : la spec gelée
(§2quater.5) subordonne l'entrée du canary à quatre conditions dont aucune
n'est remplie, listées au §4. L'autorisation ne les remplace pas —
l'invariant 10/19 interdit qu'un protocole gelé s'allège pour laisser
passer une étape.

**Acquis.** Archive substrat (2,27 M bougies HL, funding 233/233, OI
Binance 15 pleins) · moteur golden-pinné · candidat sorti de l'exploration
en 3 essais/20 · noyau d'exécution,
mise à plat, coupe-circuit, porte pré-live, reprise et rejeu mergés
(L1, L2, L3-1, unité C) · registre d'intentions, fiche, récepteur Telegram,
port et câblage livrés (L4a-1 à L4a-3) · sept livraisons du runner canary
(L4b) mergées · **transport Telegram réel, service en long polling,
commande opérateur et couture émetteur → canary mergés** (#551,
2026-09-21 : le récepteur sait enfin parler au vrai service ; le canary
peut proposer par l'émetteur Telegram construit sur son propre écrivain).

**Ce qui n'est PAS établi, et qui est le fait central de cette phase.**
**Aucun ordre mainnet n'a été passé.** La sonde testnet a rendu **RUN**
le 2026-09-21 sur `a944c1f`, neuf faits établis (§4 A) ; ce SHA est
validé testnet, il n'est pas le release candidate pré-capital. **Le premier
contact Telegram réel a eu lieu le 2026-09-21** (GO Vincent, exécution
autonome) : service `openinterests-approval` installé et actif sur le VPS
(`deploy/openinterests-approval.service`, #552, secrets du bot dédié copiés
en place dans `/etc/openinterests/approval.env`), fiche de répétition
`telegram-rehearsal-20260921-1` affichée (message 76, fenêtre 15:40Z →
21:40Z, réseau et compte « none — rehearsal », taille zéro), redémarrage
avec fiche vivante → « 1 réarmées, 0 échecs », clics Approve puis Confirm
de Vincent à 15:44Z → lignes `approuvée` (`37a214c5…`) et `publiée`
(`6797f9db…`) durables, relues par le lecteur du runner (`consumable.juger`
: consommable), redémarrage avec décision publiée → « 1 écrans finaux,
0 échecs ». Un défaut ordinaire trouvé et fermé le jour même : l'édition
sans effet est un succès (#553). Aucun ordre, aucune signature, aucun
capital : le service n'importe ni SDK ni câblage. Tout
ce qui précède, côté Hyperliquid, reste prouvé contre des doublures strictes : cela établit
l'orchestration, jamais ce qu'Hyperliquid ou Telegram répondraient. Le
projet a déjà payé cette classe deux fois — deux campagnes perdues parce
qu'une doublure permissive masquait le contrat du vrai SDK.

**Clos, jamais rouverts** : Exp1 (K1), Exp2 (E2-K1). Holdout-2 scellée, non
brûlée.

**Contraintes actives.** Throttle §5 dépassé — 4/2, **aucun nouveau gel de
candidat** avant la sortie de fenêtre (≈ 2026-09-30). Plafond normatif `B_acc ≤ 50 $`, jamais une garantie de perte
totale. Douze fichiers par livraison (`MACHINE-V2.md` §2quater.6).

**Aucune preuve de stratégie n'est en cours d'acquisition.** Le seul
candidat sorti de l'exploration est clos sans lecture ; une future
stratégie sera un nouveau chantier, sous les règles, données et
pré-enregistrements alors applicables — jamais une reprise de cette preuve.

## 3 · Pourquoi cette étape

Le premier aller-retour réel est le seul travail qui réduise une
incertitude aujourd'hui : il dit ce que l'exchange répond réellement, ce
qu'aucune doublure ne peut établir. Aucune génération de preuve de
stratégie ne tourne plus en parallèle ; la posture pendant cette étape
reste l'ingénierie **minimale**, objet du moratoire de `docs/LIVRAISON.md`.

## 4 · Prochaine décision, et le livrable qui la permet

**Cible : premier aller-retour réel sur testnet au plus tard le
2026-09-25** (mandat Vincent 2026-09-18). Une date, pas un périmètre : tout
ce qui n'est pas indispensable à un ordre limite IOC de 50 $ maximum est
coupé ou différé.

**Deux chemins externes, et ils ne se confondent pas.**

**A · La campagne de sonde** (`docs/machine/PLAN-EXECUTION-EXTERNE.md`) est
autorisée depuis aujourd'hui. Elle établit ce qu'Hyperliquid répond
réellement, fait par fait. Son verrou d'alors — le code de sonde et ses
contrats portaient les étiquettes retirées par la révision R7 — est
**levé le 2026-09-18** par trois livraisons : « Réaligner les contrats de
la sonde sur la révision R7 » (#532, addendum 1.7 du contrat de preuve),
« Classer chaque fait de §2ter.5 » (#533) et « Les lectures que chaque
fait exige » (#534). Le runner classe les neuf faits de §2ter.5 dans une table fermée
à trois classes — établi, négatif, non mesuré — et l'autorisation nomme
le commit. **La revue indépendante du 2026-09-19 sur `a981e70` a rendu
BLOCK** sur trois constats, tous adjugés VALID (addendum 1.8 §0) et
corrigés par deux livraisons : « Le lecteur admet la sortie de L2, et C3
part de l'envoi » (#537 — la latence C3 part de l'envoi ; la sortie
reduce-only que L2 minte est une identité engagée du lecteur de reprise,
jamais un transcript incohérent) et « Le redémarrage avec position
ouverte, provoqué » (verbe `restart` du runner dans un run dédié, repris
par `recover`, prouvé par §6.4 — la mesure que §2quater.2.3 *(b)* exige et
que l'addendum 1.7 laissait hors campagne).

**Première campagne, 2026-09-21 — BLOCK** (checkpoint de Vincent, commit
`c4aaa99`, run `testnet-l3-20260921`, VPS d'exécution ; tentative
publiée sous `data/probe/testnet/testnet-l3-20260921/tentative-1/`).
`repos-annule` est allé au bout (C1-repos établi), puis cinq fills ETH du
2026-09-12, d'`oid` inconnu, ont rendu ETH indéterminé à la première
réconciliation. Contradiction entre la spécification gelée (§2ter.3.3,
sans fenêtre) et le contrat de preuve (§5.6, avec fenêtre), levée par la
**révision R9 « Un fill ancien ne bloque pas le coin »** (décision de
Vincent, 2026-09-21, inscription `machine-v2-r9-freeze`) et ses
livraisons : « Le noyau date les fills », « Le lecteur final et le canary
suivent la même fenêtre », addendum 1.9 du contrat de preuve et
précondition du plan externe. Le rejeu hors ligne de la tentative passe la
réconciliation et publie les cinq fills historiques.

**Seconde campagne, 2026-09-21 — RUN, lu et accepté par Vincent**
(checkpoint 11:23Z, commit `a944c1f` — noyau et consommateurs R9 —,
candidat `sonde-L3-r9`, run `testnet-l3-r9-20260921`, même compte ;
artefacts sous `data/probe/testnet/testnet-l3-r9-20260921/tentative-1/`). Les
neuf faits de §2ter.5 sont établis ; les cinq fills du 2026-09-12 sont
publiés historiques (quatre `oid`) ; C3 dans `[0 ; 1,0 s]` ; porte de
retrait appelée une fois, `to_qualify` (« Must deposit before performing
actions ») — la première chaîne réelle à qualifier ; clôture publique
11:27:32Z : aucun ordre ouvert, aucune position ; coupe-circuit réarmé.

**Porte pré-live — PASS sur testnet, 2026-09-21** (mandat autonome de
Vincent ; rapport `docs/machine/PORTE-PRE-LIVE.md`). Redémarrage provoqué
avec position ouverte réelle (0,0037 ETH, mort code 75) repris par `recover`
: `FLAT_PROVEN`, `restart: true`, sur un journal qui prolonge celui de la
campagne RUN (ses fills restent attribués, addendum 1.10). Politique de
retrait qualifiée (#548) ; nouvelle campagne sur `21494af` : neuf faits
établis, retrait `refused_permission`, `withdrawable` inchangé. Compte final
plat, coupe-circuit armé, aucune fuite de secret.

**Premier canary testnet approuvé par Telegram — PASS, 2026-09-21** (GO
Vincent ; rapport `docs/machine/CANARY-TESTNET-2026-09-21.md`, artefacts
`data/canary/testnet/2026-09-21/`). Run nominal `tg1` sur `d4fee06` : fiche
`canary-tg1-1` dans le bot dédié, Approve puis Confirm de Vincent, ordre BTC
LONG 0,00012 exécuté, stop reduce-only à −2 % accepté, sortie reduce-only,
mise à plat, deux lectures plates, comptes rapprochés (−0,009464 USDC
testnet) — C1–C14 établis. Scènes déterministes : GO à empreinte divergente
refusé (`hd1`), refus / clic tardif / expiration (`sc1`, NON OUVERT). État
final relu : aucune position, aucun ordre ouvert. Plans pré-enregistrés
(`canary-testnet-2026-09-21`) ; raccord Telegram de la commande (#555) et
journal du canary prolongeant celui du compte (#556).

**Gate de capital — revue indépendante rendue le 2026-09-22 : GO CAPITAL
sous les bornes du contrat** (`docs/machine/GATE-CAPITAL-2026-09-22.md`).
Release candidate `04a6895` ; campagne exhaustive 946 mutations, 939 tuées,
7 survivantes adjugées (5 tuées par rejeu dans l'arbre reconstruit — leurs
suites manquaient à `CARRIED`, portées depuis — et 2 équivalentes
démontrées) : suffisante par preuves combinées ; porte de retrait
qualifiée sur l'agent mainnet du compte de capital par une tentative
réelle refusée (#560). Limites nommées : compte maître non « neuf » au sens
strict (retenu par Vincent le 2026-09-21), `B0` entièrement perdable,
canary jamais joué sur mainnet.

**Premier canary mainnet — PASS, 2026-09-22** (GO capital de Vincent ;
rapport `docs/machine/CANARY-MAINNET-2026-09-22.md`, artefacts
`data/canary/mainnet/2026-09-22/`). Après un premier essai NON OUVERT (5,6
USDC pour `B_canary` 21), compte approvisionné à 35,4 USDC, mode standard,
BTC réglé cross 1x ; plan `mn2` (`7598d881…`) pré-enregistré (#566), run sur
`0075b3a` (code du release candidate `04a6895`). Porte de retrait refusée,
fiche `canary-mn2-1` approuvée par Vincent dans Telegram, BTC LONG 0,00012
à 85 587, stop reduce-only à 83 876 accepté, sortie à 85 558, mise à plat,
deux lectures plates — C1–C14 établis ; variation −0,012721 USDC. VPS rendu
à l'identique.

**Décision suivante — Vincent, et lui seul** : ouvrir le chantier du
pilote de stratégie au runtime. Défaut bloquant avant toute exploitation
récurrente : aucun pilote n'existe (`DRIVER.json`, producteur
d'intentions) ; le canary est une acceptation à un run et imposerait un
plan, un GO et une PR par trade. Dettes non bloquantes : le code ne règle
pas le levier du compte ; le VPS ne clone pas le dépôt privé ; les secrets
GitHub `HL_AGENT_KEY` / `HL_ACCOUNT_ADDRESS` ne nomment pas leur réseau.

**B · Le premier aller-retour réel du canary** (MVP 0) est un autre objet :
il n'est jamais une preuve. Son **GO de financement est donné** ; son
entrée reste subordonnée à quatre conditions de `MACHINE-V2.md`
§2quater.5, **toutes remplies sur testnet le 2026-09-21** ; le capital réel
attend le gate de capital :

| condition | état au 2026-09-18 |
|---|---|
| mandat de code §2quater.6 terminé | oui — la répétition générale a tourné sur testnet le 2026-09-21 (hash divergent, refus, clic tardif, expiration, approbation par Telegram) : `docs/machine/CANARY-TESTNET-2026-09-21.md` |
| sonde testnet passée | oui — RUN le 2026-09-21 sur `a944c1f`, neuf faits établis ; SHA validé testnet, pas encore release candidate |
| porte pré-live verte | oui sur testnet (2026-09-21, `docs/machine/PORTE-PRE-LIVE.md`) ; à requalifier sur l'agent du compte de capital |
| `CANARY-PLAN.json` hashé et pré-enregistré | oui pour testnet — `docs/machine/canary/2026-09-21/`, registre `canary-testnet-2026-09-21` ; plan mainnet `mn2` pré-enregistré (`canary-mainnet-2026-09-22`) et joué : PASS le 2026-09-22 |

**L'ordre qui en découle, et il n'est pas négociable.** La porte pré-live
ne peut verdir qu'une fois la politique de retrait qualifiée ; cette
politique ne peut être qualifiée que par la chaîne que rend le **premier
résultat d'essai**, puis gelée par une révision relue. **La campagne de
sonde testnet vient donc avant le dépôt**, et le GO de financement attend
derrière elle.

L'approbation de l'entrée reste un acte séparé du financement (arbitrage A2
du 2026-09-10) : elle se donne par Telegram, au moment du run.

**Les verrous communs aux deux :**

1. **Revue adverse** — faite sur `c4aaa99` le 2026-09-21 (elle a nommé
   la contradiction levée par R9) ; depuis la réforme du même jour, la
   revue indépendante se place aux gates de capital (`docs/LIVRAISON.md`),
   plus avant chaque appel testnet.
2. **Qualification de la clé** (§3.2 du plan) : trois verdicts qui ne se
   mélangent pas. Le verdict du dépôt aujourd'hui est
   `LOCAL_IDENTITY_NOT_RUN` — les épingles ne sont pas résolues, donc la
   dérivation n'a pas tourné. `BLOCK` si l'adresse dérivée est celle du
   wallet principal ou si l'origine de la clé est incertaine : **la clé
   d'exécution n'est jamais la clé maître.**
3. **Le lieu d'exécution est le VPS Scaleway d'exécution** (décision
   Vincent 2026-09-21, plan externe §3.5) : Python 3.12, un répertoire
   jetable au SHA autorisé, des secrets temporaires dans `/run`, aucun
   service ni cron touché. Jamais ce Mac (Python 3.9) ; jamais la machine
   de développement, réservée aux tests et aux mutations et qui ne joint
   aucun exchange (`docs/DEVBOX.md`).

**Ce que Vincent fournit, et que personne d'autre ne peut fournir** :
`HL_AGENT_KEY` et `HL_ACCOUNT_ADDRESS` d'un agent d'essai **dédié** ; le
jeton et l'identifiant de discussion du bot Telegram dédié ; le désarmement
du coupe-circuit, qui est un acte d'opérateur et jamais du programme ; et
l'invocation manuelle du Skill `checkpoint`, qui ne se charge jamais seul.

**Décisions suivantes, dans l'ordre** : GO driver live (MVP 1) · ouverture
d'un nouveau chantier stratégie, sous nouveau départ.

### La métrique qui manquait

**Jours écoulés entre une décision et le fait réel qui la teste.** Elle
s'écrit ici, à chaque décision, et nulle part ailleurs. Elle est la seule
qui aurait signalé ce qui s'est passé entre le 3 et le 18 septembre : cent
livraisons fusionnées, 45 % portant sur la machine de livraison elle-même,
et zéro ordre réel pour une étape définie comme « un aller-retour réel
minimal, sans stratégie ».

| décision | prise le | testée par le réel le | jours |
|---|---|---|---|
| premier aller-retour réel (MVP 0) | 2026-09-03 | — | **15, en cours** |
| plan d'exécution externe autorisé | 2026-09-18 | 2026-09-21 (BLOCK sur `c4aaa99`, puis RUN sur `a944c1f`, neuf faits établis) | 3 |
| premier contact Telegram réel autorisé | 2026-09-18 | 2026-09-21 (fiche réelle, clic de Vincent, décision durable relue, reprise après redémarrage — #551, #552, #553) | 3 |
| gate de capital : revue indépendante GO CAPITAL | 2026-09-22 | — (attend la décision de capital de Vincent) | 0, en cours |
| financement du canary autorisé (`≤ 50 $`) | 2026-09-18 | — | 0, en cours |
| réalignement de la sonde sur R7 (trois livraisons) | 2026-09-18 | — | 0, livré le jour même ; le fait réel attend la revue et le GO |

## 5 · Qui agit

**Claude** construit, exécute, surveille — sans solliciter Vincent, dans
les bornes de `docs/LIVRAISON.md`. **ChatGPT** : prochain checkpoint =
incident matériel du premier aller-retour, rien d'autre (sa propre
directive) ; l'incident du forward du 2026-09-18 est adjugé par Vincent,
sans lecture.
**Vincent** : les autorisations, les GO de capital, les secrets, et le
désarmement.

**L'outillage que Claude emploie seul**, sans solliciter Vincent : merge
autonome et clôture aux conditions fermées de `docs/LIVRAISON.md`
(`scripts/cloture_livraison.py`) · machine de développement éphémère pour
tout ce qui est lourd (`docs/DEVBOX.md`) · campagnes de mutations
(`scripts/mutate_execution.py`). Le Skill `checkpoint`, lui, ne se charge
jamais seul : une mesure externe que le programme s'accorderait lui-même
n'est plus autorisée par personne.

**Choix du modèle — bascule Fable (règle Vincent, 2026-09-01).** Claude ne
peut pas changer son propre modèle : `/model` est une commande de Vincent.
Défaut = **Opus 5** (exécution, code, chaîne de preuve). **Fable 5** ne se
justifie que sur la **conception adverse** : figer un protocole
d'expérience, chercher ce qui invaliderait un résultat, arbitrer une
décision structurante. Claude **signale** ces moments en une ligne avant de
répondre ; Vincent bascule ou passe. La bascule se fait **entre deux
tâches** (elle vide le cache de contexte) et **avant** la question de fond —
jamais après une réponse décevante, Fable ne rejoue pas la conversation.
Fable **n'est pas délégable** : un sous-agent frais n'hérite pas du
contexte, et un `fork` qui en hérite tourne sur le modèle du parent.

**Revue indépendante — format (convention Vincent, 2026-09-01).** ChatGPT
est strictement **READ-ONLY** : aucun fichier, patch, commit, branche,
registre, PR ni artefact modifié. Une revue = **un message consolidé**
transmis par Vincent, que les annotations localisées complètent sans jamais
le remplacer ; toute annotation porte chemin relatif, ligne ou plage
minimale, **et le SHA du commit revu** — sans lui elle périme au premier
commit. **L'orientation suit l'artefact, jamais le modèle actif** : spec ou
protocole → objection, risque, arbitrage adverse ; code → comportement
observé et critère d'acceptation testable. Le reviewer **ne propose jamais
de correctif** : un reviewer qui écrit le patch devient auteur, et la revue
cesse d'être indépendante. Claude répond à **chaque** objection — VALID →
correction + preuve ; INVALID → contradiction argumentée + preuve ;
UNCERTAIN → escalade à Vincent : satisfaire une objection fausse pour la
clore dégrade le code. Chaque revue porte une ligne « Dans le périmètre /
Hors périmètre », des sévérités **BLOCKER** (bloque le merge ou le stage
suivant) / **IMPORTANT** (avant usage décisionnel) / **MINOR** (ne bloque
pas le chemin décisionnel), des « à vérifier » formulés en **conditions
testables**, et se termine par un **verdict** et la **prochaine action
autorisée**.

---
*Sources : specs gelées `ROADMAP-V5.2`, `EXPERIMENT-3-M1-PROTOCOL`,
`MACHINE-V2` (`docs/v5/FREEZE.json`) · contrat de livraison
`docs/LIVRAISON.md` · plan externe
`docs/machine/PLAN-EXECUTION-EXTERNE.md` · dossiers de preuve
`docs/machine/EXECUTION-PROPRIETES.md` · patrimoine `docs/BRIQUES.md` ·
registre `docs/PREREGISTRATIONS.jsonl` · photographie historique
`docs/ETAT.md` (2026-08-31, non tenue à jour — ce fichier-ci porte seul
l'état courant).*
