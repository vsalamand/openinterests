---
resultat_executable: Une décision s'enregistre au journal, et le premier échec d'écriture arrête l'écrivain sans lui rendre son verrou.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 137
branches_non_nominales: 3
budget_semantique: 3
---

# Tranche — Écrire une décision, et arrêter l'écrivain qui a échoué

*Unité A de la coupe du chantier « Publication fiable », arbitrée par
Vincent le 2026-09-14. L'unité B — « Publier fidèlement la décision
enregistrée » — vient après, depuis le `main` qui contiendra celle-ci.*

## Incertitude décisionnelle réduite

**Que fait un écrivain de journal quand une écriture a échoué ?**

La réponse par défaut — continuer, et laisser l'appelant décider — est
celle qui a produit le trou trouvé en T1b-i : un écrivain fermé continuait
d'ajouter des lignes pendant qu'un second processus tenait le verrou, et
le journal portait trois lignes de deux écrivains. Un `append` qui échoue
ne dit pas ce que le fichier contient : il peut avoir laissé une fin
déchirée.

Cette unité ferme la question par un comportement unique : **le premier
échec brise l'écrivain, et un écrivain brisé n'écrit plus et ne rend pas
son verrou.** Le rendre laisserait un autre processus prendre la suite
d'un fichier dont la durabilité ne répond plus.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis. L'unité **protège** l'invariant
« un ordre ne part jamais sur une décision que le disque n'a pas reçue »,
dont la publication fidèle (unité B) dépend entièrement.

## Chemin nominal

`Recorder(path).decide(decision)` écrit la décision au journal et rend la
ligne écrite. Rien de plus : **la décision écrite n'est PAS durable pour
un lecteur** — « après `flush`, une ligne est lisible par un autre
processus avant d'être durable ; le verrou ne publie rien »
(§2quinquies.5.2). Seule la ligne `publiée` vaudra durabilité, et elle est
l'objet de l'unité B.

L'écrivain ne lit aucune horloge : comme `l4/decision.py`, il n'a aucune
raison d'en lire une.

## Chemin d'erreur

Trois branches, trois actions correctives distinctes pour celui qui les
reçoit :

1. **Champ obligatoire absent** → `ExecutionRefusal` **avant toute
   écriture**, nommant le champ. L'appelant corrige la décision. Le
   contrôle est celui de `l4/decision.py`, importé et non recopié.
2. **L'écriture lève** → l'écrivain est brisé, l'erreur remonte
   **inchangée**. L'appelant arrête le processus ; il ne réessaie pas.
3. **Appel sur un écrivain déjà brisé** → `ExecutionRefusal` disant la
   raison de la rupture. L'appelant sait qu'il regarde un écrivain mort,
   pas une écriture qui vient d'échouer.

## Interruption

Le processus meurt : le verrou tombe avec lui, et le journal peut porter
une fin déchirée. La relecture de T1b-i la constate — elle ne la répare
pas. Rien de neuf ici.

## Reprise

Aucun état à reconstruire côté écrivain : un `Recorder` neuf reprend le
verrou si le précédent processus est mort. Un `Recorder` brisé **dans le
même processus** ne se reprend pas — c'est le point.

## Surfaces jumelles

**Celle que cette unité ferme** : `l4/publication.py` sur la branche
`l4a1-t1b-ii-publication` recopiait `DECISION`, `PUBLIABLE`, `_manquants`
et `_dans_la_fenetre` — dix-sept lignes qui vivent maintenant dans
`l4/decision.py`, livré par #468. Elles sont **importées**, et un test le
vérifie mécaniquement plutôt que par relecture.

**Celle qui reste ouverte, et qui est le sujet de B** : la ligne `publiée`
porte un `nonce` et une fenêtre qui existent déjà au journal. Les prendre
chez l'appelant crée deux identités d'un même acte — c'est le défaut
prouvé de #467, et B le ferme en les lisant sur la décision durable
relue.

## Doubles nécessaires

Un seul : un `append` qui **lève**, pour prouver la rupture. Il est
strict — il lève ou il n'est pas appelé, il ne rend jamais une valeur
plausible. Aucun double de `fsync` ici : la synchronisation est l'objet de
B, et un double posé d'avance pour une garantie qu'on ne livre pas serait
un décor.

## Bloqueur MVP contre dette

**Bloqueur** : la discipline de rupture. Sans elle, B publierait sur un
écrivain dont on ne sait pas ce qu'il a écrit.

**Dette nommée** : `scripts/ci/await_run.sh:120` compte les guetteurs de
toute la machine avec `pgrep -f "gh run watch"`, sans identifiant de run —
le même défaut que celui corrigé dans `tests/test_await_run.py` par la
livraison documentaire. Non corrigé : le script n'est plus la procédure,
et cette ligne est un rapport, pas un verdict. **Checkpoint de fermeture**
: le retrait du script, quand plus rien ne l'invoque.

