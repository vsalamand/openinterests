# Processus de trading manuel — mandat exécutable du builder (Opus) — RATIFIÉ par Vincent le 2026-11-01 (révision 5, précisée le même jour : l'UX validée avant la construction des interfaces, §0quater)

*Rédigé par Fable le 2026-11-01 à partir du cadrage `RECAP.md` (même dossier) ; révision 2 après la revue
indépendante (`REVIEW-1.md`) : trois objections fermées, lot 2b « prix assistés » ajouté, budget révisé ; révision 3 : Stop assisté (niveau clé, pivot de swing, prix tapé)
sur demande de Vincent, lot 2b et budget revus ; révision 4 : Markets en lectures et page de l'asset en trois volets (RECAP § 7,
A8–A11), lot 5, budget revu ; révision 5 : base `main` 512cc276 (Builder clos et déployé, requête signée à 30 s), écarts
décrits depuis cette base, dépendances, état opérationnel et budget revus (RECAP annexes A et B). Devient autorité par la
ratification de Vincent, puis par une PR documentaire sous `docs/machine/MANUAL-TRADE-PROCESS-MANDATE.md`
(copie unique faisant autorité). Autorité de livraison `docs/LIVRAISON.md` ; capital `docs/CONTRAT-CAPITAL.md` ;
pilotage `docs/PILOTAGE.md`. Code, commits et textes d'interface en anglais. Faits du code revérifiés sur `main`
512cc276 (annexes A et B du RECAP).*

## 0 · Le résultat attendu

Dans les mots de la promesse : *« définir et suivre facilement son processus de bout en bout, du repérage des
opportunités à l'exécution des trades, avec une gestion du risque intégrée à chaque étape »*. Le livrable complet :

```
Markets (tous les assets, par open interest) → filtres Context facultatifs → page de l'asset
→ Long/Short · Market/Limit · Entry · Stop · Target → Approve → Confirm → ordre ou position
→ Move stop · Move Target · Reduce · Close → fermeture → Journal « Manual »
```

sur les pages, les blocs et les feuilles existants, sans page nouvelle hors l'adresse par asset, sans volet, sans
tuile, sans refonte. Un trader trouve un asset, prépare ses prix, comprend son risque et confirme son ordre sans
être accompagné dans l'interface.

## 0bis · Conditions de construction (priment sur toute ligne contraire)

1. **Décisions portées par la ratification** : le contrat du §1 et les arbitrages A1–A11 du RECAP §4, tels que
   recommandés, sauf mention contraire de Vincent.
2. **Maquettes avant la construction des interfaces** (précision de Vincent du 2026-11-01, §0quater). Opus conçoit
   lui-même les maquettes des **parcours complets** (RECAP § 7.5 : Markets et ses lectures, filtres, page d'asset vide,
   Long Limit, Short Market, prix assistés, remplissage partiel, suivi, Journal), **téléphone (400 px) et ordinateur
   (1 280 px)**, **à partir de l'UX en service et des références validées**, avec les chiffres **calculés** par les
   fonctions du produit sur une scène de test ; les maquettes GPT du 2026-09-29 ne sont ni reprises ni citées. Il les
   présente avec son auto-revue (`revue-produit-ux`) et **attend l'accord de Vincent avant de développer toute
   interface concernée** : Markets, page de l'asset, préparation du trade, filtres, messages et nouvelles
   interactions (lots 0, 2, 2b, 3, 4 et 5 pour leur part visible). Les prototypes nécessaires aux maquettes se
   réalisent sur une **scène isolée**, jamais sur les pages du produit. Le moteur, les contrats et les tests
   indépendants des choix UX avancent en parallèle (lot 1 ; la mesure A5 et la passe de faits du lot 3 ; la fonction
   pure des prix assistés du lot 2b ; les métriques de capture du lot 5).
3. **Rien de silencieux.** Aucun repli de risque, aucune fraction cachée, aucune stratégie fictive ; une donnée
   illisible est un placeholder flou, jamais « — not read », jamais $0 ; `UNKNOWN` n'est jamais `FLAT` ; aucun
   texte explicatif dans l'interface ; tout champ ajouté sert une décision.
4. **Protections préservées, sans exception** : fiche scellée à 23 champs (plus `order`, `tif`) ; un `cloid`, un
   envoi ; un trade par marché ; marge isolée ; disjoncteur ; GO avant tout envoi ; refus des retraits ; stop posé dès
   le premier remplissage, nouveau stop accepté avant l'ancien annulé ; Target reposée au plus une fois ;
   reliquat annulé à toute sortie dans le même cycle ; cotation fraîche figée à Confirm. Les retirer d'un test est
   un STOP.
5. **Règle commune.** La règle d'admissibilité à deux branches (§1.1) vaut pour toutes les stratégies et le manuel,
   sans exception ajoutée pour faire passer un test.
6. **Construction et déploiement sont distincts.** La campagne `qualification-testnet-2026-10-30` court jusqu'au
   2026-11-06 10:06 UTC ; `trader.py`, `profile.py`, `trade_view.py`, `web_decide.py`, `telegram.py`, `testnet.py`
   entrent dans l'empreinte du GO : rien n'est déployé avant la fin de la campagne et un GO de Vincent avec
   ré-épinglage. Les lots se construisent et se prouvent sur ce Mac et en CI ; les écrans réels se montrent sur la
   scène de test (`tests/journey_scene.py`, étendue au manuel) et sur une instance locale.
7. **Preuves dues** : chaque critère du §7 est un test qui tombe sans le changement, livré avec le lot qu'il
   prouve ; tout défaut corrigé devient un test avant d'être corrigé ; les lots qui touchent le chemin d'ordre (1, 2)
   ajoutent les mutations ciblées du défaut tuées (`docs/LIVRAISON.md`, niveau Testnet) ; le vrai enregistrement
   manuel traverse jusqu'à la doublure d'échange (`tests/momentum_testnet_double.py`) **sans changer d'identité ni
   de paramètres**, pour les quatre combinaisons, sur le modèle de `tests/test_engine_record_end_to_end.py`.
