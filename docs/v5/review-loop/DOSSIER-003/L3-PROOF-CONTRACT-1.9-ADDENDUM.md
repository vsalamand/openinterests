# Contrat de preuve L3 — ADDENDUM 1.9

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni les addenda
1.3 à 1.8 : il **aligne un point nommé**, la fenêtre des fills de §5.6, sur
la révision R9 de la spécification gelée (« Un fill ancien ne bloque pas le
coin », décidée par Vincent le 2026-09-21, inscription
`machine-v2-r9-freeze`), et il **déclare la nouvelle épingle** des deux
fichiers gelés que cette révision a fait bouger. Les documents antérieurs
restent versionnés tels quels, octet pour octet.

```
contrat 1.2 consolidé
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
  sha256  56615c4feabf2850b0944e88e343372de5d61edf4cec8c6604f9df8bbca61cef
  853 lignes, 47 231 octets — inchangé

addendum 1.8
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.8-ADDENDUM.md
  sha256  56b3647fa96ecac4c7afd6bc9d9e54f1c79537a62182e5e99352b08da6f9d707
  210 lignes, 13 657 octets — inchangé
```

**Autorité applicable = 1.2 + 1.3 + 1.4 + 1.5 + 1.6 + 1.7 + 1.8 + le
présent addendum.** Là où ils se contredisent, le plus récent fait foi, et
seulement sur les points qu'il nomme. **Au-dessus de tous, la
spécification gelée** : `docs/MACHINE-V2.md`, révision R9 (sha256
`a67f61a2…89cc6`), §2ter.3 point 3. Cet addendum transpose ; il ne
redéfinit pas.

---

## 0 · Pourquoi

La première campagne testnet (run `testnet-l3-20260921`, 2026-09-21) s'est
arrêtée sur BLOCK à sa première réconciliation : cinq fills ETH du
2026-09-12, d'`oid` inconnu du journal, ont rendu ETH indéterminé. Le noyau
appliquait §2ter.3.3 de la révision R8, sans fenêtre ; le lecteur final
appliquait §5.6, avec la sienne. La revue adverse du même jour sur `c4aaa99`
a nommé la contradiction ; R9 l'a levée dans la spécification. Le code
suit en deux livraisons, « Le noyau date les fills » puis « Le lecteur
final et le canary suivent la même fenêtre » ; cet addendum vient ensuite.

## 1 · La fenêtre de §5.6 est celle du noyau

Elle se substitue au paragraphe **Fenêtre** de §5.6 :

- **`T0` est l'instant de la première ligne du journal L1 du run** — en
  pratique le désarmement de l'opérateur. Il précède la genèse de la
  première tentative : la fenêtre qui en résulte contient celle du 1.2, et
  ne peut donc qu'être plus stricte. C'est le seul instant que le noyau
  voie, et le lecteur final le lit sur le même journal.
- **`T1`** est l'instant de la lecture (noyau) ou de la dernière ligne
  lisible (lecteur final) ; **`Δ = 24 h`** tant qu'aucune borne n'est
  mesurée, constante `FILL_WINDOW_DELTA_MS` de `execution.py`.
- **Bornes incluses** : un fill daté exactement `T0 − Δ` est dans la
  fenêtre.
- **Une seule définition** : `fill_window_start` et `historical_fill` de
  `execution.py`, importées par `flat_proven.py` et par le canary ;
  aucune autre copie de `Δ` n'existe.

La table de §5.6 devient :

| Situation du fill | Traitement |
|---|---|
| `oid` attribué, quelle que soit sa date | pris, dans sa tentative |
| `oid` non attribué, daté dans la fenêtre | orphelin ; interdit PASS à la campagne entière ; au noyau, coin INDÉTERMINÉ |
| `oid` non attribué, daté avant `T0 − Δ` | historique : compté et publié (`historical_fills` du rapport de campagne et du verdict `FLAT_PROVEN`), jamais attribué, jamais bloquant à lui seul |
| `oid` non attribué, date absente, mal typée ou négative | **jamais historique** : orphelin au lecteur final, coin INDÉTERMINÉ au noyau ; au transport, la ligne est illisible et la lecture entière inutilisable |

**Correction d'un vert par défaut.** Le lecteur final tenait pour
historique un fill sans date lisible (`flat_proven._orphans` jusqu'à la
livraison « Le lecteur final et le canary suivent la même fenêtre ») :
c'est désormais un orphelin.

## 2 · Ce qui reste strict, sans fenêtre

Un ordre ouvert d'`oid` inconnu rend le coin INDÉTERMINÉ quelle que soit
sa date. Une position que rien n'explique reste une dérive, même si les
seuls fills du coin sont historiques. Une ligne sans `oid` ou sans coin
rend la lecture inutilisable. Le plafond d'historique rend « non prouvé ».
Une tentative rompue du même run partage le journal du run : ses identités
engagées restent attribuables, et son fill inconnu, s'il est dans la
fenêtre, bloque.

## 3 · La précondition de run

Elle se substitue au paragraphe **Précondition de run** de §5.6. Au
`genesis`, une position nulle et `openOrders` vide restent obligatoires. Le
compte d'acceptation n'a plus à être vierge de tout historique : il doit
l'être **pendant les `Δ` qui précèdent la première ligne du journal du
run**. Un fill antérieur est historique ; un fill de cette plage est un
orphelin et bloque, comme le 1.2 le disait.

## 4 · La nouvelle épingle des fichiers gelés

Elle remplace « Les quatre fichiers gelés : intacts, octet pour octet » du
1.7 §8 et du 1.8 §4, sous la seule inscription `machine-v2-r9-freeze` :

| fichier | sha256 |
|---|---|
| `execution.py` | `d5b04c0b229faf31cc805a90fb84f8c14e26d021256d9f6f4b33d22f2554b3ed` |
| `hl_transport.py` | `d83ab63f86d16af97f9e26d65266a0deb6f853c4af29bcef0b975a316e7981d7` |
| `safety.py` | `5cc5268f011aee59a00c3c3ca056984440d7ff8da3244d757d9e5ff0a4d60b73` — inchangé |
| `withdrawal_policy.py` | `eb56e07f60954032878d984cd7e886f836468fdf2ff73adf7f19ad794ce11cfe` — inchangé |

Le test `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
porte ces empreintes.

## 5 · Ce que cet addendum ne change pas

- La clé d'attribution `(run, tentative, oid)` et les trois manières
  d'établir un `oid` (§5.6, 1.2) ; l'extension aux sorties mintées (1.8 §2).
- La table fermée des faits, les cinq scénarios, les intentions et
  l'empreinte du plan (1.7).
- §6 (reprise, verdict, rejeu) et §7 (retrait) : inchangés.
- La tentative `tentative-1` du run `testnet-l3-20260921` : conservée
  telle qu'écrite (branche `premiere-campagne-testnet-publiee`, commit
  `4522cd5`), verdict BLOCK ; rien n'y est réinterprété. La campagne qui
  a suivi sous cette règle — run `testnet-l3-r9-20260921`, commit
  `a944c1f`, verdict RUN, neuf faits établis, cinq fills publiés
  historiques — est conservée sur la branche `campagne-testnet-r9-publiee`
  (commit `daba8ab`).

## 6 · Autorité

Alignement exécuté sous le mandat de Vincent du 2026-09-21 qui a ratifié
R9, sous l'inscription `machine-v2-r9-freeze`. **Aucune campagne ne se
relance sans nouveau mandat de Vincent** ; `a944c1f` est le SHA validé
testnet, pas le release candidate pré-capital. Fable
est **conseiller** ; **Vincent est l'autorité**.
