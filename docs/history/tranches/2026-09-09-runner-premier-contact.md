---
resultat_executable: la sonde s'exécute et se récupère par un runner à quatre verbes, sans qu'aucune logique de L1, L2, B ou C ne soit réécrite
source_autoritative: docs/machine/PLAN-EXECUTION-EXTERNE.md
lignes_production_estimees: 293
branches_non_nominales: 8
budget_semantique: 6
---

# Tranche — le runner de premier contact

*Mandat Vincent 2026-09-09, après ratification du verdict Fable
« SUFFISANT POUR MANDAT OPUS HORS LIGNE » comme revue pré-testnet de
l'unité C. Cette livraison est **hors ligne** : elle n'ouvre ni le testnet
ni l'accès aux secrets.*

## Le chiffre, et son histoire

**280** estimées au cadrage initial. Le mandat correctif a élargi le
périmètre — quatre verbes au lieu d'un squelette, publication H-6,
filtrage des secrets sur toutes les voies, conversion du montant à la
frontière, transport de la voie d'incident — et la mesure est montée à
**363**.

Le retour sous le plafond a été obtenu **uniquement par retrait de prose
dupliquée** : histoire des défauts corrigés, justifications déjà écrites
dans ce brief, répétitions de propriétés que les tests tiennent déjà.
**Aucune instruction exécutable n'a été modifiée pour atteindre le
plafond** — le comportement est celui que les 34 tests et la boîte noire
ont validé avant la coupe comme après.

**Mesure autoritative : 293**, rendue par `scripts/ci/tranche_brief.py` sur
l'**index**, périmètre scellé. Le plafond de 300 n'est pas approché par
exception.

**Le périmètre a bougé une fois** : `tests/test_identity_check.py` en sort
— remis à l'état de `main`, les trois tests d'épingles vivant désormais
dans `tests/test_probe_run.py`, avec le verbe qui les consomme — et
`src/openinterests/research/machine/wiring.py` y entre, l'adaptateur de
retrait devant être exposé publiquement et construit une seule fois.

## Cinq BLOCKER, et ce qu'ils apprennent

Un premier jet a été **rejeté sur cinq défauts reproduits sur les octets** :
`withdraw_amount` passé à un câblage qui attend `withdrawal_amount` ;
`outcome` lu là où le pilote rend `verdict` ; `outcome` lu là où
`identity_check` rend `local` ; `--run` inerte, donc une autorisation qui
ne pouvait **jamais** correspondre à l'exécution ; et l'adaptateur de
retrait construit puis jamais transmis, donc `NOT_RUN` systématique.

**La cause commune n'est pas l'inattention, c'est l'absence de test.**
Aucun test n'exerçait le verbe `run`, et les tests `dry-run` étaient
VACANTS : ils passaient sur `code is not None` — vrai pour toute valeur —
ou sur une sortie vide. Ils constataient qu'aucun transport n'était
construit, ce qui reste vrai quand la fonction lève avant d'y arriver.

**Une campagne de mutations ne dit rien d'un chemin que personne
n'appelle.** Les mutations ciblées portaient sur `recover`, `identity` et
les gardes ; aucune ne traversait `run`. Le chiffre « aucune survivante »
était exact et ne couvrait pas la moitié du runner. C'est pourquoi les
tests de composition appellent désormais `main()` — jamais un helper — et
affirment le **code de sortie** et les **fichiers**, jamais la présence
d'un appel.

## Le schéma des résultats, et il est fermé

| verbe | ce qui est publié | code 0 si et seulement si |
|---|---|---|
| `identity` | les lignes de `report_lines` | `local == LOCAL_IDENTITY_PASS` |
| `dry-run` | `verdict`, `why`, `authorized` | `verdict == NOT_RUN` **et** `authorized is True` |
| `run` | `verdict`, `why`, `attempt`, `directory` | `verdict == RUN` |
| `recover` | l'isolé, l'état de reprise, le verdict | `FLAT_PROVEN` |

Tout refus sort sur stderr, préfixé `REFUS:`, avec le code 1. **Aucun
troisième code.** `TESTNET_AUTHORIZATION_NOT_RUN` est imprimé comme
information : le contrôle testnet n'a pas tourné, ce qui est normal hors
ligne, et le compter comme un échec rendrait le verbe inutilisable là où
il sert.

**`authorized` existe pour une raison précise** : un refus d'autorisation
et un essai à blanc rendent le **même** `verdict`. Sans ce champ, un
appelant ne pouvait les distinguer qu'en lisant le TEXTE de `why` —
c'est-à-dire en pariant sur une phrase. Le runner ne décide jamais sur
`why`, et ne relit jamais l'autorisation de son côté.

