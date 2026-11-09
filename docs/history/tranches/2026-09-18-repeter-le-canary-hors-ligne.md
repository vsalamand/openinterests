---
resultat_executable: La répétition générale du canary se joue hors ligne par la vraie commande opérateur chargée par son chemin — un GO à hash divergent refusé sans rapport, puis un run qui essuie un refus, une expiration avec clic tardif et une approbation, et publie un rapport PASS — sous une politique scriptée à empreinte qui journalise durablement chaque geste, jamais sur mainnet, avec un protocole testnet proposé et explicitement non autorisé.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 375
branches_non_nominales: 7
budget_semantique: 5
base_integree: ba060146267d6e6937e64e67748bfaa1fc523898
fichiers_declares: 10
---

# Tranche — Répéter le canary hors ligne

*Dernière unité du lot « Runner canary » (L4b). **Dépend de « Dérouler un
run sous garde et publier son rapport »** : elle se pose sur le `main` qui
la contient, et appelle son `derouler`. Hors ligne : la doublure à carnet
et comptes, la vraie commande chargée par son chemin. La répétition sur
testnet n'est pas autorisée : son protocole est proposé ici, et rien
d'autre. Une version antérieure de cette unité, jamais poussée, a été
réécrite contre l'architecture livrée depuis — fins nommées à leur
transition, séquence terminale gardée, GO refusé propagé sans rapport.*

**Capital financé : aucun. Impact maximal plausible : non borné, et c'est
pour cela que les refus de mainnet se prouvent.** L'unité n'exécute rien
hors ligne, ne touche aucune clé, aucun réseau, aucun capital. Mais elle
livre le point d'entrée opérateur et une politique d'approbation qui
décide sans humain : une commande qui atteindrait le mainnet, ou une
politique qui y approuverait, seraient une autorité que personne n'a
donnée — un impact qui dépasse tout capital financé. La spec gelée exige
que ce refus soit « testé comme l'injection synthétique » (§2quinquies.7) :
la bande trois s'applique, aucune preuve n'est réduite, et aucune n'est
ajoutée au-delà de ce que la spec demande. Les mutations sur la politique
et la commande prolongent la campagne déjà obligatoire sur chaque fichier
du runner, elles n'ouvrent aucune classe de preuve neuve.

## Incertitude décisionnelle réduite

**Le run est-il exécutable et rapportable de bout en bout, sans opérateur
après l'autorisation, face à un refus, une expiration, un clic tardif, un
hash divergent et une approbation ?** (§2quater.6, ligne L4b). Hors ligne,
cette unité le montre par la commande réelle, pas par un appel direct au
module ; le niveau T reste à mesurer sur testnet, sous un GO distinct.

## Métrique primaire

Métrique 6 : le chemin vers le premier fill est complet et exécutable par
une commande, du plan gelé au rapport publié. Métrique 7 protégée : aucun
dépôt, aucun mainnet.

## La table de la répétition

| Scène | Commande | Attendu | Preuve |
|---|---|---|---|
| GO à hash divergent | `derouler` | code 2, « empreinte du GO », aucun ordre, aucun rapport | `test_the_general_rehearsal_offline` |
| Refus, clic tardif, approbation | `derouler` | code 0, rapport PASS, 3 proposées, 2 décidées, 1 consommée, position à plat ; gestes journalisés durablement | idem |
| Politique muette | `derouler` | code 0, NON OUVERT, 0 décidée, aucun ordre | `test_a_silent_policy_lets_every_fiche_expire` |
| Porte non verte | `derouler` | code 1, NON TERMINÉ | `test_a_run_that_is_not_finished_exits_in_failure` |
| Plan mainnet | `preparer`, `plan` | code 2, « que sur testnet » ; « refus structurel » | `test_the_command_refuses_mainnet_and_an_unexecutable_plan` |
| Plan INEXÉCUTABLE | `plan` | code 2, aucun fichier écrit | idem |
| Fichier d'opérateur illisible | `derouler` | code 2, refus nommé avec sa cause | `test_an_unreadable_operator_file_is_a_named_refusal` |

## Chemin nominal

