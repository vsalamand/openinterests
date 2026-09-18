---
resultat_executable: Les documents de contrat de code de la sonde testnet et de la porte pré-live énumèrent l'ensemble à mesurer de §2ter.5 (R7) fait par fait, en lignes durables — addendum 1.7 du contrat de preuve, bannières datées sur les trois documents de conception, objet d'autorisation à neuf noms — sans toucher un octet de la spécification gelée ni une ligne de code.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 6
base_integree: 12e40b206738a139c463f4cdb2bb89ce1a790a7c
fichiers_declares: 8
---

# Tranche — Réaligner les contrats de la sonde sur la révision R7

*Première des deux livraisons du chantier « Réaligner la sonde Hyperliquid
sur le protocole gelé actuel » (mandat Vincent 2026-09-18). Celle-ci ne
porte que des documents ; la seconde, « Réaligner le pilote de sonde sur les
faits de §2ter.5 », porte le code, ses tests et sa campagne de mutations.
Paquet complet estimé : 0 ligne de production ici, environ 330 dans la
seconde (entre la cible de 300 et le refus dur de 450, avec sa justification
de cohésion) ; huit fichiers ici, onze à douze là — marge nulle sur les
fichiers de la seconde, publiée d'avance.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une campagne testnet qui mesurerait un ensemble que la
spécification a remplacé, et un rapport lu comme une mesure de classe C
alors qu'il ne l'est pas.

## Incertitude décisionnelle réduite

**Quel est, fait par fait, l'ensemble que la sonde doit mesurer, et par
quelles lignes durables chaque fait s'établit ?** La révision R7 de
`docs/MACHINE-V2.md` a retiré les étiquettes `C1a`–`C1d` et `C4a`–`C4c`
sans les redéfinir, déclaré que les documents de contrat de code « ne
valent plus énumération de l'ensemble à mesurer », et interdit toute
mesure de classe C avant leur réalignement. Le contrat de preuve 1.2 §5
décrit toujours le protocole antérieur ; le code de sonde, transposé sur
les cinq scénarios R7 le 2026-09-10, n'a plus de contrat qui dise ce que
chaque scénario établit. Cette unité écrit ce contrat depuis §2ter.5 seul.

## Métrique primaire

Métrique 6 protégée (opérabilité, `ROADMAP-V5.2` §1.0bis) et capital
maximal risqué pour un verdict : une campagne qui mesure autre chose que
l'ensemble exigé dépense son exposition pour rien.

## Chemin nominal

1. `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md`
   (neuf) : épingle les empreintes des cinq documents antérieurs ; table
   de correspondance des anciens noms vers les faits R7 (§2) ; cinq
   scénarios et leurs intentions, clôtures conditionnelles déclarées (§3) ;
   les neuf faits en lignes durables, avec pour chacun les quatre issues
   — établi, négatif, non mesuré, inconnu (§4) ; les deux observations
   facultatives et ce qu'elles font aux faits (§5) ; les trois classes
   d'un fait et leur conséquence (§6) ; le commit dans l'autorisation (§7).
2. `docs/machine/L3-PLAN.md` : bannière datée nommant les passages devenus
   trace historique ; critères 13, 31 et 32 réécrits en place, parce
   qu'un critère d'acceptation se lit comme une exigence courante.
3. `docs/machine/L3-PILOT-CONTRACT.md` et
   `docs/machine/L3-PILOT-CONTRACT-ADDENDUM-1.md` : bannière datée
   seulement — le corps est la trace de la revue du 2026-09-07.
4. `docs/machine/EXECUTION-PROPRIETES.md` : §11.7 nomme l'ensemble R7 ;
   §12 porte le réalignement, avec la table de ce que le code du
   2026-09-10 mesurait et de ce que §2ter.5 exige en plus.
5. `docs/machine/PROBE-AUTHORIZATION.md` : neuf noms, `commit` compris ;
   l'unité C n'est plus « à venir ».

## Chemin d'erreur

Aucune branche opérationnelle : des documents. Une empreinte épinglée
fausse dans l'addendum se constate par `shasum` ; une bannière absente se
constate par `grep`. Le contrôle de cadrage refuse un fichier non scellé.

## Interruption

Sans objet : aucun processus.

## Reprise

Sans objet.

## Surfaces jumelles

- **Le même fait tenu à plusieurs endroits, déclaré** : la correspondance
  anciens noms → faits R7 est écrite UNE fois (addendum 1.7 §2) ; les trois
  bannières et le §12 du dossier de preuve y renvoient sans la recopier.
