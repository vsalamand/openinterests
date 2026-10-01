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

## 2 · Position actuelle (2026-10-01)

**Momentum Breakout Swing est en production, sans plan réel encore émis.**
Le mandat `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md` (ratifié le
2026-09-29, #646) est livré de la donnée au message, sans ordre :

| composant | état exact |
|---|---|
| capture des contextes d'actifs (OI, mark, oracle, funding, volume 24 h), tous marchés | en service depuis le 2026-09-29 13:36 UTC (#648–#650) ; comparaison OI à 72 h possible à partir du 2026-10-02 13:36 UTC |
| scans Asie, Londres, US ; règles v2 (tous marchés, sans capitalisation) | en service (#651–#656, #677) ; frais de référence au taker (#679) |
| émission de plans, suivi de référence WebSocket, garde du suivi | en service depuis la mise en service v2 du 2026-09-30 (#657–#665, #678) |
| Journal, Screener, exécutions déclarées (dont Testnet, non mesurées) | en service (#662, #670, #671, #675, #676) |
| Telegram : une liste par scan avec plans, carte ouverte à la demande, position seulement après exécution déclarée | en service depuis le 2026-10-01 (#682, #683) ; validé sur téléphone en démonstrations isolées |
| premier plan réel | **aucun** : les scans US du 2026-09-30, Asie et Londres du 2026-10-01 n'ont eu aucun candidat ; le premier message réel sera vérifié par relecture (contrat, comparateur, ΔOI 24h « n/a » seulement sans capture, texte envoyé = texte recalculé) |
| driver EMA du pilote paper | **retiré** le 2026-09-30 (#681) : plus aucune proposition EMA, la n° 16 invalidée ; le pilote reconstruit toujours le dashboard |
| premier spécialiste admis au catalogue | **aucun** |

**Contraintes actives.** Aucun ordre réel, aucune activation automatique,
aucun testnet ni mainnet ; `B_acc ≤ 50 $`, contrat de capital inchangé ;
les exclusions de merge autonome de `docs/LIVRAISON.md` (dont `deploy/`,
ratifiée par Vincent) ; aucun achat ni second VPS sans décision explicite.
Aucun filtre, score, horaire de scan ou règle de sortie ne change sans
Vincent ; six plans au plus par scan reste le plafond du mandat actuel,
pas une réponse revalidée à sa question sur la limitation des propositions.

## 3 · Pourquoi cette étape

Un spécialiste déterministe, dont chaque règle est écrite par Vincent,
livré de la donnée au suivi, teste l'approche « stratégie = jeu de règles
versionné » sur un cas réel. Reste à le voir émettre un plan sur le marché
réel. En parallèle, Vincent a ouvert le **cadrage des niveaux clés et d'une
éventuelle Target** (`docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`) : quels
niveaux sont fiables, à quel coût, sur quels contrats, et ce qui distingue
un niveau indicatif d'une sortie.

## 4 · Prochaines décisions, et le livrable qui les permet

**Ce qui revient à Vincent, et rien d'autre :**

1. **Niveaux techniques indicatifs** : livrés sur la fiche du plan
   (#686, #687), lus factuellement (prochain niveau observé au-dessus de
   l'entrée, distance en R, source ; premier niveau projeté en découverte
   de prix). Un « niveau principal » n'est pas validé (cadrage §10) ; le
   FRVP est reporté (§9). Aucune vente, aucun changement de règle.
2. **Une Target qui déclenche une sortie** : cadrée dans
   `docs/machine/MOMENTUM-TARGET-EXIT-FRAMING.md` (Target, vente partielle,
   suiveur EMA, illustrations sur onze cassures passées) ; cinq décisions
   à prendre avant toute implémentation (règles v3, suivi et calcul du R
   d'une position fractionnée). Jusque-là la sortie reste : +2R active le
   suiveur sans vendre ; sortie au stop ou à 14 jours.
   **Entrée et durée** (`docs/machine/MOMENTUM-ENTRY-DURATION-EXIT-FRAMING.md`) :
   le retest du mandat n'est réalisé par aucun code (entrée toujours
   « confirmed » au mark de l'émission) alors que la page des règles
   l'annonce ; à trancher (E1 aligner les documents, E2 construire le
   retest), avec la limite de temps (T1 14 jours, T2 prolongée tant que le
   suiveur est actif, T3 fixe plus longue).
   **Contrat de règles révisé, brouillon v3**
   (`docs/machine/MOMENTUM-RULES-V3-DRAFT.md`) : sans sortie forcée à
   14 jours, plusieurs plans indépendants par instrument (un plan par
   contrat et jour de cassure), plafonds de risque à décider avant de lever
   le blocage (1,5 % par instrument, 3 % pour le portefeuille proposés),
   blocage de 14 jours après un stop conservé, décision explicite sur
   l'entrée (EN1, EN2, EN3). Production en règles v2 jusqu'à l'arbitrage.
   **Signal et entrée, avant v3** (`docs/machine/MOMENTUM-SIGNAL-ENTRY-FRAMING.md`,
   révision 2) : signal envoyé dès sa détection, premier prix décidable
   montré à part, ouvertures en données fraîches seulement ; entrée
   immédiate close définitivement au retour sous le niveau cassé ; +0,5 R
   plafond d'essai Testnet sous la limite du stop à 10 % ; toute exécution
   déclarable, marquée hors plan ; retest méthode séparée ; trois setups
   comparés en entier (A plus haut 20 jours Daily, B pivot Daily, C clôture
   4h au-dessus d'un pivot Daily) — aucune conclusion sur le R net. Six
   décisions.
3. **La limitation des propositions par scan** : la question reste
   ouverte (le plafond de six est celui du mandat).
4. La ratification de toute PR `deploy/` ; le jugement d'admission ;
   toute activation.

**Ce qui revient à Claude sans revenir vers Vincent** : vérifier le premier
message de scan réel dès qu'un scan émet un plan, et rapporter.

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
| parcours Telegram liste + carte à la demande | 2026-09-30 | 2026-09-30 (démonstrations isolées sur téléphone) ; premier scan réel en attente | 0 (démo) |

## 5 · Qui agit

**Vincent** : les décisions nommées au §4. **Claude, builder (Opus)**
tient Momentum Breakout Swing en production et mène le cadrage des niveaux
clés dans les bornes de `docs/LIVRAISON.md` et du mandat, sans revenir pour
un choix ordinaire. **Fable** sort de
cette boucle. **ChatGPT (SOL6, Astra)** : revue en lecture seule sur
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
· cadrage des niveaux clés `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
· fondations conservées `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-T2-MANDATE.md`, `MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
· photographie historique `docs/ETAT.md` (2026-08-31, non tenue à jour).*
