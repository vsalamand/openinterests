---
resultat_executable: Le pilote de sonde classe chaque fait de §2ter.5 (R7) dans une classe fermée — établi, négatif, non mesuré — à partir de la table fermée des neuf faits, publie les neuf à plat dans son rapport, traite un rejet à l'entrée et un refus du port comme non mesurés au lieu d'un arrêt ou d'un négatif, et confronte l'autorisation au commit que la sonde lit sur l'arbre.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 339
branches_non_nominales: 4
budget_semantique: 6
base_integree: 3aa5355a3fd0d533345c5dff396b09c303e16eef
fichiers_declares: 9
---

# Tranche — Classer chaque fait de §2ter.5

*Deuxième des trois livraisons du chantier « Réaligner la sonde Hyperliquid
sur le protocole gelé actuel » (mandat Vincent 2026-09-18), après
« Réaligner les contrats de la sonde sur la révision R7 » (#532, merge
`3aa5355`) et avant « Les lectures que chaque fait exige ». Le paquet de
code complet a été écrit d'un trait et mesuré à **622 lignes de
production** contre un refus dur de 450 : il est découpé en deux avant
tout push, et l'état complet reste lisible sur la branche de travail
`r7-complet-wip` (poussée, jamais soumise). Estimation : 339 lignes ici
(mesurées sur le diff scellé à la première soumission, entre la cible de
300 et le refus dur), et environ 300 dans la suivante ; neuf fichiers
ici, douze au plus là — marge de trois fichiers publiée d'avance.
**Mesure à la seconde soumission : 398 lignes** — l'écart de 59 est le
round correctif (les deux lecteurs `_gravest` et `_facts_flat`, le refus
de `_discarded_answer`, trois mutations de plus) ; l'estimation n'est pas
réécrite, et la mesure reste sous le refus dur.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — un rapport de campagne testnet qui classerait négatif ce
qui n'a pas été mesuré (un retour en conception ordonné pour un carnet
vide), ou établi ce qui ne l'est pas, ou qui tournerait sous une
autorisation signée pour un autre commit.

## Incertitude décisionnelle réduite

**Le rapport de la sonde classe-t-il exactement l'ensemble que §2ter.5
nomme, fait par fait, et dit-il « rien n'a été mesuré » quand rien ne
l'a été ?** Avant cette unité, le pilote classait un *scénario* en deux
valeurs : un `Ioc` sans contrepartie valait négatif — donc, lu par
§2ter.5, un retour en conception —, une marge insuffisante arrêtait la
campagne sans publier le scénario, et trois faits portés par un même
ordre partageaient une seule classe. L'addendum 1.7 du contrat de preuve
(§3, §6) exige trois classes par fait et la table fermée des neuf faits ;
cette unité l'implémente sans ajouter une seule lecture d'exchange.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) et capital
maximal risqué pour un verdict : une campagne dont le rapport dit autre
chose que l'ensemble exigé dépense son exposition pour rien.

## Chemin nominal

1. `probe.py` : `FACTS`, table fermée des neuf faits par scénario ; `WHAT`
   — la prose que la ligne `plan` porte — se DÉRIVE de la table par
   `_named`, à l'octet près de la version précédente : le plan gelé ne
   bouge pas, ses empreintes épinglées non plus.
2. `probe_pilot.py` :
   - trois classes (`ESTABLISHED`, `NEGATIVE`, `NOT_MEASURED`) ;
   - `_classify(step, facts, observed)` : une classe par fait, table fermée
     confrontée à `FACTS` — un fait en trop, manquant ou hors classe est un
     refus —, classe du scénario = la plus grave de ses faits ;
   - les cinq procédures rendent leurs faits depuis les observations
     qu'elles faisaient déjà : *C1-repos* ; *C1-repos-sans-accusé* et *C3*
     (retrouvé par `cloid`) puis *C4-repos* ; *C1-exécutable*, puis
     *C4-après-fill* (annulation rejetée et fills retrouvés) et *C2* (fills
     et position relue nulle), les deux derniers non mesurés sans
     exécution ; *C4-concurrence* ; la sonde de mise à plat ;
   - `_NotMeasured` : un rejet à l'entrée sous accusé conservé et un refus
     du port avant l'envoi lèvent « non mesuré » ; la boucle publie le
     scénario avec son motif et continue ; un rejet sous accusé **jeté**,
     lu dans l'`answer` que le témoin a écrite, publie le fait puis
     arrête — le noyau garde l'intention indéterminée et le coin
     immobilisé ;
   - le rapport publie `facts` à plat : les neuf, ce qu'aucun scénario
     n'a classé valant non mesuré, jamais absent ni établi par défaut ;
   - `REQUIRED_AUTHORIZATION` compte neuf noms : `commit`, confronté au
     SHA que la sonde lit sur l'arbre.
3. `probe_port.py` : commentaires réalignés (aucune ligne de code).
4. `scripts/mutate_execution.py` : quatorze mutations `L3-R7` — une par
   garde —, l'ancre de la clôture du chemin de remplissage rendue unique
   par son contexte ; artefact régénéré sur la machine de développement.

