---
resultat_executable: Une décision n'est publiée que si le journal la porte intacte, une seule ligne prouve sa durabilité, et tout échec arrête l'écrivain sans lui rendre son verrou.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 299
branches_non_nominales: 6
budget_semantique: 4
---

# Tranche — L4a-1 T1b-ii · La publication, et l'écrivain brisé

> Troisième et dernier morceau du lot L4a-1 (§2quinquies.5.2). T1b-i a
> posé la chaîne et le verrou ; **il ne publie rien**. Ce morceau ferme la
> seule question qui reste avant la machine d'état (T2).

## Incertitude décisionnelle réduite

**Un lecteur peut-il savoir qu'une décision est DURABLE ?** Non, et c'est
le fait qui gouverne tout le reste : *« après `flush`, une ligne est
lisible par un autre processus avant d'être durable ; le verrou ne publie
rien »* (§2quinquies.5.2).

Un runner qui consommerait une décision sur sa simple **lisibilité**
enverrait un ordre réel sur une approbation que le disque n'a jamais
reçue. Un redémarrage la ferait disparaître — après l'ordre.

## Fichiers et budget, fixés avant le code

| fichier | production |
|---|---|
| `docs/tranches/2026-09-13-l4a1-t1b-ii-publication.md` | — |
| `src/openinterests/research/machine/l4/publication.py` | ≈ 150 |
| `tests/test_l4_publication.py` | — |
| `tests/l4_fs_double.py` | — |
| `tests/l4_publisher_process.py` | — |
| `scripts/mutate_execution.py` | ≈ 85 |
| `docs/machine/MUTATION-EXECUTION.json` | — |
| `tests/HISTORICAL-MANIFEST.json` | — |
| `deploy/.qa` | — |

**9 fichiers sur 12 · ≈ 235 lignes sur 300.**

**Estimé 235. Mesuré 261.** Les deux chiffres restent écrits. L'écart de
vingt-six lignes vient des corrections de la revue, qui ajoutent du code et
non du périmètre : la **relecture après levée** et ses trois états
constatés (`_constate`), la **reprise par la même procédure** (`resume`),
et le **refus de toute écriture après rupture** appliqué aussi à la
décision. Résultat exécutable identique, fichiers de la liste, plafond de
300 tenu.

**Puis 284, puis mesuré 298 après la coupe.** Le correctif du contrat
(constats QA Q1, Q2, Q5, Q6) et l'**appariement décision ↔ journal**
portaient le paquet à 337, au-dessus du plafond. Vincent a refusé de le
relever. La coupe annoncée sort donc `resume` — 22 lignes de code, 4 tests,
3 mutations — vers la **livraison B**, et A garde toutes les garanties de
la publication initiale, appariement compris. Les répétitions documentaires
ont été retirées ; aucune explication utile ne l'a été.

**Puis 298 → 307 → mesuré 299, sans exception et sans toucher au gate.**

Un constat QA fondé a exigé une mutation de plus — « la relecture répare
le journal déchiré au lieu de le constater » — parce que le test de la
déchirure comparait le fichier à LUI-MÊME après `publish` : il était vrai
quoi qu'il arrive, et aucune mutation n'exerçait la réparation. Cette
entrée coûte neuf lignes et portait le total à 307.

Elles ont été rendues par **deux corrections documentaires** dans
`publication.py` : la docstring de `Publisher` disait « la seule voie qui y
écrit » — trompeur, puisque `decide` et `publish` y écrivent toutes deux —
et le commentaire de `PUBLIABLE` racontait l'historique du défaut, que ce
brief porte déjà. **Aucune ligne exécutable, aucun garde, aucune mutation
n'a été retirée** : `publication.py` garde le comportement mesuré par la
campagne.

