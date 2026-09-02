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

## F4 · La porte pré-live — IMPORTANT

| # | Surface | Fichier | Défaut |
|---|---|---|---|
| F4.1 | `check_5` à vide | `prelive_gate.py` | passe sans avoir testé la propriété |
| F4.2 | `check_6` | `prelive_gate.py` | ne mesure pas le delta ; peut laisser une position ouverte |
| F4.3 | `check_3` | `hl_transport.py` | toute exception vaut « refusé », y compris un bug d'appel |
| F4.4 | rapport | `prelive.yml` | un échec avant le script republie le rapport précédent |

**Test** : `test_F4_prelive_gate_across_every_surface`.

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

## F6 · Cible calculée une fois — MINOR

| # | Surface | Fichier |
|---|---|---|
| F6.1 | `replay` | `executor.py:195-215` |
| F6.2 | `_write` | `executor.py:365-380` |

**Test** : `test_F6_target_is_computed_once`.

---

## F7 · Déploiement — IMPORTANT

| # | Surface | Fichier | Défaut |
|---|---|---|---|
| F7.1 | arbre de la porte | `prelive.yml` | `git checkout` dans l'arbre des crons |
| F7.2 | dépendance | `deploy/requirements.txt` | SDK non déclaré ni épinglé |
| F7.3 | dossier CTO | `docs/consult/` | décision d'architecture non soumise |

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

### 2 · La sonde testnet referme ce qu'elle ouvre, ou le dit fort

L'annulation était tentée une fois et un échec ne produisait qu'un
avertissement : la sonde pouvait laisser un ordre ouvert en sortant `0`.
Désormais : nombre d'essais **borné**, **relecture de l'état exchange**
après chaque essai — une annulation acceptée n'est pas une annulation
constatée —, et si un ordre ou une position subsiste, échec **bruyant**
portant réseau, compte, identifiant et lignes restantes. Une relecture
impossible n'est jamais « propre ».

**Tests** : `tests/test_probe_cleanup.py`, neuf cas dont la panne
permanente, la panne passagère, l'exchange illisible et la position
résiduelle.

### 3 · La porte pré-live rapporte les observables du déploiement (contrôle 9)

Une relecture de diff ne peut pas établir qu'un script ne déplace pas la
tête d'un arbre git sur une machine distante : c'est une propriété
**d'exécution**. La porte rapporte donc depuis le VPS le chemin de l'arbre
qu'elle utilise, la tête de l'arbre des crons **avant et après** son
passage, et la version du SDK **réellement chargée** face à l'épingle. Le
témoin est doublé : le script l'écrit dans le rapport, le workflow le
mesure de l'extérieur. Le contrôle **bloque** tant que les trois ne sont
pas observés.

Au passage : le garde qui saute les contrôles 5 et 6 lisait `checks[-1]`,
devenu le contrôle 8 — une fixture manquante invoquait un « stockage
durable indisponible » sans rapport. Un échec doit nommer SA cause.

**Tests** : `test_F7_deployment_observables_across_every_surface`,
`test_F7_the_pinned_sdk_is_read_from_the_deployment_requirements`,
`test_F7_an_unreadable_tree_says_so_instead_of_returning_empty`,
`test_F4_a_missing_cloid_fixture_no_longer_blames_durable_storage`.

---

## À vérifier — conditions testables

**(a) `openOrders` rend le `cloid`** d'un ordre placé avec `cloid`.
**Non prouvé.** Le prouver exige de placer un ordre testnet, donc la clé,
qui ne vit qu'en CI. Une sonde isolée est fournie ; **tant que la fixture
n'existe pas, la porte pré-live REFUSE de démarrer les sept jours**. Jamais
sur mainnet, jamais par supposition.

**(b) Signatures du SDK** — épinglées par version dans le déploiement, et
exercées par le contrat F2 sur les kwargs.

---

*Aucun résultat corrigé, aucune horloge, aucun capital. #402 et #404
immobiles.*