**Round correctif (gate QA sur la première soumission, trois constats,
tous fondés)** : un accusé jeté sans `answer` du témoin rendait `None` en
silence — il lève désormais l'inconnu en nommant ce qui manque ; les
lignes du témoin se lisaient par `getattr(..., "_lines", [])` — les trois
lecteurs du pilote accèdent à l'attribut, un témoin qui ne le porte plus
casse bruyamment ; les faits à plat gardaient la classe du premier
scénario qui les portait — `_gravest` applique la même hiérarchie
(négatif > non mesuré > établi) au rapport qu'au scénario. Deux tests
d'effet, trois mutations de plus, campagne régénérée.

## Chemin d'erreur

Quatre branches, quatre actions d'opérateur distinctes :

1. **rejet à l'entrée sous accusé conservé** (marge, contrepartie, autre)
   ou **refus du port** (prix de marque absent, arrondi impossible) — le
   fait est non mesuré, publié avec son motif ; financer, dimensionner ou
   constater le carnet ; la campagne continue ;
2. **rejet à l'entrée sous accusé jeté** — publié puis arrêt nommé :
   financer ou dimensionner, puis relancer ;
3. **classement hors table** — refus du pilote, `BLOCK` : un défaut de
   code, à corriger avant toute campagne ;
4. **autorisation dont le commit diverge** — `NOT_RUN`, zéro transport :
   réécrire l'autorisation sur le commit exact.

## Interruption

Inchangée : toute sortie après l'ouverture de la tentative passe par le
même `finally` — mise à plat L2, coupe-circuit réarmé. Un arrêt sur rejet
jeté prend ce chemin.

## Reprise

Inchangée : la voie d'incident (`recover`) et le lecteur de §6.4 ne sont
pas touchés ; les procédures ne changent aucune ligne qu'elles écrivent.

## Surfaces jumelles

- **La table des faits** est écrite une fois (`probe.FACTS`) ; `WHAT` en
  dérive ; `_classify` la confronte ; le rapport l'aplatit. Un test tient
  l'égalité de `WHAT` avec la dérivation et la liste des neuf.
