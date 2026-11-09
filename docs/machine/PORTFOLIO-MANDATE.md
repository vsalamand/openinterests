# Portfolio et pilotage de l'activité de trading — mandat exécutable du builder (Opus) — révision 2 du 2026-11-09

*Rédigé par Fable le 2026-11-09 à partir du cadrage v4 (`openinterests-reviews/51-portfolio-cadrage/`, commit
`c21cd9f` : `REVUE-GPT.md`, `index.html`, `shots/`), page https://claude.ai/artifact/9DyPGrtCrTACUCTTw4quqw (version 4).
La revue du cadrage est close (Vincent, 2026-11-09) : « Utilise la v4, commit c21cd9f, comme base du relais à Opus.
[…] Opus affinera l'UX/UI dans le cadre retenu et regroupera les vrais écrans pour validation. Les corrections et
ajustements ordinaires ne doivent pas provoquer de nouveaux allers-retours ; seuls les changements matériels de
risque, de périmètre ou de budget remontent pour décision. » Base de code `main` 7f4668ab. Autorité de livraison
`docs/LIVRAISON.md` ; capital `docs/CONTRAT-CAPITAL.md` (révision 5 amendée, ratifiée le 2026-11-09) ; pilotage
`docs/PILOTAGE.md`. Code, commits et textes d'interface en anglais.*

*Révision 2 (Opus, 2026-11-09, avant tout code) : à la demande de Vincent (« valider ensemble les points importants et
l'UX avant de coder »), le mandat a été confronté au code de `main` e7dad500 et aux réponses de Hyperliquid sur le
compte Testnet (2026-11-09 18:19 UTC). Quatre faits contredisaient la révision 1 ; Vincent a tranché le 2026-11-09,
chaque fois sur la recommandation (§0ter). Les règlements ordinaires sont écrits à leur place au §1. Puis, le même jour,
trois précisions de Vincent : la taille exige la dernière bougie journalière clôturée attendue, pas seulement une bougie
de moins de 48 h ; la pause des ordres se réduit au strict nécessaire de Portfolio, sans classification des causes ni
changement du négociant ; le contrat R5 amendé est ratifié à la tête e3f32c53 de #1253, puis mergé par l'agent
(cbdab81c). La ratification n'autorise aucune opération Mainnet.*

## 0ter · Décisions de Vincent du 2026-11-09, avant le code

1. **Source de la volatilité de la taille** : les bougies journalières Mainnet déjà gardées (`<root>/candles-1d/`,
   celles de Markets et de Data), aucune lecture de plus ; la cotation ne lisait aucune bougie (`machine/l4/service.py`,
   `quote_inputs`). Sans la dernière bougie journalière clôturée attendue, aucun chiffre et aucun ordre (§1.6).
2. **« New orders paused », le strict nécessaire** (précision de Vincent, remplace les six familles d'abord
   retenues) : Portfolio montre fidèlement que les nouvelles entrées sont suspendues, et un état inconnu n'est jamais
   présenté comme une autorisation de trader. Aucune classification des causes, aucun changement du négociant : la
   raison de `state.json` est une phrase libre parmi environ 25 (`trader.py`, `campaign.py`), son détail est reporté
   (§1.2). Les contrôles et la gestion des positions sont inchangés.
3. **Positions ouvertes hors de l'app : les marchés déjà lus seulement** (Hyperliquid principal, `xyz`, les marchés des
   fiches) ; lire les ~270 marchés HIP-3 du Testnet prend 73 s (`profile.py`, `read_account`). Les ordres d'entrée posés
   hors de l'app ne sont pas listés (§1.3).
4. **UX : la v4 et neuf écarts**, sans nouvelle maquette ; une seule validation des vrais écrans (UX-P2) : « 24h »
   partout ; lignes de Positions en taille · valeur et P&L en $ ; cartes de tête de Positions retirées, Usable dans ⚙ ;
   dernière valeur et « Last read HH:MM » en ambre ; Search dans la barre du bas au téléphone ; « Testnet » en étiquette ;
   en-tête de colonne « Volatility 14 » sans unité, Data « Volatility 14 · 1D » ; version et ⋯ sur la ligne du
   Playbook ; un seul composant pour le ⓘ, les toasts et les feuilles (§1.1 – §1.11).

## 0 · Le résultat attendu

Dans les mots de l'utilisateur : *« voir d'un coup d'œil ce que vaut mon compte et ce que j'ai en jeu ; régler mon
risque une fois, dans mes mots, et que l'app le tienne à ma place quand je prépare un trade ; comprendre ce que j'ai
gagné ou perdu, et pourquoi ; retrouver mes règles et mes stratégies au même endroit »*. Le livrable complet, les
huit parcours de la page du cadrage :

