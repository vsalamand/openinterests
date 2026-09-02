# Clôture de l'exécuteur Hyperliquid — dossier de reprise

> **Document historique non normatif.** Il décrit une implémentation
> rejetée et son dossier de reprise. Il ne modifie ni la Machine V2
> finale, ni ses règles gelées. Tout test ou choix cité doit être
> réévalué avant réutilisation.

**2026-09-02. Lecture seule. Rien ici n'est à corriger : tout est à
reprendre.** Arrêt décidé par Vincent après que la règle d'arrêt a été
atteinte. Aucun effacement : la branche `qa3/machine-transport` et son
historique sont conservés.

---

## Comment lire ce document — quatre statuts, jamais mélangés

Chaque affirmation de ce dossier relève de l'un de ces quatre statuts, et
la section qui la porte le dit dans son titre :

| Statut | Où | Ce que ça vaut |
|---|---|---|
| **FAIT REPRODUIT** | §1, §3 | vérifié le 2026-09-02 sur le commit nommé, avec la commande et la sortie observée. Se revérifie |
| **DÉCISION ABANDONNÉE** | §2, §5, §7.1 | ce qui a été construit puis rejeté, et pourquoi. Aucune réutilisation |
| **CANDIDAT À LA REPRISE** | §4 | des tests qui *paraissent* indépendants de l'implémentation rejetée. **Ce ne sont pas des acquis** : chacun est à réévaluer, avec l'hypothèse de §2 en tête |
| **EXIGENCE TOUJOURS APPLICABLE** | §6 | vient de la Machine V2 gelée et de la spécification V5.2, pas de ce travail. Ne dépend pas du sort de cette implémentation |
| **CONNAISSANCE DE L'EXCHANGE** | §7.2 | observations sur Hyperliquid, indépendantes du code rejeté. À revérifier avant de s'y fier : l'API bouge |

---

## Les quatre questions, d'abord

**Qu'est-ce qui vient d'être terminé ?** Rien n'a été livré. Une
implémentation de l'exécuteur Hyperliquid a été construite, contrôlée,
puis **rejetée**. Ce dossier existe pour que le travail suivant ne
recommence pas à zéro et ne refasse pas les mêmes erreurs.

**Qu'est-ce que cela permet — et ne permet pas ?** Permet : reprendre avec
un diagnostic écrit, des tests réutilisables identifiés, et trois défauts
reproductibles. Ne permet pas : réutiliser le code. Aucune ligne de cette
implémentation n'est validée.

**Qu'est-ce qui bloque le premier ordre réel ?** Tout. Il n'y a pas
d'exécuteur. Et les deux blocages antérieurs restent entiers : le contrat
sur l'identifiant des ordres ouverts n'a jamais été vérifié contre le vrai
exchange, et le contrôle d'exploitation n'a jamais tourné sur le VPS.

**Quelle est la prochaine action concrète ?** Une décision de Vincent sur
la reconstruction. Rien n'est commencé.

---

## 1 · Le commit exact et le verdict — FAITS REPRODUITS

