---
resultat_executable: Une suite qui ne rend pas la main est arrêtée avec toute sa descendance, la campagne s'arrête sans fabriquer de verdict, et l'artefact officiel précédent reste intact à l'octet.
source_autoritative: scripts/mutate_execution.py
lignes_production_estimees: 299
branches_non_nominales: 3
budget_semantique: 2
---

# Tranche — Exécution séquentielle bornée : timeout et arrêt des descendants

*Livraison 1 du chantier « Livraison OpenInterests — validations locales
et CI », dans l'ordre fixé par Vincent : **la frontière bornée d'abord, la
parallélisation jamais avant elle**. Elle précède aussi la campagne de
publication de l'unité B.*

## Incertitude décisionnelle réduite

**Que vaut une campagne dont une suite n'a jamais rendu la main ?**

Aujourd'hui : rien, et personne ne le sait. `_suite()` appelle
`subprocess.run` sans délai. Une suite qui pend fait pendre la campagne
entière — c'est arrivé, et j'ai passé trois heures à croire qu'elle
tournait. Pire : si on l'interrompait, le fichier muté restait muté dans
l'arbre, et l'artefact officiel pouvait être remplacé par une mesure
partielle.

Cette unité ferme la question par un **troisième état**. Une mutation dont
la suite a expiré n'est **ni tuée ni survivante** : elle est
`INDÉTERMINÉE`, et c'est un diagnostic sur la MESURE, pas un verdict sur
le code.