## Le câblage — un seul, public, et le retrait le traverse

Le runner **ne construit pas le câblage de la campagne** — c'est le pilote
qui le fait, une seule fois, après l'autorisation — et **n'affecte aucun
seam privé du pilote**. Il construit en revanche le câblage de la **voie
d'incident** : `recover` a besoin d'un transport pour relire l'exchange.

Ces deux propriétés sont tenues par des **preuves d'effet**, non par une
inspection de source : on compte les constructions (aucune sur une
autorisation divergente, exactement une pour la campagne, exactement une
pour la reprise) et on capture l'instance de `Pilot` réellement construite
pour lire ses seams à l'instant où `run()` part. Une inspection textuelle
se contournerait par un `setattr` ou un alias d'import.

`Pilot` reçoit `withdrawal_amount` par argument public, garde son ordre
— autorisation, retour dry-run éventuel, **puis une seule** construction de
`Wiring` — et cette construction reçoit le montant. `wiring.py` expose
désormais `self.withdrawal`, **construit une fois** : il était fabriqué
DANS l'appel à la porte, donc invisible et reconstructible, et un appelant
qui en voulait un obtenait un SECOND objet. Deux adaptateurs pour un seul
retrait, c'est deux chemins vers un mouvement d'argent. La porte du câblage
et le chemin de retrait du pilote utilisent le même.

**Un garde mort retiré.** En dédoublant la vérification de l'adaptateur,
j'avais créé une branche inatteignable — on n'y arrive qu'avec un montant
valide, dont `Wiring` dérive toujours une frontière. La campagne l'a
signalé en survivant : elle mutait la branche morte pendant que le vrai
garde rattrapait. Une branche défensive qui ne peut pas s'exécuter ne
protège rien mais fait croire qu'elle protège. Garde unique, et l'ancre de
mutation alignée sur sa forme réelle.

## La publication — H-6

Un run terminé laisse `transcript.jsonl`, `report.json`, `verdict.json` et
une copie du journal, tous écrits par la primitive durable du noyau. Un
rapport qui ne vivrait que dans la sortie d'un terminal disparaîtrait avec
lui : la mesure serait invérifiable le lendemain.

**La copie du journal est celle que le transcript a ANCRÉE**, pas le
journal tel qu'il est maintenant : sur `journal_len` octets, son empreinte
est exactement le dernier `journal_sha` publié. Copier le fichier entier
ferait porter la preuve sur des octets que la campagne n'a jamais vus. Le
test relit les quatre fichiers depuis le disque et recalcule l'empreinte.

## La couverture `MODULES`, et le couplage qu'elle impose

**Ce que le runner atteint, l'autorisation le nomme.** `MODULES` vaut
désormais **quatorze** modules : la fermeture transitive des imports depuis
`probe_run.py` — treize — plus `withdrawal_policy.py`. Le test l'exige par
**égalité exacte dans les deux sens**, et il CALCULE la fermeture au lieu de
recopier une liste qui deviendrait fausse au premier import ajouté.

**Pourquoi c'était bloquant, et non une dette.** Sans ces quatre entrées —
`probe_run.py`, `identity_check.py`, `recovery.py`, `flat_proven.py` — une
modification de l'un d'eux restait **invisible pour l'autorisation** : le
runner pouvait être autorisé et atteindre le transport avec un code dont
aucune empreinte n'avait bougé aux yeux de la porte. Qu'aucun GO externe ne
soit rendu n'y change rien : c'est une règle humaine future, pas une
protection du code. Une autorisation qui ne nomme pas ce qu'elle autorise
autorise tout.

**Le couplage `MODULES` ↔ `CARRIED`, livré et tenu.** `modules_digest()`
lit sur disque chaque fichier que la table nomme ; la campagne de mutations
ne tourne pas dans le dépôt mais dans un **arbre isolé** ne portant que les
fichiers de `CARRIED` (`scripts/mutate_execution.py`). Nommer dans l'une ce
que l'autre ne copie pas fait lever `FileNotFoundError` et met les 75 tests
du pilote par terre — mesuré : sans les trois chemins, 75 tombés ; avec eux,
**751 passed, 0 fallen** dans l'arbre isolé réel. `CARRIED` reçoit donc
exactement les trois absents — `recovery.py`, `flat_proven.py`,
`probe_run.py` ; `identity_check.py` y figurait déjà. Un test interdit
qu'une entrée de `MODULES` ne soit pas portée par `CARRIED` : **les deux
surfaces se modifient ensemble, jamais l'une sans l'autre.**

