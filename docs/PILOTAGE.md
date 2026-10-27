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

## 2 · Position actuelle (2026-10-18)

**Fichiers remis le 2026-10-18 au chantier swing** (mandat swing §3, condition de reprise de la phase S2) :
`strategies/engine.py` ; le parcours Approve / Confirm (`momentum_breakout/trade_view.py`, `web_decide.py`,
`web.py`, `machine/l4/service.py`, `momentum_breakout/quotes.py`, `entry_rr.py`, `activations.py`,
`machine/l4/approved_order.py`, `recommendations_telegram.py`) ; `pages.py`, `ui.py` ; `deploy/` (rien d'attendu).
Les lots L1 – L7 du chantier unité de temps sont mergés sur `main`, aucune de ses branches n'est ouverte (25
branches mergées supprimées, l'assemblage #1016 fermé sans merge), la phase B livrée (Watching possible).

**Toutes les stratégies actives recommandent par un seul moteur et un seul circuit d'exécution**
(`docs/machine/STRATEGY-EXECUTION-MANDATE.md`, lots 1–5 livrés, Momentum normalisé). Le parcours de
trade de Momentum est commun à toutes les stratégies, gardé par un test de parcours web et Telegram et un
contrôle de couverture des surfaces (#877, références validées par Vincent). **Campagne Testnet
`strategies-testnet-2026-10-11` ré-épinglée** au checkpoint B du 2026-10-18 09:29 UTC (GO Vincent : déploiement
Testnet du contenu vérifié par l'assemblage #1016) sur `952029fea76be2ae42033a1fa5e74a62c6060c58` — moteur horaire,
page Trade et carte d'une entrée 1H, retouches de design (#1012, #1015) et timer horaire `deploy/` (#1008) ;
empreinte de 191 entrées, fenêtre inchangée jusqu'au 2026-10-18 18:00 UTC ; GO précédent gardé
(`go-2026-10-16-d7885a2a.json`). Relu avant et après : compte `0x2e50…6ba7` 54,04 USDC, aucune position, aucun
ordre ; porte de retrait `refused_permission`, `campaign open`. Aucune activation ni ordre de test autorisé par ce
GO. **Ré-épinglée à nouveau au checkpoint C du 2026-10-18 11:32 UTC** (GO conditionnel de Vincent, cinq contrôles
passés) sur `0cf81317c9d49ebb4d134a1d554e67c83b9166c5` — phase C (#1018 – #1021, #1023) ; empreinte de 184
entrées, même fenêtre (→ 18:00 UTC) ; GO précédent gardé (`go-2026-10-18-952029fe.json`), sauvegarde de retour
arrière dans `/root/rollback-checkpoint-c-2026-10-18/` (unités retirées, GO, commit). Relu avant et après : 54,04
USDC, aucune position, aucun ordre, `refused_permission` puis `campaign open`, registre d'activation identique
(octet pour octet). **Le bilan distingue trois périodes** : avant 09:29 UTC (code d7885a2a), 09:29 – 11:32
(952029fe), après 11:32 (0cf81317). Bilan livré le 2026-10-19 (§4). Actives depuis le 2026-10-15 ~12:00 UTC (gestes de Vincent) : Momentum v6 (long)
et les onze configurations initiales v1 des six familles (`docs/strategies/configs/`) ; Ttttt inactive, ggger
archivée. Réglages conservés jusqu'au terme ; une famille sans signal n'est pas déclarée défaillante pour cette
seule raison.

**Chantier « unité de temps d'une stratégie » ratifié le 2026-10-17** par Vincent
(`docs/machine/TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md` : cadrage Fable, brief révision 3.2,
revue indépendante clôturée favorablement) : une stratégie se lit Configuration (structure A-B-C
ou signal, sur son unité, avec son invalidation) → Entrée (à la confirmation, ou un critère
d'entrée sur une unité plus courte avec une attente explicite) → Plan ; chaque unité lit sa
dernière bougie close ; un seul moteur horaire ; les versions existantes gardent leur
comportement jusqu'à un Apply ; les dépendances propres à Momentum disparaissent et Momentum
devient archivable sans v7. Builder : Opus. Construction pendant la campagne ; rien qui change
l'empreinte du GO n'est déployé avant le bilan ou un checkpoint de Vincent. **Phase A construite le
2026-10-17 (jour 1 ; ligne d'arrêt jour 18 = 2026-11-03)** : lot 0 relevé par les lectures publiques (la
lecture du VPS a été refusée par le classifieur de la session : 340 marchés servis, 76 au-dessus de 5 M$) ;
L1 dernière bougie close par unité (#994, mergé) ; L2 A-B-C sur toute unité, égal au 4h actuel sur les 32
détections enregistrées et les 24 plans (#995, mergé) ; L3 document v2 et lecteur de compatibilité (#996) ;
L4a armement, plan v2 et aperçu ; L4b Builder (#999). **Checkpoint A validé par Vincent le 2026-10-17**
(`openinterests-reviews/26-timeframe-checkpoint-a/pass3`, ca0b538) : grille des marchés et présentation de
l'aperçu gardées telles quelles ; arrondi du stop « un pas sous C » corrigé pour les versions v2 seulement.
**Phase B, moteur horaire (L5) construit et mergé le 2026-10-17** :
- passe horaire, chaque version jugée aux clôtures de ses unités (#1003) ;
- marchés armés et cycle de l'armement (#1004) ;
- disponibilité des données, relecture bornée, capacité de 51 de poids par marché armé et par heure (#1005) ;
- refus « setup invalidated » à l'Approve et au Confirm, sorties lues sur leur unité (#1006) ;
- toute version écrite est v2, une v2 complète est activable, preuve des trente passes (#1007).

**La PR `deploy/` du timer horaire, #1008 (étiquette `stop`), est à ratifier au checkpoint B ; `main` ne se
déploie pas sans elle.** Suite : L7, les surfaces (page Trade sur l'unité d'entrée, carte Telegram,
Next scan, fixtures), puis le checkpoint B.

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

1. **Campagne Testnet** `strategies-testnet-2026-10-11` **terminée** le 2026-10-18 18:00 UTC : les quatre
   scénarios du GO actif constatés (S1 PYTH #76, S2 PYTH #77, S3 écrans réels, S4 INJ #59) ; compte relu à
   54,04 USDC, aucune position, aucun ordre.
2. **Le bilan de campagne est livré** (`docs/reviews/CAMPAIGN-2026-10-18.md`, lu le 2026-10-19) : 8 trades
   remplis, protégés et fermés, 8 pertes, net −36,57 $, −7,85R ; un incident (PYTH #76, fermé par le contrôle
   de marge isolée au déploiement de #894) ; preuves acquises et limites en section 8. *Vincent* : sa
   conclusion pour la décision Mainnet. En parallèle : l'exploitation
   minimale (PR `deploy/`/workflows ratifiées par Vincent), le CVD spot agrégé Binance + Coinbase
   (écrans validés avant déploiement), la conclusion du mandat swing (lot 7). #964 part avec la
   prochaine livraison utile ; le contexte BTC/ETH reste optionnel.
3. **Le chantier unité de temps : TERMINÉ** (checkpoint C du 2026-10-18, GO Vincent) : phases A, B et C
   déployées sur Testnet ; plus aucune stratégie, Momentum comprise, ne dépend de la détection, de son timer, du
   notificateur Momentum ni des scans d'ouverture (critère de fin du §5, `tests/test_momentum_deploy_units.py`).
   Première passe sans détection le 2026-10-18 12:02 UTC : 10 stratégies jugées, 2 recommandations, liste envoyée
   par le notificateur commun. **Écart accepté par Vincent** (2026-10-18) : le service des images de cartes
   (`openinterests-momentum-charts.service`), marqué « Retiré » au tableau du §5, est **gardé** — il appartient
   au parcours commun (moteur, Scan now, approbation et notificateur le lancent) ; sa suppression n'est pas
   forcée pour satisfaire la lettre du §5. Texte `/scan` validé (« Latest scan: Close · 10:00 Paris · 5
   recommendations. Details on the dashboard. », le jour dit quand la passe n'est pas d'aujourd'hui). Reste à
   Vincent, dans le Builder : le sort de Momentum (désactiver puis archiver, garder v6, ou appliquer une v7).
4. **Le chantier « compléter l'expérience du swing trader »** : mandat préparé par Fable
   (`docs/machine/SWING-TRADER-EXPERIENCE-MANDATE.md`, cadrage `openinterests-reviews/25`, révision 2.1,
   deux avis de revue favorables, revue ChatGPT favorable sur le mandat) ; **ratifié par Vincent le 2026-10-17**, décisions D1 – D5 portées ; **démarre une fois le chantier unité
   de temps terminé** (Vincent, 2026-10-17). Phase S1 sans fichier partagé avec lui (lots 1a, 2 : chemin du
   négociant, pages Positions / Journal / Performance) ; phase S2 à la remise des fichiers du parcours
   Approve / Confirm, de `pages.py` et du moteur (après L5 et L7), sans attendre la phase C. Budget
   2 550 – 3 500 lignes, 9 – 13 jours, marge 1,5×, ligne d'arrêt au jour 20 de construction swing.
   *Vincent* : ratification, UX 1 – 3, GO Testnet des lots 1 et 4. *Opus* : le reste.
   **DÉMARRÉ le 2026-10-18 sur le mandat complet** (Vincent : « le mandat complet », aucun nouvel arbitrage
   pour une partie ratifiée) : lot 1a (fiabilité du négociant) et lot 2 (Positions, Journal, Performance) →
   **UX 1** ; puis 1b → 3 → 4 → **UX 2** et GO Testnet des lots 1 et 4 ; puis 5 (Telegram, Watching) →
   **UX 3**. Jours comptés depuis le premier commit du lot 1a, ligne d'arrêt au jour 20.
   État au 2026-10-18 : **chantier intégré** (#1029, #1040) et **déployé sur Testnet** au checkpoint du
   2026-10-18 18:02 UTC (GO Vincent, déploiement seul, après la fin de la campagne) : VPS `0cf81317` →
   `f4a67a74b327d3a41548eb83e433233f30912a90`, `openinterests-approval` et `openinterests-momentum-trader`
   redémarrés à 18:02:59 UTC. Relu avant et après sur le compte `0x2e50…6ba7` : 54,044378 USDC, xyz 0, aucune
   position, aucun ordre. Aucun ordre, geste ni activation. **Prochaine décision** : un GO de campagne pour un
   premier geste réel (il faut une position ouverte) ; le bilan de la campagne close à 18:00 UTC, livré à part.
5. **Le Mainnet** : une décision distincte de Vincent, jamais une bascule — après le bilan, avec les
   preuves du contrat de capital (`docs/CONTRAT-CAPITAL.md`, `docs/LIVRAISON.md` : campagne complète
   de mutations sur le SHA candidat, revue indépendante, GO explicite). Revue du bilan (2026-10-19) : clôture
   favorable, Mainnet non autorisé sur le code actuel. **Plan borné, révision 2**
   (`docs/machine/MAINNET-READINESS-PLAN.md`, consolidé avec la seconde revue) : réseau autorisé de bout en bout,
   derniers parcours exercés sur Testnet, mutations du chemin d'ordre actuel, dossier final avec le contrat de
   capital R5. **RATIFIÉ par Vincent le 2026-10-19** : autorité unique de la finalisation. **Intégrés sur `main`
   le 2026-10-19 (83900ce0), rien de déployé** : M1b, le Profil seule source économique (#1046) ; M1, le réseau
   du circuit déclaré par chaque unité (`OI_NETWORK`, #1047 ratifié sans GO de déploiement, puis #1048 – #1051) ;
   M2, le catalogue de mutations du chemin d'ordre (#1052, 49 mutations, toutes tuées). Écrans Mainnet présentés
   en captures avec leur auto-revue (`openinterests-reviews/35-mainnet-screens`) ; ces captures ont trouvé et fait
   corriger un refus de tout ordre Mainnet (#1051). **Écrans Mainnet clos le 2026-10-20** (revue indépendante
   favorable, 4/5 ; validation de Vincent), quatre corrections intégrées sur `main` (`22ff3bd5`), rien de déployé :
   Mainnet jamais nommé, menu de compte en icône (#1055) ; aucune phrase sous Approve ni Confirm (#1058) ; la
   recherche filtre (#1056) ; le retour sur la ligne du haut, tenu au défilement (#1057). #1055 et #1057 portent en
   plus de la tête revue un commit chacun, demandé par Vincent sur la galerie (icône de compte, retour sur la même
   ligne) et validé par lui. **La campagne complète de mutations et la machine éphémère
   attendent le candidat stabilisé** : l'entrée confirmée à l'avance puis exécutée sans second appui (cadrage
   Fable, session Stratégie) modifiera le même chemin d'ordre ; sa construction attend la ratification de son
   périmètre et de son budget. *Vincent* : A1 (adopter le texte R5), puis chaque GO nommé au §8 du plan. Aucune liste de stratégies du premier
   usage (Vincent, 2026-10-20) : A2 retiré, la sortie par la thèse et l'entrée 1H validées sur des configurations
   représentatives (révision 3.1 du plan, à ratifier).
   **M3, l'entrée préparée — révision 3 du plan RATIFIÉE par Vincent le 2026-10-19 sur la tête d90815f7 de la PR
   #1053** (revue indépendante favorable), budget et ligne d'arrêt au jour 22 compris : quand envoyer (à la
   confirmation, ou après le déclencheur de la version) × comment entrer (à l'instant borné, ou une limite
   persistante au prix confirmé, connu à Confirm) ; repli = limite posée maintenant, cassure = entrée au déclencheur
   bornée, cassure puis retest = limite persistante posée après le déclencheur ; fills successifs protégés, reliquat
   annulé à toute sortie, stop attaché au parent à éprouver sans repli automatique ; restitution
   `openinterests-reviews/35-prepared-entry/` révision 6.1 (trois parcours continus, auto-revue) ; 2 500 – 3 550
   lignes, 15 – 21 PR, 11 – 16 jours, ligne d'arrêt au jour 22. M1 et M2 étant mergés, **la construction de M3 est
   autorisée** (lots P1 → P5, un seul propriétaire, Opus) ; la campagne complète de mutations sur `F` attend M3. **Révision 4 du plan (extension « niveaux identifiables » de M3) RATIFIÉE par Vincent le 2026-10-21**
   (tête 962a7f8f, #1086, budget inclus) : lots N2 – N4 après l'intégration des surfaces P4, même propriétaire ; ligne
   d'arrêt 2026-11-10 et preuves finales inchangées ; les écrans en attente ne sont pas validés par cette ratification.
   *Vincent* : le GO de mesure sans remplissage (lot P1), UX-P, le GO Testnet V8 – V13, puis sa décision si l'épreuve
   du stop attaché échoue. *Opus* : le reste, sous `docs/LIVRAISON.md`.
   **Checkpoint du 2026-10-20 08:36 UTC (GO Vincent, sept entrées confirmées)** : VPS `f4a67a74` →
   `9ead07a7e5590b023867c84121be475d14ba5a5b` (révision 3.1 du plan comprise), les douze unités avec
   `OI_NETWORK=testnet`, six services redémarrés ; campagne **`gestures-exits-testnet-2026-10-20` OUVERTE** jusqu'au
   2026-10-27 08:36:44 UTC au plus (empreinte de 186 fichiers, GO précédent archivé `go-2026-10-18-0cf81317.json`,
   retour arrière `/root/rollback-checkpoint-2026-10-20/`). Relu : `campaign open`, porte de retrait
   `refused_permission`, compte `0x2e50…6ba7` 54,044378 USDC, aucune position, aucun ordre. Scénarios, par leur
   fonction : Move stop resserré, Move Target, Reduce 25 %, Close, sortie par invalidation de la thèse et entrée sur
   une unité 1H (configurations représentatives), sortie à la Target ; aucun trade forcé, un événement absent est
   rapporté non exercé. *Vincent* : chaque Approve, Confirm et geste. *Claude* : relire chaque état sur Testnet, puis
   le bilan à la fermeture.
   **Ré-épinglée le 2026-10-20 10:42 UTC (GO Vincent)** sur `500daee72bf313452a4c6ddb9266bad044876519` (lot P1 de M3,
   parcours immédiat inchangé), même fenêtre (→ 2026-10-27 08:36:44 UTC), GO précédent archivé
   `go-2026-10-20-9ead07a7.json` ; avant 10:42 la provenance est `9ead07a7` (dont l'entrée BNB de 08:37), après
   `500daee7`. Relu : `campaign open`, `refused_permission`, BNB Long 0,199 protégé (stop 705,18, Target 811,12).
   **Mesure P1 sans remplissage, 10:43 – 10:44 UTC (GO Vincent)**, ETH achat limite GTC 1 850 × 0,006 (mid 2 377,75),
   stop attaché 1 750, verdict 0 (relu plat, aucun fill), journal `testnet/measure-p1-2026-10-20.jsonl` : marge
   réservée par l'ordre au carnet = 0,555 USDC de `withdrawable` (notionnel ÷ 20), `totalMarginUsed` inchangé, rendue à
   l'annulation ; l'enfant a son `oid` (parent + 1), il est **listé et `open` dès la pose**, avant tout fill (Stop
   Market reduce-only ; l'accusé dit `waitingForFill`), lisible sans rendre le marché indéterminé ; annuler le parent
   l'annule (même instant). Conséquence pour P2 : un enfant listé ne protège rien tant que le parent n'est pas relu
   entièrement rempli (outil corrigé, #1068).
   **Checkpoint Testnet sur `F` du 2026-10-21 13:08 UTC (GO Vincent, sept entrées de
   `docs/machine/CHECKPOINT-TESTNET-F-PREPARATION.md`)** : VPS `500daee7` → `35641282f82d82425bf35c48897fb43d0cc258cd`
   (arbre propre, unités identiques au dépôt, six services redémarrés) ; campagne **`validation-testnet-2026-10-21`
   OUVERTE** du 2026-10-21 13:08:00 au 2026-10-28 13:08:00 UTC (empreinte de 187 fichiers ; GO précédent archivé
   `go-2026-10-20-500daee7.json` ; retour arrière `/root/rollback-checkpoint-2026-10-21/`). Relu à 13:09 : porte de
   retrait `refused_permission`, `campaign open`, compte `0x2e50…6ba7` 54,04 USDC, aucune position, aucun ordre.
   Scénarios V1 – V13 du plan, aucun forcé ; protections des fills partiels et complets distinguées ; aucun repli
   automatique si l'épreuve du stop attaché échoue. *Vincent* : chaque Approve, Confirm, Cancel et geste. *Claude* :
   relire chaque état, provenance de chaque preuve (`35641282`). **Incident** : le jeton GitHub du VPS est refusé
   (expiré), `update.sh` n'a pu récupérer la cible ; il est apparu en clair dans un message d'erreur de la session
   (révocation : Vincent, à part). Le commit exact a été transporté par `git bundle` en SSH, avance rapide seulement,
   empreinte vérifiée. L'étape du GO a d'abord été refusée par le classifieur : état transitoire 13:01 – 13:08 UTC
   (code `35641282` sur disque, négociant chargé en `500daee7` sous l'ancien GO, compte à plat), disjoncteur armé par
   l'opérateur à 13:07 (entrées bloquées, sorties et protections permises), puis GO écrit, déblocage nommé, campagne
   ouverte sur le nouveau code.
   **Campagne ANNULÉE le 2026-10-27 (Vincent : « la campagne peut être annulée. Je n'ai rien pu tester de toute
   façon »)** : compte relu à plat sur l'API publique (51,880723 USDC, aucune position, aucun ordre) ; GO archivé
   `go-2026-10-21-35641282-cancelled-2026-10-27.json` — le négociant refuse tout ordre et ferme la campagne lui-même.
   Restent à faire sur autorisation de Vincent : arrêter `openinterests-momentum-trader` et retirer la clé de `/run`
   (écriture distante refusée par le classifieur). VPS toujours sur `35641282`.
   **Playbook et « Key level » (2026-10-27)** : refonte de la page d'une stratégie conçue en maquettes (dépôt des
   revues `39-playbook-rules-mockups`, v15 ; page Context → Setup → Entry → Plan, parcours continu), non construite
   sauf le choix automatique **« Key level »**, GO de construction de Vincent : #1093 (moteur, f51cc0e8) et #1094
   (Builder, main 762ebe38) — niveau franchi à la clôture, sinon le plus proche devant ; ordre de la stratégie conservé
   (option B) ; revue de couverture VALID corrigée par #1096 (03ba44e8) : un trou ou une période non couverte = « Unknown », aucune période jamais prouvée absente (aucune date de cotation indépendante) — mesure sur 45 marchés : 0 trou, 12 inconnus, tous des cotations récentes (7 sur 26 au-dessus de 5 M$) ; objection close par la revue (rejouée sur b7e85da3). **Limite produit conservée** : environ 27 % de l'échantillon (12 sur 45) ne peut pas utiliser le choix automatique ; la durée dépend du calendrier et de la couverture de la période précédente, ce n'est pas un délai général ; restriction du seul choix automatique, ni conclusion économique sur les marchés récents, ni changement de catalogue ou de règle ; 15 mutations ciblées tuées (155 au chemin d'ordre). **Non déployé.** Hors lot : notification
   avec bouton des plans préparables, accès mobile hors Wi‑Fi (en attente, décision Vincent).
   **Statut au 2026-10-21.** *Swing* : aucune PR ni branche ouverte ; restent ouverts les parcours jamais exercés sur
   le compte, campagne V1 – V7 du plan (Move stop, Move Target, Reduce, Close par Vincent, sortie par la thèse,
   entrée 1H, sortie à la Target), sous le GO de campagne de Vincent par `/checkpoint`, et, côté unité de temps, le sort de Momentum dans le Builder. *Entrée préparée (M3)* : **construite et intégrée, non
   déployée** — P1 – P3 (#1069 – #1085), P4 les surfaces validées par Vincent en UX-P (#1087, 2026-10-21), et
   l'extension de la révision 4, les niveaux identifiables : N2 le moteur (#1088), N3 – N4 le Builder, les mots, le
   graphique et les preuves de bout en bout, validés par Vincent sur f82aed3c (#1089, main 04aea140). Catalogue de
   mutations réancré (1 113, dont 140 du chemin d'ordre ; `check_anchors()` vide). Restent, chacun derrière un GO de
   Vincent : le déploiement Testnet et les scénarios V8 – V13 par `/checkpoint`, la campagne complète de mutations
   sur la machine éphémère, puis le dossier (§7 du plan). Ligne d'arrêt 2026-11-10, sa règle inchangée
   (l'extension retirée la première si elle est atteinte, jusqu'à une décision de Vincent). Préparation du checkpoint
   Testnet sur `F` : `docs/machine/CHECKPOINT-TESTNET-F-PREPARATION.md` — le négociant a changé depuis `E`, aucune
   preuve de `E` ne se reporte (V5, exercé sur `500daee7`, se rejoue).

**Après la qualification (Vincent, 2026-10-21) :** un nettoyage du dépôt et de sa documentation, à cadrer
séparément — `research` et `momentum_breakout` ne décrivent plus le produit ; distinguer le code actif à renommer,
le code abandonné à supprimer (usages et dépendances vérifiés) et les documents historiques à garder comme archives
ou preuves. Rien n'est supprimé ni réorganisé avant ce cadrage.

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
sans revenir pour un choix ordinaire, et construit le chantier unité de temps dans les bornes de
son mandat. **Fable** a cadré l'éditeur (2026-10-07), l'unité de temps (2026-10-17) et l'expérience du swing trader (2026-10-17, mandat ratifié le jour même) et sort de ces boucles : aucune revue Fable systématique sur les corrections ordinaires du chantier. **ChatGPT (SOL6, Astra)** : revue en lecture seule sur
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
*Sources : mandat en cours `docs/machine/TIMEFRAME-CONFIGURATION-ENTRY-MANDATE.md`
· mandat Momentum `docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`
· mandat de l'éditeur de stratégies `docs/machine/STRATEGY-EDITOR-MANDATE.md`
· cadrage des niveaux clés `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
· fondations conservées `docs/machine/MVP2-SPECIALIST-CONTRACT.md`,
`MVP2-T2-MANDATE.md`, `MVP2-T3-CONVERSATIONAL-CREATION-MANDATE.md`,
`docs/machine/MVP1-PAPER-CONTRACT.md` · contrat de livraison
`docs/LIVRAISON.md` · contrat de capital `docs/CONTRAT-CAPITAL.md` ·
architecture `docs/MACHINE-V2.md` · dossiers de preuve sous `docs/machine/`
· photographie historique `docs/ETAT.md` (2026-08-31, non tenue à jour).*
