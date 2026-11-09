---
resultat_executable: Deux journaux append-only hors de l'arbre git, chacun chaîné et tenu par un écrivain unique dont une seconde instance ne démarre pas.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 266
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — L4a-1 T1b-i · Journal sécurisé : la chaîne et le verrou

> Deuxième morceau du lot L4a-1 (§2quater.6, §2quinquies.5.1). **T1b-i ne
> publie rien** : la procédure de publication et l'écrivain brisé sont
> T1b-ii, et la coupe ne passe pas au milieu de cette garantie-là.

## Incertitude décisionnelle réduite

**Un fait écrit par un processus peut-il être relu par l'autre sans qu'on
puisse le nier ?** Aujourd'hui il n'existe aucun registre. §2quinquies.5.1
en demande deux, `intentions.jsonl` et `decisions.jsonl`, **un écrivain
chacun**, chaînés, **hors de l'arbre git**, chaque écrivain prenant un
**verrou exclusif pour la durée du processus**.

Deux questions se ferment, et seulement elles : **l'intégrité** (une
ligne se rattache à la précédente, ou le fichier est indéterminé) et
**l'unicité de l'écrivain** (une seconde instance ne démarre pas).

## Estimation, mesure, et l'écart entre les deux

**Estimé 240. Mesuré 250.** Les deux chiffres restent écrits. L'écart de
dix lignes vient du chemin physique et des worktrees — la précision 2 de
la revue : `physical()` et `inside_a_git_tree()` sont deux fonctions de
plus, avec la raison de chacune. Rien n'a été ajouté au résultat
exécutable, les fichiers sont ceux de la liste, et le plafond de 300 est
tenu (5 fichiers sur 12).

**Puis mesuré 266.** Troisième chiffre, et une seule cause : le garde
« un écrivain fermé n'écrit plus ». Mesuré avant de l'écrire — le premier
écrivain, refermé, ajoutait encore pendant qu'un second tenait le verrou :
trois lignes au fichier, deux écrivains, une chaîne entrelacée. Le verrou
ne protège que ce qui le consulte. Seul ce garde et son test ont été
ajoutés.

## Métrique primaire

**Métrique 7** (§1.0bis). Elle la **protège** : deux écrivains sur un même
registre produiraient deux chaînes entrelacées, donc un historique qu'aucun
lecteur ne peut trancher — et c'est sur cet historique que reposera la
décision d'engager du capital.

## Les quatre précisions de la revue Fable, intégrées

1. **`flock` NON BLOQUANT, tenu toute la vie de l'écrivain.** `LOCK_NB`
   parce qu'une seconde instance doit **refuser de démarrer**, pas
   attendre son tour : une attente ferait croire à un démarrage lent là où
   il y a déjà un écrivain, et le second finirait par écrire. Le
   descripteur reste **ouvert** — `flock` meurt avec lui, et le refermer
   après la prise rendrait le verrou à l'instant même.
2. **Chemins physiques, et worktrees.** Le jugement porte sur
   `os.path.realpath` : un lien, un détour par `..`, un chemin relatif
   désignent le même inode. Et dans un **worktree**, `.git` est un
   FICHIER : tester `is_dir()` y répondrait « non » et laisserait un
   registre se faire committer.
3. **Une erreur d'écriture remonte, et rien ne continue derrière elle.**
   Aucune reprise, aucune seconde tentative, aucun état avancé. Un
   appelant qui veut réessayer le décide lui-même, en le sachant.
4. **Estimation globale et vocabulaire cohérents.** Le chiffre de
   l'en-tête couvre toute la tranche, mutations comprises ; « journal »,
   « registre » et « écrivain » gardent le même sens qu'en
   §2quinquies.5.1.

## Chemin nominal

**Deux fichiers, un écrivain chacun, hors de l'arbre git.** Le chemin est
un **paramètre**, jamais une constante : un registre sous l'arbre serait
committé, diffé, et un jour réécrit par un rebase.

**La chaîne** : chaque ligne porte `seq`, `prev_sha256` et `sha`, tenue par
son seul écrivain. Un lecteur recalcule et vérifie ; il ne fait pas
confiance.

**Le verrou** est exclusif et pris **pour la durée du processus**. Une
seconde instance **ne démarre pas** — elle n'attend pas, elle ne prend pas
la main plus tard. L'autre processus n'ouvre le fichier **qu'en lecture**.

**Toute écriture passe par `write_durably` de L1** — importé, jamais
recopié. Une seconde implémentation de l'écriture durable dans L4
divergerait de celle qui a été éprouvée par la campagne de pannes.

**Aucun marqueur.** La ligne durable est l'unique fait ; rien n'annonce
qu'elle va venir, rien ne la confirme après.