8. **Permissions — Opus peut, sans revenir** : choisir l'implémentation (rendu à la demande de la page d'asset,
   format et emplacement des faits par marché, format de l'enregistrement manuel dans le schéma existant,
   découpage des PR) ; créer des branches, pousser, ouvrir et merger des PR sous `docs/LIVRAISON.md` (résultat ·
   risque · preuve ; CI verte ; aucune exclusion touchée ; un refus de merge par le classifieur se respecte mot pour
   mot) ; lancer le produit sur ce Mac et les scènes de test ; réaliser sur une scène isolée les prototypes des
   maquettes ; après l'accord UX-M1, construire les interfaces sans revenir ; déposer maquettes, captures et auto-revues dans
   `openinterests-reviews/43-manual-trade-process/` (poussées sur `main`) ; corriger les défauts ordinaires sans
   nouvelle revue ; faire les choix ordinaires de forme dans la grammaire validée ; tenir `docs/PILOTAGE.md` à
   jour à chaque lot.
9. **Permissions — Opus ne peut pas** : pousser sur `main` sans PR ; déployer sur le VPS ou redémarrer un service
   hors d'un GO de Vincent ; activer, désactiver ou archiver une stratégie ; toute opération Testnet ou Mainnet,
   clé, secret, capital ; envoyer un message Telegram réel ; ajouter une source externe ; ajouter un paramètre de
   risque, un override sur le trade, une durée arbitraire, une fin d'ordre non listée au §1.4 ; modifier le Builder,
   le moteur des stratégies ou la carte Telegram des recommandations au-delà du lot 0 ; figer une référence visible
   (`VALIDATED.json`, `tests/fixtures/strategies/`, `tests/fixtures/ux/`) avant la validation visuelle de Vincent ;
   changer le périmètre, le budget, le risque ou l'autorité de ce mandat ; une PR `deploy/` se merge après
   ratification de Vincent seulement.
10. **Escalade anticipée, seuls motifs** : un fait du code qui contredit ce mandat (fichier et ligne, proposition,
    attente) ; la passe de faits mesurée qui ne tient pas avant le rendu suivant (A5 : coût mesuré et fenêtres à
    écarter, Vincent décide) ; une forme de Hyperliquid qui n'autorise pas « nouveau accepté avant l'ancien annulé » ;
    la ligne d'arrêt du §6.
11. **Les seuls checkpoints de Vincent** : la ratification du démarrage ; **UX-M1** (maquettes des parcours complets,
    téléphone et ordinateur, auto-revue jointe, **avant toute construction d'interface**) ; **UX-M2** (vrais écrans sur scène de test, téléphone puis 1 280 px, validation groupée, puis épinglage
    des références) ; le **GO Testnet** de déploiement après la campagne. Aucune validation intermédiaire, aucun
    processus nouveau, aucun arbitrage économique demandé.

## 0ter · Ratification et relais (2026-11-01)

**Ratifié par Vincent le 2026-11-01** : « Je ratifie la révision 5 du mandat « Processus de trading manuel », datée du
1er novembre 2026, fondée sur main 512cc276 : contrat du §1, onze arbitrages du RECAP et budget du §6, avec la ligne
d'arrêt au jour 28 telle que définie dans le mandat. » Cadrage et arbitrages : `openinterests-reviews/43-manual-trade-process/`
(b293ddb : `RECAP.md` révision 5, `REVIEW-1.md`, captures pump.fun) ; page https://claude.ai/artifact/5GyzDbcnkx6ipAPJ3iTrSH (v8).

**Ce que la ratification autorise** (mots de Vincent) : la construction, les tests et mutations prévus, les corrections
ordinaires, les push, les PR et les merges dans les limites de ce mandat et de `docs/LIVRAISON.md` ; pas de retour
systématique pour chaque PR ou correction. Opus conçoit les maquettes à partir de l'UX actuelle et des références
observées ; Vincent valide les maquettes (UX-M1) **avant la construction des interfaces**, puis les vrais écrans en une
validation groupée (UX-M2) avant que les changements visibles ne soient servis (précisé le 2026-11-01, §0quater). Retour vers Vincent **uniquement** aux checkpoints prévus (§5), pour un changement matériel de
contrat, de risque, d'autorité ou de budget, ou à une condition d'arrêt (§0bis, §6).

**Ce qu'elle ne couvre pas** : aucun déploiement, redémarrage de service, changement de campagne, activation de
stratégie, clé, capital ou opération sur compte. Le déploiement et la qualification Testnet gardent leur GO distinct.

**Relais à Opus.** Base `main` 512cc276 ; lot 1 dès maintenant (§2, §3) ; maquettes des parcours complets de tous les
lots à interface (RECAP § 7.5, sept parcours, 400 et 1 280 px, auto-revue de product designer jointe) présentées à
UX-M1 avant de construire Markets, la page de l'asset, la préparation, les filtres et les nouvelles interactions (§0quater) ; mesure du coût de la passe de faits (A5, critères Spot compris) avant le lot 3 ;
captures et auto-revues dans le dossier 43 ; Fable hors boucle sauf revue demandée.

## 0quater · Précision de Vincent (2026-11-01, après le relais) : l'UX validée avant la construction

**Mots de Vincent** : « je veux valider l'UX avant la construction des interfaces, pas seulement avant leur intégration.
Présente les maquettes des parcours complets sur téléphone et ordinateur, avec ton auto-revue produit/UX. Attends mon
accord avant de développer les interfaces concernées : Markets, page de l'asset, préparation du trade, filtres et
nouvelles interactions. Les prototypes nécessaires aux maquettes peuvent être réalisés sur une scène isolée. Le moteur,
les contrats et les tests indépendants des choix UX peuvent avancer en parallèle dans le périmètre autorisé. Après ma
validation des maquettes, construis les interfaces en autonomie, puis présente les vrais écrans en une validation
groupée. » Cette précision **n'ajoute aucun GO** de déploiement ni d'opération sur compte, et ne change ni le contrat,
ni le budget, ni la ligne d'arrêt.

