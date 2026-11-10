# Portfolio — mandat exécutable du builder (Opus) — révision 3.4 du 2026-11-10

*Révision 1 rédigée par Fable le 2026-11-09 à partir du cadrage v4 (`openinterests-reviews/51-portfolio-cadrage/`,
`c21cd9f`). Révision 2 (Opus, 2026-11-09) : confrontée au code de `main` et aux réponses de Hyperliquid, quatre
décisions et trois précisions de Vincent (§0ter, conservé ci-dessous). **Révision 3 (Opus, 2026-11-10)** : les
maquettes v9 remplacent la v4 comme référence d'UX, validées par Vincent le 2026-11-10 avec trois précisions issues de
la revue GPT (§0quater). Les maquettes : `openinterests-reviews/51-portfolio-cadrage/v9/` (`7d25dff` : `index.html`,
`REVUE-GPT.md`, `refs/` ; page https://claude.ai/artifact/Tc9GaPcmwdRsnFyrC3YvM2, version 33). Autorité de livraison
`docs/LIVRAISON.md` ; capital `docs/CONTRAT-CAPITAL.md` (révision R5 en vigueur ; **R6 proposée, #1264**, attend la
ratification de Vincent, §5) ; pilotage `docs/PILOTAGE.md`. Code, commits et textes d'interface en anglais.*

## 0quater · Décisions de Vincent du 2026-11-10

1. **La direction des maquettes v9 est retenue** : « La direction des maquettes v9 me convient. Poursuis la
   construction avec ces précisions. » Elles valent maquettes validées (UX-P1) ; la v4 n'est plus une référence d'écran.
   Une quarantaine de commentaires de Vincent les ont formées (2026-11-09 et 10, résumés dans `REVUE-GPT.md`) :
   copier pump.fun et Fomo, un design par appareil ; un seul point d'entrée, le bouton ⋯ sur la ligne de la valeur ;
   pas d'onglets, pas d'avatar, pas d'engrenage, pas de filtres ; Risk à part, jamais mêlé aux réglages, et incité
   tant qu'il n'est pas complet ; le profil dit le drawdown toléré (tradingriot), pas un « Daily move » ni un nombre de
   positions ; le capital peut dépasser le compte ; le risque se force par trade ; « Volatility » partout ; Stats et
   Trade journal au lieu de History ; colonnes Margin et TP/SL ; ni « at the stops », ni « To the stop », ni R, ni
   Usable ; aucune interface pour les cas rares.
2. **Le drawdown est une tolérance qui guide la taille, pas un plafond garanti** sur le compte : l'interface le fait
   comprendre (un ⓘ), sans mécanisme d'arrêt (§1.5).
3. **Le capital peut dépasser le compte ; sa conséquence se voit** : la perte max au stop dite aussi en part du compte
   (« $100 · 10.2% of account » dans la scène), une indication compacte, sans blocage ni confirmation (§1.5).
4. **La nuit** : la solution la plus simple compatible avec les quotas et les traitements existants, et la
   disponibilité réelle après minuit **mesurée**, jamais promise (§1.6).
5. **Pas de nouvelle passe de maquettes** : le prochain retour est la validation groupée des vrais écrans (UX-P2).
6. **Le bloc de trade n'est jamais bloqué par le profil ni par la volatilité** (révision 3.3, commentaires de Vincent
   sur les vrais écrans) : « ne pas bloquer l'utilisateur s'il n'a pas rempli son profil de risque, mais lui permettre
   de le remplir d'un seul clic » ; « si le calcul de la volatilité n'est pas disponible, il ne faut pas bloquer le
   trade » ; « on doit pouvoir changer le leverage […] forcer le changement si on veut ». Chaque réglage du profil
   s'applique quand il existe ; « Set my risk » passe à gauche de la ligne Risk ; le levier se choisit (§1.6).
7. **Révision 3.4, trois autres commentaires du même jour** : « le levier, c'est pas nous qui le définissons. Le plus
   haut, ça vient de la plateforme et ça dépend aussi des assets » — aucun plafond de levier propre au produit (le 10×
   de R5 tombe) ; « Outside app […] l'utilisateur, il comprend pas » — la pilule dit « Not managed » ; la liste
   « Ranked by » avec descriptions, « beaucoup trop gros » — l'éditeur de colonne garde ses puces validées, et chaque
   composant nouveau est d'abord vérifié contre un motif courant du web ou du mobile.

