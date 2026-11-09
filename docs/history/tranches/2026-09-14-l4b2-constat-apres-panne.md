---
resultat_executable: Après une panne de publication, l'état est RELU sur le journal — jamais déduit de l'exception.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 115
branches_non_nominales: 3
budget_semantique: 3
---

# Tranche — Constater l'état exact après une panne de publication

*Unité **B2**, depuis `07118205`. Dernière du chantier « Publication fiable
des décisions ». Elle **ajoute le constat** à ce que B1 a livré ; elle
n'ajoute aucune sûreté, parce que B1 les tient déjà.*

## Incertitude décisionnelle réduite

**Quand l'écriture de `publiée` lève, qu'est-ce qui a été écrit ?**

B1 répond honnêtement : *on ne sait pas, ici*. Elle lève une
`PublicationIndeterminee` qui dit que la ligne peut être complète et
VALABLE, et qui n'affirme ni l'absence ni l'invalidité — parce que voir
`publiée` implique que *(a)* et *(b)* ont rendu la main.

C'est la bonne réponse, et elle est insuffisante pour l'opérateur : il ne
peut pas décider. Cette unité la remplace par un **constat**, et le constat
se lit **sur le journal**.

**UNE EXCEPTION DIT QU'UN APPEL A ÉCHOUÉ, PAS CE QUE LE FICHIER
CONTIENT.** La ligne peut être complète, absente, ou le journal
indéterminé. Déduire l'un des trois de l'exception, c'est inventer.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis. L'unité ferme la dernière
question ouverte de la publication : que faire après une panne.

## Chemin nominal

Inchangé. `publish` rend la ligne écrite ; aucune relecture n'a lieu
quand rien n'a échoué.

## Chemin d'erreur

LES TROIS ÉTATS, CONSTATÉS — jamais déduits.

Quand *(c)* lève, l'écrivain se brise et garde son verrou — la discipline
de `Recorder`, inchangée — puis le journal est RELU :

| état relu | ce qui se passe |
|---|---|
| **`PUBLIEE`** — la ligne est là, complète, et correspond | `publish` **rend cette ligne**. La publication est VALABLE malgré la panne : c'est la garantie de B1, désormais ÉTABLIE au lieu d'être supposée |
| **`ABSENTE`** — le journal est intact, aucune ligne correspondante | `PublicationAbsente`. Dire l'absence est ici SÛR : on l'a relue |
| **`INDETERMINEE`** — le journal n'est pas intact | `PublicationIndeterminee`, avec la raison du registre. On ne sait toujours pas, et on le dit |

**Trois branches non nominales, trois actions correctives distinctes** :
l'opérateur poursuit sur une publication valable ; ou il republie après
diagnostic ; ou il répare le journal avant toute chose.

## Interruption

Inchangée : la relecture ne modifie rien, et le processus qui meurt
pendant elle laisse le journal exactement tel quel.

## Reprise

Inchangée. Le constat DIT l'état ; il ne republie jamais tout seul, et
aucune reprise automatique n'est introduite ici.

## Surfaces jumelles

**Celle qu'il ne faut pas créer** : le constat ne réimplémente pas la
lecture du journal. `registry.read` la fait, avec son verdict — le constat
le LIT, il ne le recalcule pas, et il ne le RÉPARE pas.

## Doubles nécessaires

Un `write_durably` qui lève **après avoir écrit**, et un qui lève **sans
rien écrire** : ce sont les deux cas que l'exception seule ne distingue
pas, et c'est tout l'objet de l'unité. Déclarés, jamais devinés.

## Bloqueur MVP contre dette

**Bloqueur** : le constat. Sans lui, un opérateur qui reçoit une panne ne
peut ni poursuivre ni republier sans risque.

**Hors périmètre, nommé** : **T2**, le contrôle de l'accord et de son
utilisation unique — non démarré. Et la **reprise automatique** : le
constat DIT l'état, il ne republie jamais tout seul.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| une ligne complète malgré la panne est RENDUE, pas niée | `test_a_complete_line_despite_the_raise_is_returned` |
| … et c'est le journal qui l'établit, pas l'exception | `test_the_state_is_read_from_the_journal_not_inferred` |
| aucune ligne écrite → absence, **relue** | `test_a_raise_with_nothing_written_is_absent` |
| journal déchiré → indéterminé, **jamais réparé** | `test_a_torn_journal_is_undetermined_and_not_repaired` |
| le journal déchiré est laissé EXACTEMENT tel quel | `test_the_torn_bytes_are_left_untouched` |
| une levée pendant la construction passe par le constat | `test_a_raise_while_building_the_line_goes_through_the_constat` |
| l'écrivain reste brisé et garde son verrou dans les trois cas | `test_the_writer_stays_broken_whatever_the_constat_says` |
| le constat ne republie jamais | `test_the_constat_never_republishes` |

**Le contrôle** : `test_the_nominal_path_never_reads_the_journal_twice` —
sans lui, un constat déclenché à tort passerait les scènes ci-dessus.

## Règle d'arrêt

L'unité s'abandonne si elle exige : de réparer un journal déchiré, de
republier automatiquement, d'affaiblir une garantie de B1, ou d'anticiper
T2.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 110 | **115** | 185 sur 300 |
| `branches_non_nominales` | 3 | 3 | 5 sur 8 |
| `budget_semantique` | 3 | à relever à la clôture | 3 sur 6 |

**D'où vient 110.** `_constate` et les deux exceptions ≈ 60 · les quatre
mutations reportées de #467, relues sur le code réécrit, plus deux neuves
sur le constat lui-même ≈ 50.

**Mesuré à 115 — écart de 5 %, le plus faible des huit.** Il vient d'une
mutation ajoutée après le contrôle ciblé, voir ci-dessous. La zone à
risque était petite, comme annoncé : une seule fonction, pas de
concurrence ni d'appel système neuf.

## Ce que le contrôle ciblé a trouvé

Dix-huit mutations sur `publication.py` — douze de B1, six neuves — et
**une survivante au premier passage** : « le constat accepte une ligne
publiée d'un autre acte », c'est-à-dire le retrait de la comparaison du
nonce dans `_constate`.

**Elle est observable, et j'ai résisté à la tentation de la déclarer
équivalente** — c'est exactement l'erreur que la revue m'a reprise sur B1.
Le journal est un artefact EXTERNE : il peut porter une ligne `publiée`
dont l'intention et l'empreinte coïncident, mais dont le nonce désigne un
autre acte. Rendre celle-là ferait constater « publiée » pour une
publication qui n'a pas eu lieu.

La scène pose ce journal — la ligne de l'autre acte est écrite par la voie
normale, pour que le chaînage reste intact, seul le nonce diffère — et
exige `PublicationAbsente`. La mutation meurt, et **par cette scène
seule**.

**`budget_semantique` réestimé sur le diff final** : **27 001
caractères** sur 4 fichiers, l'artefact de mutations exclu. Aucun
fichier ne dépasse seul la limite de découpage de 18 000, donc la borne
haute est de 4 morceaux et le remplissage en donne deux ou trois.
**Déclaré 3** — la borne haute reste sous le plafond, contrairement à B1
où elle le touchait.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
