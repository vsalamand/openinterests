---
resultat_executable: Le lecteur de reprise tient la sortie reduce-only que L2 minte pour une identité engagée hors plan — jamais pour un transcript incohérent —, en exige le sort relu et lui attribue ses fills, et la latence C3 est reconstruite depuis le `t_mono` de la ligne `call place` de l'envoi dont l'accusé a été jeté.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 80
branches_non_nominales: 2
budget_semantique: 6
base_integree: a981e70b21c5a9ba5279003b385b26b92f8e4d4c
fichiers_declares: 12
---

# Tranche — Le lecteur admet la sortie de L2, et C3 part de l'envoi

*Première livraison correctrice après le verdict de revue indépendante
rendu sur `a981e70b21c5a9ba5279003b385b26b92f8e4d4c` (BLOCK avant appel
signé, trois constats). Elle corrige les constats 2 et 3, adjugés VALID,
et ferme la mention résiduelle « dix scénarios ». Le constat 1 (le
redémarrage avec position ouverte, exigé sur testnet par
`docs/MACHINE-V2.md` §2quater.2.3 *(b)*, laissé hors campagne par
l'addendum 1.7 §4.9) est adjugé VALID aussi : sa correction de code est la
livraison suivante, cadrée à part parce qu'elle ajoute un verbe au runner
et une procédure au pilote ; le contrat qui la décrit est écrit ici, dans
l'addendum 1.8, pour qu'une seule autorité porte les trois constats.
Estimation du paquet complet : environ 80 lignes de production ici, 130
dans la suivante ; douze fichiers ici, marge nulle, parce que la
reproduction du constat 3 vit dans le fichier de tests du lecteur et que
la mention « dix scénarios » touche trois fichiers de plus. **Mesure du
diff scellé : 149 lignes de production** (dont 45 de catalogue
de mutations), contre 80 estimées — l'écart vient de ce que la
reproduction a trouvé dans la même famille : le prédicat de sortie qui
cherchait un booléen qu'aucune ligne réelle ne porte, et l'identité
positivement rejetée qui bloquait à jamais ; les deux chiffres restent.
Quatre morceaux QA mesurés pour six déclarés.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une rupture réelle survenant pendant la sortie que L2 minte
finirait en `BLOCK_TERMINAL` sur une trace saine, et une latence C3
publiée plus courte que celle que §2ter.5 définit rendrait « opérable »
un chemin qui ne l'est peut-être pas.

## Incertitude décisionnelle réduite

**Le lecteur de §6.4 peut-il prouver plat après une rupture survenue
pendant, ou après, une sortie reduce-only que L2 a mintée — et la latence
C3 publiée est-elle celle que le texte gelé définit ?** Aujourd'hui, non
sur les deux points : `flat_proven._engaged` tient tout `call place` sans
ligne `plan` antérieure pour un transcript « corrompu ou falsifié », alors
que le port admet la sortie de L2 précisément parce que le plan ne peut
pas la déclarer (contrat 1.2 §6.2, addendum 1.7 §3), et les fills de la
sortie que la reprise elle-même minte sont des orphelins pour §5.6 ; la
latence part de l'`answer` de l'accusé jeté, quand §2ter.5 la définit
« entre l'envoi dont l'accusé a été jeté et la première réponse ».

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : un verdict
`BLOCK_TERMINAL` rendu sur une trace saine est une campagne perdue pour
rien, et une latence sous-estimée est une décision d'opérabilité prise
sur un chiffre faux.

## Chemin nominal

1. `flat_proven.py` : `_engaged` distingue trois cas — une identité du
   plan portée par un `call place` (engagée), un `call place` de sortie
   hors plan (la sortie de L2 : engagée, hors plan), un `call place`
   d'ouverture hors plan (incohérent, inchangé). Les sorties de la reprise
   elle-même sont lues dans le transcript de récupération. Chaque sortie
   exige une `answer orderStatus` terminale portant un `oid` après la
   dernière neutralisation ; ses `oid` entrent dans l'attribution des
   fills (§5.6) et dans le contrôle des ordres encore ouverts. Une
   identité positivement rejetée avant la rupture (`answer` de classe
   `rejected`, conforme à son empreinte) est réglée par ce rejet.
2. `recovery.py` : `is_an_exit` — le prédicat lu sur ce que le port
   écrit, la règle de prix des clôtures, jamais un booléen (§3.4) — et
   `exit_identities` ; les lectures de clôture interrogent `orderStatus`
   pour chaque `cloid` du plan **et** chaque sortie — de la tentative
   rompue comme de la reprise.
3. `probe_pilot.py` : `_indexing_latency` prend pour origine le `t_mono`
   de la ligne `call place` de l'envoi ; `lower` reste le dernier
   `unknownOid` qui précède, ou zéro.
4. Addendum 1.8 du contrat de preuve : §1 l'origine de C3 ; §2 la sortie
   de L2 comme identité engagée hors plan ; §3 le redémarrage avec
   position ouverte mesuré par un redémarrage **provoqué** dans un run
   dédié, repris par la voie d'incident et prouvé par §6.4 — contrat de
   la livraison suivante.
5. Mention « dix scénarios » fermée dans `probe.py`, `probe_pilot.py`,
   `tests/test_probe.py`, `tests/test_probe_pilot.py`,
   `tests/test_machine_flat_proven.py` ; les documents historiques
   (`L3-PLAN.md`, `EXECUTION-PROPRIETES.md` §historique, contrat 1.2)
   racontent l'époque à dix et ne changent pas ; la ligne du plan externe
   §4.3 change dans la livraison suivante, qui réécrit ce plan.
6. `scripts/mutate_execution.py` : sept mutations `L3-R7`, et les suites
   du lecteur de reprise (`test_machine_flat_proven.py`,
   `test_machine_recovery.py`) portées dans l'arbre de campagne — la
   première campagne les laissait dehors, et les six mutations de
   `flat_proven.py` / `recovery.py` survivaient sans qu'aucun test tourne ;
   artefact régénéré sur la machine de développement.

## Chemin d'erreur

Deux branches, deux actions d'opérateur :

1. **sortie sans sort relu** — la sortie de L2 répond `unknownOid` au
   terme du budget, ou reste ouverte : `ARMED`, puis `BLOCK_TERMINAL` par
   la voie d'incident ; Vincent décide (même règle que toute identité
   engagée, addendum 1.5 §2) ;