```
Markets · Portfolio                                   (téléphone : Markets · Search · Portfolio)
Portfolio › Positions   un geste : solde, courbe, 24h ; positions, ordres, « at the stops »
Portfolio › Risk        Set my risk : Trading capital · Daily move · Max loss per trade, trois questions
page de l'actif         la taille vient du profil ; un ⓘ sur Size quand c'est le mouvement du jour qui la fixe
Portfolio › History     courbe du compte, résultat de la période, Trades · Fees · Funding · Open P&L change, liste
états                   « New orders paused » ; « Last read 13:41 »
Markets › Volatility 14 colonne et filtre ; Data › Volatility 14 · 1D
Portfolio › Playbook    stratégies, pause, résultats de référence ; ⚙ Réglages : compte, réseau, Notifications
```

sur la grammaire de Markets et de la page de l'actif : un chiffre, une liste, un geste ; aucune phrase posée dans
l'interface ; une information secondaire derrière un ⓘ sur le champ concerné ; les mots du trader.

## 0bis · Conditions de construction (priment sur toute ligne contraire)

1. **Décisions portées par le relais.** Les cinq décisions de Vincent du 2026-11-09 (page, section 9) et les
   arbitrages A1 – A9 **tels que recommandés** (page, section 10) ; A6 décidé (courbes). A4, l'adoption du contrat de
   capital révision 5 amendée, reste une **ratification distincte de Vincent** (§5) : le lot C se déploie après elle.
2. **Les parcours de la v4 valent maquettes validées** (UX-P1). Opus ne refait pas de maquettes ; il **affine l'UX et
   l'UI dans le cadre retenu** : la grammaire validée de Markets et de la page de l'actif (`ui.py`, `columns.py`,
   `markets_filters.py`, `asset_page.py` : lignes de liste, feuilles et menus, fenêtre de prix, toasts, squelette,
   formats de prix et de montants), les mots des écrans de la v4, et les règles de forme : un chiffre, une liste, un
   geste ; aucun message dans l'interface ; un ⓘ pour toute précision ; jamais un zéro ni une valeur ancienne pour
   actuelle ; une chose, un seul endroit.
3. **Une seule validation groupée des vrais écrans** (UX-P2, §5) : les huit parcours sur scène de test, téléphone
   (400 px) puis ordinateur (1 280 px), avec l'auto-revue (`revue-produit-ux`) et une revue indépendante à contexte
   neuf, puis l'épinglage des références (`tests/fixtures/`). Rien de visible n'est épinglé avant cette validation.
4. **Aucun aller-retour ordinaire.** Un défaut ordinaire (forme, mot, arrondi, lecture manquante, test) se corrige et se
   prouve sans revenir. **Remontent pour décision, et rien d'autre** : un changement matériel de risque (règle de
   taille, protections, réseau, clé, capital), de périmètre (un parcours de plus ou de moins, une surface nouvelle) ou
   de budget (§6), ou un fait du code qui contredit ce mandat (fichier et ligne, proposition, attente).
5. **Chaque règle économique est écrite au §1 avant d'être codée** ; aucune règle nouvelle n'apparaît comme conséquence
   d'une simplification. UNKNOWN n'est jamais FLAT : une lecture manquante (compte, volatilité, fills, funding) donne
   « Unknown », « — » ou « Last read HH:MM », jamais un zéro, jamais un ordre.
6. **Tout chiffre d'une scène se calcule** par les fonctions du produit ; aucun chiffre tapé. La scène de référence est
   celle de la v4 (page, section « Limites de la scène » de `REVUE-GPT.md`, §7.4 du cadrage replié).
7. **Preuves** : `docs/LIVRAISON.md`, niveau Testnet : les tests qui tombent sans le changement, la voie CI, les
   mutations ciblées du défaut tuées pour tout ce qui touche la taille d'un ordre, les protections ou un montant
   affiché (lots B et C), le SHA exact poussé.
8. **Permissions — Opus peut, sans revenir** : choisir l'implémentation (modules nouveaux `portfolio.py`, `history.py`,
   `volatility.py` ou l'extension des modules existants ; format des lectures et de leurs caches par réseau ;
   découpage des PR) ; créer des branches, pousser, ouvrir et merger des PR sous `docs/LIVRAISON.md` (CI verte, aucune
   exclusion touchée, un refus du classifieur respecté mot pour mot) ; lancer le produit sur ce Mac et les scènes de
   test ; déposer captures et revues dans `openinterests-reviews/51-portfolio-cadrage/build/` (poussées sur `main`) ;
   **déployer sur le VPS Testnet** sous l'autorisation permanente de Vincent du 2026-11-09 (SSH, déploiement,
   migrations, redémarrages, retour arrière), lot par lot, **après UX-P2 pour toute part visible et après la
   ratification de R5 pour le lot C** (acquise le 2026-11-09) ; tenir `docs/PILOTAGE.md` à jour à chaque lot.
