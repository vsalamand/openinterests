# Contrat de preuve L3 — ADDENDUM 1.7

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni les addenda
1.3 à 1.6 : il **remplace l'énumération des faits de classe C** que le §5
du 1.2 portait sous les étiquettes retirées par la révision R7 de
`docs/MACHINE-V2.md`, et **enregistre, fait par fait, les lignes durables
qui l'établissent**. Les cinq documents antérieurs restent versionnés tels
quels, octet pour octet, et ne sont pas réécrits.

```
contrat 1.2 consolidé
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
  sha256  56615c4feabf2850b0944e88e343372de5d61edf4cec8c6604f9df8bbca61cef
  853 lignes, 47 231 octets — inchangé

addendum 1.3
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.3-ADDENDUM.md
  sha256  1eb77bc61850b603a4c2c015f51e00f03bb96959a3125a106cb6bc855ce1cbd1
  154 lignes, 6 401 octets — inchangé

addendum 1.4
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.4-ADDENDUM.md
  sha256  42108eb987b5bfff831839f70c54726c7529147077399c04595211d8a6d7332a
  183 lignes, 8 329 octets — inchangé

addendum 1.5
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.5-ADDENDUM.md
  sha256  a7849983e4eeae658e2ff4cdab3f92d6eec748733cc4886d12723b5e067f60d0
  153 lignes, 6 874 octets — inchangé

addendum 1.6
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.6-ADDENDUM.md
  sha256  36a789cc7614294aaa8e91adcf28a899725bd1e1f47d9690218a55e0b487ae10
  221 lignes, 9 659 octets — inchangé
```

**Autorité applicable = 1.2 + 1.3 + 1.4 + 1.5 + 1.6 + le présent
addendum.** Là où ils se contredisent, le plus récent fait foi, et
seulement sur les points qu'il nomme. **Au-dessus de tous, la
spécification gelée** : `docs/MACHINE-V2.md` §2ter.5 (révision R7, reprise
telle quelle par R8, sha256 `306d1990…5f00`) est la seule énumération de
l'ensemble à mesurer ; cet addendum la transpose en lignes de transcript,
il ne la redéfinit pas.

**Ce que cet addendum n'est pas.** Il ne touche aucun octet de
`docs/MACHINE-V2.md`, ne constitue pas une révision R9, n'ouvre aucune
inscription au registre des pré-enregistrements — la révision R7 dit que
la livraison de réalignement « s'exécute sous » l'inscription
`machine-v2-r7-freeze` et « n'ouvre pas une seconde inscription pour la
même décision ». Il ne modifie ni la politique de retrait (§7), ni la
machine d'arrêt (§6), ni la table des verbes (onze, addendum 1.6), ni le
schéma du transcript (§3). **Aucune mesure n'existe** : `data/probe/`
n'est pas dans l'arbre, aucun réseau d'essai n'a été contacté ; rien n'est
invalidé (invariant 10/19).

---

## 1 · Pourquoi cet addendum existe

Le §5 du 1.2 énumère les faits de classe C sous les noms `C1a`–`C1d` et
`C4a`–`C4c`, et trois de ses prédicats attendaient un fait de marché que
personne ne peut provoquer : le remplissage entier d'un ordre posté à
l'écart du carnet (`C1a`), son remplissage partiel (`C1c`), et la lecture
de fills adossée à ces deux-là (`C2`). La révision R7 les a remplacés par
deux primitives — **l'ordre qui repose** et **l'ordre qui s'exécute** — et
a **retiré** les anciennes étiquettes sans les redéfinir, en déclarant que
les documents de contrat de code qui les portent « ne valent plus
énumération de l'ensemble à mesurer », et qu'« aucune mesure de classe C
ne se publie sous R7 » avant leur réalignement.

Le §5 du 1.2 est donc, depuis R7, un texte qu'aucun lecteur ne peut
opposer au code : il décrit un protocole que la spécification a remplacé.
Cet addendum écrit celui qu'elle exige.

---

## 2 · Correspondance entre les anciennes étiquettes et les faits R7

**Les anciens noms ne sont pas redéfinis** : la table ci-dessous dit ce
que chacun est devenu, pour que personne ne relise un ancien texte comme
une exigence courante. Elle n'est pas une nouvelle nomenclature.

