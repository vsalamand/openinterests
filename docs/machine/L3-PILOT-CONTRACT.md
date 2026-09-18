# Pilote de sonde (unité B) — contrat minimal, revue de conception adverse

> **Document de conception, non normatif.** Il ne modifie ni la spec gelée
> (`MACHINE-V2.md`, `ROADMAP-V5.2.md`), ni le contrat de preuve L3 1.2 +
> addendum 1.3, ni aucun résultat. Il fixe ce que le pilote doit tenir
> AVANT toute reprise du code. Aucune clé, aucun réseau, aucun VPS.

> **Réaligné sur la révision R7 le 2026-09-18.** Ce contrat a été écrit
> sous le protocole antérieur à R7 : les constats F4 et F10, la formule
> d'identité du §2 (« C3 emprunte C1d », « C1a/C1c portent ouverture ET
> clôture »), l'invariant I10, la machine d'états du §4 et les critères
> 10, 12 et 13 du §6 nomment des scénarios par les étiquettes `C1a`–`C1d`
> et `C4a`–`C4c`, que R7 a **retirées sans les redéfinir**. Ces passages
> sont conservés comme trace de la revue du 2026-09-07 ; **ils ne valent
> plus énumération de l'ensemble à mesurer**, qui est celui de
> `docs/MACHINE-V2.md` §2ter.5 seul, transposé en lignes durables et
> mis en correspondance avec les anciens noms par l'addendum 1.7 du
> contrat de preuve (`docs/v5/review-loop/DOSSIER-003/`
> `L3-PROOF-CONTRACT-1.7-ADDENDUM.md`, §2 et §4). Les décisions D1 à D4,
> les invariants I1 à I9, I11, I12 et les interfaces du §5 restent ceux
> que le code tient. Deux précisions que l'addendum 1.7 apporte et que
> ce contrat ne contredit pas : un fait de scénario a **trois** classes
> (établi, négatif, non mesuré — le « non mesuré » de I10 devient une
> classe publiée par fait) ; et le sous-cas « redémarrage avec position »
> de D3 reste hors de la campagne, mesurable par la seule voie d'incident.

**2026-09-07.** Base lue : `main` `37aea19` (L3-1, L3-2, plan externe
mergés) ; pilote examiné au commit `728e39f` de la branche
`l3-offline-tools` (PR #433, gate QA **BLOCK**, 12/13 morceaux PASS,
run `34129672797`). Le contrôle d'identité est extrait dans une PR
indépendante (unité A) ; le présent document ne porte que sur l'unité B.

---

## Les quatre questions, d'abord

**Qu'est-ce que ce document cherche à savoir ?** Si l'unité B peut être
reconstruite de façon fail-closed, sans placeholder, sans seconde source
de vérité, en tenant la règle §6.2 dans ses trois parties — et sans
toucher un octet de la spec gelée.

**Qu'est-ce qu'il apporte ?** Les invariants, la machine d'états, les
interfaces autorisées, les critères d'acceptation en effets observables,
les conditions d'arrêt, et un verdict avec les arbitrages qu'il requiert.

**Qu'est-ce qui bloque encore ?** Quatre décisions de Vincent (D1–D4,
§8) : elles ne modifient pas la spec, mais elles tranchent des points que
la spec laisse ouverts et que le code gelé rend contraignants.

**Quelle est la prochaine action concrète ?** Vincent tranche D1–D4 ; puis
un plan d'implémentation (≤ 12 fichiers) dérivé de §3–§6, tests rouges
d'abord. Rien d'autre ne démarre.

---

## 1 · Ce que la lecture établit, au-delà des trois défauts admis

Les trois défauts du gate sont confirmés sur `probe_run.py@728e39f` :
`lire()` appelle le témoin AVANT le transport sans le protéger (défaut 1) ;
`state` vaut `RUNNING` avant la boucle et un plan vide sort en `RUN`
(défaut 2) ; `plan_of()` et `sonde.plan()` sont deux calculs du même fait
(défaut 3). La lecture en établit huit autres, et ce sont eux qui
dimensionnent le contrat.