**Ce que ces décisions changent au contrat de capital** : R5 fait du mouvement du jour un réglage du Profil (§1.3) et
de la taille le minimum de trois (§2.2), sans risque forcé. La révision R6 (#1264) porte le drawdown toléré, le risque
forcé sous la perte maximum, la pause sans cause et le drawdown comme tolérance (§4.3) ; sa version révisée porte
aussi le §0quater.6 : le profil incomplet et la volatilité illisible ne bloquent plus, le levier choisi. Le lot C se
merge après sa ratification.

## 0ter · Décisions de Vincent du 2026-11-09, avant le code (révision 2, toujours en vigueur)

1. **Source de la volatilité de la taille** : les bougies journalières Mainnet déjà gardées (`<root>/candles-1d/`,
   celles de Markets et de Data), aucune lecture de plus à la cotation. Sans la dernière bougie journalière clôturée
   attendue, la volatilité est illisible : depuis la révision 3.3, la taille s'en passe (§0quater.6, §1.6).
2. **« New orders paused », le strict nécessaire** : Portfolio montre fidèlement que les nouvelles entrées sont
   suspendues, et un état inconnu n'est jamais présenté comme une autorisation de trader. Aucune classification des
   causes, aucun changement du négociant (§1.2).
3. **Positions ouvertes hors de l'app : les marchés déjà lus seulement** (Hyperliquid principal, `xyz`, les marchés
   des fiches). Les ordres d'entrée posés hors de l'app ne sont pas listés (§1.3).

## 0 · Le résultat attendu

Dans les mots de l'utilisateur : *« Je veux voir d'un coup d'œil ce que vaut mon compte et ce que j'ai gagné sur une
période, mes positions, mes trades passés. Je règle mon risque une fois, et chaque trade est dimensionné pour moi. »*

```
téléphone   Testnet
            $978.18                                        ⋯  → Risk · Stats · Trade journal · Playbook · Settings
            +$13.22 24h ⓘ
            [New orders paused]            (seulement quand c'est vrai ou inconnu)
            [Risk profile · 0 of 3   Set my risk]   (tant que le profil n'est pas complet)
            24H · 7D · 30D · ALL
            courbe
            Positions (Not managed sur une ligne hors de l'app) · N pending orders
            ─ Markets · Search · Portfolio ─
ordinateur  Markets  Portfolio                    🔍  Testnet  [0x2e50…6ba7 ▾] → Risk · Trade journal · Playbook · Settings
            valeur · variation ⓘ        24H 7D 30D ALL  │  Stats · période
            courbe                                       │  Trade journal (5 derniers) · All trades ›
            Positions : Asset · Size · Margin · Entry · Price · TP / SL · P&L
```

Grammaire de Markets et de la page de l'actif : un chiffre, une liste, un geste ; aucune phrase posée dans
l'interface ; une information secondaire derrière un ⓘ sur le champ concerné ; les mots du trader.

## 0bis · Conditions de construction (priment sur toute ligne contraire)

1. **Les maquettes v9 sont la référence** (§0quater.1) ; Opus affine dans ce cadre, avec la grammaire validée de
   Markets et de la page de l'actif (`ui.py`, `columns.py`, `markets_filters.py`, `asset_page.py` : lignes, feuilles,
   menus, toasts, squelette flou, formats). Les chiffres des maquettes sont une scène, jamais des défauts.
2. **Une seule validation groupée des vrais écrans** (UX-P2, §5) : les parcours de la v9 sur scène de test, téléphone
   (400 px) puis ordinateur (1 280 px), avec l'auto-revue (`revue-produit-ux`) et une revue indépendante à contexte
   neuf, puis l'épinglage des références (`tests/fixtures/`). Rien de visible n'est épinglé ni déployé avant.
3. **Aucun aller-retour ordinaire.** Un défaut ordinaire se corrige et se prouve sans revenir. **Remontent, et rien
   d'autre** : un changement matériel de risque, de périmètre ou de budget (§6), ou un fait du code qui contredit ce
   mandat (fichier et ligne, proposition, attente).
4. **Chaque règle économique est écrite au §1 avant d'être codée.** UNKNOWN n'est jamais FLAT : une lecture manquante
   donne le chargement flou ou « — », jamais un zéro, jamais une valeur ancienne qui a l'air actuelle, jamais un ordre.
5. **Tout chiffre d'une scène se calcule** par les fonctions du produit ; la scène de référence est celle de la v9
   (`REVUE-GPT.md`, « Limites de la scène »).
6. **Preuves** : `docs/LIVRAISON.md`, niveau Testnet : les tests qui tombent sans le changement, la voie CI, les
   mutations ciblées tuées pour tout ce qui touche la taille d'un ordre, les protections ou un montant affiché, le SHA
   exact poussé.