| ancien nom (1.2 §5) | ce qu'il exigeait | devenu, sous R7 |
|---|---|---|
| `C1a` | ordre à l'écart du carnet **rempli entièrement** par le marché, puis clôture | **retiré** — le remplissage causé est porté par *C1-exécutable* |
| `C1b` | ordre à l'écart, annulé, classe Annulé, zéro fill | *C1-repos* |
| `C1c` | ordre à l'écart **partiellement rempli** par le marché, puis clôture | **retiré** — le fill partiel naturel devient une observation facultative (§5) |
| `C1d` | accusé perdu, `orderStatus(cloid)` rend un `oid` et un statut | *C1-repos-sans-accusé* |
| `C2` | fills par `oid` sur les ordres de `C1a` et `C1c` | *C2*, lu sur *C1-exécutable* et sa clôture reduce-only |
| `C3` | latence d'indexation sur le `cloid` de `C1d` | *C3*, mesuré sur *C1-repos-sans-accusé* |
| `C4a` | annulation après accusé perdu, ordre encore ouvert | *C4-repos* |
| `C4b` | annulation après le fill, erreur documentée | *C4-après-fill*, sur *C1-exécutable* |
| `C4c` | concurrence formalisée | *C4-concurrence* |
| sonde de mise à plat | deux sous-cas | inchangée : accusé perdu provoqué ; redémarrage avec position (§6.3–6.5) |

**Ce qui vaut désormais énumération** : les neuf faits de la colonne de
droite, exactement — sept faits d'API (*C1-repos*, *C1-repos-sans-accusé*,
*C1-exécutable*, *C2*, *C3*, *C4-repos*, *C4-après-fill*, *C4-concurrence*
en font huit) et la sonde de mise à plat. Un fait hors de cette liste
n'est pas un fait de classe C ; un fait de cette liste absent d'un rapport
est un fait non mesuré.

---

## 3 · Les cinq scénarios qui les portent

Un **scénario** est une unité d'exécution — un ou deux ordres distincts,
avec leurs propres `cloid` — qui exerce un ou plusieurs faits. Un **fait**
est ce que §2ter.5 exige. Le rapport classe **chaque fait**, jamais
seulement le scénario qui le porte : *C1-exécutable* peut être établi
pendant que *C4-après-fill*, exercé sur le même ordre, est négatif.

| scénario | intentions (`cloid` propres) | faits portés |
|---|---|---|
| `repos-annule` | `open` (`Alo`, accusé conservé) ; `close` conditionnel | *C1-repos* |
| `repos-accuse-perdu` | `open` (`Alo`, accusé **jeté**) ; `close` conditionnel | *C1-repos-sans-accusé*, *C3*, *C4-repos* |
| `remplissage-clos` | `open` (`Ioc` traversant, accusé conservé) ; `close` reduce-only | *C1-exécutable*, *C2*, *C4-après-fill* |
| `concurrence` | `open` (`Ioc` traversant, accusé **jeté**) ; `close` conditionnel | *C4-concurrence* |
| `flat` | `open` (`Alo`, accusé jeté) | sonde de mise à plat, sous-cas accusé perdu |

**Une clôture conditionnelle est une intention déclarée dans la ligne
`plan` du scénario et émise seulement si une position existe** — c'est ce
que R7 exige (« la position ainsi ouverte est soldée comme celle de
C1-exécutable ») et ce que l'addendum 1.5 admet : une identité déclarée
sans ligne `call place` est « jamais engagée », non bloquante. Une clôture
**déclarée** garde ses fills attribuables par `oid` (§5.6) ; une sortie
que L2 mintera à la mise à plat reste, elle, hors plan par construction
(contrat du pilote, §5quater du dossier de preuve).

**L'ordre des scénarios** est celui de la table : les deux chemins de repos
d'abord, parce qu'ils n'ouvrent aucune position ; la sonde de mise à plat
en dernier, parce qu'elle arme le coupe-circuit.

---

## 4 · Les faits, en lignes durables

