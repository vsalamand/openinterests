# Le noyau d'exécution Hyperliquid — propriétés, scénarios, tests

> **Document de livraison, non normatif.** Il décrit ce qui a été construit
> et ce qui a été mesuré. Il ne modifie ni `ROADMAP-V5.2.md`, ni
> `MACHINE-V2.md`, ni aucun résultat. Les seules sources décisionnelles
> restent la spec gelée et `PREREGISTRATIONS.jsonl`.

**2026-09-02.** Reconstruction depuis `main`, après l'arrêt de la livraison
précédente ([dossier de clôture](../history/machine/CLOTURE-EXECUTEUR-2026-09-02.md), #404
rejetée). Aucune ligne de code de #404 n'est reprise ; son dossier a servi
de **catalogue de défauts et de tests adverses**, jamais de base.

**2026-09-04, lot L3 · sonde testnet et porte pré-live — partie HORS
LIGNE.** Troisième lot du mandat MVP 0. Il se pose au-dessus de L1 et L2
sans en modifier un octet — trois modules neufs (`prelive.py`, `wiring.py`,
`probe.py`) et un contrôle d'empreintes qui rend le gel vérifiable. Les
mesures de classe C elles-mêmes exigent l'exchange : elles sont l'objet
d'une exécution externe, soumise séparément. Le plan est
[`L3-PLAN.md`](../history/machine/L3-PLAN.md), le dossier le [§10](#10--le-lot-l3--sonde-et-porte-partie-hors-ligne-2026-09-04).

**2026-09-04, lot L2 · mise à plat et coupe-circuit.** Deuxième lot du
mandat MVP 0. Il se pose AU-DESSUS du noyau vérifié, dans
`machine/safety.py` — un fichier neuf, **aucune ligne de la couche de
sûreté rejetée (#409) n'est reprise** ; ses trois constats sont des tests.
Voir le [§9](#9--le-lot-l2--mise-à-plat-et-coupe-circuit-2026-09-04).

**2026-09-03, lot L1 · identité.** Premier lot du mandat de code MVP 0
(`MACHINE-V2.md` §2quater.6). Le noyau ci-dessous est **modifié**, comme
§2ter.6.3 l'annonçait : le rapprochement passe du `cloid` à l'`oid`.
Aucune ligne de code de la couche de sûreté rejetée (#409) n'est reprise.
Ce que L1 ajoute est décrit au [§8](#8--le-lot-l1--identité-2026-09-03).

---

## Les quatre questions, d'abord

**Qu'est-ce qui vient d'être terminé ?** La **mise à plat et le
coupe-circuit**. La machine neutralise AVANT de déclarer plat : elle
bloque, inventorie depuis son journal, annule chaque ordre potentiellement
vivant, réconcilie, relit — et ne dit « plat » qu'à quatre conditions
réunies. Sur toute panne, elle reste armée.

**Qu'est-ce que cela permet — et ne permet pas ?** Permet : aborder la
sonde testnet avec une couche qui ne ment pas sur ce qu'elle tient. **Ne
permet pas** de lancer quoi que ce soit. Absents, et absents exprès : la
sonde de classe C, la porte pré-live, le runner canary. Aucune preuve ici
ne dépend d'un appel réel à Hyperliquid.

**Qu'est-ce qui bloque le premier ordre réel ?** Les deux lots suivants :
la sonde testnet de classe C et la porte pré-live (L3), puis le runner
canary (L4). Puis la décision de financement de Vincent.

**Quelle est la prochaine action concrète ?** La revue indépendante de la
PR L2. Aucun L3 avant son verdict.

---

## 1 · Les décisions appliquées

Toutes datent du 2026-09-02 et viennent de Vincent. Chacune est ici avec
l'endroit où elle vit dans le code.

| Décision | Ce qui la tient |
|---|---|
| **Cinq phases normatives**, `TARGET → SUBMITTED → PARTIAL → FILLED → RECONCILED`, et **aucune table d'arcs sans source** | Une phase ne recule jamais : chaque événement la porte AU MOINS à ce qu'il établit, et l'ordre total suffit. `execution._at_least` |
| **L'incertitude est orthogonale**, jamais terminale, jamais égale à « plat » | Une condition portée par un ordre OU par un coin entier, levée seulement par une lecture d'exchange. `UNDETERMINED` est un objet qui **refuse** de s'additionner, de se comparer et de se tester |
| **Refus et annulation sont des faits d'exchange journalisés**, pas des phases | Ils remplissent `closed` sans inventer d'étape |
| **Sortie reduce-only sur un coin indéterminé** : permise, mais taille et sens venant EXCLUSIVEMENT d'une lecture fraîche ; position exchange elle-même inconnue → aucun ordre automatique | `Executor.close_position` lit l'exchange et n'ouvre jamais notre livre |
| **« Jamais abouti »** : terminal, jamais renvoyé, et **positivement établi** par l'exchange | La réconciliation exige un historique d'exécutions LISIBLE. Sans lui, elle refuse — l'absence parmi les ordres ouverts ne prouve rien |
| **Python 3.12**, seule version vérifiée par la CI ; la déclaration de version n'est pas touchée ici | Aucun changement de `pyproject.toml`, aucune compatibilité 3.9 construite |
| **Coupe-circuit et surveillance hors de cette PR**, obligatoires dans la suivante avant tout testnet | Absents, et déclarés absents dans l'en-tête du module |
| **Protection** = un stop RÉEL qui atteint le transport, sens opposé, taille cohérente, `reduce_only`, **accusé accepté** | Prouvé sur les arguments réellement reçus par le faux SDK |

---

## 2 · Propriété → scénarios → tests

435 tests (97 de #407, adaptés là où la clé de rapprochement change ;
184 ajoutés par L1, 57 par L2, 97 par L3). Aucun ne lit une source, aucun n'assère un commentaire,
aucun ne détourne une fonction interne par son nom. Ce qui est vérifié est un effet :
des octets sur le disque, des ordres reçus par le transport, une exposition
rendue, un journal relu.

### P1 · Le préfixe durable survit à un plantage à chaque écriture

| Scénario | Test |
|---|---|
| Panne à **chaque** opération disque d'un ajout | `test_a_crash_at_any_point_of_an_append_keeps_the_durable_prefix` |
| Coupe à **chaque octet** du fichier | `test_no_prefix_of_the_bytes_makes_a_record_appear_or_vanish` |
| Panne à chaque opération **de la reprise** | `test_a_crash_during_the_recovery_never_destroys_the_only_valid_copy` |
| … et à aucun instant le préfixe n'est absent du disque | `test_a_crash_during_the_recovery_always_leaves_the_prefix_on_disk` |
| Une fin illisible fait **refuser** la relecture, pas hausser les épaules | `test_a_torn_tail_makes_the_read_refuse_instead_of_shrugging` |
| La fin illisible est gardée, pas jetée | `test_the_torn_line_is_kept_aside_and_not_thrown_away` |
| Une reprise sans rien à reprendre ne touche rien | `test_the_recovery_of_an_intact_journal_changes_nothing` |
| L'intention est **durable** avant l'appel réseau | `test_the_intention_is_durable_before_the_transport_is_called` |
| Panne à chaque opération du **tout premier** ajout, journal neuf | `test_a_crash_at_any_point_of_the_very_first_append_keeps_the_journal` |
| La création d'un journal rend durable son **entrée de répertoire** | `test_creating_a_journal_makes_its_directory_entry_durable` |
| Ajout, mise de côté et remplacement passent par la **même** garantie | `test_the_same_durability_covers_appending_setting_aside_and_replacing` |

Le harnais (`tests/crash_harness.py`) compte les opérations qui touchent
réellement le disque — **troncature à l'ouverture comprise**, par ses
**deux** chemins (`open(chemin, "w")` et `os.open(..., O_TRUNC)`), et c'est
ce point qui décide : le fichier est vidé avant le premier octet écrit. Le
dossier de clôture ne pouvait qu'établir ce défaut *par lecture* ; ici il
est reproduit.

Deux tests portent sur le harnais lui-même — une sonde qui ment sur sa
couverture rendrait toute la campagne muette :
`test_the_harness_counts_a_truncation_opened_through_os_open` et
`test_the_harness_refuses_a_campaign_that_exercised_nothing`.

### P2 · Relecture et exécution s'accordent sur chaque préfixe

| Scénario | Test |
|---|---|
| Session complète, **tous les préfixes** du journal | `test_every_prefix_of_a_session_rebuilds_to_the_state_it_had` |
| Aucun préfixe n'annule un fait qu'un préfixe plus court avait | `test_no_prefix_of_a_journal_undoes_a_fact_an_earlier_prefix_had` |
| Nouvel objet, même fichier, même état | `test_the_state_is_read_from_the_file_and_not_from_the_writer` |
| Vocabulaire fermé **aux deux bouts** | `test_an_event_the_rebuild_does_not_know_is_refused_when_written` |
| Un ordre sans intention journalisée est refusé | `test_an_order_that_appears_without_an_intention_is_refused` |

### P3 · Accepté, refusé, inconnu — trois résultats distincts

| Scénario | Test |
|---|---|
| Les trois issues de **chaque verbe** ont trois conséquences observables deux à deux différentes | `test_the_three_outcomes_of_a_verb_have_three_different_consequences` (placement, annulation, consultation) |
| Les trois issues **au transport**, sur les trois verbes | `test_a_verb_reports_three_outcomes_the_caller_can_tell_apart` |
| Un refus est un fait : il libère le coin | `test_a_refusal_by_the_exchange_is_a_fact_and_frees_the_coin` |
| Un envoi sans réponse n'est jamais « rien ne s'est passé » | `test_a_send_without_an_answer_is_never_read_as_nothing_happened` |
| **« Le contrôle n'a pas pu s'exécuter » n'est aucune des trois** | `test_a_transport_that_could_not_ask_is_none_of_the_three_outcomes`, `test_a_transport_that_could_not_ask_reports_no_outcome_at_all` |

L'oracle du premier test est la propriété elle-même : il relève la
conséquence de chaque issue et exige qu'elles diffèrent, sans coder en dur
aucune des trois. Il ne peut donc pas se contenter de confirmer un
correctif.

### P4 · L'illisible rend le coin indéterminé, jamais plat

| Scénario | Test |
|---|---|
| Ordre vivant dont l'identifiant est inconnu du journal | `test_a_live_order_whose_identifier_is_unknown_makes_the_coin_undetermined` (L1 — remplaçant nommé au §8.3) |
| L'exposition indéterminée ne se lit jamais `0` — ni par défaut, ni par arithmétique | `test_an_undetermined_exposure_can_never_be_read_as_zero` |
| Bornée au coin, et elle **se lève** | `test_the_indeterminacy_is_bounded_to_its_coin_and_lifts` |
| Ligne vivante qu'on ne sait même pas situer → rien n'est conclu | `test_a_live_row_that_cannot_even_be_attributed_to_a_coin_stops_everything` |
| Une lecture illisible n'écrit rien | `test_an_unreadable_reading_leaves_the_journal_untouched` |
| Une **taille de position** illisible rend la lecture inconnue — jamais zéro, jamais « pas de position » | `test_a_position_size_that_cannot_be_read_makes_the_reading_undetermined` |
| … et une taille lisible et nulle reste une vraie absence | `test_a_position_the_exchange_reports_as_flat_is_simply_absent` |
| Une **ligne d'ordre** non conforme rend la lecture inconnue, jamais filtrée | `test_an_order_row_that_is_not_even_a_record_makes_the_reading_undetermined` |
| Une **ligne d'exécution** illisible, de même | `test_a_fill_row_that_cannot_be_read_makes_the_reading_undetermined` |
| Réponse illisible côté noyau → inconnu, jamais refus | `test_an_answer_the_core_cannot_read_is_unknown_and_never_a_refusal` |
| Idem côté transport, sur six formes de réponse | `test_a_response_that_cannot_be_read_is_unknown_and_never_a_refusal` |
| Le refus **niché** sous un `status: ok` est vu | `test_a_refusal_hidden_under_an_ok_status_is_seen_as_a_refusal` |
| Un historique d'exécutions à son plafond ne prouve l'absence de rien | `test_a_fill_history_at_its_cap_proves_the_absence_of_nothing` |

### P5 · Aucun ordre neuf sur un coin indéterminé

| Scénario | Test |
|---|---|
| Ouverture et protection : **aucun ordre ne part** (compteur du transport) | `test_no_new_exposure_reaches_the_transport_on_an_undetermined_coin` |
| Le garde **seul en scène** : plus rien en vol, seul l'indéterminé peut refuser | `test_nothing_new_goes_out_on_an_undetermined_coin_with_nothing_in_flight` |
| La sortie est dimensionnée par la lecture fraîche, pas par notre livre | `test_an_exit_on_an_undetermined_coin_is_sized_only_by_a_fresh_reading` |
| Position exchange elle-même inexploitable → aucun ordre automatique | `test_no_automatic_exit_when_the_exchange_position_is_itself_unknown` |

### P6 · L'aller-retour rend zéro, en long comme en short

| Scénario | Test |
|---|---|
| Ouvrir, protéger, clôturer en reduce-only, réconcilier | `test_open_protect_close_and_reconcile_leaves_no_exposure` (long et short) |
| Le stop atteint le transport face à la position | `test_a_protection_reaches_the_transport_facing_the_position` (long et short) |
| Un stop refusé laisse l'alerte allumée | `test_a_protection_the_exchange_refuses_leaves_the_alarm_on` |
| Un stop d'une position soldée ne protège pas la suivante | `test_a_stop_from_a_closed_position_does_not_protect_the_next_one` |
| Réconcilier deux fois dit la même chose | `test_reconciling_twice_says_the_same_thing` |
| Un désaccord avec l'exchange rend le coin indéterminé | `test_a_book_that_disagrees_with_the_exchange_becomes_undetermined` |
| Le sens et `reduce_only` atteignent le SDK | `test_the_order_reaches_the_sdk_with_its_side_size_and_identifier`, `test_a_stop_reaches_the_sdk_as_a_reducing_trigger_on_the_given_side` |

Le désaccord ne se tranche pas en faveur de l'un des deux : il rend le coin
indéterminé, et le garde de P5 fait le reste. Un mécanisme au lieu de deux.

### P7 · Une exécution partielle reste une position

| Scénario | Test |
|---|---|
| Partiel, puis annulation, puis clôture — long et short | `test_a_partial_fill_then_a_cancel_is_still_a_real_position` |
| Les exécutions s'accumulent jusqu'au total | `test_partial_fills_accumulate_until_the_order_is_whole` |

### P8 · Un accusé perdu ne double jamais

| Scénario | Test |
|---|---|
| **Panne à chaque écriture, puis redémarrage et nouvelle demande** : au plus un ordre part | `test_no_crash_and_restart_can_make_the_same_order_go_out_twice` |
| Un accusé perdu ne produit pas de second ordre | `test_a_lost_acknowledgement_never_produces_a_second_order` |
| L'identifiant est dérivé | `test_the_client_identifier_is_derived_so_a_retry_is_the_same_order` |
| Un ordre que l'exchange a POSITIVEMENT rejeté n'est plus renvoyé ; la frontière suivante reste ouverte | `test_an_order_the_exchange_positively_rejected_is_never_sent_again` (L1 — remplaçant nommé au §8.3) |
| Et ce fait ne se déduit pas des seuls ordres ouverts | `test_never_landed_is_not_concluded_from_the_open_orders_alone` |

La campagne de panne d'un envoi couvre cinq points, et le relevé montre le
prix de la décision plutôt que de le taire :

| Point de panne | Ordres partis avant | Après redémarrage | Total |
|---|---|---|---|
| 0 — avant l'écriture de l'intention | 0 | 1 | **1** |
| 1 — intention écrite, pas encore sur disque | 0 | 0 | **0** |
| 2 à 4 — après l'envoi | 1 | 0 | **1** |

Le point 1 est une **entrée manquée** : l'intention est journalisée, l'ordre
n'est jamais parti, et il n'est pas repris à cette frontière. C'est le coût
assumé de « jamais de renvoi sans réconciliation » — le prix de l'autre
choix étant un ordre que personne n'a voulu.

---

## 3 · La manche adverse contre la livraison rejetée

**Méthode.** Les tests ont été écrits, puis exécutés contre les modules
conservés de #404 (`43744e1`), via un adaptateur jetable qui présente le
port de la reconstruction au-dessus de leur API. L'adaptateur ne répare
rien : là où #404 n'a pas d'équivalent, il ne fabrique rien. Il vit hors du
dépôt et n'a jamais été committé.

**Résultat : 40 rouges, 36 verts.**

Les verts comptent autant que les rouges : ils établissent que ces tests ne
sont pas rouges par construction. #404 avait raison sur l'ajout durable, le
livre de positions après aller-retour, le renvoi fermé, le statut niché, le
secret et le réseau déclaré.

Les rouges tombent là où le dossier de clôture les annonce, et à quelques
endroits qu'il ne nommait pas :

| Ce qui tombe | Ce que ça établit |
|---|---|
| Les deux tests de panne pendant la reprise | **§3.1 reproduit** — au point de panne 3, le journal rend 0 ligne au lieu de 3. Le dossier ne pouvait l'établir que par lecture |
| Les trois issues de l'annulation et de la consultation | **§3.3 reproduit** — un refus métier déterministe et une coupure réseau sortent par le même signal |
| Six formes de réponse illisible, au transport comme au noyau | **Constat neuf** : #404 range l'illisible dans « refusé », ce qui libère un coin dont on ne sait rien |
| L'événement inconnu à la relecture | **Constat neuf** : le vocabulaire est fermé à l'écriture et ouvert à la relecture |
| L'historique d'exécutions | **Conséquence de la décision 3** : #404 avait retiré `fills()`, donc rien n'y est jamais positivement établi |
| La sortie sur coin indéterminé, l'exposition indéterminée lisible comme un nombre, la protection périmée | Divergences de décision, écrites plutôt que tues |

**Ce que cette manche ne prouve pas.** Que #404 était globalement faux —
elle mesure ces propriétés-là, sur cet adaptateur-là. Et un vert n'est
jamais une licence de reprendre du code.

---

## 4 · La campagne de pannes et de mutations

**134 mutations, 0 survivante** (22 de #407 telles quelles, 1 re-clée du `cloid` vers l'`oid`, 35 ajoutées par L1, 19 par L2, 57 par L3 — dont 12 pour les quatre objections de la première revue de L3-1, §10.8, 8 pour les deux constats de la seconde et 8 pour les constats du gate QA, §10.9). Rejouable
en une commande :

```
python scripts/mutate_execution.py          # rejoue et réécrit l'artefact
python scripts/mutate_execution.py --check  # vérifie que les ancres tiennent
```

Chaque mutation rejoue un défaut qui a réellement existé — jamais une
invention destinée à faire du volume. Le résultat vit dans
[`MUTATION-EXECUTION.json`](MUTATION-EXECUTION.json), mais **le harnais est
l'artefact** : un chiffre qu'on ne peut pas refaire ne vaut que pour le code
sur lequel il a été mesuré, et il vieillit sans le dire. C'est pourquoi
`test_the_mutation_campaign_still_applies_to_this_code` tourne dans la suite
ordinaire : il vérifie que chaque mutation s'applique encore exactement une
fois au code d'aujourd'hui, sans rejouer vingt suites.

**La première campagne a laissé trois survivantes, et elles ont appris
quelque chose** — c'est la raison d'être de l'exercice :

| Survivante | Ce qu'elle a révélé |
|---|---|
| « une ligne illisible est sautée au lieu d'être refusée » | Sauter et mettre de côté rendent les **mêmes lignes** : il manquait le test qui exige un REFUS, seul moment où quelqu'un apprend qu'il faut réconcilier |
| « une réponse illisible devient un REFUS » | Aucun test ne faisait rendre au transport autre chose que les trois issues : le noyau n'était pas éprouvé sur une réponse hors contrat |
| « le garde du coin indéterminé saute » | **Le test passait pour la mauvaise raison** : un ordre encore en vol le faisait refuser de toute façon. C'était le test qui était faible, pas le code |

Les trois tests manquants ont été ajoutés, et la campagne est repassée à
zéro survivante.

**Trois** gardes empêchent l'artefact de vieillir en silence, et **aucun
des trois ne remplace l'exécution de la campagne** :
`test_the_mutation_campaign_still_applies_to_this_code` vérifie que chaque
ancre s'applique encore, et
`test_the_mutation_artefact_was_measured_on_this_exact_code` recalcule
l'empreinte des fichiers mesurés et exige qu'elle corresponde à
`measured_on`, et `test_every_mutated_file_is_a_measured_file` exige que
l'ensemble mesuré soit **exactement** l'ensemble muté. Toute modification
d'un fichier de production ciblé par la campagne force donc une
régénération explicite.

---

## 4bis · Le passage QA du 2026-09-02, et ce qu'il a changé

Premier passage : **CI verte, contrôle QA BLOCK** sur le commit `2d21a31`
(5 morceaux sur 8 en PASS). **Six constats distincts** dans trois morceaux
bloquants — cinq causes racines, les deux constats du morceau 4 visant le
même manque sous deux angles. Tous valides, aucun contesté.

| Constat | Correction |
|---|---|
| `Journal.append()` ne `fsync` jamais le répertoire à la **création** du fichier — un plantage après le tout premier ajout peut faire disparaître le journal entier | `write_durably` rend durable l'entrée de répertoire quand le fichier vient d'être créé, et `_make_directory` fait de même pour chaque répertoire créé |
| La même vérité est tenue à la reprise et pas à l'ajout, alors que l'ajout tourne à chaque ordre | **Une seule primitive** couvre désormais ajout, mise de côté et remplacement |
| `_positions()` traite un `szi` **illisible** comme un `szi` nul : une position ouverte disparaît du snapshot | `_size` refuse ce qui ne se lit pas, `NaN` et infinis compris ; la lecture entière devient inconnue |
| `snapshot()` filtre en silence une ligne d'ordre non conforme | Une ligne illisible rend la lecture inconnue, dans les **trois** listes |
| Le harnais ne compte pas la troncature par `os.O_TRUNC` | Comptée, et étiquetée ; les `fsync` distinguent fichier et répertoire |
| `test_a_crash_during_the_recovery_always_leaves_the_prefix_on_disk` n'a pas la garde « au moins deux points de panne » de ses tests frères | La garde vit maintenant dans **`every_crash_point`**, où on ne peut pas l'oublier — et un test l'exerce |

Le dernier est le plus instructif : **la campagne de mutations ne pouvait
pas l'attraper**, parce qu'un test qui ne vérifie rien ne devient pas rouge
quand le code devient faux. Une campagne mesure la sensibilité des tests au
code ; elle ne mesure pas qu'un test tourne. C'est une limite du procédé, et
le contrôle QA l'a couverte.

Constat non bloquant décliné, et pourquoi : faire rejouer les mutations
d'argent dans une CI planifiée demande un workflow, hors du périmètre de
cette tranche. Nommé ici, à porter dans la livraison suivante.

---

## 5 · Ce que cette livraison n'est pas

**Un exécuteur terminé.** Absents, et absents exprès : le coupe-circuit, la
surveillance, la porte pré-live, la sonde du contrat d'identifiant, les
workflows VPS. La décision du 2026-09-02 les rend **obligatoires dans la
livraison immédiatement suivante, avant tout testnet**.

Aucun testnet, aucun mainnet, aucun ordre. Aucun résultat corrigé, aucune
horloge, aucune proposition R4, aucun résultat de la Stratégie
Positionnement.

---

## 6 · Les limites déclarées

1. **Le harnais modèle la mort du processus, pas la perte
   d'alimentation** : les octets déjà remis au noyau sont supposés
   atteindre le disque. Il ne peut donc pas simuler une entrée de
   répertoire perdue ; la garantie correspondante est tenue par
   l'observation du `fsync(répertoire)`, pas par une panne provoquée. C'est le modèle FAVORABLE au code testé — une
   implémentation qui échoue ici échoue a fortiori sous une panne plus
   dure. La présence du `fsync` est tenue séparément, par l'observation de
   l'ordre des opérations avant l'appel réseau.
2. **Le contrat sur l'identifiant des ordres ouverts reste non vérifié**
   contre le vrai exchange. L1 l'a rendu conforme au texte gelé — le
   rapprochement se fait par `oid`, jamais par `cloid` — mais **aucune
   preuve de cette livraison ne dépend d'un appel réel à Hyperliquid** :
   la vérification est la sonde de classe C du lot L3.
3. **L'historique d'exécutions est plafonné** et tronque en silence. À son
   plafond, le transport rend `None` et le noyau refuse de conclure. Le
   plafond exact est une valeur d'API, à revérifier : elle bouge.
4. **La déduplication côté exchange n'est pas utilisée.** Le renvoi est
   fermé par le journal, pas par une propriété d'Hyperliquid que personne
   n'a mesurée.
5. **Python.** Le noyau vise 3.12, seule version que la CI vérifie.
   L'incohérence de la déclaration `>=3.9` est journalisée séparément
   ([#405](https://github.com/vsalamand/openinterests/pull/405)) et n'est
   pas corrigée ici.
6. **Une protection reste posée chez l'exchange après une mise à plat**
   tant qu'une réconciliation ne l'a pas close. Le risque est borné par le
   `reduce_only` : un stop déclenché sans position ne réduit rien, donc
   n'ouvre rien. Annuler la protection avant de solder appartient à la
   livraison suivante, avec le coupe-circuit.
7. **Le journal vit hors de l'arbre git.** Son chemin est un argument
   obligatoire, sans valeur par défaut : le VPS fait `git reset --hard` à
   chaque exécution, et un journal dans l'arbre disparaîtrait au
   déploiement suivant — exactement quand on a besoin de savoir ce qui
   était ouvert.

---

## 7 · Patrimoine technique

`BRIQUES.md` a été consulté avant d'écrire une ligne, comme la règle de
conservation l'exige. Ligne 28 : « **Moteur d'ordres LIVE — N'EXISTE
PAS** » — c'est donc du neuf.

**Une correction à porter dans `BRIQUES.md` :** la ligne 32 annonce le hash
append-only des cartes (`src/openinterests/cards/journal.py`) comme
« réutilisable pour tout journal d'ordres futur ». Il ne l'est pas pour la
propriété 1 : il écrit sans `fsync`, sans remplacement atomique, et il
**saute silencieusement** une ligne tronquée. `machine/appendonly.py` porte
une bonne garantie — l'ajout ne peut pas rendre la source invalide — mais
aucune durabilité. Aucun des deux ne convient ; les deux ont été lus avant
d'écrire.

---

## 8 · Le lot L1 · identité (2026-09-03)

**Incertitude réduite** : le contrat d'identité des ordres Hyperliquid
(`MACHINE-V2.md` §2ter.2–2ter.4) est-il implémentable **hors ligne** et
**fail-closed** sans casser P1–P8 ? **Métrique protégée** : la 6 —
délai jusqu'au premier vrai fill de la machine (§1.0bis).

### 8.1 Ce qui change, en une phrase

**L'identité du fait d'exchange est l'`oid`, pas le `cloid`.** #407
rapprochait les ordres ouverts et les exécutions par le `cloid` — un
contrat que la documentation d'Hyperliquid n'établit nulle part
(§2ter.3.1, classe D). Le `cloid` reste l'identité de l'**intention**, et
il ne sert plus qu'à retrouver l'`oid` quand l'accusé s'est perdu.

| Clause gelée | Ce qui la tient dans le code |
|---|---|
| §2ter.2.2 — l'accusé porte l'`oid`, écrit durablement avant l'envoi suivant | `Executor._send` exige un `oid` exploitable ; sans lui l'issue est INCONNUE et rien n'est accusé. La ligne `ack` porte `{cloid, oid}` |
| §2ter.2.3 — accusé perdu → `orderStatus(cloid)` | `Executor.order_status` / `HyperliquidTransport.order_status`. L'association apprise est ÉCRITE, donc relue du fichier au redémarrage |
| §2ter.2.4 — `unknownOid` reste INDÉTERMINÉ | `STATUS_ABSENT` n'est pas dans `TERMINAL_STATUS` : ni règle, ni délai, ni répétition n'en font une absence |
| §2ter.3.1–3.2 — ordres ouverts et exécutions rapprochés par `oid` | `_open_rows`, `_fills`, `Executor.reconcile` (annuaire `by_oid` reconstruit du journal seul) |
| §2ter.3.3 — `oid` inconnu du journal → coin INDÉTERMINÉ | `reconcile` ; #407 laissait tomber ces lignes en silence |
| §2ter.3.4 — ligne sans `oid` lisible → lecture ENTIÈRE inutilisable | `_identity` (transport) et `Executor._row_key` (noyau) |
| §2ter.4.1 — un statut terminal ne prouve pas zéro fill | La libération exige les exécutions par `oid` ET la position, lues dans la même opération ; le désaccord rend le coin indéterminé |
| §2ter.4.2 — seul un rejet positif établit la non-exécution | **L'inférence « absent des ordres ouverts donc jamais abouti » de #407 est retirée** |
| §2ter.4.3 — taxonomie officielle, fermée, `UNKNOWN` par défaut | `STATUS_CLASSES` (30 statuts) et `classify_status` |
| §2ter.2.6 *(c)* — `cancelByCloid` aux trois issues | `Executor.cancel_order`, conservé de #407 ; **la forme positive est propre à chaque verbe** — un envoi exige `resting {oid}` ou `filled {oid, …}`, une annulation exige exactement `statuses: ["success"]`, une fois. Tout le reste est INCONNU |

### 8.2 Ce que L1 n'est pas

Ni le protocole de mise à plat §2ter.2.6 *(a)–(g)*, ni le coupe-circuit, ni
la surveillance, ni la porte pré-live, ni le runner canary, ni la moindre
sonde testnet : **L2, L3 et L4**. `close_position` reste celui de #407 et
sera supersédé par L2.

### 8.3 Les trois tests remplacés, et pourquoi

Aucun autre test de #407 n'est retiré ; les autres sont **adaptés dans leur
mise en scène** (la doublure d'exchange rend maintenant des `oid` et répond
aux consultations), jamais dans ce qu'ils assèrent.

| Retiré | Remplaçant | Raison |
|---|---|---|
| `test_an_order_the_exchange_says_never_landed_is_never_sent_again` | `test_an_order_the_exchange_positively_rejected_is_never_sent_again` + `test_an_absence_from_the_open_orders_never_establishes_never_landed` | Le test établissait « jamais abouti » par une ABSENCE. §2ter.4.2 ferme ce chemin : seul un rejet positif l'établit. La propriété (terminal ⇒ jamais renvoyé, frontière suivante ouverte) est inchangée ; l'ancien chemin est lui-même devenu un test |
| `test_a_live_order_without_a_usable_identifier_makes_the_coin_undetermined` | `test_a_live_order_whose_identifier_is_unknown_makes_the_coin_undetermined` + `test_an_open_row_without_a_readable_identifier_makes_the_reading_unusable` | §2ter sépare en deux le cas unique de #407 : `oid` lisible mais inconnu → coin indéterminé (3.3) ; `oid` illisible → lecture entière inutilisable (3.4). Le contrat ferme **plus** fort, pas moins |
| `test_a_live_order_without_an_identifier_survives_into_the_snapshot` | `test_a_live_order_without_an_identifier_makes_the_reading_unusable` | Même raison, côté transport : #407 devait accepter une ligne sans `cloid` faute de contrat documenté ; `openOrders` rend toujours l'`oid`, donc son absence est une réponse malformée |

### 8.4 Les trois défauts trouvés par la revue, et ce qui les ferme

La première soumission (`696cbd3`) a été bloquée par la revue indépendante
sur une seule famille : **une réponse qu'on ne sait pas lire redevenait un
fait certain**. Les trois constats étaient valides, chacun a sa
reproduction rouge, et la campagne de mutations a été étendue à chacun.

| Constat | Ce qui le ferme |
|---|---|
| Le décodeur commun acceptait comme succès d'ANNULATION une liste vide, un enregistrement creux, plusieurs `"success"` ou la forme d'un ENVOI — et `cancel_order` journalisait alors `cancelled` | La forme positive est désormais propre à chaque verbe, et il en faut **exactement une** : `order` exige `resting {oid}` **ou** `filled {oid, …}` (jamais les deux, jamais aucune) ; `cancel` exige la chaîne `"success"`. Le refus niché se lit toujours sous les deux |
| `clearinghouseState={}` était lu comme une position plate, et les lignes d'ordres ou d'exécutions passaient sans coin | `assetPositions` doit être une **liste** — le défaut jumeau de « funding absent donc zéro » —, et chaque ligne doit porter un coin exploitable, à l'endroit même où l'`oid` est exigé |
| `reconcile()` pouvait rendre `undetermined_coins=[]` alors que le journal relu gardait l'exposition `UNDETERMINED` — accusé perdu retrouvé, ordre partiel encore ouvert, lecture concordante | Ce qui est rendu est une **lecture du journal**, plus un compte tenu à côté. Le journal est l'état ; le rapport en est une vue |

Le troisième laisse une conséquence assumée et déclarée : un ordre dont
l'accusé s'est perdu garde son indétermination **jusqu'à un statut terminal
réconcilié**. Le coin reste donc fermé à `protect()` entre-temps. C'est le
sens fermé, et la re-protection après réconciliation est écrite en
§2ter.4.3 — donc L2.

### 8.4bis Le second tour de revue — trois variantes de la même famille

Le tour précédent avait fermé la porte ; il restait trois fenêtres, toutes
sur la même **frontière de validation**, et chacune produisait un fait
certain à partir d'une valeur qu'on ne sait pas lire.

| Constat | Ce que ça coûtait | Ce qui le ferme |
|---|---|---|
| `{"status":"wat","response":{}}` valait un REFUS | Un refus LIBÈRE le coin et autorise une entrée nouvelle — sur un ordre qui a très bien pu partir. §2ter.4.2 ne connaît qu'une forme de rejet positif à l'envoi : `statuses[i].error` **sans `oid`** | Toute enveloppe que l'exchange n'appelle pas `ok` vaut `UNKNOWN`. Et une erreur nichée qui porte quand même une identité d'exchange décrit un ordre qui a EXISTÉ : ambiguë, donc `UNKNOWN` |
| Un `filled` sans `totalSz`, à `"0"` ou à `"-1"` était accepté | Absent ou nul, l'exécution devient invisible : position ouverte, exposition affichée à zéro. **Négatif, il INVERSE l'exposition** — une ouverture longue de 1 s'inscrit comme un short de 1 dans le journal | `filled {oid, totalSz, avgPx}` exige une quantité exploitable — finie et strictement positive. Le noyau ne fait pas confiance à son port : `read_quantity` refuse la même chose à l'entrée du journal, et une taille NÉGATIVE dans un ordre ouvert ou une exécution rend la lecture inutilisable |
| Une position portant `coin=123` ou `coin=True` était acceptée | `123` et `True` sont « vrais » au sens de Python et ne nomment aucun instrument. La sortie cherche BTC, ne trouve rien, et conclut « il n'y a rien » sur un compte qui porte une position | Une position doit porter un NOM. La lecture des positions est validée **une seule fois**, à la frontière (`_read_exchange`) : la sortie, la dérive et la réconciliation lisent toutes des lignes déjà éprouvées, au lieu de refaire chacune sa vérification |

**Ce que la campagne a appris, cette fois encore.** Deux survivantes. La
première était une mutation MAL ÉCRITE : elle faisait retomber la fonction
au lieu de rejouer le défaut réel (« redevient un REFUS »), et rendait donc
le même verdict que le code correct — une mutation qui ne reproduit pas un
défaut ne mesure rien. La seconde était un test qui avait CESSÉ de
discriminer : le nouveau contrôle de `totalSz` masquait la mutation sur le
garde de forme, et il a fallu un accusé dont les deux formes sont complètes
pour que seul ce garde puisse le refuser.

**Et une erreur de ma part, rattrapée par la campagne :** une chirurgie de
texte trop large sur `mutate_execution.py` avait supprimé **onze**
mutations de #407 (P4 à P8). Le compte total, comparé à celui de `main`,
l'a montré ; elles sont restaurées, et le seul écart restant avec #407 est
la mutation re-clée du `cloid` vers l'`oid`.

### 8.4ter Le dernier constat — l'identité se cherche partout

`statuses:[{"error":"refused","oid":7}]` restait classé REJECTED, donc
`closed="rejected"` et coin libéré. Le garde ajouté au tour précédent ne
cherchait l'identité que dans les formes `resting` et `filled`, jamais à la
RACINE de l'enregistrement. §2ter.4.2 dit « `statuses[i].error` **sans
`oid`** » — sans dire où le chercher.

Un `oid` exploitable **où qu'il soit** dans le statut rend désormais l'issue
`UNKNOWN` (`_names_an_order`), et la forme documentée sans identité reste le
rejet positif qu'elle doit être. Trois tests : le parseur sur les quatre
places possibles, l'effet dans le journal (`closed` jamais écrit, coin
fermé à la frontière suivante), et la garantie que le vrai refus continue
de libérer le coin. Deux mutations : le garde entier, et le seul contrôle
de la racine.

Une garantie cherchée à un endroit et pas à l'autre — c'est la troisième
fois dans cette livraison, sous trois formes différentes.

### 8.4quater Le gate QA — un constat, et il visait juste

Le gate a rendu **BLOCK** (6 morceaux sur 7 en PASS) sur un constat `[Q6]`
dans `execution.py` : la même question — *est-ce une quantité ?* — était
tranchée par **deux critères différents dans le même fichier**.
`read_quantity` refuse zéro à l'accusé (« zéro ne dimensionne rien ») ;
`_row_key`, qui filtre les lignes `openOrders` et `userFills`, le laissait
passer par une clause `and got != 0`. Une exécution de taille nulle
traversait donc la réconciliation sans refus ni alerte.

C'est **exactement** la classe de défaut que cette livraison a fermée trois
fois dans le code de l'exchange — une garantie tenue sur une surface et pas
sur sa jumelle — et elle valait aussi contre moi. Une seule règle désormais,
et c'est `read_quantity` : dans le noyau (`_row_key`) comme dans le
transport (`_quantity`). Les positions, elles, restent SIGNÉES, et une
taille lisible et nulle y demeure une vraie absence : ce sont deux
questions différentes, et elles ont deux fonctions différentes.

Deux tests, dont l'un mesure l'effet dans la réconciliation, et une
mutation qui rejoue la clause exacte (`and got != 0`).

**Second tour du gate, même famille, et il visait juste encore.** « Est-ce
une quantité ? » se posait par **deux chemins de conversion** dans
`hl_transport.py` : un `float()` brut à l'accusé, `_size()` à la lecture.
Le gate a nommé le risque et son exemple — « une protection ajoutée à
`_size`, contre les booléens comme pour `coin=True`, que `float()` n'a
pas ». L'exemple était un vrai trou : `float(True)` vaut `1.0`, donc un
`szi`, un `sz` ou un `totalSz` booléen entrait dans le livre comme une
position d'une unité, sur les trois chemins. `_size` refuse désormais les
booléens, et l'accusé passe par la MÊME fonction que toute autre taille du
fichier (`_quantity`).

Le second point du gate était structurel : deux chemins qui ne divergeaient
pas encore. Il n'y avait donc rien à rendre rouge — jusqu'à ce que le refus
des booléens les fasse diverger. C'est ce qui rend la mutation
correspondante détectable, et c'est pourquoi la propriété est épinglée par
un test de cohérence (`test_one_question_gets_one_answer_across_the_transport`)
plutôt que par une assertion sur l'implémentation.

Constat `[Q6]` non bloquant, accepté tel quel par le gate : la table des
statuts est recopiée à la main dans le test en plus de vivre dans le code,
donc une erreur de transcription identique aux deux endroits ne serait pas
vue. Le fichier le reconnaît explicitement — surface jumelle **assumée**,
pas accidentelle.

### 8.5 Une limite que L1 ne ferme pas, et qui appartient à L2

Une lecture rendue **inutilisable** (§2ter.3.4) ne fait rien écrire — c'est
la règle « toute la lecture est validée avant qu'une seule ligne soit
écrite ». Elle ne pose donc **aucun blocage durable** sur un coin qui ne
porte encore aucune intention journalisée. Rien n'est conclu et rien n'est
libéré, mais rien n'est armé non plus : la parade est le coupe-circuit de
L2, dont la règle est « absent / illisible / tronqué = armé ». C'est écrit
ici pour que personne ne le découvre dans un diff.

Deux autres faits restent à mesurer en L3, et **aucune preuve de cette
livraison n'en dépend** : que `orderStatus(cloid)` retrouve réellement un
ordre bout en bout (classe C1), et le délai d'indexation qui décide de
l'**opérabilité** du chemin « accusé perdu » (classe C3). `liquidatedCanceled`
laisse ici le coin indéterminé ; son escalade en mise à plat + BLOCK est
la règle de L2.

---

## 9 · Le lot L2 · mise à plat et coupe-circuit (2026-09-04)

**Incertitude réduite** : la machine peut-elle **neutraliser avant de
déclarer plat**, et rester armée sur toute panne ? **Métrique protégée** :
la **7** — le coût réel d'acceptation, consolidé (§1.0bis).

### 9.1 La question n'est pas « la position est-elle nulle ? »

C'est **« existe-t-il encore une intention non reduce-only capable de créer
une position ? »**. Le contre-exemple de §2ter.2.6 le montre en cinq temps :
intention écrite, ordre accepté, accusé perdu, `orderStatus` rend
`unknownOid`, position lue nulle, sortie reduce-only qui ne fait rien —
puis l'ordre d'ouverture toujours vivant se remplit. Une position existe
alors que la machine se croit plate ET bloquée.

D'où l'ordre, et il ne se réarrange pas : **bloquer, inventorier,
neutraliser, réconcilier, relire**.

| Clause gelée | Ce qui la tient |
|---|---|
| *(a)* l'armement précède tout | `Safety.arm` écrit `block` durablement ; le garde vit à l'UNIQUE porte d'envoi (`Executor._send`), avant que rien soit journalisé — armé, aucune intention non reduce-only ne part, sur **tous** les coins |
| *(b)* inventaire depuis le journal | `Safety.inventory` : toute intention non reduce-only dont l'issue n'est pas **positivement terminale ET réconciliée**. Jamais `openOrders` seul (classe D) |
| *(c)* neutralisation | `cancelByCloid` sur chacun ; **aucune réponse ne libère l'ordre** — ni le `success`, ni l'erreur documentée qui couvre trois faits contraires, ni l'absence de réponse. Seule la trace « on a essayé » est écrite (`neutralise`) |
| *(d)* réconcilier APRÈS | la lecture qui conclut vient après les annulations — l'oracle des tests est la SUITE des verbes reçus par le transport |
| *(e)* sortie dimensionnée par la lecture de *(d)* | `close_position`, dont l'identité porte l'instant du `block` : une intention de sortie par coin et par épisode, jamais renvoyée (P8) |
| *(f)* quatre conditions | aucun ordre potentiellement vivant, aucun coin indéterminé, lecture exploitable, position relue nulle partout — sinon **INDÉTERMINÉ, BLOCK maintenu**, publié comme tel |
| *(g)* concurrence | un fill arrivé pendant l'annulation est un fait d'exchange lu en *(d)* ; `scheduleCancel` n'est **jamais** appelé — ni supposé disponible, ni supposé suffisant |

### 9.2 Une modification de #407, nommée avec sa raison

`Executor.cancel_order` n'écrit plus `closed: cancelled` quand l'exchange
accepte l'annulation. §2ter.2.6 *(c)* dit que ce `success` est **un accusé
à réconcilier**, qui ne prouve ni annulation, ni absence, ni fill — une
annulation peut suivre une exécution partielle. En écrivant un sort, #407
sortait l'ordre du vol et **libérait son coin** sur la foi d'une réponse qui
n'établit rien. Le sort se lit désormais en réconciliation, par
`orderStatus` et par les fills rapprochés par `oid`.

P3 reste verte : les trois issues d'une annulation restent observablement
distinctes, par ce que l'appelant reçoit et par ce que la frontière suivante
autorise.

Conséquence à connaître : la propriété P7 « un ordre clos garde la quantité
qu'il a exécutée » n'avait plus de chemin d'exécution — un ordre clos ne
porte plus de fills, puisque les deux seuls `closed` restants sont des
rejets positifs. La campagne de mutations l'a vu (la mutation P7 est passée
survivante). La propriété est vraie et vaut d'être tenue : elle est
désormais épinglée **dans la relecture du journal**
(`test_a_closed_order_keeps_the_quantity_it_executed`), là où elle vit.

### 9.3 Le coupe-circuit et la surveillance minimale

- **ARMÉ PAR DÉFAUT.** Absent, vide, illisible, tronqué : armé. C'est le
  **désarmement** qui est un fait positif — une machine qui n'a jamais rien
  journalisé n'a jamais rien désarmé non plus. L'armement n'a donc rien à
  écrire au démarrage : une ligne à écrire au lancement serait elle-même
  une fenêtre, entre le démarrage du processus et son `fsync`.
- **Battement** : un fichier durable à côté du journal, pas dedans. Le
  vocabulaire du journal est fermé aux deux bouts et porte des faits
  d'ordres ; y verser un battement par cadence noierait les intentions.
  Jamais battu, illisible ou plus vieux qu'une cadence : **périmé**.
- **Protection non positivement établie au-delà d'une cadence → flat +
  BLOCK.** On sort plutôt que de rester exposé sans stop. Un stop listé
  parmi les ordres ouverts ne suffit pas : c'est un fait de classe B, et
  seul `orderStatus` rendant `open` établit qu'il vit.

### 9.4 Les trois constats de #409, en tests

| Constat | Ce qui le tient |
|---|---|
| un coin absent des positions LUES → refus, jamais « plat » | `Safety.exposure_of` rend `UNDETERMINED` pour un coin absent ; confronté au livre, c'est le livre qui tranche |
| un ordre absent de la relecture → protégé par défaut | un ordre vivant qu'on ne sait rattacher à aucune intention ne se neutralise pas (on n'a pas son `cloid`) : le coin reste indéterminé et `flat` est impossible |
| **un seul prédicat « est un stop »** | `execution.is_a_stop`, dans le noyau, partagé par le transport, la relecture et la sûreté. Il y en avait trois avant ce lot |

### 9.5 Les six frontières, sous panne

`tests/test_flat_frontiers.py` rejoue F1 à F6 (§2quater.2.8) en tuant le
processus à chaque opération disque. L'invariant est unique et il tient
pour chacune : au redémarrage la fin illisible est mise de côté, le
coupe-circuit est armé avant toute action, et `flat` n'est déclaré **que**
si l'exchange ne montre plus rien et qu'aucune intention non reduce-only ne
reste potentiellement vivante. Sinon : BLOCK maintenu.

Une garde interdit la campagne à vide : si aucun point de panne n'a laissé
partir l'ordre, la frontière n'est pas exercée et le test échoue.

### 9.5bis Un défaut trouvé en me relisant, et il était fail-open

La mise à plat relisait l'exchange par un chemin propre — la réponse BRUTE
du transport — à côté de la validation du noyau. La lecture sur laquelle le
verdict *(f)* se prononce n'était donc pas validée : une position rangée
sous un nom qui n'en est pas un et de taille nulle ne déclenchait aucune
alarme et laissait déclarer « plat ».

C'est la classe de défaut que le gate QA a punie deux fois sur L1 — la même
vérité tenue sur une surface et pas sur sa jumelle — et je l'avais
reproduite. Une seule fonction répond désormais à « cette lecture est-elle
exploitable ? » : `Executor.reading()`, et la réconciliation, la sortie, la
dérive et la sûreté y passent toutes. Les deux contrôles de type devenus
redondants dans `safety.py` ont été retirés plutôt que laissés en doublon.

Le test est `test_the_flat_protocol_never_concludes_on_an_unvalidated_reading`,
et il corrompt **la seule lecture qui décide** — corrompre plus tôt ferait
refuser la réconciliation, et le test passerait sans mesurer la règle visée.

### 9.5ter Les deux constats de la revue de L2

| Constat | Reproduction | Ce qui le ferme |
|---|---|---|
| **Le coupe-circuit n'était pas armé par défaut.** Sur un journal absent ou vide, `armed()` rendait `False` et une ouverture atteignait effectivement le transport. Un test encodait ce comportement, en contradiction directe avec la spec gelée | `journal ABSENT → armed = False`, ouverture reçue par le transport | `blocked` vaut **`True`** par défaut dans la relecture ; seul un `unblock` journalisé le lève. Le test contradictoire est **remplacé** par `test_a_machine_that_never_disarmed_is_armed` (+ l'effet : `test_no_opening_reaches_the_transport_before_an_explicit_disarm`). Les doublures des autres suites mettent désormais la machine en service **explicitement** — le geste est visible, comme il l'est en production |
| **« flat » pouvait être déclaré avec un `oid` reduce-only vivant.** `_verdict` réutilisait l'inventaire de neutralisation — qui ignore légitimement les reduce-only — pour conclure qu'aucune intention n'était en vol | ouverture et sortie terminales, position exchange nulle, stop reduce-only encore `open` et `SUBMITTED` → `flat = True` | Deux questions, deux fonctions : `inventory()` dit ce qu'il faut **neutraliser** ; `outstanding()` contrôle que **chaque `oid` connu, reduce-only compris**, est terminal et réconcilié. Tant qu'il en reste un, l'état est INDÉTERMINÉ et le coupe-circuit armé — on n'invente aucune terminalité |

Conséquence assumée du second : une mise à plat se termine en INDÉTERMINÉ +
BLOCK tant que l'exchange n'a pas lui-même rendu le stop terminal. C'est le
sens fermé, et c'est le cas nominal : une sortie reduce-only exécutée fait
passer le stop en `reduceOnlyCanceled` ou `siblingFilledCanceled`, tous deux
de la classe *Annulé*, que la passe de surveillance suivante réconcilie.

Et la campagne a encore appris quelque chose : `still_live` est un
sous-ensemble strict de `outstanding`, donc le tester en plus ne faisait
rougir personne. Une seule condition tient désormais le verdict ; le rapport
garde les deux listes, parce qu'elles ne disent pas la même chose à
l'opérateur.

### 9.5quater Un trou d'intégrité de preuve, trouvé par la revue

`measured_on` était une **liste écrite à la main** : `execution.py` et
`hl_transport.py`. `safety.py` est entré dans la campagne avec ce lot et
n'est pas entré dans cette liste. Or le test de fraîcheur n'itère que sur
les clés PRÉSENTES — il ne pouvait donc rien exiger de `safety.py`, et le
« 77 mutations, 0 survivante sur ce code exact » n'était pas mécaniquement
établi pour ce fichier. Les deux mutations ajoutées au tour précédent
portaient précisément sur lui.

Défaut de PREUVE, pas de conception : la campagne mutait bien `safety.py`,
et ses 0 survivante étaient réels — c'est le lien entre le chiffre et le
fichier qui manquait.

`measured_on` est désormais **dérivé de l'ensemble muté**
(`{m["file"] for m in MUTATIONS}`), jamais écrit à la main, et
`test_every_mutated_file_is_a_measured_file` rend l'omission impossible :
il exige l'égalité des deux ensembles, et vérifie sur une copie que
l'empreinte d'un fichier touché diffère bien de celle publiée. Prouvé dans
une copie du dépôt : avant, 2 tests passent ; après avoir ajouté une ligne
à `safety.py` sans régénérer, le test de fraîcheur refuse — *« safety.py a
changé depuis la dernière campagne »*.

C'est la même famille que les deux constats du gate sur L1 : une garantie
tenue pour deux fichiers et pas pour le troisième.

### 9.6 Ce que L2 ne prouve pas, et la limite reprise comme fait

**Si le processus meurt avec une position ouverte, AUCUN composant ne
détecte l'expiration.** C'est la limite établie par #409, reprise ici comme
fait et non comme dette. La garantie n'est pas une surveillance proactive :
c'est une chaîne — stop posé chez l'exchange, battement périmé,
coupe-circuit armé, réconciliation au redémarrage. Un fail-safe à la
reprise. Ces tests éprouvent la reprise, pas une vigilance qui n'existe pas.

Restent hors de portée de toute preuve hors ligne, et ce sont les sondes de
classe C du lot L3 : que `cancelByCloid` se comporte comme documenté après
un accusé perdu (C4), que `orderStatus(cloid)` retrouve un ordre bout en
bout (C1), et le délai d'indexation qui décide de l'**opérabilité** du
chemin « accusé perdu » (C3). Aucune preuve de ce lot n'en dépend.

---

## 10 · Le lot L3 · sonde et porte, partie hors ligne (2026-09-04)

**Incertitude réduite** : aucune, et c'est le point — l'incertitude de L3
est *« l'API réelle se comporte-t-elle comme documenté là où l'exécuteur en
dépend ? »*, et **aucune preuve hors ligne ne peut y répondre**. Cette
livraison-ci apporte ce qui se prouve sans exchange : la porte, le runner,
et leurs propriétés fail-closed. **Métrique protégée** : la 6.

### 10.1 Le gel de L1 et L2, rendu vérifiable

La ligne L3 de §2quater.6 dit « L1 + L2 inchangés (bytes) ». Ce n'est plus
une intention : `test_the_frozen_core_of_l1_and_l2_is_untouched_byte_for_byte`
recalcule les trois empreintes à chaque exécution de la suite.

```
execution.py     15d8cd8c6d6698f8a363e7f6389928faf60740f57627822b0abdb3a09cdb5cd2
hl_transport.py  4b947ed173d6ba32e8b3c07e3d2baa479dde8be8f7ad23f5574431f5024d1b6e
safety.py        5cc5268f011aee59a00c3c3ca056984440d7ff8da3244d757d9e5ff0a4d60b73
```

C'est une garde de conservation : elle est verte avant comme après, et son
travail est de tomber le jour où quelqu'un touche ces fichiers sans le
vouloir.

### 10.2 La tension normative, et sa résolution

La porte exige un **retrait tenté par la clé d'agent**. Le transport n'a pas
ce verbe — et il est gelé. Ajouter le verbe violerait le gel ; le
réimplémenter ailleurs recréerait la surface jumelle.

Résolution (acceptée en revue) : `wiring.py` est le **seul endroit** où le
signataire est obtenu, et il l'obtient du transport lui-même —
`HyperliquidTransport._signing()` est déjà l'unique construction du dépôt,
avec son import tardif du SDK et son aveu « rien n'a été demandé ». Le
recopier ferait deux endroits où la clé entre en mémoire.

**Et la condition qui vient de la revue, plus forte que le partage** :
partager le signataire ne prouve pas que le retrait a été TENTÉ. L'oracle
est donc l'**adaptateur de retrait** lui-même — la dernière frontière avant
l'exchange —, dont les tests comptent les appels.

Conséquence tirée pendant la construction : la porte ne tient plus le
signataire du tout. Elle tient l'adaptateur, et rien d'autre. Un signataire
rangé là ne servait qu'à porter une clé de plus — la campagne l'a montré en
laissant survivre une mutation sur un cache qui doublait celui du transport.

### 10.3 La porte pré-live — cinq issues, une seule vaut PASS

| Issue | Quand | Verdict |
|---|---|---|
| `REFUSED_PERMISSION` | appelé **et** refus dont la signature est **déclarée** | **PASS**, le seul — et la table de production est VIDE |
| `TO_QUALIFY` | appelé, refusé, mais pour une raison qui ne prouve rien sur la permission | jamais PASS |
| `ACCEPTED` | appelé, pas de refus | **FAIL** — la clé d'agent peut retirer, la précondition §2bis.3 est fausse |
| `UNKNOWN` | réponse vide, illisible, enveloppe inconnue, forme empruntée aux ordres, ou l'appel a levé | jamais PASS |
| `NOT_RUN` | clé, SDK, réseau ou compte absents | jamais PASS |

La leçon de #404 §3.2 est le cœur : *un contrôle qui n'a pas appelé n'est
pas un contrôle*. Et un **retrait est un mouvement d'argent** : l'adaptateur
par défaut n'existe que si le montant est déclaré explicitement — sans lui,
la porte rend « contrôle non exécuté », jamais un appel involontaire.

La porte ne réutilise pas `read_order_answer` : un refus de retrait n'est
pas un refus d'ordre, les deux verbes n'ont ni le même endpoint ni la même
forme documentée, et §2ter.4.2 interdit justement à cette fonction de voir
un refus hors `statuses[i].error`. Le filet anti-secret, lui, est **importé**
plutôt que recopié.

`UNKNOWN` est reconstruit **depuis le journal**, et l'absence de journal
rend `None`, pas `[]` : « je n'ai pas regardé » n'est pas « il n'y a rien ».

### 10.4 Le runner de sonde — il planifie et il publie

Séquence de §2ter.5 et rien d'autre (« aucune sonde hors classe C »), des
identités déterministes qui suivent la SPEC — une par ordre, deux pour les
scénarios qui ouvrent puis referment en reduce-only, aucune pour une simple
lecture, et celle de C1d empruntée par C3 —, jamais partagées entre deux
réseaux, et les cinq champs exigés : commit, run, réseau, compte public,
date. Le commit est **lu sur l'arbre**, jamais annoncé.

**Hors ligne, aucun scénario ne vaut « pass ».** Un runner qui rendrait un
résultat sans réponse d'exchange fabriquerait la preuve qu'il est censé
aller chercher. Il ne porte d'ailleurs aucun transport — un objet qui peut
appeler l'exchange finit par l'appeler.

### 10.4bis Les trois constats de la revue de L3

Ils portaient tous sur les ORACLES, jamais sur le gel — et les trois étaient
justes.

| Constat | Reproduction | Ce qui le ferme |
|---|---|---|
| **Le runner fabriquait une campagne PASS.** La même valeur `{"outcome":"accepted","oid":1}` servie aux dix scénarios rendait `complete=True` — sans prouver un seul fill pour C2, aucune latence pour C3, aucune annulation pour C4, ni les deux sous-cas de la mise à plat. Un test consacrait ce faux oracle | `complete True / passed True` | **Un schéma par scénario**, écrit avant toute donnée externe : identités et relation `cloid`/`oid` pour C1a–d, références obligatoires aux `oid` de C1a et C1c plus `userFills` ET `userFillsByTime` pour C2, horodatages dont la latence DÉCOULE pour C3, `success` + terminal annulé + zéro fill pour C4a, erreur d'annulation + `filled` + fills retrouvés pour C4b, concurrence provoquée + lectures concordantes + aucun `UNKNOWN` résiduel pour C4c, et **deux sous-cas obligatoires** pour la mise à plat. Le runner **impose** la séquence : un scénario ne se mesure que si tous ceux qui le précèdent le sont |
| **Toute erreur de retrait devenait PASS.** Enveloppe inconnue, erreur de frais, forme d'ordre nichée : les trois rendaient `refused, passed=True` | `refused / True` sur les trois | Cinq issues, et **une seule passe** : `REFUSED_PERMISSION`. Elle exige une signature **déclarée** — et la table de production est **VIDE**, parce qu'aucun code officiel n'établit que la clé d'agent est interdite de retrait. Tout autre refus est une **mesure à qualifier** ; une enveloppe inconnue ou une forme empruntée aux ordres est **inconnue**. La première mesure testnet qualifiera la forme, et cette forme sera gelée par une révision hashée avant qu'un run puisse passer |
| **Le chemin de production du retrait n'était pas testé.** Les tests injectaient l'adaptateur ; personne n'exerçait `Wiring → _withdrawal_adapter → signer.withdraw_from_bridge` | aucune occurrence de `withdraw_from_bridge` dans les tests | Un faux signataire SDK porte le verbe, `Wiring` est construit avec un montant et **sans override**, et l'oracle est la paire REÇUE dans son ordre : `[(1.0, ACCOUNT)]`. Une inversion d'arguments, un mauvais nom de méthode ou zéro appel font tomber la suite. Les montants booléens, non finis, nuls ou négatifs sont refusés **avant tout appel** — le SDK n'a rien reçu |

Après correction, les trois reproductions rendent :

```
dix fois la même valeur   →  complete False   passed False
enveloppe inconnue        →  unknown          passed False
erreur de frais           →  to_qualify       passed False
forme d'ORDRE nichée      →  unknown          passed False
```

### 10.4ter Le gate QA — quatre constats, dont un raccourci qui était à moi

| Constat | Ce qui le ferme |
|---|---|
| **C4a comparait un `oid` à lui-même.** La branche passait `ack_oid` et `status_oid` à la même valeur, avec un défaut à `1` : le contrôle d'identité devenait une tautologie, et un C4a sans aucun `oid` venant de l'exchange passait du seul fait que l'annulation disait `success` | C4a rapproche désormais **deux faits indépendants**, comme C1a–c : l'`oid` rendu par l'accusé et celui que `orderStatus` rend ENSUITE. L'absence de l'un **ou leur divergence** interdit PASS. **C'est exactement le défaut que ce lot prétend fermer**, et je l'avais réintroduit en écrivant vite |
| **Un commit illisible devenait « inconnu ».** `git rev-parse` sans contrôle de code de retour publiait une traçabilité qui RESSEMBLE à une traçabilité — l'un des cinq champs obligatoires de §2ter.5 | `_head()` REFUSE bruyamment, et il exige un **SHA exploitable** : quarante caractères hexadécimaux, sinon refus. *(Ce correctif laissait une porte ouverte — un commit passé explicitement n'était contrôlé par rien. Elle est fermée en 10.8 : le commit n'est plus un paramètre.)* |
| **Deux chemins menaient au signataire.** La propriété lisait le cache privé du transport (donc `None` tant que personne n'avait construit) pendant que l'adaptateur le construisait tard | Un seul chemin, et quand il ne peut pas aboutir il le **dit** au lieu de rendre `None` |
| **L'oracle « l'adaptateur n'a jamais été appelé » était vrai par construction.** Il portait sur une instance créée puis jamais passée à la porte, et la doublure n'incrémentait même pas son compteur — la propriété centrale de la porte n'était vérifiée par **aucune** assertion | L'adaptateur compte, il est celui qu'on injecte, et ce qu'on affirme est ce qui se passe. Un second test tient la vraie frontière sur le chemin de production : **sans clé, aucun signataire n'est construit**, donc le verbe de retrait ne peut pas avoir été atteint |

### 10.6 La tranche L3-1 — la frontière de confiance, fermée

Le contrat de preuve L3 v1.2 (§7 et §9.1), corrigé depuis par l'addendum
1.3, a nommé deux fuites que les
correctifs précédents ne fermaient pas, et il avait raison sur les deux :
**la sonde acceptait encore des conclusions fournies par l'appelant**, et
**la politique de qualification restait injectable au runtime**.

| Ce qui a changé | Pourquoi |
|---|---|
| `probe.py` : la moitié « preuve » est **retirée, pas remplacée**. Le rapport ne prend plus rien et publie dix scénarios `non mesuré` | Un validateur de dictionnaires valide ce que l'appelant a bien voulu écrire : il vérifie une **rédaction**, il ne mesure rien. La seule source qui puisse porter une preuve est un répertoire de tentative écrit par un enregistreur posé sur les verbes du transport — c'est la tranche L3-2 |
| `withdrawal_policy.py` : **une seule constante**, `{"version": 1, "entries": ()}`, gelée par son empreinte | Une politique dans le code de la porte est une politique qu'on peut changer sans que personne le voie. Ici, la changer casse une empreinte épinglée à deux endroits |
| `prelive.py` et `wiring.py` : **aucun paramètre de politique**, tenu par introspection ; la porte recalcule l'empreinte du fichier gelé **à chaque contrôle** | Tant qu'un appelant peut fournir la signature qui fait passer, la porte prouve ce qu'on lui a donné. Et un octet changé dans la politique ferme la porte (`NOT_RUN`) au lieu de l'ouvrir |
| `qualify()` : fonction **pure**, prend une politique, rend une **classe de refus** — jamais un verdict de porte. Égalité de **structure** après normalisation des espaces et de la casse | C'est ainsi que le chemin PASS reste prouvé sans être atteignable. Et une sous-chaîne ferait passer un message qui **cite** la signature : un exchange qui change son libellé autour ouvrirait la porte sur une phrase qu'il n'a jamais voulu dire |

**Conséquence assumée et voulue : la porte ne peut pas passer aujourd'hui.**
Avec la politique vide, aucune chaîne — y compris la signature de fixture —
ne rend `refused_permission`. Le premier résultat testnet fournira une
chaîne à qualifier ; il ne qualifiera rien par lui-même.

### 10.7 Un défaut du HARNAIS, trouvé en poursuivant une survivante

Une mutation — « l'égalité structurelle devient une sous-chaîne » —
survivait dans la campagne et **tombait quand on la rejouait seule**. La
cause n'était pas dans le code mesuré : `==` remplacé par `in`, ce sont
**deux caractères pour deux**, donc un fichier de **même taille**. L'en-tête
d'un `.pyc` ne date la source qu'à la **seconde** et la valide par
(mtime, taille) : réécrite dans la même seconde que la mutation précédente,
la source mutée n'était jamais rechargée. La campagne mesurait son propre
cache, et elle le faisait **en silence**.

`scripts/mutate_execution.py` lance désormais la suite avec `-B` et
`PYTHONDONTWRITEBYTECODE=1`. Une conséquence qu'il faut nommer : **les
campagnes antérieures ont pu masquer des mutations de même taille**. Celles
de L1 et L2 sont majoritairement des `if …:` remplacés par `if False:`, donc
de tailles différentes, mais la garantie « zéro survivante » d'avant ce
correctif vaut moins que celle d'après.

### 10.8 Quatre objections de la revue de L3-1 — les quatre étaient justes

Deux portaient sur la politique, deux sur la sonde ; toutes les quatre sur
la même chose : **une preuve qui n'était pas là où on la lisait**.

| Objection | Reproduction AVANT | Ce qui la ferme | APRÈS |
|---|---|---|---|
| **La politique n'était « non injectable » qu'en apparence.** `withdrawal_policy.POLICY` est un dictionnaire, donc mutable : y ajouter une entrée à l'exécution ne touche aucun octet du fichier, l'empreinte reste bonne — elle ne parle que des octets — et la porte passe | `P.POLICY is WP.POLICY` → `True`, entrée ajoutée en mémoire → `policy_digest() == POLICY_SHA256` → `True`, porte → `refused_permission`, `passed=True` | `active_policy()` relit la politique **des octets vérifiés du fichier**, par `ast.literal_eval`, après contrôle de l'empreinte ET de la forme du module (une docstring, une affectation de `POLICY`, rien d'autre — §7.1). Toute déviation rend `None`, et la porte se ferme en `NOT_RUN`. `prelive.py` n'importe plus `POLICY` : l'objet en mémoire n'est plus atteignable depuis la porte | même mise en scène → `to_qualify`, `passed=False` |
| **L'étiquette `basis` tenait lieu de preuve.** Une entrée réduite à `{"status": "err", "response": …, "basis": "documented"}` — sans référence, sans citation, sans empreinte de page — ouvrait la porte : le mot suffisait | entrée-étiquette → `refused_permission` | `_carries_its_evidence()` : `documented` exige la référence, la citation ET une empreinte de page de 64 hexadécimaux ; `differential` exige le protocole ET le run publié. Sans le run il n'y a pas eu d'exécution, sans le protocole personne ne l'a autorisée. Une entrée sans sa preuve est **ignorée**, fail-closed. Et quand l'entrée porte un code structuré, ce code est comparé lui aussi (§7.3) | entrée-étiquette → `to_qualify` |
| **C3 se donnait une identité propre**, alors que §5.8 dit que son `cloid` est celui de C1d — et un test protégeait la non-conformité en exigeant que TOUTES les identités diffèrent. C1a et C1c, eux, n'avaient qu'une identité pour deux ordres : sans la clôture reduce-only, l'ensemble que C2 relit ne contient aucun `oid` reduce-only | `plan["C3"] == plan["C1d"]` → `False` | `plan()` publie des `cloids` par **rôle** : C1a et C1c portent `open` **et** `close`, C2 n'en porte **aucun** (c'est une lecture), C3 emprunte exactement ceux de C1d, les autres portent `open`. Le test qui exigeait l'inverse a été réécrit : il vérifie maintenant qu'aucune identité n'est partagée **sauf** celle que C3 emprunte | `plan["C3"]["cloids"] == plan["C1d"]["cloids"]` → `True` |
| **Un commit annoncé n'était contrôlé par rien.** `Probe(commit="not-a-sha")` publiait `"not-a-sha"` : `_head()` n'était appelé qu'en l'absence de paramètre, donc le rapport pouvait revendiquer un commit inexistant, ou différent du code qu'il publie | `report()["commit"]` → `'not-a-sha'` | **Le commit cesse d'être un paramètre.** Il est LU sur l'arbre où la sonde tourne, et `_head()` refuse tout ce qui n'est pas un SHA exploitable. Conséquence : l'arbre de campagne des mutations est désormais un vrai dépôt local (`git init` + un commit), sans quoi la suite ne pourrait plus y tourner | `Probe(commit=…)` → `TypeError` ; le commit publié est celui de l'arbre |

### 10.9 Deux constats de la seconde revue — les deux justes

| Constat | Reproduction AVANT | Ce qui le ferme | APRÈS |
|---|---|---|---|
| **Le verdict pouvait publier une autre politique que celle qui avait qualifié.** La porte lisait la politique AVANT l'appel, puis `verdict()` relisait le fichier ET recalculait l'empreinte APRÈS. Entre les deux, le fichier peut changer : la réponse était qualifiée avec A, le rapport publiait B. Et un fichier absent faisait LEVER `FileNotFoundError` hors de la porte, au lieu de rendre `NOT_RUN` sans appeler | `refused_permission`, `policy = {version: None, sha256: <octets jamais utilisés>}`, **`green=True`** ; fichier absent → `FileNotFoundError` | **Un seul instantané autoritaire.** `policy_snapshot()` rend, en UNE lecture, les octets, leur empreinte, la structure décodée et la version ; c'est lui qui qualifie et lui qu'on publie — plus aucune relecture. Après l'appel, `_on_the_same_bytes()` compare les octets à ceux de l'instantané : s'ils ont bougé, l'issue est `UNKNOWN` explicite, jamais verte, parce qu'un contrôle dont la base a changé pendant qu'il s'exécutait ne conclut pas. Fichier absent, illisible ou de forme invalide → `NOT_RUN`, **zéro appel** | même mise en scène → `unknown`, `policy = {version: 1, sha256: <l'instantané>}`, `green=False` ; fichier absent → `not_run`, 0 appel |
| **Le SHA publié n'identifiait pas le code exécuté.** `_head()` ne lisait que `git rev-parse HEAD` : dans un dépôt où un fichier suivi est modifié sans être committé, HEAD ne bouge pas d'un caractère. Le rapport annonçait donc le commit d'AVANT | même SHA `3f4b8ad8…` avant et après modification d'un fichier suivi | `_head()` refuse dès que l'arbre s'écarte de HEAD — modification, suppression, ou fichier non suivi (`git status --porcelain -uall`, sans quoi un répertoire non suivi est replié en une ligne et un greffon devient indiscernable). Les seuls chemins tolérés sont ceux que la campagne ÉCRIT, déclarés dans `WRITTEN = ("data/probe/",)` : la production normale des transcripts reste possible, et l'étroitesse de la liste est tenue par un test. Un état d'arbre illisible est un refus : « je n'ai pas pu regarder » n'est pas « rien n'a changé » | arbre modifié → `ExecutionRefusal` nommant le fichier ; arbre propre → le SHA |

**Une mutation retirée, avec sa raison.** « La qualification se fait sur une
politique relue, pas sur l'instantané » ne peut pas être tuée : toute
relecture rendant une politique différente suppose des octets différents, et
des octets différents en fin de contrôle rendent déjà `UNKNOWN`. Les deux
formes sont observationnellement identiques, sauf si le fichier changeait
PUIS revenait entre deux instructions consécutives. Une mutation qu'aucun
test ne peut faire rougir est un faux négatif dans la campagne, pas une
preuve.

**Et le constat [Q5] du gate QA, juste lui aussi.** Les tests
d'introspection interdisaient une LISTE NOIRE de noms — `policy`,
`signatures`, `entries`… Un paramètre appelé `rules`, `config`, `overrides`
ou `table` rouvrait la faille exacte que la revue venait de fermer sans
faire rougir quoi que ce soit : une assertion sur du texte ne tient pas une
propriété. Reproduction : une porte mutée avec
`rules={"version": 1, "entries": ()}` PASSE la liste noire. La garantie est
désormais une **liste blanche exacte** — ce que le constructeur accepte est
ÉCRIT, tout le reste est refusé quel que soit le mot choisi, et les méthodes
publiques de la porte n'acceptent **aucun** argument. Deux mutations le
mesurent : une politique qui revient sous un autre nom, dans la porte et
dans le câblage.

**Et le gate a re-bloqué sur le même défaut, resté sur la SONDE.** Le tour
suivant a trouvé la liste noire toujours en place dans `test_probe.py` —
`measure`, `proof`, `verdict`, `status`, `fills`, `oids` — alors que le
message de commit annonçait le contraire ailleurs : un paramètre appelé
`outcome`, `payload` ou `answer` aurait fait entrer une conclusion fournie
par l'appelant, sur le module dont la docstring dit qu'aucun chemin ne le
permet. Liste blanche là aussi, pour le constructeur, pour les méthodes
publiques (**aucun** argument) et pour les fonctions publiques du module.
Trois mutations le mesurent.

**Et il a re-bloqué une troisième fois, sur un filtre que j'avais écrit.**
`test_no_public_function_of_the_module_is_a_back_door` ne regardait que les
appelables venant de `probe` ou de `execution` : un appelable public importé
de n'importe quel AUTRE module était silencieusement exclu du constat, donc
absent des deux côtés de l'égalité, donc invisible. Un filtre implicite est
une liste noire déguisée — la même faute, au niveau au-dessus. Il n'y a plus
de filtre : **tout** nom public appelable est énuméré avec ce qu'il accepte,
`Path` compris.

**Trois incohérences de documentation, relevées par le gate et vraies.**
Le plan annonçait « quatre empreintes » au §2 et « les trois empreintes
L1/L2 » au critère 8 — deux comptes du même fait. La docstring de la porte
annonçait « QUATRE ISSUES » alors que le code en produit cinq :
`TO_QUALIFY` n'y figurait pas, et c'est le cas le plus fréquent des cinq.
Et `ADMITTED_BASES` était déclarée puis **jamais lue** — les champs exigés
étaient recodés en dur juste en dessous, si bien que modifier la constante
ne changeait rien : elle avait l'air d'être la source de vérité sans l'être.
Les trois sont fermées, et la constante est désormais dérivée de la table
`EVIDENCE` qui porte, pour chaque base, les champs qu'elle doit produire.

**Un constat du gate structurellement juste, mais NON exploitable — et
fermé quand même.** `[Q2]` : `read_quantity()` validait le montant de
retrait, puis son résultat était jeté ; c'est la valeur brute qui repartait
dans `float()` au moment de l'appel. Deux chemins vers le même fait, un seul
contrôlé. Vérification faite, **aucune valeur admise ne les fait
diverger** — `read_quantity` refuse tout ce qui n'est pas déjà un nombre,
donc `"1.005"` et un `Decimal` sont refusés avant, et `float()` d'un `int`
ou d'un `float` rend exactement la valeur vérifiée. Le défaut est donc dans
la STRUCTURE, pas dans le comportement : la garantie reposait sur le détail
interne d'une fonction gelée ailleurs. Le montant retenu est désormais celui
qui a été vérifié. Et le gate a eu raison une fois de plus : un
test qui ne peut pas rougir sans le correctif n'est pas un test. Les deux
formes DIFFÈRENT bien sur un point observable — la valeur RETENUE : la forme
d'avant gardait l'objet brut, un `int` restant un `int`, et ne convertissait
qu'au dernier moment. Le test porte désormais là-dessus, il rougit sans le
correctif, et une mutation le mesure.

**Et une doublure qui rendait le test insensible.** La doublure de `git`
répondait la même chose à `rev-parse` et à `git status` : une sortie de
`rev-parse` relue comme un état d'arbre faisait refuser la sonde pour la
mauvaise raison, et le test ne distinguait plus rien. Elle répond désormais
PAR VERBE.

## 11 · Seconde moitié de la sonde (L3-2) — l'enregistreur, LIVRÉE HORS LIGNE

Ni serveur, ni clé, ni réseau d'essai, ni capital : ce lot construit le
TÉMOIN et le LECTEUR, il ne mesure rien sur un exchange. La branche, elle,
EST poussée et le marqueur de gate EST écrit — la facturation GitHub Actions,
interrompue le 2026-09-06 de 09:30 à 16:15 UTC, est rétablie, et le gate juge
cette livraison.

La version précédente de ce paragraphe disait « rien n'est envoyé : ni
branche poussée, ni marqueur » : vrai à l'écriture, faux à la livraison.
**Le gate l'a vu** — un marqueur avancé contredisait la page qui le décrit,
et un marqueur ATTESTE un verdict ; il ne se pose pas à côté d'un texte
affirmant qu'aucun verdict n'est demandé. C'est la classe de défaut de ce
projet, arrivée dans la documentation : la même vérité tenue sur une surface
et pas sur sa jumelle.

### 11.1 Les causes de rouge, relevées AVANT toute correction

Vingt-et-un tests qui échouent tous sur `ImportError` ne sont pas
vingt-et-un tests : c'est un fichier qui manque, constaté vingt-et-une fois.
Rien n'y prouve qu'un test discrimine le défaut qu'il nomme.

Une **ébauche volontairement fausse** de `transcript.py` a donc été écrite
d'abord — tous les noms exposés, un comportement plausible et faux — pour
que chaque famille rougisse sur SON assertion. Les causes relevées :

| Famille | Ce que l'ébauche fait de faux | Cause du rouge |
|---|---|---|
| schéma, table des événements | table vide | `assert {} == {'genesis': 'local', …}` |
| schéma, table des verbes | table vide | `assert () == ('place', …)` |
| schéma, champ non déclaré | aucun contrôle | `DID NOT RAISE ExecutionRefusal` |
| schéma, 14 noms de prédicats | aucun contrôle | `DID NOT RAISE ExecutionRefusal` (×14) |
| schéma, booléen hors `reduce_only` | aucun contrôle | `DID NOT RAISE ExecutionRefusal` |
| chaîne, première ligne | `seq` part à 1, `prev_sha256` vide | `assert 1 == 0` |
| chaîne, maillon à maillon | chaîne non nouée | `assert [1, 2, 3] == [0, 1, 2]` |
| incarnation, non fournie | paramètre accepté | `assert 'incarnation' not in {…, 'incarnation', …}` |
| incarnation, redémarrage | reprend la même, n'écrit rien | `assert 'call' == 'incarnation'` |
| §6.2, ouverture non tracée | tout passe | `assert True is False` |
| §6.2, retrait non tracé | tout passe | `assert True is False` |
| §6.2, retrait sans ligne `call` | l'appel part quand même | `assert [1] == []` |
| §6.2, réponse non écrite | issue toujours bonne | `assert 'accepted' == 'unknown'` |
| §6.2, ordre écriture/appel | appel avant trace | `assert ['appel', 'call'] == ['call', 'appel']` |
| §6.2, enregistreur brisé | écriture impossible AVALÉE | `assert False is True` |
| réponse orpheline | acceptée sans sa question | `DID NOT RAISE ExecutionRefusal` |
| redémarrage, appel sans réponse | rouvre tout | `assert True is False` |
| redémarrage, `no_answer` | traité comme une réponse | `assert True is False` |
| redémarrage, brisé lavé | état perdu avec l'incarnation | `assert True is False` |
| redémarrage, chaîne rompue | rouvre tout | `assert True is False` |
| redémarrage, relecture due | jamais due | `assert False is True` |

**Aucun rouge ne vient d'un import, d'un nom absent ni d'une exception
inattendue** : les deux qui le faisaient — un `NotImplementedError` sur le
redémarrage, une `OSError` qui traversait le retrait — ont été corrigées
DANS L'ÉBAUCHE, pas dans les tests.

**Et douze tests PASSENT contre l'ébauche fausse. Il faut le dire.** Ce sont
ceux qui affirment une PERMISSION — les six lectures et l'annulation qui
passent malgré la panne, la sortie reduce-only, la mise à plat encore
possible après redémarrage — plus trois lectures de champs que l'ébauche
écrit correctement. Une ébauche qui autorise tout les satisfait par
accident : ils protègent contre l'erreur INVERSE, celle d'un enregistreur
qui bloquerait une action réductrice de risque, et c'est leur jumeau
« ne part pas » qui discrimine dans l'autre sens. Aucun d'eux ne pourra
être compté comme preuve de la règle §6.2 à lui seul.

### 11.2 Un redémarrage ne lave rien

C'est la tentation la plus naturelle du lot : un processus qui repart avec
une incarnation neuve repart avec un enregistreur neuf, donc « non brisé »,
donc autorisé à rouvrir. **Une panne de traçage deviendrait alors un succès
certain** — il suffirait de redémarrer pour effacer le témoin.

La règle tenue, et testée en effet :

| Après un redémarrage | Ouverture non reduce-only, retrait | Lectures, annulation, sortie reduce-only |
|---|---|---|
| un `call` reste sans réponse | **refusés** | passent (§6.2) |
| ce `call` a reçu son `answer` | autorisés | passent |
| ce `call` s'est clos sur `no_answer` | **refusés** — une observation indéterminée ne réconcilie rien | passent |
| l'enregistreur s'était déclaré brisé | **refusés** | passent |
| la chaîne ne se relit pas | **refusés** | passent |
| une réponse de retrait n'a pas pu s'écrire | **refusés**, et la relecture du solde reste DUE | passent |

Ce qui débloque n'est jamais le redémarrage : c'est la réconciliation.

### 11.3 FERMÉ — une réponse n'est pas une conclusion

Le bloc précédent levait le blocage dès qu'un `call` portait un `answer` de
`seq` supérieur. **Ce n'était pas assez** : une ligne `answer` atteste
qu'une réponse est ARRIVÉE, elle n'atteste pas qu'on sait ce qu'elle dit.
Rouvrir les ouvertures sur sa seule présence ferait exactement ce que ce lot
combat — traiter la forme d'une preuve pour la preuve.

`conclusive()` tient donc trois conditions, et les trois sont fermées : la
capture est l'une des deux déclarées (§3.2) ; le corps EST la capture
déclarée, ce que son empreinte atteste (§3.4) ; et le corps conclut. Les
six cas de §6.1 sont couverts en tests d'effet, chacun sur les deux
polarités — l'ouverture non reduce-only et le retrait **refusés**, les
actions réductrices de risque **qui passent** :

| Cas | Corps | Effet sur la porte de redémarrage |
|---|---|---|
| réponse vide | `{}` | refusée |
| enveloppe inconnue | `{"resultat": "peut-etre"}` | refusée |
| corps illisible | `"<html>503…"` | refusée |
| `unknownOid` | `{"status": "unknownOid"}` | refusée |
| erreur du SDK, enveloppe | `{"status": "err", …}` | refusée |
| erreur du SDK, nichée | `statuses[0].error` sous `ok` | refusée |
| empreinte ≠ corps | corps falsifié après coup | refusée |

**Sur `unknownOid`, la règle tenue est PLUS STRICTE que le contrat, et c'est
délibéré.** Le contrat le range parmi les indéterminés « au-delà du budget
de sondages » — un seuil qui gouverne la fin de campagne (§6.4). La porte de
redémarrage, elle, ne compte rien : `unknownOid` est `STATUS_ABSENT`, donc
indéterminé dès le premier, et un indéterminé ne réconcilie pas. Compter des
sondages pour décider d'ouvrir une exposition reviendrait à inventer un
budget que le contrat ne chiffre pas, puis à s'en servir pour AUTORISER.

Et la liste des statuts indéterminés est **dérivée de `STATUS_CLASSES`**, la
table gelée, jamais recopiée : une seconde copie divergerait le jour où la
table bouge.

### 11.4 Le rapport lit un répertoire, il ne reçoit pas de dictionnaire

La moitié « preuve » avait été RETIRÉE par L3-1, pas remplacée. Ce qui la
remplace n'est pas un validateur plus sévère — c'est une SOURCE différente
(§4.4). `Probe.report` accepte désormais **un paramètre, et c'est un
chemin** ; le refus des autres types est une liste blanche (`str`, `Path`),
parce que refuser nommément les dictionnaires laisserait entrer la liste,
l'objet et le namedtuple.

Ce qui est publié de la tentative est LU, et se démontre lu : ajouter une
ligne au fichier change les trois mesures de §4.3 (empreinte terminale,
lignes lisibles, octets du fichier entier) et la liste des incarnations. Un
répertoire ABSENT est un refus, pas un répertoire vide — « je ne peux pas
lire » n'est pas « il n'y a rien ».

**Et lire n'est pas conclure.** Quel que soit le contenu du répertoire,
aucun scénario ne vaut `pass` : les prédicats de §5 se dérivent de bornes de
position nulle et de lectures de clôture qui ne sont pas dans cette tranche,
et §6.5 interdit de sauver quoi que ce soit d'une tentative dont on ne tient
pas les bornes. La propriété centrale de L3-1 survit à l'ouverture de la
porte, et un test la nomme.

### 11.5 Le retrait passe par le témoin, dans l'ordre des faits

La porte tente le retrait à travers l'enregistreur quand on lui en injecte
un : ligne `call` écrite durablement, PUIS appel, PUIS réponse. Les trois
lignes du tableau 6.2 sont tenues, et les deux lectures de `withdrawable`
encadrent l'appel.

| Moment de l'échec d'écriture | Issue | L'appel a-t-il lieu ? |
|---|---|---|
| avant : la ligne `call withdraw` ne s'écrit pas | `NOT_RUN`, raison « traçage impossible » | **non** |
| après : la réponse ne s'écrit pas, solde diminué | `ACCEPTED` — donc FAIL | oui, possiblement parti |
| après : la réponse ne s'écrit pas, solde inchangé | `UNKNOWN`, jamais PASS | oui, possiblement parti |

Le témoin **ne qualifie rien** : son issue est `recorded`, pas `accepted`.
Il dit que l'aller et le retour sont écrits ; la qualification reste celle
de §7, sur la politique gelée — qui est vide, donc aucun refus ne vaut
`REFUSED_PERMISSION`. Et `conclusive()` ne s'applique PAS ici : elle répond
à l'autre question (« un redémarrage peut-il rouvrir ? »), fail-closed pour
une raison qui ne vaut pas là. Deux questions, deux fonctions — une seule
pour les deux serait la même vérité tenue sur deux surfaces.

Le témoin est **injecté et facultatif**. Une porte sans témoin se comporte
exactement comme celle de L3-1, dont les propriétés sont prouvées sur cette
forme : les déplacer en silence ferait relire un fichier pour découvrir que
la preuve d'hier ne porte plus. Un test tient cette équivalence.

### 11.6 L'instrument de mesure mesurait la couleur de sa sortie

**Trouvé le 2026-09-06, en régénérant la campagne de cette tranche.** Elle a
rendu « 158 survécue(s) sur 158 » — y compris des mutations L1 et L2 tuées
la veille sur le même code. Le chiffre n'était pas un résultat : c'était une
panne.

Le shell portait `FORCE_COLOR=3`. Pytest a donc colorié sa sortie, chaque
ligne a commencé par un code d'échappement au lieu de `FAILED `, et le test
de préfixe qui repère les tests tombés n'a plus jamais matché. La liste des
chutes est restée vide POUR TOUTES les mutations — donc « survécue » partout
— et le garde « la suite est verte AVANT mutation », qui lit la même liste,
est passé pour exactement la même raison. **Les deux surfaces qui auraient
pu se contredire lisaient la même chose de travers.**

Ce que le résumé de pytest disait pendant ce temps : `3 failed, 551 passed`.
L'information était là, dans le même flux, et personne ne la confrontait.

Trois corrections, et la troisième est la seule qui ferme la classe :

1. `--color=no` est passé **dans l'argv**, pas par l'environnement — un
   `NO_COLOR` dans `env` aurait marché aujourd'hui et dépendrait demain de
   ce que le shell exporte ;
2. `-rfE` remplace `-rf` : une ERREUR de collecte est une chute, et le
   résumé la comptait déjà sans que rien ne la nomme — le même trou, un cran
   plus loin ;
3. **le verdict est confronté à lui-même.** Le résumé compte les chutes, la
   liste les nomme ; quand les deux ne disent pas la même chose, la campagne
   **refuse de conclure** au lieu de déclarer « survécue ». Et
   `check_anchors()` — que la suite appelle à chaque exécution — relit
   l'artefact publié et rougit sur la même contradiction, si bien qu'un
   artefact produit dans cet état ne peut plus être cité comme s'il valait
   quelque chose.

C'est la classe de défaut du projet, arrivée dans l'outil qui sert à la
mesurer : *un contrôle qui n'a pas tourné n'est pas un contrôle*, et il
avait ici l'apparence complète d'un contrôle qui tourne.

**Et la campagne réparée a immédiatement rapporté une survivante** — ce
qu'elle n'aurait jamais pu faire cassée. Désarmer la vérification des noms
de prédicats laissait tous ses tests VERTS : les clés interdites arrivaient
à la RACINE de la ligne, où le schéma fermé les refusait déjà. Le test
passait pour une raison qui n'était pas la sienne. Un prédicat glissé dans
`arguments`, lui, ne rencontre aucun schéma fermé — `arguments` est un champ
déclaré dont le contenu est libre — et c'est cette porte-là que §3.4 ferme.
Le test manquant est écrit, il rougit quand la vérification est désarmée, et
la campagne est régénérée à zéro survivante.

### 11.7 Ce que ni L3-1 ni L3-2 ne prouvent

**La liste unique, pour les deux tranches.** Elle vivait en double — ici et
en §10.5 — et le gate a refusé la duplication : deux copies du même fait,
dont une seule serait mise à jour à la tranche suivante, divergent en
silence. C'est le défaut que ce dossier passe son temps à nommer, arrivé
dans le dossier lui-même.

Les neuf faits de classe C de `MACHINE-V2.md` §2ter.5 (R7) — *C1-repos*,
*C1-repos-sans-accusé*, *C1-exécutable*, *C2*, *C3*, *C4-repos*,
*C4-après-fill*, *C4-concurrence* et la sonde de mise à plat — **sur
l'exchange** ; la liste disait « C1a–d, C2, C3, C4a–c » jusqu'au
réalignement du 2026-09-18 (§12). Ce sont
les mesures elles-mêmes : aucune tentative n'a eu lieu, et il n'y a ni réseau
d'essai, ni serveur, ni clé, ni capital. L3-1 a livré la porte et le plan ;
L3-2 livre le témoin et le lecteur. Ce qu'ils serviront à porter relève du
plan d'exécution externe, **soumis séparément** — commandes, fichiers
touchés, clé, compte, réseau, ordre des sondes, conditions d'arrêt, retour
arrière — pour le testnet comme pour le serveur.

**Et la forme d'un refus de permission** : la politique de retrait est vide,
donc la porte ne peut pas passer aujourd'hui. C'est voulu ; c'est le premier
résultat d'essai qui fournira une chaîne à qualifier, gelée ensuite par une
révision relue.

Rien n'est installé, lancé, signé ni déposé sans l'autorisation explicite de
Vincent.

### 10.5 Ce que ce lot NE prouve pas

**Voir §11.7**, qui porte cette liste pour les deux tranches. Le numéro reste
pour qui le cite ; le fait, lui, n'est écrit qu'une fois.

---

## 12 · Réalignement de la sonde et de la porte sur la révision R7 (2026-09-18)

**Incertitude réduite** : *quel chemin de code, quelle donnée durable et
quel verdict portent chacun des faits de classe C que §2ter.5 (R7) exige ?*
La révision R7 avait déclaré une dette — les documents de contrat de code
(§10, §11, `L3-PLAN.md`, `L3-PILOT-CONTRACT.md` et son addendum, le contrat
de preuve 1.2 §5) et le code de sonde décrivaient le protocole antérieur —
et interdit toute mesure de classe C avant son réalignement. **Métrique
protégée** : la 6 (opérabilité), et le capital maximal risqué pour un
verdict : une campagne qui mesure autre chose que l'ensemble exigé dépense
son exposition pour rien.

**Deux livraisons, dans cet ordre.** Celle-ci réaligne les contrats :
l'addendum 1.7 du contrat de preuve
(`docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md`)
remplace l'énumération du §5 du 1.2 par les neuf faits R7, fait par fait,
en lignes durables, avec la table de correspondance des anciens noms ; les
trois documents de conception portent une bannière datée qui dit ce qui
est trace historique et ce qui reste exigence ; l'objet d'autorisation
nomme le commit. La livraison suivante réaligne le code du pilote sur ces
prédicats, avec ses tests et sa campagne de mutations, et c'est **elle**
qui porte, par fait, le test qui tombe et la mutation qui le prouve.
**Aucune mesure de classe C ne se publie avant que les deux soient
mergées**, et le plan externe le dit à sa place.

### 12.1 Ce qui a changé sous R7, et ce qui manquait encore au code

Le code de sonde avait déjà été transposé sur les cinq scénarios de R7
le 2026-09-10 (`probe.py` : `SCENARIOS`, `EXPECTS`, `INTENTIONS` ;
`probe_pilot.py` : cinq procédures). La lecture de l'addendum 1.7 contre
ce code établit ce qui manquait — et c'est le contenu de la livraison de
code :

| fait R7 | ce que le code du 2026-09-10 mesurait | ce que §2ter.5 exige en plus |
|---|---|---|
| *C1-repos* | `orderStatus` hors `unknownOid`, annulation, relecture Annulé, zéro fill | **observé ouvert** : `orderStatus` de classe vivante **et** `openOrders` portant l'`oid` de l'accusé ; annulation **acceptée** |
| *C1-repos-sans-accusé* | `orderStatus` finit par rendre un `oid` | l'`oid` rendu est **celui de l'accusé jeté**, lu dans le transcript |
| *C3* | un **nombre de relectures** | une **latence**, calculée depuis les `t_mono` du transcript relu, encadrée par le sondage précédent |
| *C4-repos* | annulation dont le refus est admis | annulation **acceptée** (`success`) sur l'ordre encore ouvert |
| *C1-exécutable* | relecture terminale Exécuté | inchangé |
| *C4-après-fill* | réponse de l'annulation **enregistrée** | réponse **d'erreur documentée** exigée, puis relecture terminale **postérieure** à l'annulation |
| *C2* | fills à l'`oid` d'ouverture dans `userFillsByTime` | fills à l'`oid` d'ouverture **et** de clôture, dans `userFillsByTime` **et** `userFills` |
| *C4-concurrence* | relecture terminale, fills, position | position soldée par une clôture **déclarée** quand l'ordre s'est exécuté |
| observations facultatives | absentes : un ordre au repos exécuté avant son annulation faisait **arrêter** la campagne | publiées, fait de repos **non mesuré**, position soldée |
| classes | établi / négatif | établi / négatif / **non mesuré** — un `Ioc` sans contrepartie, une marge insuffisante, un refus du port ne contredisent rien |
| autorisation | huit noms | neuf : le **commit** |

### 12.2 Ce que ce réalignement ne fait pas

Il ne touche aucun octet de `docs/MACHINE-V2.md`, n'ouvre aucune
inscription au registre (R7 l'interdit pour la même décision), ne modifie
ni la politique de retrait, ni la machine d'arrêt, ni les quatre fichiers
gelés. Le sous-cas « redémarrage avec position ouverte » de la sonde de
mise à plat n'est **pas** un scénario de campagne : il se mesure par la
voie d'incident sur une rupture réelle, et une campagne sans rupture le
publie comme non mesuré (addendum 1.7 §4.9).
