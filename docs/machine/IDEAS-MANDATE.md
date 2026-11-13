# Trade Ideas — « Quels sont mes prochains trades, pourquoi, et qu'est-ce que j'attends pour agir ? » — mandat exécutable du builder (Opus) — révision 7 du 2026-11-12

*Amendement du 2026-11-13, décisions de Vincent après la revue des parcours (« Oui à la fusion de Context et Setup.
Appelle le volet "Conditions" » ; « Diagnostic du Builder : maquette validée comme direction » ; « Telegram aligné sur
D2 : oui ») : (1) **trois temps** — **Conditions** (ce qui doit être vrai, regroupé selon les familles de Data, Price en
dernier comme Data), **Trigger**, **Plan** — sur le Builder, la fiche et la carte d'idée ; Context et Setup étaient jugés
de la même façon à la clôture du déclencheur : chaque condition garde son rôle enregistré, sa période, son seuil et son
interrupteur, si bien que les règles, les idées jugées et les idées passées restent les mêmes ; « au moins une
Condition » remplace « au moins un Context » ; (2) **le « Check » du Builder remplace l'aperçu** : à toute heure, sur ce
que la passe horaire a gardé, l'entonnoir Conditions → Trigger (tiennent, ne tiennent pas, données insuffisantes), la
liste des marchés où les Conditions tiennent, l'instant des données ; aucune idée créée ; à part, les idées réellement
produites à la dernière clôture par les règles en service — jugée, données en retard, pas encore jugée, fenêtre passée —,
avec leur version, jamais prêtées au brouillon ; la passe note comment elle a jugé chaque clôture (`how`) ; (3) **le
message Telegram de fin d'un trade** dit le net et le R de History (D2), le funding à part et signé.*

