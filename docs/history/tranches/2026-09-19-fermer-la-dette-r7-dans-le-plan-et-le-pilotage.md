---
resultat_executable: Le plan d'exécution externe et le pilotage disent que la dette déclarée par la révision R7 — contrats de code et code de sonde portant le protocole antérieur — est fermée par trois livraisons nommées, que le plan décrit le runner qui existe, et que la campagne attend la revue adverse puis le GO de Vincent.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 3
base_integree: 8a72e7079711cd7d6b1a00a506f7657bfe950bb0
fichiers_declares: 4
---

# Tranche — Fermer la dette R7 dans le plan et le pilotage

*Quatrième et dernière livraison du chantier « Réaligner la sonde
Hyperliquid sur le protocole gelé actuel » (mandat Vincent 2026-09-18),
après #532 (contrats), #533 (classer chaque fait) et #534 (« Les lectures que
chaque fait exige »). Documents seulement : les deux textes de pilotage ne
peuvent dire la dette fermée qu'une fois les trois merges faits, et ils
sont sortis de la livraison de code pour tenir le budget de morceaux du
gate. Zéro ligne de production, quatre fichiers.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — un plan externe qui dirait encore « ce plan ne décrit pas un
runner existant » après que le runner existe, et un pilotage qui
laisserait croire la campagne verrouillée par une dette fermée.

## Incertitude décisionnelle réduite

**Où en est la campagne de sonde, et qu'est-ce qui la retient encore ?**
Le plan externe §1 et §4.6 disaient « aucune campagne avant le
réalignement » ; le pilotage §4 A nommait six fichiers portant les
étiquettes retirées. Les trois livraisons ont fermé cette dette ; ce qui
retient la campagne est désormais la revue adverse du SHA final et le GO
de Vincent, et c'est ce que les deux textes doivent dire.

## Métrique primaire

La métrique du pilotage — jours écoulés entre une décision et le fait
réel qui la teste — reçoit sa ligne : le réalignement, décidé et livré le
2026-09-18, attend le fait réel derrière la revue.

## Chemin nominal

1. `docs/machine/PLAN-EXECUTION-EXTERNE.md` §1 : la dette R7 est fermée
   par les trois livraisons nommées ; le plan décrit le runner qui
   existe — neuf faits classés établi / négatif / non mesuré (addendum
   1.7 §6), publiés à plat ; un fait non mesuré bloque la porte sans
   ordonner de nouvelle version ; le sous-cas « redémarrage avec position
   ouverte » n'est pas un scénario de campagne (addendum 1.7 §4.9).
   §4.6 : la puce « aucune campagne avant le réalignement » devient « le
   réalignement est tenu ; toute campagne se lance sur un commit qui
   contient ces trois merges, et l'autorisation nomme ce commit ».
2. `docs/PILOTAGE.md` §4 A : le verrou est levé par trois livraisons
   nommées ; ce qui reste est la revue adverse puis le GO. Verrous
   communs, point 1 : la revue adverse porte aussi sur le réalignement et
   se demande par l'issue étiquetée `demande-checkpoint`. Une ligne de
   plus à la métrique « décision → fait réel ».

## Chemin d'erreur

Aucune branche opérationnelle : deux documents. Un fait faux se constate
à la lecture, contre les PR nommées.

## Interruption

Sans objet.

## Reprise

Sans objet.

## Surfaces jumelles

- **Nommé, document actif modifié** : `docs/PILOTAGE.md`.
- **Le même fait à deux endroits, déclaré** : le plan externe §1 et le
  pilotage §4 A disent tous deux que la dette est fermée par les trois
  mêmes livraisons ; les deux renvoient à l'addendum 1.7 sans le
  recopier, et aucun ne redit les prédicats.
- **Non touché** : `docs/MACHINE-V2.md`, `docs/v5/FREEZE.json`,
  `docs/PREREGISTRATIONS.jsonl`, le code, les tests.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : que le plan externe cesse de dire qu'il ne décrit pas le
runner existant — la campagne se lance sur ce plan.

**Dette nommée** : aucune ; le sous-cas « redémarrage avec position
ouverte » est déjà déclaré comme limite (addendum 1.7 §4.9), et le plan
le redit à sa place.

## Tests d'effet attendus

- Les deux passages réécrits nomment les trois livraisons et le SHA
  s'obtient par `git log` ; `grep` sur « aucune campagne ne se lance
  avant le réalignement » ne rend plus rien dans le plan.
- Aucun test de la suite ne lit ces deux documents ; la suite reste
  verte parce que rien d'exécutable ne change.

## Règle d'arrêt

L'unité s'abandonne si écrire l'état exigeait de modifier une
spécification gelée, le registre ou une conclusion sur une mesure qui
n'existe pas.

## Garanties et preuves

### Le plan externe ne dit plus qu'aucune campagne ne se lance avant le réalignement
- scénario: puce §4.6 réécrite
- commande: `grep -c 'Aucune campagne ne se lance avant le réalignement' docs/machine/PLAN-EXECUTION-EXTERNE.md`
- attendu: `0`
- exécution: machine de développement
- fichiers: `docs/machine/PLAN-EXECUTION-EXTERNE.md`
- autorité: autonome

### Le pilotage nomme les trois livraisons qui lèvent le verrou
- scénario: §4 A réécrit
- commande: `grep -c 'levé le 2026-09-18' docs/PILOTAGE.md`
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
