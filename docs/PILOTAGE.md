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

## 2 · Position actuelle (2026-09-29)

**Nouveau cap de construction : Momentum Breakout Swing.** La création
conversationnelle (tranche 3, déployée le 2026-09-28) est abandonnée par
Vincent comme inutilisable. Le concept de builder est gardé, par une autre
approche : un screener fournit des données identifiées et datées par
instrument, et une **stratégie est un jeu de règles versionné** (filtre,
classement, entrée, stop, sortie, risque). Momentum Breakout Swing est le
premier cas livré de bout en bout ; aucun builder générique maintenant.

| composant | état exact |
|---|---|
| mandat `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md` | **ratifié par Vincent le 2026-09-29** (#646) : règles, conventions §6, contrat de données et de suivi §3bis (suivi WebSocket, coupure > 10 s non tranchable = issue incomplète), surfaces §7 issues de la revue UX épurée |
| revue UX épurée (Screener, Journal, page des règles, messages Telegram, widget TradingView) | avis favorable SOL6 ; surfaces écrites au §7 du mandat ; copie pour ChatGPT dans `openinterests-reviews/04` |
| MVP 1 paper, tranches 1 à 3 du MVP 2 | déployées, conservées comme fondations ; aucun spécialiste admis ni activé ; le pilote suit toujours le driver EMA |
| premier spécialiste admis au catalogue | **aucun** |

**Contraintes actives.** Aucun ordre réel, aucune activation automatique,
aucun testnet ni mainnet ; `B_acc ≤ 50 $`, contrat de capital inchangé ;
les exclusions de merge autonome de `docs/LIVRAISON.md` (dont `deploy/`,
ratifiée par Vincent) ; aucun achat ni second VPS sans décision explicite.

## 3 · Pourquoi cette étape

Les familles construites prouvaient une capacité de construction, pas un
métier utile, et aucun parcours de création n'a été jugé utilisable. Un
spécialiste déterministe, dont chaque règle est écrite par Vincent, livré
de la donnée au suivi, teste la nouvelle approche sur un cas réel : un
scan daté, des plans lisibles en dix secondes, deux relevés honnêtes. Aucun
edge n'est présumé ; aucun backtest n'est demandé.

## 4 · Prochaine décision, et le livrable qui la permet

**Construire Momentum Breakout Swing** selon son mandat. D'abord la
capture des contextes d'actifs Hyperliquid (open interest), qui doit
tourner au moins 72 heures avant le premier scan réel, puis les
indicateurs, le spécialiste, le suivi WebSocket, les surfaces du §7.
Budget 2 500 à 3 500 lignes, ligne d'arrêt au jour 16.

**Ce qui revient à Vincent, et rien d'autre** : la ratification de toute
PR `deploy/` ; la séance sur les vrais écrans au prochain scan (point de
contrôle final du mandat §11) ; le jugement d'admission ; toute
activation.

### La métrique qui manquait

**Jours écoulés entre une décision et le fait réel qui la teste.**

| décision | prise le | testée par le réel le | jours |
|---|---|---|---|
| premier aller-retour réel (MVP 0) | 2026-09-03 | 2026-09-22 (canary mainnet PASS, #567) | 19 |
| MVP 1 paper : l'expérience de décision | 2026-09-22 | 2026-09-24 (UX validée sur le parcours réel) | 2 |
| MVP 2 tranche 1 : construire un spécialiste dans l'admin | 2026-09-24 | 2026-09-25 (capacité prouvée ; v1 non activée sur son historique — **pas un spécialiste au catalogue**) | 1 |
| MVP 2 tranche 2 : créer et faire évoluer un spécialiste | 2026-09-25 | — (déployée à `b58a5ad3` ; verdict UX utilisateur jamais rendu ; formulaire rejeté comme UX cible le 2026-09-28) | **non testée** |
| MVP 2 tranche 3 : création conversationnelle | 2026-09-28 (mandat ratifié, construction lancée) | 2026-09-28 (jugée inutilisable par Vincent, abandonnée) | 0 |
| Momentum Breakout Swing : un spécialiste déterministe de bout en bout | 2026-09-29 (mandat ratifié) | — | — |

## 5 · Qui agit

**Vincent** : les décisions nommées au §4. **Claude, builder (Opus)**
construit Momentum Breakout Swing dans les bornes de `docs/LIVRAISON.md`
et du mandat, sans revenir pour un choix ordinaire. **Fable** sort de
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
· fondations conservées `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-T2-MANDATE.md`, `MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
· photographie historique `docs/ETAT.md` (2026-08-31, non tenue à jour).*