**La compter d'un côté ou de l'autre serait fabriquer une détection.**
C'est exactement la classe de défaut que ce harnais a déjà payée deux
fois : la couleur du terminal en 2026-09-06 — « 158 survécues sur 158 »,
dont des mutations tuées la veille — et le `.pyc` périmé en 2026-09-04,
où la source mutée n'était jamais lue. Les deux mesuraient autre chose que
le code, **en silence**.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` §1.0bis : le harnais n'est pas le
produit. L'unité **protège** la seule chose que la campagne fournit — un
verdict qu'on peut croire — et le temps d'opérateur qu'une campagne
pendue consomme sans rien rendre.

## Chemin nominal

Chaque suite tourne dans **sa propre session de processus**
(`start_new_session=True`), avec un délai maximal explicite. Elle rend sa
sortie avant le délai, la mutation est restaurée, la campagne continue.
Chaque résultat porte en plus **sa durée**, et le rapport porte la durée
totale : une campagne qui ralentit doit pouvoir le dire avec des chiffres,
pas avec une impression.

## Chemin d'erreur

Trois branches, trois actions correctives distinctes :

1. **Délai dépassé.** Le groupe de processus est arrêté — `SIGTERM` à la
   session entière, délai de grâce, puis `SIGKILL` — et la campagne
   **s'arrête**. L'opérateur relance avec un délai plus grand, ou cherche
   pourquoi la suite pend. Il ne reçoit **aucun** verdict sur cette
   mutation.

   **`subprocess.run(timeout=)` ne suffit pas** : il tue l'enfant direct,
   pas ses descendants. La suite portée lance des sous-processus — `git`,
   un second écrivain, un `gh` factice — qui survivraient à leur parent et
   continueraient de tenir des verrous et des fichiers. D'où la session et
   `killpg`.

2. **Un descendant survit au `SIGKILL`.** On refuse de continuer et on le
   dit : l'opérateur tue le groupe à la main avant toute relance. Publier
   une campagne pendant qu'un processus de la précédente tient encore un
   fichier mesurerait deux choses à la fois.

3. **La restauration n'a pas rendu le fichier à l'identique.** L'arbre de
   campagne est corrompu ; il est jeté, rien n'est publié. Une mutation
   qui resterait en place contaminerait **toutes** les suivantes, et elles
   tomberaient toutes — un « 0 survivante » obtenu ainsi ne prouverait
   rien.

## Interruption

Un `Ctrl-C` ou un `SIGTERM` sur la campagne : la restauration est en
`finally`, donc le fichier muté revient. L'arbre de campagne est un
répertoire temporaire, détruit avec le processus. **L'artefact officiel
n'est jamais touché en cours de route** — il ne s'écrit qu'à la toute fin,
sur une campagne complète.

## Reprise

Aucune : une campagne ne reprend pas au milieu. Elle se relance depuis le
début, parce qu'une mesure partielle recollée à une autre ne dit pas sur
quel arbre chaque moitié a tourné.

## Surfaces jumelles

**Celle qu'il ne faut pas créer.** La tentation est d'ajouter
`INDÉTERMINÉE` au format publié pour « quand même publier quelque chose ».
Refusé, et c'est normatif : le schéma de
`docs/machine/MUTATION-EXECUTION.json` décrit des campagnes **complètes**.
Y glisser un état partiel ferait lire « campagne » à un fragment, et les
tests de fraîcheur — qui n'itèrent que sur les clés présentes — ne
pourraient plus rien exiger. Le diagnostic va dans une **sortie JSON
temporaire, sur un chemin distinct**, jamais dans l'artefact.

**Celle qui existe déjà et ne bouge pas.** `measured_on` est dérivé de
l'ensemble muté, jamais écrit à la main. On n'y touche pas.

## Doubles nécessaires

Deux, **stricts** :

- **Une commande qui pend et qui engendre.** Un shell qui lance un
  petit-fils, puis attend sans fin. C'est ce qui prouve l'arrêt des
  descendants : sans petit-fils, un `subprocess.run(timeout=)` nu
  passerait le test.
- **Une suite qui DÉCLARE expirer**, pour éprouver `run()` sans attendre
  un vrai délai. Elle lève l'exception d'expiration au énième appel,
  numéro déclaré. Elle ne rend jamais un résultat plausible.

Aucun faux `pytest` : la frontière bornée est extraite en une fonction qui
lance un argv quelconque, donc elle se teste sur `sleep`, pas sur la suite
entière. Un double de la suite portée aurait été un décor.

## Bloqueur MVP contre dette

**Bloqueur** : les quatre garanties d'acceptation — arrêt contrôlé,
restauration vérifiée, artefact précédent préservé, aucune détection
fabriquée. La campagne de publication de l'unité B ne tourne pas avant.

**Dette nommée, non ouverte ici** : les deux travailleurs isolés et la
réutilisation vérifiable par empreintes. Elles viennent APRÈS et
utiliseront cette frontière déjà testée. **Checkpoint de fermeture** :
leur paquet complet actualisé, estimé sur cette base réelle, et livré
seulement s'il tient les plafonds.

## Tests d'effet attendus

| garantie | test qui tombe si on la retire |
|---|---|
| une commande qui pend est arrêtée au délai | `test_a_command_that_never_returns_is_stopped_at_the_deadline` |
| **ses descendants meurent aussi** | `test_the_grandchild_dies_with_the_group` |
| un descendant survivant est dit, pas ignoré | `test_a_surviving_descendant_refuses_to_continue` |
| la campagne s'arrête, elle ne passe pas à la suivante | `test_an_expired_suite_stops_the_campaign` |
| aucune détection fabriquée | `test_an_indeterminate_mutation_is_neither_killed_nor_survivor` |
| le fichier muté est restauré | `test_the_mutated_file_is_restored_even_on_expiry` |
| la restauration est VÉRIFIÉE, pas supposée | `test_a_restoration_that_did_not_take_is_refused` |
| l'artefact officiel reste intact à l'octet | `test_the_official_artefact_is_untouched_after_an_expiry` |
| le format officiel n'accueille pas de fragment | `test_the_temporary_output_is_not_the_official_artefact` |
| les durées sont mesurées et publiées | `test_each_result_carries_its_duration` |
| **le contrôle** : une campagne normale aboutit toujours | `test_a_campaign_that_completes_still_writes_the_artefact` |

Le dernier n'est pas un ornement : sans lui, une frontière qui échouerait
**toujours** passerait toutes les autres scènes.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si elle exige : de modifier le
format publié de l'artefact ; de réduire la suite portée, la table des
mutations ou les règles de verdict ; d'introduire la moindre
parallélisation ; ou de toucher un octet de L1–L3.

## Estimation, mesure et marge

| grandeur | estimé | mesuré | marge sous le plafond |
|---|---|---|---|
| `lignes_production_estimees` | 106, puis 200 | **299** | **1 sur 300** |
| `branches_non_nominales` | 3 | 3 | 5 sur 8 |
| `budget_semantique` | 2 | à relever à la clôture | 4 sur 6 |

**D'où venait 106, et d'où viennent 200.** L'écart est de **89 %** — de
loin le plus grand que j'aie déclaré, et il tombe exactement sur
l'incertitude que j'avais nommée : « l'arrêt d'un groupe de processus a
plus de cas qu'il n'y paraît ».

| bloc | estimé | mesuré |
|---|---|---|
| frontière bornée (`_borne`, l'arrêt, l'exception) | 50 | **101** |
| restauration `finally` + vérification | 13 | ~22 |
| arrêt de campagne sans verdict fabriqué | 12 | ~25 |
| artefact préservé + sortie temporaire | 18 | ~28 |
| mesures de durée | 10 | ~14 |
| option de délai | 8 | ~10 |

**Ce que j'avais manqué, nommément :**

1. **`os.killpg(groupe, 0)` ne répond pas ce que je croyais.** macOS rend
   `EPERM`, et non `ESRCH`, pour un groupe qui ne contient plus que des
   **zombies**. « Je n'ai pas le droit » se confondait avec « il reste
   quelqu'un », et la campagne aurait refusé de continuer à cause d'un
   processus déjà mort. Il a fallu `_membres_vivants()` — 25 lignes — qui
   lit `ps -A` et filtre sur le `pgid` en écartant l'état `Z`. Et en
   PORTABLE : `ps -g` ne désigne pas la même chose sous macOS et sous
   Linux, or la CI tourne sous Linux.
2. **Moissonner notre propre enfant avant de constater.** Tant qu'il est
   zombie, il compte comme membre du groupe pour tout ce qui interroge le
   système.
3. **Le socle n'est pas une mutation.** Quand la suite de RÉFÉRENCE
   expire, dire « la mutation n'est ni tuée ni survivante » est faux d'un
   mot — aucune mutation n'a été appliquée. Il a fallu séparer le message
   de `_borne`, qui ne sait pas ce qu'il lance, de celui de `run()`, qui
   le sait.
4. **Le diagnostic devait sortir du dépôt.** Sous `docs/`, un `git add -A`
   distrait l'aurait committé, et un fragment de campagne versionné aurait
   fini par être lu comme une mesure.

Sur les 200 lignes, **68 sont des commentaires et 19 sont vides** : 113
lignes de code et de messages. Les commentaires portent les quatre
constats ci-dessus, qui sont exactement ce qu'un lecteur ne peut pas
redécouvrir en lisant le code.

Le chiffre est recalibré à 200 avant le premier push, les deux chiffres
conservés ici. Le résultat exécutable est inchangé, aucun comportement
n'est ajouté au-delà des quatre garanties d'acceptation, et **rien n'a été
retiré pour faire baisser le compteur**.

Tout est dans `scripts/mutate_execution.py`, compté comme production.

**Les preuves ne coûtent rien au compteur, et c'est un fait, pas une
astuce** : le harnais ne se mute pas lui-même — la table ne porte que des
fichiers de `machine/`. La démonstration passe donc par les tests, qui ne
sont pas comptés. Estimation : ~220 lignes de tests.

**LA MARGE EST DE UNE LIGNE.** Le périmètre est arrêté par le mandat :
aucune parallélisation, aucune empreinte de réutilisation, aucune
sélection de tests. Elles sont nommées comme dette ci-dessus.

**L'incertitude déclarée s'est réalisée, et au-delà.** J'avais écrit :
« le risque porte sur la frontière bornée elle-même — le groupe déjà mort,
le signal refusé, le descendant qui ignore `SIGTERM` ». C'était la bonne
zone, mais le facteur était faux : j'ai estimé 50 lignes là où il en
fallait 101. Trois estimations basses de suite (85 → 128, 123 → 137,
106 → 200), et l'écart grandit. La leçon à retenir pour la suite : **une
frontière qui parle au système d'exploitation ne s'estime pas comme du
code de domaine** — ses cas ne sont pas dans la spec, ils sont dans le
comportement de la plateforme, et ils se découvrent en la touchant.

## Ce que les objections de revue ont coûté, et ce qu'elles ferment

Trois objections, toutes VALID, éprouvées sur processus réels avant d'être
corrigées. Elles ajoutent **99 lignes** — de 200 à 299.

1. **`ps` sans délai, code de sortie ignoré.** Un `ps` qui échoue rend une
   sortie vide ; la boucle n'itérait sur rien et concluait « aucun
   survivant » **sans avoir rien regardé**. Mesuré : groupe réellement
   vivant `[45408]`, réponse du contrôle `[]`. C'est la classe de défaut
   que ce harnais a déjà payée deux fois — la couleur du terminal, puis le
   `.pyc` — rentrée par le contrôle censé la fermer. Fermé par
   `ObservationImpossible` : lever, jamais rendre zéro, et `INDENOMBRABLE`
   remonte à l'appelant qui s'arrête au lieu de conclure.

2. **Le nettoyage ne couvrait que `TimeoutExpired`** — et c'était une
   régression que j'avais introduite. `start_new_session=True` sort
   l'enfant du groupe de premier plan : le `SIGINT` d'un Ctrl-C ne
   l'atteint plus. Avant la session, l'enfant mourait avec la campagne ;
   la session seule transformait donc un nettoyage automatique en **fuite
   garantie**. Mesuré : Ctrl-C → petit-fils SURVIT, SIGTERM → petit-fils
   SURVIT. Fermé par un nettoyage en `finally` et un démontage armé par
   `main()`, vérifié : les deux petits-fils meurent.

3. **L'escalade vers `SIGKILL` n'était pas démontrée.** La scène utilisait
   `sleep`, qui meurt sur `SIGTERM` : retirer l'escalade laissait le test
   vert. Fermée par un descendant qui fait `trap "" TERM`.

**Chaque correctif est gardé, vérifié en le retirant** : le contrôle du
code de sortie, le garde « `ps` muet », `INDENOMBRABLE`, l'escalade et le
nettoyage en `finally` font tomber leur scène quand on les enlève.

**Une erreur de ma méthode de vérification, corrigée.** Mon premier
contrôle annonçait qu'une scène passait sans son correctif. C'était faux :
le remplacement visait la première occurrence du fichier, qui se trouvait
dans la **table de mutations**, pas dans la fonction. Le garde n'avait
jamais été retiré. Les vérifications ci-dessus sont bornées au corps de la
fonction visée.

## Pourquoi la parallélisation n'est PAS dans cette tranche

Le paquet complet ne tient pas. Cette unité occupe **299 lignes sur 300**
à elle seule ; les six travailleurs sont estimés à **~85 lignes** de plus,
soit ~384 — au-dessus du plafond.

La coupe n'est donc pas un choix : c'est le plafond, et c'est aussi
l'ordre déjà fixé — **jamais de parallélisation livrée avant le timeout**.
Les six travailleurs partent du `main` qui contiendra cette frontière, et
ils l'utiliseront déjà testée.

**La marge d'une ligne est dite, pas cachée.** Toute correction
supplémentaire sur cette unité la fait passer au-dessus : elle imposerait
une nouvelle coupe, pas un retrait de preuve.

## Clôture

Les coûts réels — `minutes_hebergees`, `appels_modele`, et le chiffre
déclaré à côté — se déposent dans le **commentaire de clôture de la PR**,
après le merge. Pas ici : un brief modifié compte comme un brief de la
livraison en cours, et la suivante serait refusée.
