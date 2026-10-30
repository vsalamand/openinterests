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

## 2 · Position actuelle (2026-10-30)

**Aucune campagne ouverte.** La campagne Testnet `validation-testnet-2026-10-21` (checkpoint sur `F`,
`35641282`) a été **ANNULÉE le 2026-10-27** (Vincent : « la campagne peut être annulée. Je n'ai rien pu tester
de toute façon ») : compte relu à plat sur l'API publique (51,880723 USDC, aucune position, aucun ordre) ; GO
archivé `go-2026-10-21-35641282-cancelled-2026-10-27.json`. Le service `openinterests-momentum-trader` est
**arrêté et désactivé depuis le 2026-10-29 13:58 UTC** (accord de Vincent), son environnement Testnet retiré ;
compte relu à plat avant et après (51,880723 USDC, aucune position, aucun ordre). Un futur checkpoint le
réinstalle sous son propre GO.

**En service sur le VPS : `87668a37`** (déploiement du 2026-10-30 07:23 UTC, commit exact transporté par
`git bundle`, avance rapide seulement ; le jeton GitHub du VPS reste refusé, sa révocation est traitée par
Vincent à part). Déploiements de la phase : `e0d01e2b` le 2026-10-27, `739cb167` le 2026-10-29 10:05 UTC,
`1afa5561` le 2026-10-29 13:33 UTC, `87668a37` le 2026-10-30 07:23 UTC ; après chacun, passes du moteur sans erreur et registre d'activations
inchangé (24 lignes). Ce qui est en service :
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
  enregistré à ce jour : le service suit « At each close ».

**Le chemin d'ordre n'est pas qualifié sur un compte réel.** Le plan chiffré, la page d'attente et les quatre
parcours ont été vus seulement sur des scènes de test (`tests/journey_scene.py`) ; la copie isolée a été arrêtée et
effacée le 2026-10-30. Le checkpoint qui les qualifie est **prêt à décider** :
`docs/machine/CHECKPOINT-TESTNET-2026-10-30-PREPARATION.md` (#1110 ; tête candidate `87668a37`, scénarios V1 – V16,
bornes et arrêts ; mutations au niveau Testnet vérifiées, campagne complète = pièce 2 du dossier Mainnet).

**Contraintes actives.** Aucun ordre Mainnet, aucune bascule automatique :
le Mainnet est une décision distincte de Vincent. `B_acc ≤ 50 $`, contrat de
capital inchangé ; `deploy/` ratifié par Vincent ; aucun achat ni second VPS
sans décision explicite.

## 3 · Pourquoi cette étape

Les retours de Vincent du 2026-10-27 portaient sur l'usage quotidien : comprendre et régler une stratégie
(Playbook), distinguer ce qu'une entrée attend, ce qu'elle autorise et ce qui s'est passé (quatre parcours),
la lenteur et la fréquence de Telegram. Le produit en service doit être lisible avant toute nouvelle
campagne d'ordres.

## 4 · Prochaines décisions, et le livrable qui les permet

**Soumises à Vincent (dossier consolidé du 2026-10-30) :**

1. **La règle de Target d'une limite.** Dans le code, une limite posée à Confirm (A) et une limite posée au
   déclencheur (C) mesurent toutes deux leur Target depuis le prix maximum (`composer.py`, `trader.py`) ; une
   entrée immédiate après déclencheur (B) la mesure depuis le remplissage. Le schéma du Playbook et la référence
   validée de la carte C montrent pourtant 2 R depuis la limite : un écran validé contredit l'ordre envoyé.
   Recommandation : mesurer depuis la limite (son pire prix), sur décision de Vincent (règle économique, aucune
   supériorité démontrée) ; à défaut, corriger le schéma et la référence de C. Aucune recommandation réelle n'a
   encore porté A ou C (623 enregistrements relus).
2. **Le GO du checkpoint Testnet** sur `87668a37` (ou sur la tête qui suivrait la décision 1), sa fenêtre (au plus
   tard 2026-11-10) et les versions actives qu'il exige.
3. **Signaler les attentes seules en « At each close »** : aujourd'hui une clôture qui n'apporte que des
   changements de Watching n'envoie rien. Proposition : le même message « Watching seul » que les récapitulatifs ;
   le contenu des listes validées ne change pas, la condition d'envoi oui (changement d'UX validée). Aucun envoi
   ne serait parti depuis le 2026-10-09 : aucune attente armée en production.

**Gardés derrière leur propre GO :** l'exécution du checkpoint (`/checkpoint`, après la décision 2) ; la suite
du plan Mainnet (`docs/machine/MAINNET-READINESS-PLAN.md` : scénarios V8 – V13, campagne complète de
mutations, dossier ; ligne d'arrêt 2026-11-10) ; le Mainnet lui-même.

**Notés, sans chantier :** l'accès aux pages hors du Wi‑Fi de la maison (en attente, Tailscale refusé) ;
« Duplicate » dans le menu ⋯ ; les manques du Journal
(affichage côte à côte non vérifié, aucune recherche des écarts récurrents) ; finitions : graphique 1H
compressé sur téléphone, deux formulations du Why d'un déclenchement, le libellé « the allocated capital not
read: no size ».

**Après la qualification (Vincent, 2026-10-21) :** un nettoyage du dépôt et de sa documentation, à cadrer
séparément — `research` et `momentum_breakout` ne décrivent plus le produit ; distinguer le code actif à renommer,
le code abandonné à supprimer (usages et dépendances vérifiés) et les documents historiques à garder comme archives
ou preuves. Rien n'est supprimé ni réorganisé avant ce cadrage.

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
dans les bornes de `docs/LIVRAISON.md`, sans revenir pour un choix ordinaire. **Fable** a cadré l'éditeur (2026-10-07), l'unité de temps (2026-10-17) et l'expérience du swing trader (2026-10-17, mandat ratifié le jour même) et sort de ces boucles : aucune revue Fable systématique sur les corrections ordinaires du chantier. **ChatGPT (SOL6, Astra)** : revue en lecture seule sur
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
*Sources : plan Mainnet `docs/machine/MAINNET-READINESS-PLAN.md`
· mandat unité de temps `docs/machine/TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md`
· mandat Momentum `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`
· mandat de l'éditeur de stratégies `docs/machine/STRATEGY-EDITOR-MANDATE.md`
· cadrage des niveaux clés `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
· fondations conservées `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-T2-MANDATE.md`, `MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
· photographie historique `docs/ETAT.md` (2026-08-31, non tenue à jour).*
