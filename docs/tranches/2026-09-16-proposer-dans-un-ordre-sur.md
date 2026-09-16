---
resultat_executable: Un message est envoyé sans clavier, la proposition durable enregistre le message_id réellement rendu, puis le clavier est posé sur ce seul message — et tout échec ou refus postérieur à l'envoi laisse un message marqué void, jamais un message dont un clic pourrait devenir une décision.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 268
branches_non_nominales: 5
budget_semantique: 4
---

# Tranche — Proposer le message dans un ordre sûr

*Deuxième des trois livraisons du récepteur Telegram (lot L4a-2) de
`MACHINE-V2.md` §2quater.6, sous la précision « le récepteur réutilise les
seules primitives d'écriture durable » (révision R8), après « Rendre
exactement une fiche scellée » (#492). **Aucun jeton, aucun réseau, aucun
bot réel : l'émetteur ne parle qu'à une doublure stricte.** Base réelle :
`9322758`.*

## Incertitude décisionnelle réduite

**Un message affiché peut-il exister sans que le registre sache lequel
c'est ?** §2quinquies.8 point 3 *(iv)* exige que le `message_id` d'un clic
soit **celui enregistré à la proposition**. Si le message part après la
proposition, ou si la proposition échoue après l'envoi, il existe un
message que personne ne peut relier à une intention — et un clic dessus
n'a rien à quoi se comparer. Cette unité ferme cet écart : **l'ordre des
trois gestes**, et ce qu'on fait du message quand le troisième n'arrive
jamais.

## Métrique primaire

Métrique 7 de §2quinquies : un clic ne peut devenir qu'une décision
durable. Cette livraison en tient la deuxième condition — aucun message
orphelin ne peut porter un clic.

## Chemin nominal

Trois gestes, dans cet ordre, et jamais un autre :

1. **Envoi sans clavier.** Le texte est celui que le rendu produit
   (#492), déjà borné : rien n'est actionnable tant que le registre ne
   connaît pas le message.
2. **Proposition durable avec le `message_id` réellement rendu.**
   `Proposer.propose(fiche, boundary=…, message_id=…)` l'accepte déjà et
   l'écrit dans la ligne `proposée` : aucune surface existante n'est
   modifiée.
3. **Clavier posé sur ce seul message**, par son identifiant, jamais par
   un envoi supplémentaire.

**Un seul message par intention.** L'écrivain juge l'unicité SOUS SON
VERROU, donc après l'envoi : un identifiant déjà proposé ne produit pas un
second message durable, il produit un message `void`. Rejuger avant
l'envoi demanderait de dupliquer une décision d'autorité — c'est
précisément la classe de défaut que ce dépôt paie en boucle.

**L'émetteur n'ouvre aucune connexion.** Le transport lui est **fourni** ;
la doublure des scènes est stricte — jeton, chat et message déclarés, tout
appel non déclaré échoue. `notify/telegram.py` n'est pas réutilisé pour
l'envoi : son `send_message` **découpe** un texte trop long en plusieurs
messages, ce qui est exactement ce qu'une fiche d'approbation ne doit
jamais subir. Sa constante de borne, elle, reste lue là-bas par le rendu.

## Chemin d'erreur

Cinq branches, cinq actions correctives distinctes :

1. **Stratégie absente, ou fiche qu'on ne sait pas montrer entièrement
   ou qui dépasse la borne** → refus **avant tout envoi** ; rien n'est
   affiché, rien n'est écrit.
2. **L'envoi échoue** → aucune proposition : il n'y a pas de message,
   donc rien à relier ni à annuler.
3. **Le service rend un `message_id` inutilisable** (absent, non entier,
   nul ou négatif) → la proposition n'est pas tentée, et le message part
   en `void` : on ne sait pas désigner ce qui a été affiché.
4. **La proposition refuse ou échoue après l'envoi** — identifiant déjà
   utilisé, registre illisible, intention en vol, stratégie discordante
   avec la ligne écrite → le message est marqué **`void`** au mieux, et
   l'échec remonte inchangé. C'est le seul cas où un message existe sans
   ligne durable, et il est **attendu** : l'autorité est l'écrivain.
5. **La pose du clavier échoue** → le message reste **sans clavier** et
   la proposition reste valide : aucun bouton n'existe, donc aucun clic
   ne peut naître ; la reprise pourra reposer le clavier sur ce même
   `message_id`.

**`void` est un état du MESSAGE, jamais un événement du registre.** Les
huit événements de `intentions.jsonl` et `decisions.jsonl` forment un
ensemble clos — `proposée`, `invalidée`, `expirée`, `consommée`, `issue`,
`approuvée`, `refusée`, `publiée` — et la règle d'arrêt du lot interdit
toute écriture hors des trois événements de décision. Marquer `void`
n'écrit donc rien : c'est une **édition de texte, au mieux**, dont l'échec
ne change rien à ce que le registre établit.

## Interruption

Entre l'envoi et la proposition, une interruption laisse un message sans
ligne durable : il n'est relié à rien, aucun clic ne peut le désigner
comme celui d'une intention, et la livraison suivante le refusera par la
condition *(iv)*. Entre la proposition et le clavier, elle laisse une
intention proposée dont le message ne porte aucun bouton : sûr par
construction.

## Reprise

Une proposition durable porte son `message_id` : reposer le clavier sur ce
message est **idempotent** — même message, même clavier, aucun envoi
nouveau. Rien ne se rejoue à l'aveugle : ce qui n'a pas de ligne durable
n'est jamais rattrapé, il est `void`.

## Surfaces jumelles

- **Fermée** : le `message_id` n'est tenu qu'à un endroit — la ligne
  `proposée` — et le clavier s'y réfère au lieu de le recopier.
- **Fermée** : l'écrivain des propositions n'est pas dupliqué ; l'émetteur
  l'utilise tel quel, avec son argument `message_id` déjà prévu.
- **Nommée, non fermée** : la doublure stricte porte quatre verbes ; le
  vrai transport n'existe pas encore et ne sera câblé qu'au moment d'un
  contact réel, sous STOP explicite.

## Doubles nécessaires

**Une doublure Telegram STRICTE, à quatre verbes déclarés** : envoyer un
message, éditer son clavier, éditer son texte, répondre à un appui.
Chaque appel vérifie jeton, chat et — pour une édition — que le message a
bien été envoyé par elle. Tout le reste échoue au lieu de rendre un succès
plausible : une doublure permissive a déjà coûté deux campagnes à ce
dépôt.

## Bloqueur MVP contre dette

**Bloqueur** : l'ordre des trois gestes, et l'absence de message orphelin
actionnable.

**Dette nommée, hors de cette livraison** : la réponse aux clics, la
reconstruction du résumé, la reprise après redémarrage et l'affichage de
la décision publiée (livraison 3) ; le transport réel, le jeton, le
service systemd et le long polling, qui exigent un STOP explicite ; la
mise à jour de `docs/PILOTAGE.md`, comptée au cadrage de la livraison 3.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| le premier envoi ne porte aucun clavier | scène : le message envoyé a un clavier nul |
| la proposition enregistre le `message_id` rendu | scène : la ligne `proposée` porte l'identifiant que la doublure a rendu |
| le clavier est posé sur ce message-là, sans nouvel envoi | scène : un seul envoi, une édition de clavier sur le même identifiant |
| jamais deux messages durables pour une même intention | scène : un identifiant déjà proposé laisse un message `void` et aucune seconde ligne |
| l'écran ne montre pas une autre stratégie que la ligne durable | scène : stratégie discordante → `void` |
| un refus postérieur à l'envoi laisse un message `void` | scène : la proposition refuse, le texte final porte `void` |
| l'échec du marquage `void` n'invente aucune ligne | scène : la doublure refuse l'édition, aucune ligne n'apparaît |
| un `message_id` inutilisable n'est jamais proposé | scènes : absent, non entier, nul, négatif |
| l'échec de la pose du clavier laisse une proposition sans bouton | scène : aucun clavier, la ligne durable reste |
| reposer le clavier est idempotent | scène : deux poses, un seul message, aucun envoi neuf |
| aucune connexion n'est ouverte | scène : le transport est fourni, la doublure refuse tout appel non déclaré |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un jeton, un réseau, un bot réel, un
service systemd, un octet des couches d'exécution ou du câblage, une
écriture hors des événements clos du registre, une modification de
l'écrivain des propositions, ou plus de 12 fichiers.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **268** (estimée 290) | 32 sous la cible de 300, 182 sous le refus dur de 450 | **mesurées : 268** — 187 le module d'émission, 80 le catalogue et les fichiers portés. Sous la cible de 300 : aucune justification de cohésion n'est requise. L'estimation initiale de 290 prévoyait un appel de borne séparé, retiré depuis : une campagne a montré qu'il ne refusait rien que le rendu ne refuse déjà |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 4 | 2 sur 6 | mesuré par le découpeur du gate sur ce diff exact |
| fichiers | **7** (estimés 8) | 5 sur 12 | brief, marqueur, module d'émission, scènes, doublure, catalogue de mutations, artefact — le manifeste historique n'a pas eu à bouger, ses empreintes restant vraies |

**Deuxième livraison menée sous le régime recalibré** : elle comptera pour
le relevé 2 sur 5 de la clause de réévaluation des seuils.

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**.