| # | Constat | Preuve | Sévérité |
|---|---|---|---|
| F1 | **Le pilote ne consulte jamais l'état du témoin.** `Recorder._write` pose `self.broken = True` en silence sur `OSError` ; `probe_run` ne lit ni `broken` ni `may_call`. Une campagne dont le genesis n'a pas pu s'écrire se termine `RUN`. §6.2 exige l'inverse : « après la première écriture impossible, la sonde cesse d'émettre tout nouvel appel de scénario et la campagne passe en `ARMED` ». Le pilote est faux dans les deux sens : le témoin peut bloquer ce qui doit passer (défaut 1) et ne peut pas arrêter ce qui doit s'arrêter | `transcript.py` `Recorder._write` ; `probe_run.py` boucle principale | BLOCKER |
| F2 | **`_flatten` est une seconde mise à plat.** Elle annule les `openOrders` lus, lit `position` dans un dictionnaire brut, et déclare `proven` sur `position == 0`. §6.2 : la mise à plat est celle de `safety.py`, gelé, depuis SON journal ; §6.4 énumère les faits qui établissent `FLAT_PROVEN` (ligne `block`, `neutralise` par `cloid` inventorié, relectures postérieures) et cette version n'en produit aucun. `Safety._reconcile` avertit exactement contre la lecture brute (« une couche qui relit par un autre chemin conclurait un jour sur une réponse que le noyau aurait refusée ») | `probe_run.py` `_flatten` ; `safety.py:219-300` | BLOCKER |
| F3 | **Le mécanisme de scénario est un placeholder injectable.** `scenario=` reçoit le transport BRUT et l'enregistreur : il peut appeler `place` non reduce-only avec un témoin brisé, et la « vérité » des scénarios est ce que l'appelable injecté rend. Personne n'exécute les scénarios | `probe_run.py` `run()` | BLOCKER |
| F4 | **La pile gelée ne peut pas exprimer quatre scénarios de classe C.** `HyperliquidTransport.place` n'envoie que `market_open` (slippage 1 %) ou un stop déclencheur ; C1a, C1b, C1c, C4a exigent un ordre **`resting`**. `Executor.open_position` dérive lui-même le `cloid` (`client_id(candidate, coin, boundary, "open")`) alors que `Probe.plan()` dérive `client_id(candidate, f"probe:{network}:{role}", index, name)` : **les identités du plan sont inatteignables par L1**, et un ordre envoyé hors de L1 est invisible au journal, donc à l'inventaire L2 et aux faits §6.4. Enfin `userFillsByTime` (C2, verbe de §3.2) n'est servi par aucun composant, et `snapshot()` fond trois lectures `info` en un seul appel de port | `hl_transport.py:353-388, 426-458` ; `execution.py:751, 1228-1272` ; `probe.py:160-179` ; `safety.py:242` | BLOCKER — tranche D1/D2 |
| F5 | **Les bornes par scénario n'existent pas.** Le pilote lit une borne d'ouverture et une de clôture pour toute la campagne ; §5.1 exige position nulle et `openOrders` sans `cloid` du plan AVANT et APRÈS chaque scénario. Sans elles, aucun prédicat de §5 n'est dérivable : la campagne est « une dépense sans résultat » (plan externe, prérequis) | contrat §5.1, §5.8 | BLOCKER |
| F6 | **Un résultat C négatif est traité comme une rupture.** Toute exception arme la campagne ; §6.1 : un corps vide, une enveloppe inconnue, `unknownOid`, une erreur SDK « n'est jamais une rupture », le scénario vaut non mesuré et la campagne continue si la borne est nulle. Seul un `no_answer` sur verbe SIGNÉ est une rupture | contrat §6.1 | IMPORTANT |
| F7 | **`dry_run` rend `RUN`.** Un mode sec ne touche rien et porte le verdict d'une campagne complète : défaut 2 généralisé | `probe_run.py` `run()` | IMPORTANT |
| F8 | **`probe=` injecte la preuve d'identité du code.** Une sonde injectée porte un `commit` quelconque de forme SHA ≠ zéro ; le pilote le publie. Un paramètre qui fournit ce que le rapport publie comme preuve n'est pas un seam de test, c'est une porte | `probe_run.py` `run(probe=…)` | IMPORTANT |
| F9 | **Le rapport mêle mémoire et disque.** `results` (corps rendus par le seam) et `published` (relu du répertoire) coexistent ; §4.4 : le lecteur n'a d'autre entrée que le chemin. Deux sources pour « ce qui s'est passé » | `probe_run.py` retour de `run()` | IMPORTANT |
| F10 | **Le sous-cas « redémarrage avec position » de `flat` (§5.7) n'est pas écrivable avec le schéma L3-2.** §6.3 exige un genesis de récupération portant `recovers`, `broken_transcript_sha`, `journal_sha_at_open`… ; `OWN["genesis"]` de `transcript.py` ne les admet pas et `_validate` les refuserait. Ce n'est pas un défaut du pilote, c'est une limite de L3-2 que le pilote ne peut pas contourner | `transcript.py` `OWN`, contrat §6.3 | IMPORTANT — tranche D3 |
| F11 | **`ATTEMPT_ID = "1"` est figé** et le pilote n'a aucune entrée `reopen`. §6.5 incrémente la tentative dans un même run ; `Recorder` refuse un second genesis sur un fichier existant. Cohérent avec D3 : le rejeu n'est pas dans cette unité, et le pilote doit le DIRE plutôt que le simuler | `probe_run.py` ; `transcript.py` `Recorder.__init__` | MINOR |