## Chemin d'erreur

1. **Seconde instance d'un écrivain** — le verrou refuse, le processus
   **ne démarre pas**. Ni attente, ni file, ni reprise du verrou.
2. **Chaîne rompue** — `prev_sha256` qui ne rattache pas, ou `sha` qui ne
   correspond pas : le lecteur rend **INDÉTERMINÉ**. Il ne répare pas.
3. **Fin tronquée** — dernière ligne incomplète : **INDÉTERMINÉ** aussi,
   et surtout **pas** une troncature silencieuse qui ferait disparaître le
   doute avec la ligne.
4. **Fichier absent** — distinct d'un fichier vide : « je n'ai pas pu
   lire » n'est pas « il n'y a rien ».
5. **Chemin sous l'arbre git** — refusé à la construction, nommément.

## Interruption

Modèle **fail-stop** : processus ou système arrêté net, stockage honorant
`fsync`. Sous ce modèle, « ligne tronquée ⇒ écriture jamais rendue ⇒ étape
suivante jamais commencée ».

**Hors de ce modèle, la propriété ne tient pas**, et le brief le dit :
corruption après coup, système de fichiers réordonnant des données
`fsync`ées, édition manuelle, restauration. Le lecteur ne distingue pas les
deux modèles ; hors du premier, toute fin tronquée est INDÉTERMINÉE.

## Reprise

Aucune reprise d'écrivain ici — celle du récepteur appartient à T1b-ii,
avec la publication. Un processus qui redémarre reprend le verrou parce que
le précédent l'a perdu en mourant ; il ne le force jamais.

## Surfaces jumelles

- **L'écriture durable n'existe qu'à un seul endroit** : `write_durably`
  de L1, importé.
- **La vérification de chaîne n'existe qu'à un seul endroit**, et
  l'écrivain l'utilise pour se rattacher — il ne recalcule pas sa propre
  version du lien.
- **Le verrou est un seul mécanisme**, pris au même moment par les deux
  écrivains, jamais deux stratégies selon le fichier.

## Doubles nécessaires

**Aucun pour le verrou** : un double prouverait notre idée du verrou, pas
le verrou. Deux **processus réels**, ou rien.

Pour la chaîne, des fichiers réels écrits puis abîmés octet à octet — une
fin coupée au milieu d'une ligne, un `prev_sha256` d'une autre ligne, un
`sha` faux.

## Bloqueur MVP contre dette

**Bloqueur, maintenant** : les deux fichiers hors arbre ; la chaîne et sa
vérification ; le verrou exclusif refusant une seconde instance ;
`write_durably` importé ; l'INDÉTERMINÉ sur chaîne rompue et fin tronquée.

**Ce qui ne bouge pas** : **L1–L3 inchangés octet pour octet**, les quatorze
modules.

**Dette nommée, checkpoint de fermeture :**
- *T1b-i ne publie rien et ne prouve aucune durabilité pour un lecteur.*
  Une ligne visible n'est pas une ligne durable — c'est exactement ce que
  T1b-ii ferme, avec la procédure en trois temps et l'écrivain brisé.
  D'ici là, **aucune consommation n'est possible**, donc aucun ordre.

## Tests d'effet attendus

1. **Deux processus réels : le second écrivain ne démarre pas** — et il
   n'attend pas non plus. Tombe si le verrou devient consultatif.
2. **Un lecteur lit pendant que l'écrivain tient le verrou** — sans le
   prendre, sans être bloqué.
3. **La chaîne se vérifie** — `seq` monotone, `prev_sha256` rattachant,
   `sha` recalculé ligne à ligne.
4. **Chaîne rompue ⇒ INDÉTERMINÉ** — trois cassures distinctes : `sha`
   faux, `prev_sha256` d'une autre ligne, `seq` qui saute.
5. **Fin tronquée ⇒ INDÉTERMINÉ** — et le fichier n'est **pas** raccourci.
6. **Fichier absent ≠ fichier vide** — deux verdicts distincts.
7. **Un chemin sous l'arbre git est refusé** — nommément, à la
   construction.
8. **`write_durably` est celui de L1** — vérifié par l'identité de la
   fonction importée, pas par ressemblance de comportement.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- elle exige de modifier un octet de L1, L2 ou L3 ;
- elle exige d'écrire une seconde implémentation de l'écriture durable ;
- le verrou ne se prouve qu'avec des doubles, jamais avec deux processus
  réels ;
- elle exige d'anticiper la publication ou l'écrivain brisé — ce sont
  T1b-ii, et les mélanger livrerait la moitié d'une garantie ;
- les bornes de l'en-tête ou les douze fichiers sont franchis ;
- **toute mutation survivante** : arrêt, et pas de cadrage de T1b-ii.
