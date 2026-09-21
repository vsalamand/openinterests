# Contrat de capital — gelé par hash

*Extrait tel quel de `docs/MACHINE-V2.md` §2bis (révision R4, normatif) le
2026-09-21, quand les sections d'ingénierie de Machine V2 ont cessé d'être
gelées (décision Vincent, réforme du modèle opérationnel). Ce fichier est
épinglé par sha256 dans `docs/v5/FREEZE.json` : toute modification est une
révision hashée décidée par Vincent, et une PR qui le touche attend sa
ratification. Les renvois « §2bis.x » ci-dessous désignent les sections de
ce fichier ; les autres renvois désignent `docs/MACHINE-V2.md`.*

## Les trois invariants qui l'accompagnent

1. **La clé d'exécution est une clé d'agent, jamais la clé maître**
   (§2bis.1.3 ci-dessous ; `docs/machine/PLAN-EXECUTION-EXTERNE.md` §3.2 :
   `BLOCK` si l'adresse dérivée est celle du wallet principal).
2. **Le mainnet exige un consentement explicite dans le code** —
   `network` obligatoire et sans défaut, `i_know_this_is_real=True` pour
   `mainnet` (`src/openinterests/research/machine/hl_transport.py`), réseau
   déclaré dans le journal avant le premier ordre (Machine V2 §2quater.2.4).
3. **Plafond normatif des expositions d'acceptation : `B_acc ≤ 50 $`**
   (arbitrage Vincent 2026-09-03, Machine V2 §2quater.3) — un capital
   financé, jamais une garantie de perte totale.

---

## 2bis · Contrat de capital du micro-live (R4 — normatif)

*Objet : fermer les contradictions de capital de R3, et rien d'autre. R3
disait « `C_micro` re-dérivé au GO (~1 000 $ indicatif), perte max = 25 %
≈ 250 $ » : un capital jamais dérivé, un chiffre indicatif présenté comme
base, un seuil de kill confondu avec une perte maximale. Cette section
sépare trois objets — `B0`, `C_micro`, le kill — et n'en invente aucun.
Elle ne modifie aucun gate, kill, seuil ni budget des §2–§6 ; §S4.6, §S4.8
et §5 y renvoient. Métriques primaires protégées (§1.0bis) : 2 et 5.*

### 2bis.1 `B0` — le capital financé

1. **`B0` est le capital financé, engagé et entièrement perdable** du
   micro-live d'un candidat : la somme déposée sur le compte d'exécution à
   l'entrée en S4. **`B0 ≤ 250 $`.** C'est la valeur déclarée en
   `capital_engaged_usd` et `capital_max_loss_usd` à la ligne registre
   `stage_enter S4` — donc l'unité de la métrique primaire 5.
   **`capital_max_loss_usd` est une convention comptable** : le capital
   volontairement exposé, celui que Vincent a décidé de pouvoir perdre. Ce
   n'est pas une borne de toute perte physiquement possible (§2bis.1.2,
   troisième niveau).
2. **`B0` est une borne interne de capital financé, pas une garantie
   physique de l'exchange.** Trois niveaux, jamais confondus :
   - *établi par la structure du dépôt* : seul `B0` est déposé, sur un
     compte qui ne porte rien d'autre — la machine **n'expose
     volontairement** que `B0`. C'est une borne de ce qu'elle engage, pas
     de ce qui peut être perdu : la documentation n'établit pas une
     responsabilité limitée au collatéral, et cette section ne l'affirme
     pas ;
   - *règle interne de pilotage* : le kill à 25 % de `C_micro`, la
     condition d'exécutabilité (§2bis.3) et le coupe-circuit sont les
     mécanismes qui visent à arrêter **avant** la liquidation — ils
     s'exécutent à la cadence de la surveillance, jamais en continu ;
   - *risque résiduel, assumé et non borné par la machine* : la
     liquidation documentée (marge de maintenance = moitié de la marge
     initiale au levier maximal, soit 1,25 % à 16,7 % du notionnel ;
     tentative de clôture au carnet, puis liquidation de secours par le
     liquidator vault, après laquelle « le trader se retrouve avec un solde
     nul » en cross), l'auto-deleveraging (déclenché « si la valeur du
     compte devient négative », il ferme les positions **adverses** au prix
     de marque précédent — une position gagnante de la machine peut donc
     être fermée sans son consentement : incident de tracking, pas perte
     au-delà de `B0`), et ce que la documentation ne promet pas :
     insolvabilité ou halt de l'exchange, pont, oracle, compromission de la
     clé maître. La documentation ne dit **nulle part** qu'un utilisateur
     ne peut pas perdre plus que son collatéral ; la machine ne l'affirme
     pas non plus. `B0` est la perte que Vincent a décidé de pouvoir
     supporter ; le résiduel est nommé, jamais chiffré à zéro.
