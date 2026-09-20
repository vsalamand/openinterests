---
resultat_executable: Le runner expose le verbe `restart`, qui ouvre une position réelle par l'ordre traversant de `remplissage-clos` dans un run dédié, écrit la déclaration durable du redémarrage provoqué, puis meurt sur une ligne `call` sans réponse — la voie d'incident `recover` reprend la tentative rompue et le lecteur de §6.4 en prouve la position nulle, ce qui est la mesure « §2ter.2.6 exécuté après un redémarrage du processus avec position ouverte ».
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 140
branches_non_nominales: 3
budget_semantique: 6
base_integree: 4ac9e3a28d216a20fa7c10f06d8e87be62c95de3
fichiers_declares: 11
---

# Tranche — Le redémarrage avec position ouverte, provoqué

*Seconde livraison correctrice après le verdict de revue indépendante sur
`a981e70b21c5a9ba5279003b385b26b92f8e4d4c` : elle met en code le constat 1
(VALID, bloquant) sous le contrat écrit par la première — addendum 1.8 §3
du contrat de preuve L3. Paquet estimé au cadrage de la première : 130
lignes ; ici 140, dont une quarantaine de catalogue de mutations. Onze
fichiers, marge d'un ; la page de pilotage y entre, ce qui évite une
livraison documentaire de plus, et le fichier de tests du lecteur de
reprise y entre pour une raison de campagne (recherche de rupture bornée,
voir « Surfaces jumelles »). **Mesure du diff scellé : 186 lignes de
production** contre 140 estimées — l'écart est le catalogue (six
mutations à ancres longues, une ancre d'une mutation antérieure réécrite)
et deux scènes de refus que le contrôle ciblé a exigées (position relue
nulle après exécution, ordre relu annulé après un accusé `filled`) ; les
deux chiffres restent. Trois morceaux QA mesurés pour six déclarés.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire hors ligne — sur testnet, une position d'essai laissée ouverte
par un processus mort**, ce qui est exactement l'état que la mesure exige
et que la voie d'incident, déjà livrée et relue, solde.

## Incertitude décisionnelle réduite

**La sonde de mise à plat peut-elle mesurer « §2ter.2.6 exécuté après un
redémarrage du processus avec position ouverte » sans attendre une panne ?**
`docs/MACHINE-V2.md` §2quater.2.3 *(b)* et *(c)* et §2quater.6 (ligne L3,
point 4) l'exigent sur testnet avant le canary ; une propriété de classe C
non mesurée ferme la porte pré-live. L'addendum 1.7 §4.9 la laissait à une
rupture réelle future — une précondition planifiée ne se remet pas à un
accident. Cette unité la provoque, dans un run dédié, et la prouve par le
lecteur de §6.4 déjà livré.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la seule
mesure de classe C que la campagne ne pouvait pas produire devient
productible, et la porte pré-live cesse d'être fermée par construction.

## Chemin nominal

1. `probe_pilot.py` : `Pilot(die=os._exit)` ; `run(restart=True)` partage
   toute l'ouverture d'une campagne (autorisation, câblage unique,
   prélecture, genèse, témoin de compte) puis `_provoke_restart` : ligne
   `plan` de `remplissage-clos`, envoi de l'ordre traversant par L1,
   `oid` de l'accusé relu du journal, statut terminal *Exécuté* relu,
   position relue **non nulle**, déclaration durable `restart.json`
   (commit, run, tentative, `cloid`, `oid`, position, date), ligne `call
   clearinghouseState` écrite par le port — et `die(75)` à la place de la
   lecture : le processus meurt là, sans mise à plat ni réarmement, comme
   une panne le laisserait. Aucun autre chemin du pilote n'appelle `die`.
2. `probe_run.py` : cinquième verbe `restart` — mêmes arguments que `run`
   sans montant de retrait ; refuse un candidat qui ne porte pas le suffixe
   `@redemarrage` (identités distinctes de celles de la campagne, comme le
   rejeu de §6.5) ; code de sortie 75 par la mort du processus. `recover`
   écrit `verdict.json` dans le répertoire de tentative — la mesure est
   publiée sur le disque, pas seulement imprimée.
3. `docs/machine/PLAN-EXECUTION-EXTERNE.md` : §1 (ligne 9 et dernier
   paragraphe), §4.1 chemin de redémarrage provoqué et codes de sortie,
   §4.2 fichiers, §4.3 (cinq scénarios, puis le run de redémarrage),
   précondition de fenêtre Δ entre les deux runs ; `docs/PILOTAGE.md` §4
   dit les trois constats corrigés.
4. `scripts/mutate_execution.py` : six mutations `L3-R7` ; artefact
   régénéré sur la machine de développement.

## Chemin d'erreur

Trois branches, trois actions d'opérateur :

1. **rien à laisser ouvert** — rejet à l'entrée, ordre traversant non
   exécuté, position relue nulle : `_Blocked`, mise à plat finale,
   `BLOCK` publié ; l'opérateur regarde le compte ou le carnet, aucune
   provocation n'a eu lieu ;
