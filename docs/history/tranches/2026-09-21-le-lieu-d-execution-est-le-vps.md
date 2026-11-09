---
resultat_executable: Le plan d'exécution externe et le pilotage disent que les appels Hyperliquid réels — testnet, puis mainnet sous autorisation distincte — s'exécutent sur le VPS Scaleway d'exécution, dans un répertoire jetable au SHA autorisé, avec des secrets temporaires dans `/run` et sans toucher aux services, et que la machine Scaleway de développement reste réservée aux tests et aux mutations, sans secret ni accès Hyperliquid.
source_autoritative: docs/machine/PLAN-EXECUTION-EXTERNE.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 3
base_integree: 9b3b100e16649e34feb9aa2698b7ea0190766551
fichiers_declares: 4
---

# Tranche — Le lieu d'exécution est le VPS

*Correction documentaire minimale, sur décision de Vincent du 2026-09-21,
avant tout appel signé. Le plan externe §3.5 excluait le serveur et
plaçait la campagne « sur une machine de développement » ; or cette
machine ne voit aucun secret de trading et ne peut joindre aucun exchange
(`docs/DEVBOX.md`). Quatre fichiers, marge de huit ; zéro ligne de
production.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une campagne lancée au mauvais endroit, avec des secrets au
mauvais endroit.

## Incertitude décisionnelle réduite

**Où s'exécutent les appels Hyperliquid réels, et où ne s'exécutent-ils
jamais ?** Sur le VPS Scaleway d'exécution, dans un répertoire jetable au
SHA autorisé, secrets temporaires dans `/run`, aucun service, cron ni
démarrage automatique touché ; jamais sur la machine de développement,
jamais sur ce Mac. Le mainnet utilisera le même lieu, sous une
autorisation, un compte, une clé et un GO distincts, rien n'étant
autorisé aujourd'hui.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) : la première
mesure réelle part d'un lieu nommé, isolé et nettoyé, et ne laisse ni
secret ni état derrière elle.

## Chemin nominal

1. `docs/machine/PLAN-EXECUTION-EXTERNE.md` : §3.5 réécrit (lieu, clone
   jetable, aucun service, compte et clé dédiés, secrets dans `/run`,
   artefacts vérifiés avant nettoyage, suppression à la clôture, mainnet
   plus tard sous GO distinct) ; §4.1 étape 0 (sur le VPS, secrets exportés
   depuis `/run`, jamais sur la ligne de commande) ; §4.7 (le fichier de
   secrets part avec le clone) ; §5 (ce que le plan ne demande pas :
   services, crons, démarrage automatique du VPS).
2. `docs/PILOTAGE.md` §4, verrou 3 : la machine d'exécution est le VPS,
   plus la machine de développement.

## Chemin d'erreur

Aucune branche : un document, pas un programme. Une lecture contraire du
lieu d'exécution est un refus de lancer, par l'opérateur.

## Interruption

Sans objet : rien ne s'exécute.

## Reprise

Sans objet.

## Surfaces jumelles

- **Documents actifs modifiés** : `docs/PILOTAGE.md` §4 (verrou 3),
  nommé ici ; `docs/machine/PLAN-EXECUTION-EXTERNE.md` §3.5, §4.1, §4.7,
  §5 disent la même frontière une fois chacun, sous l'autorité de §3.5.
- **Non touché** : les garanties, scénarios, verdicts et codes de sortie
  du plan ; `docs/DEVBOX.md`, qui dit déjà que la machine de
  développement ne joint aucun exchange ; tout le code ; les quatre
  fichiers gelés et `docs/MACHINE-V2.md`.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : sans cette correction, le plan autorise un lieu que
`docs/DEVBOX.md` interdit, et la campagne ne peut pas partir sans
contredire l'un des deux.

**Dette nommée** : aucune. La préparation du VPS, l'injection des
secrets, le contrôle local d'identité et le checkpoint sont la session
suivante, sous le handoff remis à Vincent.

## Tests d'effet attendus

Trois commandes de relecture, ci-dessous : la mention de la machine de
développement a disparu du §3.5, le VPS y est nommé, le pilotage ne
renvoie plus la campagne vers `docs/DEVBOX.md`. Les fichiers gelés restent
intacts (test existant).

## Règle d'arrêt

L'unité s'abandonne si la correction exigeait de toucher une garantie, un
scénario, un verdict, un code de sortie, `docs/DEVBOX.md`, un fichier de
code, un fichier gelé ou `docs/MACHINE-V2.md`.

## Garanties et preuves

### Le plan externe ne place plus la campagne sur une machine de développement
- scénario: §3.5 réécrit
- commande: `grep -c 'sur une machine de développement' docs/machine/PLAN-EXECUTION-EXTERNE.md`
- attendu: `0`
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

### Le plan externe nomme le VPS Scaleway d'exécution et les secrets temporaires dans `/run`
- scénario: §3.5 et §4.1 étape 0
- commande: `grep -c 'VPS Scaleway d.exécution' docs/machine/PLAN-EXECUTION-EXTERNE.md && grep -c '/run/' docs/machine/PLAN-EXECUTION-EXTERNE.md`
- attendu: deux comptes non nuls
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

### Le pilotage ne renvoie plus la campagne vers la machine de développement
- scénario: §4, verrou 3
- commande: `grep -c 'Le lieu d.exécution est le VPS Scaleway' docs/PILOTAGE.md`
- attendu: `1`
- exécution: machine de développement
- fichiers: `docs/PILOTAGE.md`
- autorité: autonome

### Les quatre fichiers gelés restent intacts
- preuve: `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
- exécution: suite CI
- fichiers: `tests/test_probe.py`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