3. **Compte maître neuf, dédié, mode standard**, ouvert pour ce seul usage :
   aucune autre activité, aucun transfert entrant ou sortant pendant S4 hors
   le dépôt initial de `B0` et le retrait final après verdict. La clé
   d'exécution est une clé d'agent, jamais la clé maître (invariant repris).
   La documentation dit seulement que les API wallets « servent uniquement
   à signer » : le refus du retrait par l'agent n'est **pas** un fait
   documenté, c'est une propriété **prouvée par la porte pré-live**
   (précondition V5.2 §12.1, §S3.6 : retrait tenté, appel exécuté, refus
   structuré), jamais supposée.
4. **`B0` n'augmente pas** pendant S4, pour aucune raison — ni pour rendre
   un candidat exécutable, ni après un kill, ni sur incident. Un
   réapprovisionnement est l'entrée en S4 d'un **autre** candidat, avec sa
   propre ligne registre. Deux micro-lives concurrents = 2 × `B0` ≤ 500 $ :
   l'enveloppe §5 est inchangée.

### 2bis.2 `C_micro` — `UNKNOWN` jusqu'à dérivation, par une règle V2 propre

1. **`C_micro` est le capital de référence du sizing** du candidat en S4 :
   la base sur laquelle le risque par position `r` (V5.2 §3.1 :
   `r = tolérance_DD / maxDD_robuste`, `N_max = 3 % / r`, jamais choisi)
   et le kill opérationnel se calculent. **Il vaut `UNKNOWN` jusqu'à sa
   re-dérivation mécanique au GO** sur le recensement de signaux du
   candidat. **Aucune valeur n'est écrite ici** ; « ~1 000 $ indicatif »
   (R3) est retiré sans remplacement.
2. **Règle V2 de `C_micro` — règle nouvelle, propre à Machine V2, déclarée
   comme telle.** Elle n'est pas une interprétation de l'annexe G.2 : G.2
   définit `C_min`, avec un arrondi aux 500 $ supérieurs, pour l'échelle
   V5.2 (`C_min` → 10 k$ → …) — et cette définition reste **intacte**.
   `C_micro` est un objet distinct, qui **reprend par référence** les trois
   critères de G.2 et **remplace** la convention d'arrondi :
   - *repris de G.2, sans modification* : *(a)* ≥ 90 % des signaux du
     recensement survivent à la règle d'arrondi de taille (le pas
     `szDecimals` déplace le risque de moins de 10 %) ; *(b)* chaque
     position respecte le notionnel minimal d'ordre de Hyperliquid (10 $,
     §2ter.5) ; *(c)* `N_max` positions simultanées sont finançables sous le
     budget de risque brut de 3 % ;
   - *nouveau, V2* : `C_micro` = le plus petit capital satisfaisant
     *(a)(b)(c)*, **arrondi au dollar supérieur**. La raison est écrite :
     sous `B0 ≤ 250 $`, l'arrondi aux 500 $ rendrait tout candidat
     INEXÉCUTABLE par construction — le reprendre serait une décision de
     capital déguisée en convention d'échelle ; le remplacer sans le dire
     serait un changement de constitution déguisé en interprétation.
3. **La dérivation est publiée avant le premier ordre**, comme artefact
   hashé au dossier du candidat (`C-MICRO-DERIVATION.json`, au même titre
   que `STRESS-REPORT.json` et `PARITY-REPORT.json`), référencé par la ligne
   registre qui suit (`stage_enter S4` ou `block`, §2bis.3) : recensement,
   courbe de survie des signaux par capital, valeur retenue, `r`, `N_max`,
   exposition simultanée maximale, levier réglé par instrument, `szDecimals`,
   notionnel minimal et ratios de marge lus à la date de dérivation (valeurs
   courantes, non point-in-time — V5.2 §7), hash du calcul. Elle ne lit
   aucun outcome : elle dérive du recensement et de la mécanique de sizing,
   jamais des résultats (principe G.2, repris).
