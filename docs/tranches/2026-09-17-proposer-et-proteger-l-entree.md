---
resultat_executable: Un run ouvert propose au plus trois fiches datées, attend la décision à la cadence sous une borne, envoie l'ouverture consommée, n'en tente une seconde qu'après un rejet positif sans oid ou un non-envoi prouvé, et pose le stop au prix exécuté moins 2 %, reposé une fois sur rejet — par un seul écrivain d'intentions.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 436
branches_non_nominales: 8
budget_semantique: 5
base_integree: 615b4bef2c53ab20e34fc0e016deaee7139d7958
fichiers_declares: 7
---

# Tranche — Proposer et protéger l'entrée du canary

*Livraison 3b du lot « Runner canary » (L4b), après « Préparer et ouvrir un
run ». Hors ligne : la doublure d'exchange à carnet et un approbateur de
test qui écrit par le vrai publieur. Base réelle : `main` après la 3a.*

## Incertitude décisionnelle réduite

**Entre l'ouverture et la protection, le runner peut-il envoyer plus que
ce qui a été approuvé, relancer après un inconnu, attendre sans fin, ou
poser un stop ailleurs qu'au prix exécuté moins 2 % ?** §2quater.2.2 et
§2quinquies.4 fixent les budgets et les conditions d'une seconde ouverture.

## Métrique primaire

Métrique 6 : le premier fill de la machine n'arrive que par une fiche
approuvée, publiée, consommée. Métrique 7 protégée : la fenêtre non
protégée est bornée par le stop posé à l'accusé.

## Chemin nominal

Un module neuf, `l4/canary_entry.py` :

1. **Un seul écrivain** : `EcrivainCanary` hérite des écrivains livrés —
   proposer, consommer et envoyer, constater, expirer — sous un seul
   verrou ; il reçoit l'instant en texte UTC, comme les registres jugent
   leurs fenêtres.
2. **La fiche** : dérivée du plan et d'une marque lue par
   `metaAndAssetCtxs` (prix de marque, pas, funding) ; prix limite par
   l'arrondi unique de la couche ; fenêtre de dix minutes ; `cloid` de la
   séquence ; estimations nommées comme telles.
3. **L'attente** : relecture des registres à la cadence, **bornée** à une
   fenêtre plus deux cadences ; consommable → envoi ; refusée → fiche
   suivante ; fenêtre dépassée → expiration constatée, fiche suivante.
4. **L'issue** : accusée → protection ; rejet positif sans `oid` ou
   non-envoi prouvé → fiche suivante si le budget le permet ; tout autre
   → arrêt, jamais de seconde ouverture.
5. **La protection** : prix moyen pondéré des fills bruts de l'`oid`
   accusé ; stop au prix de vente représentable à 2 % sous ce prix ;
   `Executor.protect` dimensionne sur la position journalisée ; un rejet se
   repose une fois.

**Un seul arrondi de prix dans la couche.** `representable_price` reçoit
un écart (0,5 % par défaut, inchangé) ; le stop l'appelle côté vente avec
2 %. Aucune seconde règle de précision n'existe.

## Chemin d'erreur

1. **Approbateur humain sans annonce** → refus avant toute fiche.
2. **Marque illisible ou sans l'instrument** → arrêt noté avec sa cause
   (panne ou absence), aucune fiche.
3. **Aucun prix représentable** → refus.
4. **Fiche refusée, ou fenêtre dépassée** → fiche suivante.
5. **Horloge immobile** → arrêt nommé après la borne d'attente.
6. **Issue inconnue ou indéterminée** → arrêt, jamais de seconde ouverture.
7. **Budget épuisé** (trois fiches, deux ouvertures) → arrêt sans exécution.
8. **Prix exécuté illisible, ou stop rejeté deux fois** → la lecture du
   prix est refaite une fois après une cadence, chaque échec noté avec sa
   cause ; puis entrée exécutée mais non protégée, notée ; la mise à plat
   est la livraison suivante.

**Toute sortie non nominale de l'entrée est notée durablement**, avec sa
cause, au journal d'acceptation (`entree_arretee`) : un dictionnaire de
retour se perd, une ligne se relit.

## Interruption

Chaque transition est une ligne durable des registres ou du journal.
Arrêté pendant l'attente, le run laisse une fiche vivante que la reprise
expire ; arrêté après l'envoi, l'intention reste en vol et se reprend par
`reprendre`.

## Reprise

Aucune reprise n'est ajoutée ici : les fins locales et la reprise de
l'écrivain sont celles des livraisons L4a.

## Surfaces jumelles

- **Fermée** : l'arrondi du prix est `representable_price`, pour la fiche
  et pour le stop.
- **Fermée** : les méthodes d'écriture sont celles des écrivains livrés,
  héritées, jamais recopiées.
