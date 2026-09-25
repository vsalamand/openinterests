# Pilotage — le point unique

*Règle d'origine : `PILOTAGE-PROJET` (Vincent, 2026-09-01). Ce fichier
répond en une page à : où sommes-nous, pourquoi cette étape, quoi ensuite,
qui agit. Il POINTE vers les sources, il ne les duplique pas. **Il se
réécrit, il ne s'empile pas** (mandat Vincent 2026-09-18) : le récit des
phases précédentes se lit par `git log -p docs/PILOTAGE.md`.*

## 1 · Cap (révisé le 2026-09-24)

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
pas de stratégie. Les signaux et les alertes vivent dans OpenInterests, sur
les données Hyperliquid.

## 2 · Position actuelle (2026-09-24)

**MVP 1 paper clos sur son résultat** : boucle Telegram → décision → journal
→ tableau de bord validée par Vincent le 2026-09-24 (`main cb3b8e17`,
contrat `docs/machine/MVP1-PAPER-CONTRACT.md` §0 et §6bis). Canary mainnet
PASS le 2026-09-22 ; gate de capital GO sous bornes. Le driver EMA v2 tourne
encore sur le VPS jusqu'à l'activation du premier spécialiste, qui le
suspend.

**MVP 2 cadré et autorisé** (feu vert Vincent 2026-09-24) :
`docs/machine/MVP2-SPECIALIST-CONTRACT.md` est le mandat du builder. Le
cadrage a fermé, dans l'ordre : la vision (déléguer la veille), la séparation
outil admin → catalogue → proposition → décision, la première famille
« acceptation de la valeur et repli » (VWAP journalière et valeur de la
veille, sorties fixées à la proposition), la fenêtre de décision (carte
valable 15 minutes, zone d'entrée bornée par le prix moyen du jour relevé au
signal et par un minimum de 1,5 R au prix de confirmation, cible fixe depuis
le signal, refus clair à la confirmation), le vocabulaire (`Followed` et
`Ended` pour le pilote, `Opened` et `Closed` réservés à une exécution
observée, jamais `paper` à l'écran), le dossier de version avant activation
(contrôle de transcription une fois par famille, résumé de backtest lié à
l'empreinte de la version, réglage de remplissage nommé), la démonstration
isolée qui remplace le chemin de test, et l'estimation (quatre à cinq
livraisons, cinq jours, ligne d'arrêt au septième).

**Tranche 1 construite le 2026-09-24, le jour même** (builder Opus) : cinq
livraisons mergées — la famille (#609), le magasin d'agents (#610), le
pilote qui suit le spécialiste avec son plan en niveaux (#611), l'aperçu et
la démonstration isolée (#612), la page admin et le catalogue (#613) — plus
la transcription Pine hors production pour le dossier
(`docs/specialists/value-pullback-v1.pine`). **Déployée le 2026-09-24 à
18:22 UTC** après ratification de #614 et #608 : VPS sur `7053064`, page
admin active sur `127.0.0.1:8788`, magasin `/var/lib/openinterests/agents`
vide, service d'approbation redémarré, rejeu du journal produit identique
(corrigé par #616 : le rejeu ignorait l'adresse des liens). Aucun
spécialiste activé : le pilote suit toujours le driver EMA.

**Contraintes actives.** `B_acc ≤ 50 $`, contrat de capital inchangé ;
1 R = 10 $ ; les exclusions de merge
autonome de `docs/LIVRAISON.md` (dont `deploy/`, où vivra le service de la
page admin — ratification mécanique de Vincent). Throttle §5 de Machine V2
sans objet pour un spécialiste : ce n'est pas un candidat de recherche.

## 3 · Pourquoi cette étape

La machine sait proposer, faire décider, journaliser et exécuter. Ce qui
manque est un spécialiste au métier utile et intelligible, et la capacité
d'en créer ou d'en modifier un sans chantier sur le cœur. C'est la valeur
admin qui débloque le catalogue, puis le premier signal naturel ; la
généralisation (plusieurs instruments, plusieurs spécialistes, exécution
réelle) vient derrière, dans des tranches nommées au contrat §11.

## 4 · Prochaine décision, et le livrable qui la permet

**Décision de Vincent, 2026-09-25 : la version 1 de « Value pullback · BTC »
n'est pas activée.** Sa simulation historique est négative : Binance
BTCUSDT 1h, 2024-09-01 → 2026-09-01, 179 trades, −28,9 R net de frais,
profit factor 0,77, pire baisse 38,9 R
(`docs/specialists/value-pullback-v1-backtest-binance.md`, transcription
PineTS 41/41 sur les setups du détecteur). Le dossier est conservé tel
quel ; aucune série de réglages ne sera cherchée pour rendre ce même
historique positif. Cela ne condamne ni la VWAP en général ni
l'architecture construite.

**L'UX du MVP 2 n'est pas validée** : construit et testé ne vaut pas
validation. Une revue du parcours réel (écrans servis, cartes Telegram,
blocages à dix secondes, parcours resserré proposé) est publiée ; une
session de product design distincte en tire un parcours interactif
révisé. **Prochaine décision** : le retour de Vincent sur ce parcours,
avant tout changement d'interface. Aucun autre chantier n'est ouvert.

**Ce qui revient à Vincent, et rien d'autre** (contrat §12) : ratifier les
PR qui touchent `deploy/` ou un secret ; fixer les paramètres initiaux à la
première activation ; la première activation elle-même ; tout changement de
contrat, de risque, d'autorité, de budget ou de source de vérité.

**Décisions suivantes, dans l'ordre** : tranche 2 (univers à cinq
instruments, événements décision et ouverture, sauvegarde) · tranche 3
(catalogue avec historiques, seconde famille) · tranche 4 (exécution après
approbation, sous contrat de capital).

### La métrique qui manquait

**Jours écoulés entre une décision et le fait réel qui la teste.**

| décision | prise le | testée par le réel le | jours |
|---|---|---|---|
| premier aller-retour réel (MVP 0) | 2026-09-03 | 2026-09-22 (canary mainnet PASS, #567) | 19 |
| MVP 1 paper : l'expérience de décision | 2026-09-22 | 2026-09-24 (UX validée sur le parcours réel) | 2 |
| MVP 2 : premier spécialiste au catalogue | 2026-09-24 | — (démonstration approuvée de bout en bout, puis première carte naturelle) | **0, en cours** |

## 5 · Qui agit

**Claude, builder (Opus)** construit la tranche 1 dans les bornes de
`docs/LIVRAISON.md` et du contrat, sans revenir pour un choix ordinaire.
**Claude, concepteur adverse (Fable)** a produit le cadrage ; il revient
seulement sur un changement matériel de contrat, de risque ou de source de
vérité, ou pour la revue d'une tranche suivante. **Vincent** : les
ratifications nommées au §4, les paramètres initiaux, l'activation, les GO
de capital. **ChatGPT** : hors boucle sur cette tranche, sauf demande de
Vincent.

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
*Sources : mandat `docs/machine/MVP2-SPECIALIST-CONTRACT.md` · ce qui est
conservé `docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
(canary, gate de capital, porte pré-live) · photographie historique
`docs/ETAT.md` (2026-08-31, non tenue à jour).*