| | |
|---|---|
| Branche | `qa3/machine-transport` (conservée) |
| Commit jugé | `43744e10a3f682b0cf8bdff5312472ef7acbd8a8` |
| Base | `main` à `90d1d89` |
| Livraison | 8 fichiers, sous le plafond de 12 |
| CI Python 3.12 | **verte** |
| Tests locaux Python 3.9 | 81 verts sur la tranche, 314 sur les modules actifs |
| Contrôle QA | **BLOCK — 3 morceaux sur 5 acceptés** — [run 33665586515](https://github.com/vsalamand/openinterests/actions/runs/33665586515) |
| Rapport complet | commentaire sur [#404](https://github.com/vsalamand/openinterests/pull/404) |
| Livraison rejetée | [#404](https://github.com/vsalamand/openinterests/pull/404) · implémentation d'origine [#401](https://github.com/vsalamand/openinterests/pull/401) |
| Commit source du découpage | `235f146e978ca6015c927774a9f2db4f55987f24` — [#401](https://github.com/vsalamand/openinterests/pull/401), non mergée |

**Deux passages antérieurs n'avaient rien jugé** : `ee03008` (13 fichiers)
et `235f146e` (14 fichiers) ont été refusés sur la **forme**, au-delà du
plafond de 12, sans qu'une ligne de code soit lue. Le verdict ci-dessus
est le seul jugement sur le fond qui existe.

---

## 2 · Le diagnostic — DÉCISION ABANDONNÉE, et pourquoi

C'est la partie la plus importante de ce dossier.

> **Une propriété générale est affirmée dans un commentaire, une seule
> instance est implémentée, et le test porte le nom de la propriété.**

| Propriété affirmée | Instance implémentée | Ce qui n'était pas tenu |
|---|---|---|
| « le journal survit à un plantage » | la lecture ne lève plus sur une ligne tronquée | la réparation elle-même détruit le journal si un second plantage survient |
| « un contrôle qui n'a pas pu s'exécuter n'est jamais un vert » | deux types d'exception classés | la façon la plus courante de ne pas pouvoir s'exécuter rend vert |
| « même contrat de panne que l'envoi d'ordre » | l'appel a été enveloppé | la classification — qui *est* le contrat — diverge |

**Le mécanisme qui a laissé passer les trois.** Les tests nommés d'après
une famille énumèrent **les surfaces qui venaient d'être corrigées**, pas
les manières dont la propriété peut être violée. Un oracle dérivé du
correctif ne peut que confirmer le correctif.

**Ce n'est pas un accident isolé : c'est la quatrième récurrence.**

1. un message de commit déclarant une famille close alors qu'une surface
   restait ouverte ;
2. une matrice de test dont les attentes étaient dérivées des tables de
   production qu'elle prétendait vérifier ;
3. une fonction revendiquant « une seule implémentation » pendant que la
   porte d'écriture gardait sa copie ;
4. les trois défauts ci-dessus.

**Conséquence pour la reprise.** Corriger trois instances reproduirait
exactement ce qui les a produites. La règle à tenir : **une affirmation de
propriété n'existe qu'accompagnée d'un test qui énumère les façons de la
violer, dérivées de la propriété — jamais du correctif.** Si personne ne
sait écrire ce test, l'affirmation doit être retirée du commentaire.

---

## 3 · Les trois reproductions minimales — FAITS REPRODUITS

Toutes vérifiées le 2026-09-02 sur `43744e1`. Aucune ne demande de clé,
de réseau ni d'argent.

### 3.1 La réparation du journal peut détruire le journal

`Journal.recover_truncated`, `executor.py:205-211`. Constat par lecture —
la reproduction demanderait de tuer le processus à l'instant exact :

```python
quarantine.write_text(last, encoding="utf-8")   # PAS de fsync
with open(self.path, "w", encoding="utf-8") as fh:   # VIDE le fichier
    fh.writelines(lines[:-1])                        # ... qui EST l'état
    fh.flush(); os.fsync(fh.fileno())
```

Une panne entre l'ouverture et le `fsync` ne perd plus la ligne tronquée :
elle perd **tout l'historique** des intentions, accusés, exécutions et
réconciliations. Et la copie de sauvegarde n'a pas atteint le disque.
C'est-à-dire : la fonction qui existe pour encaisser un plantage détruit
l'état si un second plantage survient pendant qu'elle travaille — le
scénario même pour lequel elle a été écrite.

**Forme correcte connue** : écrire dans un temporaire, `fsync` le
temporaire, puis `os.replace()`. Jamais un `open(path, "w")` sur le
fichier qui porte l'état.

### 3.2 Le contrôle « l'agent ne peut pas sortir des fonds » passe au vert sans appeler l'exchange

```python
import os, sys; sys.path.insert(0, "src")
from openinterests.research.machine import hl_transport as HL
os.environ.pop(HL.KEY_ENV, None)
tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
print(tx.withdrawal_is_refused())
```

Observé :

```
{'withdrawal_refused': True, 'how': 'exception réseau/API',
 'detail': 'TransportRefusal: $HL_AGENT_KEY absent — rien à signer'}
```

Aucun appel n'a eu lieu. `_ex()` lève `TransportRefusal` quand la clé
manque ou que le SDK n'est pas installé ; cette exception est capturée par
le `except Exception` générique et convertie en « retrait refusé ». C'est
le « vert par absence » que le commentaire situé quatre lignes plus haut
prétend corriger, reproduit un cran plus tôt — sur le déclencheur le plus
probable en production.

Ce contrôle est la protection contre le vidage du compte par une clé qui
tourne sur un VPS.

### 3.3 L'annulation donne le même signal pour deux faits opposés

```python
class RejectSDK:                       # rejet MÉTIER, déterministe
    def cancel_by_cloid(self, c):
        return {"status": "ok", "response": {"data": {"statuses": [
            {"error": "Order was never placed, or already canceled"}]}}}
class DownSDK:                         # panne RÉSEAU, issue inconnue
    def cancel_by_cloid(self, c): raise ConnectionError("connexion perdue")
```

Observé : **les deux lèvent `TransportRefusal`**. L'envoi d'ordre, lui,
*retourne* le rejet métier et ne lève que sur panne. Un appelant qui lit
`TransportRefusal` comme « je ne sais pas » — ce que la documentation de
l'envoi lui dit de faire — traiterait un fait certain comme une
incertitude, et bloquerait un coin qui n'a aucune raison de l'être.

---

## 4 · Les tests indépendants — CANDIDATS à la reprise, à réévaluer

Critère : **l'oracle ne vient pas de l'implémentation**. Ces tests
énoncent une propriété que tout exécuteur correct doit avoir, donc ils
survivent en principe à une reconstruction qui ne garde aucune ligne.

**Ce sont des CANDIDATS, pas des acquis.** Ils tournaient sur du code
rejeté ; aucun n'a été revérifié contre une autre implémentation. Chacun
est à relire avant reprise, avec l'hypothèse de §2 en tête : le nom d'un
test n'est pas la preuve qu'il tient la propriété qu'il annonce.

**Le redémarrage et le journal** (`tests/test_executor.py`)

- `test_the_intent_is_written_BEFORE_the_network_call`
- `test_a_crash_between_the_journal_and_the_network_leaves_INTENT`
- `test_a_send_without_an_answer_becomes_UNKNOWN_not_nothing`
- `test_the_state_is_a_function_of_the_file_not_of_memory`
- `test_an_illegal_transition_in_the_journal_RAISES`
- `test_an_order_that_appears_without_an_intent_RAISES`
- `test_a_truncated_journal_line_RAISES_instead_of_being_skipped`
- `test_an_unknown_journal_event_is_refused`

**L'incertitude ne se devine pas**

- `test_an_UNKNOWN_order_BLOCKS_every_new_intent_on_that_coin`
- `test_an_unknown_coin_is_UNKNOWN_in_the_book_whatever_else_is_clear`
- `test_only_the_exchange_may_declare_an_unknown_order_flat`
- `test_a_resend_from_UNKNOWN_is_refused_and_says_to_reconcile`
- `test_NO_resend_is_permitted_without_reconciling_first`
- les quatre tests de la **réponse ambiguë** : un ordre vivant sans
  identifiant exploitable rend le coin indéterminé, il reste à protéger,
  l'indétermination est bornée au coin, et elle se lève quand la réponse
  redevient lisible.

**L'identité des ordres**

- `test_the_client_id_is_derived_so_a_retry_is_the_SAME_order`
- `test_the_derived_id_still_lets_reconciliation_find_the_order`
- `test_a_reconciled_never_landed_order_is_NOT_retried`
- `test_a_terminated_order_is_never_resent`

**L'exposition et sa protection**

- `test_F1_net_position_is_one_definition_across_every_surface`
  (aller-retour long et short)
- `test_F1_a_fully_closed_position_needs_no_protection`
- `test_F1_a_PARTIALLY_closed_position_still_needs_protection`
- `test_partial_fills_accumulate_and_only_close_at_the_total`
- `test_a_partially_filled_order_still_blocks_the_coin`
- `test_a_PARTIAL_then_CANCELLED_position_stays_VISIBLE`
- `test_an_open_position_without_a_stop_is_reported`
- `test_the_stop_lives_at_the_exchange`

**Le coupe-circuit et la surveillance**

- `test_a_position_mismatch_ARMS_the_kill_switch`
- `test_a_stale_heartbeat_arms_the_kill_switch_BY_ITSELF`
- `test_an_ABSENT_heartbeat_is_stale_not_fresh`
- `test_the_kill_switch_forbids_new_exposure`
- `test_the_kill_switch_still_allows_GETTING_FLAT`
- `test_the_last_line_decides_whether_the_switch_is_armed`

**La réconciliation**

- `test_reconciliation_is_idempotent`
- `test_reconciliation_refuses_when_the_exchange_is_unreachable`
- `test_reconciling_an_INTENT_never_sent_leaves_a_REPLAYABLE_journal`
- `test_reconciling_any_live_state_stays_replayable`
- `test_reconcile_NEVER_writes_a_transition_replay_would_refuse`

**Le secret et le réseau** (`tests/test_hl_transport.py`)

- `test_an_unknown_network_is_refused`
- `test_testnet_points_at_the_testnet_endpoint`
- `test_mainnet_requires_an_explicit_opt_in`
- `test_no_key_means_a_refusal_that_does_not_contain_a_key`
- `test_the_key_never_appears_in_the_object`
- `test_a_leaked_key_is_redacted_from_anything_that_goes_out`
- `test_an_error_never_leaks_the_key`
- `test_only_the_public_address_is_derived_from_the_key`
- `test_verifying_the_agent_without_an_account_address_is_refused`

**Le statut niché d'Hyperliquid — à ne surtout pas perdre**

- `test_a_rejected_order_hidden_under_an_ok_status_is_seen_as_REJECTED`
- `test_a_genuinely_filled_order_reports_no_error`
- `test_a_request_level_failure_is_still_caught`
- `test_a_response_that_is_not_even_a_dict_is_an_error`

**Deux actifs qui valent plus que les tests eux-mêmes**

- **la table de transitions transcrite à la main** (`SPEC_TRANSITIONS`,
  `SPEC_EVENT_TARGETS` dans `tests/test_executor.py`) — un oracle
  indépendant, écrit depuis la spécification et non depuis le code. À
  reprendre tel quel ;
- **les contrôles à la frontière du SDK**
  (`test_F2_reduce_only_and_side_REACH_the_sdk`,
  `test_F2_a_short_stop_reaches_the_sdk_as_a_buy`) — ils assèrent les
  arguments **réellement reçus par le SDK**. Le point d'injection est
  propre à cette implémentation ; l'assertion, non. À réécrire au même
  endroit logique.

---

## 5 · Les tests à NE PAS reprendre — DÉCISIONS ABANDONNÉES

Chacun est ici pour une raison prouvée, pas par prudence.

| Test | Pourquoi il ne vaut rien |
|---|---|
| `test_F5_oracles_across_every_surface` | classe 7 des 18 triplets « inatteignables » **en appelant la fonction sous test** (`E.target_state`, ligne 46 du test), puis fait reposer le total de 18 sur cette auto-classification. Oracle auto-référentiel. **La table transcrite à la main qu'il utilise est bonne ; le test ne l'est pas** |
| `test_F6_the_WRITE_DOOR_asks_the_authoritative_function` | teste qu'une fonction interne précise est consultée. Propriété de CE design, sans objet ailleurs |
| `test_F6_the_REPLAY_asks_the_same_authoritative_function` | même raison |
| `test_the_reconcile_event_shape_is_the_one_replay_expects` | le nom promet de vérifier la forme de la ligne écrite ; le corps ne lit jamais le journal. Ne teste pas ce qu'il annonce |
| `test_F3_recovery_across_every_surface` | énumère les surfaces corrigées, pas les façons dont la reprise casse. La réparation non atomique (§3.1) passe dessous |
| `test_F4_3_a_BROKEN_withdrawal_call_is_not_a_refusal_by_the_exchange` | prouvé insuffisant : le chemin le plus probable de « n'a pas pu s'exécuter » rend vert (§3.2) |
| `test_F2_cancel_turns_a_network_failure_into_an_indeterminate_state` | prouvé insuffisant : ne couvre que la branche réseau ; le rejet métier donne le même signal (§3.3) |
| `test_every_state_has_declared_transitions`, `test_UNKNOWN_is_reachable_from_every_non_terminal_state`, `test_UNKNOWN_is_left_ONLY_by_reconciliation`, `test_RECONCILED_is_terminal` | lisent la table de production et l'assèrent contre elle-même. Tautologiques. **Ce qu'il faut garder à leur place** : `test_F5_production_table_matches_the_hand_transcribed_spec`, qui compare la table à l'oracle manuscrit |
| `test_the_network_has_NO_default` | assertion sur la signature de la fonction. La propriété est réelle mais l'énoncé est structurel : la reformuler en effet — appeler sans réseau doit refuser — ce que `test_an_unknown_network_is_refused` fait déjà |
| `test_F2_transport_contract_across_every_surface`, `test_F1_an_open_position_is_seen_by_every_surface` | mêmes réserves que les autres tests « across_every_surface » : les surfaces y sont énumérées depuis le correctif. À reprendre comme inventaire d'intentions, pas comme preuve |

**Règle générale à appliquer à la reprise** : tout test dont le nom
contient « across_every_surface » doit être relu avec l'hypothèse qu'il
énumère ce qui a été corrigé, pas ce qui peut casser.

---

## 6 · Ce que la Machine V2 exige — EXIGENCES TOUJOURS APPLICABLES

Références : `docs/MACHINE-V2.md` (gelée, R3, sha256 dans
`docs/v5/FREEZE.json`), stages S3 et S4 ; préconditions `ROADMAP-V5.2`
§12.1.

**Le shadow technique valide la plomberie, pas la performance.** La
performance paper y est **scellée** : écrite chiffrée, jamais lue, jamais
rapportée. Un exécuteur qui exposerait cette performance viole le stage.

**Ce que la porte doit établir avant que l'horloge parte** — préconditions
§12.1, reprises par le stage :

1. sept jours de testnet sans intervention, en parallèle ;
2. une porte pré-live **hachée**, qui établit : le retrait **refusé** par
   l'agent wallet, l'état indéterminé **reconstruit**, et un **redémarrage
   du VPS avec une position ouverte** ;
3. quatorze jours consécutifs de parité sans écart inexpliqué ;
4. au moins cinq signaux émis de bout en bout ;
5. au moins sept jours propres consécutifs **après le dernier correctif
   d'infrastructure**.

**Conséquence directe sur la reprise** : le défaut §3.2 fait échouer la
précondition 2 en silence — la porte rapporterait « retrait refusé » sans
avoir rien tenté. C'est la raison pour laquelle ce défaut est classé au
même rang que celui du journal.

**Ce qui est modifiable pendant le shadow** : le code d'infrastructure
seulement, chaque correctif journalisé. **Un correctif qui change la
sémantique du signal crée un nouveau candidat et renvoie au stress
historique.**

**En micro-live** : rien du candidat, rien du dimensionnement ne se
modifie ; l'infrastructure seulement, sur incident, journalisée. Capital
`C_micro` ≈ 1 000 $ indicatif, **perte maximale 25 %**, incident
opérationnel non résolu en 72 h → mise à plat et blocage.

**Invariant 10/19, qui domine tout le reste** : le protocole gelé ne se
modifie jamais pour faire passer un critère.

---

## 7 · Pour le prochain builder

### 7.1 Les fichiers

| Chemin | Ce que c'est | À faire |
|---|---|---|
| `src/openinterests/research/machine/executor.py` | la machine à états, le journal, la réconciliation | **à reconstruire**. Lire pour les décisions, pas pour le code |
| `src/openinterests/research/machine/hl_transport.py` | le transport, la redaction du secret, la lecture du statut niché | **à reconstruire**, mais §7.2 contient ce qu'il ne faut pas redécouvrir |
| `tests/test_executor.py`, `tests/test_hl_transport.py` | 81 tests | trier selon §4 et §5 |
| `scripts/prelive_gate.py` | la porte pré-live, jamais exécutée sur le VPS | jamais jugée sur le fond : elle était dans la seconde tranche, qui n'a pas été construite |
| `scripts/probe_cloid_contract.py` | la sonde testnet du contrat d'identifiant | jamais exécutée. Le contrat reste **non vérifié** |
| `docs/machine/F1-F7-SURFACES.md` | la table des familles | **à lire avec méfiance** : c'est le document qui incarne l'invariant décrit en §2 |
| `docs/machine/MUTATION-ARTEFACT-401.json` | 13 mutations, 0 non détectée | la **méthode** est bonne et a trouvé deux trous que la relecture avait ratés. Le résultat ne vaut que pour le code rejeté |
| `docs/consult/2026-09-02-executeur-hyperliquid.md` | le dossier d'architecture soumis au siège technique | à relire avant de rechoisir une forme |

### 7.2 Ce qu'on a appris de l'exchange — CONNAISSANCE, à revérifier à établir

**À conserver, elles sont vraies indépendamment du code.**

1. **Hyperliquid répond `status: ok` au niveau de la requête même quand
   l'ordre est refusé.** Le refus réel est niché dans
   `response.data.statuses[i].error`. Lire le statut de surface fait
   revenir un ordre **rejeté** comme un succès.
2. **L'historique de funding est plafonné à 500 lignes et tronque en
   silence.** Le défaut « funding absent → zéro » a contaminé une
   campagne entière. Paginer, ne jamais mettre de valeur par défaut.
3. **`openOrders` peut rendre un ordre vivant sans identifiant
   exploitable.** Le contrat « `openOrders` rend le `cloid` d'un ordre
   placé avec » **n'a jamais été vérifié contre le vrai exchange**. Toute
   la réconciliation en dépend. C'est la première chose à prouver, sur
   testnet, avant d'écrire quoi que ce soit d'autre.
4. **L'intention s'écrit avant l'appel réseau, et le `fsync` avant
   l'envoi.** L'ordre inverse perd exactement les ordres qu'on a le plus
   besoin de retrouver.
5. **L'identifiant client est dérivé, jamais tiré au sort.** Un
   identifiant aléatoire par tentative fait de chaque panne réseau un
   doublon possible.
6. **Un renvoi d'ordre sans réconciliation préalable n'est jamais
   permis** — la déduplication côté exchange n'a jamais été prouvée.
7. **Le journal vit hors de l'arbre git.** Le VPS fait `git reset --hard`
   à chaque exécution ; un journal dans l'arbre disparaît au déploiement
   suivant, c'est-à-dire exactement quand on a besoin de savoir ce qui
   était ouvert.
8. **La porte pré-live doit tourner dans son propre clone**, jamais dans
   l'arbre des crons, et doit **prouver** qu'elle n'en a pas déplacé la
   tête. Une relecture de code ne peut pas établir ça : c'est une
   propriété d'exécution, observable seulement depuis la machine.
9. **Frais Hyperliquid vérifiés le 2026-08-31** : taker 0,045 %, maker
   0,015 %, funding horaire. Le volume `v` des bougies est en unités de
   base (`v × close ≡ dayNtlVlm`).
10. **Le plafond de relecture est de 12 fichiers.** Une livraison qui le
    dépasse n'est pas jugée du tout. Découper **avant** de pousser.

### 7.3 Les pièges de méthode, pas seulement de code

- **Une réécriture d'historique coûte un contrôle** : un `--amend` ou un
  push forcé fait sauter le contrôle en silence, et un job « sauté »
  ressemble à un job terminé.
- **Un test qui n'a jamais échoué ne prouve rien.** La correction de la
  famille F6 n'a été acceptée qu'après avoir remis l'ancien code en place
  et constaté que le nouveau test tombait.
- **La campagne de mutation trouve ce que la relecture rate.** Elle a
  révélé qu'un correctif annoncé n'avait jamais été appliqué et que les
  tests passaient par coïncidence.
- **L'environnement Python ment** : le projet déclare supporter 3.9, le
  code legacy exige 3.10, la CI tourne en 3.12 et c'est la seule version
  où la suite passe. 94 échecs et 19 erreurs de collecte en 3.9 sont
  **préexistants** — mesurés identiques sur `main` (`90d1d89`). Journalisé
  dans [#405](https://github.com/vsalamand/openinterests/pull/405).

---

## 8 · État des livraisons au moment de la clôture

| | État |
|---|---|
| #401 — l'exécuteur d'origine | ouverte, **non mergée**, marquée remplacée |
| #404 — machine à états et transport | **rejetée, ne pas merger**. Branche et historique conservés |
| seconde tranche — porte et exploitation | **jamais construite** |
| #402 — validation technique | immobile |
| #405 — journal de l'incohérence Python | immobile |
| horloges, testnet, capital réel | immobiles. Aucun ordre n'a jamais été envoyé |

*Aucun effacement. Aucune reconstruction commencée.*
