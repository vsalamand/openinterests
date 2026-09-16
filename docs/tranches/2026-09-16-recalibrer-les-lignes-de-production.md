---
resultat_executable: Une livraison au-dessus de la cible de lignes de production n'est plus refusée mais doit porter sa justification de cohésion, et le refus redevient dur au-delà du second seuil.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 65
branches_non_nominales: 2
budget_semantique: 5
---

# Tranche — Recalibrer les lignes de production, à deux niveaux

*Décision de Vincent du 2026-09-16, prise après la mesure de « Rendre
exactement une fiche scellée » : 295 lignes de production avant la moindre
mutation, pour un paquet cohérent d'environ 355 à 365. Recalibration
**globale du projet**, pas dérogation locale. Base réelle : `22b2719`.*

## Incertitude décisionnelle réduite

**Le plafond de lignes borne-t-il le coût de la revue, ou force-t-il des
coupes qui l'augmentent ?** Un seuil unique ne sait pas distinguer une
livraison qui mélange des sujets d'un contrat cohérent dont les preuves
sont inséparables. Couper le second produit deux livraisons, deux
validations complètes, deux revues — pour le même risque. La question se
ferme en donnant au seuil **deux niveaux et une obligation de dire**.

## Métrique primaire

Aucune métrique de la spécification n'est touchée : ce contrôle borne une
dépense de revue, pas un comportement de la machine. Il protège
indirectement la métrique 7 en évitant qu'une garantie soit coupée en deux
livraisons dont la première serait incomplète.

## Chemin nominal

Le contrôle de cadrage tient désormais **deux tables** : `CIBLES`, la cible
normale de planification, et `PLAFONDS`, le refus dur. Pour chaque grandeur
déclarée dans le brief :

1. au-dessus du refus dur → la livraison se **découpe**, comme avant ;
2. au-dessus de la cible seulement → le brief doit porter une section
   « Justification de cohésion » d'au moins trois lignes non vides ;
3. à la cible ou en dessous → rien de plus n'est demandé.

Seules les lignes de production ont deux niveaux distincts (300 et 450).
Les branches non nominales et les morceaux de revue gardent une cible
**égale** à leur plafond : aucune bande n'existe pour elles, et le
mécanisme y est donc inerte.

## Chemin d'erreur

Deux branches, deux gestes distincts pour celui qui les reçoit :

1. **Section de justification absente** alors qu'une grandeur dépasse sa
   cible → refus qui nomme la grandeur, sa valeur, sa cible et la section
   attendue. Geste : écrire la justification, ou découper.
2. **Section présente mais trop courte** pour porter les trois points →
   refus qui compte les lignes trouvées. Geste : compléter le
   raisonnement, pas rallonger le texte.

## Interruption

Le contrôle ne lit que l'index et n'écrit rien. Une interruption ne laisse
aucune trace et ne fait passer aucune livraison : un contrôle qui n'a pas
conclu sort en ignorance, jamais en vert.

## Reprise

Aucun état : le même index redonne le même verdict. Un brief refusé se
corrige puis se rescelle, et le contrôle se relance à l'identique.

## Surfaces jumelles

- **Fermée** : cible et refus dur sont publiés dans le tableau du contrat
  en **deux colonnes**, et deux tests comparent chacune à ce que la CI
  applique réellement. L'ancien test ne comparait qu'une colonne — publier
  une cible fausse n'aurait rien cassé.
- **Fermée** : aucun Skill ne recopie un chiffre ; le test qui l'interdit
  couvre maintenant les cibles **et** les plafonds.
- **Non touchée** : le plafond de douze fichiers reste lu dans
  `analysis/qa.py`, jamais recopié — il vient de la spécification gelée
  (`docs/MACHINE-V2.md` §2quater.6, empreinte vérifiée intacte) et cette
  livraison n'y touche pas.

## Doubles nécessaires

Aucun. Les tests construisent de vrais dépôts temporaires et lancent le
vrai contrôle : c'est son verdict qui est observé, pas une imitation.

## Bloqueur MVP contre dette

**Bloqueur** : sans ce deuxième niveau, une livraison cohérente de 355
lignes n'a que deux issues, toutes deux mauvaises — être coupée en deux
validations pour le même risque, ou faire baisser le compteur en retirant
une preuve.

**Dette nommée, hors de cette livraison** : le plafond de fichiers reste à
douze ; le porter à quinze exigerait une révision de la spécification
gelée, décidée avant toute mesure, et n'est pas demandé.

**Les deux seuils sont révisables, et la clause le dit** : le contrat porte
une réévaluation après cinq livraisons menées sous ce régime — ou plus tôt
si deux livraisons rencontrent le même blocage de taille. Elle se nourrit
des clôtures naturelles, ne provoque aucune exécution, et conclut par une
recommandation : conserver, relever ou réduire. Aucun seuil ne bouge seul.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une livraison standard passe sans rien de plus | preuve 1, à la cible exacte |
| une livraison étendue et justifiée passe | preuve 2 |
| une livraison étendue et muette refuse | preuve 3, le refus nomme la section |
| au-delà du refus dur, le découpage n'est plus négociable | preuve 4, même avec justification |
| la cible est une borne incluse | scène à la cible exacte |
| le refus dur est une borne incluse | scène au refus dur exact |
| trois points exigés, pas un mot | scène avec une seule ligne |
| l'exigence ne se déclenche pas sous la cible | scène sous la cible |
| la cible publiée est celle qu'on applique | test de cohérence du contrat |
| le plafond de fichiers ne bouge pas | scènes existantes à douze et treize fichiers |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet de la spécification gelée, un
assouplissement du plafond de fichiers, de branches ou de morceaux de
revue, un paramètre de ligne de commande sur le contrôle, ou plus de douze
fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **65** (estimée 90) | 235 sous la cible | **mesurée : 60**, un seul fichier de production — le contrôle de cadrage. L'estimation initiale de 90 comptait à tort le contrat et les tests, qui ne sont pas de la production |
| `branches_non_nominales` | 2 | 6 sur 8 | — |
| `budget_semantique` | 5 | 1 sur 6 | le contrat et deux fichiers de tests pèsent dans le découpage |
| fichiers | **7** | 5 sur 12 | brief, contrôle, contrat, deux fichiers de tests, manifeste, marqueur |

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
