---
resultat_executable: Un accord publié se consomme une seule fois, même à deux consommateurs concurrents, et la consommation porte l'ancrage du journal d'exécution.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 232
branches_non_nominales: 6
budget_semantique: 5
---

# Tranche — Consommer une fois, rattaché au journal d'exécution

*Unité **C2**, dernière du chantier « Utiliser un accord une seule fois »
(§2quinquies.4–5), depuis le `main` qui contient C1. Elle appelle
`juger` — livré par C1 — **sous son verrou**.*

## Incertitude décisionnelle réduite

**Une décision publiée peut-elle autoriser deux exécutions ?**

Aujourd'hui, rien ne l'empêche : C1 dit si un accord est consommable, et
aucun code n'écrit `consommée`. Deux runners — ou un runner redémarré —
jugeraient chacun l'accord consommable.

Cette unité ferme la question par les deux mécanismes que la spec pose :

1. **Un écrivain unique** d'`intentions.jsonl`, qui prend le verrou
   exclusif à sa construction et le garde toute sa vie — une seconde
   instance ne démarre pas (§2quinquies.5.1).
2. **Lire puis écrire sous ce verrou** : le jugement relit la ligne
   `consommée` éventuelle, et la refuse (« jamais rejouée, y compris après
   un redémarrage », §2quinquies.1.4).

Et elle rattache la consommation au journal d'exécution : la ligne
`consommée` porte l'**ancrage L1** — nombre de lignes et empreinte du
préfixe (§2quinquies.4) — sans quoi aucun non-envoi ne pourra jamais être
établi (§2quinquies.5.4).

## Métrique primaire

Métrique protégée 7 de §2quinquies : aucune intention augmentant le risque
ne part sans fiche **consommée**, et **une consommation par intention**.

## Chemin nominal

    Consumer(intentions, decisions_path=…, journal_path=…, now=…).consume(id)

1. l'écrivain n'est pas brisé ;
2. sous le verrou, les deux registres sont relus et `juger` rend
   « consommable » ;
3. le journal L1 est **lu, jamais réparé** : présent, sans fin tronquée,
   lisible par `Journal.read` ;
4. aucun `target` ne porte déjà le `cloid` de la fiche ; l'exposition du
   coin est déterminée et nulle ; aucun ordre non clos ne vit sur ce coin ;
5. la ligne `consommée` est écrite, durable, avec l'identifiant, le hash et
   le `cloid` de la fiche, le nonce et l'empreinte de la décision,
   l'empreinte de la publication, et l'ancrage L1.

## Chemin d'erreur

Six branches, six actions correctives distinctes :

1. **Le jugement refuse** → corriger ce qu'il nomme (les six familles de
   C1) ; rien n'est écrit.
2. **Un autre consommateur tient le registre** → l'arrêter ; celui-ci ne
   démarre pas.
3. **Journal d'exécution absent, déchiré ou illisible** → le reprendre
   (quarantaine, reprise L1) avant toute consommation.
4. **Coin non plat** — exposition indéterminée ou non nulle, ordre non clos
   → réconcilier ou mettre à plat ; aucune consommation ne résout un
   inconnu (§2quinquies.1.5).
5. **Un `target` porte déjà le `cloid`** → incident : un ordre existe sans
   consommation (§2quinquies.2) ; escalade.
6. **L'écriture de `consommée` lève** → le consommateur se brise, garde son
   verrou ; le processus s'arrête.

## Interruption

Le processus meurt : le verrou tombe avec lui. Une `consommée` à moitié
écrite est une fin déchirée : `registry.read` rend INDÉTERMINÉ, le
jugement refuse, **aucune seconde consommation**. Sous le modèle fail-stop,
une `consommée` complète est relue et interdit toute reprise de la même
intention.

## Reprise

Un consommateur neuf relit `intentions.jsonl` : une `consommée` présente
rend l'intention terminale. **Aucune reprise automatique n'est
introduite.**