- **Le nombre de noms de l'autorisation** : « neuf » apparaît dans
  `PROBE-AUTHORIZATION.md`, l'addendum 1.7 §7, le critère 31 de
  `L3-PLAN.md` et la bannière de l'addendum 1 du contrat du pilote — la
  livraison de code portera le test qui tient `REQUIRED_AUTHORIZATION` à
  neuf ; ici c'est une surface documentaire, nommée.
- **Non touché** : `docs/MACHINE-V2.md`, `docs/v5/FREEZE.json`,
  `docs/PREREGISTRATIONS.jsonl` (R7 interdit une seconde inscription pour
  la même décision), les cinq documents antérieurs du contrat de preuve
  (octet pour octet, empreintes épinglées), `docs/PILOTAGE.md` et
  `docs/machine/PLAN-EXECUTION-EXTERNE.md` — qui ne changent qu'avec la
  livraison de code, la seule qui ferme la dette.
- Aucun document actif du workflow n'est modifié.

## Doubles nécessaires

Aucun.

## Bloqueur MVP contre dette

**Bloqueur** : que chaque fait de §2ter.5 ait un prédicat en lignes
durables avant que le code soit réaligné dessus — le contrat avant la
validation coûteuse.

**Dette nommée** :
- le sous-cas « redémarrage avec position ouverte » de la sonde de mise à
  plat n'est mesurable que par la voie d'incident sur une rupture réelle
  (addendum 1.7 §4.9) ; fermeture : à la première rupture réelle, ou par
  un mandat distinct décidant d'une provocation contrôlée ;
- les passages historiques des trois documents de conception gardent les
  anciens noms sous bannière ; fermeture : aucune — ils sont la trace des
  revues, et R7 demande de ne pas redéfinir ces noms.

## Tests d'effet attendus

- Les empreintes épinglées dans l'addendum 1.7 sont celles des fichiers
  servis : `shasum -a 256` sur chacun rend la valeur écrite ; une
  réécriture d'un document antérieur ferait diverger l'addendum.
- Les quatre fichiers gelés restent intacts :
  `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
  tombe si l'un d'eux bouge — cette livraison n'en touche aucun, et le
  test le constate.
- Chaque document de conception porte sa bannière datée : `grep` en rend
  exactement une par fichier.

## Règle d'arrêt

L'unité s'abandonne si écrire un prédicat exigeait de modifier un octet de
`docs/MACHINE-V2.md`, d'ouvrir une inscription au registre, de toucher la
politique de retrait ou la machine d'arrêt du contrat de preuve, ou de
réécrire un document antérieur dont une empreinte est épinglée : le
conflit normatif se rapporte, il ne se résout pas en silence.

## Garanties et preuves

### Les cinq documents antérieurs du contrat de preuve sont inchangés, octet pour octet
- scénario: empreintes épinglées par l'addendum 1.7
- commande: `shasum -a 256 docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.3-ADDENDUM.md docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.4-ADDENDUM.md docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.5-ADDENDUM.md docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.6-ADDENDUM.md`
- attendu: `56615c4f…`, `1eb77bc6…`, `42108eb9…`, `a7849983…`, `36a789cc…` — les cinq valeurs écrites en tête de l'addendum 1.7
- exécution: machine de développement
- fichiers: `docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md`
- autorité: autonome

### Les trois documents de conception portent chacun une bannière de réalignement datée
- scénario: bannière R7
- commande: `grep -c 'Réaligné sur la révision R7 le 2026-09-18' docs/machine/L3-PLAN.md docs/machine/L3-PILOT-CONTRACT.md docs/machine/L3-PILOT-CONTRACT-ADDENDUM-1.md`
- attendu: `1` pour chacun des trois fichiers
- exécution: machine de développement
- fichiers: `docs/machine/L3-PLAN.md`, `docs/machine/L3-PILOT-CONTRACT.md`, `docs/machine/L3-PILOT-CONTRACT-ADDENDUM-1.md`
- autorité: autonome

### Aucun des quatre fichiers gelés n'est touché
- preuve: `tests/test_probe.py::test_the_frozen_files_are_untouched_byte_for_byte`
- exécution: suite CI
- fichiers: `tests/test_probe.py`
- autorité: autonome

## Clôture

Voir le commentaire de clôture de la PR.
