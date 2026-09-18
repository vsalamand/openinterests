---
resultat_executable: L'instance de la Stratégie Positionnement (M1-C1) est journalisée comme close comme voie de promotion, avec son incident de forward incomplet depuis le 14 septembre, dans le registre de la machine, la carte des époques de données et le pilotage — sans lecture de performance, sans conclusion économique, sans nouveau registre ni nouveau gate.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 4
base_integree: 8933504b639dc657e895a489b195ddfed5964c8b
fichiers_declares: 9
---

# Tranche — Clore l'instance de la Stratégie Positionnement

*Seconde des deux livraisons du chantier « Arrêt de la collecte legacy et
clôture de l'instance de la Stratégie Positionnement » (mandat Vincent
2026-09-18, révisé le même jour), après « Retirer la chaîne legacy du VPS
et lui donner un chemin de mise à jour » (#529, mergée `8933504`). Zéro ligne de production :
registres append-only, page régénérée, pilotage, et les dates épinglées de
quatre tests de la page. Paquet complet : environ 70 lignes de production
dans la première, 0 ici ; dix fichiers là, huit ici — marge large.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — un registre qui laisserait croire qu'une preuve forward est
encore en cours d'acquisition, ou qui la transformerait en verdict.

## Incertitude décisionnelle réduite

**Que dit le projet de la Stratégie Positionnement après le 18 septembre ?**
Le VPS a cessé d'exécuter son shadow ; son forward était incomplet depuis le
14 septembre (univers hebdomadaire vide sur quatre cycles sur six les jours
ouvrés, à cause du `git reset --hard` des runners v4 sur l'archive 1d
suivie). Vincent a adjugé : instance close comme voie de promotion, aucun
backfill, aucune réparation de l'univers, aucune reprise sur la même
horloge ; tout réexamen serait un nouveau chantier, sous nouveau départ.
Cette unité écrit cette décision là où le projet lit son état, et nulle
part ailleurs.

## Métrique primaire

Métrique 3 protégée (time-to-economic-verdict, `ROADMAP-V5.2` §1.0bis) :
un verdict qui n'existe pas n'est pas écrit ; la ligne dit qu'il n'y en aura
pas sur ce forward. Métrique 5 protégée (capital maximal perdable par
verdict) : 0 $, inchangé.

## Chemin nominal

1. `docs/machine/REGISTRY.jsonl` : une ligne `block` pour M1-C1 — le seul
   event du vocabulaire §4.1 qui n'est ni un stage ni un verdict. Statut et
   stage inchangés (`SHADOW`, `S_SHADOW`), même `sha_bundle`, capital 0,
   `next_gate` = « aucun », `owner_action` = la décision de Vincent, `note`
   = l'incident, sans chiffre de performance. Un `kill` aurait écrit un
   verdict que personne n'a rendu.
2. `docs/machine/MACHINE-FACTS.jsonl` : un fait `as_of` qui avance l'horloge
   déclarée de la page au 2026-09-18 — la page refuse d'intégrer une ligne
   postérieure à son horloge, et l'horloge se déclare, elle ne se déduit
   pas.
3. `docs/machine/CONTROL-TOWER.md` régénérée par `scripts/control_tower.py`
   et vérifiée par `--check`.
4. `docs/machine/DATA-EPOCHS.md` : la fenêtre « Forward M1-C1 » passe à
   close, jamais lue, donc jamais brûlée par un regard ; l'archive forward
   passe à arrêtée au 2026-09-18 12:15 UTC.
5. `docs/PILOTAGE.md` : position, incident, contraintes, décisions
   suivantes et rôle de ChatGPT réécrits ; la mention du shadow comme
   « unique génération de preuve admissible » disparaît.
6. `tests/test_machine_control_tower.py` : les quatre assertions qui
   épinglaient l'horloge réelle au 2026-09-01 passent au 2026-09-18 ; aucun
   test retiré, aucun comportement affaibli.

## Chemin d'erreur

Aucune branche opérationnelle : des registres append-only validés par
leurs tests. Une ligne mal formée ferait échouer `tests/test_machine_registry.py`
et `--check` avant tout push.

## Interruption

Sans objet : aucun processus.

## Reprise

Sans objet.

## Surfaces jumelles

- **Nommé** : `docs/PILOTAGE.md`, document actif, modifié ici.
- **Fermée** : la page `CONTROL-TOWER.md` n'est pas écrite à la main, elle
  est la sortie du générateur (test `--check` reproductible).
- **Tenue deux fois, déclarée** : la date de l'incident (14 septembre) et
  la décision (18 septembre) apparaissent dans le registre, la carte des
  époques et le pilotage — trois lecteurs différents, une même source de
  vérité, le registre.
- **Non touché** : `docs/PREREGISTRATIONS.jsonl`, `docs/v5/FREEZE.json`,
  les spécifications gelées — rien du protocole ne change.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : que l'état lu par le projet ne présente plus le forward comme
en cours.

**Dette nommée** : aucune. Un futur chantier stratégie repart d'un nouveau
candidat, nouveau T0, sous les règles alors applicables.

## Tests d'effet attendus

- `--check` de la page : tombe si la page committée diverge du générateur.
- Registre : tombe si la ligne changeait le statut par un `block`, ou
  portait un `sha_bundle` différent.
- Horloge : tombe si un fait postérieur à `as_of` était intégré.

## Règle d'arrêt

Si écrire la clôture exigeait un nouveau kind, un nouveau slot, un nouvel
event ou une ligne du registre de pré-enregistrements, l'unité s'arrête :
ce serait une méthodologie neuve, que le mandat exclut.

## Garanties et preuves

### La ligne de clôture est un `block` valide qui ne change pas le statut
- preuve: `tests/test_machine_registry.py::test_the_committed_registry_validates`
- exécution: suite CI
- fichiers: `docs/machine/REGISTRY.jsonl`
- autorité: Vincent

### La page est exactement la vue régénérée, à l'horloge déclarée du 2026-09-18
- preuve: `tests/test_machine_control_tower.py::test_check_stays_deterministic_because_the_clock_is_committed`, `tests/test_machine_control_tower.py::test_the_real_source_declares_its_clock`
- exécution: suite CI
- fichiers: `docs/machine/CONTROL-TOWER.md`, `docs/machine/MACHINE-FACTS.jsonl`, `tests/test_machine_control_tower.py`
- autorité: Vincent

## Clôture

Voir le commentaire de clôture de la PR.
