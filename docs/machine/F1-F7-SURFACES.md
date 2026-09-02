# F1–F7 — surfaces fermées et tests qui les prouvent

**2026-09-02. Écrit AVANT le code**, condition 1 du GO de Vincent. Périmètre
fermé de ce cycle de correction de la PR #401.

**Règle de clôture (Vincent)** : une famille n'est close que si **un test
porte son nom et énumère ses surfaces**. Le message de commit cite ce test,
jamais un nombre de tests verts.

**Oracles indépendants** : aucun test fondé sur le texte source. Ce qui est
vérifié est un **effet observable** — un journal relu, des kwargs reçus, une
exposition nette, un refus levé.

---


> **Livraison 1 sur 2.** Le lot d'origine mélangeait quatre sujets et le
> contrôle QA a refusé de le lire — deux fois, sans jamais juger le code.
> Ici : **la machine à états et le transport**. La porte pré-live, la sonde
> testnet et le déploiement suivent dans la livraison 2, avec les familles
> F4 et F7, leurs onze tests déplacés et la partie « à vérifier ».
>
> **F4 n'est donc plus close par un seul test.** Sa surface F4.3 — la
> classification des exceptions du retrait — est une propriété de
> `hl_transport`, elle reste ici sous
> `test_F4_3_a_BROKEN_withdrawal_call_is_not_a_refusal_by_the_exchange` ;
> ses trois autres surfaces partent avec la porte. C'est le prix du
> découpage, et il est écrit plutôt que tu.

---

## F1 · Une définition unique de la position nette par coin — BLOCKER

L'appartenance avait été unifiée (`holds_position`) ; le **signe**, la
**dérive** et la **protection** ne l'étaient pas. Un aller-retour complet
affiche `2,0` au lieu de `0` — reproduit.

| # | Surface | Fichier | Ce qui doit en dériver |
|---|---|---|---|
| F1.1 | `net_position()` | `executor.py` | LA définition — signe compris |
| F1.2 | `position_book` | `executor.py:311-313` | rend `net_position` |
| F1.3 | dérive dans `reconcile` | `executor.py:617-633` | compare le NET par coin, pas l'ordre |
| F1.4 | `unprotected` | `executor.py:733-739` | net ≠ 0 sans stop |
| F1.5 | attribution `exchange_sz` | `executor.py:229-233` | alimente la même définition |

**Test** : `test_F1_net_position_is_one_definition_across_every_surface`
— aller-retour **long** et **short** : ouverture, stop orienté et accepté,
fermeture `reduce_only`, réconciliation, **exposition nette nulle**, aucune
dérive, aucun coupe-circuit armé, plus aucune position à protéger.

---

## F2 · Le contrat de transport — BLOCKER

| # | Surface | Fichier | Défaut |
|---|---|---|---|
| F2.1 | `place` — `reduce_only` | `hl_transport.py:200-232` | **jamais transmis au SDK** : une fermeture ouvrirait une position opposée |
| F2.2 | `place` — sens du stop | `hl_transport.py` | le stop doit fermer, donc prendre le sens INVERSE de la position |
| F2.3 | `place_stop` | `executor.py:717-731` | journalise `stop_placed` **sans vérifier l'accusé** |
| F2.4 | `cancel` — contrat de panne | `hl_transport.py` | pas de `try/except` : une panne réseau n'est pas un état indéterminé |
| F2.5 | chemin d'annulation exécuteur | `executor.py` | inexistant — rien ne peut annuler ni mettre à plat |
| F2.6 | `fills()` | `hl_transport.py` | jamais appelé : à consommer ou à retirer |

**Test** : `test_F2_transport_contract_across_every_surface` — un faux
exchange **enregistre les kwargs reçus** et le test les assère. Aucune
inspection de source.

---

## F3 · La reprise — IMPORTANT

| # | Surface | Fichier | Défaut |
|---|---|---|---|
| F3.1 | issue d'un `UNKNOWN` vivant | `executor.py` | aucune sortie quand l'exchange le montre encore ouvert |
| F3.2 | mise à plat depuis `PARTIAL` | `executor.py` | impossible : `submit` refuse tout ordre existant |
| F3.3 | ligne tronquée | `executor.py` | lève, sans procédure de reprise |
| F3.4 | `check_5_restart` | `prelive_gate.py` | peut lever au lieu de rapporter |
| F3.5 | `fsync` avant envoi | `executor.py` | l'intention peut rester en cache quand le processus meurt |