## Tests d'effet attendus

Pour chaque garantie, le test qui **tombe si on retire le correctif** :

| garantie | test qui tombe |
|---|---|
| un écrivain brisé n'écrit plus, décisions comprises | `test_a_broken_writer_refuses_every_write_including_decisions` |
| un écrivain brisé ne rend pas son verrou | `test_a_broken_writer_keeps_its_lock_even_when_closed` |
| une écriture qui lève brise l'écrivain ET propage | `test_a_failed_decision_write_breaks_the_writer_and_propagates` |
| un champ absent est refusé AVANT toute écriture | `test_a_decision_missing_a_field_is_refused_before_any_write` |
| le refus NOMME le champ | `test_the_refusal_names_the_missing_field` |
| une décision seule n'est pas durable pour un lecteur | `test_a_decision_alone_is_not_durable_for_a_reader` |
| aucune voie publique d'écriture directe | `test_the_writer_has_no_public_direct_write_path` |
| le contrat est importé, jamais recopié | `test_the_contract_is_imported_never_recopied` |

Et trois mutations, reprises de #467 et relues une à une : « l'écrivain
brisé écrit encore », « l'écrivain brisé rend son verrou », « une panne
d'écriture de décision ne brise plus l'écrivain ».

## Règle d'arrêt

Si l'unité exigeait de toucher un octet de L1, L2 ou L3, de modifier un
plafond, ou d'anticiper une garantie de B pour tenir un test, elle
s'arrête et repart en cadrage.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge sous le plafond |
|---|---|---|---|
| `lignes_production_estimees` | 123 | **137** | 163 sur 300 |
| `branches_non_nominales` | 3 | 3 | 5 sur 8 |
| `budget_semantique` | 3 | à relever à la clôture | 3 sur 6 |

**D'où venait 123, et d'où vient 137.** `l4/recording.py` était estimé
à 95 : il en fait **94**. Les mutations étaient estimées à 28 : elles en
font **43**.

L'écart est entier dans les mutations, et sa cause est nommable : j'avais
prévu les **trois** reprises de #467 (« l'écrivain brisé écrit encore »,
« l'écrivain brisé rend son verrou », « une panne d'écriture ne brise plus
l'écrivain »). En écrivant, deux gardes se sont révélés non couverts — le
contrôle des champs contrôlé APRÈS l'écriture, et un refus qui refuse sans
NOMMER le champ. Ce sont **deux preuves de plus, pas du périmètre en
plus** : le résultat exécutable est inchangé et aucun comportement n'est
ajouté.

Le chiffre est recalibré à 137 avant le premier push, les deux chiffres
conservés ici. **Aucun test, aucune mutation, aucune explication n'a été
retirée pour faire baisser le compteur** — c'est précisément ce que les
deux chiffres rendent visible.

**Et la cinquième mutation a été réécrite après mesure.** Dans sa première
forme — « le refus cesse de nommer le champ absent » — elle changeait
aussi le PRÉFIXE du message, et tombait donc sous
`test_a_decision_missing_a_field_is_refused_before_any_write`, qui
n'exige que le refus. Elle passait pour tuée sans que rien n'ait vérifié
que le champ est nommé. Le préfixe est maintenant conservé, et elle tombe
sous `test_the_refusal_names_the_missing_field`, sur chaque champ.

**La marge reste large — 163 — et ce n'est pas une invitation à élargir.**
Le périmètre est arrêté par la coupe : tout ce qui publie est B.

**Pourquoi le paquet complet ne tenait pas.** #467 mesurait **299 lignes
pour un plafond de 300**. La relecture fidèle en ajoute ~40 et le retrait
du contrat recopié en enlève 17 ; avec les 121 lignes de mutations encore
à livrer, le paquet complet est estimé à **361**, soit 61 au-dessus. La
coupe est donc une obligation, pas une préférence — et aucune preuve n'a
été retirée pour y arriver.

**Correction de méthode sur `budget_semantique`.** La livraison
documentaire a déclaré 2 morceaux et en a consommé **5**. La cause :
j'estimais sur le nombre de SUJETS, alors que le gate découpe sur la
TAILLE du diff (`MAX_DIFF_CHARS = 18 000`, aux frontières de fichier).
L'estimation de 3 ci-dessus est faite sur la taille : ~430 lignes de diff
soumises, l'artefact de mutations étant exclu de ce que le gate lit.

## Clôture

Les coûts réels — `minutes_hebergees`, `appels_modele`, et le chiffre
déclaré à côté — se déposent dans le **commentaire de clôture de la PR**,
après le merge. Pas ici : un brief modifié compte comme un brief de la
livraison en cours, et la suivante serait refusée.