2. **ouverture hors plan** — un `call place` non reduce-only sans ligne
   `plan` : transcript incohérent, inchangé, trace à examiner.

## Interruption

Inchangée : le lecteur est pur, il ne s'interrompt pas ; la reprise garde
son ordre (ancrer, témoigner, inventorier, mettre à plat, lire).

## Reprise

C'est l'objet : après une rupture pendant la sortie de L2, `recover` met
à plat sans condition, lit le sort de la sortie rompue, et §6.4 conclut
sur la position relue nulle et l'attribution de tous les fills.

## Surfaces jumelles

- **Le prédicat « sortie reduce-only »** vit une fois, dans
  `recovery.exit_identities`, et le lecteur l'emprunte ; `_is_reduce_only`
  de `flat_proven` reste le prédicat d'EFFET sur une question donnée.
- **Aucun document actif modifié** : le plan externe et le pilotage
  changent dans la livraison suivante, seule à pouvoir décrire le verbe
  qu'elle ajoute.
- **Non touché** : les quatre fichiers gelés, `docs/MACHINE-V2.md`,
  `transcript.py`, `probe_port.py`, `replay.py`, la doublure, le plan et
  ses empreintes.

## Doubles nécessaires

`tests/exchange_double.py`, inchangée, stricte ; `crash_harness.py`
pour tuer la campagne à l'instant exact — après la ligne `call place`
reduce-only de la mise à plat finale, et après un fill laissant une
position ouverte.

## Bloqueur MVP contre dette

**Bloqueur** : les deux corrections — sans elles, la voie d'incident
bloque à tort sur la trace la plus probable après un fill, et C3 publie
une latence qui n'est pas celle du texte gelé.

**Dette nommée** : le constat 1 — le redémarrage avec position ouverte,
provoqué — est la livraison suivante (contrat écrit ici, addendum 1.8
§3) ; fermeture : son merge, avant toute campagne. Une identité engagée
dont l'ordre est parti sans accusé et répond `unknownOid` au terme du
budget bloque toujours, sortie de L2 comprise : c'est la doctrine de
l'addendum 1.5, gardée telle quelle.

## Tests d'effet attendus

Chaque correctif retiré fait tomber son test : la campagne tuée juste
après la ligne `call place` reduce-only de L2 redevient « incohérente » ;
la reprise qui solde une position réelle laisse un fill orphelin si les
sorties ne portent plus leurs `oid` ; une sortie sans statut terminal relu
passe si les lectures de clôture l'ignorent ; une ouverture hors plan
passe si le prédicat reduce-only disparaît ; une sortie que le journal a
perdue n'est plus relue si les lectures de clôture l'ignorent ; un rejet
positif qui ne règle plus rien, ou un accusé accepté pris pour un rejet,
fait bloquer ou laisse un orphelin ; la latence reculée à l'accusé fait
tomber le test C3. Les sept mutations `L3-R7`, chacune tuée au contrôle
ciblé avant la campagne (les scènes horodatent leurs fills dans la
fenêtre de §5.6, que la doublure laissait hors de portée).

## Règle d'arrêt

L'unité s'abandonne si la correction exigeait un octet des quatre
fichiers gelés ou de `docs/MACHINE-V2.md`, une modification de
`probe_port.py` ou de `transcript.py`, si la mesure du diff scellé
dépassait 450 lignes, ou au second `BLOCK` de la même famille en CI.

## Garanties et preuves

### Une rupture pendant la sortie que L2 minte se prouve plate, et une ouverture hors plan reste incohérente
- preuve: `tests/test_machine_flat_proven.py::test_a_crash_during_the_l2_exit_is_proven_flat_not_incoherent`, `tests/test_machine_flat_proven.py::test_a_place_call_without_its_plan_line_leaves_armed`, `tests/test_machine_flat_proven.py::test_an_l2_exit_without_a_terminal_status_proves_nothing`, `tests/test_machine_flat_proven.py::test_an_exit_the_journal_lost_is_still_read_at_closing`, `tests/test_machine_flat_proven.py::test_a_positively_rejected_identity_is_settled_by_its_rejection`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/flat_proven.py`, `src/openinterests/research/machine/recovery.py`, `tests/test_machine_flat_proven.py`
- autorité: autonome

### La reprise qui solde une position réelle attribue le fill de sa propre sortie
- preuve: `tests/test_machine_flat_proven.py::test_a_recovery_that_exits_a_real_position_is_proven_flat`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/flat_proven.py`, `src/openinterests/research/machine/recovery.py`, `tests/test_machine_flat_proven.py`
- autorité: autonome

### La latence C3 part de la ligne `call place` de l'envoi
- preuve: `tests/test_probe_pilot.py::test_c3_latency_is_reconstructed_from_the_transcript`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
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
