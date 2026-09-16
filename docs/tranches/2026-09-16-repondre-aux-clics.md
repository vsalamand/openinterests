---
resultat_executable: Chaque appui relit les registres, reçoit une réponse courte en anglais, et n'affiche un état final qu'après une publication durable concordante — sans jamais écrire hors des événements de décision ni suggérer qu'un ordre a bougé.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 357
branches_non_nominales: 7
budget_semantique: 5
---

# Tranche — Répondre aux clics et afficher la décision publiée

*Troisième et dernière livraison du récepteur Telegram (lot L4a-2) de
`MACHINE-V2.md` §2quater.6, sous la précision « le récepteur réutilise les
seules primitives d'écriture durable » (révision R8), après « Rendre
exactement une fiche scellée » (#492) et « Proposer le message dans un
ordre sûr » (#494). **Aucun jeton, aucun réseau, aucun bot réel : le
répondeur ne parle qu'à un transport fourni.** Base réelle : `84d603a`.*

## Incertitude décisionnelle réduite

**Un appui peut-il produire autre chose qu'une décision durable, ou un
affichage qui la devance ?** Tout existe séparément : le jugement des six
conditions (#488), l'écriture et la publication (#490), le texte (#492),
l'ordre d'envoi (#494). Rien ne les relie encore à un appui réel. Cette
unité ferme le parcours : de l'appui à la réponse, sans qu'un écran annonce
une décision que le disque n'a pas encore rendue durable.

## Métrique primaire

Métrique 7 de §2quinquies : un clic ne peut devenir qu'une décision
durable. Cette livraison en tient la dernière condition — **ce qui s'affiche
après un appui est ce que le registre établit, et rien de plus**.

## Chemin nominal

À **chaque** appui, les deux registres sont **relus** : aucune mémoire de
processus ne remplace une lecture. Puis le verdict de `juger_appui`
gouverne une seule branche :

1. **Premier appui « Approve »** → aucune ligne. Le couple
   `(nonce, identité)` est gardé **en mémoire seulement** ; le message est
   édité en **écran de confirmation, reconstruit depuis la proposition
   relue** — jamais depuis le message affiché —, avec `Confirm` et
   `Reject`. Perdu au redémarrage, il faut appuyer de nouveau : sens sûr.
2. **« Confirm » ou « Reject »** → `Decideur.enregistrer` écrit la décision
   **puis** la publie ; **seulement ensuite**, l'appui reçoit sa réponse
   et le message est édité en état final par `texte_etat`, sur la
   publication **concordante** rendue. À l'appui « Confirm », la réponse
   est une **alerte dont le texte vient du registre** (limite A6-1).
3. **Reprise après redémarrage** → `Decideur.reprendre` publie ce qui
   manque encore dans la fenêtre ; chaque décision publiée voit son
   message porté à l'état final ; chaque proposition encore vivante voit
   son clavier reposé par `Emetteur.armer`, idempotent.

**Tout ce qui peut refuser se compose AVANT la première écriture** : la
réponse, et l'alerte avec son texte borné. Une alerte trop longue
découverte après l'écriture laisserait une décision durable dont l'appui
n'a pas reçu de réponse — et on ne défait pas une décision. L'écran final,
lui, porte l'empreinte de la décision ÉCRITE : il ne peut se composer
qu'après, et il n'a ni champ facultatif ni longueur approchant la borne.
L'alerte réutilise le formatage exact du rendu, qui en porte la borne.

**Réponses courtes, en anglais, définies à la source.** Les réponses du
validateur passent de français en anglais **dans le validateur lui-même** :
une seule définition par réponse. `Intention expired.` n'écrit rien.

**Jamais un mot d'ordre envoyé, accepté ou exécuté** : le cycle de vie de
l'ordre n'existe pas encore, et l'afficher serait affirmer ce que personne
n'a lu.

## Chemin d'erreur

Sept branches, sept actions correctives distinctes (six au cadrage ; la
septième est née d'un constat du gate QA) :

1. **Appui refusé par l'une des six conditions** → réponse explicative,
   **aucune ligne**, aucune édition.
2. **Registre illisible à la relecture** → refus, aucune ligne : on ne
   décide pas sur une chaîne qu'on ne sait pas suivre.
3. **Texte d'alerte impossible à composer** (champ absent, borne de
   réponse dépassée) → refus **avant toute écriture**.
4. **La décision s'écrit mais sa publication échoue** → aucun état final
   n'est affiché ; l'écrivain se brise ; la reprise publiera si la
   fenêtre est encore ouverte, et **nommera** l'expiration sinon.
5. **Le service Telegram tombe APRÈS la publication** → la décision reste
   durable et publiée ; seul l'affichage est en retard, le répondeur le
   **nomme**, et la reprise le rattrape. Seule une panne du service —
   `TelegramError`, définition unique tenue par le module d'envoi — porte
   ce nom : **une erreur de programmation remonte**, car aucune reprise ne
   la corrigerait (constat du gate QA sur #495).
7. **La reprise ne peut pas rattraper un écran** → l'échec est **nommé**
   dans `échecs`, avec l'intention et la raison. Geste : rétablir le
   service, relancer la reprise. Sans ce compte, une reprise sans service
   rendait exactement ce que rend une reprise sans rien à faire — un
   agrégateur muet (constat du gate QA sur #495).
6. **Décision déjà enregistrée pour cette intention** → refus, aucune
   seconde ligne : une décision par intention, jamais réécrite.

## Interruption

Avant l'écriture, rien n'a eu lieu. Entre l'écriture et la publication,
la décision est lisible mais **pas durable** : aucun écran ne l'annonce, et
la reprise la publie ou nomme son expiration. Après la publication, seul
l'affichage peut manquer — et il se rattrape sans rien réécrire.

## Reprise

`reprendre` ne rejoue **aucun** appui. Il publie ce que le registre porte
déjà, porte à l'état final les messages des décisions publiées, et rend aux
propositions vivantes leur **écran initial et leur clavier** — sans quoi un
message resté sur la confirmation n'offrirait plus aucun bouton utilisable.
Chaque écran qu'il ne peut pas rattraper est **nommé**. Les premiers appuis gardés en
mémoire sont perdus : il faut réappuyer, ce qui ne peut rien décider seul.

## Surfaces jumelles

- **Fermée** : chaque réponse courte n'est définie qu'une fois, dans le
  validateur — la traduire ailleurs en ferait deux textes pour un même
  refus.
- **Fermée** : le résumé de confirmation vient de la proposition **relue**,
  jamais du message affiché (limite A6-1).
- **Fermée** : « quelle publication atteste cette décision » reste la
  définition unique de `publication_concordante`, appelée par l'écrivain ;
  le répondeur ne la rejuge pas.
- **Fermée** : la procédure de durabilité reste dans `Publisher`, appelée
  par `Decideur` ; le répondeur n'en tient aucune copie.

## Doubles nécessaires

La doublure Telegram **stricte à quatre verbes** livrée en #494, et de
vrais registres dans un répertoire temporaire. Aucune identité réelle : des
identités de doublure, comme les scènes du validateur.

## Bloqueur MVP contre dette

**Bloqueur** : un appui qui n'aboutit qu'à une décision durable ou à rien,
et un affichage qui ne devance jamais le disque.

**Dette nommée, hors de cette livraison** : le long polling, le service
systemd, le jeton et le transport réel, qui exigent un STOP explicite
avant tout contact Telegram ; le statut réel de l'ordre et la clôture avec
P&L net, qui n'ont pas de source durable aujourd'hui (§2quinquies.8
point 4) ; le port et le câblage (L4a-3).

## Justification de cohésion

**Un seul contrat, indivisible** : « ce qui s'affiche après un appui est ce
que le registre établit » ne se prouve qu'en traversant tout le parcours —
relecture, jugement, écriture, publication, réponse, édition. Livrer la
réponse sans l'état final, ou l'état final sans la reprise, laisserait
précisément la fenêtre où un écran devance le disque.

**Des preuves inséparables de leur code** : la scène « aucun état final
tant que la publication manque » exige l'écriture, la publication en panne
et l'édition dans le même attelage ; la scène « la reprise rattrape un
affichage en retard » exige la publication réussie, l'édition en panne et
la reprise. Couper sépare chaque garantie de la seule scène qui la fait
tomber.

**Ce qu'une coupe coûterait sans réduire le risque** : deux campagnes de
mutations d'environ cinquante minutes chacune, deux préflights, deux runs
de CI — pour un périmètre dont la première moitié n'aurait aucun effet
observable par un humain, et dont la seconde dépendrait d'une interface
non encore fusionnée.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| chaque appui relit les registres | scène : une décision écrite entre deux appuis est vue au second |
| le premier appui n'écrit rien | scène : registres identiques à l'octet après « Approve » |
| la confirmation vient de la proposition relue | scène : message altéré par un tiers, écran de confirmation inchangé |
| `Reject` reste sur l'écran de confirmation | scène sur les deux boutons |
| aucun état final avant publication concordante | scène : publication en panne → aucune édition finale |
| l'alerte de confirmation vient du registre | scène : texte de l'alerte dérivé de la proposition relue |
| tout ce qui peut refuser se compose avant l'écriture | scène : alerte impossible → aucune ligne |
| une décision par intention | scène : second « Confirm » → refus, aucune seconde ligne |
| réponses en anglais, définies une fois | scène sur les réponses du validateur |
| aucun mot d'ordre envoyé ou exécuté | scène sur le texte final et les réponses |
| la reprise rattrape l'affichage et repose les claviers | scènes : édition en panne puis reprise ; proposition vivante réarmée |
| un appui refusé n'écrit ni n'édite rien | scène par condition altérée |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un jeton, un réseau, un bot réel, un
service systemd, une écriture hors de `approuvée`, `refusée` et `publiée`,
un octet des couches d'exécution, du câblage ou de la sonde, une horloge
lue au lieu de fournie, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **357** (estimées 345, puis 321 avant le gate) | 93 sous le refus dur de 450 | **mesurées : 357** après la correction des constats du gate ; avant elle, 321 — 192 le répondeur, 26 le texte d'alerte borné du rendu, 17 la traduction des réponses à la source, 86 le catalogue et les fichiers portés. **Au-dessus de la cible de 300, d'où la justification de cohésion ci-dessus** |
| `branches_non_nominales` | **7** (6 au cadrage) | 1 sur 8 | la septième — une reprise qui ne rattrape rien doit se distinguer d'une reprise sans rien à faire — est un constat fondé du gate QA |
| `budget_semantique` | 5 | 1 sur 6 | le pilotage, le répondeur et ses scènes pèsent ; les deux livraisons précédentes ont consommé un morceau de moins que déclaré |
| fichiers | **11** (estimés 10) | 1 sur 12 | la **doublure** Telegram a rejoint la livraison pour déclarer ses pannes comme de vraies `TelegramError` ; brief, marqueur, répondeur, validateur, rendu (texte d'alerte borné), scènes du répondeur, **scènes du validateur** — une de leurs assertions portait sur une réponse française, ce que la première recherche n'avait pas vu —, catalogue, artefact, `docs/PILOTAGE.md`. Le manifeste historique n'a pas eu à bouger : ses empreintes restent vraies |

**Troisième livraison menée sous le régime recalibré** : relevé 3 sur 5 de
la clause de réévaluation des seuils. **`docs/PILOTAGE.md` est actualisé
ici**, sans livraison documentaire séparée.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
