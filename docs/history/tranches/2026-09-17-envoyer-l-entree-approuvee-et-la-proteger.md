---
resultat_executable: Une fiche approuvée est consommée et envoyée en IOC au prix de la fiche, son prix exécuté est lu par oid — relu une fois s'il manque —, et le stop est posé au taux du plan sous ce prix, reposé une fois sur rejet ; une seconde ouverture ne suit qu'un rejet positif sans oid ou un non-envoi prouvé, et chaque fin porte sa cause au journal.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 321
branches_non_nominales: 7
budget_semantique: 5
base_integree: 3dc7394715da833e03f2bf23e15ad1ab90d9d199
fichiers_declares: 6
---

# Tranche — Envoyer l'entrée approuvée et poser sa protection

*Livraison 3c du lot « Runner canary » (L4b), sur le `main` qui contient
« Proposer l'entrée du canary et obtenir son accord » (#515). Hors ligne :
la doublure d'exchange à carnet, un approbateur de test qui écrit par le
vrai publieur.*

**L'envoi ne se sépare jamais de sa garantie** (règle de Vincent au
découpage) : ce qui consomme l'accord envoie l'ordre, lit le prix exécuté
et pose le stop, dans la même livraison et le même appel.

## Incertitude décisionnelle réduite

**Entre l'accord et la protection, le runner peut-il envoyer plus que ce
qui a été approuvé, relancer après un inconnu, ou laisser une position
ouverte sans stop sans le dire ?** §2quater.2.2 fixe le budget
d'ouvertures et les conditions d'une seconde ; §2quinquies.4 lie le stop
au prix exécuté.

## Métrique primaire

Métrique 6 : le premier fill de la machine n'arrive que par une fiche
approuvée, publiée, consommée. Métrique 7 protégée : la fenêtre non
protégée est bornée par le stop posé à l'accusé, et toute protection
manquante est une fin nommée.

## Chemin nominal

Dans `l4/canary_entry.py`, au-dessus des fins livrées :

1. **Un seul écrivain** : `EcrivainCanary` hérite en plus de
   `ApprovedOrderRunner` — proposer, expirer, consommer et envoyer sous le
   même verrou, sur la même instance.
2. **`entrer`** enchaîne les accords de `_proposer` : consomme, envoie,
   note l'issue, protège si elle est accusée, reprend la série au rang
   suivant si elle est poursuivable.
3. **`prix_execute`** : le prix moyen pondéré des fills bruts de l'`oid`
   accusé, TOTAL comme les lecteurs livrés — `(prix, cause)`.
4. **`proteger`** : le prix exécuté relu une fois après une cadence s'il
   manque ; le stop au taux du plan sous ce prix, par l'arrondi unique de
   la couche ; `Executor.protect` dimensionne sur la position journalisée ;
   un rejet se repose une fois.

## Chemin d'erreur

1. **Aucun accord** (refus, expiration, marque, fiche, annonce, garde,
   attente, budget) → la fin des livraisons précédentes, rendue telle
   quelle, rien n'est envoyé.
2. **Issue inconnue ou indéterminée** → arrêt nommé, jamais de seconde
   ouverture.
3. **Rejet positif sans `oid` ou non-envoi prouvé** → fiche suivante, dans
   la limite du budget.
4. **Budget d'ouvertures épuisé** (deux) → arrêt nommé sans exécution.
5. **Prix exécuté illisible, ou `oid` accusé introuvable** → relu une fois,
   chaque échec noté, puis entrée exécutée mais non protégée, nommée.
   Sans `oid`, aucun prix n'est attribué : le filtre retiendrait les fills
   sans cette clé et le stop se poserait sur un prix étranger.
6. **Stop non représentable** → aucun ordre de protection, fin nommée.
7. **Stop rejeté deux fois** → entrée exécutée mais non protégée, nommée.

## Interruption

Chaque transition est une ligne durable des registres ou du journal.
Arrêté après l'envoi, l'intention reste en vol et se reprend par
`reprendre` (L4a).

## Reprise

Aucune reprise n'est ajoutée ici ; la mise à plat terminale est la
livraison suivante.

## Surfaces jumelles

- **Fermée** : la frontière de l'imprévu est écrite UNE fois, `frontiere`,
  et sert la proposition comme l'entrée — la duplication qu'aurait
  introduite cette livraison est retirée.
- **Fermée** : le taux du stop reste `plan["stop"]["pct"]`, lu par
  `taux_stop` — la fiche l'annonce, la protection le soumet.
- **Fermée** : l'arrondi du prix est `representable_price`, pour la fiche
  et pour le stop.
- **Fermée** : les méthodes d'écriture sont celles des écrivains livrés,
  héritées, jamais recopiées.
- **Tenue deux fois, déclarée** : la lecture brute des fills (`px`, `sz`
  par `oid`) — le transport gelé ne remonte que les tailles.

## Doubles nécessaires

