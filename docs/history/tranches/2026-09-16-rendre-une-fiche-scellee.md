---
resultat_executable: Depuis une fiche scellée et le strategy_id durable, les textes complets des trois états se produisent de façon déterministe — valeurs nues en décimal fixe, expiration vérifiée en UTC, état le plus long borné — et toute donnée absente, incohérente ou trop longue refuse avant le moindre effet.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 408
branches_non_nominales: 5
budget_semantique: 4
---

# Tranche — Rendre exactement une fiche scellée

*Première livraison du récepteur Telegram (lot L4a-2) de `MACHINE-V2.md`
§2quater.6, sous la précision « le récepteur réutilise les seules
primitives d'écriture durable » (révision R8). Menée en **une seule
livraison** sur décision de Vincent du 2026-09-16, après la recalibration
des lignes de production à deux niveaux (#491). **Ici : aucun envoi, aucun
bouton, aucun clavier** — proposer le message dans un ordre sûr et répondre
aux clics restent les deux livraisons suivantes. Base réelle : `1e94d11`.*

## Incertitude décisionnelle réduite

**Le texte que verra l'approbateur est-il une fonction déterministe des
lignes durables, ou une mise en forme qui s'autorise des libertés ?**
Aujourd'hui rien n'affiche. Or §2quinquies.8 point 4 exige que la fiche
complète tienne dans un message, et le consentement porte sur ce qui est
montré : un arrondi, une unité ajoutée, une adresse tronquée ou une
notation scientifique changent ce qu'un humain croit approuver, **sans
changer une ligne de registre**.

## Métrique primaire

Métrique 7 de §2quinquies : un clic ne peut devenir qu'une décision
durable. Cette livraison en tient la première condition — ce qui est montré
est exactement ce que les registres portent.

## Chemin nominal

Des fonctions **pures** : des valeurs déjà lues vers du texte. Aucune
n'ouvre de fichier, ne lit d'horloge, ne parle au réseau, n'écrit une ligne
— et aucune ne produit de clavier.

1. **`texte_initial(proposee, *, maintenant=None)`** — réseau et **adresse
   publique complète** en première ligne, **expiration absolue en UTC** en
   deuxième, puis la fiche : quantité demandée nommée exacte, estimations
   notionnelle et de risque dans leur propre bloc, chacune libellée comme
   telle.
2. **`texte_confirmation(proposee)`** — le résumé exact, reconstruit depuis
   la proposition durable, qui vérifie **autant** que le premier écran.
3. **`texte_etat(decision, publication)`** — l'état final, qui n'affirme
   « publiée » que sur une publication fournie par la définition unique de
   la concordance.
4. **`borne_respectee(proposee)`** — mesure **l'état le plus long**, qui
   est l'écran initial, et le compare à l'unique constante de borne.

**L'affichage se prend POSITIVEMENT dans la liste blanche fermée** —
`FIELDS` plus le `strategy_id` durable. Prendre dans la liste plutôt que
retirer ce qui n'en est pas a deux effets : aucun champ inconnu ne peut
apparaître, et le module n'importe **ni le registre ni un de ses
écrivains**. Aucune plateforme, aucune unité, aucun arrondi, aucune
notation scientifique, aucune troncature. Le décompte restant, s'il est
demandé, dérive de l'instant **fourni**.

**Définition unique des métadonnées** : elle quitte le module écrivain des
propositions pour le module de fiche — seul module de la couche qui
n'importe que la bibliothèque standard. Le jugement d'accord cesse ainsi
d'importer un écrivain.

## Chemin d'erreur

Cinq branches, cinq actions correctives distinctes :

1. **Champ requis absent ou vide, ou proposition illisible** → refus ; la
   proposition se corrige à la source, jamais à l'affichage.
2. **Valeur non finie, ou qui n'est pas un scalaire nu** → refus ; une
   valeur qu'on ne sait pas écrire exactement ne s'affiche pas.
3. **Expiration qui n'est pas un instant UTC lisible** → refus ; un
   consentement sans échéance vérifiable n'en est pas un.
4. **Empreinte de la fiche qui ne se recalcule pas** → refus ; la fiche a
   changé depuis son scellage.
5. **État le plus long au-delà de la borne** → refus **avant tout effet** ;
   la fiche se réduit à la source, elle ne se découpe jamais en deux
   messages dont le second pourrait manquer.

## Interruption

Rien n'est écrit et rien n'est envoyé : une interruption ne laisse aucune
trace.

## Reprise

Les mêmes lignes durables redonnent le même texte, au caractère près : le
rendu est une fonction, sans état ni mémoire de processus.

## Surfaces jumelles

- **Fermée** : la définition du retrait des métadonnées vit à un seul
  endroit, dans le module de fiche.
- **Fermée** : une seule constante de borne, lue du module d'envoi, jamais
  recopiée — les livraisons suivantes liront la même.
- **Fermée** : la concordance d'une publication n'est **pas** rejugée ici ;
  le rendu reçoit la ligne que la définition unique a retenue, et refuse
  seulement ce qui n'est manifestement pas une publication.

## Doubles nécessaires

Aucun : ni réseau, ni Telegram, ni horloge. Les valeurs des scènes sont
réelles et l'instant est fourni.

## Bloqueur MVP contre dette

**Bloqueur** : un texte exact, vérifié et borné, avant tout envoi.

**Dette nommée, hors de cette livraison** : l'émetteur, l'ordre d'envoi et
l'état « void — never proposed » ; les claviers, la réponse aux clics, la
reprise et l'état publié ; la mise à jour de `docs/PILOTAGE.md` ; le
descripteur de stratégie, le descripteur de marché, l'unité de cotation et
le cycle de vie de l'ordre, qui ne sont pas des exigences validées.

## Justification de cohésion

**Un seul contrat, indivisible** : « ce qui est montré est exactement ce
que les registres portent » ne se prouve pas par moitiés. Vérifier et
formater une valeur sans composer l'écran ne garantit rien qu'un
utilisateur puisse lire ; composer l'écran sans la vérification livrerait
un texte qui affiche ce qu'il n'a pas contrôlé.

**Des preuves inséparables de leur code** : la borne se mesure sur l'état
le plus long, et démontrer QUE c'est l'écran initial exige les deux écrans ;
la scène calibrée sur la valeur exacte de la limite exige que le rendu
complet existe. Dix-huit
mutations couvrent ce seul contrat, et aucune ne tient sans les autres.

**Ce qu'une coupe coûterait sans réduire le risque** : deux livraisons,
deux campagnes de mutations, deux passages de revue et deux runs de CI pour
le même périmètre — et une première moitié qui ne rend aucun texte
observable, donc invérifiable par autre chose que ses propres tests. Le
découpage a déjà été tenté le 2026-09-16 : il produisait 295 lignes sans
une seule mutation, c'est-à-dire un résultat sans sa preuve.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| réseau et adresse complète en première ligne, expiration en deuxième | scène sur l'ordre des deux premières lignes |
| adresse et empreintes jamais tronquées | scène : la valeur affichée est égale à celle de la fiche |
| quantité demandée et estimations distinguées | scène sur les libellés et l'ordre des blocs |
| décimal fixe, jamais de notation scientifique | scènes sur une très petite et une très grande valeur |
| valeur non finie refusée | scènes sur l'infini, moins l'infini et le non-nombre |
| valeur qui n'est pas un scalaire nu refusée | scènes sur un booléen, une liste, un objet |
| expiration non UTC refusée | six scènes de formes voisines |
| empreinte non recalculable refusée | scène |
| chaque champ requis, absent ou vide, refusé | deux scènes paramétrées sur toute la liste close |
| la confirmation vérifie autant que le premier écran | scène paramétrée sur toute la liste close |
| état le plus long borné avant tout effet | scène calibrée sur la valeur exacte de la limite |
| la borne porte sur l'écran initial, qui est le plus long | scène sur l'ordre des deux longueurs — l'ancienne était verte par construction |
| la borne est celle du module d'envoi | scène qui compare les deux constantes |
| un état final ne s'affiche que sur une publication | scènes sur l'absence et sur une fausse publication |
| aucun mot ne suggère qu'un ordre a bougé | scène sur sept mots d'envoi |
| le rendu n'importe aucun écrivain du registre | scène qui nomme les écrivains un à un |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un octet des couches d'exécution, de
mise à plat ou de sonde testnet, une horloge lue, un envoi, un clavier, un
contact Telegram, un champ hors de la liste close, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **408** (estimée 380, puis 395, puis 401) | 42 sous le refus dur de 450 | **mesurées : 401** — 301 pour le module de rendu et le déplacement des métadonnées, **100** pour les dix-huit mutations. Deux écarts, tous deux d'arithmétique et à périmètre inchangé : les mutations pesaient 100 lignes et non ~85 ; puis le module en a gagné 6, celles qui expliquent pourquoi la borne porte sur l'écran initial — une survivante de campagne a révélé que la garantie annoncée était inatteignable. Troisième écart, de même nature : le module d'envoi a dû être ajouté aux fichiers portés dans l'arbre isolé de campagne — sans lui, le rendu n'y est pas importable et la campagne refuse de mesurer sur un rouge. **Au-dessus de la cible de 300, d'où la justification de cohésion ci-dessus** |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 4 | 2 sur 6 | mesuré par le découpeur du gate sur ce diff exact |
| fichiers | **10** | 2 sur 12 | brief, marqueur, module de rendu, module de fiche, module écrivain des propositions, jugement d'accord, scènes, catalogue de mutations, artefact, manifeste |

**Première livraison menée sous le régime recalibré** : elle compte pour le
relevé 1 sur 5 de la clause de réévaluation des seuils.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
