# La machine d'exécution Hyperliquid — propriétés, scénarios, tests

> **Document de livraison, non normatif.** Il décrit ce qui a été construit
> et ce qui a été mesuré. Il ne modifie ni `ROADMAP-V5.2.md`, ni
> `MACHINE-V2.md`, ni aucun résultat. Les seules sources décisionnelles
> restent la spec gelée et `PREREGISTRATIONS.jsonl`.

**2026-09-02.** Reconstruction depuis `main`, après l'arrêt de la livraison
précédente ([dossier de clôture](CLOTURE-EXECUTEUR-2026-09-02.md), #404
rejetée). Aucune ligne de code de #404 n'est reprise ; son dossier a servi
de **catalogue de défauts et de tests adverses**, jamais de base.

---

## Les quatre questions, d'abord

**Qu'est-ce qui vient d'être terminé ?** Un **noyau d'exécution vérifié** :
journal durable et rejouable, cinq phases normatives, exposition nette par
coin, transport Hyperliquid, réconciliation fail-closed. Huit propriétés de
comportement, écrites et exécutées **avant** toute implémentation.

**Qu'est-ce que cela permet — et ne permet pas ?** Permet : construire la
livraison suivante sur un noyau dont chaque propriété a un test qui tombe
quand elle est violée. **Ne permet pas** de lancer quoi que ce soit :
ce n'est pas un exécuteur terminé. Il manque le coupe-circuit, la
surveillance et la porte pré-live, tous trois exigés **avant tout testnet**.

**Qu'est-ce qui bloque le premier ordre réel ?** La livraison suivante,
puis les deux blocages antérieurs, entiers : le contrat sur l'identifiant
des ordres ouverts n'a jamais été vérifié contre le vrai exchange, et le
contrôle d'exploitation n'a jamais tourné sur le VPS.

**Quelle est la prochaine action concrète ?** Le verdict QA indépendant sur
cette livraison. Aucun testnet avant lui.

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

97 tests. Aucun ne lit une source, aucun n'assère un commentaire, aucun ne
détourne une fonction interne par son nom. Ce qui est vérifié est un effet :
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
| Ordre vivant sans identifiant exploitable | `test_a_live_order_without_a_usable_identifier_makes_the_coin_undetermined` |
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
| Un ordre établi « jamais abouti » n'est plus renvoyé ; la frontière suivante reste ouverte | `test_an_order_the_exchange_says_never_landed_is_never_sent_again` |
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

**23 mutations, 0 survivante.** Rejouable en une commande :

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

Deux gardes empêchent l'artefact de vieillir en silence, et **aucun des deux
ne remplace l'exécution de la campagne** :
`test_the_mutation_campaign_still_applies_to_this_code` vérifie que chaque
ancre s'applique encore, et
`test_the_mutation_artefact_was_measured_on_this_exact_code` recalcule
l'empreinte des deux fichiers mesurés et exige qu'elle corresponde à
`measured_on`. Toute modification de `execution.py` ou `hl_transport.py`
force donc une régénération explicite.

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

## 4ter · Livraison 2 — coupe-circuit, surveillance, porte pré-live

**2026-09-03.** Dix propriétés de plus, construites depuis le `main` qui
porte le noyau. **Le noyau n'est pas rouvert** : la sûreté se compose
au-dessus de lui.

### Où vit le garde, et pourquoi ce n'est pas dans l'exécuteur

Au niveau du **transport**. Un garde posé dans l'exécuteur ne protège que
les appelants qui passent par cet exécuteur-là ; posé sous lui, il voit tout
ce qui part, quelle que soit la porte empruntée. La garantie devient
structurelle au lieu d'être une politesse — et `execution.py`, dont chaque
propriété a été mesurée, n'a pas changé d'un octet.

