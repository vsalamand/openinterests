---
resultat_executable: Un run ouvert propose au plus trois fiches datées, dérivées du plan et d'une marque lue, annonce chacune, attend la décision à la cadence sous une borne, et rend le premier accord consommable — ou un arrêt nommé et noté, sans jamais rien envoyer à l'exchange.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 358
branches_non_nominales: 6
budget_semantique: 5
base_integree: 615b4bef2c53ab20e34fc0e016deaee7139d7958
fichiers_declares: 7
---

# Tranche — Proposer l'entrée du canary et obtenir son accord

*Livraison 3b du lot « Runner canary » (L4b), après « Préparer et ouvrir un
run ». Hors ligne : la doublure d'exchange et un approbateur de test qui
écrit par le vrai publieur. Base réelle : `main` après la 3a.*

**Découpage du 2026-09-17, décidé par Vincent.** « Proposer et protéger
l'entrée » mesurait 499 lignes de production, au-dessus du refus dur de
450 : la tranche se coupe **avant tout effet exchange**. Celle-ci s'arrête
à l'accord ; « Envoyer l'entrée approuvée et poser sa protection » porte
ensemble la consommation, l'envoi IOC, le prix exécuté, le stop et sa
repose — l'envoi n'est jamais séparé de sa garantie de protection.

## Incertitude décisionnelle réduite

**Entre l'ouverture et l'accord, le runner peut-il proposer plus que le
budget, attendre sans fin, annoncer une fiche qui n'est pas celle du plan,
ou sortir sans laisser de trace de sa cause ?** §2quater.2.2 et
§2quinquies.4 fixent le budget de propositions et la fenêtre.

## Métrique primaire

Métrique 6 : le chemin vers le premier fill commence par une fiche
approuvée, publiée, traçable. Métrique 7 protégée : rien n'est envoyé ici,
donc aucune exposition n'est créée.

## Chemin nominal

Un module neuf, `l4/canary_entry.py` :

1. **Un seul écrivain** : `EcrivainCanary` hérite des écrivains livrés —
   proposer, expirer — sous un seul verrou ; la livraison suivante y
   ajoutera l'envoi, sur la même instance.
2. **Un seul taux de stop** : `taux_stop` lit `plan["stop"]["pct"]` ; la
   fiche en tire sa règle et son risque estimé, et la protection de la
   livraison suivante soumettra le stop par la même lecture.
3. **La fiche** : dérivée du plan et d'une marque lue par
   `metaAndAssetCtxs` (prix de marque, pas, funding) ; prix limite par
   l'arrondi unique de la couche ; fenêtre de dix minutes ; `cloid` de la
   séquence ; estimations nommées comme telles.
4. **L'attente** : relecture des registres à la cadence, **bornée** à une
   fenêtre plus deux cadences ; consommable → accord rendu, noté ;
   refusée → fiche suivante ; fenêtre dépassée → expiration constatée,
   fiche suivante. Le rang de départ est un paramètre : la livraison
   suivante reprend la série après une ouverture consommée.
5. **La frontière** : `proposer` entoure l'orchestration ; toute exception
   levée par une étape est notée avec son type et sa cause au journal
   d'acceptation, puis propagée inchangée.

**Un seul arrondi de prix dans la couche.** `representable_price` reçoit
un écart (0,5 % par défaut, inchangé) ; la fiche estime le stop côté vente
avec le taux du plan. Aucune seconde règle de précision n'existe.

## Chemin d'erreur