*Amendement du 2026-11-12 au soir, décisions de Vincent au checkpoint UX-I2 (« GO pour terminer les trois points :
navigation, heures et Builder conforme au mandat, en reprenant les composants du Builder déjà validé. Oui également à la
garde à l'envoi, avec sa limite clairement dite ») :
(1) **la garde à l'envoi est ratifiée** — exception à la décision 5 du §13 : à l'envoi d'un ordre préparé, le dernier
carnet lu (ask d'un Long, bid d'un Short) au niveau du stop ou au-delà refuse l'ordre ; elle ne garantit rien d'un
mouvement après cette lecture ; (2) **le Builder du §6.4 reprend les composants du Builder validé** (maquettes 42
rév. 4) : Context et Setup sur les familles, mesures, lectures et niveaux de Data ; le Plan complet du §6.4 dans les
genres de `composition.py`, calculé par les fonctions du composer (`stop_of`, `target_of`) pour les idées comme pour
l'aperçu ; le périmètre réduit (Stop sous la bougie, Target en R) est abandonné ; (3) **Portfolio a des onglets
persistants** (Portfolio · Risk · Trade journal · Playbook · Settings), sans bouton retour, comme Hyperliquid et
pump.fun ; (4) **les heures** : l'âge d'une idée en relatif (« 3h ago »), les instants dans le fuseau de l'appareil.*

*Projet du 2026-11-12, **révision 7, RATIFIÉE par Vincent le 2026-11-12** (« ok ratifié et go », après la revue GPT
ciblée de 7.6, 4/5, dont la seule objection est fermée au §5.5 et à la preuve 13). Rédigée par Opus à partir du relais de
Fable (`HANDOFF-OPUS.md`) et des décisions de Vincent mot pour mot (`DECISIONS-2026-11-12.md`, `-SUITE.md`,
`RETOURS-2026-11-12-PREMIER-JET.md`). Elle remplace la révision 5 (`v6/MANDAT-PROJET-r5.md`), dont elle reprend les
faits vérifiés (§3, §4, §4.1, §8.3 de la r5) sans ses parties périmées (backtest, Watching, cinq stratégies).
Cadrage, maquettes et revues : `openinterests-reviews/55-approach-plan-cadrage/` (`8f32db8` : `index.html` version 7.6,
`REVIEW.md`, `RECAP-GPT.md`, calculs `calcul/`). Maquettes : `index.html`, page https://claude.ai/artifact/RXFnzjDD3qEt59RoMVkFjZ. Revue : `REVIEW.md`.
Là où ce mandat et les maquettes diffèrent, le mandat prime. Base : `main` `4739cdac`, en service
`32d2b879`. Autorité de livraison `docs/LIVRAISON.md`. Code, commits et textes d'interface en anglais.*

**Ratifié : le développement des lots A à G est autorisé dans les niveaux du §10. Aucun Mainnet, aucune clé, aucun
capital, aucun changement du contrat de capital.**

Quatre mots, dits une fois. **Stratégie** : des règles qui produisent des idées. **Idée** : ce qu'une stratégie
active dit d'un marché à la clôture où son déclencheur s'est produit. **Lecture** : une combinaison nommée de mesures
de Data (« Spot + · Perps − », « Price ↓ · OI ↑ ») ; la même définition dans Markets, Data, la carte et le Builder.
**Vue** : l'organisation des colonnes de Markets (« Explore », « My columns »…) ; elle ne produit rien.

## 0 · Le résultat visé

**La destination** (Vincent, 2026-11-12) : « L'app surveille les marchés pour moi. Quand une opportunité se déclenche,
elle me prévient, explique pourquoi et prépare un plan adapté. Je décide. » Le parcours reste **Markets → Asset → bloc
de trade** ; la notification en est une autre entrée.

Un trader ouvre l'app ou sa notification : il voit les idées déclenchées (« Trade Ideas »), chacune par sa thèse et son
sens. Sur l'actif, la carte commence par la décision — plan, RR, « Use this plan » — et le pourquoi chiffré se déplie.
Il décide dans le bloc de trade existant ; le trade garde son origine. Les stratégies se consultent, s'activent et se
modifient au second plan, dans le **Playbook**, sous Portfolio.

| Décision de Vincent (2026-11-12) | Où elle est tenue |
|---|---|
| Stratégies très simples, briques du screener ; pas de sortie par règle déguisée en Target | §2 : trois stratégies dont la sortie naturelle est stop + Target ; les sorties par règle viennent avec le backtest (§12) |
| Backtest : fonction du produit, **reporté** | §12 ; chaque fiche dit « Not evaluated » |
| Faits cohérents avec Data | §3 : toute mesure d'une idée est une ligne de Data ; valeur au déclenchement ≠ valeur actuelle |
| Le déclencheur sur Asset | §5.2 : règle, niveau, unité de temps, instant |
| Une colonne par stratégie, et « Trade Ideas » | §4.2 |
| Le trade manuel reste disponible | §5.3 : le bloc est libre par défaut ; « Use this plan » est un geste |
| Plusieurs idées sur un actif | §5.1 : une carte par idée, jamais fusionnées |
| Pas de versions | §6.3 : Active / Inactive, « Save » vaut pour les prochaines idées |
| Administration au second plan | §6 |
| Pas de filtre de régime ; Watching reporté | §12 |
| Vue « Explore », lectures partagées Markets / Data | §4.1, §5.5 |

## 1 · Les parcours (maquettes `index.html`, téléphone et ordinateur)

1. **« J'ouvre l'app : quels sont mes prochains trades ? »** — Markets, vue Explore : « Trade Ideas » en premier, puis
   les trois lectures des stratégies de départ.
2. **« Je comprends une idée et je prends son plan »** — la ligne → l'actif → la carte → « Use this plan » → le bloc
   rempli, son origine affichée → « Place order » (confirmation existante) → la position, son origine.
3. **« Plusieurs idées, ou je prépare moi-même »** — deux cartes de sens opposés ; le bloc reste libre tant que je ne
   choisis pas ; un rafraîchissement ne change rien.
4. **« Plus tard dans la journée »** — la même idée, son contexte relu : la ligne, la carte et Data disent la même chose
   au même instant.
5. **« Je retrouve une lecture dans Data »** — le bloc « Readings » en haut de Data, au chiffre et à la période de la
   colonne.
6. **« J'ajoute la colonne d'une stratégie »** — le menu de colonne, famille « Ideas ».
7. **« Je consulte et j'administre mes stratégies »** — le Playbook sous Portfolio, la fiche, le Builder, l'interrupteur.

## 2 · Les stratégies de départ — recommandées, à valider

Trois stratégies, **une par famille de Data** (Flows, Positioning, Activity), **toutes actives à l'installation**,
toutes « Not evaluated ». Chacune tient en quatre lignes ; ses mots sont ceux des colonnes et de Data.

| | **Spot bid · Breakout** | **Short build-up · Breakdown** | **Volume spike · Breakout** |
|---|---|---|---|
| Famille | Flows | Positioning | Activity |
| Markets | Perps de Hyperliquid, Volume Perps $ ≥ $5M · 24h, avec une paire spot Binance | Perps de Hyperliquid, Volume Perps $ ≥ $5M · 24h | idem |
| Context | **Spot + · Perps − · 24h** : CVD Spot % > 0, CVD Perps $ < 0, Volume Spot $ ≥ $1M (la colonne existante, mot pour mot) | **Price ↓ · OI ↑ · 24h** : Price % < 0, Open interest % > 0 (la colonne existante) | **Volume × · 24h ≥ 2** |
| Setup | Price % · 24h > 0 | Price % · 7d < 0 | Price % · 7d > 0 |
| Trigger | 4H close above the 20-candle high | 4H close below the 20-candle low | Daily close above the 20-candle high |
| Plan | Entry up to 1 % above the trigger close · Stop under the trigger candle · Target 2 R · valid 6 candles | Entry up to 1 % below · Stop above the trigger candle · Target 2 R · valid 6 candles | idem Long, sur la bougie journalière · valid 6 candles |
| Size | Your risk settings (Profil et contrat) | idem | idem |

**Ce que la donnée montre, et ne montre pas** (les fiches de Data, `metrics.py`, mot pour mot dans l'esprit) :
- *Spot + · Perps −* : sur Binance, les ordres agressifs ont penché à l'achat au spot et à la vente sur les perps. La
  donnée ne dit ni pourquoi, ni quel marché mène, ni ce que fait Hyperliquid. La stratégie ne prétend pas que « le
  spot mène » : elle attend que le prix lui-même confirme (Setup, puis Trigger).
- *Price ↓ · OI ↑* : plus de contrats ouverts pendant une baisse. La donnée ne dit pas quel côté les a ouverts. La
  stratégie ne prétend pas « des shorts entrent » : elle attend une cassure du plus bas de 20 bougies.
- *Volume × ≥ 2* : deux fois le volume habituel à la même heure des jours du même type. Le volume ne dit pas le sens ;
  le Setup (7 jours en hausse) et le Trigger le donnent.

**Leurs noms sont leur thèse, dans le vocabulaire standard des desks** (Vincent, 2026-11-12 : « une description
courte […] qui doit tenir en quelques mots. Ex : covered shorts, long squeeze, sweep of X, reclaim of Y […] à aligner
avec les standards du trading ») : **la lecture, puis le déclencheur**, deux à quatre mots, sans le sens (il est dans la
couleur et le mot Long / Short à côté). Le même nom partout : ligne d'idée, en-tête de la carte, fiche, Builder, colonne
de la stratégie, origine du trade.

| Lecture (définition de la colonne) | Terme standard | | Déclencheur | Terme standard |
|---|---|---|---|---|
| Price ↑ · OI ↑ | Long build-up | | Clôture au-dessus du plus haut de N bougies | Breakout |
| Price ↓ · OI ↑ | Short build-up | | Clôture sous le plus bas de N bougies | Breakdown |
| Price ↑ · OI ↓ | Short covering | | Mèche au-delà d'un niveau puis clôture en deçà | Sweep *(quand ce déclencheur entrera)* |
| Price ↓ · OI ↓ | Long unwinding | | Clôture de retour au-dessus d'un niveau perdu | Reclaim *(idem)* |
| Spot + · Perps − | Spot bid | | | |
| Spot − · Perps + | Spot offer | | | |
| Volume × ≥ 2 | Volume spike | | | |

Les quatre termes prix × open interest sont la nomenclature courante de l'analyse de l'open interest ; ce sont des
**noms de setup**, pas des faits : l'open interest ne dit pas qui ouvre ou ferme. Les descriptions des colonnes et la
carte gardent donc les faits sous le nom (« Price ↓ · OI ↑ · 24h », les chiffres) et le ⓘ de la famille la formulation prudente. « Spot-led » reste exclu (la donnée ne
dit pas quel marché mène, `metrics.py`) : « Spot bid ». Sweep et Reclaim ne décrivent pas les déclencheurs de cette
livraison (des cassures en clôture) : ils n'apparaissent qu'avec leurs déclencheurs. Pour une stratégie créée ou
modifiée, le Builder préremplit le nom depuis sa lecture et son déclencheur ; l'utilisateur peut l'éditer (32
caractères au plus, comme un nom de colonne).

**Pourquoi ces trois.** Elles réutilisent trois lectures que l'app sait déjà afficher et expliquer, un déclencheur
reconnu (le plus haut ou le plus bas des 20 bougies précédentes, Donchian, longueur nommée du Builder) et le plan par
défaut du Builder (stop sous la bougie du déclencheur, Target 2 R, 6 bougies). Leur sortie est stop + Target par
nature : rien n'est converti. Aucune n'a de règle de sortie à juger, donc la livraison ne touche pas au chemin des
sorties.

**Origine des paramètres et limites.** 20 bougies, 2 R, 6 bougies, 1 % : valeurs nommées ou par défaut du Builder ;
Volume Spot $ ≥ $1M : le plancher de la colonne existante ; « ≥ 2 » pour Volume × et $5M : sans source, choisis pour
la lisibilité. **Aucune n'est évaluée ; leur intérêt économique n'est pas établi.** Mesuré sur la scène réelle du
2026-11-12 (§13) : trois idées sur 77 marchés à plus de $5M, toutes hors crypto — une cassure de 20 bougies est rare,
et la colonne doit être lisible vide comme pleine.

**Non retenues pour cette livraison** : « Buy the dip » (RSI 2 / SMA 200 / sortie SMA 5) et « 55-day breakout » (sortie
sur l'extrême de 20 jours) ont une sortie par règle : elles arrivent avec les sorties par règle et le backtest (§12).
« Price ↑ · OI ↓ · Short » (version 6) mariait une hausse sur 24 h à une cassure de plus bas : presque incompatibles,
remplacée par « Price ↓ · OI ↑ ».

## 3 · Un seul vocabulaire, une seule logique de données

- **Les quatre temps**, mêmes mots sur la carte, la fiche et le Builder : **Context** (des lectures et mesures de Data,
  relisibles), **Setup** (une ou deux mesures de Data, relisibles), **Trigger** (un événement à une clôture : sa règle,
  son niveau, son unité, son instant — jamais relu), **Plan** (entrée, stop, Target, validité). Le Builder d'une
  stratégie simple montre ces quatre volets ; « Entry » n'y est plus un volet mais la première ligne du Plan.
- **Toute mesure d'une idée est une ligne de Data** : même nom, même période, même source, même format (`metrics.py`).
  Les trois stratégies n'utilisent que des mesures déjà affichées dans Data — aucune mesure nouvelle au registre.
- **Le niveau du déclencheur n'est pas une mesure de Data** : un événement ne se relit pas (`roles.py`). Il est sur la
  carte et tracé sur le graphique.
- **Les lectures** ont une définition, celle de la colonne existante (`columns._PROPOSED`) : la colonne, le bloc « Readings »
  de Data, le Context de la stratégie et la condition du Builder lisent la même fonction.
- **Valeur au déclenchement, valeur actuelle.** L'idée enregistre, à sa naissance, chaque valeur jugée et son instant
  (le produit ne garde aucun historique de mesure). La carte montre les deux.
- **Les idées se jugent sur les bougies closes de Mainnet** et les faits de la passe horaire qui couvre la clôture,
  sur les deux réseaux (règle existante des stratégies, `network.py`).

## 4 · Markets

### 4.1 La vue Explore

- **Explore** devient la vue qui s'ouvre pour un profil qui n'a rien gardé, à la place d'« Overview » (qui reste une
  vue). Colonnes : **Trade Ideas · Spot bid · Short build-up · Volume spike** — les idées, puis les lectures qui
  les nourrissent ; au téléphone, « Trade Ideas » s'ouvre en premier.
- **Un profil enregistré n'est jamais modifié** : sa vue et ses colonnes restent ; Explore s'ajoute au menu des vues.
  Pour Vincent (vue « Price × open interest ») : Explore par le menu des vues, ou Trade Ideas ajoutée à ses colonnes
  (famille « Ideas » du menu de colonne) — dessinés, parcours 1 et 6.
  « My columns » reste la vue de l'utilisateur.
- Explore est une vue proposée comme les autres : modifiable, réinitialisable, sans toucher à « My columns ».
- **La barre du téléphone tient sur une ligne** (Vincent, 2026-11-12 : « on devrait arriver à tenir sur 1 seule
  ligne ») : la vue, la période, puis les filtres en icône avec leur nombre (« ⛉ 1 »). La ligne des critères actifs
  (`markets_filters.bar`, `gtags`) disparaît : les critères se lisent et se retirent dans la feuille des filtres, qui
  existe déjà (`data-g="sheet"`). L'ordinateur ne change pas. Amende la barre validée le 2026-11-09 (cadrage 50).
- **L'ordre des vues** : Explore, Overview, Price × open interest, Flows, puis **« My columns » en dernier** (Vincent,
  2026-11-12 : « un thème facultatif »).
- **Une lecture a un nom standard, le même partout, et c'est le titre de sa colonne** (Vincent, 2026-11-12 : « inverser
  l'entête des colonnes : Spot bid en titre et les metrics en description ») : « Short build-up » avec dessous « Price ↓ ·
  OI ↑ », « Spot bid » avec « Spot + · Perps − · Binance », « Volume spike » avec « Volume × ≥ 2 » ; de même dans les vues
  « Price × open interest » (Long build-up, Short build-up, Short covering, Long unwinding) et « Flows » (Spot bid, Spot
  offer). Le même nom dans Data (§5.5), sur la carte et dans le nom de la stratégie. **Le menu de colonne gagne une
  famille « Readings »** avec les lectures de Data que l'on peut classer (les sept du §2, Overbought, Oversold, Trending, Volatility expansion,
Volatility compression ; pas celles du carnet, lu en direct). La condition exacte reste dans l'éditeur (« Combined with »).
  Amende `METRICS-MANDATE.md` §1.5 (noms et descriptions validés à UX-M2) et §0bis (« un nom de colonne décrit des
  faits » ; « aucune lecture sur un actif qui n'est pas Crypto » : ces colonnes montrent aussi des marchés `xyz:`).
- **Au téléphone, le titre de la colonne devient le sélecteur de colonnes** (commentaire de Vincent, 2026-11-12 : des
  onglets qui sortent de l'écran ne fonctionnent pas sur le web mobile). « Trade Ideas ⌄ 1/4 » ouvre la liste des
  colonnes de la vue, dans l'ordre, la courante cochée ; « Edit this column » en est la dernière ligne (le ⌄ du titre
  ouvrait l'éditeur). La barre d'onglets du téléphone est retirée — dans le produit, elle défile mais rien ne dit
  qu'il y a une suite. Vaut pour toutes les vues ; l'ordinateur ne change pas. Amende `METRICS-MANDATE.md` §1.5
  (onglets du téléphone).

### 4.2 Les colonnes d'idées

- Un genre de colonne nouveau, dans le menu de colonne, famille **Ideas** : **Trade Ideas** (toutes les stratégies
  actives) et **une colonne par stratégie active**, nommée comme elle. Mêmes gestes que toute colonne : nom, ordre,
  filtre propre, filtres de la barre.
- **La ligne** : le format des colonnes d'aujourd'hui. À gauche le marché et son prix ; à droite le sens (Long vert,
  Short rouge) ; dessous la stratégie (« Short build-up · Breakdown »), rien d'autre — ni âge, ni unité, ni heure (Vincent,
  2026-11-12 : « à quoi sert-il d'afficher le timeframe et l'heure ici ? on s'en fiche ») : le déclencheur, son unité
  et son heure sont sur la carte. Dans une colonne de stratégie, la ligne ne porte que le sens. Les chiffres de la
  lecture sont dans sa colonne de lecture (Explore) et sur la carte : la ligne reste au format compact décidé.
- **Plusieurs idées sur un marché font plusieurs lignes**, chacune sa stratégie : pas de faux consensus, pas de
  fusion.
- **Ordre** : la plus récente d'abord ; la flèche inverse.
- **Filtres** : ceux de la barre s'appliquent (types, critères) ; le pied de colonne dit le nombre d'idées et celles
  que la barre écarte (« 3 ideas · 2 hidden by filters »), comme le pied d'aujourd'hui (« 15 markets · Hyperliquid »).
- **États, sans phrase** (dessinés, parcours 1) :
  - **aucune stratégie active** (l'utilisateur a éteint les trois de départ) : « No active strategy », « No ideas » et un
    seul geste, **« Choose strategies »**, qui ouvre le Playbook (Vincent, 2026-11-12 : « un parcours pour un user sans
    stratégie […] un placeholder […] ou des stratégies sélectionnées par défaut ») — les deux : actives d'office, et ce
    chemin si on les éteint ;
  - **aucune idée** : « No ideas », le pied « 0 ideas » ;
  - **idées écartées** : le pied les compte, « 3 hidden by filters » ; **marché que le réseau ne traite pas** : « 3 not
    traded on Testnet » (§5.4) ;
  - colonne d'une stratégie inactive : « Inactive » ; clôture pas encore jugée : le chargement flou existant.
- **Format enregistré** : une colonne d'idées est `{"kind": "ideas", "strategies": "all" | [id]}` ; le Profil gagne ce
  genre, avec migration (aucune colonne existante ne change) et le script de la page son jumeau.

### 4.3 La vie d'une idée

- **Naît** à la clôture de son unité où Context, Setup et Trigger sont vrais.
- **Context et Setup sont des conditions d'entrée, jugées à la clôture du déclencheur**, comme pour tout setup ; une
  cassure fait souvent basculer juste après le CVD perps ou le multiple de volume d'une idée. « Now » reste une
  information, sans ✓ ni ✕, et **« Context changed » n'existe pas** (Vincent, 2026-11-12 : « Context changed ? ça veut
  dire invalidée ? Si oui alors il faut juste l'enlever » — ce n'était pas une invalidation ; l'état est retiré).
- **Une idée finit** au premier de ces événements : le prix touche son stop ou sa Target, sa validité se termine
  (6 bougies de son unité), sa stratégie devient inactive, ou son trade est envoyé. Puis elle quitte Markets et la page
  de l'actif ; la position ou l'ordre porte son origine. Si un ordre limite né d'elle est annulé pendant sa validité,
  elle revient.
- **Aucun état « hors de l'entrée »** : « Use this plan » prend l'ordre qui convient au prix (§5.3).

## 5 · La page de l'actif

### 5.1 Les idées

- Au-dessus du bloc de trade (colonne de droite à l'ordinateur, sous le graphique au téléphone) : **une ligne par
  idée** (stratégie et sens), **une seule ouverte à la fois** ; l'idée par laquelle on arrive est ouverte. Deux
  idées de sens opposés restent deux lignes.
- Aucune idée : rien n'apparaît ; la page est celle d'aujourd'hui.

### 5.2 La carte

**La carte commence par la décision** (Vincent, 2026-11-12 : « En haut : thèse, sens, plan, RR, « Use this plan ». En
dessous, repliés : le pourquoi chiffré […] Le trader pressé lit trois lignes ; l'analyste déplie » ; revue GPT : « le
déclencheur doit rester visible, pas enfoui ») :

- **En-tête** : la thèse (le nom de la stratégie) et le sens.
- **Plan** : Entry (« ≥ $3,927.6 », la borne du plan), Stop, Target, **RR · gross** — indicatif, sans frais ni funding,
  celui de l'ordre que « Use this plan » préparerait au prix du moment (§5.3) —, **« Idea valid until »** (la validité de
  l'idée, jamais celle de l'ordre).
- **« Use this plan »**. Aucun lien vers la fiche : la stratégie se consulte dans le Playbook.
- **« Why »**, une ligne repliée qui garde le déclencheur en vue (« 4H close 09:00 · below $3,971.3 ⌄ ») ; dépliée :
  **Context** et **Setup**, un indicateur par ligne (« un champ = un indicateur »), valeur au déclenchement et « now »
  pour information ; **Trigger**, sa règle, la clôture et le niveau (« $3,967.2 < $3,971.3 »), jamais relu.

Le graphique trace, pour l'idée ouverte, le niveau du déclencheur, le stop et la Target (le composant de lignes du
graphique existant).

### 5.3 « Use this plan » et le bloc

- **Le bloc est libre par défaut** : le brouillon vide d'aujourd'hui, Long et « Market buy » (`web_decide.py`), même
  sous une idée Short. Rien ne l'oriente avant le geste.
- **« Use this plan »** pré-remplit le bloc : le sens, **un ordre limite à la borne d'entrée du plan** (« Limit sell
  $3,927.6 »), le stop, la Target. **La borne tient jusqu'à l'envoi et au carnet** (revue GPT, BLOCKER : un passage au
  marché, « au plus 1 % du prix vu » — `manual.MARKET_CAP` —, pouvait entrer hors du plan près de la borne). Si la
  cotation est dans la borne (le bid pour un Short, l'ask pour un Long), l'ordre s'exécute aussitôt au meilleur prix sans
  dépasser la borne ; sinon il attend (« Pending order »).
- **Les chiffres du bloc** : quand l'ordre est exécutable, **RR et risque sont estimés à la cotation complète** et le
  disent (« ≈ ») ; sinon ils sont à la borne. La taille suit la règle existante d'un ordre limite (à la limite, les trois
  bornes du contrat, `testnet.size_at`). **Le remplissage réel se lit sur la position**, jamais présenté comme acquis
  avant.
- **Deux lignes de plus avant « Place order »** :
  - **Funding** — payer ou recevoir, et le coût indicatif **par journée de position ouverte**, sur la taille proposée,
    **à taux et notionnel constants** (« pays ≈ $5.04/day » pour le Long NATGAS de $307.27 au taux lu de 0.0683 %/h, face
    à $9.64 de risque au stop ; « receives ≈ $0.09/day » pour le Short GOLD), **et en R par jour** (« ≈ 0.5R/day » pour
    NATGAS). Un ordre non rempli ne paie rien ; la validité de l'idée n'est pas une durée de détention, et aucun coût
    total du plan n'est affiché (revue GPT). Un taux lu, pas une prévision. Le RR reste **brut** (« RR · gross »).
  - **Sur la carte**, une ligne « Funding » n'apparaît que lorsque ce coût dépasse 0.1R par jour de position ouverte
    (« pays ≈ 0.5R/day ») : une règle d'affichage, pas une limite de risque (revue GPT : acceptable).
  - **Order · Good till cancelled** — la durée de l'ordre, distincte de « Idea valid until » sur la carte (revue GPT :
    « l'utilisateur peut attendre une annulation qui n'arrivera pas »).
