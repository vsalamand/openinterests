---
resultat_executable: Publier une décision n'écrit que ce que le journal porte — nonce et fenêtre viennent de la ligne relue, jamais de l'appelant.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 295
branches_non_nominales: 5
budget_semantique: 5
---

# Tranche — Publier exactement la décision enregistrée

*Unité **B1** du chantier « Publication fiable des décisions », depuis
`823fa19d`. Elle réutilise `l4/decision.py` (#468) et `Recorder` (#470).
**B2 — « Constater l'état exact après une panne » — ajoute le CONSTAT, pas
une sûreté** : aucune garantie de sûreté n'est reportée sur elle.*

## Incertitude décisionnelle réduite

**Une ligne `publiée` peut-elle porter autre chose que ce que le journal a
enregistré ?**

Aujourd'hui, oui — et c'est prouvé. La branche `l4a1-t1b-ii-publication`,
conservée à `e46a7dcc2b33771d75d457a5e82db1305a2ff2a6`, rattache la
décision au journal sur `(sha, intention_id)` **et rien d'autre**, puis
écrit le `nonce` de l'APPELANT et juge la fenêtre de l'APPELANT. Le
rattachement retrouve la bonne décision, puis publie des valeurs qui ne
viennent pas d'elle.

Deux reproductions, conservées au commentaire de clôture de #467 :

- **nonce substitué** — la ligne `publiée` part avec un nonce inventé, alors
  que la décision durable en porte un autre : **deux identités pour un même
  acte** ;
- **fenêtre élargie** — la publication passe **hors de la fenêtre
  enregistrée**, parce que la fenêtre contrôlée n'est pas celle qui a été
  écrite.

Cette unité ferme la question **par construction** : l'appelant ne fournit
que l'IDENTITÉ, et tout le reste est relu.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis. L'unité protège l'invariant
« un ordre ne part jamais sur une décision que le disque n'a pas reçue »,
et le corollaire que #467 violait : **une ligne publiée ne dit que ce que
le journal porte**.

## Chemin nominal

    Publisher(path, now=…).publish({"intention_id": …, "sha": …})

1. L'appelant ne fournit que `intention_id` et `sha`. **Un champ de plus
   est ignoré, jamais utilisé** — c'est ce qui rend la substitution
   impossible plutôt que déconseillée.
2. Le journal est relu. Il doit être `INTACT` ; la décision doit y être,
   sous cette empreinte.
3. **La ligne relue doit satisfaire le contrat de `decision.py` AVANT
   toute synchronisation.** Une décision durable à qui il manque un champ
   ne se publie pas — et le refus tombe avant qu'un seul `fsync` ait eu
   lieu.
4. La fenêtre est jugée sur **la ligne relue**, à l'instant FOURNI.
5. Procédure en trois temps : *(a)* `fsync` du fichier par son propre
   descripteur, *(b)* `fsync` du répertoire, *(c)* `write_durably` de
   `publiée`. Le `nonce` écrit est **celui de la ligne relue**.

## Chemin d'erreur

Cinq branches, cinq actions correctives distinctes :

1. **Écrivain déjà brisé** → refus nommant la rupture. L'appelant arrête le
   processus.
2. **Identité incomplète** (`intention_id` ou `sha` absent) → refus **avant
   toute lecture**. L'appelant corrige son appel.
3. **Journal non intact, ou décision absente sous cette empreinte** → refus
   **avant toute synchronisation**. L'appelant vérifie que la décision a
   bien été écrite.
4. **La ligne relue ne satisfait pas le contrat, ou la fenêtre est fermée**
   → refus, **aucune ligne n'est écrite**. L'autorisation expire ; elle ne
   se force pas.
5. **La synchronisation préalable échoue** → l'écrivain se brise, **aucune
   `publiée` n'a été tentée**. Dire l'absence est ici SÛR, parce que rien
   n'a été écrit.

## LA SÛRETÉ QUE B1 TIENT, ET QUI N'EST PAS REPORTÉE

**Une publication complète après *(a)* et *(b)* reste VALABLE même si son
propre `fsync` échoue.** §2quinquies.5.2 : « que `publiée` soit elle-même
durable est SANS EFFET sur la sûreté ». Voir `publiée` implique que *(a)*
et *(b)* ont rendu la main ; resserrer la garantie **détruirait une
décision que le disque a reçue**.

Donc, si *(c)* lève :

- l'écrivain **se brise et garde son verrou** — la discipline de `Recorder`,
  déjà livrée ;
- l'erreur **ne dit pas que la publication est absente**, et **ne dit pas
  qu'elle est invalide**. Elle dit qu'on ne sait pas, ici, et que la ligne
  peut être complète et valable.

**B2 ajoutera le constat explicite — lequel des trois états — pas cette
garantie.** Une exception n'invalide pas une publication et ne prouve pas
son absence : si B1 l'affirmait, B2 ne pourrait plus le corriger sans
changer un comportement déjà livré.

## Interruption

Le processus meurt : le verrou tombe avec lui. Une ligne `publiée`
partiellement écrite est une fin déchirée, que la relecture de T1b-i
constate — elle ne la répare pas. Rien de neuf.

## Reprise

La même procédure, au nominal comme à la reprise : relire, contrôler,
synchroniser, écrire. Une publication déjà présente au journal est
retrouvée par la relecture ; elle n'est pas écrite deux fois pour autant —
l'unicité est **T2**, hors de cette unité et non démarrée.

## Surfaces jumelles

**Celle que cette unité ferme** : le nonce et la fenêtre existaient à deux
endroits — chez l'appelant et au journal — et #467 lisait le mauvais. Il
n'y en a plus qu'un : la ligne relue.

**Celle qu'il ne faut pas rouvrir** : le contrat des champs vient de
`decision.py`, IMPORTÉ ; la discipline de rupture vient de `Recorder`, par
HÉRITAGE. `publication.py` ne redéfinit ni l'un ni l'autre, et un test
compare les objets.

## Doubles nécessaires

Un `fsync` **strict** qui déclare son comportement — `LÈVE`, `SUSPEND`,
`PASSE` — repris de #467. Il ne rend jamais un succès muet là où la scène
demande qu'il lève : c'est la permissivité que ce dépôt a déjà payée deux
fois.

Un second processus pour prouver que l'écrivain brisé garde son verrou —
`tests/l4_second_writer.py` existe déjà sur `main`.

## Bloqueur MVP contre dette

**Bloqueur** : la relecture fidèle. Sans elle, une ligne publiée peut
mentir sur l'acte qu'elle atteste.

**Dette nommée** : **B2 — le constat explicite après panne**, avec ses
quatre mutations (`la validité déduite de l'exception`, `la relecture
répare au lieu de constater`, `un journal indéterminé passe pour établi`,
`une levée pendant la construction échappe au contrat`). **Checkpoint de
fermeture** : sa propre livraison, depuis le `main` qui contiendra B1.

**Hors périmètre, nommé pour qu'il ne s'invite pas** : **T2**, le contrôle
de l'accord et de son utilisation unique. Non démarré.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| **le nonce publié est celui de la ligne relue** | `test_the_published_nonce_is_the_recorded_one_not_the_callers` |
| **la fenêtre jugée est celle de la ligne relue** | `test_the_window_judged_is_the_recorded_one_not_the_callers` |
| un champ de l'appelant au-delà de l'identité est IGNORÉ | `test_anything_beyond_the_identity_is_ignored` |
| la ligne relue doit satisfaire le contrat avant tout `fsync` | `test_a_recorded_decision_missing_a_field_is_refused_before_any_sync` |
| une décision absente du journal n'est pas publiée | `test_a_decision_absent_from_the_journal_is_not_published` |
| un journal non intact n'est pas publié | `test_a_journal_that_is_not_intact_is_not_published` |
| hors fenêtre, rien n'est écrit | `test_outside_its_window_nothing_is_written` |
| *(a)* ouvre SON PROPRE descripteur | `test_the_preliminary_file_sync_opens_its_own_descriptor` |
| fermer ce descripteur ne rend pas le verrou | `test_closing_that_descriptor_does_not_release_the_lock` |
| une synchronisation préalable en échec ne publie rien | `test_a_failing_preliminary_sync_publishes_nothing` |
| **une panne de *(c)* n'affirme ni l'absence ni l'invalidité** | `test_a_raise_in_the_final_write_claims_neither_absence_nor_invalidity` |
| … et l'écrivain se brise en gardant son verrou | `test_that_writer_is_broken_and_keeps_its_lock` |
| le contrat et la rupture sont importés, jamais recopiés | `test_the_contract_and_the_break_are_inherited` |

**Le contrôle** : `test_a_conforming_publication_writes_exactly_one_line` —
sans lui, un refus posé trop large passerait toutes les scènes ci-dessus.

## Le gate a bloqué, et la portée a été comparée

`qa / qa` a rendu **BLOCK** sur `50fd4b6c` : `test_the_publisher_syncs_through_its_own_descriptor` promettait qu'AUCUNE
synchronisation de `publish` n'emprunte le descripteur de l'écrivain, et
n'inspectait que le PREMIER appel.

**Le constat est valide en substance — l'assertion était plus étroite que
sa promesse — mais sa correction ne l'aurait pas fermé.** Deux mesures :

1. **La portée du contrat est *(a)*, pas `publish`.** `_fsync_du_fichier`
   dit « LE FICHIER, PAR SON PROPRE DESCRIPTEUR » ; *(c)* passe par
   l'écrivain et `write_durably`, « la seule primitive d'écriture durable
   du module », qui ouvre le sien. Étendre la règle à *(c)* viserait une
   phase qu'elle ne concerne pas. Mon docstring, lui, promettait trop
   large — c'est cela, le défaut.
2. **Comparer des NUMÉROS de descripteur ne prouve rien.** Mesuré : les
   trois `fsync` utilisent `fd=4`, l'écrivain tient `fd=3` ; `vus[:1]` et
   `vus` en entier passent tous les deux, parce qu'un numéro est recyclé
   dès qu'un descripteur est fermé.

**Et le test ne gardait pas ce qu'il prétendait.** La mutation « la
publication emprunte le descripteur de l'écrivain » mourait par DÉGÂT
COLLATÉRAL — `os.close` refermait celui de l'écrivain et cassait l'ajout
suivant — attrapée par le test du chemin nominal, pas par celui du
descripteur.

La scène dit maintenant sa phase, appelle *(a)* seule, et vérifie la
CONSÉQUENCE que rien ne contourne : refermer ce que *(a)* a ouvert laisse
l'écrivain capable d'écrire. La mutation meurt désormais **par ce test**.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si elle exige : d'affirmer
l'absence d'une publication après une panne de *(c)* ; de resserrer la
garantie de §2quinquies.5.2 ; de toucher un octet de L1–L3 ; de recopier le
contrat ou la discipline de rupture ; ou d'anticiper T2.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge |
|---|---|---|---|
| `lignes_production_estimees` | 255 | **295** | **5 sur 300** |
| `branches_non_nominales` | 5 | 5 | 3 sur 8 |
| `budget_semantique` | 4, puis **5** | à relever à la clôture | 1 sur 6 |

**D'où vient 255.** `publication.py` ≈ 175 — `publish` réécrit avec la
relecture fidèle et le contrôle du contrat sur la ligne relue,
`_fsync_du_fichier` 14, la classe et l'en-tête ~45. Mutations ≈ 80 — dix
reprises de #467 (57 lignes, **comptées sur du code déjà écrit**) et trois
neuves sur la relecture fidèle.

**Ce qui N'ENTRE PAS** : les quatre mutations du constat, qui partent avec
B2, et « l'absence de journal vaut absence d'INCONNU » — celle-là vise
`prelive.py` et n'a rien à voir avec la publication ; #467 la portait par
voisinage, elle ne s'invitera pas ici.

**Cinq fichiers**, deux comptés :
`src/openinterests/research/machine/l4/publication.py` et
`scripts/mutate_execution.py`. Non comptés : `tests/test_l4_publication.py`,
`tests/l4_fs_double.py` et ce brief.

**Mesuré à 295 : la marge est de CINQ lignes.** L'écart de 22 vient
entièrement du contrôle ciblé, qui a fait son travail — voir ci-dessous.
Écart de 16 % sur l'estimation de 255.

**LA MARGE EST DE CINQ LIGNES, et elle est dite.** Toute correction
supplémentaire sur cette unité passe au-dessus et impose une coupe — qui
ne pourrait reporter aucune sûreté sur B2, puisque c'est ce que le mandat
interdit. Rien n'a été retiré pour faire baisser le compteur, et rien ne
le sera.

## Ce que le contrôle ciblé a trouvé

Onze mutations sur `publication.py`, **zéro survivante** — mais seulement
au second passage. Le premier en a laissé **cinq**, et elles se répartissent
en deux familles :

**Trois trous de tests, fermés :**

1. **« publish accepte une identité sans `sha` » survivait** parce que le
   test dérivait ses cas de `P.IDENTITE` : la mutation rétrécissait la
   constante, donc le cas `sha` DISPARAISSAIT et le test restait vert sur
   une liste amputée. Le contrat est maintenant écrit en toutes lettres
   dans le test — `REQUIS_DE_L_APPELANT` — comme il l'est déjà dans
   `test_l4_decision.py`, pour la même raison.
2. et 3. **Les deux « la synchronisation … disparaît » survivaient toutes
   les deux** : aucune scène ne distinguait *(a)* du fichier de *(b)* du
   répertoire. Le double qui lève lève sur l'une OU l'autre, donc retirer
   l'une laissait le test vert.
   `test_both_preliminary_syncs_happen_before_the_line` compte désormais
   les inodes réellement synchronisés, exige les deux, et vérifie que
   *(a)* précède *(b)*.

**Deux mutations ÉQUIVALENTES, retirées** — « l'identité publiée revient
de l'appelant » et « une ligne déjà publiée est prise pour la décision ».
Une fois `_enregistree` passée, la COMPARAISON garantit que
`enregistree["intention_id"]` et `identite["intention_id"]` sont égaux ;
et une ligne `publiée` porte sa propre empreinte, donc le rattachement sur
`sha` l'exclut déjà. **Une mutation qu'aucun test ne peut faire rougir est
un faux négatif dans la campagne, pas une preuve** — même raisonnement que
la mutation retirée en L3-1.

## UNE MUTATION MANQUANTE, TROUVÉE PAR LA REVUE

**Mon premier motif d'équivalence était FAUX**, et il cachait un garde
qu'aucune mutation ne visait. J'avais écrit : « le rattachement se fait sur
`sha`, empreinte de la ligne entière ; il détermine donc déjà
`intention_id` ».

Le hash lie les valeurs de **la ligne enregistrée** — pas les deux valeurs
que l'appelant fournit. **L'appelant fournit `intention_id` et `sha`
séparément, et rien ne les lie sauf la comparaison.** Je confondais une
contrainte interne à la ligne avec une contrainte sur l'appel.

Le contre-exemple, rejoué sur le code réel :

| | |
|---|---|
| avec la comparaison | `publish({"intention_id": "B", "sha": H_A})` → **REFUSÉ**, journal inchangé |
| comparaison retirée | **PUBLIÉE** — `intention_id='A'`, `nonce='n-A'` : la décision A part alors que l'appelant demande B |

La mutation « le rattachement ne compare plus l'identifiant d'intention »
est donc ajoutée, avec sa preuve :
`test_an_identity_pairing_another_intention_with_this_hash_is_refused`,
qui vérifie le refus, **zéro appel à `fsync`**, et le journal **identique à
l'octet**.

**Le catalogue compte 12 mutations pour B1**, zéro survivante. Et le
rappel que ce dépôt écrit depuis longtemps vient de se vérifier une fois
de plus : **un « 0 survivante » ne mesure que les mutations écrites.**

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
après le merge.
