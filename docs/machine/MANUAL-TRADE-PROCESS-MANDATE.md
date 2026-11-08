# Processus de trading manuel — mandat exécutable du builder (Opus) — révision 11 du 2026-11-08 : modifier un ordre au carnet, M1–M7 décidées (§0decies) — révision 10 du 2026-11-07 : choisir un prix en le voyant, R1–R10 décidées (§0nonies) — révision 9 du 2026-11-05 : maquettes D4 ratifiées, construction (§0octies) — révision 8 du 2026-11-03 : décisions après le premier vrai trade (§0septies) — révision 7 du 2026-11-02 : UX-M2 validé, arbitrages A à I (§0sexies) — RATIFIÉ par Vincent le 2026-11-01 (révision 5, précisée le même jour : l'UX validée avant la construction des interfaces, §0quater) — révision 6 du 2026-11-02 : maquettes UX-M1 validées, décisions reportées (§0quinquies), budget révisé ratifié (§6)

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

## 0quinquies · UX-M1 validé par Vincent (2026-11-02) : les décisions reportées (révision 6)

**Mots de Vincent** : « OK pour les arbitrages » (arbitrages A à L des maquettes, recommandations retenues), puis, après
la passe locale demandée par la deuxième revue indépendante (4,5/5) : « c'est seulement dans le cas où on combine des
metrics pour créer une colonne custom que l'on doit pouvoir saisir un column name. Ensuite go c'est validé ».
Maquettes, captures, preuves et revues : `openinterests-reviews/43-manual-trade-process/ux-m1/` (`index.html`,
`shots/`, `REVIEW.md`, `REPONSE-REVUE-2.md`, `REPONSE-REVUE-3.md`) ; page https://claude.ai/artifact/4xGrJNt5SdYiDVHRoZfXEP.

**Cette section prime sur toute ligne contraire des §1 à §8** ; les lignes directement contredites y sont réécrites et
renvoient ici. Elle ne change ni le contrat d'ordre (§1.1 à §1.4 : identité, admissibilité, risque, prix, fins), ni les
protections (§0bis.4), ni les checkpoints, ni l'autorité. Le budget révisé (§6) est **ratifié
par Vincent le 2026-11-02**.

1. **Markets en colonnes** (modèle pump.fun, remplace les « lectures » du §1.7). Une colonne = une métrique qui la
   classe (« Ranked by »), un sens (flèche dans l'en-tête), une fenêtre ou une unité (menu déroulant de l'en-tête), un
   filtre sur sa seule métrique (bouton filtre ; comparaisons du Builder : Above, Below, At least, At most, Between),
   une source. Noms avec leur unité : Open interest $, Open interest %, Volume %, Price %, Funding rate % (unités
   %/h · %/8h · %/yr, sur le dernier taux payé), CVD Spot $, CVD Perps $, Spot volume %, RSI, ADX. **Aucun nombre fixe
   de colonnes** : à l'ordinateur, autant de colonnes (≥ 290 px) que la largeur en tient et « + Column » ; au
   téléphone, une colonne, changée par son menu. Jeu par défaut défini par le produit : Open interest $ (toujours la
   première), Volume % · 24h, Open interest % · 24h, Funding rate %, sans filtre. Chaque colonne garde son top 50 et
   son compte. Search ouvre sa propre liste par nom.
2. **Combinaison de métriques dans le menu de la colonne** (§1.7 « combinables (ET) », lot 3 critère « combinaison =
   intersection ») : « Combined with », des conditions liées par ET, chacune métrique · fenêtre ou unité · comparaison
   du Builder · valeur ; ajout, modification, retrait. Le filtre de la colonne reste sur sa métrique de classement.
3. **Nom de colonne — autorisation explicite de Vincent (2026-11-02)**, exception bornée à « aucun nom » (§1.7) et à
   « recherche nommée » (§8) : seule une colonne **combinée** peut recevoir un nom (« Column name » apparaît avec la
   première condition). Le nom est le titre de cette colonne et rien d'autre : ni bibliothèque, ni recherche réutilisée
   ailleurs, ni partage. Une colonne nommée garde sa métrique de classement et sa fenêtre visibles sous le nom (deuxième
   revue indépendante). Sans nom, le titre est la métrique de classement.
