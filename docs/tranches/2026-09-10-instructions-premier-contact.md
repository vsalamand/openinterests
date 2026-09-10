---
resultat_executable: les instructions du premier contact décrivent le runner tel qu'il est mergé, et rien de plus
source_autoritative: src/openinterests/research/machine/probe_run.py
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 2
---

# Tranche — les instructions du premier contact, remises au niveau du code

*Livraison **documentaire**. Aucun code, aucun test, aucun comportement.
Elle referme la dette déclarée par la PR #448 : deux documents y étaient
laissés **sciemment faux**, et le brief le disait.*

## Incertitude décisionnelle réduite

*Les instructions du premier contact sont-elles exécutables ?* Non, et
elles étaient fausses en deux endroits. Le plan externe annonçait encore
« **l'étape 4 n'existe pas encore** » alors que le runner est mergé
(`0ca3a8d`) ; l'exemple d'autorisation nommait **dix** modules quand la
table en compte **quatorze**. Un opérateur suivant ces pages aurait tapé
des commandes incomplètes et signé une autorisation qui ne couvre pas le
code exécuté — c'est-à-dire une autorisation qui n'autorise rien de ce qui
tourne.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Ce qui est protégé et ne bouge pas :
capital, secrets, ordres indéterminés, mise à plat, récupération. Une
instruction fausse au moment du premier contact réel coûte soit un
aller-retour, soit une exécution sur une autorisation trouée.

## Chemin nominal

Chaque affirmation a été **vérifiée contre le code mergé**, jamais recopiée
d'un brouillon : arguments obligatoires extraits par AST des appels à
`_argument`, codes de sortie lus sur les `return`, fichiers publiés lus sur
les appels à `write_durably`, couverture lue depuis `probe_pilot.MODULES`.

Les trois documents disent désormais : les quatre verbes et leurs arguments
**réellement exigés** — `recover` n'en demande pas d'autorisation, ce qu'un
brouillon affirmait à tort ; les codes de sortie fermés (`0` sur le seul
succès du verbe, `1` sinon, refus sur stderr, **pas de troisième code**) ;
les quatre fichiers qu'une campagne publie ; les quatorze modules de
l'exemple d'autorisation.

**Quatre niveaux distingués**, parce que les confondre est la façon la plus
simple de prendre une répétition pour une preuve :

| niveau | établit | n'établit pas |
|---|---|---|
| identité locale | clé, compte, épingles | rien de l'exchange |
| autorisation conforme | le document nomme ce code, ce run, ce compte | que la campagne réussira |
| répétition sans ordre | tous les contrôles passent, **aucun transport** | qu'un ordre partirait |
| campagne exécutée | ce que l'exchange a répondu | rien avant d'avoir tourné |

## Chemin d'erreur

Aucun chemin d'exécution : ce sont trois fichiers de texte. Le seul mode de
défaut est **une affirmation fausse**, et il est fermé par la méthode :
tout ce qui est écrit est dérivé du code par lecture mécanique, et un test
de cohérence existe déjà côté code (`MODULES` = fermeture exacte). Une
divergence future entre l'exemple d'autorisation et la table se verrait au
premier `modules_digest()`.

## Interruption

Interrompue, cette livraison ne laisse aucun état partiel : des fichiers
écrits ou non, et git le dit. Aucun processus, aucun verrou, aucun réseau.

## Reprise

Relancer, c'est réécrire les mêmes octets depuis les mêmes sources : la
dérivation est une lecture du code, sans mémoire entre deux exécutions.

## Surfaces jumelles

- **la liste des modules** — l'exemple d'autorisation la RECOPIE
  nécessairement (c'est un exemple de document externe). C'est la seule
  duplication assumée, et elle est bornée : `modules_digest()` refuse une
  autorisation dont la table diverge, donc la copie fausse se détecte à
  l'exécution plutôt qu'à la relecture.
- **les commandes** — écrites une fois, dans le plan externe. PILOTAGE y
  renvoie et ne les redit pas.
- **les garanties** — le plan dit ce qui est établi ; PROBE-AUTHORIZATION
  dit ce qui ne l'est pas. Aucun des deux ne répète l'autre.

## Doubles nécessaires

Aucun. La vérification est une lecture du code source mergé, reproductible
par quiconque : extraction AST des arguments, lecture des `return`, import
de `MODULES`.

## Bloqueur MVP contre dette

**Bloqueur, tenu ici** : la suppression des deux affirmations périmées ; les
arguments réellement exigés ; les codes de sortie ; les fichiers publiés ;
les quatorze modules ; la distinction des quatre niveaux ; et la phrase qui
manquait le plus — **aucun résultat hors ligne n'est une preuve
d'exchange**.

**Aucune dette ouverte par cette livraison.** D1 à D6 restent inchangées
avec leurs points de fermeture ; aucune n'est rouverte. Le montant de
retrait reste absent du dépôt : il appartient au GO externe.

## Tests d'effet attendus

Aucun test automatisé : il n'y a pas de comportement. Ce qui en tient lieu
a été fait et est reproductible — l'exemple d'autorisation contient
exactement `probe_pilot.MODULES`, vérifié par comparaison d'ensembles ; le
bloc JSON reste valide ; la chaîne « n'existe pas encore » a disparu du
plan.

L'effet attendu se constatera au premier contact : un opérateur suivant ces
pages tape des commandes qui fonctionnent, et signe une autorisation qui
couvre le code qui tourne.

## Règle d'arrêt

- **Toute contradiction exigeant un changement de code** arrête cette
  livraison : elle est documentaire, et une mise en cohérence qui
  demanderait de modifier le comportement n'en est plus une.
- **Toute nouvelle exigence** l'arrête aussi : ces pages décrivent ce qui
  est livré, elles ne le complètent pas.
- **Second BLOCK de la même famille** : arrêt et rapport.