Hors périmètre de ce document : le lecteur des prédicats §5 et de
`FLAT_PROVEN` (§6.4), la récupération §6.3, le rejeu §6.5, le plan VPS,
et toute mesure réelle.

---

## 2 · La décision structurante : qui exécute, et par où passe le témoin

Trois options, une seule tient dans la spec gelée.

| Option | Ce qu'elle fait | Pourquoi elle tombe |
|---|---|---|
| (B) signataire direct, hors L1 | les scénarios appellent le SDK comme l'adaptateur de retrait | le journal L1 ne voit rien → l'inventaire L2 est aveugle, `neutralise` n'existe pas, §6.3–6.4 ne peuvent jamais tenir ; « aucune position ne survit à un arrêt » (plan externe §4.7) devient faux pour un ordre `resting` |
| (C) ajouter l'ordre limite au transport gelé | un verbe de plus dans `hl_transport.py` | viole « L1 + L2 inchangés (bytes) », empreinte `4b947ed1…` |
| **(A) L1 piloté, port injecté** | les scénarios sont des appels à l'`Executor` gelé (journal `target`/`ack`/`undetermined`), dont le **port** injecté est celui du pilote : il **témoigne** chaque verbe et, pour une intention du plan qui exige un ordre `resting`, envoie un ordre **limite** par le signataire partagé (`Wiring`), en lisant la réponse avec `read_order_answer`, gelé et importé | **retenue** : zéro octet L1/L2 modifié, un seul journal, la mise à plat est celle de L2, le précédent est l'adaptateur de retrait accepté en revue (L3-PLAN §2) |

**Le témoin a une seule instance et deux crochets**, tous deux des seams
que le transport gelé expose déjà : les verbes signés (`place`, `cancel`)
sont témoignés au niveau du **port** ; les lectures `info` (`orderStatus`,
`openOrders`, `clearinghouseState`, `userFills`, et `userFillsByTime`
émis par le pilote) au niveau du **port `http` injecté**
(`hl_transport.py:299, 313`), où le verbe se lit dans `body["type"]`. Un
appel ne traverse jamais les deux crochets : chaque fait d'exchange est
écrit par exactement un. Le retrait reste témoigné par
`Recorder.withdrawal`, inchangé.