4. **Donnée non lue** (remplace « ni inclus ni exclu, compté n not read », §1.5 et §1.7) : trois statuts calculés et
   distincts pour chaque marché d'une colonne — **in** (toutes les conditions lues et tenues), **failed** (une
   condition lue et manquée, quoi qu'il en soit des autres), **unknown** (aucune manquée, une non lue, ou la métrique
   de classement non lue). Seuls les « in » s'affichent ; « failed » et « unknown » restent séparés dans le calcul et les
   tests (`UNKNOWN` n'est jamais `FLAT`) ; aucun compteur affiché (retiré par Vincent).
5. **Mémoire côté serveur** (arbitrage H, remplace `localStorage`, §1.7) : le produit est sans connexion, il garde une
   seule configuration de Markets côté serveur, retrouvée au téléphone comme à l'ordinateur ; « Reset to default »
   rend une colonne au jeu du produit ; un changement ultérieur du jeu du produit n'écrase pas la configuration.
6. **Navigation** : onglets Markets · Positions · Journal ; **la page Performance est supprimée** (Vincent :
   « elle est nulle et inutilisable ») ; le net par stratégie se lit dans le Journal (net, R, puces par stratégie, dont
   « Manual ») ; Playbook reste au menu du compte.
7. **Une seule page par asset** (arbitrages G et L, remplace les trois volets et le suivi `/trade/<n>`, §1.5, §1.7) :
   sur la page coin de pump.fun — la colonne d'origine à gauche, au centre l'en-tête sur une ligne (Mark, 24h volume,
   OI, Funding, Next funding), le graphique, puis les onglets **Data · Position · Orders · History** ; le panneau
   Trade à droite. Le suivi d'un ordre ou d'une position vit dans ces onglets et dans le panneau ; il n'y a plus de
   page de suivi distincte (l'ancienne adresse `/trade/<n>` mène à la page de l'asset), plus de Back, aucun numéro
   de trade affiché. Positions et Journal ouvrent la page de l'asset ; depuis le Journal, l'onglet History s'ouvre sur
   le trade choisi, en tête et surligné. Même page pour les trades de stratégie (règle commune). Au téléphone :
   graphique, onglets, puis le panneau. Entre 900 et 1 179 px : deux volets (colonne masquée), forme ordinaire.
8. **Préparer** (arbitrages B, C, F) : Long · Short en segment ; Entry, Stop et Target ont chacun un menu (« Type a
   price », puis les niveaux nommés, RR par option, le mauvais côté grisé) ; fermé, un menu ne montre que le prix ;
   l'étiquette « Manual » naît au premier prix posé ; « — » tant qu'un prix manque, Approve désactivé. **Save ·
   Cancel** remplacent Use · Keep (mêmes sens : Save applique, Cancel n'écrit rien). Chaque Confirm commence par
   une ligne « Order » (Buy · Limit, Sell · Market…).
9. **Gestes sur une position** (arbitrage K) : un wizard par-dessus la page — prix ou part, revue ancien → nouveau,
   Confirm — sans que la page change, pour les trades manuels et de stratégie ; gestes existants seulement (Move stop,
   Move Target, Reduce, Close ; Cancel order sur une limite au repos) ; **aucun Close en Limit** ; Move limit : décidé au §0decies ;
   Close = la limite à 1 % du mid existante, en part de 25 à 100 % ; la revue de clôture donne des estimations
   (« Est. net ≈ », « Est. fees ≈ »), le résultat exécuté se lit au Journal et dans History.
10. **Telegram** (arbitrage A, remplace §1.6) : aucun message pour un trade manuel, ni carte ni suivi ; le lot 4 ne
    fait qu'écarter le manuel de l'envoi ; les trades de stratégie gardent leurs messages.
11. **Spot CVD en pourcentage** (arbitrage I) : la part du volume spot de la fenêtre (CVD ÷ volume spot, mesure
    existante `trade_view.share_of_volume`), critère nouveau à côté du critère en dollars.
12. **Sources par colonne** (arbitrage J, exception bornée à « aucune source externe ajoutée », §0bis.9) :
    Hyperliquid par défaut pour une métrique perp, Binance spot pour une métrique spot ; Binance futures et Coinbase
    **restaurés depuis le tag `legacy-v4-2026-09-21`** (`docs/BRIQUES.md`), jamais reconstruits ; une source qui ne
    donne pas la métrique est grisée. RSI et ADX en colonnes et en conditions, sous réserve de la mesure A5.
13. **Mots** : aucun texte explicatif ; « 2.3% » sans espace ; Save · Cancel ; « Confirm » réservé aux gestes qui
    engagent un trade.

## 0sexies · UX-M2 validé par Vincent (2026-11-02) : les arbitrages A à I (révision 7)

**Mots de Vincent** : « ok validé ». Ils valident les vrais écrans, après deux passes de revue indépendante fermées, et
les recommandations A à I. Dossier : `openinterests-reviews/43-manual-trade-process/ux-m2/` (`REVIEW.md`,
`REPONSE-REVUE-1.md`, `REPONSE-REVUE-2.md`) ; page https://claude.ai/artifact/S9C4dvdU55SrthHFn48kWs. Cette section
prime sur toute ligne contraire du §0quinquies et des §1 à §8. Elle ne change ni le contrat d'ordre, ni les
protections, ni les checkpoints, ni l'autorité.

**A. Taille.** La PR de Markets en colonnes est acceptée telle quelle, au-dessus du refus de 450 lignes, avec sa
cohésion dite.

**B. Fenêtre 15M.** RSI et ADX dans Markets se lisent en 1H · 4H · 12H · 1D. 15M est retirée de Markets pour son coût
mesuré (A5) ; le Builder la garde. Cela remplace le « 15M » de l'arbitrage J.

**C. « 2.3% ».** Le balayage de tout le produit est une PR de finition distincte, après le merge de la chaîne. Il n'est
pas présenté comme fait avant elle.

**D. Telegram.** Les alertes critiques « ⚠️ » partent pour un trade manuel ; aucun autre message (§0quinquies.10).

**E. Cancel à Confirm.** Le bouton rend la préparation intacte.

**F. Trade d'une stratégie.** Sa page de trade reste joignable depuis Telegram, à côté de la page de son asset, avec
le même trade, les mêmes chiffres et le même état.

**G. Passe horaire des faits de Markets.**
- Elle est un nouveau processus, en lectures publiques seulement, sous un plafond de 600 de poids par minute partagée.
- Elle est épinglée dans l'empreinte de production.
- Son installation est un déploiement qui attend le GO.

**H. Les mots des deux étapes.**
- « Review order », puis « Place order », sur la page d'un asset, sur la page de trade d'une stratégie et dans
  Telegram (« Review Market » à côté de « Define Entry »).
- « Prepare trade » reste le mot de l'autorisation d'une attente, qui n'envoie encore rien.

**I. Sources, restrictions de périmètre.**
- Les CVD se lisent sur Binance seul, faute de part acheteuse publiée par Coinbase.
- RSI et ADX se lisent sur Hyperliquid seul, la mesure A5 ne couvrant que ses bougies.
- Leurs autres sources sont grisées.

**Corrections des deux revues, ratifiées avec les écrans :**
- une préparation assistée se recalcule sur son unité d'origine à chaque clôture jusqu'à Confirm, puis se fige ;
- un choix devenu inutilisable garde son identité et sa raison, et Approve attend un choix explicite ;
- Close se fait en part de 25 à 100 % ; une part est le Reduce existant ;
- l'estimation de clôture déduit les frais de l'aller-retour.

## 0septies · Décisions de Vincent après le premier vrai trade (2026-11-03) (révision 8)

**Source** : la revue produit et UX du 2026-11-03 (`openinterests-reviews/44-asset-page-ux-review/`, `RECAP.md` et
`REVIEW-INDEPENDANTE.md`), l'avis consolidé du relecteur, puis les décisions de Vincent sur ses six arbitrages, dont
celle-ci : « Intègre ces décisions au mandat et avance en autonomie dans ses permissions et budgets. Regroupe les
maquettes du parcours dans une seule présentation. Pas de demande de validation pour chaque correction ou étape
ordinaire. »

Cette section prime sur toute ligne contraire des sections précédentes. Elle ne change ni les protections, ni l'autorité
de `docs/LIVRAISON.md` : une PR qui touche une exclusion, références validées comprises, attend toujours la
ratification de sa tête exacte. Ces ratifications sont groupées aux checkpoints ci-dessous.

**1. Prix.**
- Un seul format partout : $, séparateur de milliers, et la précision de Hyperliquid propre au marché (cinq chiffres
  significatifs, `6 − szDecimals` décimales au plus).
- Cela vaut pour l'en-tête, le bloc de trade, les prix proposés, les assistants, l'axe et les étiquettes du graphique,
  Markets et Positions.
- Pas de deux décimales imposées au BTC ; les petits prix gardent leurs décimales.
- Une saisie avec séparateur (« 76,541 ») est lue.

**2. Envoi en un seul appui.**
- Le bloc présente un plan cohérent avant l'appui : le reste du plan correspond à la cotation présentée, et le prix
  Market reste une estimation, dite comme telle.
- L'appui vérifie les chiffres. S'ils ont changé, aucun ordre ne part : les nouveaux chiffres s'affichent et
  demandent un nouvel appui explicite.
- Aucun ordre doublé.
- Même principe pour Move stop, Move Target et Reduce.
- Remplace les deux étapes du §0sexies H (« Review order », puis « Place order ») sur la page d'un actif. Telegram ne
  porte plus de trade manuel (point 6).

**3. Bloc de trade permanent.**
- Entry, Stop, Target, RR, Risk, Size et Leverage restent au même endroit, de la préparation à la fermeture.
- Le titre dit l'état. P&L et To the stop s'ajoutent en position.
- Le bloc montre les valeurs exécutées, les protections réellement présentes à l'exchange, et le reliquat d'un partiel.
- Maquettes groupées, téléphone et ordinateur, présentées ensemble avant toute construction (§0quater).

**4. Markets.**
- « Long » ou « Short » dès le premier remplissage.
- « Order » pour un ordre au carnet sans position.
- Cette information reste visible.

**5. VPS.**
- Passage à 2 vCPU et 4 Go : migration et coût préparés, puis exécutés dans l'enveloppe d'hébergement déjà autorisée.
- Seul un dépassement de cette enveloppe remonte à Vincent.
- Les corrections logicielles de performance se poursuivent : premier affichage sans lecture réseau, lectures
  d'affichage hors du verrou des appuis, caches, prix proposés précalculés.

**6. Telegram et erreurs techniques.**
- Sur Testnet, Telegram ne porte que les recommandations des stratégies. Cela remplace le §0sexies D.
- Les anomalies d'un trade se lisent dans Trade et dans Positions.
- Les erreurs techniques sont détectées, analysées et suivies jusqu'à leur résolution. Les enregistrer sans les
  examiner ne suffit pas.

**Comment, sur Testnet** (revue de D1, 2026-11-04 ; Mainnet garde son périmètre) :
- **Le négociant.** Son `send` garde chaque message de trade dans son journal, quelle que soit l'origine du trade
  (`scripts/machine/momentum_trader.py`, `kept`). Toute alerte critique est notée sur son trade comme une anomalie
  datée, lue dans Trade et dans Positions.
- **Les erreurs techniques.** Une tâche en échec et un négociant qui ne répond plus s'écrivent dans le registre
  d'incidents `$OI_ALERT_STATE/incidents.jsonl`.
- **Qui et quand.** Le builder lance `scripts/machine/incidents.py check` sur le VPS à l'ouverture de chaque séance de
  travail et à chaque déploiement :
  - le contrôle échoue tant qu'un incident ouvert depuis plus d'un jour n'a pas d'analyse écrite ;
  - chaque incident ouvert reçoit son analyse (`note`), puis sa correction et sa clôture (`resolve`, avec ce qui l'a
    résolu) ;
  - une nouvelle erreur après la clôture rouvre l'incident.
- **Suivi.** Le nombre d'incidents ouverts est reporté dans `docs/PILOTAGE.md` à chaque mise à jour.
- **Mainnet**, ou un réseau qui ne se lit pas : l'alerte part aussi sur Telegram, au plus une fois par heure par
  tâche, comme avant.

**Ordre de travail.**
- **D0, fait :** les défauts d'exécution, #1188, déployés en 1db51e00.
- **D1 :** Telegram limité aux recommandations, avec le registre des erreurs techniques et son examen.
- **D2 :** les corrections ordinaires visibles (prix, étiquette Markets, colonne de gauche au prix du réseau de
  l'ordre, noms des lignes en position, prix proposés dans Move Target).
- **D3 :** la performance.
- **D4 :** les maquettes groupées des points 2 et 3.
- **D5 :** leur construction après validation.
- **Le VPS** avance en parallèle.

**Checkpoints.**
- **C1 :** maquettes groupées (D4), présentées avec les vrais écrans de D2 et D3, et la ratification groupée de leurs
  références.
- **C2 :** les vrais écrans de D5.
- Aucun autre arrêt pour une correction ordinaire.

**Budget.** Ces travaux entrent dans la ligne d'arrêt du §6 (le 2026-11-29) ; un dépassement s'annonce avant, jamais
après.

## 0octies · Maquettes D4 ratifiées, construction D5 (2026-11-05) (révision 9)

**Ratifié par Vincent le 2026-11-05** (« Ensuite c'est bon ratifie et go »), après une passe unique sur les deux
objections de la revue GPT (4/5, favorable sous conditions). Maquettes, auto-revue et revue indépendante :
`openinterests-reviews/45-trade-block/` (page https://claude.ai/artifact/G9Ysj5AwvVfxKGDmNM3Qbc). Le VPS actuel est
gardé ; aucune série de validations intermédiaires n'est ajoutée. Cette section prime sur toute ligne contraire.

**Ce qui est décidé, en plus du §0septies.2 et .3 :**
- **Risque d'un partiel.** Risk est le risque engagé (la quantité tenue jusqu'au stop) ; la ligne du reste porte son
  risque potentiel (« 150 at $10.200 · +$30.00 risk ») ; P&L et To the stop se lisent en R du risque engagé. Risk
  suit la quantité tenue après annulation du reste, remplissage supplémentaire ou réduction.
- **Entrée Market.** Pas de ligne Entry en Market buy · Market sell (Vincent, page C2, 2026-11-05 : « on dit juste
  qu'on achète au prix actuel » ; le prix obtenu dépend du carnet et de l'écart). RR à l'estimation du carnet (≈), Risk
  au plafond (≤, ce que le Profil borne), taille exacte, d'une même cotation. Aucun chiffre d'un autre instant.
- **A.** Au téléphone, le bouton fixe est une navigation, « Go to order ↑ », en style secondaire : il ramène au bloc ;
  l'envoi part du bouton du bloc, sous les chiffres.
- **B.** ~~Les onglets Position et Orders quittent la page d'un actif.~~ **Annulé par Vincent le 2026-11-05** : il n'a
  jamais demandé ni validé ce retrait (c'était une recommandation de la revue GPT, appliquée à tort). Les onglets Data,
  Position, Orders et History restent, à côté du bloc.
- **C.** L'appui d'un geste vérifie le prix choisi (du bon côté du prix courant) et la position ; pour Reduce, la part
  et la quantité. Jamais d'égalité sur le net estimé. Si quelque chose a changé, rien ne part et un nouvel appui est
  demandé.

**Lots de construction (D5), dans cet ordre :**
1. **Chemin d'ordre** (niveau Testnet : tests qui tombent sans le changement, mutations ciblées tuées) :
   - l'appui unique : le premier appui envoie quand la cotation fraîche est celle affichée (même taille, même levier,
     plafond encore exécutable : la règle de `quotes.sendable`) ; sinon la nouvelle cotation est enregistrée comme
     montrée, affichée, et l'appui suivant la confirme ;
   - aucun ordre doublé ;
   - Move stop, Move Target et Reduce en un appui, selon C ;
   - un stop déplacé remplace tous les stops du trade, le nouveau accepté avant l'ancien annulé, y compris pendant un
     partiel (stop attaché à l'entrée compris) : jamais d'ancien stop contradictoire, jamais d'interruption ;
   - le levier lu à l'exchange.
2. **Le bloc permanent** (interface) : tous les états des maquettes m1 à m13, A, B, l'en-tête « Order » pour un ordre
   sans position, « At the stops after » masquée quand elle est vide.
3. **Références** (`tests/fixtures/manual/web/`) réépinglées une fois, avec les vrais écrans au **checkpoint C2**.

**Déploiement** sur Testnet après la ratification de C2. Budget et ligne d'arrêt inchangés (§6, le 2026-11-29).

## 0nonies · Choisir un prix en le voyant (2026-11-07) (révision 10)

**Décidé par Vincent le 2026-11-07** sur la page des maquettes (`openinterests-reviews/47-fib-anchors/`, page
https://claude.ai/artifact/P8PDX1BdnysACtMbtoQCDz) : R1 à R5, R7 et R8 validées (« ok »), R9 l'option 1 (« Ok pour
l'option 1 »), R6 et R10 selon ses commentaires. Cette section prime sur toute ligne contraire du §1.3.

- **R1 — les mouvements.** Jusqu'à trois, des derniers sommets (creux pour un Long) du ZigZag encore intacts jusqu'à
  l'extrême atteint depuis, le plus récent par défaut ; un mouvement d'une seule bougie n'est pas proposé.
- **R2 — un prix pris ne bouge jamais tout seul.** Ni recalcul à chaque clôture, ni pour un Fib, ni pour une EMA, ni
  pour un niveau ; à chaque clôture de son unité, son côté est vérifié (l'Entry contre le prix, le Stop contre l'Entry),
  la raison dite, Approve et Confirm attendent cette vérification comme avant. Un Fib pris garde son mouvement : en tête
  de la liste des mouvements, coché, avec son unité ; ses deux bornes marquées sur le graphique quelle que soit l'unité.
- **R3 — le graphique.** Les deux bornes du mouvement (en jaune) et le seul prix pointé, pris ou tapé, dans la couleur
  de son rôle, son nom court ; cadré sur le mouvement ; le nom d'une ligne posée dans la couleur de son rôle.
- **R4 — Stop et Target suivent le mouvement.** « Swing high » du Stop (« Swing low » d'un Long) est la borne de départ
  du mouvement en usage, « Swing low » de la Target sa borne d'arrivée ; sans mouvement, pas de swing, la raison dite.
- **R5 — tout prix se voit avant d'être pris.** Distance sous chaque prix (Entry depuis le prix actuel, Stop et Target
  depuis l'entrée), remplacée par « RR x » dès que les deux autres prix sont posés ; le champ porte les deux, quelle que
  soit la source du prix ; une Entry au stop ou au-delà, à la Target ou au-delà, ne sert pas ; les prix inutilisables
  repliés, un groupe par raison, la raison pour titre ; un niveau touché va dans le champ, coché ; un prix tapé se trace
  pendant la frappe. « Nearest support / resistance » n'est plus proposé.
- **R6 — les noms.** Dans la liste le nom normal (« Weekly Open », « Previous Day High »), plusieurs niveaux au même prix
  sur une ligne ; sur le graphique le nom court (WO, PDH, P4HH).
- **R7 — un nom, un prix.** Un stop pris sur un niveau est placé exactement au niveau : plus de pas de cotation au-delà
  (remplace « one price step under » du §1.3).
- **R8 — l'en-tête.** Entry dit l'ordre (« Limit sell »), Stop et Target le sens du trade (« Short »).
- **R9 — une seule liste.** Fib compris, triée par distance au prix, la même dans Entry, Stop et Target ; sans
  mouvement, ni catégorie ni mention Fib.
- **R10 — le bouton.** « Confirm » à la place de « Save ».
- **Retours de Vincent du 2026-11-08 (premier usage).** Les EMA 20 · 50 · 200 de l'unité sont proposées aussi au Stop
  et à la Target, jugées contre l'entrée comme tout niveau ; le prix visé par une fenêtre entre dans le cadre du
  graphique, si loin soit-il des bougies ; le titre, le champ et « Confirm » restent en haut pendant que la liste défile ;
  la ligne d'une entrée au carnet est tracée comme le Stop et la Target, en pointillé, de leur largeur ; quitter la page
  d'un actif pour une autre page remet sa préparation à zéro (jamais un trade en cours ; la même page rechargée ou
  rouverte la garde) ; la dernière unité choisie sur un graphique devient celle des suivants ; Market sell et Limit sell
  en rouge sur un Short ; dans Data, la valeur à droite, son détail grisé avant elle.

## 0decies · Modifier un ordre au carnet (2026-11-08) (révision 11)

**Décidé par Vincent le 2026-11-08** sur la page des maquettes (`openinterests-reviews/48-modify-order/`, révision 4.2,
page https://claude.ai/artifact/P71j8AnuQxdzoB9WpnHR9w) : « Ok validé go », et « oui la taille doit suivre quand on
change un ordre ». Cette section lève l'exclusion « Move limit » (§0quinquies.9, §8) et prime sur toute ligne contraire.

- **M1 — le geste.** Sur un ordre au carnet, Entry, Stop et Target ouvrent la fenêtre de prix de la préparation (Stop
  et Target mesurés depuis l'entrée de l'ordre, l'Entry depuis le prix courant) ; Confirm envoie le changement, sans
  étape « ancien → nouveau ». Avant Confirm, la fenêtre dit tout ce qui change : distance et RR, et la taille sous le
  champ pour un Stop ou une Entry.
- **M2 — la taille suit le risque** quand l'Entry ou le Stop d'un ordre change, comme à la préparation (§1.2) ; un
  niveau qui demanderait plus de marge que le compte n'en a est replié dans la fenêtre avec sa raison. Sur une position,
  la taille ne change pas.
- **M3 — la réponse, au standard du web** (Vincent : « utilise les standards du web, ou regarde ce que fait
  pump.fun ») : Confirm charge et se désactive (un seul changement à la fois), puis une notification — en bas à droite
  sur ordinateur, en haut sur téléphone, sur la surface de la fenêtre de prix — dit « Order updated » et le changement,
  ou en rouge « Order not updated » et la raison ; le champ porte la valeur que l'exchange tient (l'ancienne si le
  changement n'est pas passé). Sans réponse en 30 s, l'ordre est relu et la notification dit ce qui est lu. Jamais de
  renvoi automatique.
- **M4 — rempli avant le changement** : rien de nouveau n'est envoyé ; la part remplie est une position avec son stop,
  le reste au carnet à ses prix, la raison dite.
- **M4 bis — les issues partielles (construction, revues du 2026-11-08).** La limite et son stop attaché se modifient
  ensemble, par la modification native de Hyperliquid (essai Testnet du 2026-11-08 : même cloid, nouvel oid ; le stop
  rattaché ne suit pas seul). Une seule des deux acceptée : elle revient à son ancien prix et à son ancienne taille,
  l'ordre tel qu'il était (« Order not updated », la raison) ; ce retour refusé aussi : l'ordre est annulé entier, son
  stop avec lui, et une alerte le dit — jamais une entrée sans son stop attaché, jamais un stop à un autre prix ou une
  autre taille que sa limite. Une part remplie pendant le changement : la modification est abandonnée, le reste
  annulé, la quantité réellement remplie gardée et protégée — aucune réduction forcée ; dans l'ordre établi (revue du
  2026-10-20) : le stop de ce qui est rempli d'abord, la fin du reste ensuite (annuler un parent en partie rempli
  emporte son stop attaché). Une annulation se renvoie jusqu'à l'état terminal lu. Une demande notée envoyée que
  l'exécuteur n'a jamais journalisée (arrêt entre les deux) n'est pas partie : « not sent », jamais renvoyée. Un stop
  au-delà de la liquidation au levier de l'ordre est refusé avec sa raison (le levier fixé à l'envoi ne change pas).
  La Target seule n'est pas au carnet : rien n'est envoyé, l'ordre garde sa place.
- **M5 — Orders est l'historique des ordres de l'actif**, le plus récent d'abord, comme l'Order History de
  Hyperliquid : Time, Type, Entry, Stop, Target, Size, Status (Open, Cancelled, Filled) ; un ordre remplacé y reste
  « Cancelled » à son heure. Aucune ancienne valeur affichée ailleurs.
- **M6 — aucune mention à côté d'un prix qui tient** : plus de « at fill », plus de coche ni de « 2 orders » à côté du
  Stop ou de la Target ; « not resting » et une couverture partielle restent dits (une perte non bornée n'est jamais
  silencieuse).
- **M7 — même geste sur une position** : Move stop et Move Target perdent leur étape « ancien → nouveau » (valeurs
  barrées, Move stop · Keep) ; Confirm dans la fenêtre envoie, même chargement, même notification. Leurs bornes
  restent.
- **La mécanique** relève de la construction (Vincent : « je m'en fous de la mécanique, fais comme Hyperliquid ») :
  la modification d'ordre native de Hyperliquid si un essai Testnet montre que le stop attaché suit l'ordre, sinon
  annuler puis replacer (jamais deux entrées au carnet). Utiliser la modification native lève la ligne « `modify` n'est
  pas utilisé » du plan Mainnet.

## 1 · Le contrat qui borne le code

### 1.1 Identité et admissibilité
- Un trade manuel = un enregistrement du schéma `strategy-recommendation/1` écrit par le geste de l'utilisateur,
  `origin: "manual"`, **sans `strategy`**, numéro d'approbation pris à la création, page `/trade/<n>` (révision 6 : mène à la page de l'asset, §0quinquies.7).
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
- Clic : asset vide ou en préparation → sa page ; ordre au carnet ou position → la même page de l'asset, onglets Position ou Orders (§0quinquies.7).
- Filtres : les critères de **Context** du Builder, mêmes libellés, comparaisons, paramètres (longueurs nommées),
  fenêtres (`document.TIMEFRAMES`) et unités, évalués par **les mêmes fonctions** (`strategies/evaluate.py`) sur
  une **passe horaire de faits par marché** ; combinables (ET) ; facultatifs ; aucune recherche nommée ni enregistrée ;
  les filtres appartiennent à leur lecture et sont retenus avec elle par le navigateur (§ 1.7, A8), jamais un fichier
  serveur *(révision 6 : conditions dans le menu de la colonne, mémoire serveur, §0quinquies.2, .5)*. Un marché dont un
  fait n'est pas lu est **unknown** : absent, distinct d'un échec dans le calcul, sans compteur (§0quinquies.4). Les critères « Not available » du Builder le restent.
- Instant des faits : les critères issus de la capture (Funding now, Open interest 1h/4h/24h/72h, Volume 24h)
  lisent la dernière capture (5 min) ; les critères sur bougies (Trend, EMA against EMA, RSI, ADX, Price change,
  Range width, Volume 1h/4h/7d, Volume change, Funding 24h avg, Strength, Key level) lisent la dernière clôture 1h ;
  la page connaît l'instant de chaque fait. Les critères **Spot CVD** et **Spot volume change** (lot C du Builder,
  #1129) lisent Binance spot par marché (`strategies/binance.py`) : un marché sans paire dans la liste versionnée est
  « not read » ; leur coût (une lecture Binance par marché et par passe) entre dans la mesure A5.
- Coût (A5) : mesuré sur ce Mac contre l'archive **avant** le lot 3 ; rapport si la passe ne tient pas avant le rendu
  suivant sur le VPS.

### 1.6 Navigation, suivi, Journal, Telegram
- `ui.TABS` = Markets, Positions, Journal (révision 6 : Performance supprimée, §0quinquies.6) ; menu du compte = Capital and risk, Notifications,
  **Playbook** (`/strategies/`, page, versions, historique conservés).
- Après le fill : carte de position et gestes existants, sans ajout. Journal : « Close long · <motif> · Manual »,
  durée, net, R net ; puce « Manual » ; le net par stratégie, « Manual » compris, se lit au Journal (Performance supprimée).
- Telegram : **aucun message pour un trade manuel** (arbitrage A, §0quinquies.10) ; les trades de stratégie gardent
  les leurs.

### 1.7 Lectures de Markets et page de l'asset en trois volets (révision 4, RECAP § 7)

*Révision 6 : remplacé par §0quinquies.1 à .7 (colonnes, combinaison dans le menu, nom d'une colonne combinée, statuts,
mémoire serveur, page unique par asset). Le texte ci-dessous reste pour l'historique ; il ne fait plus foi là où il
le contredit.*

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
- *Révision 6* : trois onglets (Performance supprimée) ; composant de colonne de §0quinquies.1 (en-tête : titre et
  menu, fenêtre, filtre, sens ; lignes ; états), jeu par défaut, colonnes selon la largeur, une colonne au téléphone.
- Playbook dans le menu du compte, quatre onglets ; Markets = **composant de colonne** (en-tête de lecture, lignes,
  états) avec la seule lecture par défaut « All markets · Open interest », clic vers la page ou le suivi ; plans et
  Watching retirés ; Search réduit au nom ; 21 références ré-épinglées (comme #1099) — **épinglage après
  UX-M2 seulement** ; d'ici là, bloc `candidate` dans les manifestes, jamais mergé avec un candidat en attente.
- **Construit après l'accord UX-M1** (§0quater) : ses écrans font partie des maquettes des parcours complets.
- Exclu : filtres (lot 3), page d'asset (lot 2), lectures multiples et leur mémoire (lot 5).

**Lot 1 · Le contrat du manuel dans le circuit** (mergé : #1140, #1141, #1143) — `recommendations.py`, `recommendations_telegram.py`,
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
- *Révision 6* : la page unique de §0quinquies.7 (onglets Data · Position · Orders · History, panneau Trade, suivi
  absorbé, trades de stratégie compris), les menus Entry · Stop · Target et Save · Cancel (.8), le wizard des gestes
  (.9) ; mutation ajoutée : « une adresse `/trade/<n>` qui rend une page de suivi distincte ».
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
- *Révision 6* : filtre d'une colonne sur sa métrique ; « Combined with » dans le menu (ET) ; nom d'une colonne
  combinée ; statuts in · failed · unknown (§0quinquies.2 à .4) ; Spot CVD % (.11) ; sources par colonne restaurées
  depuis le tag (.12). Preuve : un marché qui tient tout s'affiche ; un marché qui manque une seule condition est
  « failed » ; un fait non lu donne « unknown », jamais « in » ni « failed » ; le classement est préservé.
- Mesure du coût d'abord (rapport dans le dossier 43) ; passe horaire de faits par marché avec les évaluateurs
  existants ; barre de filtres (puces, feuille de réglage par critère dans la grammaire du Builder) ; « n not
  read » ; poids de la page Markets comparable à aujourd'hui.
- Exclu : recherche enregistrée, tri par filtre, critères nouveaux, Setup ou Entry comme filtres.

**Lot 4 · Telegram et finitions** — `momentum_breakout/telegram.py`, `notify.py`, `testnet.py` (textes)
- *Révision 6* : aucun message pour un trade manuel (§0quinquies.10) : le lot écarte le manuel de l'envoi et le
  prouve ; les lignes ci-dessous sur « Manual » dans les messages ne s'appliquent plus.
- « Manual » dans les messages d'ordre, remplissage, protection, clôture ; aucune carte de proposition ; références
  Telegram ré-épinglées après UX-M2.
- Exclu : tout bouton nouveau.

**Lot 5 · Les lectures de Markets** — `ui.py`, `pages.py` (rendus), `capture.py` (lecture d'une valeur 24 h avant,
existante), JavaScript de la page (mémoire, sélecteur téléphone)
- *Révision 6* : colonnes multiples selon la largeur, « + Column », retrait, menu de colonne, Reset to default,
  mémoire **côté serveur** (§0quinquies.5) ; plus de plafond de trois.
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

**Révision 6 — budget révisé RATIFIÉ par Vincent le 2026-11-02** (mots de Vincent : « Je ratifie le budget révisé du
chantier « Processus de trading manuel » : estimation de 4 500 à 5 750 lignes, 23 à 27 PR, 15,5 à 20 jours, avec arrêt
au jour 29 depuis le premier commit du chantier, sans remise à zéro du compteur »). Les décisions de §0quinquies
l'élargissent ; la
première estimation, « +80 à +150 lignes au lot 3 », ne comptait que la combinaison et était incomplète). Lot 1 au
réel : 909 lignes ajoutées en trois PR, un jour.

| Lot | Révision 5 | Révision 6 | Ce qui change | PR | Jours |
|---|---|---|---|---|---|
| 0 Navigation, composant de colonne, jeu par défaut | 300 – 400 | 450 – 600 | en-tête complet (menu, fenêtre, filtre, sens), colonnes selon la largeur, une colonne au téléphone | 3 | 1,5 – 2 |
| 1 Contrat du manuel (fait) | 650 – 850 | 909 (réel) | — | 3 (fait) | 1 (fait) |
| 2 Page unique par asset, menus, wizard, scène | 900 – 1 150 | 1 150 – 1 500 | onglets, suivi absorbé, trades de stratégie sur la même page, wizard des gestes | 6 – 7 | 5 – 6 |
| 2b Prix assistés Entry Limit et Stop | 450 – 600 | 450 – 600 | — | 3 – 4 | 2 – 3 |
| 3 Filtres, combinaison, statuts, sources | 600 – 800 | 900 – 1 250 | combinaison et nom (+80 – 150), sources restaurées du tag (+150 – 250), Spot CVD % (+40 – 80), statuts | 4 – 5 | 3 – 4 |
| 4 Telegram | 200 – 300 | 100 – 150 | le manuel écarté de l'envoi, plus aucun texte « Manual » | 1 | 0,5 |
| 5 Colonnes, mémoire serveur, téléphone | 450 – 600 | 550 – 750 | mémoire serveur, Reset, « + Column », sans plafond | 3 – 4 | 2,5 – 3,5 |
| **Total** | **3 550 – 4 700** | **4 500 – 5 750** | **+22 à +27 %** | **23 – 27** | **15,5 – 20** |

Cible 300 lignes par PR, refus à 450. Marge 1,5× : **23 – 30 jours** ; **ligne d'arrêt au jour 29 compté du premier
commit du chantier** (51cfd1ea, lot 1, 2026-11-01), sans remise à zéro du compteur : **le 2026-11-29** (révision 5 : 28)
— un arrêt et un rapport, jamais une licence. Les mutations ciblées sont comprises ; la campagne complète de mutations reste au gate de
capital (`docs/LIVRAISON.md`), hors de ce budget. Coût récurrent : une passe horaire de faits par marché (lectures
`candleSnapshot` par marché et par fenêtre, plus les sources restaurées, à mesurer par A5 avant le lot 3 : au plus
l'ordre de grandeur de la passe du moteur actuelle), un rendu à la demande par page d'asset ouverte ; une configuration
de Markets côté serveur.

## 7 · Critères d'acceptation, téléphone (400 px) et ordinateur (1 280 px)

1. Markets liste tous les marchés de la capture par open interest dans sa lecture par défaut, en lignes compactes,
   avec l'état de chaque asset ; aucun plan ni section de stratégie ; Playbook dans le menu du compte, quatre onglets en bas au
   téléphone, quatre en haut à l'ordinateur.
2. Les conditions d'une colonne (son filtre, et « Combined with » dans son menu) se combinent par ET, se retirent, et
   rendent exactement les marchés que l'évaluateur rend, classés par la métrique de la colonne ; un marché qui manque
   une condition est « failed », un fait non lu le rend « unknown », jamais affiché ni compté ; la configuration est
   retrouvée sur tout appareil (§0quinquies.2 à .5).
3. *(Révision 6 : page unique, §0quinquies.7.)* Cliquer un asset ouvre sa page : en-tête (asset, côté), graphique, bloc Trade avec Market buy · Limit buy et les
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
7. *(Révision 6 : sans numéro affiché, dans l'onglet Orders et le panneau.)* Un ordre Limit repose « Order resting · #n » avec « Cancelled if · Target or stop first » ; un remplissage
   partiel montre « Partly filled », la part protégée, « Rest cancelled if », « Cancel the rest » ; toute sortie annule
   le reste ; une limite n'est jamais annulée par une fin absente du §1.4, ni par un arrêt du négociant, ni par une
   version de stratégie ; « Cancelled » n'apparaît qu'après la lecture terminale.
8. Un asset en position ou avec un ordre au carnet ouvre sa page, onglet Position ou Orders (révision 6) ; Approve y est refusé « one trade per market ».
9. Move stop, Move Target, Reduce, Close fonctionnent sur un trade manuel comme sur un trade de stratégie.
10. La fermeture écrit au Journal « Close long/short · <motif> · Manual », durée, net, R net ; le Journal ouvre la
    page de l'asset sur History, le trade choisi en tête (Performance supprimée).
11. La preuve de bout en bout : l'enregistrement manuel, sa fiche, sa cotation confirmée et l'ordre reçu par la
    doublure portent les mêmes coin, côté, prix, quantité, stop et Target, pour les quatre combinaisons.
12. Le test UX de Vincent : trouver un asset, préparer ses prix, comprendre son risque et confirmer, sans aide.
13. *(Révision 6 : colonnes selon la largeur, mémoire serveur, §0quinquies.1, .5.)* Markets : une à trois lectures, chacune sous son en-tête (métrique, période, sens, filtres), « All markets · Open
    interest » toujours présente ; un même asset y porte la même ligne et le même état ; la disposition est retrouvée
    au retour sur le même navigateur ; au téléphone, une lecture à la fois et un sélecteur.
14. Passer d'un asset à un autre depuis le volet gauche n'emporte aucun prix ; revenir au premier rend sa
    préparation ; la lecture d'origine, ses filtres et son défilement sont retrouvés au retour à Markets.

## 8 · Exclusions (ni budgétées ni décidées ici)

Builder, aide conversationnelle, lots B (reste) et C du cadrage 42 ; tout paramètre de risque nouveau ou override
sur le trade ; stop suiveur, breakeven, sorties multiples, ajout à une position ; plusieurs limites ; un sélecteur
d'unité propre au menu des prix assistés, un Fib sur un pivot choisi à la main, le menu assisté dans Move stop après le
remplissage (le geste validé garde son prix tapé ; extension à cadrer si Vincent la veut) ; entrée après déclencheur (B, C) pour un
manuel ; recherche nommée ou enregistrée (hors le nom d'une colonne combinée, §0quinquies.3), tri par filtre, favoris ;
métriques composées ou libres, formule libre, logique OU, glisser-déposer, largeurs réglables, lecture « opportunités d'une
stratégie » ; Close en Limit ; fil, commentaires, détenteurs, tokens similaires ; critères nouveaux ; Mainnet ;
HIP-3 ; accès hors Wi‑Fi ; nettoyage du dépôt ; qualification Testnet (checkpoint distinct) ; campagne complète de
mutations (gate de capital).
