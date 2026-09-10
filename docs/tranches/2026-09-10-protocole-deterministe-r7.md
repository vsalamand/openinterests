---
resultat_executable: Le plan de sonde exécute les cinq scénarios de §2ter.5 (R7) — chaque condition de PASS atteignable par le seul fait de l'exécuteur, sans attendre un mouvement du marché.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 300
branches_non_nominales: 8
budget_semantique: 5
---

# Tranche — Le protocole déterministe de R7

> **Adjudication consignée — C4-concurrence.** §2ter.5 dit « annulation
> envoyée **au même instant** que l'ordre traversant ». Vincent a tranché
> le 2026-09-10 : « au même instant » signifie **opérationnellement**
> qu'**aucune barrière d'observation** ne sépare les deux envois — pas
> deux threads, pas deux appels strictement simultanés. Séquence
> normative : un `place` `Ioc` traversant ; son accusé volontairement
> jeté ; **immédiatement** un `cancel` sur le même `cloid` ; **entre les
> deux, aucun `orderStatus`, aucune lecture de fills, aucune lecture de
> position, aucune attente, aucun `sleep`** ; la réponse du `cancel`
> enregistrée et **jamais** utilisée comme verdict ; puis seulement, les
> relectures bornées ; la conclusion tirée d'elles seules ; classe non
> terminale, réponse illisible, ordre potentiellement vivant ou position
> **indéterminée** = BLOCK ; aucun second `place`, aucun second `cancel`,
> aucune relance. Cette adjudication **clarifie R7 sans modifier le gel**.

## Incertitude décisionnelle réduite

**Le plan gelé est-il exécutable par le seul fait de l'exécuteur ?** Sous
R6 il ne l'était pas : `C1a` exigeait le remplissage d'un achat `Alo` placé
à l'écart du carnet, `C1c` son remplissage partiel, et `C2` se lisait sur
leurs exécutions. R7 refait le plan autour de **deux primitives** — l'ordre
qui **repose** et l'ordre qui **s'exécute** — et cette tranche le
transpose. Après elle, aucune condition de PASS n'attend un mouvement du
marché.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis) : une campagne dont les scénarios sont
inatteignables ne mesure pas une opérabilité faible — elle ne mesure rien.

## Chemin nominal

**Cinq scénarios, coin `ETH`, transposés de §2ter.5 :**

| scénario | ce qu'il porte |
|---|---|
| `repos-annule` | C1-repos — `Alo` à l'écart, **observé ouvert**, annulé, relu terminal : même `oid`, classe Annulé, **zéro exécution** |
| `repos-accuse-perdu` | C1-repos-sans-accusé + **C3** + **C4-repos** — accusé jeté, latence d'indexation publiée, puis annulation et relecture terminale, zéro exécution |
| `remplissage-clos` | C1-exécutable + **C2** + **C4-après-fill** — `Ioc` traversant exécuté, annulation tentée APRÈS le fill, fills retrouvés par `oid` clôture comprise, position relue nulle |
| `concurrence` | **C4-concurrence**, selon l'adjudication ci-dessus |
| `flat` | sonde de mise à plat §2ter.2.6 après accusé perdu provoqué |

**La classe terminale attendue est une DONNÉE** (`EXPECTS`), jamais la
prose de `WHAT` : la vérifier sur une phrase reviendrait à écrire une
expression régulière, et un scénario revenu sous un autre libellé
passerait. `concurrence` n'en déclare **aucune** — §2ter.5 dit « quelle que
soit la réponse » ; ce qui est exigé est que la classe soit **terminale**,
et cela se lit sans la nommer.

**L'attente est bornée et elle attend vraiment** : six lectures au plus,
2 000 ms entre deux, la temporisation **injectée** pour qu'aucun test ne
dorme. L'épuisement n'est jamais un PASS ; il arrête là où le sort d'un
ordre reste inconnu, et il est un **résultat négatif publié** là où
l'exchange a le droit d'être en retard (indexation des fills).

