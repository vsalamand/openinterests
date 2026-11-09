# Contrat de preuve L3 — ADDENDUM 1.6

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni les addenda
1.3, 1.4 et 1.5 : il **élargit d'exactement deux entrées** la table des
verbes de §3.2, et **fixe le traitement** de ces deux lectures. Les quatre
documents antérieurs restent versionnés tels quels, octet pour octet, et ne
sont pas réécrits.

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
```

**Autorité applicable = 1.2 + 1.3 + 1.4 + 1.5 + le présent addendum.** Là
où ils se contredisent, le plus récent fait foi, et seulement sur les
points qu'il nomme.

**Ce que cet addendum n'est pas.** Il ne touche aucun octet de
`docs/MACHINE-V2.md`, ne constitue pas une révision R8, ne modifie aucune
stratégie, aucun seuil, aucun budget, et **ne redéfinit pas `withdrawable`**
— dont le rôle de §6.2 et de §7.4 reste exactement celui qui est écrit.

---

## 1 · Pourquoi deux verbes de plus

Le mode d'un compte Hyperliquid décide de ce que ses lectures de solde
veulent dire. Sur un compte en mode unifié, `clearinghouseState` rend
`accountValue = 0` et `withdrawable = 0` alors que le collatéral existe
ailleurs. La porte de retrait de §6.2 continue de tourner : elle ne rend
pas de faux vert, mais son détecteur de solde diminué — la seule façon de
distinguer un retrait PARTI d'un doute — ne peut plus se déclencher, et la
condition nécessaire de §7.4, « un solde `withdrawable` supérieur au
montant », devient insatisfiable. La campagne irait jusqu'au bout sans
pouvoir rien retenir.

Le mode était jusqu'ici une **hypothèse tacite**. Cet addendum en fait un
**fait lu**, et lui donne le seul statut qui vaille dans ce contrat : une
lecture, avec son couple durable.

---

## 2 · La table des verbes de §3.2 — ONZE entrées

L'addendum 1.4 fixait neuf verbes. La table devient, exactement :

```
place  cancel  orderStatus  openOrders  clearinghouseState
userFills  userFillsByTime  metaAndAssetCtxs  withdraw
userAbstraction  userRole
```

**Onze, et pas douze.** La table reste fermée : un verbe hors de cette
liste n'est pas une lecture, c'est une surface que personne n'a autorisée.

### 2.1 Leur classement est celui des autres lectures publiques

`userAbstraction` et `userRole` sont des **lectures**, au même titre que
`clearinghouseState` ou `openOrders` :

- **aucun risque ajouté** : elles n'ouvrent aucune exposition, ne déplacent
  aucun fonds, ne touchent à aucun ordre. Elles rejoignent donc l'ensemble
  de §6.2 qui **passe malgré la rupture** du témoin — les bloquer
  transformerait une panne de témoin en refus de savoir dans quel mode on
  se trouve ;
- **aucune valeur probante sans couple durable `call`/`answer`** : c'est la
  contrepartie, et elle est stricte. Une réponse lue sans que l'aller et le
  retour soient écrits n'établit rien. Elle ne « vaut » pas moins : elle ne
  vaut **rien**, exactement comme les huit autres lectures.

### 2.2 Elles n'appartiennent pas à `SIGNED`

Ni l'une ni l'autre n'est un verbe signé. Elles ne figurent donc pas dans
l'ensemble de §6.1 dont un `no_answer` constitue une rupture, et leur
absence de réponse se traite comme celle de toute lecture.

---

## 3 · Prélecture avant genesis — un CONTRÔLE, jamais une mesure

Une campagne peut refuser de s'ouvrir. Il est donc légitime de lire le mode
**avant** que le transcript existe — avant la ligne `genesis` — pour ne pas
créer un répertoire de tentative sur un compte dont on sait déjà qu'il ne
convient pas.

Cette prélecture est **non témoignée par construction** : il n'y a pas
encore d'enregistreur. Par conséquent :

- elle n'est **jamais publiée** comme une mesure ;
- elle n'apparaît dans **aucun** rapport, dans **aucun** transcript, et
  n'est citée par **aucun** `seq` ;
- son seul effet admis est un **refus** : `NOT_RUN`, sans répertoire de
  tentative, sans fichier écrit, sans appel d'ouverture ;
- **elle ne peut jamais faire conclure quoi que ce soit de positif.** Un
  contrôle qui passe n'établit rien du tout ; il laisse seulement la
  campagne s'ouvrir.

Confondre ce contrôle avec une mesure reviendrait à faire d'une valeur
d'exchange un fait local déclaré depuis la mémoire — précisément ce que le
transcript existe pour empêcher.

---

## 4 · La relecture témoignée post-genesis est la PREMIÈRE preuve

Après la ligne `genesis` et **avant tout scénario**, les deux valeurs sont
relues **par le témoin**, ce qui produit pour chacune un couple
`call`/`answer` durable, capturé et chaîné comme toute autre lecture.

**C'est cette relecture, et elle seule, qui a valeur de preuve.** La
prélecture de §3 n'en est que le garde-fou.

La comparaison entre la prélecture et la relecture est **exigée** : un mode
qui change entre les deux est un compte qui n'est plus celui qu'on a
contrôlé. Une divergence vaut BLOCK (§6).

---

## 5 · `disabled` — la seule valeur admise, et sa base

La valeur admise de `userAbstraction` pour le compte maître est la chaîne
exacte :

```
disabled
```

**Basis de cette constante — une observation datée, pas une supposition.**
Le compte de test `0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7` a été
basculé manuellement du mode unifié vers le mode standard, avec zéro
position et zéro ordre avant l'action. Lu le **2026-09-11T07:36:24Z** sur
`https://api.hyperliquid-testnet.xyz/info`, corps
`{"type":"userAbstraction","user":"0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"}`,
la réponse est la chaîne JSON `"disabled"`. Le même appel rendait
`"unifiedAccount"` la veille sur le même compte.