**Résiduel nommé, et il compte.** La règle de reprise de §2quinquies.4 —
« `approuvée` non consommée → `expirée (restart)`, jamais envoyée plus
tard » — est l'écriture d'une ligne `expirée`, **exclue de ce mandat**.
Tant qu'elle n'existe pas, une intention approuvée et publiée, **non
consommée** avant un redémarrage et **encore dans sa fenêtre**, reste
consommable après lui. Le jugement refuse déjà toute intention portant
`expirée` : la fermeture tient à l'écrivain de reprise, pas à ce module.

## Surfaces jumelles

**Fermée par cette unité** : la discipline de rupture — un écrivain brisé
n'écrit plus et garde son verrou — vivait dans `Recorder`. Elle est
extraite dans `HaltingWriter`, dont héritent `Recorder` et `Consumer`. La
recopier dans le consommateur en aurait fait deux.

**Qu'il ne faut pas créer** : le jugement vient de `consumable.py`, les
lectures L1 — `Journal`, `rebuild`, `exposure`, `UNDETERMINED`, `_EPS` —
de `execution.py`, **importées**. `_EPS` est un nom privé de L1 : c'est la
seule définition du zéro qu'il applique à une exposition, et la recopier
ferait diverger « plat » entre les deux couches. Un test compare les
objets.

## Doubles nécessaires

**Aucun double de verrou ni de processus** : les consommateurs concurrents
sont de vrais processus (`tests/l4_second_consumer.py`), qui démarrent sur
le même signal. Le journal L1 est écrit par le vrai `Journal`, les
registres par les vrais écrivains. Seule la panne d'écriture est doublée —
un `write_durably` qui lève, déclaré.

## Bloqueur MVP contre dette

**Bloqueur** : la consommation unique et son ancrage.

**Dette nommée, hors de ce mandat** : l'envoi (`Executor.open_position` et
le port du runner), le dernier contrôle local de fenêtre, les issues
d'exchange et locales, `expirée` et `invalidée`, l'écriture de `proposée`
avec l'unicité par `(strategy_id, coin)`, et la lecture d'exchange de la
position — la position vérifiée ici est celle du journal L1, état local de
référence du runner. **Checkpoint de fermeture** : l'intégration du runner.

**Interprétation déclarée** : « aucun `cloid` du run parmi les ordres
ouverts » (§2quinquies.4) est tenu, faute d'un rattachement d'ordre au run
dans l'état dérivé de L1, par « aucun ordre non clos sur le coin de la
fiche » — plus strict, jamais plus large.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| un accord consommable se consomme | `test_a_consumable_agreement_is_consumed_once` |
| la ligne lie fiche, décision, publication | `test_the_consumed_line_binds_the_fiche_the_decision_and_the_publication` |
| elle porte l'ancrage L1 | `test_the_consumption_carries_the_execution_journal_anchor` |
| l'ancrage est prolongeable | `test_a_later_journal_prolongs_the_anchor` |
| journal L1 absent, déchiré, illisible → refus, non réparé | `test_an_execution_journal_that_cannot_be_read_is_not_anchored` |
| `target` portant le `cloid` → incident | `test_a_target_already_carrying_the_cloid_is_an_incident` |
| coin plat et sans ordre vivant | `test_the_coin_must_be_flat_and_quiet` |
| … sur ce coin seulement | `test_another_coin_does_not_block_the_consumption` |
| un refus n'écrit rien | `test_a_refused_judgement_writes_nothing` |
| jamais deux fois, même consommateur | `test_the_same_consumer_never_consumes_twice` |
| jamais rejouée après redémarrage | `test_a_consumption_is_never_replayed_after_a_restart` |
| second consommateur, même processus | `test_a_second_consumer_in_the_same_process_does_not_start` |
| second consommateur, autre processus | `test_a_consumer_in_another_process_does_not_start` |
| **deux processus concurrents, une consommation** | `test_two_concurrent_consumers_consume_once` (cinq tours) |
| panne d'écriture → brisé, verrou gardé | `test_a_failed_consumption_write_breaks_the_consumer_and_keeps_the_lock` |
| rupture, jugement, lectures L1 partagés | `test_the_break_the_judgement_and_the_l1_reads_are_shared` |