**La garde de `tif`** consulte `FACTOR_BY_TIF` — la table même que le port
lit pour choisir son facteur. La liste précédente n'admettait que les `tif`
qui reposent : elle fermait le seul chemin capable de produire une
exécution.

**Plafond d'appels : 120**, mesuré à **102** sur la doublure pour le chemin
nominal complet, cinq scénarios compris. La marge n'est pas décorative :
chaque attente bornée peut coûter jusqu'à six lectures là où le nominal en
consomme une ou deux.

## Chemin d'erreur

1. **Prix ou quantité inatteignables** — l'intention ne part pas, BLOCK.
2. **Ordre rejeté à l'entrée**, cause non reconnue — BLOCK, aucune
   re-tentative.
3. **Marge insuffisante** — BLOCK nommé ; l'action est de **financer**, ni
   de corriger du code, ni de constater un carnet.
4. **`Ioc` non apparié** — **résultat négatif**, la campagne continue :
   rien n'est vivant, rien n'est ouvert, l'exchange a répondu. L'action est
   de constater le carnet du réseau d'essai.
5. **Attente bornée expirée sur un statut** — BLOCK nommé, avec le nombre
   de lectures et le dernier état lu.
6. **Fills non indexés dans la borne** — résultat négatif publié, pas une
   panne : l'exchange a le droit de différer son index.
7. **Position indéterminée** (lecture illisible) — BLOCK. Une position
   **non nulle** n'arrête pas : c'est un fait, et les confondre bloquerait
   une campagne sur une exposition parfaitement connue.
8. **Mise à plat non établie** — BLOCK : une position qui pourrait survivre
   à un arrêt n'est pas une mesure, c'est une exposition.

## Interruption

Inchangée. `recovery.py` n'est pas touché : la mise à plat après rupture
reste **inconditionnelle**. Cette tranche ajoute des lectures espacées,
chacune écrite par l'enregistreur ; une interruption au milieu d'une
attente laisse une trace lisible comme n'importe quelle lecture.

## Reprise

`replay.py` (§6.5) est inchangé. Les `cloid` restent dérivés de
`client_id(étiquette, coin, frontière, intention)`. Les scénarios changent
de noms et de nombre : **le `plan_sha256` change**, et toute campagne
antérieure est donc invalidée — c'est voulu, et c'est ce que R7 acte.
L'inscription de cette révision est **celle de R7** ; elle interdit d'en
ouvrir une seconde pour la même décision, et cette livraison s'exécute sous
elle.

## Surfaces jumelles

- **La table des `tif`** : la garde du plan et le choix de facteur du port
  lisent la **même** `FACTOR_BY_TIF`. Une seconde liste divergerait.
- **La classe terminale attendue** : `EXPECTS` la porte comme donnée,
  `WHAT` n'en garde que la description. Le prédicat lit `EXPECTS`.
- **Les lectures** : une seule lecture de fills (`_fills_of`) et une seule
  de position (`_position_now`) ; les attentes les **réutilisent** au lieu
  d'en écrire une seconde copie.
- **Le chemin de repos** : une procédure pour ses deux variantes ; deux en
  feraient deux copies dont l'une dériverait.
- **L'emprunt d'identité** : `BORROWS` reste, vide. La latence est publiée
  par le chemin qui la produit, sur son propre `cloid`.

## Doubles nécessaires

`tests/exchange_double.py`, **strict par défaut**. Elle gagne une
**chronologie** (`calls`) : les compteurs par verbe disent *combien*, jamais
*dans quel ordre*, et « aucune observation entre l'envoi et son
annulation » ne se lit que sur une suite unique. Elle couvre les **deux
ordonnancements** que C4-concurrence peut rencontrer — ordre déjà exécuté
avant le `cancel`, ou `Ioc` non apparié avant lui — et dans les deux cas la
réponse du `cancel` ne décide rien. L'horloge et le sommeil sont injectés :
aucun test ne dort.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** les cinq scénarios ; `EXPECTS` en donnée ; la
garde sur `FACTOR_BY_TIF` ; l'attente bornée avec délai réel ; les trois
rejets d'entrée séparés ; le zéro-exécution des chemins de repos ; la
chronologie de la doublure ; les ancres de mutation réalignées et les deux
mutations neuves.