1. **Approbateur humain sans annonce** → refus levé, noté, propagé.
2. **Taux de stop du plan illisible ou hors de ]0, 1[, ou aucun prix
   représentable** → refus levé, noté, propagé.
3. **Marque illisible ou sans l'instrument** → arrêt rendu, noté avec sa
   cause (panne ou absence), aucune fiche.
4. **Fiche refusée, ou fenêtre dépassée** → fiche suivante.
5. **Horloge immobile** → arrêt nommé après la borne d'attente.
6. **Budget épuisé** (trois fiches) → arrêt sans accord, noté.

## Interruption

Chaque transition est une ligne durable des registres ou du journal.
Arrêté pendant l'attente, le run laisse une fiche vivante que la reprise
expire.

## Reprise

Aucune reprise n'est ajoutée ici : les fins locales et la reprise de
l'écrivain sont celles des livraisons L4a.

## Surfaces jumelles

- **Fermée** : l'arrondi du prix est `representable_price`, pour la fiche
  et pour son estimation de stop.
- **Fermée** : le taux du stop n'a qu'une source, `plan["stop"]["pct"]`,
  lue par `taux_stop` ; aucune constante indépendante n'existe.
- **Fermée** : les méthodes d'écriture sont celles des écrivains livrés,
  héritées, jamais recopiées.
- **Fermée** : le lecteur de marque est `probe_port._read_mark`, réutilisé.
- **Hors de ce module, déclarée** : la construction de l'écrivain précède
  la frontière ; le refus d'une seconde instance relève de l'appelant
  (livraison « Rendre compte d'un run »).

## Doubles nécessaires

La doublure d'exchange du dépôt, étendue dans le test au seul
`accountValue` que l'ouverture lit. Un approbateur de test qui décide par
le vrai publieur. Chaque scène vérifie qu'aucun ordre n'est passé.

## Bloqueur MVP contre dette

**Bloqueur** : aucun envoi ici ; attente bornée ; budget de propositions ;
toute sortie, rendue ou levée, notée avec sa cause ; un seul taux de stop.

**Dette nommée** : la consommation de l'accord, l'envoi IOC, le prix
exécuté, le stop et sa repose — livraison suivante ; sortie, mise à plat,
comptes et rapport ensuite.

## Justification de cohésion

Proposer sans attendre ne produit aucun accord, et attendre sans proposer
n'a rien à juger ; le budget se compte sur les deux à la fois, et la
frontière ne peut pas se poser ailleurs qu'autour de l'orchestration.
Mesure : environ 175 lignes de module, 6 de l'arrondi partagé, 175 de
catalogue (34 mutations). Le découpage vient du refus dur de 450 atteint
par la tranche « Proposer et protéger » (499 lignes mesurées).

## Tests d'effet attendus

Accord nominal, aucun ordre passé à la doublure ; fiche et ses estimations ;
taux du plan annoncé et refusé s'il est inutilisable ; prix non
représentable ; refus puis accord ; silence et trois expirations ; rang de
départ ; horloge immobile ; marque absente ou illisible ; écrivain unique ;
frontière sur le garde, le taux, la fiche, l'écrivain et l'annonce.

## Règle d'arrêt

Une mutation survivante, une boucle qu'une mutation rend infinie, ou un
ordre passé à la doublure → pas de merge.

## Garanties et preuves

### Une fiche approuvée donne un accord, et rien n'est envoyé
- preuve: `tests/test_l4_canary_entry.py::test_an_approved_fiche_gives_an_accord_and_sends_nothing`, `tests/test_l4_canary_entry.py::test_the_fiche_is_the_plan_and_a_dated_mark`, `tests/test_l4_canary_entry.py::test_a_mark_without_representable_price_gives_no_fiche`, `tests/test_l4_canary_entry.py::test_the_mark_is_read_for_this_coin_only`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `src/openinterests/research/machine/l4/intention.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Le taux du stop n'a qu'une source, le plan
- preuve: `tests/test_l4_canary_entry.py::test_the_fiche_announces_the_plan_rate`, `tests/test_l4_canary_entry.py::test_an_unusable_stop_rate_is_refused`, `tests/test_l4_canary_entry.py::test_an_unusable_plan_rate_is_noted_before_it_propagates`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### L'attente est bornée, et le budget de propositions tient
- preuve: `tests/test_l4_canary_entry.py::test_a_refused_fiche_leads_to_a_new_proposal`, `tests/test_l4_canary_entry.py::test_silence_expires_each_fiche_without_accord`, `tests/test_l4_canary_entry.py::test_a_clock_that_does_not_move_ends_the_wait`, `tests/test_l4_canary_entry.py::test_the_proposals_start_where_asked`, `tests/test_l4_canary_entry.py::test_the_run_has_a_single_intentions_writer`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Toute sortie porte sa cause au journal, rendue comme levée
- preuve: `tests/test_l4_canary_entry.py::test_without_a_readable_mark_nothing_is_proposed`, `tests/test_l4_canary_entry.py::test_an_unrepresentable_price_is_noted_before_it_propagates`, `tests/test_l4_canary_entry.py::test_a_human_approver_needs_an_announcement`, `tests/test_l4_canary_entry.py::test_a_refusal_of_the_writer_is_noted`, `tests/test_l4_canary_entry.py::test_a_failing_announcement_is_noted_with_its_type`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_entry.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 34 mutations de la proposition comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
