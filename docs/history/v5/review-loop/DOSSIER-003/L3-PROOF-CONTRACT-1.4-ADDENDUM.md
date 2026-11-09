# Contrat de preuve L3 — ADDENDUM 1.4

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé ni l'addendum
1.3 : il **ajoute un verbe** à la table fermée du §3.2 et **enregistre ce
que ce verbe doit porter**. Les deux documents antérieurs restent
versionnés tels quels, octet pour octet, et ne sont pas réécrits.

```
contrat 1.2 consolidé
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
  sha256  56615c4feabf2850b0944e88e343372de5d61edf4cec8c6604f9df8bbca61cef
  853 lignes, 47 231 octets — inchangé

addendum 1.3
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.3-ADDENDUM.md
  sha256  1eb77bc61850b603a4c2c015f51e00f03bb96959a3125a106cb6bc855ce1cbd1
  154 lignes, 6 401 octets — inchangé
```

**Autorité applicable = 1.2 + 1.3 + le présent addendum.** Là où ils se
contredisent, le plus récent fait foi, et seulement sur les points qu'il
nomme.

---

## Pourquoi cet addendum existe

La spécification gelée exige un **prix de marque lu** pour dimensionner
une intention de classe A, et nomme déjà `meta` comme source de
`szDecimals`. La table des verbes du §3.2 — écrite avant que quiconque ait
essayé d'exécuter un scénario — n'en porte aucun.

La conséquence est mécanique, et elle a été constatée en construisant :
**aucun des huit verbes ne rend un prix.** La lecture validée du noyau
normalise les exécutions vers `{oid, coin, qty}` et jette `px` ;
`clearinghouseState` ne porte un prix d'entrée que s'il existe déjà une
position, et la borne du §5.1 exige précisément qu'il n'y en ait pas.
Un pilote qui doit poser un ordre au carnet ne peut donc pas témoigner le
prix dont il se sert : ou bien il le lit par un verbe hors table — et la
ligne est refusée à l'écriture —, ou bien il l'invente.

Un contrat qui rend sa propre exigence inexécutable n'est pas une
contrainte, c'est une impasse. Elle se lève en **ajoutant** le verbe, pas
en relâchant la table.

**Ce que cet addendum n'est pas.** Ce n'est pas une révision de la
spécification gelée : `MACHINE-V2.md` ne fixe aucune table de verbes de
transcript. **Aucune mesure n'existe** — aucune tentative n'a été
enregistrée, aucun transcript n'a été écrit hors tests — donc rien n'est
invalidé par l'ajout (invariant 10/19). Le précédent est l'addendum 1.3,
§2 : « ce qui est AJOUTÉ, et devient normatif ».

---

## 1 · Ce qui est AJOUTÉ au §3.2

### 1.1 La table des verbes passe de huit à neuf

**Le 1.2 dit**, §3.2, ligne `call` :

> verbe fermé parmi `place`, `cancel`, `orderStatus`, `openOrders`,
> `clearinghouseState`, `userFills`, `userFillsByTime`, `withdraw`

**Il faut lire :**

> verbe fermé parmi `place`, `cancel`, `orderStatus`, `openOrders`,
> `clearinghouseState`, `userFills`, `userFillsByTime`,
> **`metaAndAssetCtxs`**, `withdraw`

La table reste **fermée** : neuf verbes, et un dixième exigerait un
addendum de plus. Ce qui change est son contenu, pas sa nature.

### 1.2 Ce que ce verbe rend, et pourquoi c'est celui-là

`metaAndAssetCtxs` est une lecture `info`, **publique et non signée**.
Une seule réponse porte, pour chaque instrument de l'univers,
`szDecimals` (dans `universe[i]`) **et** `markPx` (dans `assetCtxs[i]`, au
même index).

**Un seul appel, donc une seule ligne `call` et une seule ligne `answer`.**
C'est ce qui compte : le prix de marque et le pas de taille sont lus **au
même instant**, et c'est cette ligne qui les date. Deux verbes pour ce fait
donneraient deux instants, et un dimensionnement fondé sur un pas lu à un
moment et un prix lu à un autre ne se revérifie pas.

Le dépôt exerce déjà cette lecture : `data/adapters/hyperliquid.py` lit
`markPx` par ce verbe, et `intraday/hlpos.py` aussi. Rien n'est inventé ;
une lecture que le projet fait déjà devient témoignée.

### 1.3 Les substituts, nommés et refusés

