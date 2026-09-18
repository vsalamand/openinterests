---
resultat_executable: Le pilote de sonde fait, pour chaque fait de §2ter.5 (R7), les lectures que l'addendum 1.7 exige — ordre au repos observé ouvert dans `openOrders`, annulation acceptée, `oid` de l'accusé jeté confronté à celui relu, relecture postérieure à l'annulation tardive, fills des deux `oid` dans les deux sources, latence C3 reconstruite du transcript, clôtures déclarées et observations facultatives — et le plan externe comme le pilotage disent la dette R7 fermée.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 312
branches_non_nominales: 3
budget_semantique: 6
base_integree: BASE_A_REMPLIR
fichiers_declares: 10
---

# Tranche — Les lectures que chaque fait exige

*Troisième et dernière livraison du chantier « Réaligner la sonde
Hyperliquid sur le protocole gelé actuel » (mandat Vincent 2026-09-18),
après « Réaligner les contrats de la sonde sur la révision R7 » (#532) et
« Classer chaque fait de §2ter.5 ». Le paquet de code complet mesurait 622
lignes de production : il a été découpé en deux avant tout push ; cette
moitié mesure 312 lignes sur le diff scellé, entre la cible de 300 et le
refus dur de 450, et porte sa justification de cohésion. Dix fichiers,
marge de deux.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une campagne testnet qui publierait « établi » sur un fait
dont une lecture manque (un ordre au repos jamais relu dans `openOrders`,
des fills lus dans une seule source, une latence qui n'est qu'un
compteur), ou qui s'arrêterait sur une observation que R7 déclare
facultative.

## Incertitude décisionnelle réduite

**Chaque fait de §2ter.5 est-il établi par les lectures que l'addendum 1.7
nomme, et par elles seules ?** La livraison précédente classait les faits
depuis les lectures que le pilote faisait déjà ; il en manquait sept, et
deux comportements contredisaient R7 : un ordre au repos exécuté avant
son annulation arrêtait la campagne, et la position ouverte par la
concurrence survivait jusqu'à la sonde de mise à plat. Cette unité fait
les lectures manquantes et publie les deux observations facultatives.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) et capital
maximal risqué pour un verdict : une campagne dont un fait est déclaré
établi sans sa lecture dépense son exposition pour une preuve qu'elle
n'a pas.

## Chemin nominal

1. `probe.py` : clôture reduce-only **déclarée et conditionnelle** sur
   `repos-annule`, `repos-accuse-perdu` et `concurrence` (addendum 1.7
   §3) — émise seulement si une position existe, attribuable par `oid`
   (§5.6), « jamais engagée » sinon (addendum 1.5). Le plan change
   d'empreinte ; les deux empreintes épinglées sont réécrites, et le
   recensement compte neuf intentions.
2. `probe_pilot.py`, chemin de repos (addendum 1.7 §4.1, §4.2, §4.4) :
   `orderStatus` de classe vivante **et** `openOrders` portant l'`oid` de
   l'accusé (lecture d'état du transport gelé, attente bornée) ;
   annulation **acceptée** dans le prédicat ; pour l'accusé jeté, l'`oid`
   relu confronté à celui de l'`answer` que le témoin a écrite ;
   observations **repos → exécuté** et **fill partiel naturel** : fait de
   repos non mesuré, clôture déclarée émise, position relue nulle.
3. Chemin de remplissage (§4.5 à §4.7) : relecture terminale **postérieure**
   à l'annulation tardive ; *C4-après-fill* exige l'erreur documentée et
   les fills de l'ouverture ; *C2* exige les fills de l'ouverture **et de
   la clôture** dans `userFillsByTime` **et** dans `userFills` — un
   historique au plafond rend *C2* non mesuré, jamais établi.
4. Concurrence (§4.8) : si l'ordre s'est exécuté, clôture déclarée et
   position relue nulle avant le scénario suivant.
5. *C3* (§4.3) : latence reconstruite au verdict depuis le transcript relu
   — `t_mono` de la première `answer orderStatus` hors `unknownOid` moins
   celui de l'`answer` de l'accusé jeté, bornée par le sondage précédent —
   publiée avec le nombre de relectures.
6. `scripts/mutate_execution.py` : treize mutations `L3-R7`, une par
   lecture ou par prédicat ; artefact régénéré sur la machine de
   développement.