**Ce qui change** : UX-M1 précède la **construction** (et plus seulement l'intégration) de toute interface — le lot 0
compris, qui n'est plus « sans écran nouveau » : Markets et le menu du compte attendent l'accord. **Ce qui avance sans
attendre** : le lot 1 (contrat, sans écran), la mesure A5 et la passe de faits du lot 3, la fonction pure des prix
assistés du lot 2b, les métriques de capture du lot 5, chacun avec ses tests ; les prototypes des maquettes, sur une
scène isolée. **Après l'accord** : construction autonome des interfaces dans la grammaire validée, puis UX-M2, une
validation groupée des vrais écrans, puis l'épinglage des références.

## 1 · Le contrat qui borne le code

### 1.1 Identité et admissibilité
- Un trade manuel = un enregistrement du schéma `strategy-recommendation/1` écrit par le geste de l'utilisateur,
  `origin: "manual"`, **sans `strategy`**, numéro d'approbation pris à la création, page `/trade/<n>`.
- `admissible(root, plan)` remplace `activations.not_in_service(root, strategy_of(plan))` aux **trois** points qui
  l'appellent : l'envoi (`trader.py:618`), le service d'approbation avant Confirm (`l4/service.py:364`, lu par
  `web_decide.py:360` et `service.py:354, 499`) et **la fin d'une limite au repos** (`_resting_end_reason`,
  `trader.py:1063`) : recommandation → sa version en service (inchangé, mêmes mots) ; manuel → admissible tant que
  l'enregistrement existe et n'est pas révoqué ; sinon « this manual trade was cancelled ». Aucune entrée dans le
  registre d'activation.
- L'objectif de la fiche scellée nomme « manual <id> · page … ». Un manuel est reconnu par les **mêmes prédicats que
  ses lecteurs** — `is_recommendation` (sur `strategy_id`) et `rec_id_of` (sur l'objectif), ou une paire équivalente
  appliquée à chacun des neuf lecteurs : `recommendations_telegram.py`, `recommendations.py`,
  `momentum_breakout/prepared.py`, `trader.py` (dont la garde de révocation, `:1037`), `pages.py`, `quotes.py`,
  `web_decide.py`, `l4/service.py`, `l4/rendering.py`. Un manuel n'est jamais proposé par le Notifier, jamais listé
  dans la liste Telegram, jamais compté parmi les recommandations émises ni « Not taken ».

### 1.2 Risque et taille (A1)
- `profile.budget` : pour un manuel, le **budget de dimensionnement** = `max_usd(profile.risk)`, `source: "max"`,
  basis « max $X per trade » ou « max N % of $A » ; aucune fraction. Sans capital alloué, sans max, Profil non daté :
  aucun chiffre, aucun ordre, refus existants. Re-lu à Confirm et à l'envoi (`plan_of(at_send=True)`).
- Taille `testnet.size_at` (budget ÷ |entrée − stop|, plafond au capital alloué, pas du contrat, minimum 10 $) ;
  levier `margin.choose`. La ligne Risk affiche le **risque effectif**, `quantité × |entrée − stop|`, comme aujourd'hui
  (`trade_view.py:353-355`, « at most » pour un Market), sans mot ajouté ; la base n'est nommée que là où
  `profile.share_text` la nomme déjà. Graphique, bloc Trade, Confirm et ordre lisent la même quantité et les mêmes
  prix. « At the stops after » et « Usable » inchangés. Preuve : capital 500 $, max 5 $, entrée 100, stop 99,99 → 5
  unités, Risk 0,05 $ sur la page, la cotation et l'ordre reçu par la doublure.

### 1.3 Les trois prix et le côté
- Side : Long par défaut, Short par un contrôle en tête du bloc Trade ; la pastille de l'en-tête suit ; les grands
  boutons lisent « Market buy · Limit buy » ou « Market sell · Limit sell ».
- Entry Market : l'entrée immédiate existante (IOC, plafond 1 % du prix, « ≤ $X » / « ≥ $X »). Entry Limit : prix
  tapé dans la feuille existante (`_entry_sheet` : Entry old → new, Risk, Size, RR ; Use applique, Keep n'écrit
  rien), **Gtc au prix exact** ; une limite qui croise le prix est acceptée (A3).
- Entry Limit assistée (lot 2b) : le menu existant des limites (`entry_options`, `_option_figures`, `_entry_view`,
  `entry_choice`) calculé **sans document**, par une fonction sœur de `entry_options.compute` aux ancres explicites :
  unité = celle du graphique parmi 1H, 4H, 1D (A7 ; 15M et 1W → « not available on this unit ») ; Fib 38,2 · 50 ·
  61,8 % depuis le dernier pivot de swing confirmé sur l'unité (Williams, 2 bougies de chaque côté ; creux pour un
  Long, sommet pour un Short) et l'extrême opposé des bougies closes depuis, `words` « Fib 50 % · 4H · 3.10 → 3.60 » ;
  EMA 20 · 50 · 200 sur l'unité, tout l'historique lu, « EMA 50 · 4H » ; Nearest support / resistance (R5, `levels.
  key_references` avec `setup_unit` = l'unité), nommé par son origine ; niveaux de période Open, Previous high,
  Previous low des périodes plus longues que l'unité (`levels.matrix`), listés seulement s'ils sont admissibles, par
  proximité, « Weekly · Previous low ». Calcul sur bougies closes à la dernière clôture de l'unité, recalculé à chaque
  clôture tant que rien n'est confirmé, gelé à Confirm (règle de fraîcheur existante). Chaque sélection actualise
  ensemble Entry, graphique, RR, taille, levier, risque ; **Stop et Target manuels conservés** (`chosen` garde une
  Target en prix : test explicite) ; le prix confirmé est le prix envoyé ; référence indisponible → grisée avec sa raison
  (`unknown`) ; Long et Short ; le prix tapé reste possible à côté. **Changement d'unité du graphique** (revue de la révision 2, IMPORTANT) : l'unité affichée pilote seulement les options
  proposées ; un prix déjà appliqué **garde sa valeur et son origine** (« EMA 50 · 4H » reste tel quel quand on lit le
  graphique 1H) ; seul le choix d'une nouvelle option remplace l'entrée. Le recalcul à chaque clôture se fait sur
  l'unité d'origine de l'option, pas sur l'unité affichée.
  L'entrée appliquée porte son unité d'origine (`words`) ; le menu, lui, suit `chart.switch_bar`.
- Stop : prix tapé dans la même feuille (Stop old → new, Risk, Size, RR) **ou niveau choisi dans le menu assisté du
  lot 2b**, même fonction sœur, même unité (A7) : pivot de swing = dernier creux (Long) ou sommet (Short) confirmé sur
  l'unité (`pivot4h._pivots`, `PIVOT_SIDE = 2`), « Swing low · 4H · 3.02 » ; niveau clé = Nearest support / resistance
  (`levels.key_references`) nommé par son origine, niveaux de période Previous low / Previous high / Open des périodes
  plus longues que l'unité (`levels.matrix`), « Weekly · Previous low » ; stop proposé = le niveau moins (Long) ou plus
  (Short) **un pas de prix** (`testnet.stop_price`, convention « one price step under C ») ; admissibles seulement du
  bon côté de l'entrée, par proximité ; les autres grisés avec leur raison. Une sélection actualise ensemble Stop,
  graphique, Risk, Size, RR, levier ; **Entry et Target intacts** (test explicite). Recalcul à chaque clôture de
  l'unité tant que rien n'est confirmé, gelé à Confirm. Refus (tapé ou choisi) : mauvais côté de l'entrée ; taille
  impossible.
- Target : prix tapé, même feuille (Target old → new, RR). Refus : mauvais côté de l'entrée. Target = niveau de prix (`kind: "price"`), **fixe quand l'entrée change** ;
  aucune Target en R.
- Les prix appliqués sont ceux du graphique (lignes Entry, Stop, Target déplacées au geste, comme `oiPlanEntry`)
  et des calculs (RR, Risk, Size, Leverage au prix affiché) ; Confirm fige la cotation. Approve désactivé sans
  stop ou sans Target, motif court.

### 1.4 Fins d'un ordre manuel et reliquat (A2) — la liste fermée
- Préparation : Cancel ; Confirm.
- Market (IOC) : rempli, partiel ou sans correspondance ; reliquat mort à l'exchange ; part remplie protégée.
- Limit (Gtc) : Cancel ; **Target ou stop atteint avant le remplissage** (`_contract_end`, l'enregistrement porte
  `ends: {contract: true, fails: []}`) ; GO terminé ; Profil ne donnant plus la taille scellée ; remplissage complet.
  **Aucune fin de temps.** Ligne « Cancelled if · Target or stop first ».
- Reliquat : mêmes fins ; toute sortie l'annule dans le même cycle ; part remplie protégée (stop à sa taille,
  vente à la Target) ; « Rest cancelled if » ; « Cancel the rest » ; R figé à la fin de l'entrée.
