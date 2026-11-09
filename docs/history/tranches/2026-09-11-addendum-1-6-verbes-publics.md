---
resultat_executable: Le contrat de preuve L3 admet exactement deux verbes publics de plus — `userAbstraction` et `userRole` — et fixe leur traitement ; le plan externe porte la précondition de mode qui en découle.
source_autoritative: docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 1
---

# Tranche — Addendum 1.6 : deux verbes publics, et rien de plus

> **Documentaire, comme l'addendum 1.5 avant elle.** Zéro ligne de
> production, zéro branche : cette tranche **écrit la norme**, elle ne
> l'implémente pas. Le code qui la consomme vient dans la tranche suivante,
> et il ne se construirait pas sans elle.

## Incertitude décisionnelle réduite

**Le contrat admet-il de LIRE le mode d'un compte ?** Jusqu'ici, non : la
table des verbes de §3.2 est fermée à neuf par l'addendum 1.4, et le mot
« unified » n'apparaît dans aucun texte gelé. Le mode était une
**hypothèse tacite**.

Elle a un coût mesuré. Sur un compte unifié, `clearinghouseState` rend
`accountValue = 0` et `withdrawable = 0` alors que le collatéral existe en
spot. La porte de retrait de §6.2 continue de tourner et ne rend pas de
faux vert — mais son détecteur de solde diminué, seule façon de distinguer
un retrait PARTI d'un doute, ne peut plus se déclencher, et la condition
nécessaire de §7.4 devient insatisfiable. La campagne irait jusqu'au bout
sans pouvoir rien retenir.

Cet addendum ferme la question : le mode devient un **fait lu**, avec le
seul statut qui vaille dans ce contrat — une lecture, et son couple
durable.

## Métrique primaire

Aucune métrique économique. Elle **protège** l'OPÉRABILITÉ de classe C
(`ROADMAP-V5.2` §1.0bis), en rendant possible une précondition sans
laquelle la mesure de retrait ne peut rien établir.

## Chemin nominal

L'addendum fixe six choses, et rien d'autre :

1. **la table exacte de onze verbes** — les neuf de l'addendum 1.4, plus
   `userAbstraction` et `userRole`. Onze, et pas douze : la table reste
   fermée ;
2. **leur classement, identique aux autres lectures publiques** — aucun
   risque ajouté, donc elles passent malgré la rupture du témoin comme les
   huit autres lectures ; mais **aucune valeur probante sans couple durable
   `call`/`answer`** ;
3. **la prélecture avant `genesis` comme CONTRÔLE non publié** — elle n'est
   pas témoignée par construction, n'apparaît dans aucun rapport, n'est
   citée par aucun `seq`, et son seul effet admis est un refus. Un contrôle
   qui passe n'établit **rien** ;
4. **la relecture témoignée post-genesis comme PREMIÈRE preuve** — c'est
   elle, et elle seule, qui vaut ;
5. **`disabled` comme seule valeur standard admise**, avec son basis : une
   observation datée du 2026-09-11T07:36:24Z sur le compte d'essai, après
   sa bascule manuelle ; le même appel rendait `unifiedAccount` la veille ;
6. **toute divergence après `genesis` vaut BLOCK**, et le comparateur relit
   `call` et `answer` **par `call_seq` et par incarnation**, sans jamais
   employer `transcript.conclusive`.

Le plan externe reçoit **§3.6** et **§3.7** — la précondition de mode, et
la séparation des deux seuils. **La §3.5 existante est intacte ; son numéro
n'est pas recyclé.**

## Chemin d'erreur

Aucun chemin d'exécution : cette tranche n'ajoute aucune ligne exécutable.
Les chemins d'erreur qu'elle **prescrit** — `NOT_RUN` avant l'ouverture,
`BLOCK` après, jamais `PASS` — sont implémentés et testés dans la tranche
suivante, qui répond d'eux.

## Interruption

Sans objet : aucun code, aucun état, aucune écriture à l'exécution. Une
interruption pendant la revue de ce texte ne laisse rien derrière elle.

## Reprise

Sans objet pour cette tranche. Elle ne touche ni `recovery.py`, ni
`replay.py`, ni aucune identité : **le `plan_sha256` ne change pas** et
aucune campagne antérieure n'est invalidée.

## Surfaces jumelles

- **La table des verbes** vit dans le contrat ; son implémentation la
  recopiera dans `transcript.VERBS`. C'est la jumelle inévitable d'une
  norme et de son code — elle est tenue par un test d'égalité exacte dans
  la tranche suivante, jamais par la vigilance d'un relecteur.
- **La valeur `disabled`** est écrite ici une fois, avec son basis. Le code
  la portera dans une constante unique ; deux littéraux diraient deux
  vérités le jour où l'un bouge.
- **La chaîne des addenda** : 1.2 + 1.3 + 1.4 + 1.5 sont cités par leur
  sha256, leur nombre de lignes et leur taille. Le présent addendum ne les
  réécrit pas — il s'ajoute.

## Doubles nécessaires

Aucun. Il n'y a rien à exécuter, donc rien à doubler. La tranche suivante
en aura besoin, et son brief les déclarera.

## Bloqueur MVP contre dette

**Bloqueur, maintenant :** l'addendum lui-même, la chaîne de ses
prédécesseurs par empreinte, et les deux sections du plan externe.

**Ce qui ne bouge pas, et doit être vérifié à la revue** : aucun octet de
`docs/MACHINE-V2.md` ni de R7 ; ce n'est pas une révision R8 ; aucune
stratégie, aucun seuil, aucun budget ; **la définition de `withdrawable`
est inchangée** ; le mode unifié n'est pas **supporté**, il est **refusé**,
ce qui est un autre fait ; `identity_check.py` et son
`TESTNET_AUTHORIZATION_NOT_RUN` restent exacts — `userRole` établit un
rattachement, jamais les permissions effectives de retrait.

**Dette nommée, checkpoint de fermeture :**
- *Le texte n'est pas encore exécuté.* Une norme sans code est une
  intention. Fermeture : au merge de la tranche suivante, qui porte les
  deux verbes au témoin, la précondition et leurs tests d'effet.

## Tests d'effet attendus

Cette tranche ne porte aucun test automatique, et le dire est plus honnête
que d'en inventer un : **zéro ligne de production, zéro comportement**. Ce
que l'addendum affirme sera vérifié par des tests d'effet dans la tranche
suivante, nommément :

1. `transcript.VERBS` égale **exactement** la table de onze de §2 — tombe
   si un verbe est ajouté, retiré ou renommé sans que la norme bouge ;
2. les deux verbes appartiennent à l'ensemble qui passe malgré la rupture
   du témoin, et **pas** à `SIGNED` ;
3. une lecture sans couple `call`/`answer` écrit n'établit rien ;
4. le comparateur apparie par `call_seq` et incarnation, et
   `transcript.conclusive` n'apparaît sur aucun de ces chemins.

## Règle d'arrêt

L'unité s'abandonne plutôt que de se sauver si :
- l'alignement exigeait de toucher `docs/MACHINE-V2.md`, R7, ou d'ouvrir
  une révision R8 — ce sont des décisions de Vincent ;
- il exigeait de redéfinir `withdrawable`, ou d'ajouter un douzième verbe ;
- il exigeait de réécrire un octet des addenda 1.2 à 1.5, qui sont
  versionnés tels quels ;
- il exigeait d'écraser la §3.5 du plan externe ou de recycler son numéro ;
- **second BLOCK de la même famille** en CI : arrêt et rapport.