1. `l4/canary_policy.py` : une politique fermée de gestes (`approuver`,
   `refuser`, `laisser_expirer`, `cliquer_tard`), son empreinte
   `policy:<sha>` qui doit être l'approbateur du plan. Elle tient le rôle
   du récepteur comme crochet d'annonce du run : fenêtre vérifiée par
   `dans_la_fenetre`, décision écrite par le vrai `Decideur`. Un clic
   tardif est tenté à la fiche suivante, quand la précédente a expiré :
   aucune ligne, et c'est noté. Chaque geste est consigné en mémoire ET
   durablement, par le `noter` du run — le journal d'acceptation relit ce
   que la politique a fait.
2. `scripts/machine/canary.py` : `plan`, `preparer`, `derouler` ; le
   désarmement reste `probe_unblock.py` ; testnet seulement ; un GO refusé
   remonte de `derouler` tel quel, la commande le nomme et rend 2 sans
   rapport ; code 0 pour PASS ou NON OUVERT, 1 pour FAIL ou NON TERMINÉ.
3. `docs/machine/CANARY-TESTNET-PROTOCOLE.md` : préalables bloquants,
   déroulé commande par commande, bornes, réversibilité, livrables, et ce
   que le GO n'autorise pas — proposé, non autorisé.

## Chemin d'erreur

1. **Politique mal formée** (vide, geste inconnu, pas une liste) → refus
   nommé.
2. **Politique étrangère au plan** (autre empreinte, champ de trop, pas un
   objet) → refus : elle ne décide rien.
3. **Politique sur mainnet** → refus structurel, avant toute décision.
4. **Décision hors fenêtre** (clic tardif) → aucune ligne de décision,
   notée durablement (`politique`, issue « hors fenêtre — aucune ligne »).
5. **Plan non testnet, ou plan qui n'est pas un objet** → la commande
   refuse, code 2.
6. **Plan INEXÉCUTABLE** → la commande refuse, aucun fichier écrit.
7. **GO divergent, fichier d'opérateur illisible** → refus nommé avec sa
   cause, code 2, aucun ordre, aucun rapport.

## Interruption

Celle des livraisons précédentes : journaux durables, mise à plat
terminale, run réarmé ; la politique ferme son décideur dans un `finally`.

## Reprise

Aucune reprise automatique : un nouveau GO, un nouveau répertoire
(protocole §4). La reprise d'un run interrompu reste la dette nommée par
l'unité précédente.

## Surfaces jumelles

- **`docs/PILOTAGE.md`** : sa table des conditions du §4 dit que le mandat
  de code §2quater.6 est tenu hors ligne, répétition générale comprise, et
  que la répétition testnet est proposée, non autorisée.
- **Fermée** : la décision passe par `Decideur`, la fenêtre par
  `dans_la_fenetre`, le déroulé par `derouler` — rien n'est recopié du
  récepteur ni de l'unité précédente ; les causes des fins sont lues, la
  commande n'en reformule aucune.
- **Tenue deux fois, déclarée** : les commandes du protocole et celles de
  la commande opérateur ; la scène du protocole exige qu'il nomme les trois
  verbes et le désarmement, et qu'il se déclare non autorisé.

**Le test de fraîcheur de l'artefact résout désormais DEUX racines.** Cette
livraison est la première à muter un fichier hors du paquet `machine/` — la
commande opérateur. Le harnais le prévoyait déjà (`canonical` garde le
chemin de dépôt) ; les deux tests qui gardent l'artefact, eux, résolvaient
tout sous `machine/`. Ils partagent maintenant une seule résolution, et une
clé qui ne résout nulle part est une ERREUR, jamais un fichier sauté.

## Doubles nécessaires

La doublure à carnet et comptes des unités précédentes ; un câblage de test
(transport signé, adaptateur de retrait) injecté dans la commande — le
câblage réel (`Wiring`) n'est construit qu'en son absence, et aucune scène
ne l'exerce ; une horloge qui avance à la pause.

## Bloqueur MVP contre dette

**Bloqueur** : la répétition complète hors ligne par la commande ; aucun
mainnet ; aucune politique étrangère au plan ; aucun geste non journalisé.

**Dette nommée, préalables du testnet** : la révision de la politique de
retrait (porte verte), la latence de classe C, le compte testnet dédié, la
pré-inscription du plan, puis le GO distinct de Vincent ; la reprise d'un
run interrompu.

## Justification de cohésion