Aucune autre valeur n'est admise. Une valeur inconnue **refuse** ; elle ne
se rapproche pas de la plus plausible.

**Le rattachement de l'agent** se lit par `userRole` sur l'adresse dérivée
de la clé : `role` doit valoir `agent`, et `data.user` doit être égal au
compte maître **après normalisation** — minuscules, préfixe `0x` retiré,
la règle d'adresse déjà en vigueur dans le dépôt. Deux écritures de la même
adresse sont la même adresse ; comparer des chaînes brutes déclarerait un
agent non rattaché sur une différence de casse.

**Ce que `userRole` n'établit pas.** Il établit un **rattachement**, jamais
les **permissions effectives de retrait** de la clé. Le verdict
`TESTNET_AUTHORIZATION_NOT_RUN` du contrôle local reste exact et ne change
pas : aucune lecture publique ne le remplace.

---

## 6 · Toute divergence après genesis vaut BLOCK

Une fois la tentative ouverte, sur les trois relectures témoignées —
post-genesis, immédiatement avant la première lecture de solde de la porte
de retrait, et à la clôture de cette porte :

| fait | issue |
|---|---|
| les trois réponses valent `disabled` | la campagne peut conclure |
| une réponse vaut autre chose | **BLOCK** |
| une réponse manque, ou son couple n'est pas écrit | **BLOCK** |
| la relecture post-genesis diverge de la prélecture | **BLOCK** |
| le rattachement de l'agent ne se relit pas | **BLOCK** |

**Jamais `PASS` sur aucun de ces chemins.** Avant l'ouverture, le même
défaut vaut `NOT_RUN` — deux issues distinctes parce que deux situations
distinctes : dans l'une rien n'a été écrit, dans l'autre une tentative
existe et doit se refermer proprement.

---

## 7 · Le comparateur relit les lignes, et n'emploie pas `conclusive`

Ce qui publie ou compare ces valeurs **ne les tient d'aucune variable**. Il
**relit le transcript** et apparie `call` et `answer` **par `call_seq` et
par incarnation** — la règle d'appariement déjà en vigueur —, puis vérifie
le corps contre son `body_sha256` (§3.4) avant d'en extraire quoi que ce
soit. Le rapport publie les `seq` des lignes dont il tire ses valeurs.

**`transcript.conclusive` n'est PAS employée ici, et c'est normatif.** Elle
répond à une seule question — « cet accusé autorise-t-il à ROUVRIR une
exposition ? » — et exige l'enveloppe SDK `status: "ok"` que les lectures
normalisées ne portent pas. L'appliquer à une lecture de mode déclarerait
toute lecture non concluante, et aucune campagne ne pourrait jamais
établir son mode. Le prédicat applicable est celui des lectures : capture
déclarée, corps conforme à son empreinte, puis fait exploitable.

---

## 8 · Ce que cet addendum ne change pas

- `docs/MACHINE-V2.md` et la révision R7 : **aucun octet**.
- La définition, le rôle et les seuils de `withdrawable` : **inchangés**,
  §6.2 et §7.4 s'appliquent tels qu'ils sont écrits.
- Le mode unifié n'est **pas** supporté : il est **refusé**, ce qui est un
  autre fait.
- Les dix identités, la table d'intentions, le `plan_sha256` : hors sujet
  et intacts.
- `identity_check.py` et son `TESTNET_AUTHORIZATION_NOT_RUN` : intacts.
- La fenêtre de 24 heures de §6.4 porte **exclusivement sur les fills** ;
  ni un changement de mode, ni un transfert ne la redémarrent.