- Le Profil dimensionne comme pour tout trade manuel. **Rien d'autre** (Vincent : « Si le user clique sur Use this plan,
  alors le bloc trade est pré-rempli et le user clique sur Place order ») : ni bandeau d'origine, ni ✕. L'origine est
  enregistrée avec le trade et se lit sur la position ou l'ordre.
- **La validité de l'idée n'annule pas l'ordre** : un ordre en attente est celui de l'utilisateur, il l'annule ou le
  modifie comme aujourd'hui ; il porte son origine (dessiné, parcours 2). **S'il est annulé pendant la validité de
  l'idée, l'idée revient** (son stop et sa Target n'ont pas été touchés).
- **Modifier un prix** à la main garde l'origine : le trade est né de cette idée, ses prix sont ceux de l'utilisateur.
  Les règles enregistrées avec le trade sont celles de l'idée ; les prix sont ceux envoyés.
- **Rien n'écrase la préparation** : ni le rafraîchissement sur place, ni un rechargement, ni une nouvelle idée, ni
  le changement de contexte d'une idée. Règle existante gardée : arriver d'une autre page repart d'un bloc vide
  (`/api/asset/leave`), y compris par la ligne d'une idée : l'arrivée ouvre la carte de cette idée et laisse le bloc
  vide.
- **Un trade né d'une idée retire l'idée** (Vincent, 2026-11-12 : « pourquoi garder ce bloc si le trade de l'idée est en
  cours ? ») : dès que l'ordre est envoyé, l'idée quitte la page de l'actif et Trade Ideas ; la position dit son origine.
  Un seul trade vivant par actif (règle existante) : tant qu'il vit, les autres idées de l'actif restent consultables,
  sans « Use this plan ».
- Depuis Markets : **trois appuis jusqu'à l'ordre** — la ligne, « Use this plan », « Place order » (puis la
  confirmation existante).

### 5.4 Testnet

Le trade né d'une idée est un trade manuel : il garde les prix de Testnet, sans rapprochement des deux réseaux (règle
du 2026-11-03), et ses gardes (le stop du bon côté du prix, la taille minimale).
- **Le prix du réseau de l'ordre décide** si l'ordre limite à la borne (§5.3) part aussitôt ou attend, du RR affiché sur
  la carte et dans le bloc, et de la taille. Le plan (niveaux, stop, Target) reste celui des bougies de Mainnet. Si ce prix est au-delà du
  stop, « Use this plan » n'apparaît pas et le bloc donne sa raison existante (« the price is not below the stop »).
