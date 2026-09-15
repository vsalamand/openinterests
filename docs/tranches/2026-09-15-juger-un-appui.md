---
resultat_executable: Un appui Telegram n'est accepté que si les six conditions de la frontière de confiance tiennent dans l'ordre, sinon il rend la première condition fautive et une réponse explicative, sans jamais écrire une ligne.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 200
branches_non_nominales: 5
budget_semantique: 3
---

# Tranche — Juger un appui Telegram selon les six conditions, sans rien écrire

*Première livraison de l'étape « Recevoir l'approbation authentifiée de Vincent
dans Telegram, sans envoyer d'ordre » — lot « récepteur Telegram » (L4a-2) de
`MACHINE-V2.md` §2quater.6, sous la précision « le récepteur Telegram réutilise
les seules primitives d'écriture durable » (révision R8). Cadrée après la fusion
des quatre livraisons des fins locales (#483, #484, #486, #487). Aucun contact
Telegram, aucun jeton, aucun appel exchange, aucun ordre.*

## Incertitude décisionnelle réduite

**Un appui reçu de Telegram peut-il devenir une décision sans que les six
conditions de §2quinquies.8 point 3 aient été vérifiées, dans l'ordre ?**
Aujourd'hui aucun code ne reçoit. Le jugement est la partie pure du récepteur :
le séparer de l'écriture et du transport permet d'altérer chaque condition une
à une et de prouver « zéro ligne » sans doublure réseau.

## Métrique primaire

Métrique 7 de §2quinquies — aucune approbation sans identité, chat, intention
vivante, message, fenêtre et confirmation établis.

## Chemin nominal

`juger_appui(appui, *, admis, intentions, decisions, maintenant, premiers_appuis)`
— valeurs déjà lues, instant FOURNI, aucune écriture :

1. *(i)* `from.id` = `admis["from_id"]` (entier, jamais booléen) ;
2. *(ii)* `message.chat.id` = `admis["chat_id"]` ;
3. *(iii)* `callback_data` = `a:`, `c:` ou `r:` suivi d'un nonce ; une ligne
   `proposée` porte ce nonce ; `lifecycle.fin_locale` la dit `vivante` ; aucune
   décision `approuvée` ni `refusée` n'existe pour elle ;
4. *(iv)* `message.message_id` = le `message_id` enregistré à la proposition ;
5. *(v)* `decision.dans_la_fenetre(proposée, maintenant)` ;
6. *(vi)* `a:` → verdict « confirmation demandée » : aucune décision, le premier
   appui est gardé EN MÉMOIRE par l'appelant ; `c:` → accepté seulement si
   `(nonce, from.id)` est dans `premiers_appuis` ; `r:` → refus accepté sans
   confirmation.

Accepté : le verdict porte l'action (`approuver`, `refuser`), l'intention, le
nonce, la fenêtre relue sur la proposition, et le texte d'alerte tiré du
REGISTRE (limite de confiance A6-1).

## Chemin d'erreur

Cinq branches, cinq réponses distinctes à l'utilisateur ; aucune n'écrit :

1. **Identité ou chat non admis** → réponse « non autorisé » ;
2. **Registre illisible** (intentions ou décisions non intacts) → « rien n'est
   décidé, registre illisible » ;
3. **Intention inconnue, terminée, déjà décidée, ou message ancien** → « cette
   intention n'est plus à décider » ;
4. **Hors fenêtre** → « expirée » ;
5. **Confirmation sans premier appui** → « appuyez d'abord Approuver ».

## Interruption

Rien n'est écrit : un arrêt pendant le jugement ne laisse aucune trace. Le
premier appui en mémoire est perdu — sens sûr : il faudra appuyer à nouveau.

## Reprise

Le jugement se refait sur les fichiers relus ; la reprise des décisions non
publiées est l'objet de la livraison suivante.

## Surfaces jumelles

- **Fermée** : la fin d'une intention est `lifecycle.fin_locale`, importée.
- **Fermée** : la fenêtre est `decision.dans_la_fenetre`, importée.
- **Nommée** : le format de `callback_data` est défini ici une fois ; le rendu
  du clavier (livraison ultérieure) l'importe. `nonce` =
  `secrets.token_urlsafe(16)` (22 caractères) : `a:` + nonce = 24 octets, sous
  la borne Telegram de 64.
- **Nommée, pour la livraison du rendu et de l'envoi** : le `nonce` naît à la
  proposition, qui enregistre le `message_id` du message — lequel doit porter
  le bouton, donc le nonce. Ordre attendu : envoyer la fiche SANS clavier,
  proposer avec le `message_id` rendu, puis poser le clavier par
  `editMessageReplyMarkup`. Une proposition sans `message_id` ne peut jamais
  être approuvée (condition *(iv)*) : sens sûr.

## Doubles nécessaires

Aucun : des appuis sont des dictionnaires ; les registres sont de vrais
fichiers lus par `registry.read`.

## Bloqueur MVP contre dette

**Bloqueur** : les six conditions, dans l'ordre, sans écriture.

**Dette nommée** : l'écriture de la décision et sa publication, la réponse
Telegram, la boucle d'écoute, le rendu, le test de clôture d'import, l'unité
systemd — livraisons suivantes du récepteur.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| chaque condition altérée seule → refus nommé | six scènes paramétrées, une par condition |
| l'ordre des conditions | scènes à deux conditions fausses : la première nommée |
| double appui, appui tardif, message ancien, identité inconnue | quatre scènes |
| premier appui sans confirmation → aucune décision | scène |
| aucune écriture | octets des deux registres identiques après chaque scène |

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 200 | 100 sur 300 | brouillon mesuré : ~115 `approval_click.py`, ~50 mutations et lettre de fichier dans `mutate_execution.py` ; remesurées sur le contenu scellé |
| `branches_non_nominales` | 5 | 3 sur 8 | — |
| `budget_semantique` | 3 | 3 sur 6 | ~20 000 caractères hors artefact |
| fichiers | 6 | 6 sur 12 | brief, marqueur, `approval_click.py`, `test_l4_approval_click.py`, `mutate_execution.py`, artefact |

**Brouillon prouvé hors dépôt** (arbre neuf sur `b9dc101`) : 19 scènes vertes ;
14 mutations, 0 survivante — dont la garde « un identifiant booléen ne passe
jamais pour l'identité admise 1 » (`True == 1` en Python), qu'une première
scène ne tuait pas.

## Règle d'arrêt

L'unité s'abandonne si elle exige une écriture, un import hors des primitives
durables et des registres L4, une horloge lue, ou plus de 12 fichiers.