- **Le nombre de noms de l'autorisation** : `REQUIRED_AUTHORIZATION`
  (code) et `docs/machine/PROBE-AUTHORIZATION.md` (#532) disent neuf ; un
  test tient la longueur.
- **Le catalogue de mutations et `MODULES`** : inchangés dans leur
  couplage ; aucun module ajouté.
- **Non touché** : les quatre fichiers gelés, `transcript.py`,
  `recovery.py`, `flat_proven.py`, `replay.py`, `wiring.py`, la doublure
  `tests/exchange_double.py`, le plan (`INTENTIONS`, empreintes).
- Aucun document actif du workflow n'est modifié.

## Doubles nécessaires

`tests/exchange_double.py`, inchangée, stricte par défaut. Les scènes
neuves sont des sous-classes locales aux tests : `_SansMarge` (rejet pour
marge insuffisante, sur tous les `cloid` ou sur les seuls nommés),
`SansPrixPendant` (aucun prix de marque pendant un scénario nommé).

## Bloqueur MVP contre dette

**Bloqueur** : les trois classes et la table fermée — sans elles, la
première campagne testnet publierait des négatifs pour des faits non
mesurés, et un retour en conception s'en déduirait à tort.

**Dette nommée, checkpoint de fermeture : la livraison suivante** (« Les
lectures que chaque fait exige ») — les lectures que l'addendum 1.7
exige en plus et que cette unité ne fait pas encore : `openOrders` pour
« observé ouvert », l'annulation acceptée dans le prédicat de repos,
l'`oid` de l'accusé jeté comparé à celui relu, la relecture postérieure à
l'annulation, les deux `oid` dans les deux sources de fills, la latence
*C3* reconstruite du transcript, les clôtures déclarées et les deux
observations facultatives. Jusqu'à cette livraison, un ordre au repos
exécuté avant son annulation reste classé négatif ; aucune campagne ne se
lance entre les deux.

## Tests d'effet attendus

- `test_the_facts_table_is_closed_and_names_each_r7_fact_exactly_once`
  (`tests/test_probe.py`) : tombe si un fait disparaît, se dédouble, ou si
  `WHAT` cesse d'être dérivé.
- `test_an_unmatched_crossing_order_is_not_measured_never_a_stop` : tombe
  si un `Ioc` sans contrepartie redevient négatif ou un arrêt.
- `test_an_insufficient_margin_rejection_under_a_kept_ack_is_not_measured` :
  tombe si la marge insuffisante redevient un arrêt.
- `test_an_entry_rejection_under_a_discarded_ack_is_published_then_stops` :
  tombe si le rejet jeté n'est plus lu dans le transcript, si le scénario
  n'est plus publié avant l'arrêt, ou si les faits jamais exercés
  cessent d'être non mesurés à plat.
- `test_a_port_refusal_before_the_send_is_not_measured_and_continues` :
  tombe si un refus du port redevient un arrêt.
- `test_c4_after_fill_requires_the_documented_error` : tombe si
  l'annulation acceptée sur un ordre exécuté cesse de rendre
  *C4-après-fill* négatif pendant que *C1-exécutable* et *C2* restent
  établis.
- `test_the_report_publishes_the_nine_facts_flat`,
  `test_the_classification_refuses_a_fact_outside_the_closed_table` :
  tombent si la table s'ouvre ou si l'agrégation fait passer un non mesuré
  pour établi.
- `test_the_authorization_names_the_commit_the_probe_reads` : tombe si le
  commit sort de l'autorisation.
- `test_a_discarded_send_without_its_witness_answer_is_unknown_never_silent`,
  `test_the_flat_facts_take_the_gravest_class_never_the_first_seen` :
  tombent si l'accusé jeté sans réponse redevient silencieux, si les
  lignes du témoin se lisent par défaut, ou si le rapport garde la
  première classe vue au lieu de la plus grave.
- Les quatorze mutations `L3-R7` du catalogue, chacune tuée au contrôle
  ciblé avant la campagne.

## Règle d'arrêt

L'unité s'abandonne si classer un fait exigeait une lecture d'exchange
que cette tranche ne fait pas (elle appartient à la suivante), si un
octet des quatre fichiers gelés ou de `docs/MACHINE-V2.md` devait bouger,
si le plan gelé changeait d'empreinte, si la mesure du diff scellé
dépassait 450 lignes, ou au second `BLOCK` de la même famille en CI.

## Justification de cohésion

Un seul contrat : l'addendum 1.7 §3 et §6 — les trois classes d'un fait et
la table fermée. Ses preuves en sont inséparables : le classement par fait
n'a de sens qu'avec la troisième classe (sans elle, un rejet à l'entrée
n'a nulle part où aller), la troisième classe n'a de sens qu'avec la table
fermée (sans elle, un fait « non mesuré » ne serait pas retrouvé à plat),
et l'aplatissement du rapport lit les deux. Couper — les classes ici, la
table là — ferait payer deux campagnes de mutations et deux runs pour
deux moitiés dont aucune ne rend un rapport lisible, sans réduire le
risque : l'une publierait des faits sans classe, l'autre des classes sans
faits. Le commit dans l'autorisation est la seule pièce détachable ; il
tient en douze lignes de code et un test, et l'en sortir ferait une
livraison de plus pour un champ.

## Garanties et preuves

### Un rejet à l'entrée ou un refus du port est non mesuré, publié, et la campagne continue
- preuve: `tests/test_probe_pilot.py::test_an_unmatched_crossing_order_is_not_measured_never_a_stop`, `tests/test_probe_pilot.py::test_an_insufficient_margin_rejection_under_a_kept_ack_is_not_measured`, `tests/test_probe_pilot.py::test_a_port_refusal_before_the_send_is_not_measured_and_continues`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Un rejet à l'entrée sous accusé jeté est publié avec son motif, puis arrête ; un accusé jeté sans réponse du témoin est l'inconnu
- preuve: `tests/test_probe_pilot.py::test_an_entry_rejection_under_a_discarded_ack_is_published_then_stops`, `tests/test_probe_pilot.py::test_a_discarded_send_without_its_witness_answer_is_unknown_never_silent`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Chaque fait de §2ter.5 est classé dans une table fermée, et les neuf sont publiés à plat
- preuve: `tests/test_probe.py::test_the_facts_table_is_closed_and_names_each_r7_fact_exactly_once`, `tests/test_probe_pilot.py::test_the_report_publishes_the_nine_facts_flat`, `tests/test_probe_pilot.py::test_the_classification_refuses_a_fact_outside_the_closed_table`, `tests/test_probe_pilot.py::test_the_flat_facts_take_the_gravest_class_never_the_first_seen`, `tests/test_probe_pilot.py::test_c4_after_fill_requires_the_documented_error`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe.py`, `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### L'autorisation nomme le commit que la sonde lit
- preuve: `tests/test_probe_pilot.py::test_the_authorization_names_the_commit_the_probe_reads`, `tests/test_probe_pilot.py::test_an_authorization_naming_extra_or_missing_fields_is_not_run`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Le plan gelé ne change pas d'empreinte, et les quatre fichiers gelés sont intacts
- preuve: `tests/test_probe.py::test_the_plan_digest_is_pinned_to_the_registered_value`, `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe.py`, `tests/test_probe.py`
- autorité: autonome

### Aucune mutation du catalogue ne survit, sur les octets exacts du commit final
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: `survivors` = 0, `measured_on` = les empreintes des modules du commit soumis (tenu par `tests/test_execution_core.py::test_the_mutation_artefact_was_measured_on_this_exact_code`)
- exécution: machine de développement
- fichiers: `docs/machine/MUTATION-EXECUTION.json`, `scripts/mutate_execution.py`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