**Les identités** suivent la formule de L1, `client_id`, avec le réseau
porté par l'étiquette : `client_id("probe:<réseau>:<candidat>", coin,
index_scénario, rôle)`. C'est la SEULE façon que les `cloid` du plan soient
ceux que le journal écrit ; la séparation testnet/mainnet est conservée
par l'étiquette ; le critère 13 de L3-PLAN (C3 emprunte C1d, C1a/C1c
portent ouverture ET clôture, C2 aucune, rien de partagé) reste vrai.
L'unicité par tentative (rejeu) n'entre pas dans cette unité (D3).

**L'accusé perdu** (C1d, C4a–c) se produit AU PORT, sans mentir au
transcript : le port enregistre la vraie réponse (`answer` avec l'`oid`),
écrit `discard(call_seq)`, et rend à l'`Executor` une issue `UNKNOWN` —
qui journalise `undetermined` sans `ack` (`execution.py:1267`). C'est
mot pour mot §5.2 C1d. La règle d'accusé est une donnée du plan
(`delivery: "kept" | "discarded"` — une chaîne fermée, pas un booléen,
§3.4).

---

## 3 · Invariants

**I1 — Un seul plan, immuable, non vide.** Le plan est calculé UNE fois
par invocation, à la construction de la sonde (`Probe`), depuis
(étiquette, réseau, table gelée `SCENARIOS`, table gelée des intentions).
C'est un objet immuable ; sa construction refuse zéro scénario ; il porte
par intention ce que la ligne `plan` de §3.2 exige (`cloid`, coin, sens,
quantité ou règle de quantité, prix ou règle de prix, `reduce_only`, rôle,
règle d'accusé). Ce même objet — et aucun recalcul — est consommé par les
préconditions, le genesis (`plan_sha256`), les lignes `plan`, l'exécution,
le verdict et le rapport. La preuve d'identité entre consommateurs est
l'égalité des empreintes : `genesis.plan_sha256 == digest(plan publié) ==
digest(lignes plan)`. Le pilote n'appelle aucune fonction de plan.

**I2 — Le témoin ne bloque jamais une réduction du risque.** Pour tout
verbe de `REDUCING` et pour `place` reduce-only, l'appel à l'exchange est
atteint QUOI QUE FASSE le témoin — écriture impossible, exception de
n'importe quel type, avant ou après — et sa valeur est rendue à
l'appelant. Ordre exact :

1. tentative d'écriture de la ligne `call` — issue : ligne rendue, ou
   rien (le témoin est alors marqué brisé, avec le nom de l'exception) ;
2. l'appel réel ;
3. tentative d'écriture de `answer` / `no_answer`, seulement si (1) a rendu
   un `seq` ; un échec marque brisé, jamais ne lève vers l'appelant ;
4. qualification : la valeur est **utilisable** immédiatement (bornes,
   mise à plat), et **probante** seulement si la relecture de fin de
   campagne retrouve `call` et `answer` dans une chaîne intacte (I5).

**I3 — Ce qui ne part pas.** Un `place` non reduce-only et `withdraw` ne
partent que si `may_call` est vrai (témoin non brisé, non gelé, porte de
redémarrage ouverte, sonde de durabilité positive) ET si leur ligne `call`
a été rendue. Sinon : aucun appel, issue `NOT_RUN` pour cette action,
campagne `ARMED`. Le port rend `TransportUnavailable` à l'`Executor` :
rien n'est écrit sur le sort d'un ordre que l'exchange n'a pas reçu
(`execution.py:1254`), et le `target` orphelin est réconcilié par L2.

**I4 — Rupture → `ARMED`, avant tout nouvel appel de scénario.** La
première écriture impossible (genesis compris), tout `no_answer` sur verbe
signé, toute faute de chaîne relue, et toute borne non nulle arment la
campagne ; après `ARMED` le pilote n'émet que par `Safety.flatten` (L2).
`RUN` est inatteignable dès lors.

**I5 — Prouvé = relu du disque.** Le pilote écrit ses faits locaux
(état, `armed_on`, état du témoin, issue de la porte, empreinte du plan,
commit, compte, run, tentative) dans le répertoire de tentative ; le
rapport est une fonction du répertoire (transcript, copie du journal L1,
faits locaux) et de rien d'autre. Aucun corps d'exchange en mémoire n'est
publié. Un scénario est **exercé** si sa ligne `plan`, ses `call` et leurs
réponses sont sur disque dans une chaîne intacte, dans un intervalle de
`seq` disjoint des autres (hors C2, §5.8) ; sinon il vaut `non mesuré`.

**I6 — `RUN` ⇔ tout exercé, rien rompu.** `RUN` si et seulement si :
préconditions tenues ∧ chaque scénario du plan exercé (I5) ∧ témoin jamais
brisé ∧ bornes d'ouverture, par scénario et de clôture enregistrées ∧ porte
de retrait tentée (adaptateur appelé une fois, issue `TO_QUALIFY` ou
`REFUSED_PERMISSION`) ∧ chaîne relue intacte. `RUN` ne dit jamais qu'un
scénario passe : tous les statuts restent `non mesuré` dans cette unité,
et le vocabulaire du pilote ne contient aucune valeur « PASS ».

**I7 — Aucun placeholder.** Les procédures de scénario sont une table
fermée du module, clé = nom exact de `SCENARIOS`. Le plan ne se construit
pas si un nom n'a pas de procédure. Aucun seam `scenario=`.

**I8 — Un seul chemin d'exécution, un seul témoin.** §2 : L1 piloté, port
du pilote, témoin à deux crochets, mise à plat L2. Le pilote ne contient
aucun code qui annule, neutralise ou solde : il appelle `Safety.flatten`.

**I9 — Bornes.** `clearinghouseState` et `openOrders` enregistrés avant le
premier scénario, autour de chacun, et en clôture (§5.1). La continuation
exige position nulle sur le coin du plan et aucun `cloid` du plan parmi les
ordres ouverts, lus par `executor.reading()` — la lecture validée du
noyau, jamais un dictionnaire brut.

**I10 — Négatif ≠ rupture.** Une issue négative ou indéterminée d'origine
exchange (corps vide, enveloppe inconnue, `unknownOid`, erreur SDK,
`no_answer` sur une LECTURE) est enregistrée, le scénario vaut `non
mesuré`, et la campagne continue si I9 tient. Le budget de sondages de
`unknownOid` n'est pas chiffré par le contrat : cette unité n'en invente
pas ; un `unknownOid` à la borne rend le scénario `non mesuré` et la borne
décide.

**I11 — Déjà tenus, conservés.** Réseau imposé et refusé avant qu'un
signataire existe ; commit LU sur l'arbre, tout écart hors `data/probe/`
est un refus ; compte et clé contrôlés par l'unité A avant tout contact ;
aucun secret dans transcript, journal, faits locaux, sortie, exception.

**I12 — Verdicts.** `{NOT_RUN, RUN, BLOCK}`, exactement. `NOT_RUN` : rien
n'a été touché (précondition refusée, arbre écarté, procédure absente,
mode sec). `BLOCK` : campagne armée, ou porte `ACCEPTED` / `UNKNOWN`, ou
mise à plat non prouvée par L2. Le mode sec ne rend jamais `RUN`.

---

## 4 · Machine d'états minimale

Les états de campagne du contrat (§6.1) sont `RUNNING`, `ARMED`,
`FLAT_PROVEN`, `BLOCK_TERMINAL`. Le pilote **produit** les deux premiers ;
les deux autres sont établis par le lecteur (§6.4) ou décidés par Vincent,
jamais par le pilote.

```
PRECHECK ──refus (identité, dépendances, forme du compte)──▶ NOT_RUN
   │
   ▼ tous tenus
