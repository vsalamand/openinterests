# Mieux comprendre et utiliser les métriques — mandat exécutable du builder (Opus) — révision 4 du 2026-11-11

*Rédigé par Fable. Révisions 1 et 2 : les deux versions du cadrage. **Révision 3 : ratifiée par Vincent le 2026-11-11**
— direction du cadrage version 2 et maquettes validées, arbitrages A1 à A3 pris, un ajustement sur Flows (§0quater).
Cadrage et maquettes validées : `openinterests-reviews/54-metrics-cadrage/` (`d934416` : `index.html` version 2,
`REVIEW.md` ; page https://claude.ai/artifact/XLPKka7FawXwZho4fwBeux). Là où ce mandat et les maquettes diffèrent
(Flows, §1.5), le mandat prime. Base : `main` `0c6c776f`, en service `83775b67`. Autorité de livraison
`docs/LIVRAISON.md` ; niveau de risque : **sans capital** ; pilotage `docs/PILOTAGE.md`. Code, commits et textes
d'interface en anglais.*

*Révision 4 (2026-11-11) : clarification de Vincent sur les modules de l'empreinte du négociant (§0quinquies), qui
lève la contradiction entre §0bis et §1.5 ; rien d'autre ne change.*

*Amendé le 2026-11-12 par `docs/machine/IDEAS-MANDATE.md` §9 (ratifié par Vincent) : noms de lecture en titre de
colonne, lectures standard permises, Explore en vue d'ouverture, sélecteur de colonnes au téléphone, bloc « Readings »,
moyennes et VWAP dans Data. Là où ils diffèrent, `IDEAS-MANDATE.md` prime.*

## 0quinquies · Clarification de Vincent du 2026-11-11 (révision 4)

Ses mots : « Je clarifie la contradiction du mandat : les modifications de présentation, de métadonnées et de calcul
des métriques prévues par ce chantier sont autorisées même lorsqu'elles touchent des modules inclus dans l'empreinte du
négociant. Cette exception ne permet aucune modification des règles de risque, de taille ou d'exécution, ni aucun
affaiblissement des contrôles d'intégrité du code ou d'autorisation. »

1. **Autorisé** : les changements de présentation, de métadonnées (le registre des métriques) et de calcul des
   métriques prévus aux §1 et §2, y compris dans un module que la clôture d'imports du chemin d'ordre atteint
   (`campaign.order_path_closure` : `columns.py`, `markets_filters.py` et les modules qu'ils importent).
2. **Toujours interdit** : toute modification d'une règle de risque, de taille ou d'exécution, et tout affaiblissement
   des contrôles d'intégrité du code (l'empreinte, `campaign.code_identity`) ou d'autorisation. Le §0bis, sauf sa
   phrase sur les modules de l'empreinte, reste entier.
3. Sous l'autorisation permanente Testnet, un module changé est journalisé au redémarrage du négociant
   (`code_running`), comme tout déploiement.

## 0quater · Validation de Vincent du 2026-11-11

1. **La direction du cadrage version 2 et ses maquettes sont validées** (UX-M1). Le prochain checkpoint est la
   validation groupée des vrais écrans de Markets et de Data, avec les résultats des vérifications et la charge mesurée
   du VPS. Pas de nouvelle revue générale ni de retour pour les ajustements ordinaires.
2. **Vues proposées (A1) : oui.** « My columns » conservé intact, plus Overview, Price × open interest et Flows.
3. **Onglets de colonnes au téléphone (A2) : oui.** Toutes les colonnes restent accessibles, y compris avec les noms
   longs et le nombre de colonnes permis dans « My columns » ; l'accès à leur édition est préservé.
4. **Filtre initial (A3) : oui** à « Volume Perps $ ≥ 1 M$ sur 24h », explicitement indiqué dans le filtre. Il est
   modifiable et retirable ; une suppression volontaire reste enregistrée et ne rétablit pas le filtre à la visite
   suivante. Aucun réglage existant n'est remplacé.
5. **Flows, un garde-fou de volume spot** (objection IMPORTANT, à traiter dans le build) : les trois colonnes classées
   par CVD Spot % ont un minimum de volume spot cohérent, visible et modifiable, dont la période est explicite. Un
   petit dénominateur (+990 $ sur 1 000 $ de volume spot, soit +99 %) ne doit pas dominer un classement ; le volume
   perps ou l'open interest ne garantit pas une activité spot suffisante.
6. **Les quatre réserves précédentes sont closes au niveau du cadrage** (comparaison horaire de Volume ×, funding
   historique reporté, vérification des réglages Binance, lectures reformulées) ; leurs preuves restent attendues dans
   la construction (§3).
7. Les autorisations d'intégration et de déploiement suivent ce mandat et `docs/LIVRAISON.md`.

## 0ter · Arbitrages de Vincent du 2026-11-11

1. **Open interest %** (D1) : une seule définition, la variation de la quantité ouverte, sur toutes les sources. Les
   réglages Binance réellement concernés sont vérifiés ; s'il n'y en a aucun, le constat suffit.
2. **Volume ×** (D2) : validé dans son principe — la médiane de fenêtres réellement comparables, qui tient compte du
   rythme de l'actif ; aucun faux signal aux passages vendredi–samedi et dimanche–lundi ; la profondeur annoncée à
   l'utilisateur est celle du calcul de chaque période.
3. **Funding historique** (D3) : reporté. Le funding existant est conservé ; aucune nouvelle collecte dans ce mandat.
4. **Période de Data** (D4) : indépendante, initialisée depuis Markets, sans modifier ensuite Markets ni le graphique.
5. **Explications** (D5) : principe validé ; les textes distinguent observation et interprétation et nomment la venue ;
   les retouches de rédaction ne remontent pas.
6. Les cinq familles et la direction du cadrage sont gardées. Aucun réglage enregistré n'est remplacé
   automatiquement. Le nombre de PR découle des règles de livraison, il n'est pas un objectif.

## 0 · Le résultat attendu

Un trader ouvre Markets sur quatre questions lisibles côte à côte ; il passe à une vue qui isole une situation précise
(prix et positions ouvertes, flux spot et perps) ; il ouvre un actif et y lit ensemble, sur une même période, le prix,
l'open interest, le funding et les flux ; il sait ce que chaque chiffre mesure et sur quelle venue. L'app montre des
faits et, derrière un ⓘ, des lectures possibles. Elle ne conclut jamais à sa place, ne note aucun marché et ne nomme
aucune colonne par un sens de trade.

Preuves, sur les vrais écrans :

1. « My columns » contient exactement les colonnes enregistrées avant le déploiement, et c'est la vue qui s'ouvre.
2. La vue Overview montre Volume ×, Price %, Open interest % et Funding rate % côte à côte, bornés par la barre.
3. Sur la page de BTC, sans changer d'onglet, on lit pour la période choisie le volume et sa comparaison à
   l'habituel, l'open interest, le funding, le flux spot et le flux perps rapportés chacun à son volume.
4. Pour toute métrique, deux gestes au plus donnent ce qu'elle mesure, sa venue et sa fréquence.

## 0bis · Conditions de construction (priment sur toute ligne contraire)

- **Aucune règle de risque, de taille ni d'exécution ne change. Aucun module du chemin d'ordre ni de l'empreinte du
  négociant n'est modifié**, sauf pour la présentation, les métadonnées et le calcul des métriques de ce chantier
  (§0quinquies, révision 4).
- **Aucun réglage enregistré n'est remplacé, réordonné ni complété automatiquement.**
- **Une donnée absente reste absente** : jamais remplacée par une autre venue, une autre période ou un autre actif.
- **Aucun score, aucune note, aucun rang, aucune couleur d'alerte, aucune étiquette de régime.** Le vert et le rouge
  gardent leur seul sens actuel : le signe d'une variation ou d'un flux.
- **Un nom de colonne ou de vue décrit des faits** (« Price ↓ · OI ↑ »), jamais un sens de trade ni une cause
  (« Buy », « Short squeeze », « Smart money »).
- **Aucune lecture crypto sur un actif qui n'est pas « Crypto »** (`columns.TYPES`).
- **Aucun graphique construit par OpenInterests** ; **aucune phrase posée dans l'interface** (un ⓘ par famille).
- **Aucune lecture réseau ajoutée**, ni à l'affichage d'une page ni dans la passe horaire.
- Sont conservés tels quels : la barre de filtres et son unité de temps, le menu d'une colonne et ses champs, la barre
  d'unités du graphique, l'en-tête de la page d'actif, les onglets Data · Position · Orders · History, le bloc de
  trade, l'affichage actuel du funding.

## 1 · Le contrat qui borne le code

### 1.1 Un registre unique des métriques

Chaque métrique porte, à un seul endroit du code : son nom, sa famille, le texte de sa fiche, son unité, sa venue par
défaut et ses autres venues, sa période, sa fréquence (capture de 5 minutes, passe horaire, lecture du navigateur), et
« publiée » ou « estimée ». Le Python et le JavaScript embarqué de Markets, la page d'actif et les fiches lisent ce
registre. Un test refuse une métrique sans fiche complète.

| Famille | Question (texte de la fiche) | Métriques |
|---|---|---|
| Activity | Which markets are busy? | Open interest $, Volume Perps $, Volume Spot $, Volume × (nouveau), Volume %, Spot volume % |
| Price | How is price moving? | Price %, RSI 14, ADX 14 |
| Positioning | How is exposure changing, and at what cost? | Open interest %, Funding rate % |
| Flows | Which way do market orders lean, on spot and on perps? | CVD Spot $, CVD Spot %, CVD Perps $ |
| Risk & liquidity | How much does it move, and can I get in? | Volatility ; OB depth ±5% sur la page d'actif |

### 1.2 Définitions

- **Open interest %** : variation du **nombre de contrats ouverts**, sur toute venue. Binance : `sumOpenInterest` du
  même appel `openInterestHist`, plus `sumOpenInterestValue`. Open interest $ reste la valeur en dollars.
  **Réglages concernés : aucun** — les colonnes et critères enregistrés lus sur la page servie le 2026-11-11 n'ont ni
  source Binance ni condition sur cette mesure. Le builder relit `profile.json` au déploiement du lot A ; s'il trouve
  une colonne ou une condition « Open interest % » de source Binance, il ne déploie pas et le point remonte.
- **Venue visible quand elle n'est pas Hyperliquid** : les lignes de Data et les descriptions de colonnes de CVD Spot
  $, CVD Spot %, CVD Perps $, Volume Spot $ et Spot volume % disent « Binance ».
- **CVD Perps $, sa part** : dans Data, « −2.6% of volume · Binance » — le CVD de la période ÷ le volume en dollars
  des mêmes bougies USDⓈ-M (déjà lues par `binance.deltas_usd`). Un rapport de sommes, comme `spot_cvd_pct`.
- **Fraîcheur** : la ligne « Updated » de Data dit l'heure de la capture et, quand des lignes viennent de la passe
  horaire, l'heure de clôture de leur dernière heure (« Updated 09:07 · hourly data to 08:00 »).
- **Estimation** : Volume Perps $ en 1h, 4h et 7d est dit estimé dans sa fiche ; le 24h est le chiffre de Hyperliquid.

### 1.3 Volume ×

Le volume perps de la période rapporté à son habituel, pour cet actif. La notion suit le volume relatif de TradingView
(« Relative Volume at Time ») ; ses réglages sont des choix produit.

- **1h, 4h, 24h.** Pour chaque heure close de la fenêtre, son habituel est la médiane du volume en dollars (volume ×
  clôture des bougies 1h) de la même heure UTC, les jours de même type que **cette heure** (lundi à vendredi UTC, ou
  samedi et dimanche UTC), parmi les 13 jours précédents. Volume × = somme des volumes des heures de la fenêtre ÷
  somme de leurs habituels. Absent si une heure manque, si une heure a moins de 3 comparables, ou si la somme des
  habituels est nulle. Numérateur et dénominateur sont de même nature (bougies 1h), y compris en 24h.
- **7d.** Somme des 168 dernières heures closes ÷ médiane des 12 blocs précédents de 7 jours clos sans recouvrement
  (bougies Daily du cache, volume × clôture). Absent sous 6 blocs.
- **Ce qui est dit à l'utilisateur** : « two weeks » pour 1h, 4h et 24h ; « twelve weeks » pour 7d.
- Aucune lecture en plus (`KEEP` = 340 bougies 1h ; 24 + 13 × 24 = 336).
- Affichage « 1.4× ». Colonne, critère de filtre, et détail de la ligne Volume Perps $ de Data (« 1.4× usual »).
- Limites acceptées : jours fériés et changement d'heure américain non traités ; trois ou quatre comparables
  seulement pour une heure de week-end.

### 1.4 Le funding

Inchangé : valeur, unités, couleur, emplacements. Aucun contexte historique, aucune collecte. La fiche Positioning dit
que la plupart des marchés crypto restent à un taux de base proche de 11 %/an (143 sur 186 le 2026-11-11).

### 1.5 Markets

**Familles.** L'éditeur de colonne garde ses puces et ses champs ; les puces sont rangées sous les cinq noms de
famille, chacun avec un ⓘ qui ouvre sa fiche. Même rangement dans le menu des critères de la barre.

**Vues** (A1). Un menu en tête de la barre, quatre entrées :

| Vue | Colonnes, dans l'ordre | Règle de chaque colonne combinée |
|---|---|---|
| My columns | les colonnes enregistrées de l'utilisateur | — |
| Overview | Volume × · Price % · Open interest % · Funding rate % | aucune : quatre colonnes à une métrique |
| Price × open interest | Price ↑ · OI ↑ · Price ↓ · OI ↑ · Price ↑ · OI ↓ · Price ↓ · OI ↓ | Price % décroissant (↑) ou croissant (↓) ; Price % et Open interest % au-dessus ou au-dessous de 0 |
| Flows | CVD Spot % · CVD Perps $ · Spot + · Perps − · Spot − · Perps + | Les trois colonnes classées par CVD Spot % (CVD Spot %, Spot + · Perps −, Spot − · Perps +) : Volume Spot $ ≥ 1M. Désaccords : en plus, CVD Spot $ et CVD Perps $ de signes opposés |

- Les colonnes existantes de l'utilisateur deviennent « My columns », octet pour octet, et cette vue reste active chez
  lui. Un profil sans colonnes enregistrées s'ouvre sur Overview, « My columns » vide avec son « + Column ».
- Les trois vues proposées sont faites des champs existants d'une colonne (métrique, ordre, « Combined with »,
  « Column name ») : aucune mécanique de classement nouvelle. Elles se modifient comme toute colonne ; chaque vue
  proposée a « Reset view ». Changer de vue ou modifier une vue ne touche jamais « My columns ».