**Le contrôle** : `test_a_consumable_agreement_is_consumed_once`.

**La concurrence est réelle, et mesurée** : sur vingt tours hors suite, les
deux chemins de refus ont été exercés — **7** refus au verrou, **13** par la
ligne `consommée` relue — et **aucun tour** n'a produit autre chose
qu'une consommation.

## Une campagne indéterminée, diagnostiquée

La première campagne complète s'est arrêtée **INDÉTERMINÉE** à 170 mutations
sur 360 : « le verrou attend son tour au lieu de refuser » (`registry.py`,
`LOCK_NB` retiré) a dépassé la borne de 300 s d'une suite. La frontière
bornée a fait son travail — groupe arrêté, aucun survivant, **aucun verdict
fabriqué, artefact officiel intact**.

**Ni le produit ni le harnais.** Cette mutation coûtait déjà **230,4 s** dans
la campagne de C1. C2 y ajoutait **deux scènes qui attendaient chacune
60 s** avant d'échouer — le second consommateur, dans un autre processus,
bloquait sur le verrou au lieu d'être refusé — soit ~350 s. Reproduit en
isolant la suite de C2 sous la mutation : exactement ces deux scènes, à
60,0 s chacune.

**Le défaut était dans ces deux scènes**, qui échouaient lentement au lieu
de vite, et laissaient le processus enfant bloqué après leur fin. Elles
attendent désormais **10 s** au plus — le refus normal est immédiat, le
verrou étant pris en non bloquant — et **arrêtent l'enfant** qui attendrait.
Aucune borne de campagne n'est modifiée ; la campagne est relancée sur les
fichiers corrigés, après diagnostic.

**La seconde campagne s'est arrêtée INDÉTERMINÉE à 174/360, sur la même
mutation.** Cette fois, une scène **du même processus** — « un second
consommateur dans le même processus ne démarre pas » — construisait le
second écrivain sans aucune borne : sous la mutation, elle attendait le
verrou indéfiniment (trace `faulthandler` bloquée dans `registry.py`).
Isolée, la scène passait en 0,06 s ; dans la suite complète sous la
mutation, la suite dépassait 900 s. **Le premier correctif avait borné deux
scènes, pas la famille.**

*Découpage : la consolidation décrite dans ce paragraphe et le suivant est livrée par `2026-09-15-l4-verrou-borne.md`, avant celle-ci ; l'arbre final des deux livraisons est celui de la campagne ci-dessous, empreinte par empreinte.*