9. **Permissions — Opus ne peut pas** : pousser sur `main` sans PR ; toucher une exclusion de `docs/LIVRAISON.md`
   (dont `docs/CONTRAT-CAPITAL.md`, `deploy/`, `tests/fixtures/*` validés) sans la ratification de Vincent ; toute
   opération de compte, Mainnet, clé, secret, capital ; activer, désactiver ou archiver une stratégie ; envoyer un
   message Telegram réel ; ajouter une source externe ou un abonnement ; ajouter un réglage ou une règle de risque
   au-delà du §1 ; changer le périmètre, le budget ou l'autorité de ce mandat ; épingler une référence visible avant
   UX-P2.
10. **Escalade anticipée, seuls motifs** : un fait du code qui contredit ce mandat ; une lecture Hyperliquid qui ne
    donne pas ce que le §1 suppose (`portfolio`, `userNonFundingLedgerUpdates`, `frontendOpenOrders` d'une position
    externe) ; la passe des faits qui ne tient plus dans son heure après la colonne Volatility ; la ligne d'arrêt du §6.

## 1 · Le contrat qui borne le code

### 1.1 Navigation
- Deux onglets : **Markets · Portfolio** (ordinateur) ; barre du bas **Markets · Search · Portfolio** (téléphone).
  `/positions.html`, `/journal.html`, `/profile/capital/`, `/strategies/` répondent par une redirection 301 vers la vue
  de Portfolio correspondante, comme `/momentum-breakout/` aujourd'hui.
- **Le menu du compte disparaît.** « Testnet » reste une étiquette sur tous les écrans, en haut à droite, sans menu
  (jamais « Mainnet » dans les parcours). Au téléphone, Search vit dans la barre du bas et quitte la barre du haut ; à
  l'ordinateur, l'icône de recherche reste en haut. Le réseau, Notifications et le détail du compte vivent derrière l'engrenage ⚙ de Portfolio (§1.11).
- La page de l'actif ne change pas de forme ; son bloc de trade change d'un ⓘ (§1.7).

### 1.2 L'en-tête de Portfolio, commun aux quatre vues
- **Solde** : la valeur du compte, perps + spot, telle que Hyperliquid la donne : le dernier point de
  `accountValueHistory` de `portfolio` (le même chiffre que la courbe ; Hyperliquid tient le mode du compte, unifié ou
  non, sans double compte ; mesuré le 2026-11-09 : 964,96 $ = perps 65,96 $ + spot 899 $). **Courbe fine** de la valeur du compte sur les 7 derniers jours (`portfolio`, période `week`,
  `accountValueHistory` ; perps + spot). **Résultat 24h** : la période `day` de `portfolio` (§1.4).
- Lecture manquante : la dernière valeur lue, et « Last read HH:MM » en ambre à la place de la ligne « 24h » (v4,
  parcours 5) ; « Unknown » si rien n'a jamais été lu ; jamais 0, jamais une valeur ancienne sans son heure.
- Ordres coupés : une pilule neutre « New orders paused », sans ⓘ ni cause, dès que `state.json` ne dit pas que les
  nouvelles entrées sont ouvertes : `open` faux, ou le fichier absent, illisible ou plus vieux que 120 s (la règle de
  `trader.read_state`, réutilisée telle quelle). Un état inconnu donne donc la pilule, jamais l'absence de pilule.
  Aucun code de cause, aucune phrase, aucune modification du négociant ; le détail des causes est reporté (§0ter.2).

### 1.3 Positions
- Vue d'ouverture de Portfolio. Les lignes de la v4 (logo, nom, étiquette Long / Short / Order, taille et valeur, prix,
  P&L en $ ; aujourd'hui la ligne porte une variation en %), « N positions · at the stops −$x » en tête de liste, puis
  « N orders ». Les cartes de tête d'aujourd'hui (Usable par marché, exposition Long / Short, marge en ordres, ordres
  si remplis) sortent : Usable vit dans ⚙ (§1.11). Ordinateur : colonnes Asset · Size · Entry · Price · Stop · Target ·
  To the stop · P&L. Toucher une ligne ouvre la
  page de l'actif ; aucun geste dans la liste.