7. **Permissions — Opus peut, sans revenir** : choisir l'implémentation et le découpage des PR ; créer des branches,
   pousser, ouvrir et merger des PR sous `docs/LIVRAISON.md` ; fermer ou reprendre les PR en brouillon #1258 – #1263
   (construites sur la v4) ; lancer le produit et les scènes de test sur ce Mac ; déposer captures et revues dans
   `openinterests-reviews/51-portfolio-cadrage/build/` ; déployer sur le VPS Testnet sous l'autorisation permanente du
   2026-11-09, **après UX-P2 pour toute part visible et après la ratification de R6 pour le lot C** ; déployer seule la
   part invisible du lot D (l'ordre de la passe, §1.6) pour la mesurer ; tenir `docs/PILOTAGE.md` à jour à chaque lot.
8. **Permissions — Opus ne peut pas** : pousser sur `main` sans PR ; toucher une exclusion de `docs/LIVRAISON.md`
   (dont `docs/CONTRAT-CAPITAL.md`, `deploy/`, `tests/fixtures/*` validés) sans ratification ; toute opération de
   compte, Mainnet, clé, secret, capital ; activer, désactiver ou archiver une stratégie ; envoyer un message Telegram
   réel ; ajouter une source externe ; ajouter un réglage ou une règle de risque au-delà du §1 ; épingler une référence
   visible avant UX-P2.

## 1 · Le contrat qui borne le code

### 1.1 Navigation
- **Téléphone** : barre du bas **Markets · Search · Portfolio** ; en haut, l'étiquette « Testnet », sans menu (jamais
  « Mainnet » dans les parcours). Search quitte la barre du haut.
- **Ordinateur** : onglets **Markets · Portfolio**, l'icône de recherche, l'étiquette « Testnet » et la puce d'adresse
  « 0x2e50…6ba7 ▾ », qui ouvre le menu du compte : l'adresse et le réseau en tête, puis **Risk · Trade journal ·
  Playbook · Settings** (Stats est une carte de la page, §1.4).
- **Le menu de Portfolio** (téléphone) : le bouton ⋯, rond, sur la ligne de la valeur, ouvre **Risk · Stats · Trade
  journal · Playbook · Settings**. Un seul point d'entrée. Le menu du compte d'aujourd'hui disparaît.
- **Adresses** : `/portfolio/` (Portfolio), `/portfolio/risk/`, `/portfolio/journal/`, `/portfolio/playbook/`,
  `/portfolio/settings/`. `/positions.html`, `/journal.html`, `/profile/capital/`, `/strategies/` répondent par une
  redirection 301 vers leur page, comme `/momentum-breakout/` aujourd'hui.

### 1.2 La tête de Portfolio
- **La valeur** du compte, perps + spot, telle que Hyperliquid la donne : le dernier point de `accountValueHistory`
  de `portfolio` (mesuré le 2026-11-09 : 964,96 $ = perps 65,96 $ + spot 899 $).
- **Les périodes** `24H · 7D · 30D · ALL` = les périodes `day`, `week`, `month`, `allTime` de `portfolio` : des
  fenêtres glissantes terminées à la lecture (§1.4). Téléphone : sous la variation ; ordinateur : à droite de la valeur.
  La période choisie règle la variation, la courbe et Stats ; 24H par défaut au téléphone, 7D à l'ordinateur.
- **La variation** de la période (`+$13.22 24h`) avec un ⓘ sur **chaque** période, qui donne les bornes réellement
  calculées : « from <date hh:mm> to <date hh:mm> » (heure de Paris).