**Test** : `test_F3_recovery_across_every_surface`.

---

## F5 · Les oracles — BLOCKER

| # | Surface | Fichier | Défaut |
|---|---|---|---|
| F5.1 | matrice | `test_executor.py` | 11 des **18** triplets ; `fill` absent |
| F5.2 | trois tests `getsource` | `test_executor.py`, `test_hl_transport.py` | vérifient du texte, pas un effet |
| F5.3 | `importorskip` | `test_hl_transport.py` | le contrôle ne tourne pas dans l'environnement du gate |
| F5.4 | affirmation de mutation | message de commit | jamais produite comme artefact |

**Test** : `test_F5_oracles_across_every_surface` — la matrice manuscrite
couvre les **18** triplets, `fill` inclus avec ses **deux cibles**.

---

## F6 · Cible calculée une fois — **NON CLOSE**, constat du 2026-09-02

| # | Surface | Fichier | État |
|---|---|---|---|
| F6.1 | `replay` | `executor.py:345` | ✅ appelle `target_state()` |
| F6.2 | `_write` | `executor.py:509-519` | ❌ **recalcule la cible à la main** |

**La propriété annoncée par cette famille est fausse.** `target_state()`
existe et sa docstring revendique « UNE seule implémentation » ; `replay()`
l'appelle ; **`_write()` ne l'appelle pas** et refait le calcul de `fill` et
de `reconcile` dans son propre corps, c'est-à-dire exactement les deux
cibles que cette fonction avait été créée pour unifier.

Et le test qui porte le nom de la famille ne le voit pas.
`test_F6_target_is_computed_once` vérifie que les deux chemins **tombent
d'accord** sur trois cas de quantités. Deux copies identiques tombent
d'accord ; elles continueraient de le faire jusqu'à ce que l'une des deux
soit modifiée. Le test prouve un accord, pas une unicité.

**Ce que ça ne casse pas, aujourd'hui.** Les deux copies sont
actuellement équivalentes, et une divergence introduite dans celle de
`_write` **est** détectée — par `test_F5_oracles_across_every_surface`,
la matrice des 18 triplets, vérifié par mutation le 2026-09-02. Le risque
n'est donc pas un trou ouvert : c'est un invariant annoncé qui n'est pas
tenu, dans la famille dont c'était l'unique objet.

**Pourquoi ce n'est pas corrigé ici.** Faire appeler `target_state()` par
`_write()` est un changement fonctionnel, et cette livraison est un
découpage à comportement constant. La correction appartient à une décision
séparée.

**C'est la même classe d'erreur que celle déjà rapportée** : une famille
déclarée close alors qu'une de ses surfaces restait ouverte, avec un
message qui l'affirmait. Cette fois, elle est écrite ici avant d'être
affirmée ailleurs.

---

## Correction bornée du 2026-09-02 — trois points, autorisés avant le contrôle

Trois défauts trouvés APRÈS la passe `ee03008`, en la relisant plutôt qu'en
la déclarant finie. Périmètre fermé, autorisé nommément.

### 1 · Une réponse `openOrders` AMBIGUË rend le coin entier indéterminé

Toute la réconciliation retrouve les ordres par leur identifiant client. Un
ordre **vivant** rendu **sans identifiant exploitable** n'était plus
retrouvé — donc résolu en « jamais abouti », donc terminal, donc position
**PLATE**. Reproduit : `RECONCILED`, net `0`, alors que l'ordre existe.
C'est « croire plat ce qui ne l'est pas » par le seul chemin qui reste
après un plantage.

Désormais, à partir d'une telle réponse et pour ce coin seulement :
aucun ordre local ne devient terminal · l'exposition se lit `UNKNOWN`,
jamais `0` · aucune exposition nouvelle n'est autorisée · la cause est
écrite au journal et rendue par `reconcile`. L'indétermination **se lève**
dès que la réponse redevient lisible.

**Tests** : `test_F3_an_ambiguous_open_order_makes_the_WHOLE_coin_indeterminate`,
`…_is_still_reported_as_needing_protection`,
`…_another_coin_stays_usable_when_one_is_ambiguous`,
`…_a_clean_response_resolves_the_coin_again`.

---

*Aucun résultat corrigé, aucune horloge, aucun capital. #402 et #404
immobiles.*
