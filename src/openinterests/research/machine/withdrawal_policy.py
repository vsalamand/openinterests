"""LA POLITIQUE DE RETRAIT — une seule constante, gelée, et vide.

Contrat de preuve L3 v1.2, §7.1. Ce module ne contient QUE la constante :
pas de fonction, pas d'import, rien qui puisse bouger sans que son empreinte
bouge avec. Cette empreinte est épinglée dans `prelive.py` et dans la table
de gel du test L3, à côté des trois fichiers de L1 et L2.

POURQUOI ELLE EST VIDE, ET POURQUOI C'EST LE SEUL ÉTAT HONNÊTE
----------------------------------------------------------------
Aucun code officiel n'établit qu'un retrait par la clé d'agent est refusé
PARCE QUE c'est une clé d'agent. La documentation dit seulement que les API
wallets « servent uniquement à signer » (§2bis.3). Une chaîne de refus
observée une fois est une corrélation : elle élimine des causes, elle n'en
désigne aucune.

Tant qu'aucune entrée ne porte l'une des deux bases admises (§7.5), tout
refus — exact ou non — vaut `TO_QUALIFY`, et la porte pré-live ne passe pas.

CE QU'IL FAUT POUR AJOUTER UNE ENTRÉE
--------------------------------------
Un commit qui CASSE l'empreinte gelée, donc une révision relue et
autorisée. Chaque entrée porte :

  - `status`   : le statut exact de l'enveloppe ;
  - `response` : la raison exacte, comparée après normalisation des espaces
                 et de la casse — jamais par sous-chaîne ;
  - `basis`    : `documented` (référence, citation et empreinte de la page
                 officielle telle que lue) ou `differential` (protocole
                 différentiel préautorisé par Vincent, et le run publié qui
                 l'a exécuté).

Une entrée sans base admise n'établit rien, et le test de gel la refuse.
"""

POLICY = {"version": 1, "entries": ()}