- **Un marché que le réseau ne traite pas** (les marchés `xyz:` sur Testnet, constaté le 2026-11-12 : `_traded_here`
  lit `meta` sans `dex`) : **ses idées ne sont pas montrées dans Trade Ideas sur ce réseau** et le pied le dit (« 3 not
  traded on Testnet », dessiné) ; ouvert par un autre chemin, l'actif garde l'état existant, le bloc grisé « Not traded
  on Testnet », la carte sans « Use this plan ».
- **Constat sur la scène** : le 2026-11-12, les trois idées réelles étaient sur des marchés `xyz:`. Sur Testnet, Trade
  Ideas était donc vide. Les parcours « Use this plan » sont montrés comme sur Mainnet ; au checkpoint, une scène de
  test étiquetée les rejoue si aucune idée ne tombe sur un marché crypto (§10).

### 5.5 Data : les lectures, sans rien retirer

La Data du produit (validée le 2026-11-11, `METRICS-MANDATE.md` §1.6) **garde sa structure** : périodes en tête,
familles, ordre, valeurs. Seul ajout : **un bloc « Readings » en haut, sous les cases de période**, une ligne par famille
qui a une lecture, au format des lignes de Data (Vincent, 2026-11-12 : « c'est trop enfoui […] ressortir les
interprétations en haut de la section […] un bullet point par type ») :
- **Activity** : « Volume spike » (Volume × · 24h ≥ 2) ;
- **Price** : « Overbought » / « Oversold » (RSI 14 · 1D ≥ 70 / ≤ 30, seuils de Wilder) ; « Trending » (ADX 14 · 1D ≥ 25,
  Wilder) ;