PLANNED    (Probe construite : HEAD lu, arbre propre, plan gelé une fois,
   │        table des procédures complète)
   ├──arbre écarté / HEAD illisible / procédure absente──▶ NOT_RUN
   ├──dry_run──▶ NOT_RUN   (plan + empreinte + commit publiés, zéro appel)
   ▼
OPENING    genesis → borne d'ouverture (clearinghouseState, openOrders)
   ├──genesis non écrit / borne non nulle / cloid du plan ouvert──▶ ARMED
   ▼
RUNNING(i) ligne plan(i) → procédure(i) via Executor/port → borne après i
   ├──témoin brisé / no_answer signé / faute de chaîne──▶ ARMED
   ├──borne après i non nulle──▶ ARMED
   ├──issue exchange négative──▶ RUNNING(i+1)   [scénario i : non mesuré]
   ▼ i = dernier
CLOSING    porte de retrait (Recorder.withdrawal, une tentative) →
   │       bornes de clôture → copie du journal L1 → faits locaux → relecture
   ├──porte ACCEPTED / UNKNOWN──▶ BLOCK
   ├──relecture : chaîne rompue ou scénario non exercé──▶ BLOCK
   ▼
RUN

ARMED ──Safety.flatten(why) : block, inventaire, neutralise, réconcilie,
        sortie reduce-only, verdict L2──▶ bornes de clôture (lectures,
        passent brisé) → copie du journal → faits locaux → BLOCK