**Pourquoi `replay.py` et `appendonly.py` en sont exclus.** Aucun verbe du
runner ne les atteint : le rejeu de §6.5 ouvre un successeur sur décision
d'opérateur, et le runner n'expose délibérément aucun verbe `replay`
(dette D5, fermée à L4 avec l'autorisation par tentative). `appendonly.py`
n'est importé que par `replay.py`. Les nommer épinglerait des octets
qu'aucune décision autorisée n'atteint, et ferait périmer l'autorisation au
premier commit qui les touche. Ils entreront quand D5 se fermera — avec
`CARRIED`, dans la même livraison.

## Deux surfaces sont PROVISOIREMENT FAUSSES, et c'est déclaré

Le conflit de périmètre — modifier `probe_pilot.py` périme l'artefact de
mutations, dont la régénération est un douzième fichier de 224 Ko — a été
adjugé en **deux PR successives**. Cette PR-ci est la **A** : le code, ses
tests, les épingles, le manifeste et l'artefact. La **B** portera les trois
documents dont les modifications sont **déjà écrites et conservées**.

Jusqu'à la PR B, deux documents du dépôt sont **faux, sciemment** :

1. **`docs/machine/PLAN-EXECUTION-EXTERNE.md` annonce encore que
   `probe_run` n'existe pas** — « l'étape 4 n'existe pas encore ». Elle
   existe depuis cette PR. Le plan ne décrit donc ni les quatre verbes, ni
   la séparation du chemin nominal et du chemin d'incident, ni la
   précondition des vingt-quatre heures sans fill.
2. **`docs/machine/PROBE-AUTHORIZATION.md` ne reflète pas la nouvelle
   couverture `MODULES`.** L'exemple d'autorisation y nomme dix modules ;
   la table en compte désormais vingt-deux, le runner compris.

**Aucune des deux n'autorise quoi que ce soit dans cet intervalle** :
aucune campagne ne peut être lancée sans un GO externe de Vincent, qui
n'est pas rendu. Le risque est donc documentaire, pas opérationnel — mais
un document faux qui ne se sait pas faux est pire qu'un document absent,
et c'est pourquoi il est écrit ici.

## Incertitude décisionnelle réduite

*La sonde est-elle exécutable ?* Le plan externe nomme depuis longtemps
l'étape 4 — `python -m …probe_run --network testnet` — et dit lui-même :
**« l'étape 4 n'existe pas encore »**. L'étape 3, `identity_check`, n'est
pas davantage lançable : le module n'a pas de point d'entrée. Toute la
chaîne L1 → L2 → B → C est construite et prouvée hors ligne, et **rien ne
sait la lancer**. Sans ce runner, l'autorisation externe porterait sur des
commandes qui n'existent pas.

Un `probe_run.py` a existé et a été **rejeté** (contrat du pilote, F1, F2,
F3, F7, F8 — cinq BLOCKER). Il réimplémentait ce qu'il aurait dû appeler :
sa propre mise à plat, ses propres scénarios injectables, un `dry_run`
rendant `RUN`, une sonde injectée portant la preuve d'identité du code. Ce
runner-ci **n'implémente aucune logique** : il compose ce qui est déjà
prouvé.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Protégés et immobiles : capital,
secrets, ordres indéterminés, mise à plat, récupération. Ce runner est le
dernier objet manquant entre une chaîne prouvée hors ligne et une
autorisation externe qui puisse nommer des commandes réelles.

## Chemin nominal

Quatre verbes, et l'ordre entre eux est le contrat :

1. **`identity`** — contrôle **local**, aucun appel réseau : la clé et le
   compte sont-ils exploitables, les épingles résolues, l'installé
   conforme ? Il ne signe rien et n'appelle personne.
2. **`dry-run`** — épingles, identité et **autorisation confrontées**,
   **sans construire aucun transport**. F7 est la raison de ce verbe : un
   mode sec qui rendrait le verdict d'une campagne complète serait un
   mensonge, et un mode sec qui ouvrirait le transport « juste pour voir »
   aurait déjà pu envoyer quelque chose.
3. **`run`** — la campagne complète, sous réseau, run, compte, autorisation
   et montant **explicitement fournis**. Aucun défaut implicite : ce qui
   n'est pas nommé n'est pas supposé.
4. **`recover`** — **voie d'incident uniquement**, après une tentative
   rompue. Jamais une cinquième étape automatique du chemin nominal : une
   reprise qui s'enchaînerait seule ferait d'une rupture un incident
   invisible.

`recover` confronte d'abord le `genesis` rompu au plan, au run, au compte,
au réseau, au commit et aux modules autorisés — **avant tout appel**. Il
répare ensuite une queue de journal tronquée par `quarantine_torn_tail`,
gelée, et **publie ce qui a été isolé**. Il rend un verdict **relu des
fichiers**, avec `probes_left=0`, y compris lorsqu'une lecture de clôture
échoue. **Il ne propose aucun verbe `replay`** : ouvrir un successeur est
une décision d'opérateur, pas une suite automatique.

Le runner **compose**, il ne calcule pas : `identity_check` pour l'identité
et les épingles, `Pilot` pour la campagne, `recovery` pour la reprise,
`flat_proven` pour le verdict. Aucune ligne de L1, L2, B ou C n'est
réécrite.

## Chemin d'erreur

Six des huit actions correctives distinctes ; aucune n'ouvre de transport
ni n'émet d'appel :

1. **commande invalide** — verbe inconnu, argument obligatoire absent.
   Sortie non nulle, usage nommé. *Corriger la commande.*
2. **identité ou épingles refusées** — clé ou compte inexploitables,
   fermeture transitive non épinglée, installé divergent de l'épinglé.
   `LOCAL_IDENTITY_BLOCK`. *Corriger l'environnement, jamais le contrôle.*
3. **autorisation absente ou divergente** — elle ne nomme pas ce commit,
   ces modules, ce run, ce compte, ce réseau. `NOT_RUN`, **sans transport**.
   *Corriger l'autorisation.*
4. **genesis divergent** en `recover` — la tentative rompue n'est pas celle
   que l'autorisation décrit, ou le code a bougé. Refus **avant tout
   appel**. *Reprendre la bonne tentative, au bon commit.*
5. **queue de journal tronquée** — réparée par `quarantine_torn_tail`, et
   **ce qui a été isolé est publié**. *Lire la fin isolée : elle décrit un
   ordre peut-être parti.*
6. **non probant** — le verdict relu n'est pas la position nulle prouvée,
   y compris parce qu'une lecture de clôture a échoué. `BLOCK_TERMINAL`
   (`probes_left=0`). *Vincent décide.*

**Aucun secret ne sort, sur aucune voie.** Les sorties comme les exceptions
sont filtrées : une trace qui imprime une clé la publie dans un journal de
CI, et un secret publié ne se dé-publie pas.

**Le compte de l'en-tête est HUIT** : ces six, plus l'interruption et la
reprise.

## Interruption

Le runner meurt en cours. `identity` et `dry-run` n'écrivent rien : il n'y
a rien à nettoyer. `run` délègue à `Pilot`, dont le `finally` réarme le
coupe-circuit sur tout chemin terminal — c'est B2, inchangé. `recover`
délègue à `recovery`, qui ne rouvre jamais un transcript brisé et refuse
une seconde récupération. **Une interruption laisse donc toujours l'état
armé, jamais une réussite implicite.**

## Reprise

Relancer `identity` ou `dry-run` est sans effet de bord et rend le même
verdict. Relancer `run` sur une tentative déjà ouverte est refusé par le
`Recorder` — un second genesis ne s'écrit pas. Relancer `recover` est
refusé par la branche de C1. La reprise **d'une campagne** passe par le
rejeu de C2, sur décision d'opérateur, et **le runner ne l'expose pas**.

## Surfaces jumelles

- **la mise à plat** — `Safety.flatten`, gelée. F2 est né de sa
  réimplémentation ; aucune seconde version n'existe ici.
- **les scénarios** — `PROCEDURES` de `Pilot`. F3 est né de leur
  injection ; le runner n'en injecte aucun.
- **la preuve d'identité du code** — la sonde est **construite** par le
  runner, jamais reçue. F8 est né du contraire : un paramètre qui fournit
  ce que le rapport publie comme preuve est une porte, pas un seam.
- **l'identité et les épingles** — `identity_check`, appelé.
- **le verdict** — `flat_proven.verdict`, appelé, jamais court-circuité.
- **la liste des modules décisionnels** — `MODULES` de `probe_pilot`, une
  seule table, et un test exige qu'elle **couvre tout import décisionnel**.

## Doubles nécessaires

Aucun double neuf. `tests/exchange_double.py` et `tests/crash_harness.py`
servent comme dans C1/C1b/C2, et `check_dependencies` reçoit sa fonction
`installed` en argument — c'est le seam déjà prévu, qui permet d'exercer
« installé diverge de l'épinglé » **sans installer les trente paquets**.

Les épingles elles-mêmes sont **résolues une fois**, hors ligne ensuite :
la fermeture transitive de `hyperliquid-python-sdk` et `eth-account` est
compilée par `uv` pour **Python 3.12**, la version que la CI nomme, et
écrite dans `deploy/probe-requirements.txt`. C'est le seul accès réseau de
ce mandat, et il est autorisé pour cela seulement.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : les quatre verbes ; l'ordre fail-closed des
contrôles ; zéro transport en essai à blanc ; la couverture de `MODULES` ;
la mise à plat **inconditionnelle** de `recovery` ; la reprise d'un journal
à queue tronquée ; le refus du genesis divergent avant tout appel ; la
fermeture transitive entièrement épinglée ; l'installé confronté à
l'épinglé ; l'absence de secret sur toute sortie et toute exception.

**Le correctif de `recovery.py`, et pourquoi il est bloquant.** La mise à
plat n'était exécutée que si l'inventaire n'était pas vide. Or l'inventaire
liste les **ordres potentiellement vivants**, pas les **positions** : un
ordre exécuté en sort — il est positivement terminal — tout en laissant une
position ouverte. Une tentative rompue après un fill ne mettait donc rien à
plat, et le lecteur de C1b aurait relu une position résiduelle sans qu'aucune
neutralisation n'ait été tentée. `Safety.flatten` arme, inventorie,
neutralise, réconcilie, sort et ne déclare plat qu'à ses quatre conditions :
l'appeler sur un inventaire vide ne coûte que des lectures, et ne pas
l'appeler coûte l'exposition.

**Dette D6, déclarée** : le montant exact du retrait n'est pas écrit. Il
sera fixé dans le GO externe, et l'inventer ici en ferait un fait du dépôt.
*Fermeture* : au GO externe. **D1 à D5 restent inchangées.**

## Tests d'effet attendus

| Le comportement retiré | Le test qui tombe |
|---|---|
| l'ordre fail-closed des contrôles | une autorisation divergente passe parce que l'identité a été vue d'abord |
| zéro transport en essai à blanc | `dry-run` construit un transport — la doublure compte un appel |
| le montant borné | `0`, `-1`, `nan` ou `inf` ouvre une tentative |
| la couverture `MODULES` | un module atteint par le runner n'est pas nommé, ou un module surnuméraire l'est |
| le couplage `MODULES` ↔ `CARRIED` | une entrée nommée n'est pas portée par l'arbre de campagne |
| la mise à plat inconditionnelle | une tentative rompue après un fill ne neutralise rien |
| la reprise d'un journal tronqué | une queue illisible fait lever au lieu d'être isolée et publiée |
| le refus du genesis divergent | `recover` appelle sur une tentative qui n'est pas la sienne |
| la fermeture transitive épinglée | une dépendance sans `==` passe le contrôle |
| l'installé confronté à l'épinglé | une version installée différente passe |
| l'absence de secret | une clé apparaît dans une sortie ou une exception |
| `probes_left=0` en `recover` | un verdict non probant rend `ARMED` au lieu de `BLOCK_TERMINAL` |
| l'absence de verbe `replay` | le runner expose un rejeu automatique |

## Règle d'arrêt

STOP et retour à Vincent, **sans contournement**, dans chacun de ces cas :

- **dépassement d'un plafond** — douze fichiers, 300 lignes de production,
  huit branches, six appels sémantiques ;
- **une propriété exigeant un fichier hors périmètre** ;
- **second blocage de la même famille** ;
- **une mutation survivante** ;
- **une régression de L1, L2, B ou C.**

**Douze fichiers**, dont deux artefacts que la modification du code rend
mécaniquement périmés : `tests/HISTORICAL-MANIFEST.json` (les compositions
de `research/machine` et de `tests` changent) et
`docs/machine/MUTATION-EXECUTION.json` (il épingle les octets de
`probe_pilot.py`, dont `MODULES` fait partie). Ni l'un ni l'autre ne doit
atteindre la CI dans un état connu comme périmé — c'est le défaut que ce
dépôt épingle nommément.

Les propriétés d'épingles vivent dans `tests/test_identity_check.py`, avec
la fonction qu'elles jugent : ce sont des propriétés de
`check_dependencies`, pas du runner qui la consomme.