| Chemin | Pourquoi il ne rentre pas |
|---|---|
| `allMids` | rend des **mids**. Un mid n'est pas un prix de marque, et le renommer n'en ferait pas un |
| `midPx`, `oraclePx` de `assetCtxs` | même réponse, autres champs : seul le champ nommé **`markPx`** est le prix de marque, et il ne se dérive jamais d'un autre |
| `userFillsByTime` comme source de prix | un fill est un prix **passé**, et un compte neuf n'en a aucun. Le verbe reste dans la table pour ce qu'il est — la lecture des exécutions de C2 — jamais pour un prix |
| `meta` seul | donne `szDecimals` sans prix : deux verbes pour un fait, deux instants |

---

## 2 · Ce que la ligne `call place` doit porter

Le §3.2 décrit les champs propres d'une ligne `call` comme « verbe fermé
…, arguments ; nonce signé le cas échéant ». Les arguments d'un `place`
portent désormais, **et c'est normatif** :

| Champ | Ce que c'est |
|---|---|
| `limit_px` | le **prix de l'ordre**, celui qui part |
| `tif` | le comportement demandé à l'exchange |
| `reference_mark_px` | la valeur de **valorisation et de dimensionnement**, recopiée de la ligne qui la fonde |
| `reference_seq` | le `seq` de la ligne `answer metaAndAssetCtxs` qui la porte |
| `rule` | l'identifiant de la règle de dérivation déclarée par le plan |

**Trois valeurs, trois noms, jamais confondus.** Un `reference_mark_px`
ne s'envoie jamais ; un `limit_px` ne valorise jamais rien. Les deux
figurent côte à côte dans la même ligne, et c'est cet écart, lisible, qui
dit ce que la sonde a fait du prix qu'elle a lu.

**`reference_seq` désigne une ligne de la MÊME incarnation, de `seq`
inférieur.** Un lecteur doit pouvoir recalculer `limit_px` à partir de
cette ligne, de la règle et de l'arrondi documenté. **S'il ne le peut pas,
la ligne `call` est refusée comme non fondée** — au même titre qu'une
ligne `answer` sans sa question (§6.2).

Ces champs ne sont pas des prédicats : ce sont des **arguments d'appel**,
et le §3.4 continue de leur interdire tout nom de prédicat et toute valeur
booléenne hors le `reduce_only` d'une intention.

---

## 3 · Ce que cet addendum ne change pas

- **§3.1, §3.3, §3.4** : champs communs, ce qui ne se déclare jamais,
  champs interdits en entrée — inchangés. Le schéma reste fermé, et une
  clé inconnue reste refusée sans qu'on ait à nommer chaque mot.
- **§4.4** : seul l'enregistreur posé sur les verbes du transport écrit des
  lignes `exchange`. `metaAndAssetCtxs` est une lecture `info` : elle passe
  par le crochet du port, comme les autres lectures, et par lui seul.
- **§6.1** : une réponse absente, illisible, sans l'instrument, à `markPx`
  non numérique ou sans `szDecimals` est un **résultat négatif ou
  indéterminé**, jamais une rupture. Le scénario ne place rien, il vaut non
  mesuré, et la borne décide de la suite.
- **§6.2, §5, §7** : règle de retrait, prédicats dérivés, politique de
  retrait — inchangés.
- **Aucune quantité et aucun prix ne sont fixés ici.** La quantité se
  dérive de (`markPx`, `szDecimals`) par la règle de classe A ; le prix
  limite se dérive du prix de marque par une règle **du plan**. Une
  constante écrite dans un contrat serait un fait de marché inventé hors
  ligne.

---

## 4 · Ce qui devient vérifiable, et par quel effet

1. `VERBS` de `transcript.py` **égale exactement** la table de §1.1 —
   neuf verbes, ni plus ni moins — et un test de liste exacte le tient.
   `allMids` et `meta` le font rougir.
2. Retirer la réponse `metaAndAssetCtxs` d'une doublure : **aucun `place`
   n'atteint le signataire**, le scénario vaut non mesuré, et le refus est
   nommé.
3. Changer `markPx` change le prix et la quantité du `call place` ;
   changer `midPx` ou `allMids` **ne change rien**.
4. Chaque `call place` porte un `reference_seq` antérieur, de la même
   incarnation, dont la ligne est bien un `answer metaAndAssetCtxs`.

---

## 5 · Documents liés

```
contrat de conception du pilote (non normatif)
  docs/machine/L3-PILOT-CONTRACT.md

addendum 1 au contrat de conception (ratifié, non normatif)
  docs/machine/L3-PILOT-CONTRACT-ADDENDUM-1.md
  sha256  57878038a22c331d68ec02edb0f482242a9aabb63a0ba653283279f2a0b843bf
  484 lignes, 27 495 octets
```

Le contrat de conception **dérive** du présent addendum ; il ne le
remplace pas et ne peut pas l'assouplir. Là où les deux se contredisent,
c'est celui-ci qui fait foi.