4. **`C_micro` n'est pas borné par `B0` a priori.** Le capital de référence
   du sizing et le capital financé sont deux objets : le premier fixe la
   taille des positions, le second ce que la machine engage volontairement
   (§2bis.1.1, §2bis.4.3 : pas une borne de toute perte possible). Leur
   relation est la condition d'exécutabilité de §2bis.3, et rien d'autre ;
   le sizing par position se calcule sur `C_micro`, jamais sur `B0`.

### 2bis.3 Exécutabilité sous `B0`, et le verdict INEXÉCUTABLE

1. **Condition d'exécutabilité — mécanique : deux implémentations
   indépendantes, mêmes entrées, même verdict.** Le candidat, au sizing
   `C_micro`, est exécutable sous `B0` si, cumulativement, à la date de
   dérivation :
   - *(i)* **coussin de marge au seuil du kill** :
     `B0 − 0,25 × C_micro ≥ IM(E_max) + F(E_max)`. Cette inégalité
     établit qu'à l'état observé au seuil — prix de marque, ratios de marge
     et frais lus à la date de dérivation — l'équité restante couvre la
     marge initiale de l'exposition simultanée maximale et le coût
     pessimiste de sa clôture, donc que la liquidation n'est **pas déjà
     atteinte** à ce seuil et que les entrées de la règle y restent
     ouvrables (sinon `perpMarginRejected` fausserait le tracking). Elle
     **ne garantit pas** que le kill, évalué à cadence discrète, agira
     avant une liquidation continue (§2bis.4.2) ;
   - *(ii)* chaque position du recensement respecte le notionnel minimal
     (10 $) et le pas `szDecimals` — les critères *(a)(b)* de §2bis.2 ;
   - *(iii)* `N_max` positions sont finançables — critère *(c)* ;
   - *(iv)* **mode de marge cross sur chaque instrument du recensement** :
     la condition *(i)* et le kill sont définis au niveau du compte, comme le
     drawdown de portefeuille dont `r` dérive (V5.2 §3.1) ; un instrument
     dont `meta.marginMode` interdit le cross (`noCross`, `strictIsolated`)
     rend le candidat INEXÉCUTABLE tel quel — l'exclure du recensement
     changerait la sémantique du signal (§1.2.4), et un mode isolé
     exigerait une règle d'allocation de marge par position qu'aucune
     source gelée ne fixe.

   **Chaque entrée est fixée par une source gelée ou une lecture datée,
   aucune n'est laissée à l'opérateur :**

   | Entrée | Règle | Source |
   |---|---|---|
   | `E_max` | Σ des `N_max` plus grands notionnels du recensement au sizing `C_micro` (`N_max = 3 % / r`, `r = 20 % / maxDD_robuste`) | V5.2 §3.1, G.1 ; recensement du candidat |
   | `F(E_max)` | `E_max × (2 × f_taker + 10 bp)` — le modèle de fill **`pessimistic`** gelé de V5.2, appliqué à une clôture forcée : frais ×2, slippage du rang de liquidité le plus défavorable (10 bp, égal au +0,10 % de la sortie stop). **Estimation conventionnelle, pas garantie de clôture** : le shadow mesure l'écart réel, et ne corrige jamais la convention rétroactivement (V5.2 §8) | V5.2 partie 8 (barème par rang, `pessimistic` décide) ; `f_taker` lu au barème de frais Hyperliquid à la date de dérivation (0,045 % vérifié 2026-08-31) |
   | `IM(E_max)` | `Σ_i notionnel_i / L_i`, avec `L_i = min(L, maxLeverage_i)` où `maxLeverage_i` est le levier maximal documenté de l'instrument au palier de marge applicable (`meta`, `marginTables`) | doc HL `trading/margining` (« marge requise = taille × prix de marque / levier »), `meta` lu à la date de dérivation |
   | `L` | **le plus petit entier `L ≥ 1` tel que *(i)* tienne** avec `L_i = min(L, maxLeverage_i)` ; s'il n'existe pas, le candidat est INEXÉCUTABLE. Règle déterministe : le levier réglé est le plus bas qui rend la règle exécutable, donc le plafond de notionnel imposé par l'exchange (`L × équité`) le plus serré compatible avec le sizing. Il ne modifie pas la marge de maintenance (définie au levier maximal, indépendante du levier réglé) ; il est réglé par `updateLeverage(isCross = true)` sur chaque instrument avant le premier ordre, publié, jamais modifié en S4 | doc HL `trading/liquidations` (maintenance = moitié de l'initiale au levier maximal) ; `exchange-endpoint` (`updateLeverage`) |
   | mode | cross, *(iv)* | `meta.marginMode` lu à la date de dérivation |

   **Conséquence dérivée, pas décidée** : `IM + F > 0` impose
   `0,25 × C_micro < B0`, donc `C_micro < 4 × B0` — le levier implicite
   `C_micro / B0` est borné par la règle du kill et par la marge, jamais par
   un plafond posé ici. `C-MICRO-DERIVATION.json` publie chaque entrée du
   tableau avec sa valeur lue, sa date et sa source, de sorte que le verdict
   se recalcule sans le producteur.