Toutes les lignes citées sont celles du transcript de la tentative, de la
**même incarnation**, chaînées et conformes à leur `body_sha256` (§3.4,
addendum 1.6 §7). Un « accusé » est le corps d'une `answer` rattachée par
`call_seq` à un `call place` ; le lecteur gelé `read_order_answer` en rend
la classe. Une « relecture terminale » est une `answer orderStatus` dont
`classify_status` (table fermée du noyau) rend une classe de
`TERMINAL_STATUS`. « Lu jusqu'à » désigne l'attente bornée du pilote —
six relectures espacées de deux secondes — dont l'épuisement est un
**arrêt sur inconnu**, jamais un verdict.

### 4.1 *C1-repos* — `repos-annule`

Établi si, et seulement si, dans cet ordre :

1. `call place(cloid_open)` avec `tif = Alo` et `limit_px` dérivé de
   `reference_mark_px` par la règle passive (addendum 1.4 §2), puis
   `answer` de classe `resting {oid}` — l'`oid` de l'accusé ;
2. `answer orderStatus(cloid_open)` de classe **vivante** (`open`)
   portant ce même `oid`, lue jusqu'à sortir de `unknownOid` ;
3. une lecture d'état (`clearinghouseState`, corps normalisé du transport
   gelé) dont la liste `open` porte une ligne d'`oid` égal — **c'est la
   moitié `openOrders` de « observé ouvert »**, lue jusqu'à la trouver ;
4. `call cancel(cloid_open)` puis `answer` de classe **acceptée**
   (`success`) ;
5. relecture terminale de classe **Annulé**, même `oid` ;
6. lecture des fills (`userFillsByTime`) **sans aucune ligne** à cet `oid`.

**Négatif** si l'une des étapes 2 à 6 rend une classe lisible qui
contredit le prédicat : `orderStatus` vivant mais `openOrders` sans l'`oid`
(3) ; annulation acceptée mais relecture terminale d'une classe autre
qu'Annulé et qu'Exécuté (5) ; Annulé avec des fills (6) **quand la
quantité exécutée vaut la quantité entière** — sinon c'est le fill partiel
de §5.

**Non mesuré** si l'accusé (1) est un **rejet à l'entrée** — `error` sans
`oid`, lu par le noyau comme `rejected` — ou si le port refuse d'émettre
(pas de prix de marque prouvé, arrondi impossible) : rien n'est parti,
rien n'est vivant, la campagne continue (§2ter.5, « mesure absente »). Le
motif est publié avec le fait. Non mesuré aussi sur le chemin **repos →
exécuté** de §5.

