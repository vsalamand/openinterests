---
resultat_executable: Un run ouvert propose au plus trois fiches datées, attend la décision à la cadence sous une borne, envoie l'ouverture consommée, n'en tente une seconde qu'après un rejet positif sans oid ou un non-envoi prouvé, et pose le stop au prix exécuté moins 2 %, reposé une fois sur rejet — par un seul écrivain d'intentions.
source_autoritative: docs/MACHINE-V2.md
lignes_production_estimees: 420
branches_non_nominales: 8
budget_semantique: 5
---

# Tranche — Proposer et protéger l'entrée du canary

*Livraison 3b du lot « Runner canary » (L4b), après « Préparer et ouvrir un
run ». Hors ligne : la doublure d'exchange à carnet et un approbateur de
test qui écrit par le vrai publieur. Base réelle : `main` après la 3a.*

## Incertitude décisionnelle réduite

**Entre l'ouverture et la protection, le runner peut-il envoyer plus que
ce qui a été approuvé, relancer après un inconnu, attendre sans fin, ou
poser un stop ailleurs qu'au prix exécuté moins 2 % ?** §2quater.2.2 et
§2quinquies.4 fixent les budgets et les conditions d'une seconde ouverture.

## Métrique primaire

Métrique 6 : le premier fill de la machine n'arrive que par une fiche
approuvée, publiée, consommée. Métrique 7 protégée : la fenêtre non
protégée est bornée par le stop posé à l'accusé.

## Chemin nominal

Un module neuf, `l4/canary_entry.py` :

1. **Un seul écrivain** : `EcrivainCanary` hérite des écrivains livrés —
   proposer, consommer et envoyer, constater, expirer — sous un seul
   verrou ; il reçoit l'instant en texte UTC, comme les registres jugent
   leurs fenêtres.
2. **La fiche** : dérivée du plan et d'une marque lue par
   `metaAndAssetCtxs` (prix de marque, pas, funding) ; prix limite par
   l'arrondi unique de la couche ; fenêtre de dix minutes ; `cloid` de la
   séquence ; estimations nommées comme telles.
3. **L'attente** : relecture des registres à la cadence, **bornée** à une
   fenêtre plus deux cadences ; consommable → envoi ; refusée → fiche
   suivante ; fenêtre dépassée → expiration constatée, fiche suivante.
4. **L'issue** : accusée → protection ; rejet positif sans `oid` ou
   non-envoi prouvé → fiche suivante si le budget le permet ; tout autre
   → arrêt, jamais de seconde ouverture.
5. **La protection** : prix moyen pondéré des fills bruts de l'`oid`
   accusé ; stop au prix de vente représentable à 2 % sous ce prix ;
   `Executor.protect` dimensionne sur la position journalisée ; un rejet se
   repose une fois.

**Un seul arrondi de prix dans la couche.** `representable_price` reçoit
un écart (0,5 % par défaut, inchangé) ; le stop l'appelle côté vente avec
2 %. Aucune seconde règle de précision n'existe.

## Chemin d'erreur

1. **Approbateur humain sans annonce** → refus avant toute fiche.
2. **Marque illisible ou sans l'instrument** → arrêt, aucune fiche.
3. **Aucun prix représentable** → refus.
4. **Fiche refusée, ou fenêtre dépassée** → fiche suivante.
5. **Horloge immobile** → arrêt nommé après la borne d'attente.
6. **Issue inconnue ou indéterminée** → arrêt, jamais de seconde ouverture.
7. **Budget épuisé** (trois fiches, deux ouvertures) → arrêt sans exécution.
8. **Prix exécuté illisible, ou stop rejeté deux fois** → entrée exécutée
   mais non protégée, nommée ; la mise à plat est la livraison suivante.

## Interruption

Chaque transition est une ligne durable des registres ou du journal.
Arrêté pendant l'attente, le run laisse une fiche vivante que la reprise
expire ; arrêté après l'envoi, l'intention reste en vol et se reprend par
`reprendre`.

## Reprise

Aucune reprise n'est ajoutée ici : les fins locales et la reprise de
l'écrivain sont celles des livraisons L4a.

## Surfaces jumelles

- **Fermée** : l'arrondi du prix est `representable_price`, pour la fiche
  et pour le stop.
- **Fermée** : les méthodes d'écriture sont celles des écrivains livrés,
  héritées, jamais recopiées.
- **Fermée** : le lecteur de marque est `probe_port._read_mark`, réutilisé.
- **Tenue deux fois, déclarée** : la lecture brute des fills (`px`, `sz`
  par `oid`) — le transport gelé ne remonte que les tailles.

## Doubles nécessaires

La doublure d'exchange du dépôt, étendue dans le test : `accountValue`,
expiration du signataire, stop rejeté sur demande, fills illisibles sur
demande. Un approbateur de test qui décide par le vrai publieur.

## Bloqueur MVP contre dette

**Bloqueur** : aucun envoi sans accord ; aucune seconde ouverture après un
inconnu ; attente bornée ; stop au prix exécuté moins 2 %.

**Dette nommée** : sortie, mise à plat terminale, lectures finales,
comptabilité, kills, rapport — livraison 4 ; répétition complète —
livraison 5.

## Justification de cohésion

Proposer sans attendre, attendre sans envoyer, envoyer sans protéger
laisseraient chacun une fenêtre que la spec interdit ; les budgets se
comptent sur les trois étapes à la fois. Mesure : environ 245 lignes de
module, 5 de l'arrondi partagé, 170 de catalogue (37 mutations).

## Tests d'effet attendus

Envoi et protection nominaux, ordres réellement passés à la doublure ;
fiche et ses estimations ; prix non représentable ; refus puis accord ;
silence et trois expirations ; IOC non apparié puis seconde ouverture ;
deux ouvertures consommées ; issue inconnue ; horloge immobile ; marque
absente ou illisible ; approbateur humain sans annonce ; écrivain unique ;
stop reposé une fois, rejeté deux fois ; prix exécuté illisible et pondéré.

## Règle d'arrêt

Une mutation survivante, ou une boucle qu'une mutation rend infinie → pas
de merge.

## Clôture

Voir le commentaire de clôture de la PR.
