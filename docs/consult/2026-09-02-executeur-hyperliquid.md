# Décision d'architecture — l'exécuteur Hyperliquid

**2026-09-02. F7.3.** La règle du dépôt (Vincent, 2026-08-13) : *« toute
décision d'architecture doit dorénavant être validée par le CTO
systématiquement »*, et le siège regarde **ce qui casse EN SILENCE**.

Quatre décisions de cette PR entrent dans le périmètre nommé par la règle —
persistance, transport, dépendance de production, sémantique de reprise.
Elles sont écrites ici **avant** usage de la porte, sans élargir
l'architecture au-delà de cette PR.

---

## 1 · Persistance — le journal d'ordres

**Décision.** Fichier JSONL append-only, hors de l'arbre git
(`~/oi-executor/`), `fsync` après chaque ligne, état reconstruit par relecture
complète à chaque démarrage. Aucun état en mémoire entre deux exécutions.

**Ce qui casserait en silence sans ça.** Un `flush()` sans `fsync` laisse
l'intention dans le tampon du noyau : l'ordre part, la machine tombe, la
ligne n'a jamais existé. Toute la garantie « l'intention précède le réseau »
repose sur cette syscall — et son absence ne se voit jamais en test, seulement
le jour d'une coupure.

**Limite déclarée.** Le VPS fait `git reset --hard` à chaque run : le journal
doit donc vivre hors de l'arbre, et sa durabilité dépend d'une sauvegarde qui
n'existe pas encore. **Dette nommée, non résolue dans cette PR.**

## 2 · Transport — une interface étroite, injectée

**Décision.** `executor.py` ne connaît aucun réseau ; `hl_transport.py`
implémente `place`, `cancel`, `open_orders`, `positions` et rien d'autre.
`fills()` a été **retiré** : personne ne l'appelait, et une méthode
d'interface que rien n'exerce promet une capacité jamais testée.

**Ce qui casserait en silence sans ça.** Une machine à états soudée à un vrai
exchange n'est testée que le jour où c'est trop tard. Les onze pannes
provoquées de l'artefact de mutation ne seraient pas exécutables.

**Ce que le cycle a montré.** `reduce_only` n'était pas transmis au SDK : une
fermeture partait comme une ouverture inverse. Le test qui aurait dû l'attraper
espionnait la mauvaise frontière — il vérifiait ce que l'exécuteur passe au
transport, pas ce que le transport passe au SDK. **L'oracle doit être posé à
la frontière où l'argent part.**

## 3 · Dépendance de production

**Décision.** `hyperliquid-python-sdk==0.19.0` et `eth-account==0.13.7`,
**épinglés** dans `deploy/requirements.txt`.

**Ce qui casserait en silence sans ça.** Le workflow les installait au vol,
sans version : les signatures que le contrat exerce — `market_open`, `order`,
`cancel_by_cloid`, `withdraw_from_bridge` — auraient pu changer sans qu'aucun
diff ne le montre.

## 4 · Sémantique de reprise

**Décision.** `UNKNOWN` ne se quitte que par réconciliation ou annulation.
Aucun renvoi d'un ordre existant, quel que soit son état.

**Ce qui casserait en silence sans ça.** Le renvoi reposait sur une propriété
**non démontrée** : que l'exchange déduplique deux ordres au même identifiant
client. Si c'est faux, un ordre déjà accepté part une seconde fois. Le contrat
`openOrders`/`cloid` reste **non prouvé** ; tant que la fixture testnet
n'existe pas, la porte pré-live **refuse** de démarrer les sept jours.

**Coût assumé.** Pas de reprise à la même barre après une réconciliation qui
établit qu'un ordre n'a jamais abouti. Une entrée manquée contre un double
ordre : le choix ne se discute pas.

---

## Ce que ce dossier ne demande pas

Aucun élargissement d'architecture. Pas de service, pas de base, pas de
transport supplémentaire. Les quatre décisions ci-dessus étaient déjà prises
implicitement dans le code ; elles sont ici **écrites et bornées**.