- **Positioning** : « Long build-up », « Short build-up », « Short covering » ou « Long unwinding » ;
- **Flows** : « Spot bid » ou « Spot offer », avec le plancher de $1M de la colonne ;
- **Risk & liquidity** (Vincent, 2026-11-12 : « il est intéressant de les comparer avec l'historique pour les lire ») :
  « Volatility expansion » / « Volatility compression » quand la volatilité (ATR 14 ÷ clôture, la mesure du produit) vaut
  au moins 1.5× ou au plus 0.7× sa médiane sur **90 valeurs journalières valides, toutes antérieures à la valeur
  comparée** (revue GPT de 7.6) — l'historique existe, ce sont les bougies journalières déjà gardées ; avec moins de 90
  valeurs valides, ni « × usual · 90d » ni lecture de volatilité ; la ligne Volatility dit aussi « 4.9× usual · 90d » ; « Bid-heavy book » /
  « Ask-heavy book » quand OB depth ±5% vaut au moins +30 % ou au plus −30 % — **valeur du moment seulement** : le
  carnet est lu en direct par le navigateur, aucun historique n'existe. Seuils sans source, à ratifier.
  **Sans historique dans le produit** (donc sans lecture comparée) : funding et open interest (reportés au mandat
  métriques).
Pas de lecture, pas de ligne ; aucune étiquette n'est insérée à côté d'une valeur ; les lignes changent avec leurs
conditions et la période. **La famille Price gagne les moyennes mobiles et les VWAP glissantes** (Vincent, 2026-11-12 : « tu peux ajouter les EMA
ou SMA pertinentes dans cette section ? », « j'utilise aussi la 50 W SMA, 200 D SMA, 200 W EMA », « es tu capables
d'ajouter les rolling VWAPs ? ») : **EMA 20 · 1D, EMA 50 · 1D, SMA 200 · 1D, SMA 50 · 1W, EMA 200 · 1W, VWAP 1D, VWAP
7D, VWAP 30D**, chacune avec l'écart du prix (« $0.15061 · price −14.0% »).
- **Une ligne n'existe que lorsque l'historique suffit** (Vincent : « si elle n'est pas dispo tu ne l'affiches pas. Tu
  l'affiches lorsqu'elle devient dispo ») : 200 bougies journalières, 50 ou 200 hebdomadaires. Ni « — », ni mention.
  Le 2026-11-12 : EMA 200 · 1W n'existe que pour les marchés anciens (BTC : 376 semaines) ; SMA 50 · 1W manque sur GOLD
  (47 semaines) et NATGAS (43).
- EMA du produit (`indicators.ema_last`) ; SMA et VWAP nouvelles au registre (`metrics.py`), sur bougies clôturées de
  Hyperliquid (journalières, hebdomadaires, horaires).
- **VWAP** = Σ prix typique × volume ÷ Σ volume sur les 24, 168, 720 dernières bougies horaires clôturées : une
  approximation par bougies, pas par transactions (dit dans le ⓘ de la famille). **La fenêtre doit être couverte en
  entier** (revue GPT de 7.6) : 24, 168 ou 720 heures consécutives, bougies closes, sans trou ; sinon, pas de ligne
  pour cette période. Aucune ligne sur le graphique dans
  cette livraison.
- Pas de lecture tirée de ces niveaux dans cette livraison.

Les quatre cases de période en tête de Data portent le libellé **« Price % »** (Vincent, 2026-11-12 : « il s'agit du
prix ? −2,6 % sur 24h ? ce n'est pas clair ») : elles montrent la variation du prix et choisissent la période des mesures
en dessous ; aucune phrase n'est ajoutée. Aucune causalité, aucune prédiction : le ⓘ de la famille
garde ses « Common readings », réservées aux actifs « Crypto » ; le bloc « Readings » nomme un setup standard, comme le titre de la
colonne, et vaut pour tout actif que la colonne montre. Amende `METRICS-MANDATE.md` §1.6.

### 5.6 La notification, une autre entrée

Une **notification utile par nouvelle idée, jamais deux fois** : son marché, son sens, sa thèse et un lien qui ouvre
l'actif sur sa carte. Elle n'autorise ni n'envoie aucun ordre ; pas d'Approve, rien d'autre qu'un lien. **Elle réutilise
le canal et les préférences existants** : le récapitulatif d'opportunités (`recaps.py` : « At each close » par défaut, un
message par clôture, une ligne par idée nouvelle ; ou « At chosen times ») et l'interrupteur par stratégie
(« Strategies · In recaps »). Les ordres, remplissages, protections et alertes restent immédiats, comme aujourd'hui.

**Ce qui change dans le code** (vérifié, revue du 2026-11-12) :
- **L'expéditeur** est `recommendations_telegram.py` : il envoie aujourd'hui les propositions (avec Approve) et ne
  renvoie jamais une proposition déjà écrite dans `intentions.jsonl` (lignes « PROPOSEE », l. 1029–1031). Sans
  proposition, **l'idée gagne sa propre trace « notifiée »** (son identifiant, l'instant, le récapitulatif), qui fait
  la règle « jamais deux fois », y compris après un redémarrage.
- **La page des préférences** (`notifications_page.render`) liste aujourd'hui `activations.running` — les versions
  « active » seulement ; une version « observée » n'y est jamais (`activations.py:67`). Elle lit désormais les
  stratégies actives au sens de cette livraison (§6.3), avec leur sens et leur unité. **La page change donc**, à la
  marge (dessiné, parcours 0).
- **Le récapitulatif ne porte plus que des idées** : plus de propositions avec Approve.

**Amende** l'exclusion « pas de message Telegram pour une idée » de la révision 6 initiale, le §6.3 (« aucun message »)
et la preuve 7 du §11.

## 6 · Le Playbook, au second plan

### 6.1 Le Playbook, à sa place

Le Playbook **reste sous Portfolio, et la navigation ne change pas** : Markets · Search · Portfolio au téléphone,
Markets · Portfolio à l'ordinateur (Vincent, 2026-11-12 : « pas sûr que Strategies est sa place ici. Un user n'ira
quasiment jamais là […] ça a l'air redondant »). Une seule page liste, active et modifie les stratégies : la sienne.

- **La liste** : « Active » puis « Inactive » ; chaque ligne, le nom — sa description courte (« Short build-up ·
  Breakdown ») — et dessous, en gris, son sens et son unité (« Short · 4H », Vincent 2026-11-12), son interrupteur. La
  famille de données reste sur la fiche. « + New strategy » en bas.
- Les **douze stratégies existantes** sont listées « Inactive », leur format gardé, et **ne s'allument pas dans cette
  livraison** : leur interrupteur est grisé (une structure A–B–C ou une entrée qui attend un déclencheur ne tient pas
  dans une idée). Elles restent lisibles et « Duplicate » en fait une stratégie simple à compléter.

### 6.2 La fiche

Le nom et l'interrupteur ; les quatre temps en lignes ; « Size · Your risk settings » ; **« Evaluation · Not
evaluated »** ; « Your trades » (le nombre, ouvre le Journal filtré) ; « Edit » et « Duplicate ».

### 6.3 Active, Inactive, sans versions

- **Active** : jugée à chaque clôture de son unité ; ses idées s'affichent et sont notifiées (§5.6). **Aucune
  proposition, aucune carte avec Approve, aucun ordre.** Le mot s'appuie sur l'état « observée » du registre (le jugement sans proposition) ; l'état
  « active » d'aujourd'hui (propositions et cartes Telegram avec Approve) n'est plus proposé à l'écran, son code est
  conservé.
- **Pas de versions à l'écran** : disparaissent « v1 », « Apply », « Not live », « Observed », « Observe ». **« Save »**
  enregistre et vaut pour les prochaines idées. Les idées déjà nées gardent leurs règles jusqu'à leur fin ; les ordres
  et les positions ne changent jamais.
- **Ce qui est gardé sans être administré** : chaque idée et chaque trade enregistrent les règles utilisées et leur
  empreinte ; le magasin garde déjà chaque état enregistré d'une stratégie. Rien de plus n'est montré.

### 6.4 Le Builder d'une stratégie simple

Les volets **Context · Setup · Trigger · Plan**, les mêmes que la carte. Context et Setup : des mesures de Data et les
lectures, rangées par les familles de Data. Trigger : la clôture au-delà du plus haut ou du plus bas de N bougies
(20 ou 55), sur 4H ou Daily. Plan : Entry (limite en %), Stop (sous la bougie du déclencheur, extrême de N bougies,
niveau, %), Target (R, niveau), validité (bougies). L'en-tête : le nom, l'interrupteur, « Save ». L'aperçu existant
reste. Le Builder des stratégies existantes ne change pas.

**« + New strategy »** (dessiné, parcours 7) ouvre ce Builder vide. Le nom s'écrit de lui-même à partir de la lecture
et du déclencheur choisis (« Short covering · Breakout », table du §2), modifiable ; « Save » l'enregistre Inactive ;
l'interrupteur l'allume.

## 7 · Le trade et son origine

- **Un trade né d'une idée est un trade manuel au sens du contrat** (R6) : confirmé par l'utilisateur, dimensionné
  par le Profil, jamais bloqué par un profil incomplet. Aucune révision du contrat n'est nécessaire : aucune sortie par
  règle, aucun ordre sans Target, aucune décision de l'app.
- **L'enregistrement du trade manuel gagne l'origine** (aujourd'hui aucune, `manual.py`) : l'identifiant de l'idée,
  le nom de la stratégie et ses quatre temps tels qu'ils étaient à la naissance de l'idée, et leur empreinte. **La
  garde `test_no_module_of_the_order_path_reads_the_observed_folder` reste entière** : les idées sont produites et
  lues hors du chemin d'ordre (la mécanique « observée », `research/observed.py`, hors de la clôture d'imports) ; au
  geste « Use this plan », la page copie l'origine dans le brouillon (`prepared.py`), qui la transmet à
  l'enregistrement sans jamais lire le dossier des idées.
- **La position, l'historique et le Journal disent l'origine** : « Short build-up · Breakdown » sur la ligne d'origine ;
  un trade libre ne dit rien (comme aujourd'hui).

## 8 · Ce qui existe, ce qui s'ajoute

| Besoin | Aujourd'hui (vérifié) | Ajout |
|---|---|---|
| Une mesure ou une lecture en Setup | Un Setup est un événement ; une condition ne l'est pas (`roles.py`) ; un signal sans Setup est refusé (`configuration.py`) | Le format simple : Context et Setup = conditions, Trigger = l'événement (le Setup événementiel d'aujourd'hui), Entry au Plan |
| CVD Perps $, Volume ×, Price % > 0 dans le Builder | Pas des conditions du Builder ; `m.change` n'a pas « above » | Trois conditions au catalogue, sur les définitions du registre de Data |
| Les lectures comme conditions | Définies seulement comme colonnes (`columns._PROPOSED`) | Une fonction de lecture partagée par la colonne, Data, la stratégie et le Builder |
| Champs de risque d'une stratégie | Obligatoires et dans l'empreinte (`document.py`) | Absents d'une stratégie simple : « Your risk settings » |
| Jugement sans proposition | État « observée » du registre ; garde `test_an_observed_version_alone_issues_no_recommendation_no_card_no_markets_row` | « Active » = observée ; l'idée apparaît dans Markets : la garde est réécrite (amendement du lot 3 de `SWING-PRODUCT-MANDATE.md`) |
| Valeur au déclenchement | Aucun historique de mesure ; `markets-facts.json` réécrit à chaque passe | L'enregistrement de l'idée porte ses valeurs et leur instant |
| Une colonne d'idées | Une colonne = un classement numérique (`columns.py`) | Le genre « ideas », sa migration, son script |
| Origine d'un trade manuel | Aucune (`manual.py`) | Origine + quatre temps + empreinte |
| Le bloc rempli par un plan | Brouillon par actif (`prepared.py`) ; aucune origine | Le brouillon porte l'origine, sans rien afficher |
| Playbook | Sous Portfolio, versions visibles | À la même place, Active / Inactive, sans versions |

**Modules de l'empreinte du négociant.** La clôture d'imports du chemin d'ordre (`campaign.order_path_closure` avec
`unit_scripts()`, 134 modules sur `4739cdac`) contient **tout le paquet `strategies/`** (dont `catalogue.py`,
`roles.py`, `document.py`, `composition.py`, `composer.py`, `configuration.py`, `registry.py`, `store.py`,
`engine.py`, `evaluate.py`, `editor.py`, `markets_facts.py`), ainsi que `columns.py`, `metrics.py`, `ui.py`,
`trade_view.py`, `web_decide.py`, `prepared.py` et `manual.py`. **Chaque lot, de A à F, en touche.** Une autorisation
analogue au §0quinquies du mandat métriques est demandée pour tous les lots (décision 5 du §13) : affichage,
métadonnées, format et catalogue des stratégies, jugement des idées sans proposition, enregistrement de l'origine —
**jamais une règle de risque, de taille ou d'exécution, jamais le retour des propositions ou des cartes Telegram,
jamais un affaiblissement de l'empreinte ou d'une autorisation** ; chaque module changé est journalisé au redémarrage
du négociant (`code_running`), comme tout déploiement.

## 9 · Documents amendés à la ratification

Amendés le 2026-11-12, avec ce mandat ; chacun porte en tête une ligne datée qui renvoie ici.

- `docs/PILOTAGE.md` §1 et §2 : la pause des stratégies (2026-11-03) est levée **pour les idées** ; aucune proposition
  ni carte Telegram avec Approve ne revient.
- `docs/machine/SWING-PRODUCT-MANDATE.md`, lot 3 : « rien dans Markets, rien dans Telegram » pour une version observée
  devient « ses idées dans Markets, sur la page de l'actif et dans le récapitulatif ; jamais d'intention, de carte
  Approve ni d'ordre » ; le dossier observé reste hors du chemin d'ordre (§7).
- `docs/machine/METRICS-MANDATE.md` :
  - §0bis, « un nom de colonne décrit des faits » : une colonne de lecture porte le nom standard de sa lecture (§2,
    §4.1), ses mesures en description ; une colonne d'idées montre son sens en vert ou en rouge ; les autres colonnes
    gardent la règle ;
  - §0bis, « aucune étiquette de régime » : les lectures standard du §5.5 (Overbought, Oversold, Trending, Volatility
    expansion / compression, Bid- / Ask-heavy book) sont permises, une ligne par famille, sans couleur d'alerte ;
  - §0bis, « aucune lecture crypto sur un actif qui n'est pas Crypto » : les lectures de prix et d'open interest
    valent pour tout actif ; Spot bid et Spot offer restent réservées aux cryptos (Binance) ;
  - §0bis, « aucune lecture réseau ajoutée » : Data lit les bougies hebdomadaires et horaires des moyennes et des VWAP
    (§5.5) ; la passe horaire n'ajoute que le jugement des idées, sa durée bornée par la preuve 12 ;
  - §1.5 : Explore, vue d'ouverture d'un profil vide ; ordre des vues ; noms des colonnes de lecture ; au téléphone,
    le titre de colonne en sélecteur à la place des onglets ;
  - §1.6 : le bloc « Readings » en tête de Data, le libellé « Price % », les moyennes mobiles et VWAP, la volatilité
    contre son historique.
- `openinterests-reviews/50-markets-global-filters` (barre validée le 2026-11-09) : au téléphone, la barre tient sur
  une ligne, les critères actifs dans la feuille des filtres (§4.1).
- `docs/CONTRAT-CAPITAL.md` : **inchangé**.

## 10 · Lots et budget

| Lot | Contenu | Niveau (`LIVRAISON.md`) | Lignes, tests compris |
|---|---|---|---|
| A · Format et catalogue | Stratégie simple en quatre temps ; trois conditions ; la fonction de lecture partagée ; les trois stratégies de départ, actives à l'installation | sans capital, modules de l'empreinte | 400 – 550 |
| B · Juge des idées | « Active » = observée ; naissance à la clôture, valeurs au déclenchement, validité, stop ou Target touchés ; plusieurs idées par marché ; dans la passe horaire | sans capital, modules de l'empreinte | 450 – 650 |
| C · Markets | Le genre « ideas », Trade Ideas, colonnes par stratégie, famille « Ideas » du menu, migration, script, filtres et pied, états vides ; Explore ; au téléphone, le sélecteur de colonnes à la place des onglets | sans capital, modules de l'empreinte | 600 – 850 |
| D · Page de l'actif | Lignes d'idées et carte ; graphique ; dans Data, bloc « Readings », moyennes mobiles (1D et 1W), VWAP glissantes (1D, 7D, 30D), volatilité contre son historique | sans capital, modules de l'empreinte | 700 – 1 000 |
| E · Use this plan et origine | Le bloc pré-rempli (ordre limite à la borne du plan), l'origine portée sans bandeau, rien n'écrase ; origine sur l'enregistrement manuel ; position, historique, Journal | **Testnet** (`prepared.py`, `manual.py`) : mutations ciblées, SHA exact | 300 – 450 |
| F · Playbook | Liste, fiche, interrupteur, plus de versions à l'écran, Builder en quatre volets | sans capital, modules de l'empreinte | 450 – 650 |
| E+ · Corrections de la revue GPT | Borne d'entrée tenue jusqu'à l'envoi (ordre limite à la borne), chiffres estimés à la cotation complète, lignes Funding et Order, « Idea valid until » ; carte centrée sur la décision, « Why » replié | **Testnet** (chemin d'ordre) | 250 – 400 |
| G · Notification | `recommendations_telegram.py` envoie les idées nouvelles (une ligne chacune, lien vers la carte) ; trace « notifiée » pour « jamais deux fois » ; page des préférences sur les stratégies actives ; plus de propositions avec Approve | sans capital, modules de l'empreinte (`notify/telegram.py`, `recommendations_telegram.py`) ; un envoi réel, donc vérifié sur Testnet | 300 – 450 |