**Dette nommée, checkpoint de fermeture :**
- *Remplissage partiel provoqué* — hors de portée sans contrepartie ; R7 ne
  le conditionne plus. Fermeture : au premier partiel naturel publié.
- *`szDecimals` d'ETH et exemption du minimum en `reduce_only`* — non
  vérifiés. Fermeture : à la lecture publique qui précède tout financement.
- *Le facteur traversant `1,02` ne garantit pas l'appariement* — c'est un
  choix, pas un fait de marché. Fermeture : à la première campagne réelle.

## Tests d'effet attendus

1. **Aucun scénario n'attend un fill d'un ordre qui repose** — sur la
   DONNÉE : si `EXPECTS` vaut `executed`, l'intention porte un `tif` que
   `FACTOR_BY_TIF` associe au facteur traversant. Tombe si `C1a`/`C1c`
   reviennent sous n'importe quel libellé.
2. **La garde refuse un `tif` que le port ne sait pas prixer** — tombe si
   la table cesse d'être la source unique.
3. **L'attente attend, et de la bonne durée** — la temporisation injectée
   est appelée deux fois **avec la valeur 2,0 s**. Compter les appels sans
   lire la valeur laisserait passer un `sleep(0)`.
4. **L'attente est bornée et l'épuisement n'est jamais un PASS** —
   exactement six lectures, second membre `None`, puis BLOCK.
5. **Aucune observation entre le `place` et le `cancel`** — lu sur la
   **chronologie**, et le test porte sa propre contre-épreuve : une lecture
   délibérément insérée doit rendre la fenêtre non vide, sans quoi « rien
   entre les deux » pourrait être vrai par accident.
6. **La réponse du `cancel` ne décide rien, dans les deux ordonnancements**
   — erreur documentée ou acquittement : le scénario est ÉTABLI de la même
   façon. Tombe si la réponse remonte dans le prédicat.
7. **Une position qui survit à la clôture arrête la campagne** — lit le
   champ `net`, le seul que le lecteur gelé publie.
8. **Le plafond d'appels est tenu** — le chemin nominal compte au plus 120
   appels sur la doublure.
9. **Une position illisible arrête `concurrence`** — la position n'entre
   pas dans le booléen ; son garde est la LEVÉE de `_position_now`, et le
   test l'atteint **pendant** ce scénario, pas avant. Tombe si la levée
   disparaît.
10. **Des exécutions illisibles arrêtent aussi** — garde distinct : le
   transport gelé fond position et `userFills` en UNE lecture, donc seul
   `userFillsByTime` est cassé, sinon le test bloquerait sur l'autre garde
   en croyant tenir celui-ci.
11. **`executed` sans exécution retrouvée n'est jamais ÉTABLI** — après
   l'attente bornée, le scénario est FAUX et la campagne CONTINUE. Un
   terminal NON exécuté conclut avec zéro exécution, et rien ne lui impose
   un fill.
12. **Le plan est gelé sur ses empreintes** — `plan_sha256` épinglé pour les
   deux réseaux ; tombe à toute dérive, dans les deux sens.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- la transposition exige de toucher l'un des **quatre fichiers gelés**
  (`execution.py`, `hl_transport.py`, `safety.py`, `withdrawal_policy.py`)
  — le défaut remonte en adjudication ;
- elle exige de modifier un octet de R7 — texte, empreinte ou
  pré-enregistrement — auquel cas le conflit normatif se rapporte avant
  tout push ;
- le chemin de remplissage ne peut être rendu déterministe sans
  contrepartie externe — il devient une dette et la tranche se réduit aux
  chemins de repos ;
- les bornes de l'en-tête sont franchies — la tranche se découpe avant
  d'être écrite ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