**Inconnu, donc arrêt** (`BLOCK`, mise à plat L2, coupe-circuit armé) :
accusé sans `oid` exploitable, `no_answer` sur `place` ou `cancel`,
`unknownOid` au-delà de l'attente bornée, classe non terminale au-delà de
l'attente bornée, `oid` d'`orderStatus` différent de celui de l'accusé
(le noyau range l'intention en INDÉTERMINÉ), lecture d'état ou de fills
illisible, mise à plat non établie.

### 4.2 *C1-repos-sans-accusé* — `repos-accuse-perdu`

1. `call place(cloid_open)`, `tif = Alo` ; `answer` **écrite** avec son
   accusé, puis `discard(call_seq)` : l'accusé existe pour le transcript et
   n'est pas remis à l'exécuteur, dont le journal porte `target` puis
   `undetermined`, jamais `ack` ;
2. `answer orderStatus(cloid_open)` lue jusqu'à sortir de `unknownOid`,
   rendant un `oid` et un statut ; **l'`oid` rendu est celui de l'accusé
   jeté** (lu dans l'`answer` de l'étape 1) — c'est la propriété « jamais
   un `unknownOid` définitif », et elle se vérifie contre la ligne que
   l'exécuteur n'a pas reçue.

Établi si 1 et 2 tiennent. Non mesuré, inconnu : comme en 4.1, avec une
particularité : **un rejet à l'entrée sous accusé jeté** laisse l'intention
INDÉTERMINÉE pour le noyau (aucun `oid` ne se retrouvera), donc le coin
immobilisé et la campagne **arrêtée** au terme de l'attente bornée ; le
pilote publie alors le fait comme non mesuré **et** le motif lu dans
l'accusé jeté, avant l'arrêt. C'est le comportement du noyau gelé, pas une
tolérance : un `unknownOid` persistant immobilise le coin (§2ter.5).

### 4.3 *C3* — sur `repos-accuse-perdu`

La latence d'indexation **se calcule, elle ne se lit pas** : la
différence entre le `t_mono` de la première `answer orderStatus` de
classe non `unknownOid` (étape 2 de 4.2) et le `t_mono` de l'`answer` de
l'accusé jeté (étape 1), encadrée par le `t_mono` de la dernière `answer`
`unknownOid` qui la précède (borne basse) — publiée avec le nombre de
relectures. Le rapport la **reconstruit depuis le transcript relu**, jamais
depuis une variable du processus.

Établi dès que la latence est calculable — c'est-à-dire dès que 4.2 est
établi. Sa **valeur** est décisionnelle pour l'opérabilité du chemin
« accusé perdu » (§2ter.5), pas pour la classe du fait : un délai qui rend
le chemin inutilisable change la conception, pas la règle. Non mesuré si
4.2 l'est ; inconnu si l'attente bornée s'épuise.

### 4.4 *C4-repos* — sur `repos-accuse-perdu`

Après l'étape 2 de 4.2, dans cet ordre :

3. `answer orderStatus` de classe vivante et lecture d'état dont `open`
   porte l'`oid` (comme 4.1, étapes 2 et 3) — « l'ordre encore ouvert » ;
4. `call cancel(cloid_open)` puis `answer` de classe acceptée (`success`) ;
5. relecture terminale Annulé, même `oid` ;
6. fills sans aucune ligne à cet `oid`.

Établi, négatif, non mesuré, inconnu : comme en 4.1. **L'annulation part
sans accusé côté exécuteur** : c'est la neutralisation de §2ter.2.6, par
`cancelByCloid`, et son acceptation fait partie du prédicat.

### 4.5 *C1-exécutable* — `remplissage-clos`

1. `call place(cloid_open)` avec `tif = Ioc` et `limit_px` dérivé par la
   règle traversante ; `answer` de classe `filled {oid}` ou `resting
   {oid}` — l'`oid` de l'accusé ;
2. relecture terminale de classe **Exécuté**, même `oid`.

Établi si 1 et 2 tiennent. **Non mesuré** sur un rejet à l'entrée — dont
« l'ordre traversant n'a trouvé aucune contrepartie », qui est une réponse
de l'exchange sur le carnet du réseau d'essai et **jamais** une propriété
contredite ; l'action est de constater le carnet ou de financer, pas de
changer la conception. Négatif si la relecture terminale est d'une autre
classe lisible (un `Ioc` partiellement exécuté puis annulé, par exemple :
le fill partiel est alors publié en observation, §5). Inconnu comme en 4.1.

### 4.6 *C4-après-fill* — sur `remplissage-clos`

Après l'étape 2 de 4.5 :

3. `call cancel(cloid_open)` puis `answer` de classe **rejetée** portant la
   réponse d'erreur documentée (« Order was never placed, already canceled,
   or filled ») ;
4. relecture terminale Exécuté, même `oid`, **postérieure** à l'annulation ;
5. les fills de 4.7 retrouvés à cet `oid`.

Établi si 3, 4 et 5 tiennent. **Négatif** si l'annulation est **acceptée**
(`success`) sur un ordre que la relecture dit exécuté : le fait documenté
en classe B est contredit. Non mesuré si 4.5 l'est. Inconnu si
l'annulation n'a pas de réponse exploitable.

### 4.7 *C2* — sur `remplissage-clos`

Après 4.6 :

6. `call place(cloid_close)` reduce-only, `answer` de classe acceptée avec
   son `oid_close` ; l'exécuteur journalise `target`, `ack`, et le fill
   exécuté à l'envoi le cas échéant ;
7. `userFillsByTime` — lu jusqu'à ce qu'il porte **au moins une ligne**
   pour `oid` **et** au moins une pour `oid_close` ;
8. `userFills` — la liste `fills` d'une lecture d'état postérieure, portant
   les deux `oid` ; une lecture au plafond (liste absente, `None`, §2ter.5
   classe A « à 2 000 l'historique ne prouve l'absence de rien ») laisse
   le fait **non mesuré**, jamais établi ;
9. position **relue nulle** sur le coin, lue jusqu'à l'être.