La doublure des fins, étendue : expiration du signataire, stop rejeté sur
demande, fills illisibles sur demande. Chaque scène relit les ordres
réellement passés — prix, taille, type, réduction.

## Bloqueur MVP contre dette

**Bloqueur** : aucun envoi sans accord ; aucune seconde ouverture après un
inconnu ; stop au prix exécuté et au taux du plan ; toute protection
manquante nommée.

**Dette nommée** : sortie, mise à plat terminale, lectures finales,
comptabilité, rapport — livraisons suivantes ; répétition complète hors
ligne ensuite.

**Aucun appelant en production, et c'est voulu** : `entrer` n'est appelé
par rien aujourd'hui. Son premier appelant sera `derouler`, dans
« Dérouler un run du canary et en rendre compte » ; la commande opérateur
de la répétition hors ligne en sera le point d'entrée. Jusque-là, ce code
n'est exercé que par ses scènes — comme `proposer` avant lui.

## Justification de cohésion

Envoyer sans poser le stop laisserait une position nue que la spec
interdit, et poser un stop sans avoir envoyé n'a pas d'objet : les deux
sont une seule transition, et le budget d'ouvertures se compte sur elle.
Mesure : environ 150 lignes de module et 150 de catalogue (35 mutations).
Sous la cible de 300.

**Round correctif 1** (BLOCK du gate, run 35280093603, fondé) : sans `oid`
accusé, `prix_execute` comparait `f.get("oid") == None` et retenait tout
fill dépourvu de cette clé — un prix « exécuté » étranger à l'ordre, sans
cause et sans exception, sur lequel le stop se posait. Reproduit, refusé à
la source ; une scène et deux mutations de plus (37), et la question du
second constat — qui appelle `entrer` — est répondue ci-dessus. Mesure
après correctif : 321 lignes de production pour 298 au cadrage, l'écart
étant ce correctif. Sous la cible de 300 au cadrage, sous le refus dur de
450 après.

## Tests d'effet attendus

Envoi et protection nominaux, ordres réellement passés à la doublure ; le
stop soumis suit le taux du plan ; IOC non apparié puis seconde ouverture ;
deux ouvertures consommées ; issue inconnue ; aucune fiche approuvée
n'atteint l'exchange sans accord ; stop reposé une fois, rejeté deux fois ;
prix exécuté illisible, relu une fois, pondéré, et ses causes ; stop non
représentable ; `oid` accusé ; écrivain unique ; imprévu de l'envoi.

## Règle d'arrêt

Une mutation survivante, une position ouverte sans fin nommée, ou un ordre
passé sans accord → pas de merge.

## Garanties et preuves

### Seule une fiche approuvée part, au prix de la fiche, puis se protège
- preuve: `tests/test_l4_canary_envoi.py::test_an_approved_fiche_is_sent_then_protected`, `tests/test_l4_canary_envoi.py::test_the_submitted_stop_follows_the_plan_rate`, `tests/test_l4_canary_envoi.py::test_a_fiche_without_accord_never_reaches_the_exchange`, `tests/test_l4_canary_envoi.py::test_the_run_has_a_single_intentions_writer`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_envoi.py`
- autorité: autonome

### Jamais de seconde ouverture après un inconnu, et le budget tient
- preuve: `tests/test_l4_canary_envoi.py::test_an_unmatched_ioc_allows_a_second_opening`, `tests/test_l4_canary_envoi.py::test_two_consumed_openings_end_the_entry`, `tests/test_l4_canary_envoi.py::test_an_undetermined_issue_never_allows_a_second_opening`, `tests/test_l4_canary_envoi.py::test_the_acknowledged_oid_is_the_one_of_this_cloid`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_envoi.py`
- autorité: autonome

### Le stop suit le prix exécuté, reposé une fois, et toute absence est nommée
- preuve: `tests/test_l4_canary_envoi.py::test_a_rejected_stop_is_placed_again_once`, `tests/test_l4_canary_envoi.py::test_a_stop_rejected_twice_ends_the_entry_unprotected`, `tests/test_l4_canary_envoi.py::test_an_unreadable_executed_price_leaves_the_position_unprotected`, `tests/test_l4_canary_envoi.py::test_an_executed_price_read_once_unreadable_is_read_again`, `tests/test_l4_canary_envoi.py::test_an_unrepresentable_stop_is_never_submitted`, `tests/test_l4_canary_envoi.py::test_without_an_acknowledged_oid_no_price_is_attributed`, `tests/test_l4_canary_envoi.py::test_the_executed_price_is_the_weighted_mean_of_this_oid`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_envoi.py`
- autorité: autonome

### L'imprévu de l'envoi passe par la même frontière, écrite une fois
- preuve: `tests/test_l4_canary_envoi.py::test_an_unforeseen_error_of_the_send_is_named_and_propagated`, `tests/test_l4_canary_fins.py::test_an_unforeseen_error_is_named_and_propagated`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_entry.py`, `tests/test_l4_canary_envoi.py`, `tests/test_l4_canary_fins.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 37 mutations de l'envoi et de la protection comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
