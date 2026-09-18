# Pilote de sonde (unité B) — addendum 1 au contrat minimal

> **Document de conception, non normatif.** Il complète
> `L3-PILOT-CONTRACT.md` sur trois points que la revue n'avait pas
> couverts. Il ne modifie ni `MACHINE-V2.md` (gelé, `87fea039…`), ni
> `ROADMAP-V5.2.md`, ni le contrat de preuve L3 1.2 + 1.3 — là où un texte
> normatif doit bouger, il le dit et nomme l'instrument. Aucun code.

> **Réaligné sur la révision R7 le 2026-09-18.** La table des traces par
> scénario du §3 (« C1a `resting` puis `fill` ; C1b … ; C4c … ») et le
> critère 1 de §3 (« dix lignes `plan` ») décrivent le protocole
> **antérieur à R7**, dont les étiquettes sont retirées. La trace nominale
> qui fait foi est celle des cinq scénarios de §2ter.5, écrite dans
> `tests/test_probe_pilot.py` (`TRACE`) et confrontée au plan gelé par ses
> empreintes ; l'ensemble à mesurer et sa transposition en lignes durables
> sont ceux de l'addendum 1.7 du contrat de preuve
> (`docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md`).
> Tout le reste — source du prix (§1), contrat de l'ordre `resting`
> (§1bis), coupe-circuit et objet d'autorisation (§2, qui compte désormais
> **neuf** noms, `commit` compris), séparation H / T (§3) et découpage
> B1 / B2 (§4) — reste ce que le code tient.