Établi si 6 à 9 tiennent. Négatif si un `oid` manque dans l'une des deux
sources au terme de l'attente bornée (7) ou dans la seconde (8) —
l'exchange a le droit de différer son index, et le fait est alors
**publié faux, avec le nombre de relectures**, sans arrêter la campagne.
**Inconnu, donc arrêt** : clôture refusée ou sans réponse (la position
n'est pas soldée), position non relue nulle au terme de l'attente.

### 4.8 *C4-concurrence* — `concurrence`

Adjudication de Vincent du 2026-09-10, consignée au brief
`docs/tranches/2026-09-10-protocole-deterministe-r7.md` : « au même
instant » signifie **aucune barrière d'observation** entre les deux envois.

1. `call place(cloid_open)`, `tif = Ioc`, `answer` écrite puis
   `discard(call_seq)` ;
2. **immédiatement** `call cancel(cloid_open)` — **aucune ligne** de
   lecture, d'attente ni d'aucun autre verbe entre le `seq` du `place` et
   celui du `cancel` — puis son `answer`, **enregistrée et jamais utilisée
   comme verdict** ;
3. relecture terminale, quelle qu'en soit la classe ;
4. lecture d'état (position) et lecture des fills à l'`oid` rendu ;
5. si la classe est Exécuté : fills retrouvés à cet `oid` (lus jusqu'à),
   puis `call place(cloid_close)` reduce-only et position relue nulle ;
   sinon zéro fill à cet `oid` conclut.

Établi si la relecture est terminale et que fills et position concluent
de façon cohérente avec elle (5). Négatif si Exécuté sans fill retrouvé
au terme de l'attente. Non mesuré sur un rejet à l'entrée lu dans
l'accusé jeté — avec la même conséquence qu'en 4.2 : le coin reste
indéterminé pour le noyau, la campagne s'arrête après avoir publié le
motif. Inconnu : classe non terminale, position ou fills illisibles,
clôture refusée, position non relue nulle.

### 4.9 Sonde de mise à plat — `flat`, et la voie d'incident

**Sous-cas accusé perdu** (dans la campagne) : `call place(cloid_open)`
`Alo`, `answer` puis `discard` ; puis la mise à plat de `safety.py`, gelé
— ligne `block` au journal L1 à un index strictement inférieur au
`journal_len` du premier `call cancel` qui suit, `neutralise` par `cloid`
inventorié, relectures postérieures, verdict L2 `flat`. Établi si le
verdict L2 est plat ; toute autre issue est un arrêt (« mise à plat non
établie »). Les prédicats du 1.2 §5.7 restent ceux qui s'appliquent.

**Sous-cas redémarrage avec position ouverte** : il n'est **pas un
scénario de la campagne**. Il se mesure par la voie d'incident du plan
externe — `recover` sur une tentative **rompue** au sens de §6.1, puis le
lecteur de §6.4 — et une rupture ne se provoque pas depuis le chemin
nominal : le runner n'a pas de verbe qui tue le processus entre une ligne
`call` et sa réponse, et n'en aura pas dans ce lot. **Une campagne sans
rupture laisse ce sous-cas non mesuré, et le dit.** Il se mesure à la
première rupture réelle, ou par un mandat distinct qui déciderait d'une
provocation contrôlée.

---

## 5 · Les deux observations facultatives, et ce qu'elles font aux faits

R7 : le **fill partiel naturel** et le passage **repos → exécuté** sont
« enregistrés et publiés s'ils surviennent, jamais exigés ; ils ne sont la
condition de PASS d'aucun scénario, leur absence n'empêche aucun verdict
terminal et n'a jamais valeur d'échec, et leur survenue ne remplace la
mesure d'aucun autre scénario ».

**Repos → exécuté** (sur `repos-annule` ou `repos-accuse-perdu`) : la
relecture avant l'annulation, ou après une annulation rejetée, rend la
classe Exécuté au lieu de vivante. Alors : l'observation est publiée avec
le fait, **le fait de repos est non mesuré** — la propriété « repose,
annulé, zéro fill » n'a pas pu être mesurée, elle n'a pas été contredite —,
et la position est soldée comme celle de *C1-exécutable* : `call place`
de la clôture **déclarée** du scénario, fills à l'`oid` d'ouverture et à
l'`oid` de clôture, position relue nulle. Une position qui ne se relit pas
nulle est un arrêt.

**Fill partiel naturel** : une relecture terminale Annulé avec des fills à
cet `oid` dont la somme est strictement inférieure à la quantité envoyée.
Alors : observation publiée, le fait de repos **non mesuré**, clôture
déclarée de la quantité restante, position relue nulle.

**Ce qu'elles ne relâchent pas** : rien. Un statut non classé reste
inconnu ; un ordre potentiellement vivant interdit toute conclusion ; une
mise à plat non établie n'est jamais un verdict favorable ; l'épuisement
d'une attente bornée est un arrêt.

---

## 6 · Les trois classes d'un fait, et le verdict de campagne

| classe | sens | ce qu'elle ordonne |
|---|---|---|
| **établi** | toutes les lignes du prédicat sont relues | rien : c'est une mesure datée, à revérifier, jamais une promotion en classe A |
| **négatif** | une ligne lisible contredit le prédicat | §2ter.5 : « si C1, C2 ou C4 échoue → retour en conception, nouvelle version hashée » ; C3 inopérable → conception |
| **non mesuré** | rien n'a été mesuré : rejet à l'entrée, refus du port, observation facultative survenue, source au plafond | la porte pré-live reste fermée (« mesure publiée obligatoire ») ; aucune nouvelle version n'est ordonnée ; l'action est du côté du compte, de la taille ou du carnet |

Le verdict de campagne ne change pas : `RUN` = « chaque scénario exercé
et retrouvé dans la chaîne durable », `BLOCK` = arrêt sur inconnu, mise à
plat tentée, coupe-circuit armé, `NOT_RUN` = la campagne n'a pas eu lieu.
**`RUN` avec un fait non mesuré est un `RUN`** : la campagne a tourné ; ce
qu'elle n'a pas mesuré est écrit. Aucune valeur « PASS » n'existe dans le
rapport.

**La classe d'un fait est reconstruite depuis le disque** pour la classe
de statut qui la fonde (le corps relu de l'`answer orderStatus` ancrée,
repassé par `classify_status`) et pour la latence de *C3* ; les comptes de
fills et de relectures sont ceux du processus, dont chaque lecture est au
transcript. Un désaccord entre la mémoire et la chaîne est un `BLOCK`.

---

## 7 · L'autorisation nomme le commit

L'objet d'autorisation (`docs/machine/PROBE-AUTHORIZATION.md`) portait
huit noms. Il en porte **neuf** : `commit`, le SHA de quarante caractères
que la sonde **lit sur l'arbre** et refuse de publier si l'arbre s'en
écarte hors `data/probe/`. Les empreintes des modules bornent ce qui
décide ; le commit borne **tout ce qui a tourné** — épingles, tests,
documents. Une autorisation dont le commit n'est pas celui de l'arbre vaut
`NOT_RUN`, zéro transport, comme toute autre divergence.

---

## 8 · Ce que cet addendum ne change pas

- `docs/MACHINE-V2.md`, R7 et R8 : **aucun octet**.
- §3 (schéma), §4 (ancrage, publication), §6 (machine d'arrêt,
  récupération, rejeu), §7 (politique de retrait) du 1.2 et les addenda
  1.3 à 1.6 : inchangés. L'addendum 1.5 (identités engagées) s'applique
  aux clôtures conditionnelles comme à toute intention déclarée.
- La fenêtre `[T0 − Δ, T1 + Δ]` et l'attribution des fills (§5.6) :
  inchangées ; les `oid` des clôtures déclarées y sont attribuables.
- Les quatre fichiers gelés (`execution.py`, `hl_transport.py`,
  `safety.py`, `withdrawal_policy.py`) : intacts, octet pour octet.
- Le mode de compte et le rattachement de l'agent (addendum 1.6) :
  inchangés.

---

## 9 · Autorité

Réalignement exécuté sous le mandat de Vincent du 2026-09-18 (« réaligner
la sonde Hyperliquid sur le protocole gelé actuel »), sous l'inscription
`machine-v2-r7-freeze` du registre, qui interdit d'en ouvrir une seconde
pour la même décision. Le code qui le met en œuvre est la livraison qui
suit ; **aucune mesure de classe C ne se publie avant que les deux soient
mergées**, et le plan externe le dit à sa place. Le dossier de checkpoint
et le commit exact sont soumis à revue adversariale indépendante avant
tout appel signé. Fable est **conseiller** ; **Vincent est l'autorité**.