7. `docs/machine/PLAN-EXECUTION-EXTERNE.md` §1 et §4.6 et
   `docs/PILOTAGE.md` §4 : la dette R7 est fermée par les trois
   livraisons ; le plan décrit le runner qui existe.

## Chemin d'erreur

Trois branches, trois actions d'opérateur :

1. **fait négatif** — `openOrders` sans l'`oid`, annulation refusée sur un
   ordre ouvert, `oid` relu différent de l'accusé jeté, annulation acceptée
   sur un ordre exécuté, un `oid` absent d'une source de fills : publié,
   campagne poursuivie ; l'action est celle de §2ter.5, retour en
   conception ;
2. **fait non mesuré** — observation facultative survenue, `userFills` au
   plafond : publié, campagne poursuivie ; rien à corriger dans la
   conception ;
3. **inconnu** — position non relue nulle après une clôture déclarée,
   lecture d'état ou de fills illisible : `BLOCK`, mise à plat L2,
   coupe-circuit armé ; Vincent décide.

## Interruption

Inchangée : le même `finally` pour toute sortie après l'ouverture ; une
clôture déclarée qui ne solde pas arrête sur « position non nulle ».

## Reprise

Inchangée : la voie d'incident et le lecteur de §6.4 ne sont pas
touchés ; les clôtures déclarées sont des intentions ordinaires du plan
pour eux — engagées si envoyées, jamais engagées sinon.

## Surfaces jumelles

- **Nommés, documents actifs modifiés** : `docs/PILOTAGE.md`.
- **Le plan externe** `docs/machine/PLAN-EXECUTION-EXTERNE.md` §1 et §4.6
  disent la même chose que `docs/PILOTAGE.md` §4 A — la dette R7 est
  fermée par trois livraisons nommées — et renvoient à l'addendum 1.7 sans
  le recopier.
- **Les empreintes du plan** : épinglées dans `tests/test_probe.py`,
  recalculées par la sonde ; le test tombe dans les deux sens.
- **Le plafond d'appels** du chemin nominal passe de 120 à 140 dans le
  test qui le compte (mesuré à 121 : `openOrders`, la relecture
  postérieure, la seconde source de fills, la clôture de la concurrence).
- **Non touché** : les quatre fichiers gelés, `transcript.py`,
  `recovery.py`, `flat_proven.py`, `replay.py`, `wiring.py`,
  `probe_port.py`, la doublure.

## Doubles nécessaires

`tests/exchange_double.py`, inchangée, stricte par défaut. Les scènes
neuves sont des sous-classes locales aux tests : `openOrders` muet,
annulation refusée mais annulée, `orderStatus` rendant un autre `oid`,
index sans l'`oid` de la clôture, `userFills` muet, historique au plafond,
sortie inerte à la troisième sortie.

## Bloqueur MVP contre dette

**Bloqueur** : les lectures manquantes — sans elles, un fait établi par le
rapport ne l'est pas par les lignes que l'addendum 1.7 exige.

**Dette nommée** :
- le sous-cas « redémarrage avec position ouverte » de la sonde de mise
  à plat n'est mesurable que par la voie d'incident sur une rupture
  réelle (addendum 1.7 §4.9) — fermeture : première rupture réelle, ou
  mandat distinct de provocation contrôlée ;
- chaque ordre au repos reçoit une seconde annulation au moment où le
  pilote solde le scénario, parce que le noyau ne clôt jamais une
  intention sur un `success` d'annulation ; sur testnet, elle rend
  l'erreur documentée, admise comme résultat — fermeture : à la première
  campagne, en la constatant dans le transcript.

## Tests d'effet attendus

- `test_a_negative_scenario_reconciled_and_flat_lets_the_campaign_go_on` :
  tombe si `openOrders` cesse d'être lu pour « observé ouvert ».
- `test_c4_repos_requires_an_accepted_cancel` : tombe si l'annulation
  acceptée sort du prédicat de repos.
- `test_the_lost_ack_oid_is_compared_to_the_discarded_answer` : tombe si
  l'`oid` de l'accusé jeté n'est plus confronté à celui relu.
- `test_a_resting_order_executed_before_its_cancel_is_an_observation`,
  `test_a_natural_partial_fill_on_a_resting_order_is_published_and_settled` :
  tombent si une observation facultative redevient un négatif ou un
  arrêt, ou si la clôture déclarée n'est plus émise.