**Puis mesuré 284.** Troisième chiffre, deux causes, toutes deux venues de
la revue : le **descripteur propre au publieur** (`_fsync_du_fichier`, qui
n'emprunte plus l'attribut privé de l'écrivain) et la **mutation** qui le
tient. Aucun garde retiré, aucun élargissement : 6 fichiers sur 12, 284
lignes sur 300.

## Métrique primaire

**Métrique 7** (§1.0bis). Elle la **protège** : le coût réel engagé sur une
décision qui n'a pas survécu à sa propre écriture.

## Chemin nominal

**Une ligne `publiée`, et elle seule, vaut durabilité.** Elle porte
l'identifiant de la décision, un nonce, et l'empreinte de la ligne de
décision — de sorte qu'une `publiée` qui ne correspond pas à sa décision ne
vaut rien.

**Une seule procédure, la même au chemin nominal ET à la reprise :**

1. *(a)* `fsync` de `decisions.jsonl` **par son propre descripteur** ;
2. *(b)* synchronisation du **répertoire** ;
3. *(c)* `write_durably` de la ligne `publiée`.

Voir `publiée` implique que *(a)* et *(b)* ont rendu la main, donc que la
décision est durable. **Que `publiée` soit elle-même durable est sans
effet sur la sûreté** — c'est la garantie choisie, écrite ici pour
qu'aucune relecture ne la resserre par excès de zèle.

**Deux synchronisations à ne pas confondre** : celles qui **précèdent** la
publication portent la garantie ; celle de la ligne `publiée`, dans *(c)*,
n'en porte aucune.

**L'écrivain brisé.** Si le `fsync` de *(c)* échoue **après** que la ligne
est visible et complète, alors — et les deux tiennent ensemble :

1. **la publication reste valable** : la décision est durable, la
   consommation est admise, rien de ce qui suit n'est invalidé ;
2. **l'instance se déclare BRISÉE et n'écrit plus** : aucune ligne, jamais,
   jusqu'à un redémarrage.

Garder la publication sans arrêter l'écrivain laisserait écrire un
processus dont on sait que la durabilité ne répond plus ; arrêter
l'écrivain en invalidant la publication détruirait une décision que le
disque a reçue.

**MAIS LA VALIDITÉ NE SE DÉDUIT JAMAIS DE L'EXCEPTION** (revue Fable).
Une exception dit qu'un appel a échoué, pas ce que le fichier contient.
Après une levée, on **relit le journal** et on constate l'état EXACT de la
ligne :

| état relu | ce qu'on en dit |
|---|---|
| **complète et intacte** | publiée — la décision est durable |
| **absente** | non publiée |
| **indéterminée** (chaîne rompue, fin tronquée) | non publiée, et on le dit |

**Dans les trois cas l'écrivain s'arrête**, et il **conserve son verrou
jusqu'à l'arrêt du processus** : le rendre laisserait un autre écrivain
prendre la suite d'un fichier dont la durabilité ne répond plus.

**Une fin tronquée est un refus, jamais une réparation automatique** : le
lecteur de T1b-i la rend indéterminée et ne raccourcit rien.

**L'écrivain est DÉTENU, sans voie publique d'écriture directe.** Aucun
attribut ne l'expose : toute écriture passe par la publication, et après
rupture **toutes** sont refusées — décision comprise.

**Le nonce de la ligne `publiée` est celui de la décision**, à
l'identique. Un nonce régénéré ferait deux identités d'un même acte.

## Chemin d'erreur

1. **`fsync` préalable *(a)* qui LÈVE** — *(c)* n'a pas lieu : `approuvée`
   est visible, **aucune `publiée`**. Aucun lecteur ne verra de décision
   durable, et c'est correct.
2. **`fsync` préalable *(a)* qui SE SUSPEND** — branche distincte : le
   premier rend la main, le second non. Un code qui ne tiendrait que le
   premier laisserait le second écrire.
3. **`fsync` du répertoire *(b)* qui lève ou se suspend** — même effet que
   *(a)* : la garantie porte sur les deux.
4. **`fsync` de `publiée` *(c)* qui lève après visibilité** — publication
   VALABLE, écrivain BRISÉ. Deux conséquences, deux tests.
5. **La décision n'est pas au journal, ou le journal n'est pas intact** —
   refus **avant *(a)*** : publier ce que le journal ne porte pas lierait
   la ligne `publiée` à un acte que personne ne peut relire. Aucune
   synchronisation n'est tentée, et l'écrivain n'est pas brisé : rien n'a
   échoué.
6. **`publiée` d'empreinte discordante** — sans effet : elle ne vaut pas
   publication, et aucune consommation ne suit.

## Interruption

Modèle **fail-stop**. Hors de ce modèle — corruption après coup, système de
fichiers réordonnant des données `fsync`ées, édition manuelle,
restauration — la garantie ne tient pas, et le brief le dit plutôt que de
le taire.

Une interruption entre *(a)* et *(c)* laisse une décision **durable mais
non publiée** : le lecteur ne la voit pas comme durable, le runner attend,
et l'intention expire. C'est le sens sûr de l'ignorance.

## Reprise

**Une seule reprise, et c'est la même procédure.** Une décision relue sans
`publiée` — visible depuis le cache après un `fsync` interrompu, système
resté debout — n'est **jamais** republiée sur simple relecture.

## Surfaces jumelles

- **La durabilité d'une décision n'est lisible qu'à UN endroit** : la ligne
  `publiée`. Ni le verrou, ni la visibilité, ni un `fsync` du lecteur ne la
  remplacent. Ce dernier est **déclaré défense en profondeur, jamais
  exigé**, et nommé ici pour qu'il ne devienne pas une seconde vérité.
- **La procédure de publication n'existe qu'à un seul endroit**, appelée
  par le chemin nominal et par la reprise. Deux copies divergeraient le
  jour où l'une seule serait corrigée.
- **Les primitives de L1 sont IMPORTÉES, jamais recopiées** :
  `write_durably` et `sync_directory`. La seconde porte une raison que
  personne ne doit réécrire — *« `fsync` sur un descripteur de fichier ne
  dit RIEN de l'entrée qui référence un fichier neuf »*.
- **L'état « brisé » n'existe qu'à un seul endroit**, et il gouverne
  toutes les écritures : décision comme publication.

## Doubles nécessaires

**Stricts.** Un double de système de fichiers rendant `fsync` **levant**,
**suspendu**, ou **rendant la main après que la ligne est visible** — les
trois cas de §2quinquies.5.2, séparément. Un double qui rendrait un `fsync`
silencieusement réussi là où le test demande qu'il lève serait la
permissivité que ce dépôt a déjà payée deux fois.

**Deux processus réels** pour la lecture croisée : le récepteur écrit, le
runner lit, et ce qu'il voit décide.

## Bloqueur MVP contre dette

**Bloqueur, maintenant** : la ligne `publiée` et son empreinte ; la
procédure en trois temps, la même à la reprise ; les deux conséquences de
l'échec de *(c)* ; le refus de republier sur simple relecture.

**Ce qui ne bouge pas** : **L1–L3 inchangés octet pour octet** ; T1a et
T1b-i ne sont pas retouchés, seulement importés.

## La limitation d'A, nommée

**Aucun mécanisme de reprise n'est disponible avant B.** Si le processus
meurt entre *(a)* et *(c)*, la décision **reste enregistrée au journal,
chaînée et relisible** — elle n'est pas perdue. Ce qui manque est sa ligne
`publiée` : elle est donc **non consommable**, et le restera jusqu'à ce
que `resume` existe (livraison B) ou qu'un opérateur la reprenne par une
nouvelle décision.

Dire « perdue » serait faux et dangereux : un opérateur qui le croirait
pourrait décider une seconde fois du même acte, et le journal porterait
deux décisions pour une intention.

**Dette nommée, checkpoint de fermeture :**
- *La reprise est la livraison B*, et elle seule : `resume`, ses quatre
  tests et ses trois mutations. A ne la porte pas, et le dit.
- *Rien ne consomme encore une décision publiée.* La machine d'état,
  l'unicité et l'ancrage L1 sont **T2**. Une décision durable et publiée
  n'autorise toujours aucun ordre : la dette est inerte, pas ouverte.
- *Le récepteur Telegram n'existe pas.* T1b-ii exerce l'écrivain de
  `decisions.jsonl` par un écrivain minimal de test ; le service réel est
  **L4a-2**.

## Tests d'effet attendus

1. **`fsync` préalable LEVANT ⇒ aucune `publiée`** — `approuvée` visible,
   et pour un lecteur, aucune décision durable.
2. **`fsync` préalable SUSPENDU ⇒ aucune `publiée`** — branche distincte
   du 1, testée séparément.
3. **`fsync` du RÉPERTOIRE en échec ⇒ aucune `publiée`** — la garantie
   porte sur *(a)* ET *(b)*.
4. **`fsync` de `publiée` levant après visibilité ⇒ la ligne VAUT** —
   tombe si la publication est invalidée par excès de zèle.
5. **… ET l'écrivain se déclare brisé** — toute écriture ultérieure de
   cette instance est refusée. **Test séparé du 4** : le 4 passerait encore
   si l'écrivain continuait, et c'est précisément ce qu'on refuse.
6. **Une décision absente du journal, ou un journal non intact, ne sont
   pas publiés** — refus avant *(a)*, compteur de `fsync` à zéro, journal
   inchangé, écrivain non brisé.
7. **`publiée` d'empreinte discordante ne vaut pas publication.**
8. **Un lecteur d'un autre processus ne voit « durable » que par
   `publiée`** — deux processus réels.
9. **`fsync` SUSPENDU après visibilité complète, à DEUX PROCESSUS** — le
   publieur est suspendu dans *(c)* ; un second processus lit le journal et
   y voit la ligne complète. Un double dans un seul processus ne
   montrerait pas ce que l'autre voit.
10. **Après une levée, l'état publié est RELU, pas déduit** — les trois
    états sont rendus sur trois fichiers construits exprès : complet,
    absent, tronqué. Tombe si l'on conclut depuis l'exception.
11. **L'écrivain garde son verrou après rupture** — un second écrivain est
    toujours refusé, et toute écriture de l'instance brisée aussi.
12. **Hors fenêtre, aucune ligne** — temps injecté, journal inchangé
    octet pour octet.
11bis. **La déchirure injectée pendant l'écriture est conservée EXACTEMENT**
    — ses octets sont mémorisés AVANT la levée, et comparés après
    `publish` à cette valeur explicite, fragment compris. Les relire après
    coup les comparerait à eux-mêmes.
11ter. **La ligne `publiée` est relue SUR LE DISQUE** — intention, nonce et
    empreinte de décision. La valeur rendue et la ligne écrite sont deux
    faits ; n'en vérifier qu'un laisserait une ligne divergente passer.
12bis. **Une levée PENDANT la construction de la ligne passe par le même
    contrat** — `_brise` posé, état relu. Hors de la capture, l'écrivain
    se croyait sain alors qu'une publication venait d'échouer.
13. **Le nonce de `publiée` est celui de la décision.**
14. **Chaque champ obligatoire absent est refusé SÉPARÉMENT** — refus
    **nommé**, tombant **avant la première écriture** : le journal ne bouge
    pas d'un octet. Sans lui, la décision est écrite puis la publication
    explose sur un `KeyError` nu, et la ligne reste orpheline.
15. **La synchronisation *(a)* passe par le PROPRE descripteur du
    publieur** — jamais par l'attribut privé de l'écrivain, qui ferait
    disparaître la synchronisation en silence le jour où il changerait de
    nom. **Refermer ce descripteur ne rend pas le verrou** : `flock` est
    attaché à une ouverture, pas à un fichier.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- elle exige de modifier un octet de L1, L2 ou L3, ou de retoucher T1a ou
  T1b-i ;
- elle exige d'écrire une seconde procédure de publication ;
- elle exige d'anticiper la machine d'état, l'unicité ou l'ancrage L1 —
  ce sont T2 ;
- elle exige un `fsync` réel du système pour être prouvée là où un double
  strict suffit, ou l'inverse : un double là où deux processus sont requis ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **toute mutation survivante** : arrêt et rapport.