**2026-09-07.** Base : `main` `3bfeb7b` (unité A mergée, PR #434). L'arbre
porte du code non committé — `probe_port.py`, `probe_pilot.py`, `probe.py`
modifié, `tests/test_probe_pilot.py` — écrit d'après le contrat minimal.
Cet addendum ne le revoit pas ligne à ligne ; il nomme ce qu'il **refuse**
de ses choix quand la décision l'exige.

---

## 1 · Source du prix

### Décision

**Le verbe est `metaAndAssetCtxs`** (endpoint `info`, public, non signé).
Une seule réponse porte, pour chaque instrument de l'univers, à la fois
`szDecimals` (dans `universe[i]`) et `markPx` (dans `assetCtxs[i]`, même
index). Un seul appel, donc une seule ligne `call` et une seule ligne
`answer` : le prix de marque et le pas sont lus **au même instant**, et
c'est cette ligne qui les date.

Le dépôt a déjà cette capacité : `data/adapters/hyperliquid.py:12-19` lit
`markPx` par ce verbe, `intraday/hlpos.py` aussi (`BRIQUES.md`). Le pilote
n'invente rien ; il témoigne une lecture que le projet fait déjà.

**Refusés, nommément :**

| Chemin | Pourquoi il tombe |
|---|---|
| `userFillsByTime` comme source de prix (`ProbePort._resting_price`, arbre non committé) | un compte neuf n'a aucun fill ; un fill est un prix **passé**, pas un prix de marque ; la spec exige « le prix de marque lu » (§2quater.2.3 point 2 et *(e)*) |
| `allMids` | rend des **mids**. Un mid n'est pas un prix de marque, et le renommer en ferait un. Ne rentre pas dans la table des verbes |
| `midPx`, `oraclePx` de `assetCtxs` | même réponse, autres champs : seul le champ nommé **`markPx`** est le prix de marque. Le pilote ne dérive jamais un prix de marque d'un autre champ |
| `meta` seul | donne `szDecimals` sans prix : deux verbes pour un fait, deux instants |
| quantité constante (`_qty` → `0.01`, arbre non committé) | un fait de marché inventé hors ligne, contre la docstring qui le dit elle-même. La quantité est **dérivée** : plus petit multiple du pas `szDecimals` dont le notionnel au `markPx` lu est ≥ 10 $ (§2quater.2.3 point 2, classe A) |

**Date et réseau de lecture.** Ils ne sont pas des champs neufs : la ligne
`answer` porte `t_wall` et `t_mono`, le genesis porte `network`. La
déclaration exigée par §2quater.2.3 *(e)* — instrument, `szDecimals`, prix
de marque, « chaque valeur avec sa date de lecture » — est écrite dans les
**faits locaux** de la tentative avec le `seq` de la ligne `answer` qui la
fonde, jamais recopiée d'ailleurs.

**Vocabulaire fermé du transcript.** La table §3.2 du contrat de preuve
(huit verbes) ne connaît pas `metaAndAssetCtxs`, et `transcript.py` la
recopie (`VERBS`). L'ajouter relève d'un **addendum dérivé au contrat de
preuve (1.4)**, pas d'une révision de la spécification gelée :
`MACHINE-V2.md` ne fixe aucune table de verbes de transcript, nomme déjà
`meta` comme source de classe A pour `szDecimals`, et exige un prix de
marque lu. Le précédent est l'addendum 1.3 (« ce qui est AJOUTÉ, et devient
normatif »). Aucune mesure n'existe : rien n'est invalidé. L'addendum 1.4
est une **PR documentaire, mergée AVANT B1** (précédent #418).

### Invariants

- **P1** Tout prix ou pas utilisé par le port vient d'une ligne `answer
  metaAndAssetCtxs` de la **même incarnation**, de `seq` inférieur au
  `call place` qu'il dimensionne. Pas de constante, pas de cache entre
  incarnations, pas de mid.
- **P2** La quantité d'une intention est dérivée de (`markPx`,
  `szDecimals`) de cette même ligne, par la règle de classe A, et la ligne
  `call place` porte la quantité **et** le `seq` de la lecture qui l'a
  fondée.
- **P3** Le port ne lit jamais un prix par un verbe hors table ; `allMids`
  n'entre pas dans `VERBS`, et un test le tient par liste exacte.
- **P4** La règle de prix d'une intention (règle passive pour une
  intention `resting`, IOC au marché, clôture reduce-only) est une donnée
  du plan ; le **nombre**
  est dans la ligne `call`. Une règle documentée d'arrondi de prix existe
  (chiffres significatifs, décimales selon `szDecimals`) : le plan la
  cite avec sa page et son empreinte, comme toute entrée `documented`.

### Critères d'acceptation

1. Sur la doublure, retirer la réponse `metaAndAssetCtxs` → aucun `place`
   n'atteint le signataire, le scénario vaut non mesuré, refus nommé
   « aucun prix de marque lu ».
2. Changer `markPx` dans la doublure change le prix du `call place` et la
   quantité ; changer `midPx` ou `allMids` ne change **rien**.
3. Chaque `call place` porte un `seq` de lecture antérieur, de la même
   incarnation, dont la ligne est bien un `answer metaAndAssetCtxs`.
4. `VERBS` de `transcript.py` == la table 1.4 exactement ; `allMids`,
   `meta`, `userFillsByTime`-comme-prix rougissent le test de liste.
5. Les faits locaux portent instrument, `szDecimals`, `markPx`, `seq`,
   `t_wall` — et le test compare ces valeurs à la ligne du transcript.

### Conditions d'arrêt

Réponse absente, illisible, sans l'instrument, `markPx` non numérique,
`szDecimals` absent → le scénario ne place rien et vaut non mesuré ; la
borne décide de la suite. Ce n'est pas une rupture (§6.1).

### 1bis · Contrat minimal de l'ordre `resting`

*Ajouté à la demande de Vincent (2026-09-07). Il ne prescrit aucun
algorithme, ne garantit aucun fill et ne garantit pas davantage qu'un
ordre repose : il ferme ce qu'il faut pour CONSTATER un ordre `resting`
selon les formes officielles de l'API.*

**Trois valeurs, trois noms, jamais confondus.**

| Nom | Ce que c'est | D'où ça vient | Où ça s'écrit |
|---|---|---|---|
| `reference_mark_px` | la valeur de **valorisation et de dimensionnement** | le champ `markPx` d'une ligne `answer metaAndAssetCtxs` | la ligne `answer` qui la porte ; recopiée dans les arguments du `call place` avec le `seq` de cette ligne |
| `limit_px` | le **prix de l'ordre**, celui qui part | dérivé de `reference_mark_px` selon la **règle passive déclarée par le plan** et les **contraintes documentées de prix** ; cette dérivation ne prouve pas que l'ordre repose dans le carnet | les arguments du `call place`, et eux seuls |
| `tif` | le **comportement demandé** à l'exchange | une donnée de l'intention, dans le plan | les arguments du `call place` |

Un `reference_mark_px` n'est jamais envoyé ; un `limit_px` ne valorise
jamais rien. Les deux figurent côte à côte dans la même ligne `call`, et
c'est cet écart, lisible, qui dit ce que la sonde a fait du prix qu'elle
a lu.

**Source documentée de `limit_px` et son témoignage.** La seule source
est `markPx` (classe A par `metaAndAssetCtxs`, §1) transformé par une
règle du plan ; le plan n'admet aucune autre entrée de prix (pas de
carnet, pas de mid, pas de fill). Dans le transcript, la ligne `call
place` porte `limit_px`, `tif`, `reference_mark_px`, `reference_seq` et
l'identifiant de la règle ; `reference_seq` désigne une ligne `answer
metaAndAssetCtxs` de la **même incarnation**, de `seq` inférieur, et un
lecteur doit pouvoir recalculer `limit_px` à partir de cette ligne, de la
règle et de l'arrondi — sinon la ligne `call` est refusée par le lecteur
comme non fondée.

**Règles documentées de tick et de taille, imposées.** Elles viennent de
la page officielle *Tick and lot size*, citée dans le plan avec sa page et
son empreinte comme toute entrée `documented` : un prix a au plus cinq
chiffres significatifs, au plus `6 − szDecimals` décimales pour un perp,
un entier étant toujours admis ; une taille est un multiple du pas
`szDecimals`. Le port applique ces contraintes à `limit_px` et à la
quantité ; si elles rendent un prix nul ou une quantité sous le notionnel
minimal, l'intention est `NOT_RUN`, zéro appel. **Aucune règle de
dérivation ni d'arrondi ne garantit que l'ordre ne traverse pas le
carnet** : la dérivation produit un prix conforme aux contraintes
documentées, elle ne prouve rien de ce que l'exchange en fait. Les statuts
`tickRejected`, `minTradeNtlRejected` et `badAloPxRejected` de la
taxonomie gelée sont les rejets positifs correspondants : ils se lisent,
ils ne se rattrapent pas.

**`tif` d'une intention `resting`.** Ensemble fermé `{Alo, Gtc}` ; `Ioc`
est exclu, un ordre immédiat-ou-annulé ne repose jamais. Avec `Alo`, un
ordre qui aurait immédiatement matché **peut être annulé ou rejeté** par
l'exchange ; avec `Gtc`, il peut matcher. Ni l'un ni l'autre n'établit
quoi que ce soit avant la réponse. Le plan déclare lequel par intention ;
le contrat n'en impose aucun.

**L'accusé `resting` positivement établi.** Une seule forme, lue par une
seule fonction : la ligne `answer place` dont le corps est `status: ok`
avec `response.data.statuses` de longueur un et `statuses[0].resting.oid`
entier — ce que `read_order_answer` (gelé) rend comme accepté-`resting`,
par opposition à `filled`. Un accusé `filled` n'est pas `resting` ; un
`error` est un rejet ou un inconnu selon la règle gelée ; toute autre
forme est `UNKNOWN`. L'accusé seul ne suffit pas : **le prédicat
`resting` est établi par un accusé `resting {oid}` PUIS une `answer
orderStatus` de statut `open` portant le même `oid`**, et par rien
d'autre — ni la dérivation du prix, ni le `tif` demandé, ni l'absence de
fill à un instant.

**Tentatives bornées.**

- une intention = un `call place`, au plus, par tentative ; aucune
  relance, silencieuse ou non, quelle que soit la réponse ;
- chaque intention garde son `cloid` ; L1 refuse déjà une identité
  connue du journal, et le port n'envoie que les `cloid` du plan ;
- **avant** l'émission — pas de référence de prix, arrondi impossible,
  quantité sous le minimum, témoin brisé pour un `place` non
  reduce-only — l'intention est `NOT_RUN` : zéro appel, scénario non
  mesuré ;
- **après** l'émission, deux choses distinctes sont décidées, et jamais
  par la même règle : le **résultat du scénario** et l'**état de
  sécurité** de la campagne.

  *Résultat de scénario, campagne qui peut poursuivre.* Un `Alo` rejeté,
  un accusé `filled` là où `resting` était requis, un `tickRejected`, ou
  tout autre résultat négatif **positivement classé** par le lecteur
  gelé, **entièrement réconcilié** (clôture reduce-only exécutée si une
  position existe) et **revenu plat** (borne nulle relue, aucun `cloid`
  du plan ouvert) : le prédicat du scénario est **faux**, il est publié
  ainsi, et la campagne peut poursuivre (§6.1).

  *État de sécurité, campagne `BLOCK` et arrêt.* Une réponse illisible,
  une issue `UNKNOWN`, un `unknownOid` non résolu, un ordre
  **potentiellement vivant**, ou une mise à plat non établie : la campagne
  passe en `ARMED`, la mise à plat L2 s'exécute, le verdict est `BLOCK`
  et la campagne s'arrête.

  Aucune valeur ne dit « réussite ». L'issue d'une intention émise est la
  classe que le lecteur gelé rend (accepté-`resting`, accepté-`filled`,
  rejeté, inconnu) ; l'établissement du `resting` est un **prédicat
  dérivé** des lignes, jamais un statut écrit. **`RUN` signifie que tous
  les scénarios prévus ont été exercés et durablement relus, pas que
  leurs prédicats sont positifs.**

**Rattachement dans le transcript.** `reference_seq` est la seule
jointure : prix envoyé → ligne de lecture qui l'a fondé. Le lecteur refuse
un `call place` dont `reference_seq` ne désigne pas une `answer
metaAndAssetCtxs` de la même incarnation, ou dont le `limit_px` ne se
recalcule pas depuis elle.

**`t_wall` est l'heure locale de réception.** Sur toute ligne `answer`,
`t_wall` est l'horloge murale du processus à la réception, et rien
d'autre ; l'horodatage de l'exchange, quand il existe (`statusTimestamp`,
`time` d'un fill), vit dans le `body` et ne se compare à `t_wall` que sous
une borne de désynchronisation mesurée et publiée (§5.9). Aucun document
ni rapport n'appelle `t_wall` « timestamp d'exchange ».

**Critères d'acceptation.**

1. Sur la doublure, un `call place` d'intention `resting` porte
   `limit_px`, `tif`, `reference_mark_px`, `reference_seq` ; changer
   `markPx` change `limit_px` par la règle et par l'arrondi ; le lecteur
   recalcule `limit_px` et l'égalité tient.
2. `reference_seq` pointant hors incarnation, ou sur un autre verbe →
   ligne refusée par le lecteur ; le test le montre sur un fichier écrit à
   la main.
3. Un `szDecimals` qui rend l'arrondi impossible → `NOT_RUN` de
   l'intention, zéro appel sur le signataire.
4. Doublure répondant `filled` à une intention `resting` → prédicat du
   scénario faux, clôture reduce-only émise, borne nulle relue, campagne
   continue ; doublure répondant `error` post-only → prédicat faux, aucun
   second `place` sur le même `cloid`, aucun `place` d'un `cloid` neuf,
   campagne continue ; doublure répondant une enveloppe illisible ou un
   `unknownOid` qui ne se résout pas → `ARMED`, mise à plat L2, verdict
   `BLOCK`.
5. `tif` hors `{Alo, Gtc}` dans le plan → le plan ne se construit pas.
6. Aucune ligne, aucun rapport, aucun test ne nomme `t_wall` autrement
   qu'heure locale de réception ; un test de vocabulaire le tient.

---

## 2 · Coupe-circuit

### Confirmation

**Le pilote ne possède aucun pouvoir de désarmement.** `Safety.disarm`
existe (`safety.py:109`) et n'est appelé nulle part dans `src/` ; le
pilote non committé ne l'importe pas et refuse `NOT_RUN` sur un journal
armé. Le journal L1 est armé par absence, illisibilité ou troncature
(`safety.py:79`). C'est la doctrine de §2quater.2.3 *(d)* : « désarmé
uniquement par l'autorisation de Vincent pour la durée du run ; réarmé
automatiquement au terme ». Elle est écrite pour le canary ; l'appliquer à
la sonde ne modifie rien, elle **s'y applique**.

Ce qui manque est l'**objet** qui rend ce désarmement constatable pour un
run précis. Sans lui, un `unblock` écrit à la main, pour n'importe quel
run, suffirait — et « le journal est désarmé » ne dirait pas **pour quoi**.

### L'objet minimal d'autorisation externe

Un fichier JSON **committé hors de `data/probe/`** — proposé :
`docs/machine/probe-runs/<run>.json`. Hors de `data/probe/`, parce que ce
répertoire est la seule sortie que la sonde a le droit d'écrire : un
fichier qui y vivrait pourrait être produit par la campagne elle-même.
Partout ailleurs, la moindre modification est un écart à HEAD, donc un
refus (addendum 1.3 §2.5).

| Champ | Contenu | Ce qu'il tient |
|---|---|---|
| `authority` | `"Vincent"`, date de la décision | qui autorise. La **preuve** d'autorité est la gouvernance du dépôt : le fichier atteint l'arbre par un merge sur `main`. Limite déclarée : le pilote prouve « fichier = HEAD », pas « mergé par Vincent » |
| `run` | `network` (`testnet`), identifiant de run, étiquette `probe:<réseau>:<candidat>`, `account_address` | l'identité du run. **L'identifiant de run vient de ce fichier**, plus d'un horodatage : `Probe(run=…)` l'accepte déjà |
| `anchors` | `plan_sha256` (d'un mode sec au même commit), `policy_sha256`, et les empreintes octet pour octet de `probe_pilot.py`, `probe_port.py`, `transcript.py`, `probe.py` — en plus des quatre gelées | ce qui a été autorisé, exactement. Le commit ne peut pas s'auto-contenir ; les empreintes, si |
| `validity` | `valid_from`, `valid_until` (UTC), `attempts_max: 1` | la durée. Le `t_wall` du genesis doit tomber dans la fenêtre |
| `sha256` du fichier | calculé, jamais écrit dedans | l'ancrage : c'est lui que le journal porte |

**Le désarmement** est une ligne `unblock` du journal L1, écrite par un
acte d'opérateur **hors du pilote** — une commande d'une seule fonction,
livrée en B2 sous un module distinct, jamais importé par le pilote — dont
le champ `why` vaut `probe-authorization:<sha256 du fichier>`. Le pilote
**constate** : il recalcule l'empreinte du fichier, relit le dernier
événement `block`/`unblock` du journal, et exige l'égalité.

**Réarmement terminal.** Toute campagne qui a ouvert le journal se termine
par `Safety.arm("fin de campagne <run>")`, quel que soit le verdict. Armer
est le seul pouvoir du pilote sur le coupe-circuit. Un second run exige un
second fichier et un second acte d'opérateur.

### Invariants

- **K1** Le module du pilote ne contient ni appel, ni import, ni chaîne
  `disarm` / `unblock` hors lecture ; un test l'établit par introspection
  **et** par effet : sur un journal armé, le pilote rend `NOT_RUN` et le
  journal est inchangé après l'appel.
- **K2** `NOT_RUN`, zéro contact, quand l'autorisation manque, ne se lit
  pas, diverge sur **un** champ (réseau, run, étiquette, compte,
  `plan_sha256`, `policy_sha256`, une empreinte), est hors fenêtre, ou
  quand le dernier événement du journal n'est pas un `unblock` portant son
  empreinte exacte.
- **K3** La dernière ligne du journal L1 copié dans la tentative est un
  `block`, sur tout chemin qui a écrit un genesis.
- **K4** Les faits locaux portent l'empreinte de l'autorisation constatée ;
  c'est ce qui distingue une tentative T d'une tentative H (§3).

### Critères d'acceptation

1. Journal armé, autorisation valide → `NOT_RUN` nommant l'acte manquant,
   journal identique octet pour octet avant et après.
2. Journal désarmé avec `why` d'un **autre** fichier, ou d'un fichier
   modifié d'un octet → `NOT_RUN`, zéro appel sur `http` et le signataire.
3. Chaque champ de l'autorisation, altéré un à un → `NOT_RUN` nommant le
   champ ; fenêtre dépassée → `NOT_RUN`.
4. Campagne nominale et campagne armée : dernière ligne du journal =
   `block` ; un second `run()` sur le même journal → `NOT_RUN`.
5. Le module du pilote passe une liste blanche exacte des méthodes de
   `Safety` qu'il appelle : `flatten`, `arm`, et la lecture d'état. Rien
   d'autre.

### Conditions d'arrêt

Autorisation manquante ou divergente → `NOT_RUN` avant tout contact.
Journal illisible → armé → `NOT_RUN`. Ces refus n'écrivent rien nulle
part.

---

## 3 · Preuve hors ligne du chemin nominal

### Décision

**Pas de simulateur.** La plus petite doublure suffisante est un objet de
test, dans `tests/`, qui implémente **les deux seams que le transport gelé
expose déjà** — `http(body)` et un `signer` à quatre méthodes (`order`,
`market_open`, `cancel_by_cloid`, `withdraw_from_bridge`) — et rien
d'autre. Elle tient un carnet par coin (ordres `resting` avec `oid`
compteur, position, fills) et applique, **entre deux appels**, les
événements qu'une **trace par scénario** lui dicte : `fill`,
`partial_fill(sz)`, `cancel_answered_success`, `cancel_answered_error`,
`unknownOid_once`, `nothing`. Déterministe : compteurs pour `oid`, `tid`
et temps ; aucune horloge, aucun aléa.

**Elle ne revendique rien de Hyperliquid.** Chaque forme de réponse qu'elle
rend est **une fixture déjà utilisée par les tests gelés de L1**
(`tests/test_hl_transport.py`, lecteurs `read_order_answer`,
`read_status_answer`, `_open_rows`, `_positions`, `_fills`) : une seule
source de formes, jamais une seconde description de l'API. Une forme que
L1 ne lit pas n'existe pas dans la doublure. Ce que la doublure prouve
s'appelle **H** : le pilote, le port, L1 et L2 produisent les lignes, les
appels, les bornes et les transitions attendus. Ce qu'elle ne prouve
jamais s'appelle **T** : ce que l'exchange répond.

### Transitions nécessaires, et aucune de plus

| Pour | Transitions |
|---|---|
| L1 (`Executor`) | `place` → `resting{oid}` ou `filled{oid}` ou `error` ; `cancel` → `success` ou l'erreur documentée ; `orderStatus` → `order{status, oid, origSz, sz}` ou `unknownOid` ; `snapshot` → `openOrders`, `clearinghouseState`, `userFills` cohérents avec le carnet |
| Port | `metaAndAssetCtxs` → `universe` + `assetCtxs` avec `szDecimals` et `markPx` pour l'instrument ; `userFillsByTime` → liste |
| L2 (`Safety.flatten`) | après `block` : `cancel` des ordres inventoriés → `success` ; lecture → position ; `place` reduce-only → `filled` → position nulle |
| Porte | `withdraw_from_bridge` → une chaîne de refus non déclarée → `TO_QUALIFY` |
| Pannes | témoin qui échoue à la ligne k ; `http` qui lève ; `snapshot` illisible ; `place` qui lève |

Une trace par scénario, dans une table fermée de la doublure, clé = nom de
`SCENARIOS` : C1a `resting` puis `fill` ; C1b `resting` puis `success` ;
C1c `resting`, `partial_fill`, `success` ; C1d `resting` (accusé jeté au
port), `unknownOid_once`, puis `order` ; C2 fills présents ; C3 `order` ;
C4a `resting`, `success` ; C4b `resting`, `fill`, erreur documentée ;
C4c `resting`, `fill` et `success` au même appel ; `flat` accusé jeté puis
séquence L2.

### Séparation H / T, explicite

| | H — preuve hors ligne | T — mesure testnet |
|---|---|---|
| exchange | doublure de `tests/` | Hyperliquid testnet |
| artefacts | tests, `MUTATION-EXECUTION.json`, dossier §12 | `data/probe/<réseau>/<run>/<tentative>/`, committé |
| autorisation | fixture temporaire, hors arbre | fichier de §2, committé, constaté dans les faits locaux |
| ce qui est établi | orchestration, ordre des lignes, bornes, `ARMED`, verdicts | ce que l'API répond, classe C |
| ce qui est interdit | écrire sous `data/probe/` ; nommer une réponse « mesurée » | conclure sur un scénario sans le lecteur §5 |

Le pilote **ne sait pas** contre quoi il tourne, et c'est voulu : un pilote
capable de distinguer la doublure se comporterait autrement devant elle.
La séparation est une propriété des **artefacts** (K4), pas du code.

### Invariants

- **H1** La doublure n'a aucune méthode publique hors les deux seams ; sa
  table de traces est fermée sur `SCENARIOS`.
- **H2** Chaque forme rendue est importée des fixtures de L1 ; un test
  échoue si la doublure définit une forme que ces fixtures ne portent pas.
- **H3** Aucun test H n'écrit sous `data/probe/` ; le garde de HEAD le
  verrait, et un test l'affirme directement.
- **H4** Le rapport d'une tentative H et celui d'une tentative T ont la
  même structure ; seul le fait local « autorisation constatée » les
  distingue, et il est absent en H.

### Critères d'acceptation

1. Campagne nominale sur la doublure → `RUN`, dix lignes `plan`, chaque
   `cloid` avec au moins un `call`, bornes autour de chaque scénario,
   porte appelée une fois, dernière ligne du journal `block`.
2. Pour chaque scénario, la trace produit exactement les lignes du
   contrat §5.2–5.7 pour sa colonne « transcript seul » (ordre des `call`,
   `discard`, `answer`) — et rien sur les deux autres colonnes.
3. Pour tout k de la trace nominale, panne du témoin en k → `BLOCK`,
   `Safety.flatten` une fois, lectures atteintes après k.
4. Trace « `snapshot` illisible » après le scénario i → `ARMED` en i,
   le scénario i+1 n'écrit rien.
5. Mutation : une forme de réponse retirée des fixtures L1 fait rougir la
   doublure, pas seulement le test qui l'utilise.

### Conditions d'arrêt

Une trace qui exigerait une forme absente des fixtures L1 **n'est pas
écrite** : la propriété manquante est nommée comme T, jamais simulée.

---

## 4 · Livraison : B1 / B2

**Tranchée : deux unités**, et la condition posée est tenue.

Le plafond de douze fichiers (§2quater.6) rend l'unité unique impossible
sans amputation : pilote, port, doublure, `probe.py`, `transcript.py`,
leurs cinq tests, la commande de désarmement, l'objet d'autorisation, la
campagne de mutation et ses deux fichiers, `.qa`, trois documents.
Dix-sept. Mais le découpage ne se justifie pas par le plafond seul.

**B1 — le substrat, sans pilote.** `probe.py` (plan avec intentions,
identités L1), `probe_port.py`, `transcript.py` (verbe 1.4), la doublure,
leurs tests, mutation, `.qa`, dossier. **Onze fichiers.** Elle réduit à
elle seule une incertitude **décisionnelle** : *les L1 et L2 gelés
peuvent-ils être pilotés par un port témoin qui pose un ordre `resting`
sous les identités du plan, avec une mise à plat L2 qui neutralise ces
ordres ?* Si non, D2 tombe, et la spec dit quoi faire : retour en
conception. Elle ne livre **aucun chemin nominal** : pas de `run()`, pas de
verdict, pas de procédure ; le port est exercé par ses tests en pilotant
`Executor` et `Safety` sur la doublure, et sa liste de verbes est exacte —
rien de dormant, rien de factice. **Condition** : `probe_pilot.py` et son
test **restent hors de B1**.

**B2 — le pilote.** `probe_pilot.py`, son test, la commande de
désarmement, le schéma et l'exemple d'autorisation, mutation, `.qa`,
`EXECUTION-PROPRIETES.md`, `PILOTAGE.md`, `PLAN-EXECUTION-EXTERNE.md`
(commandes : contrôle d'identité, désarmement, pilote). **Onze fichiers.**

**Avant B1, une PR documentaire** : addendum 1.4 au contrat de preuve
(verbe `metaAndAssetCtxs`, position du témoin, formule d'identité,
autorisation de run), plus `L3-PLAN.md`. Précédent : #418 avant L3-1.

---

## 5 · Verdict : **PASS**

Rien de ce qui précède ne touche `MACHINE-V2.md`. Le prix de marque, le
pas, le notionnel minimal, le coupe-circuit désarmé par autorisation et
réarmé au terme, la séparation H / T : la spec les nomme déjà ; cet
addendum dit **par quel verbe, quel objet et quelle doublure** ils se
tiennent pour la sonde.

Exigences reportées sur B1, B2 et C :

1. addendum 1.4 au contrat de preuve mergé **avant** B1 ;
2. en B1, le prix vient de `metaAndAssetCtxs` et la quantité est dérivée —
   `_resting_price` sur les fills et `_qty` constant de l'arbre non
   committé ne survivent pas ;
3. B1 ne contient aucun code de campagne ; B2 contient l'objet
   d'autorisation, la commande de désarmement hors pilote, et la preuve
   K1–K4 ;
4. la doublure vit dans `tests/`, ses formes sont les fixtures de L1, et
   H3 est tenu ;
5. aucun appel réel, aucune clé, aucun VPS : T reste soumis à
   l'autorisation séparée du plan externe, désormais **matérialisée** par
   le fichier de §2 ;
6. le contrat de l'ordre `resting` (§1bis) est tenu en B1 : trois valeurs
   nommées, `reference_seq` comme seule jointure, règles de tick et de
   taille citées avec page et empreinte, `t_wall` = heure locale de
   réception ;
7. la récupération §6.3 et le rejeu §6.5 forment une **unité C
   obligatoire**, après B2, jamais simulés dans B1 ni B2.

**Autorité.** Cet addendum et les décisions D1 à D4 du contrat minimal
sont **ratifiés conditionnellement par le message de Vincent du
2026-09-07**, ratification effective après trois corrections mécaniques —
retrait de toute garantie de non-traversée par l'arrondi, séparation du
résultat de scénario et de l'état de sécurité, correction de l'autorité —
qui sont appliquées dans le présent texte. Aucune acceptation ne
préexistait à ce message. Fable et ChatGPT sont des **conseillers** ;
**Vincent est l'autorité de cette décision.**

**Prochaine action autorisée** : transmission à Opus pour la PR
documentaire de l'addendum 1.4, puis B1. Aucun nouveau tour de
conception.