- Jamais : un filtre de Markets, un signal, une version, une invalidation de Setup.
- **Deux validités distinctes** (revue 1, objection 3 ; **réalisées sur 512cc276**). `not_after` de la fiche = la
  **validité de l'autorisation d'envoi** (`_ordre_de_la_fiche`, `approved_order.py:117-132`) ; la requête signée expire
  `min(now + 30 s, not_after)` (`SIGNED_REQUEST_WINDOW_MS`, `expiration_signee`, `approved_order.py:93, :135, :279`,
  #1136, `tests/test_signed_request_expiry.py`) : expiration de la **requête**, jamais durée de l'ordre ; pour un manuel,
  `not_after` = la marque « sans fin » 2100 (`NO_END_MS`) de toute version en forme du contrat, jamais dite : pour un manuel, la fenêtre existante entre Confirm et l'envoi par le négociant, celle du parcours
  immédiat, citée dans le test. La **vie de l'ordre au carnet** est la liste ci-dessus : `_resting_end_reason` ne relit
  pas `not_after` pour un plan `contract` (`trader.py:1047`, #1130) : le manuel est enregistré en forme du contrat
  (`ends: {contract: true, fails: []}`), **aucune branche nouvelle** ; « Cancelled if · Target or stop first » vient de
  `cancelled_if` tel quel ; aucune « Valid until » (`tests/test_no_end_marker.py` étendu au manuel).
- **Arrêt du négociant**, contrôlé ou non : rien n'est annulé par une absence ; l'ordre et son stop attaché
  (`normalTpsl`, `approved_order.py`) restent au carnet ; au redémarrage l'état est relu et les fins jugées à nouveau
  (scénario V12). **GO terminé** : l'annulation est envoyée par un négociant en marche, écrite une fois
  (`entry_cancel`), renvoyée au plus une fois par minute, **établie seulement à la lecture terminale** ; la page dit
  « cancelling » avant, « Cancelled » après (existant). Preuves : arrêt pendant le repos → aucune annulation, reprise à
  l'identique, stop attaché relu ; GO terminé → annulation envoyée, « Cancelled » seulement après lecture terminale ;
  une limite manuelle au repos survit à trois cycles pendant lesquels des versions de stratégie changent ; un reliquat
  manuel de même ; non-régression : une version retirée du service annule toujours sa limite au repos.

### 1.5 Markets et filtres
- Markets liste **tous les marchés de la dernière capture** dans sa lecture par défaut « All markets · Open interest »
  (§ 1.7 pour les autres lectures), lignes compactes existantes, clé de tri existante
  (OI en dollars décroissant, sans OI en dernier, puis nom) ; une ligne porte l'état de son asset dans l'espace de la
  sous-ligne : rien (vide) ; « Manual · Long/Short » (préparation) ; « Limit $X » (ordre au carnet, existant) ;
  « Long · #n » / « Short · #n » (position). Plans de stratégie et section Watching retirés (A4).
- Clic : asset vide ou en préparation → sa page ; ordre au carnet ou position → `/trade/<n>` du trade (le suivi).
- Filtres : les critères de **Context** du Builder, mêmes libellés, comparaisons, paramètres (longueurs nommées),
  fenêtres (`document.TIMEFRAMES`) et unités, évalués par **les mêmes fonctions** (`strategies/evaluate.py`) sur
  une **passe horaire de faits par marché** ; combinables (ET) ; facultatifs ; aucune recherche nommée ni enregistrée ;
  les filtres appartiennent à leur lecture et sont retenus avec elle par le navigateur (§ 1.7, A8), jamais un fichier
  serveur. Un marché dont un fait n'est pas lu n'est ni inclus ni
  exclu : compté « n not read » en pied de liste. Les critères « Not available » du Builder le restent.
- Instant des faits : les critères issus de la capture (Funding now, Open interest 1h/4h/24h/72h, Volume 24h)
  lisent la dernière capture (5 min) ; les critères sur bougies (Trend, EMA against EMA, RSI, ADX, Price change,
  Range width, Volume 1h/4h/7d, Volume change, Funding 24h avg, Strength, Key level) lisent la dernière clôture 1h ;
  la page connaît l'instant de chaque fait. Les critères **Spot CVD** et **Spot volume change** (lot C du Builder,
  #1129) lisent Binance spot par marché (`strategies/binance.py`) : un marché sans paire dans la liste versionnée est
  « not read » ; leur coût (une lecture Binance par marché et par passe) entre dans la mesure A5.
- Coût (A5) : mesuré sur ce Mac contre l'archive **avant** le lot 3 ; rapport si la passe ne tient pas avant le rendu
  suivant sur le VPS.

### 1.6 Navigation, suivi, Journal, Telegram
- `ui.TABS` = Markets, Positions, Journal, Performance ; menu du compte = Capital and risk, Notifications,
  **Playbook** (`/strategies/`, page, versions, historique conservés).
- Après le fill : carte de position et gestes existants, sans ajout. Journal : « Close long · <motif> · Manual »,
  durée, net, R net ; puce « Manual » ; Performance : groupe « Manual » sans version.
- Telegram : aucune carte de proposition manuelle ; messages d'ordre, remplissage, protection, alerte, clôture
  inchangés, « Manual » à la place du nom de stratégie.

### 1.7 Lectures de Markets et page de l'asset en trois volets (révision 4, RECAP § 7)
- Une **lecture** = source · métrique · sens · filtres ; source = « All markets » seule (une source « opportunités
  d'une stratégie » est hors périmètre, le modèle la laisse possible) ; métriques, liste fermée, toutes lues dans la
  dernière capture (`capture.FIELDS`, `PREV_DAY`, `value_at`) : Open interest, OI change 24h, 24h volume, Volume
  change 24h (volume glissant maintenant ÷ celui de la capture d'il y a 24 h − 1), Funding, Price change 24h ; sens
  highest / lowest. En-tête explicite dans les mots du produit (« Volume change · 24h · highest · Funding < 0 »).
- **Une à trois lectures** ; « All markets · Open interest » toujours présente et non retirable ; les autres montrent
  leur **top 50** et le compte total (A9). Réglage par une feuille Review → Use / Keep sur l'en-tête : métrique, sens,
  puces de filtres du lot 3 ; « + lecture » ; retrait depuis la feuille. Aucun nom, aucun enregistrement. **Use applique,
  Keep n'écrit rien** (gestes existants, leur sens conservé) ; retirer un filtre se fait sur sa puce, il n'existe **aucun
  « Clear »** : pump.fun en a un, nous ne l'ajoutons pas.
- **Mémoire** : `localStorage` seulement (clé unique, comme « oi-preview-coins »), lue au rendu ; sans mémoire, la
  disposition par défaut ; rien côté serveur ; téléphone et ordinateur ne se synchronisent pas (exclusion).
- Même asset dans plusieurs lectures : même ligne, même état (une seule source), même adresse ; l'instant de la
  capture dit une fois en tête de page ; « n not read » par lecture. Search garde le champ de recherche par nom et
  perd sa liste par volume (devenue une lecture).
- **Téléphone** : une lecture visible, sélecteur en tête ; retour depuis une page d'asset : lecture, filtres et
  défilement retrouvés.
- **Page de l'asset, ≥ 1 280 px, trois volets** (A10) : gauche = la lecture d'origine (`?from=<index>`, défaut : la
  première), composant de ligne de Markets, asset courant marqué ; centre = en-tête, barre d'unités, **graphique
  dominant** (hauteur alignée sur le volet Trade au-dessus du pli, Opus propose), puis Positioning, le suivi (ordre,
  remplissages, position, gestes) et, pour un plan de stratégie, Why / Conditions ; droite = bloc Trade validé, collant,
  puis carte de l'ordre / de la position après confirmation. Entre 900 et 1 279 px : les deux volets existants. Téléphone :
  ordre validé inchangé. **Chaque préparation appartient à son asset** : changer d'asset depuis le volet gauche ne
  transfère aucun prix (l'enregistrement manuel est par asset, § 1.1) ; test et mutation ciblée.

## 2 · Les lots, leur contenu minimal, leurs exclusions

**Lot 0 · Navigation et Markets complet** — `ui.py`, `pages.py` (rendus, hors empreinte)
- Playbook dans le menu du compte, quatre onglets ; Markets = **composant de colonne** (en-tête de lecture, lignes,
  états) avec la seule lecture par défaut « All markets · Open interest », clic vers la page ou le suivi ; plans et
  Watching retirés ; Search réduit au nom ; 21 références ré-épinglées (comme #1099) — **épinglage après
  UX-M2 seulement** ; d'ici là, bloc `candidate` dans les manifestes, jamais mergé avec un candidat en attente.
- **Construit après l'accord UX-M1** (§0quater) : ses écrans font partie des maquettes des parcours complets.
- Exclu : filtres (lot 3), page d'asset (lot 2), lectures multiples et leur mémoire (lot 5).

**Lot 1 · Le contrat du manuel dans le circuit** — `recommendations.py`, `recommendations_telegram.py`,
`activations.py`, `momentum_breakout/profile.py`, `trader.py`, `trades.py` (Journal), leurs tests
- Enregistrement manuel (création, révocation, numéro) ; `admissible` à deux branches ; `budget` manuel ; fiche
  scellée « manual <id> » ; fins du §1.4 (`ends: contract` posé à la création, aucune `not_after` de temps — forme
  du champ scellé au choix d'Opus, dite dans le test) ; Journal et Performance « Manual » ; Notifier aveugle au manuel.
- Preuve de bout en bout sur la doublure pour les quatre combinaisons, remplissage partiel compris ; le cas de la
  revue (Risk 0,05 $) ; les preuves de repos, d'arrêt et de GO terminé du §1.4 ; mutations ciblées : « un manuel envoyé
  sans Profil », « un manuel envoyé après révocation », « la fraction d'une stratégie appliquée à un manuel », « un
  manuel au repos annulé par la règle des versions », « `not_after` relu comme fin d'un manuel au repos », « un
  reliquat non annulé à la sortie », « une Target en R recalculée sur un manuel ».
- Exclu : tout écran.

- **Base 512cc276** : la forme du contrat, ses fins et sa marque sans fin existent et sont déployées (#1120 – #1136) ;
  le lot 1 **réutilise** `ends: {contract: true, fails: []}`, `endless`, `cancelled_if`, `_contract_end` et la requête
  signée à 30 s ; retirés du lot : la branche de fin de temps et la suppression de « Valid until » (faites). Restent :
  l'identité manuelle aux trois points et dans les neuf lecteurs, le budget = max du Profil, la fiche scellée, les
  preuves et mutations.

**Lot 2 · La page de l'asset et ses gestes** — `web_decide.py`, `trade_view.py`, `web.py`, `market.py`, `chart.py`,
`scripts/machine/dashboard_server.py`, scène de test
- Adresse par asset rendue à la demande ; côté ; Market buy · Limit buy ; feuilles Entry/Stop/Target réutilisées ;
  lignes du graphique au geste ; Approve désactivé sans prix ; Approve → Confirm existants ; renvoi vers le suivi
  d'un asset occupé ; « Cancelled if », « Rest cancelled if », « Cancel the rest » (existants) ; scène de test
  étendue (un Long Limit, un Short Market, un remplissage partiel manuel) ; **trois volets à partir de 1 280 px**
  (§ 1.7) : volet gauche nourri par `from` avec le composant du lot 0, graphique dominant, Trade collant ; deux volets
  entre 900 et 1 279 px ; téléphone inchangé ; une préparation par asset (mutation : « les prix de SOL rendus sur la
  page de BTC »).
- **UX-M1 avant construction** (maquettes), **UX-M2** sur les vrais écrans de la scène ; mutations ciblées : « un
  prix appliqué différent du prix envoyé », « la Target déplacée par un changement d'entrée », « Keep qui écrit ».
- Exclu : Telegram (lot 4), filtres (lot 3), tout geste nouveau, les prix assistés (lot 2b).

**Lot 2b · Les prix assistés sans stratégie (Entry Limit et Stop)** — `strategies/entry_options.py` (fonction sœur, pure),
`web_decide.py`, `trade_view.py`, `market.py` (ligne nommée sur le graphique), scène de test
- La fonction sans document du §1.3 ; le menu existant branché sur elle pour un manuel ; chaque option nomme son unité
  et ses ancres ; recalcul à chaque clôture de l'unité tant que rien n'est confirmé ; Stop et Target manuels conservés
  par une sélection d'Entry ; Long et Short ; références indisponibles grisées avec leur raison.
- Le même menu pour le **Stop** (révision 3) : pivot de swing, niveaux clés et de période, un pas de prix au-delà, du bon
  côté de l'entrée seulement ; une sélection actualise Stop, graphique, Risk, Size, RR, levier et laisse Entry et Target
  intacts ; le prix tapé reste possible à côté.
- Preuves : pour chaque option, le prix égale la définition recalculée depuis les bougies de la scène ; une sélection
  actualise Entry, graphique, RR, taille, levier, risque ensemble et ne touche ni le stop ni la Target ; le prix
  confirmé est le prix envoyé (doublure) ; 15M et 1W → « not available on this unit » ; **Stop** : pour chaque niveau,
  le stop proposé égale le niveau ± un pas de prix recalculé depuis les bougies de la scène ; un niveau du mauvais côté
  de l'entrée est grisé ; une sélection de stop actualise Risk, Size, RR, levier et laisse Entry et Target intacts ; le
  stop confirmé est le stop envoyé (ordre attaché, doublure) ; mutations ciblées : « une option calculée sur une autre
  unité que celle du graphique », « une Target manuelle remplacée par la sélection », « un stop assisté accepté du
  mauvais côté de l'entrée », « un stop assisté posé sur le niveau sans le pas de prix », « une entrée appliquée
  recalculée au changement d'unité du graphique ». Preuve ajoutée : « EMA 50 · 4H » appliquée, graphique passé en 1H,
  Entry, origine, RR, taille, risque inchangés et le menu propose les options 1H ; retour en 4H, rien ne bouge.
- Maquettes présentées avec celles du lot 2 (UX-M1) ; la fonction pure avance avant, le menu et ses écrans après
  l'accord ; vrais écrans à UX-M2.
- Exclu : un sélecteur d'unité propre au menu, des niveaux hors `levels.matrix`, un Fib sur un pivot choisi à la main.

**Lot 3 · Les filtres de Markets** — `strategies/` (passe de faits : nouveau module, hors empreinte), `ui.py`,
`pages.py`, `dashboard_server.py` si filtrage côté serveur
- Mesure du coût d'abord (rapport dans le dossier 43) ; passe horaire de faits par marché avec les évaluateurs
  existants ; barre de filtres (puces, feuille de réglage par critère dans la grammaire du Builder) ; « n not
  read » ; poids de la page Markets comparable à aujourd'hui.
- Exclu : recherche enregistrée, tri par filtre, critères nouveaux, Setup ou Entry comme filtres.

**Lot 4 · Telegram et finitions** — `momentum_breakout/telegram.py`, `notify.py`, `testnet.py` (textes)
- « Manual » dans les messages d'ordre, remplissage, protection, clôture ; aucune carte de proposition ; références
  Telegram ré-épinglées après UX-M2.
- Exclu : tout bouton nouveau.

**Lot 5 · Les lectures de Markets** — `ui.py`, `pages.py` (rendus), `capture.py` (lecture d'une valeur 24 h avant,
existante), JavaScript de la page (mémoire, sélecteur téléphone)
- Lectures multiples (jusqu'à trois), feuille de réglage (métrique, sens, puces du lot 3), « + lecture », retrait,
  top 50 et compte, « Capture hh:mm Paris », mémoire `localStorage`, sélecteur téléphone, retour avec état.
- Preuves : chaque métrique égale sa définition sur une capture de scène ; le classement est exact dans les deux
  sens ; top 50 et compte ; un même asset rend la même ligne et le même état dans deux lectures ; sans mémoire, la
  disposition par défaut ; la lecture par défaut ne se retire pas ; mutations ciblées : « une lecture calculée sur une
  autre capture que les autres », « Volume change lu sur la même capture (toujours 0) ».
- Exclu : plus de trois lectures, métriques composées, source stratégie, synchronisation entre appareils, glisser-déposer.

## 3 · Fichiers, propriétaires, dépendances

Un seul constructeur, Opus, propriétaire de tous les fichiers du mandat. **Le chantier Builder est clos** : lots A, B
et C mergés et déployés dans `0a3dcdf0` (lot D retiré) ; la base de ce mandat est `main` 512cc276 ; aucune branche
concurrente sur `web_decide.py`, `trade_view.py`, `trader.py`, `store.py`. Les écrans du Builder n'ont été vus que sur
des scènes de test : UX-M2 couvre ceux que le parcours manuel traverse (bloc Trade, menu des limites). Dépendances :

| Lot | Dépend de | Entre dans l'empreinte du GO |
|---|---|---|
| 0 | — | non |
| 1 | — | **oui** (trader, profile, testnet, telegram) |
| 2 | 1 | **oui** (web_decide, trade_view) |
| 2b | 2 | **oui** (web_decide, trade_view) ; `entry_options.py` hors empreinte |
| 3 | 0 ; mesure du coût | non (module nouveau hors empreinte, rendus) |
| 4 | 1, 2 | **oui** (telegram, testnet) |
| 5 | 0, 3 | non (rendus, JavaScript de page) |

Le lot 1 se construit dès la ratification, avec les parties sans interface des autres lots (§0quater) ; **toute
interface attend l'accord UX-M1** ; ensuite 0, puis 2 (après 1), 2b après 2, 3 après 0 et la mesure ; 4 ferme le
circuit ; 5 suit 3 et clôt le chantier (A11).

## 4 · Ordre, preuves, checkpoints

| Lot | Preuve (tests qui tombent sans le changement) | Checkpoint |
|---|---|---|
| 0 | quatre onglets et Playbook dans le menu ; tous les marchés listés, ordre OI, états exacts ; clic vers suivi quand position ou ordre ; plans absents | UX-M1 (maquettes) puis UX-M2 (épinglage) |
| 1 | admissibilité à deux branches ; risque = max du Profil, aucun chiffre sans Profil ; fiche scellée identique à l'enregistrement ; ordre sur la doublure = prix, quantité, stop, Target de l'enregistrement, 4 combinaisons ; fins du §1.4 exactement, aucune autre ; reliquat annulé à toute sortie ; Journal « Manual » ; Notifier aveugle ; mutations ciblées tuées | GO Testnet (déploiement) |
| 2 | page d'asset vide puis préparée ; feuilles : Use applique, Keep n'écrit rien ; Target fixe quand l'entrée change ; lignes du graphique = prix appliqués ; Approve désactivé sans prix ; refus verbatim existants ; asset occupé → suivi ; mutations ciblées | UX-M1 (maquettes) puis UX-M2 (vrais écrans) |
| 2b | prix de chaque option = sa définition sur les bougies de la scène, unité du graphique ; sélection d'Entry → Entry, graphique, RR, taille, levier, risque ensemble, stop et Target intacts ; sélection de Stop → Stop ± un pas, Risk, Size, RR, levier, Entry et Target intacts, mauvais côté grisé ; prix confirmés = prix envoyés ; indisponibles grisées ; mutations ciblées | UX-M1 puis UX-M2 |
| 3 | pour chaque critère de Context, le filtre rend exactement les marchés que l'évaluateur rend ; combinaison = intersection ; « n not read » exact ; aucune invalidation produite par un filtre | UX-M1 (barre de filtres) puis UX-M2 |
| 4 | messages « Manual » exacts sur fixtures ; aucune carte de proposition manuelle | UX-M1 (textes) puis UX-M2 (références Telegram) |
| 5 | métriques = définitions sur la capture de scène ; classement exact ; top 50 et compte ; même asset, même ligne et même état dans deux lectures ; disposition par défaut sans mémoire ; mutations ciblées | UX-M1 (maquettes, RECAP § 7.5 ; **les trois volets sont une hypothèse de disposition**, acceptée seulement si le graphique et le bloc Trade restent lisibles à 1 280 px ; **le parcours téléphone complet** est démontré de bout en bout) puis UX-M2 |

## 5 · Checkpoints de Vincent, et rien d'autre

Ratification du démarrage (contrat §1, A1–A11) · UX-M1 (maquettes des parcours complets du RECAP § 7.5, téléphone et
ordinateur, lots 0, 2, 2b, 3, 4 et 5, **avant toute construction d'interface**, §0quater) · UX-M2 (vrais écrans,
validation groupée, lots 0, 2, 3, 4 ; épinglage ensuite) · GO Testnet de déploiement après la campagne. La
qualification Testnet du manuel (scénarios : Long Market, Long Limit, Short Market, Short Limit, remplissage partiel
et reste annulé, Move stop puis Close, Journal) est **distincte** : une préparation de checkpoint séparée, un GO
séparé, après le déploiement.

## 6 · Budget, ligne d'arrêt, coût récurrent

| Lot | Lignes (tests compris) | PR | Jours |
|---|---|---|---|
| 0 Navigation, composant de colonne, lecture par défaut | 300 – 400 | 2 – 3 | 1 – 1,5 |
| 1 Contrat du manuel, bout en bout, mutations (trois points d'admissibilité, neuf lecteurs ; forme du contrat réutilisée) | 650 – 850 | 3 – 4 | 2,5 – 3,5 |
| 2 Page de l'asset en trois volets, feuilles, graphique, scène, maquettes | 900 – 1 150 | 5 – 6 | 4 – 5 |
| 2b Prix assistés sans stratégie, Entry Limit et Stop | 450 – 600 | 3 – 4 | 2 – 3 |
| 3 Filtres : mesure, passe de faits, barre | 600 – 800 | 3 – 4 | 2 – 3 |
| 4 Telegram, finitions | 200 – 300 | 2 | 1 |
| 5 Lectures de Markets, feuille, mémoire, téléphone | 450 – 600 | 3 – 4 | 2 – 3 |
| **Total** | **3 550 – 4 700** | **21 – 27** | **14,5 – 19,5** |

Cible 300 lignes par PR, refus à 450. Marge 1,5× : **22 – 29 jours**, comptés du premier commit du lot 0 ;
**ligne d'arrêt au jour 28** (révision 4 : 29 ; révision 3 : 23 ; révision 2 : 22 ; révision 1 : 20) : un arrêt et un rapport, jamais une licence. Les mutations ciblées sont comprises ;
la campagne complète de mutations reste au gate de capital (`docs/LIVRAISON.md`), hors de ce budget. Coût
récurrent : une passe horaire de faits par marché (lectures `candleSnapshot` par marché et par fenêtre, à mesurer :
au plus l'ordre de grandeur de la passe du moteur actuelle), un rendu à la demande par page d'asset ouverte ;
aucune source nouvelle.

## 7 · Critères d'acceptation, téléphone (400 px) et ordinateur (1 280 px)

1. Markets liste tous les marchés de la capture par open interest dans sa lecture par défaut, en lignes compactes,
   avec l'état de chaque asset ; aucun plan ni section de stratégie ; Playbook dans le menu du compte, quatre onglets en bas au
   téléphone, quatre en haut à l'ordinateur.
2. Les filtres de Context se combinent, se retirent, et rendent exactement les marchés que l'évaluateur rend ;
   « n not read » dit le reste ; les filtres appartiennent à leur lecture et sont retrouvés avec elle (A8).
3. Cliquer un asset ouvre sa page : en-tête (asset, côté), graphique, bloc Trade avec Market buy · Limit buy et les
   huit lignes Entry, Stop, Target, RR, Risk, At the stops after, Size, Leverage ; au téléphone, Approve reste
   atteignable sans défiler quand le bloc quitte l'écran ; à l'ordinateur, trois volets à partir de 1 280 px (lecture
   d'origine, graphique dominant, Trade), deux volets entre 900 et 1 279 px.
4. Long, Short, Market, Limit : les quatre combinaisons se préparent avec les feuilles existantes ; Use applique le
   prix sur le graphique et dans les chiffres ; Keep laisse tout intact ; une Target reste à son prix quand l'entrée
   change ; une limite qui croise le prix est acceptée.
5. Risk lit le risque effectif du plan, dimensionné sur le max du Profil ; sans Profil complet, aucun chiffre et
   Approve refusé avec le motif existant ; Leverage et « At the stops after » sont ceux du desk.
5bis. Entry Limit propose, sur l'unité du graphique, Fib, EMA, Nearest support ou resistance et les niveaux de période
   admissibles, chacun nommé avec son unité et ses ancres ; une sélection actualise Entry, graphique, RR, taille,
   levier et risque ensemble, et laisse Stop et Target intacts ; une référence indisponible est grisée avec sa raison ;
   changer l'unité du graphique change les options proposées et ne modifie jamais un prix appliqué ni son origine.
5ter. Stop propose, sur la même unité, le pivot de swing confirmé, le niveau clé le plus proche et les niveaux de
   période du bon côté de l'entrée, chacun nommé, le stop un pas de prix au-delà ; une sélection actualise Stop,
   graphique, Risk, Size, RR et levier ensemble, et laisse Entry et Target intacts ; le prix tapé reste possible.
6. Approve → Confirm trade / Place order avec la cotation fraîche ; les refus existants s'appliquent mot pour mot
   (marge, minimum 10 $, un trade par marché, prix au-delà du stop, Target déjà atteinte, campagne fermée).
7. Un ordre Limit repose « Order resting · #n » avec « Cancelled if · Target or stop first » ; un remplissage
   partiel montre « Partly filled », la part protégée, « Rest cancelled if », « Cancel the rest » ; toute sortie annule
   le reste ; une limite n'est jamais annulée par une fin absente du §1.4, ni par un arrêt du négociant, ni par une
   version de stratégie ; « Cancelled » n'apparaît qu'après la lecture terminale.
8. Un asset en position ou avec un ordre au carnet ouvre son suivi ; Approve y est refusé « one trade per market ».
9. Move stop, Move Target, Reduce, Close fonctionnent sur un trade manuel comme sur un trade de stratégie.
10. La fermeture écrit au Journal « Close long/short · <motif> · Manual », durée, net, R net ; Performance montre
    un groupe « Manual ».
11. La preuve de bout en bout : l'enregistrement manuel, sa fiche, sa cotation confirmée et l'ordre reçu par la
    doublure portent les mêmes coin, côté, prix, quantité, stop et Target, pour les quatre combinaisons.
12. Le test UX de Vincent : trouver un asset, préparer ses prix, comprendre son risque et confirmer, sans aide.
13. Markets : une à trois lectures, chacune sous son en-tête (métrique, période, sens, filtres), « All markets · Open
    interest » toujours présente ; un même asset y porte la même ligne et le même état ; la disposition est retrouvée
    au retour sur le même navigateur ; au téléphone, une lecture à la fois et un sélecteur.
14. Passer d'un asset à un autre depuis le volet gauche n'emporte aucun prix ; revenir au premier rend sa
    préparation ; la lecture d'origine, ses filtres et son défilement sont retrouvés au retour à Markets.

## 8 · Exclusions (ni budgétées ni décidées ici)

Builder, aide conversationnelle, lots B (reste) et C du cadrage 42 ; tout paramètre de risque nouveau ou override
sur le trade ; stop suiveur, breakeven, sorties multiples, ajout à une position ; plusieurs limites ; un sélecteur
d'unité propre au menu des prix assistés, un Fib sur un pivot choisi à la main, le menu assisté dans Move stop après le
remplissage (le geste validé garde son prix tapé ; extension à cadrer si Vincent la veut) ; entrée après déclencheur (B, C) pour un
manuel ; recherche nommée ou enregistrée, tri par filtre, favoris ; plus de trois lectures, métriques composées ou libres,
glisser-déposer, largeurs réglables, synchronisation des lectures entre appareils, lecture « opportunités d'une
stratégie » ; fil, commentaires, détenteurs, tokens similaires ; critères nouveaux ; Mainnet ;
HIP-3 ; accès hors Wi‑Fi ; nettoyage du dépôt ; qualification Testnet (checkpoint distinct) ; campagne complète de
mutations (gate de capital).
