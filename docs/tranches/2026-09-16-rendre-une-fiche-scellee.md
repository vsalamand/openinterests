---
resultat_executable: Depuis une fiche scellée et les registres relus, les textes complets des trois écrans se produisent de façon déterministe — valeurs nues en décimal fixe, expiration vérifiée en UTC, état le plus long borné — et toute donnée absente, incohérente ou trop longue refuse avant le moindre effet.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 235
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — Rendre exactement une fiche scellée

*Première des trois livraisons qui composent « Voir et confirmer exactement une
intention dans Telegram » — lot du récepteur Telegram (L4a-2) de
`MACHINE-V2.md` §2quater.6, sous la précision « le récepteur réutilise les
seules primitives d'écriture durable » (révision R8). Recoupe de Vincent du
2026-09-16, plus conservatrice que le plan validé : proposer le message dans
un ordre sûr et répondre aux clics sont les livraisons 2 et 3. **Ici : aucun
envoi, aucun bouton, aucun clavier.** Base réelle : `22b2719`.*

## Incertitude décisionnelle réduite

**Le texte que verra l'approbateur est-il une fonction déterministe des lignes
durables, ou une mise en forme qui s'autorise des libertés ?** Aujourd'hui rien
n'affiche. Or §2quinquies.8 point 4 exige que la fiche complète tienne dans un
message, et le consentement porte sur ce qui est montré : un arrondi, une unité
ajoutée, une adresse tronquée ou une notation scientifique changent ce qu'un
humain croit approuver, sans changer une ligne de registre.

## Métrique primaire

Métrique 7 de §2quinquies : un clic ne peut devenir qu'une décision durable.
Cette livraison en tient la première condition — ce qui est montré est
exactement ce que les registres portent.

## Chemin nominal

Des fonctions **pures** : des valeurs déjà lues vers du texte. Aucune n'ouvre
de fichier, ne lit d'horloge, ne parle au réseau, n'écrit une ligne — et
aucune ne produit de clavier.

1. **`texte_initial(proposee, *, maintenant=None)`** — réseau et **adresse
   publique complète** en première ligne, **expiration absolue en UTC** en
   deuxième, puis la fiche : quantité demandée nommée exacte, estimation
   notionnelle à remplissage complet et estimation du risque à remplissage
   complet et au prix limite, chacune libellée comme telle.
2. **`texte_confirmation(proposee)`** — le résumé exact, reconstruit depuis la
   proposition relue.
3. **`texte_etat(decision, lignes)`** — les états non actionnables, établis
   depuis les lignes durables relues.
4. **`borne_respectee(proposee)`** — calcule **l'état le plus long**,
   confirmation comprise, et le compare à l'unique constante de borne.

**Valeurs nues** : affichage limité aux champs fermés de la fiche et au
`strategy_id` durable. Aucune plateforme, aucune unité, aucun arrondi, aucune
notation scientifique, aucune troncature d'adresse ou d'empreinte. Les nombres
finis sont rendus en **décimal fixe** ; le décompte restant, s'il est demandé,
dérive de l'instant **fourni**.

**Définition unique des métadonnées** : elle quitte le module écrivain des
propositions pour le module de fiche — seul module de la couche qui n'importe
que la bibliothèque standard, et que le module écrivain comme le jugement
d'accord importent déjà. Le récepteur cesse ainsi d'importer un écrivain, et
la définition reste unique.

## Chemin d'erreur

Cinq branches, cinq actions correctives distinctes :

1. **Champ requis absent ou vide** → refus ; la proposition se corrige à la
   source, jamais à l'affichage.
2. **Valeur non finie ou non représentable en décimal fixe** → refus ; une
   valeur qu'on ne sait pas écrire exactement ne s'affiche pas.
3. **Expiration qui n'est pas un instant UTC lisible** → refus ; un
   consentement sans échéance vérifiable n'en est pas un.
4. **Empreinte de la fiche qui ne se recalcule pas** → refus ; la fiche a
   changé depuis son scellage.
5. **État le plus long au-delà de la borne** → refus **avant tout effet** ;
   une fiche qui tient au premier écran mais pas à la confirmation est
   refusée, jamais découpée.

## Interruption

Rien n'est écrit et rien n'est envoyé : une interruption ne laisse aucune
trace.

## Reprise

Les mêmes lignes durables redonnent le même texte, au caractère près : le
rendu est une fonction, sans état ni mémoire de processus.

## Surfaces jumelles

- **Fermée** : la définition du retrait des métadonnées vit désormais à un
  seul endroit, importée par le module écrivain, le jugement d'accord et le
  rendu.
- **Fermée** : une seule constante de borne, lue du module d'envoi, jamais
  recopiée — les livraisons 2 et 3 liront la même.
- **Nommée, non fermée** : le formatage décimal exact existe déjà pour le prix
  représentable ; le rendu emploie la même bibliothèque décimale, sans
  partager de fonction tant qu'aucune n'est commune aux deux usages.

## Doubles nécessaires

Aucun : ni réseau, ni Telegram, ni horloge. Les registres des scènes sont
réels, et l'instant est fourni.

## Bloqueur MVP contre dette

**Bloqueur** : un texte exact, vérifié et borné, avant tout envoi.

**Dette nommée, hors de cette livraison** : l'émetteur, l'ordre d'envoi et
l'état « void — never proposed » (livraison 2) ; les claviers, la réponse aux
clics, la reprise et l'état publié (livraison 3) ; la mise à jour de
`docs/PILOTAGE.md`, comptée dès maintenant dans le cadrage de la livraison 3 ;
le descripteur de stratégie, le descripteur de marché, l'unité de cotation et
le cycle de vie de l'ordre, qui ne sont pas des exigences validées.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| réseau et adresse complète en première ligne, expiration en deuxième | scène sur l'ordre des deux premières lignes |
| adresse et empreintes jamais tronquées | scène : la valeur affichée est égale à celle de la fiche |
| quantité demandée, estimation notionnelle et estimation du risque distinguées | scène sur les trois libellés |
| décimal fixe, jamais de notation scientifique | scènes sur une très petite et une très grande valeur |
| valeur non finie refusée | scènes sur l'infini et sur une valeur illisible |
| expiration non UTC refusée | scène |
| empreinte non recalculable refusée | scène |
| état le plus long borné avant tout effet | scène : une fiche qui passe au premier écran mais pas à la confirmation est refusée |
| la borne est celle du module d'envoi | scène calibrée sur cette valeur exacte |
| définition unique des métadonnées | scène : le rendu n'importe aucun module écrivain |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de mise
à plat ou de sonde testnet, une horloge lue, un envoi, un clavier, un contact
Telegram, un champ hors des champs fermés de la fiche, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 235 | **65 sur 300** | ~160 le module de rendu sans clavier, ~60 les mutations, ~15 le déplacement de la définition des métadonnées ; remesurées sur le contenu scellé |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | ~25 000 caractères hors artefact |
| fichiers | **9** | **3 sur 12** | brief, marqueur, module de rendu, module de fiche, module écrivain des propositions, jugement d'accord, scènes, catalogue de mutations, artefact |

**Paquet des trois livraisons, estimé avant la première** : rendre la fiche
(ici, 235) ; proposer dans un ordre sûr (~210, avec l'émetteur, la doublure à
quatre verbes et l'état « void ») ; répondre aux clics (~240, avec la reprise,
les claviers et `docs/PILOTAGE.md`). Chacune garde sa marge ; aucune ne se
découpe a posteriori.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