2. **INEXÉCUTABLE.** Si *(i)*, *(ii)*, *(iii)* ou *(iv)* ne tient pas, le candidat
   est **INEXÉCUTABLE sous `B0`**. Ce verdict **n'est ni un statut, ni un
   stage, ni un kind de fait** : le registre (§4.1, `registry.py`) a un
   vocabulaire fermé — huit statuts, cinq événements, dont `block` qui n'en
   change aucun — et `MACHINE-FACTS.jsonl` n'a pas de kind pour lui. Il
   s'écrit avec le mécanisme existant : **une ligne `event: block`, statut
   courant conservé** (`SHADOW`, puisque la dérivation a lieu au GO),
   `note` commençant par `INEXECUTABLE sous B0 :` suivi de la condition
   violée et des valeurs dérivées, `owner_action: "vincent: …"`, et
   `C-MICRO-DERIVATION.json` au dossier. Aucun nouveau statut, aucun nouveau
   kind : étendre le vocabulaire serait une décision de protocole **et** un
   amendement de harnais, non pris ici. Il n'est **pas un KILL** — aucune
   batterie n'a tranché — et n'entre pas dans le taux de kill par stage.
3. **`B0` n'augmente pas** pour le rendre exécutable (§2bis.1.4). La seule
   suite est une décision Vincent hors pipeline : autre candidat, ou
   révision hashée du plafond `B0` — nouvelle version, invariant 10/19.
4. Un candidat INEXÉCUTABLE ne consomme ni regard ni `M` (il n'est jamais
   entré en S4) ; il reste compté dans « candidats gelés depuis l'origine ».

### 2bis.4 Le kill opérationnel anticipé

1. **DD > 25 % de `C_micro`** reste le kill S4 (§S4.6, hard stop). Il est
   conçu pour tomber **avant** que `B0` soit consommé (§2bis.3.1 *(i)*) :
   c'est un seuil d'arrêt, pas le capital exposé. Kill déclenché = flat +
   BLOCK selon §2ter.2.6, ligne registre, retrait du `B0` restant.
2. **Le kill est évalué à la cadence de la surveillance, jamais en
   continu** : entre deux évaluations, un saut de prix peut porter la perte
   au-delà du seuil, et le dernier mécanisme qui agit alors est la
   liquidation de l'exchange, pas la machine. Aucune garantie de tick n'est
   revendiquée ; c'est pourquoi le seuil de 25 % n'est pas une borne.
3. **Cinq objets, jamais confondus.** *(1)* `B0 ≤ 250 $` : le capital
   financé et volontairement mis à risque. *(2)* `capital_max_loss_usd = B0` :
   la convention comptable de la métrique 5 (§2bis.1.1). *(3)* `25 % ×
   C_micro` : le seuil opérationnel anticipé, évalué à cadence discrète.
   *(4)* la condition de marge de §2bis.3.1 : vérifiable à un instant donné,
   sous ses hypothèses, jamais une garantie d'ordre temporel entre le kill
   et la liquidation. *(5)* les scénarios résiduels — saut de prix entre deux
   passages, liquidation, ADL, incident, exchange inaccessible,
   insolvabilité, clé maître — que **ni la machine ni la documentation ne
   bornent absolument**. La machine rend *(3)* et *(4)* aussi rares que
   possible ; `B0` est ce qui rend *(5)* supportable, pas ce qui l'exclut.
4. Les autres kills S4 (tracking `0,10R` médian sur ≥ 30 fills, incident non
   résolu en 72 h) sont inchangés.
