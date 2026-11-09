# Contrat de preuve L3 — ADDENDUM 1.5

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni l'addendum
1.3, ni l'addendum 1.4 : il **définit un terme** que le §6.4 emploie sans
le définir, et **borne l'ensemble** auquel une de ses conditions
s'applique. Les trois documents antérieurs restent versionnés tels quels,
octet pour octet, et ne sont pas réécrits.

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
```

**Autorité applicable = 1.2 + 1.3 + 1.4 + le présent addendum.** Là où ils
se contredisent, le plus récent fait foi, et seulement sur les points qu'il
nomme.

---

## Pourquoi cet addendum existe

Le §6.4 exige, dans le transcript de récupération, « pour chaque `cloid` du
plan de la tentative rompue, une `answer orderStatus` de statut terminal
portant un `oid` ». Le syntagme **« le plan de la tentative rompue » n'est
défini nulle part**, et la même phrase emploie juste avant une expression
distincte — « chaque `cloid` de l'inventaire reconstruit » — pour l'autre
condition.

La conséquence a été constatée en construisant, sur une reprise réelle : le
plan de la sonde porte dix identités ; une tentative rompue tôt n'en a
engagé qu'une. Les neuf autres, jamais envoyées, rendent `unknownOid` avec
`oid` nul. Or le §6.4 classe un `unknownOid` persistant sur un `cloid` du
plan en `ARMED`, puis `BLOCK_TERMINAL` au terme du budget.

Lu comme désignant les dix, le §6.4 rend **toute tentative interrompue
avant la fin de son plan** définitivement non probante. Une rupture survient
par construction avant la fin du plan. `FLAT_PROVEN` deviendrait donc
inatteignable en pratique, et le §6.5 — « `FLAT_PROVEN` ouvre une nouvelle
tentative » — n'aurait aucun chemin d'accès : le rejeu qu'il institue
serait mort-né.

Cet addendum **change la forme du contrat** — il ajoute une définition et
une borne — **mais il explicite le seul sens compatible avec le §6.5.**
Aucun résultat §6.4 n'existe à ce jour : aucune mesure n'est invalidée.

---

## 1 · Définition — l'identité engagée de la tentative rompue

Est une **identité engagée de la tentative rompue** un `cloid` qui
satisfait **simultanément** les deux conditions suivantes :

1. il figure dans les intentions d'une ligne `plan` **lisible**,
   appartenant à la **chaîne valide** du transcript brisé et **antérieure à
   la rupture** ;
2. une ligne `call` **lisible**, appartenant à cette **même chaîne** et
   **antérieure à la rupture**, porte le verbe `place` et ce `cloid` dans
   ses arguments.

Les deux conditions sont cumulatives. Aucune ne se déduit de l'autre.

---

## 2 · Ce que le §6.4 exige, et de qui

- Le §6.4 exige une `answer orderStatus` de statut terminal portant un
  `oid` **pour chaque identité engagée, et uniquement pour celles-ci**.
- Un `unknownOid` **persistant sur une identité engagée** laisse `ARMED`,
  puis produit `BLOCK_TERMINAL` au terme du budget de sondages.
- Un `unknownOid` **sur une identité du plan jamais engagée** est
  **attendu, enregistré et non bloquant**.
- Une identité du plan **sans ligne `call place` durable** est classée
  **« jamais engagée »**.
- Une ligne `call place` **sans ligne `plan` antérieure correspondante**
  rend le transcript **incohérent** et laisse `ARMED`.

**Le §5.6 se lit avec cette définition**, et sur ce seul point : sa phrase
« une intention dont aucun `oid` n'est établi laisse la tentative en
`ARMED` » vise les identités engagées. Une identité jamais engagée n'a
reçu aucune ligne `call place` durable, donc n'a pu produire aucun fill,
donc ne laisse aucun fill inattribuable possible — la raison même que le
§5.6 donne à sa règle. La règle d'attribution, la clé `(run, tentative,
oid)`, la fenêtre `[T0 − Δ, T1 + Δ]` et la précondition de run sont
**inchangées**.

---

## 3 · Ce qui n'est pas touché

**L'inventaire L2 reste inchangé et demeure l'autorité pour la
neutralisation.** Une ligne `neutralise` reste exigée pour **chaque
identité de cet inventaire**, calculée par la fonction L2 gelée du
§2ter.2.6 *(b)*. Le présent addendum ne borne pas cet ensemble et ne
modifie pas `safety.py`.

**Une divergence est reconnue et explicite.** Le lecteur du §6.4 peut
conclure qu'une intention **n'est jamais partie** grâce au transcript, alors
que L2 la conserve dans son inventaire après une phase `TARGET`. Les deux
lectures ne se contredisent pas : elles ne lisent pas la même source. **Le
lecteur dispose de la ligne `call` que L2 ne lit pas.** L2 n'est pas
modifié, et sa conservation plus large reste la bonne réponse pour la
neutralisation, qui doit être prudente.

---

## 4 · La couverture globale du §6.4 est conservée

La définition des identités engagées **ne suffit pas à elle seule**. Une
réduction de position peut atteindre l'exchange **sans ligne `call`
durable** lorsque le témoin est brisé — c'est précisément le cas que le
§6.2 décrit. Le §6.4 conserve donc **obligatoirement** :

- **position nulle** sur chaque coin du plan ;
- **`openOrders` sans aucune identité du plan** ;
- **l'attribution du §5.6 appliquée** aux `openOrders` et aux `userFills`
  du transcript de récupération ;
- **tout ordre ou fill orphelin dans la fenêtre du run laisse `ARMED`** ;
- **toute réduction exécutée doit être suivie d'une relecture établissant
  une position nulle**.

Ces cinq exigences portent sur des faits d'exchange relus, et non sur des
identités déclarées : elles couvrent ce qu'une identité jamais engagée
selon le transcript aurait pu faire malgré tout si le témoin était brisé au
moment où elle est partie.

---

## 5 · Autorité

Adjudication de Fable sur le §6.4, **ratifiée par Vincent le 2026-09-09**,
entre la livraison C1 et l'ouverture de C1b. Fable est **conseiller** ;
**Vincent est l'autorité de cette décision.**

C1 est mergée par la PR #443, commit de merge
`8356b2b48f71f9e8b7889fabdf3d398ee35bc068`. **Elle n'est pas modifiée
rétroactivement** : elle ne produit aucun verdict §6.4 — elle rend `ARMED`
en toutes circonstances, et c'est le lecteur de C1b qui appliquera le
présent addendum.

Aucune autre règle, dette, optimisation ou interprétation n'est ajoutée.
Aucun code de production n'est touché par cet addendum.
