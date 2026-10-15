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

## 2 · Position actuelle (2026-10-13)

**Toutes les stratégies actives recommandent par un seul moteur et un seul circuit d'exécution**
(`docs/machine/STRATEGY-EXECUTION-MANDATE.md`, lots 1–5 livrés, Momentum normalisé). Le parcours de
trade de Momentum est commun à toutes les stratégies, gardé par un test de parcours web et Telegram et un
contrôle de couverture des surfaces (#877, références validées par Vincent). **Campagne Testnet
`strategies-testnet-2026-10-11` ROUVERTE** au checkpoint du 2026-10-15 11:08 UTC (GO Vincent) sur
`13356c9a41b6ad33633adb2ff3cbb3a00347d082` — prix Testnet et « not listed » (#956), largeur de range (#957),
onze configurations semées en brouillons inactifs (#958), tolérance « stale data » bornée à la passe du moteur
(#959), titres du Builder (#961), liste Strategies en deux sections (#962) ; jusqu'au 2026-10-18 18:00 UTC,
empreinte de 221 entrées. Relu : porte de retrait `refused_permission`, `campaign open`, compte `0x2e50…6ba7`
63,94 USDC, 0 position, 0 ordre. Antérieur : ouverture du 2026-10-14 sur `3f09b982` (#950, #913, #952) ;
INJ #59 sorti au stop le 2026-10-15 02:22 UTC (net −4,71 $, −1,00R). Scénarios constatés S1 PYTH #76,
S2 PYTH #77, S3 écrans, S4 INJ #59. Reste le bilan du 2026-10-18. Actives depuis le 2026-10-15 ~12:00 UTC (gestes de Vincent) : Momentum v6 (long)
et les onze configurations initiales v1 des six familles (`docs/strategies/configs/`) ; Ttttt inactive, ggger
archivée. Réglages conservés jusqu'au terme ; une famille sans signal n'est pas déclarée défaillante pour cette
seule raison. Compte 63,94 USDC, 0 position, 0 ordre.

Le récit et l'état des composants avant cette campagne se lisent dans
`git log -p docs/PILOTAGE.md`.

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

**Dans l'ordre :**

1. **Terminer la campagne Testnet** `strategies-testnet-2026-10-11` (jusqu'au 2026-10-18 18:00 UTC) :
   les quatre scénarios du GO actif (§2 : S1 PYTH #76, S2 PYTH #77, S3 écrans réels, S4 INJ #59) sont
   constatés ; la campagne court jusqu'à son terme sans nouveau scénario. Arrêt sur toute issue
   UNKNOWN, une position non protégée, un ordre différent des chiffres confirmés, une empreinte
   différente ou le disjoncteur. *Vincent* : Approve et Confirm. *Claude* : chaque envoi, protection et
   sortie relus dans le journal du trader et sur Testnet.
2. **Le bilan de campagne** — le livrable de la décision suivante : par trade, la décision, l'ordre
   parti, le fill, la sortie et le résultat lus sur Testnet ; les écarts et les incidents. *Claude* :
   brouillon préparé dès le 2026-10-15, complété jusqu'au 2026-10-18. En parallèle : l'exploitation
   minimale (PR `deploy/`/workflows ratifiées par Vincent), le CVD spot agrégé Binance + Coinbase
   (écrans validés avant déploiement), la conclusion du mandat swing (lot 7). #964 part avec la
   prochaine livraison utile ; le contexte BTC/ETH reste optionnel.
3. **Le Mainnet** : une décision distincte de Vincent, jamais une bascule — après le bilan, avec les
   preuves du contrat de capital (`docs/CONTRAT-CAPITAL.md`, `docs/LIVRAISON.md` : campagne complète
   de mutations sur le SHA candidat, revue indépendante, GO explicite).

**Ouverts, sans urgence, chacun une décision de Vincent :** la marge isolée par défaut (#806,
brouillon) ; la taille minimale du Short A-B-C ; la définition du swing failure (checkpoint réservé) ;
la page Profil › Capital (affichage seul) ; une reprise automatique quand une détection échoue
(l'alerte existe, #714). La limite de plans par détection est retirée (décision Vincent, 2026-10-08) :
aucun plafond ne la remplace dans les notifications.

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
tient les stratégies actives et la campagne Testnet en production, suit
chaque trade et rédige le bilan, dans les bornes de `docs/LIVRAISON.md`,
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