**3 450 – 5 000 lignes · 10 à 14 PR · arrêt au 18e jour après le premier commit** — dont 2 900 – 4 150 pour le périmètre
précédent (moyennes mobiles, VWAP et volatilité comparée de Data comprises), 250 – 400 pour les corrections de la revue GPT, 300 – 450 pour la notification (réestimée : trace
« notifiée » et page des préférences). La révision 5 était à 4 700 – 6 650
avec le backtest (1 050 – 1 450) et les sorties par règle (900 – 1 300), tous deux reportés.

**Ordre** : A → B → (C ‖ D) → E et E+ → G → F. **Un checkpoint, UX-I2** : les vrais écrans (téléphone et ordinateur) des sept
parcours sur Testnet, avec les preuves du §11 et la charge mesurée de la passe horaire. Si aucune idée ne tombe sur un
marché que Testnet traite pendant la fenêtre du checkpoint (cas de la scène du 2026-11-12), le parcours « Use this
plan » jusqu'à l'ordre se montre sur une scène de test étiquetée (« TEST SCENE »), les autres sur les idées réelles. A et B, sans écran, se
mergent seuls sur CI verte et se déploient sous l'autorisation permanente Testnet.

## 11 · Preuves

1. Une même mesure a la même valeur dans Data, la ligne de colonne, la carte (« now ») et le Builder à la même passe ;
   une lecture a la même vérité dans sa colonne, le bloc « Readings » de Data et le Context d'une idée.