- Pas de création, de renommage ni de suppression de vue dans ce mandat.
- Toutes les vues partagent la barre (types, unité de temps, critères). Les colonnes suivent l'unité de temps comme
  aujourd'hui ; le funding garde son unité.
- **Ce qui borne les classements, c'est la barre**, jamais une règle cachée dans une colonne.
- **Le garde-fou de volume spot** (§0quater.5) : les trois colonnes proposées classées par CVD Spot % portent la même
  condition « Volume Spot $ ≥ 1M », mesurée sur la période de la colonne (l'unité de temps de la barre), écrite sous
  le titre avec sa période (« Volume Spot $ 24h ≥ $1M ») et modifiable dans « Combined with ». Les critères de la
  barre portent sur les perps et ne la remplacent pas. Preuve : un marché à +99 % de CVD Spot sur 1 000 $ de volume
  spot n'entre dans aucune des trois colonnes.
- **Filtre initial** (§0quater.4) : un profil qui n'a **jamais enregistré** de filtre (aucun `scope_set_at_ms`)
  s'ouvre avec l'unité 24h et le critère « Volume Perps $ ≥ $1M », affiché dans la barre avec la période sur laquelle
  il est mesuré. Il se modifie et se retire comme tout critère ; son retrait est un enregistrement comme un autre :
  une barre vidée volontairement reste vide à la visite suivante, sur tous les appareils. Un filtre déjà enregistré
  n'est jamais touché, complété ni réordonné. Le critère suit la règle en vigueur des critères de la barre (mesurés
  sur l'unité de temps choisie, décision du 2026-11-09) ; ce qui est exigé ici est que sa période se lise dans le
  filtre.

**Colonne combinée, ce qu'elle montre.** Sous son titre, à la place de la description de la métrique, sa règle en
clair (« Price % < 0 · Open interest % > 0 »). Sous la valeur classée de chaque
ligne, la valeur de sa première condition portant sur une autre métrique (« OI ↑ 38.7% », « Perps −$3.7M »). Une
colonne à une seule métrique garde son petit niveau actuel : le volume en dollars sous Volume × et Volume %, l'open
interest en dollars sous Open interest %.

**Téléphone** (§0quater.3). Les colonnes de la vue active en une rangée d'onglets, à la place du titre. Toutes sont
atteignables : la rangée défile horizontalement, un nom long (jusqu'à 32 caractères, `MAX_NAME`) et huit colonnes
(`MAX_COLUMNS`) compris, sans nom tronqué au point de ne plus distinguer deux colonnes ; l'onglet actif est amené à
l'écran. L'édition reste à un appui : l'onglet actif ouvre le menu de sa colonne (métrique, conditions, nom, source,
suppression), et « + Column » reste atteignable. Filtre, ordre et unité du funding gardent leurs contrôles actuels.

**Vers Data.** Un appui sur une ligne ouvre l'actif, comme aujourd'hui ; son onglet Data s'ouvre sur l'unité de temps
de Markets.

### 1.6 La page d'actif, onglet Data

- **Un bandeau de périodes** en tête de l'onglet : quatre cases 1h · 4h · 24h · 7d, chacune avec le Price % de sa
  période. Il s'ouvre sur l'unité de temps de Markets et vaut pour la page ouverte : il ne modifie ni Markets, ni le
  graphique, ni aucun réglage enregistré.
- **Les lignes**, rangées par famille (un filet, le nom, son ⓘ) : Volume Perps $ (détail « 1.4× usual ») · Volume Spot
  $ (détail « Binance ») — RSI 14 · ADX 14 — Open interest % · Funding rate % (comme aujourd'hui) — CVD Spot $ (détail
  « +3.1% of volume · Binance ») · CVD Perps $ (détail « −2.6% of volume · Binance ») — Volatility · OB depth ±5%.
- Suivent la période : les volumes et Volume ×, RSI et ADX par leurs bougies (24h = 1D, 7d = 1W, dit dans le nom de la
  ligne), Open interest %, les deux CVD. Ne la suivent pas et portent leur unité : Funding, Volatility, OB depth.
- Open interest $ et Price % · 24h quittent la liste : l'en-tête de la page les montre déjà.
- Une ligne dont la valeur n'est pas lue n'existe pas ; une famille sans ligne n'existe pas.
- Le composant de liste actuel (`clist`) ; à l'ordinateur, les familles sur deux colonnes.

### 1.7 Les fiches ⓘ

Une fiche par famille, dans la fenêtre modale existante : la question, puis pour chaque métrique son texte, sa venue et
sa fréquence. Pour un actif « Crypto » seulement, Positioning et Flows ajoutent « Common readings » : huit lectures,
chacune en deux temps — ce qui est observé, puis une lecture possible et ce que la donnée ne montre pas —, la venue
nommée, aucune cause affirmée, aucun verbe d'action. Les textes de la section 5 de `index.html` sont la référence ;
le builder peut en retoucher la rédaction dans ce cadre, sans remonter. Ouverte depuis le menu de colonne, hors de tout
actif, une fiche ne montre pas « Common readings ».

## 2 · Les lots

| Lot | Contenu | Écran |
|---|---|---|
| A | Registre (§1.1), Open interest % en contrats sur Binance (§1.2) ; aucun texte visible ne change | aucun |
| B | Calculs de la passe : Volume × (§1.3), part du CVD Perps (§1.2) ; mesure de charge | aucun |
| C | Markets (§1.5) : familles et ⓘ, colonne Volume ×, vues et leur stockage, onglets du téléphone, règle et seconde mesure des colonnes combinées | oui |
| D | Data (§1.6) et fiches (§1.7) | oui |

Ordre : A → B → C ‖ D. Le builder choisit le découpage en PR et l'implémentation.

## 3 · Preuves

- Chaque définition a un test qui tombe sans elle, sur des séries écrites à la main :
  - Volume × : un actif à 100 par jour de semaine et 10 par jour de week-end donne 1,0× à chaque heure d'une semaine
    entière, passages vendredi–samedi et dimanche–lundi compris, en 1h, 4h et 24h ; les cas d'absence ;
  - Open interest % Binance en contrats ; la part du CVD Perps comme rapport de sommes.
- Flows : un marché à fort CVD Spot % sur un volume spot sous le minimum n'entre dans aucune des trois colonnes
  classées par CVD Spot %.
- Filtre initial : un profil sans filtre enregistré reçoit le critère ; retiré, il ne revient pas ; un profil qui a
  déjà un filtre (même vide, enregistré) n'est pas touché.
- Téléphone : huit colonnes aux noms de 32 caractères, chacune atteignable et éditable.
- Vues : après migration, « My columns » est identique aux colonnes d'avant et reste active ; modifier ou réinitialiser
  une vue proposée ne change pas « My columns » ; deux appareils ne s'écrasent pas (le contrôle de version existant) ;
  chaque colonne des vues proposées ne liste que des marchés qui tiennent sa règle écrite.
- « Absent reste absent » : marché sans deux semaines d'historique, venue qui ne sert pas l'actif, passe périmée.
- Aucune lecture crypto hors crypto ; aucun module du chemin d'ordre ni de l'empreinte du négociant dans le diff.
- Charge mesurée sur le VPS avant et après le lot B, dite telle quelle : durée et poids d'une passe, mémoire, temps
  de service de Markets et d'une page d'actif.
- Vrais écrans à 400 et 1 280 px, comparés ligne par ligne aux maquettes validées ; auto-revue et revue indépendante
  (skill `revue-produit-ux`), interfaces mises à jour sans rechargement comprises (changement de vue, de période).

## 4 · Checkpoints de Vincent, et rien d'autre

- **UX-M1** : fait — maquettes de `index.html` version 2 validées par Vincent le 2026-11-11 (§0quater).
- **UX-M2** : les vrais écrans de Markets et de Data (lots C et D), en une validation groupée, présentés avec les
  résultats des vérifications du §3 et la charge mesurée du VPS ; puis épinglage des références, merge et déploiement
  Testnet sous l'autorisation permanente.
- Les lots A et B ne changent aucun écran ni aucune référence épinglée : ils se mergent seuls sur CI verte et se
  déploient sous l'autorisation permanente, la passe relancée aussitôt.

Remontent seulement : un réglage Binance trouvé au déploiement (§1.2), une charge qui augmente, un changement de
définition, un besoin de toucher au chemin d'ordre ou à une référence épinglée hors des lots C et D.

## 5 · Critères d'acceptation, téléphone (400 px) et ordinateur (1 280 px)

1. Le menu des vues a quatre entrées ; « My columns » montre les colonnes d'avant, dans leur ordre.
2. Overview, Price × open interest et Flows montrent les colonnes du §1.5, la règle de chaque colonne combinée sous
   son titre, la seconde mesure sous la valeur.
3. Sur téléphone, les colonnes de la vue active sont des onglets ; chacune est atteignable et éditable, à huit
   colonnes et avec des noms longs.
4. L'éditeur de colonne montre les puces d'aujourd'hui plus Volume ×, sous cinq noms de famille, chacun avec son ⓘ.
5. Volume × classe et filtre Markets aux quatre périodes.
6. Data montre le bandeau, les familles et les lignes du §1.6 ; changer de case ne change ni Markets ni le graphique.
7. BTC montre CVD Spot $ et CVD Perps $ l'un sous l'autre, chacun avec sa part de volume et « Binance ».
8. Une action (NVDA) ne montre ni Flows ni Volume Spot ; sa fiche Positioning n'a pas de « Common readings » ; la vue
   Flows ne la liste pas.
9. « Updated » dit les deux heures quand elles diffèrent.
10. Markets et la page d'actif sont servis dans le même temps qu'avant, mesuré le même jour sur le VPS.
11. Aucune référence épinglée ne change en dehors des écrans des lots C et D.

## 6 · Budget, ligne d'arrêt

- **Code** : 1 650 à 2 150 lignes ajoutées ou modifiées, tests compris ; 5 à 6 jours de construction. Ligne d'arrêt :
  le dixième jour après le premier commit ; ce qui est mergé reste, le reste remonte.
- **Charge** : aucune lecture réseau ajoutée ; la durée d'une passe (référence : 848 s, poids 7 669, le 2026-11-09) ne
  doit pas augmenter de plus de 5 %.
- **Aucune dépense** : ni abonnement, ni clé, ni changement de VPS.

## 7 · Exclusions

Le contexte historique du funding et sa collecte (à cadrer : taux en cours contre taux payés, lecture d'une sortie de
plage selon son signe) ; l'open interest comparé à son historique et toute collecte qui le prépare ; scores, notes,
rangs et z-scores ; étiquettes de régime ; liquidations ; options ; long/short ratio ; basis ; agrégats entre venues ;
données macro ; spread et impact estimé pour la taille de l'utilisateur ; métriques à l'entrée d'un trade et Journal ;
l'en-tête de la page d'actif ; vues créées, renommées ou supprimées par l'utilisateur ; d'autres vues proposées ;
contexte pour les sources Binance et Coinbase ; graphiques de métriques ; alertes sur une métrique ; toute règle de
risque, de taille ou d'exécution ; le retrait de « Volume % » ; Market cap (en attente de sa clé).