- `test_c2_requires_the_close_oid_in_user_fills_by_time`,
  `test_c2_is_negative_when_user_fills_lacks_an_oid`,
  `test_c2_reads_user_fills_too_and_a_capped_history_is_not_measured` :
  tombent si *C2* cesse de lire les deux `oid` ou les deux sources.
- `test_c3_latency_is_reconstructed_from_the_transcript` : tombe si la
  latence redevient un compteur ou cesse de venir des octets relus.
- `test_an_executed_concurrency_order_is_closed_by_its_declared_close` :
  tombe si la concurrence laisse sa position derrière elle.
- `test_the_plan_digest_is_pinned_to_the_registered_value`,
  `test_the_plan_carries_the_scenarios_and_the_intentions_the_contract_names` :
  tombent si le plan bouge sans que ses empreintes et son recensement
  soient réécrits.
- Les treize mutations `L3-R7` de cette moitié, chacune tuée au contrôle
  ciblé avant la campagne.

## Règle d'arrêt

L'unité s'abandonne si une lecture exigée demandait un verbe hors de la
table des onze (addendum 1.6), un octet des quatre fichiers gelés ou de
`docs/MACHINE-V2.md`, une modification de `probe_port.py` ou de la
doublure, si la mesure du diff scellé dépassait 450 lignes, ou au second
`BLOCK` de la même famille en CI.

## Justification de cohésion

Un seul contrat : l'addendum 1.7 §4 et §5 — les lignes durables de chaque
fait et les deux observations facultatives. Ses preuves en sont
inséparables : les clôtures déclarées existent pour les observations
(repos → exécuté, fill partiel) et pour la concurrence, et changent
l'empreinte du plan une fois ; les deux sources de fills et la relecture
postérieure lisent le même ordre de remplissage ; la latence C3 et l'`oid`
de l'accusé jeté lisent la même `answer`. Couper — les observations ici,
les sources de fills là — ferait payer deux campagnes de mutations, deux
runs et deux réécritures d'empreintes du plan pour deux moitiés qu'aucune
campagne testnet ne peut lancer séparément, sans réduire le risque. Les
documents de plan et de pilotage ne peuvent dire la dette fermée que dans
la livraison qui la ferme.

## Garanties et preuves

### « Observé ouvert » lit `openOrders`, et l'annulation acceptée fait partie du prédicat de repos
- preuve: `tests/test_probe_pilot.py::test_a_negative_scenario_reconciled_and_flat_lets_the_campaign_go_on`, `tests/test_probe_pilot.py::test_c4_repos_requires_an_accepted_cancel`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### L'`oid` relu après un accusé jeté est celui que le témoin a écrit, et la latence C3 vient des octets relus
- preuve: `tests/test_probe_pilot.py::test_the_lost_ack_oid_is_compared_to_the_discarded_answer`, `tests/test_probe_pilot.py::test_c3_latency_is_reconstructed_from_the_transcript`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Les deux observations facultatives sont publiées, non mesurées, et soldées par une clôture déclarée
- preuve: `tests/test_probe_pilot.py::test_a_resting_order_executed_before_its_cancel_is_an_observation`, `tests/test_probe_pilot.py::test_a_natural_partial_fill_on_a_resting_order_is_published_and_settled`, `tests/test_probe_pilot.py::test_an_executed_concurrency_order_is_closed_by_its_declared_close`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe.py`, `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### C2 exige les deux `oid` dans les deux sources, et un historique au plafond n'établit rien
- preuve: `tests/test_probe_pilot.py::test_c2_requires_the_close_oid_in_user_fills_by_time`, `tests/test_probe_pilot.py::test_c2_is_negative_when_user_fills_lacks_an_oid`, `tests/test_probe_pilot.py::test_c2_reads_user_fills_too_and_a_capped_history_is_not_measured`, `tests/test_probe_pilot.py::test_c4_after_fill_requires_the_documented_error`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/probe_pilot.py`, `tests/test_probe_pilot.py`
- autorité: autonome

### Le plan gelé porte ses empreintes réécrites, et les quatre fichiers gelés sont intacts
- preuve: `tests/test_probe.py::test_the_plan_digest_is_pinned_to_the_registered_value`, `tests/test_probe.py::test_the_plan_carries_the_scenarios_and_the_intentions_the_contract_names`, `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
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
