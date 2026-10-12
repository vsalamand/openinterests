# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (mandat Vincent 2026-09-18) : le récit des
phases précédentes se lit par `git log -p docs/PILOTAGE.md`.*

## 1 · Cap (révisé le 2026-09-24, lectures du 2026-09-28 et du 2026-09-29)

**Déléguer la veille du marché, jamais la décision.** OpenInterests permet
à un utilisateur de recruter des spécialistes : chacun surveille un univers
défini, reconnaît un setup précis, explique en faits simples pourquoi il
mérite l'attention maintenant, montre son plan et son risque, puis attend
le choix de l'utilisateur, en deux appuis dans Telegram. Un spécialiste ne
passe jamais un ordre de sa propre initiative ; l'exécution après approbation
est un contrat distinct (`docs/CONTRAT-CAPITAL.md`, chemin canary). Le
produit final est mainnet ; le pilote actuel suit ses plans depuis un prix
de référence, sans ordre.

Ce que le cap n'est plus (décision Vincent 2026-09-24) : **une machine de
recherche d'edge.** Les expériences V5.2 (K1), Exp2 (E2-K1) et le candidat
M1-C1 sont clos et ne se rouvrent pas ; le driver EMA était un banc d'essai
de la machine, jamais une stratégie. Aucun edge n'est prétendu pour un
spécialiste : son historique est tenu honnêtement, en deux lectures jamais
sommées — recommandations émises (résultat de référence) et trades exécutés
après décision. Pas de moteur de backtest maison, pas de machine à preuves,
pas de période de qualification, pas d'archive Hyperliquid exhaustive ;
TradingView ne sert qu'au backtest ponctuel, hors production.

Les spécialistes sont construits et réglés par l'équipe avec un **outil
admin** ; les utilisateurs choisissent dans un **catalogue**, ils ne règlent
pas de stratégie. Les signaux et les alertes vivent dans OpenInterests.
Hyperliquid est notre première venue d'exécution et notre première source
de données, pas une limite permanente. Binance spot et perps et Deribit
peuvent apporter des observations distinctes, notamment sur le
positionnement et les options ; leurs connecteurs sont des capacités
recensées dans `docs/BRIQUES.md`. Derive, notamment v3, reste une venue
stratégique envisagée, potentiellement aussi pour une future exécution ;
aucun connecteur n'en existe. Toute intégration est un arbitrage de
Vincent (précision du 2026-09-28).