La politique n'a de sens qu'exercée par la commande, et la commande ne se
prouve que par la répétition complète : couper l'une de l'autre livrerait
une politique que rien n'appelle, puis une commande sans sa scène de bout
en bout. Les preuves sont inséparables — la scène de répétition exerce les
deux fichiers dans le même run, et le journal durable de la politique se
lit dans le rapport que la commande publie. Mesure : 114 lignes de
politique, 137 de commande, 124 de catalogue (27 mutations et les fichiers
portés dans l'arbre de campagne) — 375 au total, au-dessus de la cible de
300, sous le refus dur de 450 ; une coupe ajouterait une validation sans
réduire aucun risque.

## Tests d'effet attendus

La répétition générale (hash divergent puis PASS) ; le journal de la
politique, en mémoire et durable, et le clic tardif tenté une fois ; une
politique muette ; les refus de forme, d'origine et de mainnet ; la
fenêtre ; la commande refuse le mainnet et un plan inexécutable ; un
fichier d'opérateur illisible est un refus nommé ; la préparation nomme le
désarmement ; un run non terminé sort en échec ; le protocole se déclare
non autorisé et nomme les verbes de la commande.

## Règle d'arrêt

Une mutation survivante, une commande qui atteindrait un autre réseau que
testnet, ou un geste de la politique absent du journal d'acceptation → pas
de merge.

## Garanties et preuves

### La répétition générale passe hors ligne par la commande réelle
- preuve: `tests/test_l4_canary_rehearsal.py::test_the_general_rehearsal_offline`, `tests/test_l4_canary_rehearsal.py::test_a_silent_policy_lets_every_fiche_expire`, `tests/test_l4_canary_rehearsal.py::test_a_run_that_is_not_finished_exits_in_failure`
- exécution: suite CI
- fichiers: `scripts/machine/canary.py`, `src/openinterests/research/machine/l4/canary_policy.py`, `tests/test_l4_canary_rehearsal.py`
- autorité: autonome

### La politique journalise chaque geste durablement, et ne décide que pour son plan, dans la fenêtre, hors mainnet
- preuve: `tests/test_l4_canary_rehearsal.py::test_the_policy_logs_each_gesture_and_the_late_click`, `tests/test_l4_canary_rehearsal.py::test_a_malformed_policy_is_refused`, `tests/test_l4_canary_rehearsal.py::test_a_policy_decides_only_for_its_own_plan`, `tests/test_l4_canary_rehearsal.py::test_a_policy_never_approves_on_mainnet`, `tests/test_l4_canary_rehearsal.py::test_a_policy_outside_the_window_writes_nothing`, `tests/test_l4_canary_rehearsal.py::test_a_late_click_is_tried_once`
- exécution: suite CI
- fichiers: `src/openinterests/research/machine/l4/canary_policy.py`, `tests/test_l4_canary_rehearsal.py`
- autorité: autonome

### La commande reste sur testnet et refuse avec sa cause
- preuve: `tests/test_l4_canary_rehearsal.py::test_the_command_refuses_mainnet_and_an_unexecutable_plan`, `tests/test_l4_canary_rehearsal.py::test_preparing_prints_what_the_operator_must_disarm`, `tests/test_l4_canary_rehearsal.py::test_an_unreadable_operator_file_is_a_named_refusal`
- exécution: suite CI
- fichiers: `scripts/machine/canary.py`, `tests/test_l4_canary_rehearsal.py`
- autorité: autonome

### Le protocole testnet est proposé, non autorisé, et nomme la commande
- preuve: `tests/test_l4_canary_rehearsal.py::test_the_testnet_protocol_is_proposed_not_authorised`
- exécution: suite CI
- fichiers: `docs/machine/CANARY-TESTNET-PROTOCOLE.md`, `tests/test_l4_canary_rehearsal.py`
- autorité: autonome

### Chaque garantie a sa mutation tuée
- artefact: `docs/machine/MUTATION-EXECUTION.json`
- commande: `PYTHONPATH=src /root/venv-campagne/bin/python scripts/mutate_execution.py --workers 6 --out /root/MUTATION-EXECUTION.json`
- attendu: 0 survivante, les 27 mutations de la politique et de la commande comprises
- exécution: machine de développement
- fichiers: `scripts/mutate_execution.py`, `docs/machine/MUTATION-EXECUTION.json`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