2. Une idée ne lit que des bougies closes de Mainnet ; un prix qui touche le niveau sans clôturer au-delà ne déclenche
   pas.
3. La valeur au déclenchement d'une idée ne change jamais ; la valeur « now » suit la passe.
4. « Use this plan » est le seul geste qui remplit le bloc ; un bloc sans geste est le brouillon vide d'aujourd'hui,
   quelle que soit l'idée ouverte ; aucun rafraîchissement, rechargement, nouvelle idée ou contexte changé ne modifie
   une préparation.
4 bis. Le bloc pré-rempli est un ordre limite à la borne du plan : aucun remplissage au-delà de la borne, cotation à un
   pas de la borne comprise (contre-cas : Short GOLD, borne 3927.6, bid 3928) ; ses chiffres disent « ≈ » quand ils sont
   estimés à la cotation ; le funding affiché a le bon signe (payer / recevoir) et la taille proposée.
4 ter. Une idée est notifiée une seule fois, dans le récapitulatif de sa clôture, selon l'interrupteur de sa stratégie ;
   aucune notification ne porte d'Approve ni ne crée d'ordre.
5. Deux idées de sens opposés restent deux cartes et deux lignes ; aucune ne remplit le bloc seule.
6. Un trade vivant sur l'actif retire « Use this plan » ; le second envoi est refusé comme aujourd'hui.
7. Une stratégie active n'émet aucune proposition, aucune carte avec Approve, aucun ordre ; ses idées nouvelles passent
   une seule fois dans le récapitulatif (preuve 4 ter).