**Lecture du 2026-09-28 (cadrage stratégique, Fable, revue Astra).** Un
spécialiste vaut par son parcours, pas par sa carte : un phénomène
économique nommé, l'observable qui le montre dans les données que nous
avons réellement, ce que ces données ne prouvent pas, une thèse et son
invalidation, des coûts d'exécution, une place dans le catalogue. La
compétence économique ne vient ni d'un pattern de prix de manuel ni d'une
exploration systématique : elle vient d'un mécanisme, confronté aux données
une fois, sous un plafond visible. Le catalogue se compose par situations
de marché couvertes, tenues pour des **hypothèses de couverture**, jamais
par variantes d'un même pari. La création des spécialistes devient
**conversationnelle** : un assistant quant de l'admin, à deux entrées
(« J'ai une idée », « Propose-moi des pistes »), qui rend un brouillon
construit, rejoué et prévisualisé — jamais une preuve d'edge, jamais une
admission, jamais une activation. L'admission au catalogue reste un
jugement de Vincent, sans seuil ni période de validation.

**Lecture du 2026-09-29 (Vincent).** La création conversationnelle est
abandonnée comme inutilisable ; le builder reste un concept, repris par
une autre approche : screener et stratégie comme jeu de règles versionné
(§2). Les graphiques du produit sont ceux de TradingView, jamais un
graphique construit par OpenInterests.

## 2 · Position actuelle (2026-10-11)

**Toutes les stratégies actives recommandent par un seul moteur et un seul circuit d'exécution**
(`docs/machine/STRATEGY-EXECUTION-MANDATE.md`, lots 1–5 livrés, Momentum normalisé). Le parcours de
trade de Momentum est commun à toutes les stratégies, gardé par un test de parcours web et Telegram et un
contrôle de couverture des surfaces (#877, références validées par Vincent). **Campagne Testnet
`strategies-testnet-2026-10-11` ROUVERTE** au checkpoint du 2026-10-12 08:25 UTC (GO Vincent, sept
entrées confirmées) sur `6ebaf305e46de7ceb9ced99e1be1272266314322`, jusqu'au 2026-10-18 18:00 UTC ;
empreinte de 196 entrées. Relu : porte de retrait `refused_permission`, `campaign open`, compte
`0x2e50…6ba7` 93,82 USDC, positions WLD #56 et ALGO #60 (longs Ttttt v3) protégées en réduction seule.
Actives : Momentum v6 (long), Ttttt v4 (**short**, activée par Vincent le 2026-10-12 08:21 UTC).
Le tableau ci-dessous date du 2026-10-07 (historique : `git log -p docs/PILOTAGE.md`).

| composant | état exact |
|---|---|
| détection v3 après chaque clôture 4h | en service depuis le 2026-10-02 13:23 UTC (#696) ; premier plan réel HBAR (14:36 UTC) ; défauts du premier cycle corrigés (#710, #712) |
| règles du 2026-10-03 | en production (#715) : B pour la structure seulement, limite d'achat qui laisse 2R jusqu'à la Target, un seul RR par plan (prix de détection, puis remplissage) ; textes visibles épinglés et validés par Vincent |
| parcours Telegram (liste, carte, confirmation, messages) | contrat mobile unique en production, GO Vincent (#711, #715, `docs/machine/MOMENTUM-TELEGRAM-UX.md`) |
| alerte d'échec de détection | installée (#714) : une détection qui échoue est dite dans Telegram |
| exécution Testnet | négociant démarré le 2026-10-02 16:54 UTC (#708, #709 ; `docs/machine/MOMENTUM-TESTNET.md`) : un ordre IOC à Confirm, un trade par contrat, risque 1 % du capital de référence (500 $) au stop ; compte public `0x2e50…6ba7`, agent « oi-bot-testnet » ; porte de retrait `refused_permission` ; GO jusqu'au 2026-10-09 18:00 UTC |
| reprise après redémarrage du VPS | la clé vit dans `/run` : le négociant reste arrêté, le veilleur sans clé alerte ; reprise par `scripts/machine/momentum_testnet_key.sh` puis démarrage |
| parcours AAVE (2026-10-04) | livré : taille à la limite IOC réellement envoyée (ask Testnet lu à l'envoi, plafonds scellés, risque et RR au remplissage), un seul message édité après Confirm, carte = graphique 4h avant le trade, tableau de bord graphique d'abord (Plan, Scan, Positions, Performance Momentum), rendus Telegram et web épinglés |
| premier trade Testnet | AAVE #3 : 0,5 à 181,57 (règle d'avant : 0,37 % de risque), stop et vente posés ; sorti au stop 177,82 le 2026-10-04 21:19 UTC, −1,96 $ (−1,07R) |
| BTC #2 (plan émis sous l'ancienne règle) | rejeté par Vincent |
| gestes de trading sur le web (2026-10-05) | Close position (deux appuis, vente reduce-only, « closed by you »), Propose again (rejeté ou non exécuté, nouveau numéro), ré-entrée sur le même plan après « closed by you » seulement (après un stop, le plan est fini) ; aucun encore utilisé en réel |
| revue SUI #17 (2026-10-06) | adresses `/momentum-breakout/<actif>/trade/<n>`, anciens liens redirigés ; bloc position aux chiffres d'Hyperliquid (levier réglé, marge, liquidation) ; un seul message Telegram par trade de l'ordre à la sortie, au style des cartes ; « incomplete » levé seulement sur preuve par bougies 1 minute couvrant toute la coupure |
| éditeur de stratégies (2026-10-07) | mandat ratifié, **DÉPLOYÉ le 2026-10-07 à 21:37 UTC (84aaa476)** : onglet validé (#769), quatre écarts acceptés tels quels pour cette version, éditeur sur 127.0.0.1:8790 (#786) ; aucune stratégie activée, aucune alerte réelle, ordres Testnet inchangés (empreinte du GO vérifiée après déploiement) (`docs/machine/STRATEGY-EDITOR-MANDATE.md`, **sans activation, sans ordre, sans alerte réelle**). Lot 1 : format, garde « aucun chemin d'ordre ne lit un document », Momentum v1–v4 exportés, fixtures des 32 détections v3 (#760–#762). Lot 2 : évaluateur à trois états, modèle de plan, preuve d'équivalence — 2 194 premiers motifs identiques, 56 nommés non démontrables (lectures non enregistrées), 22 plans sur 24 au dernier chiffre, écart nommé = 4 cas d'avant #715 (décision Vincent « garder v3 / v4, écart nommé ») ; stockage des versions et brouillons (#764–#766). Lot 3 : vocabulaire et diff, pages Strategies à `/strategies/` (#767, #768) ; le cinquième onglet attend ta validation visuelle (#769, ouverte). Lot 4 : matrice des niveaux clés (6 périodes × 7 éléments, table AVAX du mandat reproduite) et critère « niveau » (#771, #772). Lot 5 : éditeur (opérations, enregistrer, abandonner, créer), processus d'éditeur hors ligne et renvoi du tableau de bord, page du brouillon, sélecteur de niveaux, « + New strategy », page d'aperçu (trois verdicts, plan, comparaison à la base) (#773–#778). Lot 6 : effet chiffré des règles de risque dans l'aperçu (référence et compte Testnet lu par adresse publique, levier implicite, minimum de 10 $ jamais rehaussé) et leur édition (#780, #781). Lot 7 : divergence RSI / CVD Binance USDⓈ‑M en aperçu Watch, liste de correspondance versionnée (173 contrats), alerte racontée et jamais envoyée, garde « aucun chemin de message » (#782–#785). Compléments du parcours §1 (#787, #788). Unité et installeur en brouillon, étiquette stop (#786). Écrans réels face aux maquettes : `openinterests-reviews/10-strategy-editor/real-screens/`. Budget : 22 PR de code, ≈ 4 950 lignes code et tests + 383 de données, contre 3 200–4 000 visées |
| défaut `/api/state` 500 | PR #755 (test avant correction, CI verte) dans son circuit Testnet : fusion, déploiement et redémarrage du service d'approbation = checkpoint de campagne de Vincent |

**Contraintes actives.** Aucun ordre Mainnet, aucune bascule automatique :
le Mainnet est une décision distincte de Vincent. `B_acc ≤ 50 $`, contrat de
capital inchangé ; `deploy/` ratifié par Vincent ; aucun achat ni second VPS
sans décision explicite.

## 3 · Pourquoi cette étape

Le spécialiste passe de la recommandation à l'exécution sur le réseau de
test : le même plan, approuvé dans Telegram, devient un ordre réel sur
Testnet, protégé et suivi jusqu'à sa sortie, avec un résultat lu sur les
fills. C'est le dernier test avant toute décision sur le Mainnet.

## 4 · Prochaines décisions, et le livrable qui les permet

**Ce qui revient à Vincent, et rien d'autre :**

1. Les scénarios de la campagne `strategies-testnet-2026-10-11` (jusqu'au
   2026-10-18 18:00 UTC) : S1 une recommandation Short de Ttttt v4, S2 une Long de
   Momentum v6, chacune Approve → Confirm → un ordre Testnet protégé suivi jusqu'à sa
   sortie ; S3 les écrans réels en 400 et 1 280 px. Aucun Approve sur une
   recommandation v3 de Ttttt (AVAX #62, ALGO #64). Arrêt sur toute issue UNKNOWN, une
   position non protégée, une empreinte différente ou le disjoncteur. Ensuite : les deux
   corrections du Builder (version active visible, cohérence divergence/sens), écran d'abord.
2. Le Mainnet : une décision distincte, jamais une bascule.
3. Une reprise automatique quand une détection échoue : l'alerte existe
   (#714), la détection ne réessaie toujours pas.
4. La limitation des propositions par détection (plafond de six du mandat,
   non revalidé).
5. **Éditeur de stratégies** (déployé 2026-10-07) : restent réservés la base de
   capital relue et datée à Confirm (R1), le mode des plafonds (R2), le
   plafond par plan (R3), toute alerte réelle, toute activation.
7. **Strategy Builder v3** : écrans validés et DÉPLOYÉ le 2026-10-08 à 18:32 UTC
   (741a2f9b ; lots #809–#822, checkpoint #824–#827). Mandat d'usage #829
   RATIFIÉ et mergé le 2026-10-09 (lots 1–11 et 12a autorisés ; définition du
   swing failure = checkpoint réservé). Lot 2 — plus de limite de plans par
   détection — DÉPLOYÉ le 2026-10-09 (db163fd0, #830) : Momentum v6 en service
   (v4 sans la limite). Aucune autre stratégie activée ; l'activation reste une
   décision et un mandat distincts.
   **Passe d'usage construite le 2026-10-09, NON déployée** (pages déployées après
   la séance) : lots 1 #832, 3 #833, 4a #834, 4b #835, 5a #836, 5b #837, 6 #838,
   9 #839, 10 #840, 11 #841, et la préparation de séance (swing failure nommé
   dans « Not offered », phrase sans doublon), puis la revue UX (3/5 → 4/5 :
   #843 en-tête et résumé, #844 mots et recettes, #845 Trade, #846 refus en
   clair et vocabulaire ; graphiques de tous les marchés planifiés RATIFIÉS par
   Vincent le 2026-10-09, mandat §2.2 révisé). Écrans réels :
   `openinterests-reviews/13-strategy-builder-usability/real-screens/`. Étude
   Short complétée (lot 7) : `13-strategy-builder-step0/short-abc-v2/` ; question
   de taille minimale à trancher. **Checkpoint réservé** : la définition du swing
   failure (`14-swing-failure-definition/`), à accepter ou amender avant le lot 12b.
   **La séance (§8)**, sur la version locale du Builder : construire seule, en
   moins de 5 minutes, la stratégie constructible choisie à l'étape 0 —
   **« Divergence fade » (long)** : une divergence RSI haussière en 4h · Long ·
   entrée à la clôture de la bougie signal 4h · stop au-delà de l'extrême des N
   dernières bougies · Target 2 R — et dire en une ligne ce que fait chaque
   module ; puis ouvrir le cas impossible **« Swing failure »**, dont le manque doit
   se voir là où on le cherche.
8. **Campagne Testnet ARRÊTÉE** le 2026-10-08 à 15:53 UTC (correction du RSI,
   #817 déployé seul, VPS a0153d81) ; #818 étend l'empreinte du GO à
   `indicators.py` : une reprise demande un nouveau GO.
9. **Capital** (#810, décisions prises) : page Profil › Capital et risque à
   construire (affichage seul) ; bascule de la base de risque et refus de marge
   après #806 et le bilan, GO et checkpoint.
6. PR #755 : la merger ; son déploiement et le redémarrage du service
   d'approbation sont un checkpoint de campagne.

**Ce qui revient à Claude sans revenir vers Vincent** : suivre les trades
Testnet ; relire dans le journal du trader la première clôture web et la
première ré-entrée que Vincent décidera, et rapporter ; construire
l'éditeur de stratégies dans les bornes du §10 de son mandat (déployé ; rien à faire sans nouvelle décision).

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
tient Momentum Breakout Swing en production et, une fois le mandat
ratifié, construit l'éditeur de stratégies dans les bornes de
`docs/LIVRAISON.md` et de `docs/machine/STRATEGY-EDITOR-MANDATE.md` §10,
sans revenir pour un choix ordinaire. **Fable** a cadré l'éditeur
(2026-10-07) et sort de cette boucle. **ChatGPT (SOL6, Astra)** : revue en lecture seule sur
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
*Sources : mandat en cours `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`
· mandat de l'éditeur de stratégies `docs/machine/STRATEGY-EDITOR-MANDATE.md`
· cadrage des niveaux clés `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
· fondations conservées `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-T2-MANDATE.md`, `MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
· photographie historique `docs/ETAT.md` (2026-08-31, non tenue à jour).*