**La famille entière est désormais bornée, en un seul endroit.**
`tests/l4_verrou.py` porte les trois seules manières d'attendre un verrou
dans les scènes L4 : `attendre_borne` et `lancer_borne` (un processus, 10 s,
tué et moissonné au dépassement), `attendre_tous_bornes` (plusieurs
processus : aucun ne survit si l'un échoue) et `construction_bornee` (une
construction dans le processus, sur un fil borné ; un écrivain obtenu après
l'abandon est refermé). Les dix attentes des scènes de registre,
d'enregistrement, de publication et de consommation passent par elles ;
aucune attente non bornée ne reste.

**Relue une fois par Fable, en lecture seule**, sur une seule question :
reste-t-il un chemin de verrou non borné ou un test qui ne prouve pas sa
sortie sous cette mutation ? Verdict : **aucun chemin restant**. Deux
fragilités non atteintes sous cette mutation ont été relevées et fermées
avant le rejeu : la course à cinq consommateurs laissait vivre le second
processus si la première attente échouait (→ `attendre_tous_bornes`) ; un
écrivain construit après l'abandon restait ouvert (→ décision atomique
avec l'abandon).

**Rejouée seule sur la suite portée complète**, par le code même de la
campagne : **détectée en 113,0 s** (10 chutes, 984 passées), aucun
descendant survivant, artefact officiel identique à l'octet. Avant la
consolidation, la même mesure dépassait 900 s.

**Contrôle ciblé avant la campagne** : les **87 mutations L4**, chacune dans
un arbre de campagne jugé par les seules scènes L4 — **0 survivante**, aucun
descendant survivant ; la mutation du verrou y tombe en 100,9 s.

Un premier passage de ce contrôle avait annoncé des survivantes en masse.
**Le contrôle était faux, pas les scènes.** L'arbre ne porte ni
`pyproject.toml` ni `tests/conftest.py` : lancées seules, les scènes y
importaient `openinterests` depuis l'installation éditable du dépôt de
travail — le code non muté. Refait avec `PYTHONPATH` sur `src` de l'arbre
et la **provenance vérifiée** (`consumption.__file__` sous l'arbre) avant
toute mesure.

**Fragilité du harnais, nommée et non corrigée ici** (aucun chantier
d'outillage dans ce mandat) : la campagne complète voit l'arbre muté parce
que `test_execution_core.py` et `test_execution_journal.py`, collectés
avant les scènes L4, insèrent `<arbre>/src` en tête de `sys.path`. Elle le
voit **par ordre de collecte, pas par construction**. Le rejeu et C1 le
confirment par des chutes de scènes en processus ; un module collecté avant
eux qui importerait `openinterests` le romprait en silence.

**La campagne complète, unique, sur les fichiers consolidés** : **360
mutations, 0 survivante**, 1 379,8 s de mur, 8 243 s de travail sur six
travailleurs ; suite propre 994 tests en 13,7 s. « Le verrou attend son tour
au lieu de refuser » y est détectée en **124,7 s** — contre 230,4 s dans
l'artefact de C1 et plus de 900 s avant la consolidation : la marge sous la
borne de 300 s passe de 70 s à 175 s. Empreintes des 57 fichiers portés
identiques avant et après, aucun descendant survivant.

## Règle d'arrêt

L'unité s'abandonne si elle exige : un appel exchange, l'envoi d'un ordre,
l'écriture d'une ligne autre que `consommée`, une reprise automatique, une
modification du contrat de décision ou de fiche, ou un octet de L1–L3.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | ~210 (au brief de C1), 232, 233, puis 232 | **232** | 68 sur 300 |
| `branches_non_nominales` | 6 | 6 | 2 sur 8 |
| `budget_semantique` | 5 | **3** (découpeur du gate, contenu scellé) | 2 sur 5 |
| fichiers | — | **9** | 3 sur 12 |

**D'où viennent 232.** `l4/consumption.py` 136 · extraction de
`HaltingWriter` dans `recording.py` +19 −9 · quatorze mutations 77.
L'écart de ~10 % sur l'estimation du paquet vient des mutations : quatorze
et non dix, dont deux sur l'ancrage lui-même.

**232 → 233 → 232, sans comportement ajouté ni retiré.** Le gate de brief de la CI a refusé 233 lignes pour 232 déclarées (run `34954975802`) : `tests/l4_verrou.py` ajouté à `CARRIED`. Recalibré à 233 avec autorisation de Vincent. Puis la PR #478 a été bloquée par le gate QA — **13 fichiers pour un plafond de 12** (run `34955468386`), dépassement connu dès le cadrage et non contrôlé avant le push. Découpée sans rien retirer : la consolidation des attentes de verrou, cette ligne `CARRIED` comprise, est livrée d'abord par `docs/tranches/2026-09-15-l4-verrou-borne.md` ; cette livraison mesure donc **232** lignes et **9** fichiers.

**`budget_semantique` estimé sur le diff réel** : ~30 500 caractères hors
brief, ~42 000 avec lui, six fichiers dont aucun ne dépasse seul la limite
de découpage. Borne haute 6, qui **touche le plafond** : déclaré **5**, et
non la borne basse — l'erreur de #471.

**Mesuré sur le contenu scellé de cette livraison, pas estimé** : passé à `sans_contenus_retires` puis `split_diff` du gate — l'artefact régénéré et le marqueur sont retirés par le gate lui-même — le diff rend **3 morceaux** pour 5 déclarés, et compte **9 fichiers** par la règle même du gate (lignes `diff --git ` sur `base...tête`).

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