- **Conventions existantes conservées** : « at the stops » = Σ side × qty × (stop − entrée) sur les positions dont le
  stop repose, celles sans stop comptées à part, celles non lues dites (`trades.py`, `_risk_cards`, `covered`) ;
  « To the stop » (page de l'actif, tableau ordinateur) = side × qty × (stop − prix présent), en $ et en R du risque
  initial.
- **Positions ouvertes hors de l'app** (présentes dans `clearinghouseState` sans fiche, sur les marchés déjà lus :
  Hyperliquid principal, `xyz`, les marchés des fiches ; décision 3 du §0ter) : montrées dans un groupe
  « Opened outside the app », prix et P&L ; leur protection est **lue** sur `frontendOpenOrders` (stop reduce-only
  trigger, couverture comparée à la taille comme `covered`) et dite par un état : protégée, partielle, absente, ou
  « unknown » si la lecture manque ; aucun R initial inventé ; aucun geste. Les ordres d'entrée posés hors de l'app ne
  sont pas listés.

### 1.4 History
- **Périodes** : chips `24h · 7d · 30d · All`, qui sont les périodes de `portfolio` : `day`, `week`, `month`,
  `allTime`. Ce sont des **fenêtres glissantes** terminées à l'instant de la lecture, pas des jours ou semaines
  calendaires (mesuré le 2026-11-09 17:46 UTC sur le compte Testnet : `day` du 2026-11-08 15:54 au 2026-11-09 17:46,
  soit 25,9 h ; `week` 172,6 h ; `month` 739,0 h). **La ligne sous le solde dit donc « 24h », jamais « today ».** Le ⓘ du
  résultat affiche les bornes réellement calculées : « from <date hh:mm> to <date hh:mm> » (premier et dernier point de
  la période, heure de Paris).
- **Le résultat d'une période** = la dernière valeur de `pnlHistory` de cette période : la variation de la valeur du
  compte hors dépôts et retraits, le chiffre que Hyperliquid affiche. Il compte les trades clos dans la période et la
  variation du latent des positions, ouvertes avant ou pendant la période.
- **Les quatre parts**, bornées aux mêmes bornes : **Trades** = Σ `closedPnl` des fills de clôture dont `time` est dans
  la période ; **Fees** = Σ `fee` de tous les fills de la période ; **Funding** = Σ `userFunding` de la période ;
  **Open P&L change** = résultat − (Trades − Fees + Funding), c'est-à-dire la variation du latent sur la période.
  Chaque part est arrondie au centime pour l'affichage ; le résultat est arrondi depuis sa valeur exacte, si bien que
  la somme des parts affichées peut différer du résultat affiché d'un centime, jamais plus.
- **La courbe** : `accountValueHistory` de la période, perps + spot. Un transfert spot ↔ perps ne change pas la valeur
  du compte et n'apparaît nulle part. **Dépôts et retraits** (`userNonFundingLedgerUpdates` : `deposit`, `withdraw`, `internalTransfer` et
  `send` depuis ou vers une autre adresse) sont des lignes de la liste, étiquetées, avec un filtre « Deposits », au
  montant arrivé ou parti (un `internalTransfer` de 1 000 USDC avec 1 USDC de frais est un dépôt de 999 $). Un `send` de
  l'adresse vers elle-même entre deux DEX, et `accountClassTransfer`, sont des transferts internes : aucune ligne.