- **Fermée** : le lecteur de marque est `probe_port._read_mark`, réutilisé.
- **Tenue deux fois, déclarée** : la lecture brute des fills (`px`, `sz`
  par `oid`) — le transport gelé ne remonte que les tailles.

## Doubles nécessaires

La doublure d'exchange du dépôt, étendue dans le test : `accountValue`,
expiration du signataire, stop rejeté sur demande, fills illisibles sur
demande. Un approbateur de test qui décide par le vrai publieur.

## Bloqueur MVP contre dette

**Bloqueur** : aucun envoi sans accord ; aucune seconde ouverture après un
inconnu ; attente bornée ; stop au prix exécuté moins 2 %.

**Dette nommée** : sortie, mise à plat terminale, lectures finales,
comptabilité, kills, rapport — livraison 4 ; répétition complète —
livraison 5.

## Justification de cohésion

Proposer sans attendre, attendre sans envoyer, envoyer sans protéger
laisseraient chacun une fenêtre que la spec interdit ; les budgets se
comptent sur les trois étapes à la fois. Mesure : environ 245 lignes de
module, 5 de l'arrondi partagé, 170 de catalogue (36 mutations).

**Round correctif 1** (BLOCK du gate, run 35245751171, fondé : des échecs
silencieux). Corrigé sur toute la famille, pas champ par champ : les deux
lecteurs rendent leur cause, chaque sortie non nominale est notée, la
lecture du prix exécuté est refaite une fois. Mesure après correctif :
436 lignes de production mesurées pour 420 au cadrage — écart de 16 lignes, tout entier dû au correctif demandé par le gate (causes, notes, relecture et leurs 8 mutations), sous le refus dur de 450 ;
44 mutations (36 + 8).

## Tests d'effet attendus

Envoi et protection nominaux, ordres réellement passés à la doublure ;
fiche et ses estimations ; prix non représentable ; refus puis accord ;
silence et trois expirations ; IOC non apparié puis seconde ouverture ;
deux ouvertures consommées ; issue inconnue ; horloge immobile ; marque
absente ou illisible ; approbateur humain sans annonce ; écrivain unique ;
stop reposé une fois, rejeté deux fois ; prix exécuté illisible, relu
une fois, et pondéré ; chaque arrêt noté avec sa cause.

## Règle d'arrêt

Une mutation survivante, ou une boucle qu'une mutation rend infinie → pas
de merge.

## Garanties et preuves

### Seule une fiche approuvée part, au prix de la fiche, puis se protège
- preuve: `tests/test_l4_canary_entry.py::test_an_approved_fiche_is_sent_then_protected`, `tests/test_l4_canary_entry.py::test_the_fiche_is_the_plan_and_a_dated_mark`, `tests/test_l4_canary_entry.py::test_a_mark_without_representable_price_gives_no_fiche`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `src/openinterests/research/machine/l4/intention.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### L'attente est bornée, et les budgets tiennent
- preuve: `tests/test_l4_canary_entry.py::test_a_refused_fiche_leads_to_a_new_proposal`, `tests/test_l4_canary_entry.py::test_silence_expires_each_fiche_and_nothing_is_sent`, `tests/test_l4_canary_entry.py::test_a_clock_that_does_not_move_ends_the_wait`, `tests/test_l4_canary_entry.py::test_two_consumed_openings_end_the_entry`, `tests/test_l4_canary_entry.py::test_an_unmatched_ioc_allows_a_second_opening`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Jamais de seconde ouverture après un inconnu, et un seul écrivain
- preuve: `tests/test_l4_canary_entry.py::test_an_undetermined_issue_never_allows_a_second_opening`, `tests/test_l4_canary_entry.py::test_the_run_has_a_single_intentions_writer`, `tests/test_l4_canary_entry.py::test_a_human_approver_needs_an_announcement`, `tests/test_l4_canary_entry.py::test_without_a_readable_mark_nothing_is_proposed`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Le stop suit le prix exécuté, reposé une fois
- preuve: `tests/test_l4_canary_entry.py::test_a_rejected_stop_is_placed_again_once`, `tests/test_l4_canary_entry.py::test_a_stop_rejected_twice_stops_the_entry`, `tests/test_l4_canary_entry.py::test_an_unreadable_executed_price_leaves_the_position_unprotected`, `tests/test_l4_canary_entry.py::test_an_executed_price_read_once_unreadable_is_read_again`, `tests/test_l4_canary_entry.py::test_the_executed_price_is_the_weighted_mean_of_this_oid`, `tests/test_l4_canary_entry.py::test_the_acknowledged_oid_is_the_one_of_this_cloid`, `tests/test_l4_canary_entry.py::test_the_mark_is_read_for_this_coin_only`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 44 mutations de l'entrée comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