- **La courbe** : `accountValueHistory` de la période, perps + spot ; plate quand la valeur ne bouge pas.
- **Lecture manquante** : tous les chiffres en chargement flou, comme au premier affichage (valeur, variation, courbe,
  tailles, valeurs, P&L, TP/SL, nombre d'ordres), la pilule « New orders paused » affichée, le ⋯ toujours là. Jamais un
  zéro, jamais une valeur ancienne qui a l'air actuelle.
- **Ordres coupés** : une pilule neutre (gris) « New orders paused » sous la variation, sans ⓘ ni cause, dès que
  `state.json` ne dit pas que les nouvelles entrées sont ouvertes : `open` faux, ou le fichier absent, illisible ou plus
  vieux que 120 s (`trader.read_state`, réutilisée telle quelle). Un état inconnu donne la pilule. Aucune modification
  du négociant.
- **Profil de risque incomplet** (un des trois réglages absent, §1.5) : une carte sous la valeur « Risk profile · N of
  3 » avec le bouton « Set my risk », et un point vert sur ⋯ et sur Risk dans le menu (et sur la puce d'adresse à
  l'ordinateur). Les deux disparaissent quand le profil est complet.

### 1.3 Positions
- **Une liste**, puis les ordres : les positions de l'app, puis celles ouvertes hors de l'app (présentes dans
  `clearinghouseState` sans fiche, sur les marchés déjà lus, §0ter.3), chacune avec une pilule « Not managed » — jamais
  une section à part (Vincent sur les vrais écrans, 2026-11-10 : « les afficher dans Position comme les autres, quitte
  à mettre un petit label ») ; puis « N pending order(s) ». « No position » quand il n'y a rien. Toucher une ligne ouvre
  la page de l'actif ; aucun geste dans la liste.
- **Ligne au téléphone** (avoirs de pump.fun et Fomo) : logo, nom et étiquette Long / Short / Order ; à gauche la
  taille, puis « TP/SL <tp> / <sl> » ; à droite **la valeur au prix courant** et le P&L en $. Une ligne d'ordre : la
  taille et « Limit <prix> » à gauche, la valeur au prix limite et « Resting » à droite.
- **Ordinateur** : un tableau **Asset · Size · Margin · Entry · Price · TP / SL · P&L** ; Size porte la valeur au prix
  courant dessous, Margin le levier et « isolated » dessous, TP / SL le TP au-dessus du SL. Les ordres : Size, « — »,
  le prix limite et « limit buy · resting », le prix, TP / SL, « — ».
- **TP et SL** : **lus** sur `frontendOpenOrders` pour toute position, de l'app comme ouverte hors d'elle (révision 3.1,
  revue indépendante des vrais écrans du 2026-11-10 : un stop déplacé ou jamais posé s'affichait comme le plan) — le SL
  est le stop reduce-only qui repose, le TP le trigger Take Profit ou la vente limite reduce-only (la Target de l'app) ;
  « — » pour un côté sans ordre, chargement flou si la lecture manque ; jamais le plan présenté comme une protection.
  Aucun R, aucun « at the stops », aucun « To the stop ».
- **Valeur** = taille × prix courant (positions), taille × prix limite (ordres). **P&L** = côté × taille × (prix −
  entrée), le non-réalisé de Hyperliquid. **Margin** = la marge isolée de Hyperliquid.

### 1.4 Stats et Trade journal
- **Stats** de la période choisie : quatre parts, **Trades · Fees · Funding · Open P&L change**. Téléphone : Menu ›
  Stats ouvre une feuille ; ordinateur : une carte à droite de la valeur.
- **Le résultat d'une période** = la dernière valeur de `pnlHistory` de cette période : la variation de la valeur du
  compte hors dépôts et retraits, le chiffre de Hyperliquid. Il compte les trades clos dans la période et la variation
  du latent des positions, ouvertes avant ou pendant la période.
- **Les parts**, bornées aux mêmes bornes : **Trades** = Σ `closedPnl` des fills de clôture de la période ; **Fees** =
  Σ `fee` des fills de la période ; **Funding** = Σ `userFunding` de la période ; **Open P&L change** = la valeur
  affichée du résultat − (Trades − Fees + Funding) affichés, si bien que les quatre parts affichées font le résultat
  affiché au centime (`history_figures.shown`, mergé #1256). Lecture manquante → la part en « — », jamais un zéro.
- **Trade journal** (Menu › Trade journal, `/portfolio/journal/` ; carte des cinq derniers à l'ordinateur avec « All
  trades › ») : **une ligne par trade fermé du compte**, le plus récent en haut. Un trade = les fills d'un marché, de la
  position à zéro jusqu'au retour à zéro. La ligne dit : l'actif et le sens ; le prix moyen d'entrée → le prix moyen de
  sortie (pondérés par la taille) ; la taille ; la date de clôture ; le P&L net = Σ `closedPnl` − Σ `fee` des fills du
  trade ; les frais. Un dépôt n'est pas un trade : aucune ligne de dépôt, aucun filtre. Toucher une ligne ouvre la page
  de l'actif, onglet History.
- **Données** : `portfolio` (au plus une lecture par minute, cache par réseau), les fills paginés (`userFills`, puis
  `userFillsByTime` au-delà de 2 000), `userFunding` (`account_history.py`, mergé #1255). Caches séparés par réseau.
  Hyperliquid rend le funding ancien en agrégats journaliers : l'écart va dans Open P&L change, par définition.

### 1.5 Risk et « Set my risk »
- **Trois réglages** dans `profile.json`, rien d'autre : **Trading capital** (`allocated_usd`, en $, peut dépasser la
  valeur du compte) ; **Max drawdown** (nouveau, `max_drawdown_pct`, en % du capital de trading) ; **Max loss per
  trade** (`risk`, en % du capital de trading). Chacun porte sa propre date ; les écritures de `profile.json` passent
  sous un seul verrou avec celles de Markets et de Notifications.
- **Montants dérivés** : le **mouvement du jour visé** = capital × drawdown ÷ 2,5 ÷ √365 (tradingriot : drawdown
  maximum ≈ 2,5 × volatilité annuelle) ; la **perte max** = capital × max loss ; sa **part du compte** = perte max ÷
  valeur du compte, au dixième de pour cent.
- **Set my risk** : trois écrans plein écran, un chiffre chacun, « Back » et « Testnet » en haut :
  1. « What is your trading capital? » — un champ en $, vide ; une puce « Account $<valeur> » le remplit en un geste ;
  2. « How far can your trading capital fall from its peak? » — un champ en % et les puces 10 % · **20 %** · 30 %
     (20 % présélectionné) ; dessous « $<mouvement du jour visé> daily swing per trade » et un ⓘ : « Sizes each
     trade. Not a limit on your account. » ;
  3. « The most you accept to lose on one trade? » — un champ en % et les puces 0.5 % · **1 %** · 2 % ; dessous
     « $<perte max> per trade · <part>% of account ».
  Chaque Continue enregistre sa réponse (la carte dit alors « 1 of 3 », « 2 of 3 ») ; Save enregistre la dernière,
  puis le toast « Saved » sur Portfolio. Les valeurs des puces sont des choix du produit, hors du contrat.
- **La page Risk** (Menu › Risk, `/portfolio/risk/`) : trois lignes, chacune rouvre sa question :
  « Trading capital · $10,000 › » ; « Max drawdown · 20% · $42 daily swing › » avec le ⓘ de la question 2 ;
  « Max loss per trade · 1% · $100 › » avec « 10.2% of account » dessous. Rien d'autre. Profil incomplet : les lignes
  absentes disent « — » et le bouton « Set my risk » ouvre la première question manquante. Un profil incomplet ne
  bloque aucun trade (§1.6).
- Le sens du drawdown, et le seul : **une tolérance qui guide la taille de chaque position, prise seule ; jamais un
  plafond du drawdown du compte** (plusieurs positions, ou un risque forcé, peuvent le dépasser). Max loss per trade :
  la perte si le stop est exécuté à son prix, hors glissement.

### 1.6 La taille d'un ordre
```
daily_target  = trading_capital × max_drawdown ÷ 2.5 ÷ √365
asset_vol_1d  = ATR14(1D, Wilder) ÷ close                Mainnet daily candles, read at the quote, frozen with it
max_loss      = trading_capital × risk
size_stop     = max_loss ÷ |entry − stop|                 existing
size_capital  = trading_capital ÷ entry                   existing
size_move     = daily_target ÷ (entry × asset_vol_1d)     new
size          = floor_to_step( min(size_stop, size_capital, size_move) )
forced risk   = r, 0 < r ≤ max_loss, this trade only:  size = floor_to_step( min(r ÷ |entry − stop|, size_capital) )
each term applies when its inputs exist (rev. 3.3):  no max_loss → only a forced risk;  no trading_capital → no
size_capital;  no max_drawdown or no asset_vol_1d → no size_move;  no risk at all → no size
```
- **Par position** : chaque ordre est dimensionné seul, sans dépendre des autres positions ni des ordres au repos.
- **Le risque affiché** du bloc = taille × |entrée − stop|, la valeur du profil par défaut.
- **Le risque forcé** : toucher « Risk ▾ » ouvre une feuille « Risk » : un champ en $ et deux puces, la valeur du profil
  et la perte max ; Confirm applique ce risque à ce trade seulement ; au-delà de la perte max, le bouton dit « Max
  $<perte max> », grisé. Le profil ne change pas. Le risque forcé suit la cotation (gelé avec elle) et se perd à un
  changement d'actif.
- **Un profil incomplet ne bloque pas** (§0quater.6) : chaque réglage s'applique quand il existe (le bloc ci-dessus).
  Sans perte max ni risque tapé, la ligne Risk dit « Set › » et ouvre la même feuille, réduite au champ ; Size dit
  « — » et « Place order » reste grisé, sans phrase. Tant que le profil n'est pas complet, une pastille « Set my risk »
  se tient à gauche de la valeur de Risk et ouvre la première question manquante. **Sans capital de trading**, la
  valeur n'a pas de plafond hors de la marge libre (la règle de marge ci-dessous) ; la fiche scelle la taille du risque
  au prix où le trade a été préparé, et un carnet parti vers le stop demande Confirm à nouveau (« the price moved toward
  the stop »). Aucune part du capital n'est alors dite (TP/SL, messages).
- **Le levier se choisit** (§0quater.6, 7) : « Leverage ▾ » ouvre une feuille comme « Adjust Leverage » de
  Hyperliquid, un champ et un curseur de 1× au **levier maximum de l'actif publié par Hyperliquid** (40×, 10×, 5×…),
  aucun plafond propre au produit. En vigueur par défaut : celui de la règle de marge, le plus haut dont la liquidation
  est au-delà du stop ; le reprendre efface le choix. Un levier choisi dont la liquidation ne serait pas au-delà du
  stop : le bouton dit « Liquidation before stop », grisé, les chiffres restent — jamais abaissé en silence. Le levier
  choisi suit la cotation et l'envoi (`margin.choose`, `isolate`).
- **Sans volatilité lisible pour l'actif, la borne du mouvement du jour tombe** (§0quater.6) : aucune volatilité
  devinée, la taille est celle du stop et du capital ; le trade n'est jamais bloqué. Lisible = au moins 50 bougies journalières
  closes dans `<root>/candles-1d/` (les bougies Mainnet de Markets ; §0ter.1), dont **la dernière bougie journalière
  clôturée attendue** : celle ouverte la veille à 00:00 UTC. Une bougie en cours n'entre jamais dans l'ATR (`atr_pct_last`
  et `candles.require_last_daily`, mergés #1257). Aucune lecture Hyperliquid de plus à la cotation.
- **La nuit** (§0quater.4) : aujourd'hui la passe des faits de 00:20 UTC relit les bougies journalières marché par
  marché, avec les bougies 1h, 4h et 12h qui closent à la même heure ; un marché redevient dimensionnable quand la passe
  l'atteint, jusqu'à ~01:14 (mesuré le 2026-11-09). **Solution retenue, sans nouvelle lecture ni nouveau minuteur** :
  à la passe qui suit la clôture journalière, la passe relit d'abord la queue journalière de chaque marché
  (`daily_cache`, trois jours par marché), puis le reste, en cédant toujours au moteur. **Preuve** : la disponibilité
  réelle mesurée sur le VPS Testnet trois nuits de suite (l'heure où le dernier marché a sa bougie de la veille), dite
  telle quelle à Vincent ; aucune durée promise avant la mesure. Si elle reste longue, une proposition chiffrée remonte
  (un minuteur à 00:01 touche `deploy/`, une exclusion).
- **Le bouton du bloc nomme le blocage**, en grisé : « Insufficient margin » (la règle de marge refuse la cotation) ;
  « New orders paused » ; « Max $… ». La ligne Leverage reste affichée ; Size dit « — » quand la taille n'existe pas.
  Aucune autre phrase.
- La cotation gèle la volatilité et le risque comme elle gèle la taille ; `sendable` refuse si la taille changerait
  (« confirm again »). Marge isolée, au plus le maximum du contrat, liquidation au-delà du stop, marge libre avec 2 % de
  réserve. Les trades de stratégie gardent leur fraction de risque ; le risque forcé ne
  s'applique qu'aux trades manuels.
- **Mutations ciblées obligatoires** : chaque borne prise seule ; l'arrondi au pas ; le facteur 2,5 et √365 ; le
  risque forcé au-dessus de la perte max refusé ; le risque forcé au-dessus de la taille capital borné ; volatilité
  illisible → jamais une volatilité devinée ; sans drawdown → jamais un drawdown par défaut ; sans perte max ni risque
  tapé → aucune taille ; sans capital → jamais un capital par défaut, une quantité scellée ; aucun plafond de levier
  propre ; levier choisi dont la liquidation précède le stop refusé ; levier choisi suivi par la cotation et l'envoi ; volatilité ou risque changé entre cotation et envoi →
  « confirm again ».

### 1.7 La volatilité dans Markets et Data
- **Mesure** : ATR 14 (Wilder) ÷ dernière clôture × 100, **toujours sur 14 bougies journalières**, quelle que soit la
  barre de Markets : la mesure de la taille. La même fonction que `size_move` (`indicators.atr_pct_last`), calculée par
  la passe des faits sur les bougies journalières déjà gardées, aucune lecture de plus ; « unknown » sous 50 bougies,
  jamais affichée.
- **Markets** : colonne et critère de filtre « Volatility », comme RSI 14 ; sous l'en-tête de chaque colonne, sa
  description courte (« Daily price swing, 14 days ») ; « Ranked by » dans l'éditeur de colonne garde ses puces
  validées, sans description (§0quater.7).
- **Data** (page de l'actif) : une ligne « Volatility · 1D », à côté de RSI 14 · 4H et ADX 14 · 4H. Le bloc de trade
  n'a pas de ligne de volatilité.
- Fraîcheur : règles existantes de Markets (passe horaire, faits valides 2 h, capture > 15 min jamais actuelle).

### 1.8 Playbook et Settings
- **Playbook** (Menu › Playbook, `/portfolio/playbook/`) : la page des stratégies d'aujourd'hui dans la grammaire de
  Markets ; la pilule neutre « Strategies paused since <date> » tant que la pause dure (décision du 2026-11-03), les
  interrupteurs cachés pendant la pause ; les lignes, les résultats de référence (« Not taken »), « Drafts · N »,
  « + New strategy » ; la ligne ouvre le Builder ; ⋯ Rename · Archive. Aucune modification du Builder ni du moteur.
- **Settings** (Menu › Settings, `/portfolio/settings/`) : Notifications › (la page existante, dans la grammaire de
  Markets : feuille, Cancel · Save, toast) ; Account (l'adresse courte) ; Network « Testnet » (étiquette). Le risque
  n'y est jamais.

### 1.9 Les mots
- Anglais ; ceux de la v9 : Portfolio, Positions, pending order(s), Not managed, TP/SL, Resting, Risk,
  Stats, Trade journal, All trades, Playbook, Settings, Risk profile, Set my risk, Trading capital, Max drawdown, Max
  loss per trade, daily swing per trade, of account, Saved, 24H · 7D · 30D · ALL, Trades · Fees · Funding · Open P&L
  change, New orders paused, Insufficient margin, Liquidation before stop, Max $…, Set ›, Leverage, Volatility, Daily price swing, 14
  days, Strategies paused since. Aucun vocabulaire de construction (ATR, pivot, state) à l'écran.

## 2 · Les lots

| Lot | Contenu minimal | Exclusions |
|---|---|---|
| **A · Navigation et Portfolio** | barre du bas, onglets et puce d'adresse (§1.1), menu ⋯ et menu du compte, adresses et redirections ; la tête (§1.2 : valeur, périodes, variation et ⓘ, courbe, pilule, carte du profil, chargement flou) ; Positions (§1.3) au téléphone et à l'ordinateur, positions externes et leurs TP/SL lus ; Settings (§1.8) | aucun geste dans les listes ; aucune refonte de la page de l'actif |
| **B · Stats et Trade journal** | Stats (feuille et carte, §1.4) sur `history_figures` ; Trade journal (page et carte) depuis les fills du compte ; preuve de réconciliation | aucune statistique au-delà des quatre parts ; aucun filtre |
| **C · Risk et taille** | `profile.json` (§1.5), Set my risk, page Risk, part du compte, règle de taille et risque forcé (§1.6) dans `testnet.size_at` et la cotation gelée, feuille Risk du bloc, boutons qui nomment le blocage, mutations ciblées ; **mergé après la ratification de R6** | aucun autre réglage |
| **D · Volatility et la nuit** | colonne, filtre et description, ligne Data (§1.7) sur les PR #1262 – #1263 reprises ; queue journalière d'abord à la passe qui suit minuit, et sa mesure (§1.6) | aucune seconde mesure |
| **E · Playbook** | page Playbook sous le menu (§1.8) | aucune modification du Builder ni du moteur |
| **F · Harmonisation et références** | Notifications dans la grammaire de Markets, retrait des CSS propres, captures 400 et 1 280 px des parcours de la v9, auto-revue et revue indépendante, UX-P2, épinglage des références, couverture des surfaces | — |
| **G · Contrat R6** | #1264 : drawdown toléré, risque forcé, pause sans cause, drawdown comme tolérance ; nouvelle empreinte dans `docs/LIVRAISON.md` ; **ratifiée par Vincent, puis mergée par l'agent** | — |

Déjà mergés pour ces lots : `account_history.py` (#1255), `history_figures.py` (#1256), `atr_pct_last` et
`chart.volatility_1d` (#1257). Les PR en brouillon #1258 – #1261 (lot A sur la v4) et #1262 – #1263 (lot D) sont
reprises ou fermées.

## 3 · Fichiers
- Navigation et pages : `momentum_breakout/ui.py` (barre du bas, onglets, puce d'adresse, menus), `pages.py`,
  `trades.py` (Positions, Trade journal), `profile_page.py` et `profile.py` (Risk, Set my risk),
  `strategies/pages.py` (Playbook), `strategies/notifications_page.py`, `scripts/machine/dashboard_server.py`
  (adresses et redirections).
- Taille : `momentum_breakout/testnet.py` (`size_at`), `quotes.py` (gel, `sendable`), `asset_page.py` (feuille Risk,
  boutons), `web_decide.py`, `trader.py` (lecture à l'envoi).
- Volatilité : `strategies/markets_facts.py`, `columns.py`, `markets_filters.py`, `strategies/daily_cache.py`,
  `scripts/machine/markets_facts.py` (ordre de la passe).
- Ordre : D indépendant ; A avant B et E ; C après G pour le merge ; F après tous.

## 4 · Preuves
- **A** : la pilule depuis `state.json` (ouvert, fermé, absent, illisible, périmé) ; le chargement flou sans lecture ;
  une position externe avec TP et SL, un seul, aucun, et une lecture manquante ; les redirections.
- **B** : la réconciliation au centime contre `portfolio` sur 24H, 7D et ALL d'une scène qui contient un trade clos, une
  position ouverte avant la période et un dépôt (parts affichées = résultat affiché) ; le journal regroupe les fills en
  trades (ouverture en deux fills, clôture partielle puis totale, retournement).
- **C** : les mutations ciblées du §1.6, sur la scène de la v9 (capital 10 000 $, 20 %, 1 % : BTC 0,01674, ETH
  0,4105, SOL 3,35, MEME 465, risque forcé 80 $ → 0,02666 BTC) ; vérification contradictoire avant de présenter.
- **D** : le coût de la passe mesuré avant et après ; la disponibilité nocturne mesurée trois nuits.
- Captures des parcours à 400 et 1 280 px dans `openinterests-reviews/51-portfolio-cadrage/build/`, auto-revue et
  revue indépendante avant UX-P2.

## 5 · Checkpoints de Vincent, et rien d'autre
1. **R6** : la ratification du contrat de capital révision 6 (#1264) ; le lot C se merge après.
2. **UX-P2** : les vrais écrans des parcours de la v9 sur scène de test, téléphone puis ordinateur, une validation
   groupée, avec la mesure de la nuit ; puis l'épinglage des références et le déploiement Testnet des parts visibles.
3. Un changement matériel de risque, de périmètre ou de budget, ou la ligne d'arrêt (§6).

## 6 · Budget, ligne d'arrêt
Inchangé par la révision 3 : la v9 retire la liste et les filtres de History, « at the stops », « To the stop »,
Usable et les cartes de tête ; elle ajoute le risque forcé, le Trade journal par trades et le menu du compte. Total
3 750 – 5 050 lignes, 23 – 27 PR, 15 – 19,5 jours ; cible 300 lignes par PR, refus à 450 ; **ligne d'arrêt au jour 24
compté du premier commit du chantier (2026-11-09), soit le 2026-12-02**, sans remise à zéro. Coût récurrent : une
lecture `portfolio` et une lecture des fills par minute au plus, par réseau ; la colonne Volatility sans lecture de plus.

## 7 · Critères d'acceptation, téléphone (400 px) et ordinateur (1 280 px)
1. **Portfolio à un geste** : depuis la barre du bas, la valeur, la variation, les périodes, la courbe et la première
   position sans défiler, à 400 px, avec des chiffres réels longs.
2. **Un seul point d'entrée** : ⋯ ouvre Risk · Stats · Trade journal · Playbook · Settings ; à l'ordinateur la puce
   d'adresse ouvre Risk · Trade journal · Playbook · Settings ; aucun autre bouton dans la tête.
3. **Set my risk** : trois écrans, un chiffre chacun, les puces ; chaque Continue enregistre ; Save → toast « Saved » ;
   la carte et les points verts disparaissent ; la page Risk montre trois lignes avec leurs montants et la part du
   compte ; chaque ligne rouvre sa question.
4. **Taille** : sur la scène de la v9, les tailles du §4.C ; les figures du bloc égales à celles de la cotation
   envoyée ; volatilité illisible ou profil incomplet → l'ordre reste possible (§1.6) ; risque forcé au-delà de la
   perte max → « Max $100 » grisé ; le levier choisi est celui envoyé.
5. **Stats** : pour chaque période, le résultat affiché = `pnlHistory` au centime ; les quatre parts affichées le font ;
   le ⓘ donne les bornes calculées.
6. **Trade journal** : une ligne par trade fermé, P&L net = Σ closedPnl − Σ fee ; aucun dépôt.
7. **États** : la pilule pour `open` faux, absent, illisible ou périmé ; seul `open` vrai et frais l'efface ; sans
   lecture du compte, tout en chargement flou, aucun zéro.
8. **Positions** : valeur au prix courant, P&L, TP/SL lus pour les positions externes ; le tableau ordinateur avec Margin
   et TP / SL ; aucun R.
9. **Volatility** : colonne, filtre et description ; ligne Data « · 1D » ; la même fonction que la taille ; aucune
   lecture ajoutée à la passe ; < 50 bougies → non affiché.
10. **Grammaire et vérité** : aucune phrase posée dans l'interface ; toute précision derrière un ⓘ ; mêmes composants
    que Markets ; `docs/PILOTAGE.md`, ce mandat, le dossier `build/` et les écrans disent la même chose.

## 8 · Exclusions
Création de comptes, connexion de wallet, multi-utilisateur ; social ; multi-venue, spot, alertes personnalisées,
backtest ; corrélations ou risque de portefeuille ; tout plafond de drawdown du compte ; Mainnet ; CoinMarketCap ;
renommage de `research` et `momentum_breakout`.