```

Gardes : chaque flèche vers `ARMED` est prise AVANT le prochain appel de
scénario (I4). Après `ARMED`, seuls `REDUCING` et `place` reduce-only
partent, tous par L2. La sortie du pilote sur `ARMED` est toujours
`BLOCK`, avec le verdict de L2 (`flat`, `state`) recopié tel quel — le
pilote ne dit jamais `FLAT_PROVEN`.

Entrée `reopen` (redémarrage sur un répertoire existant) : **absente de
cette unité** (D3). Un répertoire de tentative existant est un refus
`NOT_RUN`, jamais un second genesis.

---

## 5 · Interfaces autorisées (listes blanches exactes, addendum §2.6)

**`run()`** — paramètres nommés, exactement :
`network, candidate, env, derive, dependencies, directory, journal_path,
http, signer, withdrawal_amount, out, dry_run`.
`http` et `signer` sont les seams que le transport gelé expose lui-même
(`hl_transport.py:299`) ; ils reçoivent des doublures d'exchange, jamais
une valeur que le rapport publie. **Interdits, quel que soit leur nom** :
tout paramètre portant un commit, un compte, un plan, une sonde, un
enregistreur, un transport, un mécanisme de scénario, un identifiant de
tentative, un résultat ou un verdict.

**`Probe`** — `plan` calculé une fois à la construction, exposé en lecture
seule, immuable ; `report(attempt=chemin)` publie CE plan et son
empreinte ; `_head()` inchangé.

**Le port du pilote** — implémente exactement les quatre verbes du port
gelé (`place`, `cancel`, `order_status`, `snapshot`) plus une lecture
`fills_by_time(start)` émise par `http` ; toute autre méthode publique est
un défaut. Il ne construit pas de signataire : il reçoit celui de
`Wiring`. Il reçoit le plan (pour la règle d'ordre et d'accusé d'un
`cloid`) et le témoin. Il ne rend jamais à l'`Executor` autre chose que ce
que `read_order_answer` / `read_status_answer` rendent, ou `UNKNOWN`
quand la règle d'accusé jette la réponse.

**Les procédures de scénario** — reçoivent un contexte dont les attributs
sont exactement : `executor` (API gelée), `intentions` (celles de ce
scénario), `discard` (pour poser la règle d'accusé), `bound` (la lecture
de borne). Ni transport, ni `http`, ni signataire, ni témoin brut.

**`Recorder`, `Safety`, `Executor`, `Wiring`, `PreLiveGate`** — API
inchangées ; le pilote en est un appelant, jamais une réimplémentation.

**Vocabulaire des sorties** — `{NOT_RUN, RUN, BLOCK}` ; états `{RUNNING,
ARMED}` ; statuts de scénario `{non mesuré}` ; aucune constante contenant
« PASS », « prouvé » ou « autorisé » dans le module.

---

## 6 · Critères d'acceptation, en effets observables

Chaque critère nomme l'effet et ce qui doit rougir sans le mécanisme.
Aucun ne prescrit le patch.

1. **Témoin brisé au genesis** : la doublure `http` reçoit la borne
   d'ouverture ; le signataire ne reçoit aucun `market_open` / `order` ;
   le journal L1 porte une ligne `block` ; état `ARMED`, verdict `BLOCK`,
   `armed_on == "genesis"` ; les faits locaux nomment `broken` et le
   `seq` 0.
2. **Panne à la ligne k, pour tout k de la trace nominale** (paramétré sur
   la longueur N de la trace) : après k, aucun `place` non reduce-only sur
   le signataire ; chaque lecture, annulation et sortie reduce-only après
   k atteint encore la doublure ; le fichier compte exactement k lignes ;
   verdict `BLOCK` pour tout k.
3. **Le témoin lève un type arbitraire** (pas `OSError`) sur `call` d'une
   lecture : la lecture atteint la doublure, sa valeur dimensionne la
   sortie reduce-only (position ≠ 0 → `close_position` émis).
4. **Un seul plan** : un compteur sur la construction du plan vaut 1 sur
   chacun des quatre chemins (`NOT_RUN` préconditions, sec, `RUN`,
   `ARMED`) ; `genesis.plan_sha256 == digest(plan publié) == digest(lignes
   plan)` ; toute mutation de l'objet lève ; `SCENARIOS` vidé par
   monkeypatch → refus avant tout appel, sur les quatre chemins.
5. **Couverture** : une procédure retirée de la table → `NOT_RUN` avant
   contact ; une procédure qui n'émet rien → ce scénario `non mesuré` et
   verdict ≠ `RUN`.
6. **Rien de la mémoire** : le rapport est `report(directory)` ; tronquer
   le transcript après la campagne puis rappeler `report` change les
   scénarios exercés et le verdict ; le rapport ne contient aucun corps
   d'exchange qui ne soit dans le fichier.
7. **Mode sec** : `NOT_RUN`, zéro appel sur `http` et sur le signataire,
   aucun répertoire créé sous `data/probe/`, plan et commit publiés.
8. **Pas de port brut pour les scénarios** : le contexte des procédures a
   une liste blanche d'attributs exacte ; une procédure qui cherche
   `transport` / `http` / `signer` échoue ; après la ligne `block`, aucun
   `market_open` / `order` non reduce-only n'atteint le signataire (garde
   `execution.py:1236`, observé par effet).
9. **Bornes** : sur une campagne nominale, pour chaque scénario, une
   `answer clearinghouseState` et une `answer openOrders` de `seq`
   antérieur à son premier `call` et postérieur à sa dernière réponse ;
   borne non nulle après i → `ARMED` en i, le scénario i+1 n'écrit aucune
   ligne.
10. **Négatif ≠ rupture** : `unknownOid` rendu à `orderStatus` en C1b →
    état `RUNNING`, C1b `non mesuré`, C1c s'exécute (bornes nulles) ;
    `place` sans réponse exploitable → journal `undetermined`, `ARMED`.
11. **La mise à plat est celle de L2** : sur `ARMED`, `Safety.flatten`
    appelé une fois, zéro fois sur `RUNNING` ; toute annulation reçue par
    le signataire a un index de journal postérieur à la ligne `block` ; les
    `cloid` neutralisés sont ceux de l'inventaire L1.
12. **Accusé perdu** (C1d) : transcript `call place` → `answer` avec `oid`
    → `discard(call_seq)` ; journal `target` + `undetermined`, aucun
    `ack` ; puis `answer orderStatus` portant le même `oid`.
13. **Identités** : pour chaque intention, le `cloid` du plan est celui de
    la ligne `target` du journal ; deux réseaux donnent des `cloid`
    disjoints ; C3 emprunte C1d ; C2 n'en porte aucun.
14. **Porte de retrait** : nominal → l'adaptateur est appelé exactement
    une fois, après la borne du dernier scénario et avant les bornes de
    clôture ; témoin brisé → zéro appel, issue `not_run` dans les faits
    locaux ; `ACCEPTED` → `BLOCK`.
15. **Aucun secret** sur transcript, copie du journal, faits locaux,
    sortie, texte d'exception — chaque surface asserte d'abord qu'elle est
    NON VIDE.
16. **Commit** : arbre écarté hors `data/probe/` → `NOT_RUN` listant AUSSI
    les refus actionnables (variable, dépendance), zéro contact ; le
    genesis porte le HEAD d'un dépôt git réel temporaire.
17. **Vocabulaire** : l'ensemble des verdicts atteignables est exactement
    `{NOT_RUN, RUN, BLOCK}` ; aucun attribut du module ni champ du rapport
    ne porte « PASS » ; `passed is False` sur tout chemin.
18. **Règle d'arrêt du lot** : mutations régénérées à zéro survivante sur
    le pilote, le port et `probe.py` ; gate QA rendu ; ≤ 12 fichiers ;
    aucun appel réel — ces quatre faits sont des conditions de clôture,
    pas des critères de code.

---

## 7 · Conditions d'arrêt

**De la campagne (le pilote s'arrête) :**

1. une précondition refusée → `NOT_RUN`, zéro contact ;
2. HEAD illisible, arbre écarté, procédure absente, répertoire existant →
   `NOT_RUN` ;
3. écriture impossible du témoin, genesis compris → `ARMED` → L2 → `BLOCK` ;
4. `no_answer` sur verbe signé → `ARMED` ;
5. borne non nulle ou `cloid` du plan encore ouvert après un scénario →
   `ARMED` ;
6. mise à plat L2 non prouvée (lecture inexploitable, position non nulle
   après sortie) → `BLOCK`, verdict L2 recopié, Vincent décide —
   `BLOCK_TERMINAL` est son mot, pas celui du pilote ;
7. porte de retrait `ACCEPTED` (la clé d'agent peut retirer) ou `UNKNOWN`
   (relecture due) → bornes de clôture puis `BLOCK`, aucun second retrait ;
8. chaîne relue rompue ou scénario non exercé → `BLOCK`.

**Hors du pilote, inchangées (spec gelée) :** si C1, C2 ou C4 échoue à la
lecture → retour en conception, nouvelle version hashée, pas de L4 ; C3
inopérable → conception. Aucun contournement dans le code, jamais.

---

## 8 · Verdict : **PASS sous conditions**

L'unité B **peut** être reconstruite sans modifier la spécification gelée.
Aucune des exigences ci-dessus ne contredit `MACHINE-V2.md` §2ter.5 ni
le contrat 1.2 + 1.3 ; elles en découlent. Mais le code gelé transforme
quatre points laissés ouverts par la spec en décisions, et elles sont à
Vincent — pas au code, pas à la revue.

| # | Arbitrage | Recommandation | Ce qui se passe sans décision |
|---|---|---|---|
| **D1** | Identités du plan : formule L1 `client_id("probe:<réseau>:<candidat>", coin, index, rôle)` à la place de la pseudo-monnaie `probe:<réseau>:<rôle>` de L3-1 | **oui** — c'est la seule façon que le journal, L2 et le plan parlent des mêmes `cloid` ; critère 13 conservé ; `probe.py` et ses tests d'identité changent (fichier non gelé par empreinte) | les scénarios restent inexprimables par L1 (F4) |
| **D2** | Exécution par L1 piloté + port du pilote (ordre limite par le signataire partagé, accusé jeté au port) | **oui** — option (A), §2 ; un fichier de plus dans le budget de douze | tout mécanisme de scénario reste un placeholder (F3) |
| **D3** | Le sous-cas « redémarrage avec position » de `flat`, la récupération §6.3 et le rejeu §6.5 sortent de l'unité B ; la ligne `plan` de `flat` déclare « sous-cas accusé perdu seulement » | **oui** — le schéma L3-2 n'admet pas le genesis de récupération (F10) ; les y mettre exigerait une révision de `transcript.py` d'abord, qui est un autre lot | soit un pilote qui simule un redémarrage en processus (mensonge), soit un `RUN` inatteignable pour toujours |
| **D4** | `RUN` = « tout exercé et enregistré, rien rompu », jamais « passé » ; le lecteur §5/§6.4 est un lot séparé | **oui** — déjà la doctrine de L3-1 (« lire n'est pas conclure »), à écrire noir sur blanc dans le contrat du pilote | un `RUN` qu'un lecteur pressé prend pour une preuve |

Une clarification du contrat (addendum 1.4) serait utile mais **n'est pas
requise** : position du témoin (verbes du port + crochet `http`), formule
d'identité, et la mention que §4.4 « quatre verbes » couvre les huit
verbes de §3.2 par ce crochet. Elle ne modifie aucune règle ; elle
empêche que le code et le contrat décrivent deux implémentations.

**Conditions du PASS** : D1–D4 tranchées ; I1–I12 tenus par des tests
d'effet (§6) écrits AVANT le code ; aucune interface hors §5 ; le pilote
ne contient ni annulation, ni sortie, ni seconde lecture de position ;
aucun appel réel, aucune clé, aucun VPS jusqu'à l'autorisation séparée du
plan externe.

**Prochaine action autorisée** : les arbitrages D1–D4. Rien ne se code
avant.

---

*Sources lues : `probe_run.py@728e39f`, `transcript.py`, `probe.py`,
`prelive.py`, `wiring.py`, `safety.py`, `execution.py`, `hl_transport.py`
sur `37aea19` ; contrat 1.2 consolidé §2.5–2.6, §3.2–3.4, §4.1–4.4,
§5.1–5.2, §5.7–5.9, §6.1–6.5, §9 ; addendum 1.3 §2 ; `L3-PLAN.md` ;
`PLAN-EXECUTION-EXTERNE.md` ; `MACHINE-V2.md` §2ter.5, §2quater.6 ; gate
QA run `34129672797` (job `qa / qa`).*