| # | Propriété | Ce que l'oracle observe |
|---|---|---|
| **P1** | Sous armement : ouverture et augmentation bloquées · stop protecteur permis s'il réduit vraiment · mise à plat permise · annulation d'un ordre augmentant permise · stop protecteur retirable seulement position plate ou après remplacement accepté | Les **ordres reçus** par le faux exchange, jamais le refus levé. « Réduire » est un prédicat à trois conditions indissociables : `reduce_only`, sens **opposé** à la position réelle, quantité **≤** la position |
| **P2** | La lecture qui autorise est fraîche : réussie, non ambiguë, prise dans la même opération, jamais un cache | Le compteur de lectures augmente à **chaque** décision ; et une lecture inexploitable bloque **même quand elle charrie des chiffres plausibles** |
| **P3** | Absent, illisible ou tronqué = **ARMÉ**. Seul un désarmement explicite, autorisé, écrit durablement et **relu** désarme. Le silence de la surveillance arme **sans dépendre d'aucun service** | Le verdict relu du fichier ; et la campagne de pannes sur le désarmement : jamais désarmé sur la foi d'un enregistrement partiel |
| **P4** | Redémarrage avec position ouverte : réconcilié sur la vue de l'exchange | L'exposition et la phase après redémarrage sur le même fichier |
| **P5** | Retrait « refusé » **seulement** après un appel exécuté **et** un refus structuré | Le faux SDK enregistre ses appels : `calls == []` ⇒ jamais « refusé ». Une panne réseau non plus — appel exécuté, pas de réponse ⇒ on ne sait pas |
| **P6** | Rapport portant run, commit et `COMPLETE`, publié **atomiquement** ; partiel, ancien ou d'un autre run refusé | La campagne de pannes sur la publication : aucun instant où un lecteur accepterait un rapport à moitié écrit |
| **P7** | Arbre de la porte isolé de celui des crons, et **prouvé** | La tête de l'arbre des crons, relue après coup, sur deux dépôts git réels |
| **P8** | La porte **refuse de démarrer** si l'exécution réelle ne satisfait pas le contrat | **Aucun contrôle n'a tourné** et **aucun rapport n'a été publié** — pas un champ de rapport rempli |
| **P9** | Nettoyage final sans ordre ni position, établi par une **lecture fraîche** | Le compteur de lectures ; et « ne pas savoir n'est pas propre » |
| **P10** | Preuve du contrat d'identifiant liée à **cinq** choses : commit, run, réseau, compte public, nettoyage | Un seul lien qui manque et l'horloge des sept jours ne part pas |

### Le contrat d'exécution, rendu vrai

`requires-python = ">=3.12"` — vérifié en lecture seule sur le VPS le
2026-09-03 : les crons exécutent déjà Python **3.12.3** (Ubuntu 24.04.3,
aucune autre version présente). La contrainte décrit ce qui tourne, elle ne
le change pas. Remplace [#405](https://github.com/vsalamand/openinterests/pull/405).

`deploy/requirements.txt` a été **régénéré par résolution** dans un
environnement 3.12 propre, en prenant le fichier précédent comme contrainte :
les 19 épingles antérieures sont **inchangées, vérifiées une par une**, et
les 23 ajouts sont les dépendances transitives des deux paquets demandés. La
porte lit ce verrou pour savoir quelles versions exiger — une constante
recopiée dans le code aurait fini par en diverger.

### Ce que la campagne a encore trouvé

**51 mutations, 0 survivante** — mais la première passe en a laissé une, et
c'est le même motif que la fois précédente : **un test qui passait pour la
mauvaise raison.** La mutation « une lecture inexploitable n'empêche plus
l'envoi » survivait parce que la doublure ne rendait aucune donnée quand la
lecture échouait : c'était le garde « position nulle » qui refusait, pas
celui qu'on croyait éprouver. Une doublure qui charrie des chiffres
plausibles malgré une lecture ratée l'a fait tomber.

### Ce que ces tests n'établiront jamais

L'isolation de l'arbre (P7) et le contrat d'identifiant (P10) sont des
propriétés d'**exécution**. Les tests prouvent ce que la procédure fait sur
des doublures et sur deux dépôts git réels ; seuls le VPS et l'exchange
peuvent dire ce qui s'y passe. **Aucun vert de la suite ne vaut passage de
la porte.** Et déclarer les dépendances ne les installe pas : la porte ne
peut pas encore tourner sur le VPS, où ni le SDK ni `eth-account` ne sont
présents.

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
   contre le vrai exchange. C'est pourquoi « pas d'identifiant exploitable »
   est traité comme le cas NORMAL et non comme l'exception : la propriété 4
   ne suppose pas le contrat, elle suppose son absence.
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