2. **candidat sans suffixe** — `REFUS` avant tout câblage ; l'opérateur
   corrige la commande ;
3. **reprise non probante** — `recover` rend `BLOCK_TERMINAL` (sortie
   `unknownOid`, position résiduelle) : la mesure n'est pas établie,
   Vincent décide ; aucun retour en conception n'est ordonné.

## Interruption

C'est l'objet : la mort du processus est l'interruption provoquée. Toute
autre sortie après l'ouverture — blocage, exception — repasse par le même
`finally` et la mise à plat finale, inchangé.

## Reprise

La voie d'incident, inchangée : `recover` (genesis confronté, queue de
journal isolée, mise à plat L2 inconditionnelle, lectures de clôture) puis
le lecteur de §6.4 avec un budget épuisé. `FLAT_PROVEN` = mesure établie ;
la sortie que la reprise minte est une identité engagée (addendum 1.8 §2).

## Surfaces jumelles

- **Documents actifs modifiés** : `docs/PILOTAGE.md` §4 (l'état des trois
  constats) ; `docs/machine/PLAN-EXECUTION-EXTERNE.md` décrit le runner qui
  existe, verbe compris.
- **Le code de sortie 75 et le suffixe `@redemarrage`** vivent une fois
  chacun dans `probe_run.py` ; le plan externe les cite, un test les lit.
- **La campagne de mutations porte désormais la suite du runner et le
  harnais lui-même** (`CARRIED`), sans quoi les mutations de
  `probe_run.py` survivaient sans qu'un test tourne ; la recherche de
  rupture des scènes du lecteur (`tests/test_machine_flat_proven.py`)
  s'arrête dès qu'une campagne se termine sans panne, sans quoi une
  mutation qui rend l'instant visé inatteignable dépassait le délai du
  harnais et abortait la campagne entière ; les scènes de mort injectée
  relâchent le harnais même quand aucune mort n'était attendue.
- **Non touché** : les quatre fichiers gelés, `docs/MACHINE-V2.md`,
  `recovery.py`, `flat_proven.py`, `transcript.py`, `probe_port.py`,
  `probe.py` (plan et empreintes inchangés), la doublure.

## Doubles nécessaires

`tests/exchange_double.py`, inchangée, stricte ; `crash_harness.py` :
en tests, `die` lève `SimulatedCrash` après avoir armé le harnais à budget
nul, de sorte que le `finally` ne puisse rien écrire — l'état laissé est
celui d'un processus mort, journal et exchange compris.

## Bloqueur MVP contre dette

**Bloqueur** : sans cette unité, la porte pré-live ne peut pas verdir
(§2quater.6 : toute propriété de classe C non mesurée).

**Dette nommée** : la séparation de `Δ = 24 h` entre le run de
redémarrage et la campagne (ou deux comptes) est une précondition du plan
externe, pas du code — fermeture : à la première campagne, dans le
calendrier des deux runs. Le sous-cas « accusé perdu » reste celui du
scénario `flat` de la campagne.

## Tests d'effet attendus

Chaque comportement retiré fait tomber son test : `die` non appelé laisse
la position soldée par le `finally` et le transcript cohérent ; la
position nulle ou l'ordre non exécuté qui ne bloquent plus font mourir
sans position ; la déclaration non écrite ; le candidat sans suffixe
accepté ; `verdict.json` non écrit ; un verbe de moins. Les six mutations
`L3-R7`, chacune tuée au contrôle ciblé avant la campagne.

## Règle d'arrêt

L'unité s'abandonne si la provocation exigeait un octet des quatre
fichiers gelés ou de `docs/MACHINE-V2.md`, une modification de
`recovery.py`, `flat_proven.py`, `probe_port.py` ou `probe.py`, un
second chemin de sortie du pilote qui ne repasse pas par la mise à plat,
si la mesure du diff scellé dépassait 450 lignes, ou au second `BLOCK` de
la même famille en CI.

## Garanties et preuves

### Le redémarrage provoqué laisse une position ouverte, un transcript rompu et une déclaration durable, et la voie d'incident le prouve plat
- preuve: `tests/test_probe_pilot.py::test_a_provoked_restart_leaves_a_position_open_and_recovery_proves_it_flat`, `tests/test_probe_pilot.py::test_a_restart_without_an_open_position_does_not_die`, `tests/test_probe_pilot.py::test_a_restart_whose_position_reads_null_does_not_die`, `tests/test_probe_pilot.py::test_a_restart_whose_order_did_not_execute_does_not_die`, `tests/test_probe_pilot.py::test_the_nominal_campaign_never_calls_die`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Le verbe `restart` n'existe que sous son suffixe, meurt avec le code 75, et `recover` publie son verdict
- preuve: `tests/test_probe_run.py::test_the_runner_exposes_exactly_five_verbs`, `tests/test_probe_run.py::test_restart_refuses_a_candidate_without_the_suffix_before_any_wiring`, `tests/test_probe_run.py::test_restart_dies_with_the_restart_exit_code`, `tests/test_probe_run.py::test_recover_publishes_its_verdict_on_disk`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_run.py`, `tests/test_probe_run.py`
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