8. « Save » change les prochaines idées, jamais une idée née, un ordre ou une position.
9. L'origine enregistrée sur le trade est celle de l'idée au moment du geste, avec ses quatre temps.
10. Un profil enregistré s'ouvre octet pour octet comme avant ; un profil vide s'ouvre sur Explore.
11. Un filtre de la barre n'écarte jamais une idée sans que le pied le dise.
12. La passe horaire avec les trois stratégies actives ne dépasse pas sa durée mesurée de plus de 10 % (référence du
    2026-11-11 : 797 s).
13. Une valeur historique de Data n'existe qu'avec son historique complet (revue GPT de 7.6) : volatilité relative sur
    90 valeurs journalières valides antérieures ; VWAP sur 24, 168 ou 720 heures consécutives closes ; moyennes sur 200
    jours, 50 ou 200 semaines. Contre-cas : 89 valeurs, une heure manquante au milieu de la fenêtre, 199 jours — aucune
    ligne, aucune lecture. Scène du 2026-11-12 vérifiée (`calcul/coverage.py`) : 90/90 et fenêtres complètes pour
    GOLD, INIT, AERO, NATGAS.

## 12 · Hors périmètre, reporté

- **Backtest** (chantier ultérieur : le créateur lance, l'utilisateur consulte résultats et limites) ; **sorties par
  règle** et ordre sans Target (avec lui ; coût et faits : r5 §4) ; **Watching** ; **filtre de régime** ; versions.
- Unités 1h ; entrées qui attendent un déclencheur après le Setup ; structures A–B–C dans une stratégie simple.
- **Le palmarès des idées** (issue Target / Stop / Expired), reporté à une étape suivante (revue GPT : un simple
  décompte peut tromper — Target atteinte avant tout remplissage, stop et Target dans la même bougie, coûts, entrée
  tardive) ; les informations nécessaires à la vie des idées sont conservées ; « Not evaluated » reste.
- Le classement des idées : par fraîcheur seulement. Aucune stratégie n'est modifiée pour produire plus de signaux sur
  Testnet (leur fréquence n'est pas mesurée sur plusieurs semaines).
- Plafond de positions ; addition de risque entre idées.

## 13 · Décisions ratifiées par Vincent le 2026-11-12 — une validation groupée

Recommandations appliquées dans les maquettes, ratifiées en bloc (« ok ratifié et go »).

1. **Les trois stratégies de départ** du §2, actives à l'installation, « Not evaluated ».
2. **Le Playbook reste sous Portfolio** (ta demande), avec la nouvelle liste ; la navigation ne change pas.
3. ~~À trancher~~ **Validée par Vincent le 2026-11-12** (« garde l'idée jusqu'à son stop, valide pour la décision 3 ») :
   plus de « Context changed » ; les conditions se jugent à la clôture du déclencheur ; une idée finit à son stop, sa
   Target, sa validité, l'arrêt de sa stratégie ou l'envoi de son trade.
4. **Explore** comme vue d'ouverture d'un profil vide, à la place d'« Overview » ; colonnes Trade Ideas, Spot bid,
   Short build-up, Volume spike ; « My columns » en dernier ; chaque lecture par son nom standard, titre de sa colonne,
   bloc « Readings » de Data, nom de la stratégie ; pour les seules colonnes d'idées, le sens en vert ou rouge (amende le
   §1.5 et le §0bis du mandat métriques).
5. **Modules de l'empreinte** : autoriser, pour tous les lots (A à G, E+ compris), les changements d'affichage, de métadonnées, de format
   des stratégies, de jugement des idées sans proposition et d'enregistrement de l'origine dans les modules de la
   clôture d'imports (tout `strategies/`, `columns.py`, `prepared.py`, `manual.py`, `recommendations_telegram.py`,
   `notify/telegram.py`…), sans aucune règle de risque, de
   taille ou d'exécution.
6. **« Use this plan » pré-remplit un ordre limite à la borne du plan**, exécuté aussitôt si la cotation est dans la
   borne ; chiffres estimés (≈) à la cotation ; Funding et durée de l'ordre affichés avant « Place order ».
7. **Périmètre et budget** du §10 : **3 450 – 5 000 lignes, 10 à 14 PR, arrêt au 18e jour** — dont corrections de la
   revue GPT 250 – 400, notification 300 – 450, et ajouts de Data 250 – 400 (moyennes mobiles 1D et 1W, VWAP glissantes,
   volatilité contre son historique, lectures de Risk & liquidity, après la revue GPT, sur commentaires de Vincent :
   3 200 – 4 600 sans eux) ; backtest, sorties par règle et palmarès dans un chantier suivant.
8. **La notification** (§5.6) : le récapitulatif existant porte les idées nouvelles ; amende l'exclusion des
   notifications d'idée. Validée dans son principe par Vincent le 2026-11-12.
9. **La carte centrée sur la décision** (§5.2). Validée dans son principe par Vincent le 2026-11-12.

**Scène des maquettes** : Markets servi le 2026-11-12 à 12:07 (Testnet, données de Mainnet ; clôture 4H de 09:00,
clôture journalière de 01:00), relu à 12:32 ; bougies publiques de Hyperliquid ; Profil réel (capital alloué $964.96,
risque 1 %, perte maximale 50 %, marge libre $54.70). Les trois stratégies y produisent **trois idées, toutes sur des
marchés `xyz:`** (GOLD et MSTR Short, NATGAS Long), calculées par `calcul/scene9.py` avec les fonctions du produit.
Le produit ne traite pas ces marchés sur Testnet (« Not traded on Testnet ») : le parcours « Use this plan » est
montré comme sur Mainnet — GOLD : ordre limite à la borne $3,927.6, exécuté aussitôt à la cotation $3,955.0 : 0.145
GOLD ($569.50), risque ≈ $4.29, RR ≈ 4.8, 25× isolated, funding reçu ≈ $0.09/jour ; NATGAS en ordre limite à $3.6320 (prix $3.6389, au-delà) : RR 2.0 — par `testnet.size_at` et
`margin.choose` (`calcul/px_block.py`) — et l'état Testnet réel à part (Trade Ideas vide, « 3 not traded on Testnet »). Les valeurs « au déclenchement » sont lues à
12:07, trois heures après la clôture (dans le produit : à la passe qui couvre la clôture). Illustratifs et dits : la
seconde idée de GOLD (parcours 3) et la position (parcours 2).

## 14 · Non vérifié

- Le funding est un taux lu, pas une prévision : son coût sur la durée réelle d'un trade n'est pas connu d'avance.
- La « cotation » des maquettes est le prix de Markets (mark) ; dans le produit, le bid pour un Short, l'ask pour un
  Long (§5.3). Le remplissage partiel d'un ordre limite suit le comportement existant ; il n'est pas dessiné.

- La durée de la passe horaire avec les trois stratégies (preuve 12) : mesurée au lot B.
- La fréquence des idées sur plusieurs semaines : une seule scène mesurée.
- Les marchés que Testnet ne traite pas, à la date de la livraison.
- Les tailles des lots reposent sur la lecture du code et sur les livraisons comparables (métriques, Portfolio), pas
  sur un essai.