- **La liste** : les trades clos **dans la période** (lignes du Journal : actif, étiquette, motif, date, net après
  frais et funding ; toucher ouvre la page de l'actif, onglet History, le trade en tête), puis les dépôts et retraits de
  la période ; chips All · Manual · Deposits, plus une chip par stratégie quand des trades de stratégie existent. La
  liste « Not taken » (résultats de référence des stratégies) passe dans Playbook (§1.10).
- Les caches de fills, de funding et de grand livre sont **séparés par réseau** (`<root>/<net>/…`), jamais à la racine.
- Lecture manquante → « Not available for this period », jamais un zéro. `userFills` est plafonné à 2 000 lignes :
  au-delà, `userFillsByTime` pagine (boucle à écrire : `machine/probe_port.py` ne fait qu'un appel), sinon la part
  concernée est « Unknown ». Les fills lus pour History sont tous ceux du compte, pas seulement ceux des ordres de l'app
  (`web-fills.json` d'aujourd'hui).
- Hyperliquid rend le funding ancien en agrégats journaliers (horodatés 00:00 UTC) : une borne de période qui tombe dans
  un tel jour le compte d'un seul côté. L'écart va dans Open P&L change, par définition (mesuré le 2026-11-09 : 0,33 ¢
  sur 30d et All).

### 1.5 Risk et « Set my risk »
- Trois réglages, dans les mots du trader, enregistrés dans `profile.json` : **Trading capital** (ex `allocated_usd`,
  même clé), **Daily move** (nouveau, `daily_move: {mode: usd|pct, value}`), **Max loss per trade** (ex `risk`, même
  clé). Aucun autre réglage ; rien d'autre dans la vue Risk que ces trois lignes.
- **Première fois** (un des trois absent) : une seule action, « Set my risk », qui ouvre trois questions plein écran,
  un chiffre chacune, dans cet ordre : « How much do you trade with? » (prérempli avec la valeur du compte) ;
  « On a normal day, how much can one position move? » ($ a day · % a day, proposé 1 % du capital ; indice « About
  x% of your capital · the same for every position ») ; « The most you accept to lose on one trade? » ($ · %, proposé
  1 % ; indice « $x · if the stop is hit ») ; puis Save et un toast « Saved ». Ensuite chaque ligne se rouvre seule
  sur sa question. Les valeurs proposées sont des choix du produit, hors du contrat de capital.
- Chaque réglage porte sa propre date (aujourd'hui un seul `set_at` : régler la perte max redate le capital, que l'envoi
  vérifie) ; les écritures de `profile.json` passent sous un seul verrou, avec celles de Markets et de Notifications.
- Le sens de Daily move, et le seul : **le plafond du mouvement typique estimé d'une position un jour normal**, estimé
  par l'ATR 14 sur bougies journalières ; une estimation à la préparation, jamais une borne des mouvements futurs. Max
  loss per trade : la perte si le stop est exécuté à son prix, hors glissement.

### 1.6 La taille d'un ordre
```
daily_move    = Daily move ($, or % × trading_capital)
asset_vol_1d  = ATR14(1D, Wilder) ÷ close               Mainnet daily candles, read at the quote, frozen with it
size_stop     = max_loss ÷ |entry − stop|                existing
size_capital  = trading_capital ÷ entry                   existing
size_move     = daily_move ÷ (entry × asset_vol_1d)       new
size          = floor_to_step( min(size_stop, size_capital, size_move) )
```
- **Par position** : chaque ordre est dimensionné seul, sans dépendre des autres positions ni des ordres au repos.
- **Sans volatilité lisible pour l'actif : aucun chiffre et aucun ordre** (même forme que « Max risk not set »
  aujourd'hui) ; une lecture manquante n'est jamais une valeur. Lisible = au moins 50 bougies journalières dans
  `<root>/candles-1d/` (bougies Mainnet, les mêmes que Markets ; décision 1 du §0ter), closes, dont **la dernière
  bougie journalière clôturée attendue** : celle ouverte la veille à 00:00 UTC et close à 00:00 UTC du jour de la
  cotation. Si elle manque, même quand une bougie plus ancienne a moins de 48 h : aucun chiffre et aucun ordre. Une
  bougie en cours n'entre jamais dans l'ATR. Aucune lecture Hyperliquid de plus à la cotation.
- La fonction rend aussi la borne qui fixe la taille (perte max, capital, mouvement du jour), gardée dans la cotation
  pour le ⓘ (§1.7). Tous les appelants de `size_at` la reçoivent ; l'aperçu du Builder (`strategies/template.size_at`)
  reste hors de ce mandat.
- La cotation gèle la volatilité comme elle gèle la taille (« la cotation affichée est celle qui part ») ; `sendable`
  refuse si la taille changerait. Levier et marge inchangés (isolée, ≤ 10× et ≤ max du contrat, liquidation au-delà du
  stop, marge libre avec 2 % de réserve). Les trades de stratégie gardent en plus leur fraction de risque.
- Mutations ciblées obligatoires : chaque borne prise seule, l'arrondi au pas, volatilité illisible → aucun ordre,
  dernière bougie journalière clôturée attendue absente → aucun ordre, volatilité changée entre cotation et envoi → « confirm again ».

### 1.7 Le bloc de trade
- Inchangé, sauf : quand `size_move` est la plus petite des trois, la ligne Size porte un ⓘ discret ; le toucher
  ouvre une infobulle d'une ligne : « Sized for your profile · typically moves about $<daily_move> a day ». Aucune
  ligne « Volatility », aucune phrase ambre, aucun autre changement.

### 1.8 La volatilité dans Markets et Data
- **Mesure** : ATR 14 (Wilder) ÷ dernière clôture × 100, « Volatility 14 », calculée dans la passe des faits sur les
  bougies déjà gardées (1h, 4h, 12h, 1D ; 1W dérivé), **aucune lecture Hyperliquid de plus** ; la même fonction que
  `size_move`, dans `momentum_breakout/indicators.py` (le chemin d'ordre n'importe pas `strategies`), appelée
  directement par la passe, sans élément du Builder. Admise à ≥ 50 bougies lues, sinon « unknown » (jamais affichée).
- **Markets** : colonne et critère de filtre, comme RSI 14 et ADX 14 ; l'unité commune s'applique (1h → bougies 1h,
  4h → 4h, 24h → 1D, 7d → 1W) ; l'en-tête de la colonne dit « Volatility 14 » sans unité, comme RSI 14 et
  ADX 14 (règle de Vincent du 2026-11-09 : l'unité est celle de la barre).
- **Data** (page de l'actif) : une ligne « Volatility 14 · 1D » (la mesure de la taille), à côté de RSI 14 · 4H et
  ADX 14 · 4H.
- Fraîcheur : règles existantes de Markets (passe horaire, faits valides 2 h, capture > 15 min jamais actuelle).

### 1.9 Les états dégradés
- §1.2 pour les ordres coupés. Lecture du compte périmée : la dernière valeur et « Last read HH:MM » en ambre à la
  place de la variation.
  Vue sans donnée : une ligne dans les mots de l'utilisateur (« No position », « No trade closed in this period »,
  « Not available for this period »), jamais vide, jamais zéro.

### 1.10 Playbook
- Vue de Portfolio, titrée « Playbook ». Une pilule « Strategies paused since <date> » tant que la pause (décision de
  Vincent du 2026-11-03) dure, et les interrupteurs Active / Inactive cachés pendant la pause ; les lignes
  (nom, conditions, direction, version), les résultats de référence (ex « Not taken » : net de référence et « N plans
  not taken »), « Drafts · N », « + New strategy » ; toucher une ligne ouvre le Builder ; ⋯ Rename · Archive sur la
  ligne. Les règles de risque ne sont pas dupliquées ici.

### 1.11 Réglages (⚙ dans l'en-tête de Portfolio)
- Une feuille : Account (adresse courte), Perps, Spot, Usable (ce que Hyperliquid laisse retirer), Network
  (« Testnet », étiquette, pas de sélecteur), Notifications › (la page existante, dans la grammaire de Markets : feuille,
  Cancel · Save, toast).

### 1.12 Lectures et données
- Déjà lues : `clearinghouseState`, `spotClearinghouseState`, `frontendOpenOrders`, `userFills`, `userFunding`,
  `state.json`. **Nouvelles, même source** : `portfolio` (courbe et résultats par période ; au plus une lecture par
  minute, cache par réseau) et `userNonFundingLedgerUpdates` (dépôts et retraits ; cache par réseau). Aucune source
  externe, aucun abonnement.

### 1.13 Les mots
- Anglais dans l'interface ; les mots de la v4 : Portfolio, Positions, History, Risk, Playbook, Set my risk, Trading
  capital, Daily move, Max loss per trade, at the stops, To the stop, 24h · 7d · 30d · All, Trades · Fees · Funding ·
  Open P&L change, Deposits, New orders paused, Last read, Opened outside the app, Strategies paused since. Aucun
  vocabulaire de construction (ATR, pivot, state, why) à l'écran ; « Volatility 14 » est le seul nom d'indicateur,
  au rang de RSI 14.

## 2 · Les lots, leur contenu minimal, leurs exclusions

| Lot | Contenu minimal | Exclusions |
|---|---|---|
| **A · Coquille Portfolio** | onglets et barre du bas (§1.1), redirections, en-tête (§1.2 : solde, courbe 7 jours, 24h, pilule « New orders paused »), vue Positions (§1.3) avec les positions externes, feuille ⚙ (§1.11) | aucun geste dans les listes ; aucune refonte de la page de l'actif |
| **B · History** | lecteurs `portfolio` et grand livre (caches par réseau), chips et bornes, résultat et quatre parts (§1.4), courbe, liste et filtres, « Not taken » déplacé ; preuve de réconciliation (§4) | aucun graphique de marché ; aucune statistique au-delà des quatre parts |
| **C · Risk, Set my risk, taille** | `profile.json` étendu (§1.5), parcours en trois questions et lignes de Risk, règle de taille (§1.6) dans `testnet.size_at` et la cotation gelée, ⓘ du bloc (§1.7), mutations ciblées ; déployé après la ratification de R5 | aucun autre réglage ; aucun override sur le trade |
| **D · Volatility 14** | fonction unique ATR 14 %, passe des faits, colonne et filtre, ligne Data (§1.8), mesure du coût de la passe | aucune seconde mesure (écart-type) |
| **E · Playbook** | vue Playbook (§1.10), pause comme fait lu, référence déplacée, ⋯ sur la ligne | aucune modification du Builder ni du moteur |
| **F · Harmonisation et références** | Notifications dans la grammaire de Markets, retrait des CSS propres de Profile et Playbook, captures 400 et 1 280 px des huit parcours, auto-revue et revue indépendante, UX-P2, épinglage des références, couverture des surfaces | — |
| **G · Contrat R5 amendée** | PR documentaire remplaçant `docs/CONTRAT-CAPITAL.md` par le texte de l'annexe du cadrage (sans valeur proposée dans le texte hashé ; volatilité illisible → aucun ordre ; « le stop protège déjà » rétabli), nouvelle empreinte dans `docs/LIVRAISON.md` ; **ratifiée par Vincent, puis mergée par l'agent** (#1253, ratifiée à e3f32c53, mergée cbdab81c) | — |

## 3 · Fichiers, propriétaires, dépendances
- Navigation et pages : `momentum_breakout/ui.py` (`TABS`, barre du bas, menu du compte retiré), `pages.py`,
  `trades.py` (Positions, Journal → History), `profile_page.py` et `profile.py` (Risk, `daily_move`),
  `strategies/pages.py` (Playbook), `strategies/notifications_page.py`, `scripts/machine/dashboard_server.py`
  (redirections).
- Taille : `momentum_breakout/testnet.py` (`size_at`), `quotes.py` (gel et `sendable`), `asset_page.py` (ⓘ),
  `web_decide.py` (figures), `trader.py` (lecture à l'envoi) ; la fonction ATR 14 % dans un module partagé
  (`volatility.py` ou `indicators.py`) utilisée par la passe des faits (`strategies/markets_facts.py`, `columns.py`,
  `markets_filters.py`) et par la taille.
- Lectures : `market.py`, `profile.py` (compte), nouveaux lecteurs `portfolio` et grand livre avec caches
  `<root>/<net>/web-portfolio.json`, `web-ledger.json` ; `web-fills.json` et `web-funding.json` déplacés par réseau
  (migration écrite au déploiement, sauvegarde gardée).
- Dépendances : A avant B, C, E ; D indépendant ; F après tous ; G parallèle, avant le déploiement de C.

## 4 · Ordre, preuves, checkpoints
- A → (B ‖ C ‖ D ‖ E) → F. G dès le début, en PR séparée, laissée à Vincent.
- Preuves par lot (`docs/LIVRAISON.md`, niveau Testnet) : tests qui tombent sans le changement ; pour B, la
  **réconciliation au centime** contre `portfolio` sur trois périodes (24h, 7d, All) d'une scène qui contient un trade
  clos, une position ouverte **avant** la période et un dépôt, parts bornées et somme à ≤ 1 centime ; pour C, les
  mutations ciblées du §1.6 ; pour A, la pilule depuis `state.json` (ouvert, fermé, absent, périmé), et une position externe dans
  chacun des quatre états de protection ; pour D, le coût de la passe mesuré avant et après (A5 : durée et poids).
- Captures des huit parcours à 400 et 1 280 px dans `openinterests-reviews/51-portfolio-cadrage/build/`, auto-revue
  (`revue-produit-ux`) et revue indépendante avant UX-P2 ; vérification contradictoire (`verification-contradictoire`)
  pour C et B avant de présenter.

## 5 · Checkpoints de Vincent, et rien d'autre
1. **UX-P2** : les vrais écrans des huit parcours sur scène de test, téléphone puis 1 280 px, une validation groupée ;
   puis l'épinglage des références et le déploiement Testnet des parts visibles.
2. **R5** : la ratification du contrat de capital amendé (lot G, PR documentaire ratifiée par Vincent, puis mergée par
   l'agent ; acquise le 2026-11-09, #1253) ; le lot C se
   déploie après.
3. Un changement matériel de risque, de périmètre ou de budget, ou une condition d'arrêt (§6). Aucune validation
   intermédiaire, aucun processus nouveau, aucun arbitrage ordinaire demandé.

## 6 · Budget, ligne d'arrêt, coût récurrent

| Lot | Lignes | PR | Jours |
|---|---|---|---|
| A Coquille, en-tête, Positions, réglages | 700 – 950 | 4 – 5 | 2,5 – 3,5 |
| B History | 900 – 1 200 | 5 – 6 | 3,5 – 4,5 |
| C Risk, Set my risk, taille, ⓘ | 900 – 1 200 | 5 – 6 | 4 – 5 |
| D Volatility 14 | 450 – 600 | 3 | 1,5 – 2 |
| E Playbook | 300 – 400 | 2 | 1 – 1,5 |
| F Harmonisation, références, UX-P2 | 400 – 550 | 3 – 4 | 2 – 2,5 |
| G Contrat R5 amendée | 100 – 150 | 1 | 0,5 |
| **Total** | **3 750 – 5 050** | **23 – 27** | **15 – 19,5** |

Cible 300 lignes par PR, refus à 450. Marge 1,5× : 22 – 29 jours ; **ligne d'arrêt au jour 24 compté du premier
commit du chantier**, sans remise à zéro : un arrêt et un rapport, jamais une licence. Les mutations ciblées sont
comprises ; aucune campagne complète. Coût récurrent : une lecture `portfolio` et une lecture du grand livre par
minute au plus, par réseau ; la colonne Volatility sans lecture de plus (CPU négligeable, à mesurer).

## 7 · Critères d'acceptation, téléphone (400 px) et ordinateur (1 280 px)
1. **Positions à un geste** : depuis la barre du bas, le solde, sa courbe et « 24h », puis la première position, sans
   défiler, à 400 px avec des chiffres réels longs (Usable à six chiffres, « Last read 13:41 »).
2. **Set my risk** : trois écrans, un chiffre chacun, préremplis (compte ; 1 % ; 1 %), Save → toast « Saved » → trois
   lignes ; chaque ligne se rouvre seule ; aucun autre élément dans Risk.
3. **Taille** : sur la scène de la v4 (capital 900 $, Daily move 10 $, Max loss 1 %), BTC 0,003 (perte max), ETH
   0,0529 (perte max), MEME 111 (mouvement du jour, ⓘ présent), SOL à 8,8 %/jour 0,8 (mouvement du jour) ; les
   figures du bloc égales à celles de la cotation envoyée ; volatilité illisible → aucun chiffre, aucun ordre.
4. **History** : pour chaque période, le résultat affiché = `pnlHistory` de Hyperliquid au centime ; « 24h » et non
   « today » ; le ⓘ du résultat donne les bornes réellement calculées (premier point de la période → lecture) ; les
   quatre parts bornées aux mêmes bornes, somme à ≤ 1 centime du résultat ; une position ouverte avant la période ne
   compte que sa variation ; une position clôturée dans la période compte dans Trades ; la courbe en perps + spot ne
   bouge pas sur un transfert spot ↔ perps ; un dépôt est une ligne et n'entre pas dans le résultat ; la liste ne montre
   que les trades clos et les dépôts de la période.
5. **États** : `open` faux, `state.json` absent, illisible ou périmé donnent la pilule « New orders paused », sans
   cause ; seul `open` vrai et frais l'efface ; le compte non lu
   donne « Last read HH:MM » ; aucun zéro nulle part en l'absence de lecture.
6. **Conventions** : « To the stop » depuis le prix présent (−12,72 $ · −1,4R pour BTC dans la scène) ; « at the
   stops » depuis l'entrée sur les stops qui reposent (−17,99 $) ; une position externe dans chacun des quatre états de
   protection, sans R.
7. **Volatility 14** : colonne et filtre (l'unité est celle de la barre), ligne Data « · 1D » ; la même fonction que la taille ; aucune
   lecture Hyperliquid ajoutée à la passe (poids avant/après égal à ± les renouvellements) ; marché < 50 bougies → non
   affiché.
8. **Playbook et réglages** : pilule de pause, interrupteurs cachés pendant la pause, référence déplacée ; feuille ⚙
   avec Account, Perps, Spot, Usable, Network (étiquette), Notifications.
9. **Grammaire** : aucune phrase posée dans l'interface ; toute précision derrière un ⓘ ; un chiffre, une liste, un
   geste ; mêmes composants que Markets (feuilles, toasts, squelette, formats) ; aucun CSS propre à une page.
10. **Une seule vérité** : `docs/PILOTAGE.md`, ce mandat, le dossier `51-portfolio-cadrage/build/` et les écrans
    disent la même chose.

## 8 · Exclusions (ni budgétées ni décidées ici)
Création de comptes, connexion de wallet, onboarding, multi-utilisateur ; moteur de recommandation ou de score ;
social (classement, profils publics, copy trading) ; multi-venue, spot, alertes personnalisées, backtest ; corrélations
ou « vrai » risque de portefeuille ; Mainnet ; CoinMarketCap (chantier Markets, en attente) ; renommage de `research`
et `momentum_breakout`.
