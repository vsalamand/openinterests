# Contrat de preuve L3 — ADDENDUM 1.8

**Statut : normatif.** Il ne remplace ni le 1.2 consolidé, ni les addenda
1.3 à 1.7 : il **corrige trois points nommés** que la revue indépendante du
commit `a981e70b21c5a9ba5279003b385b26b92f8e4d4c` (2026-09-19, verdict
BLOCK avant appel signé) a établis contre la spécification gelée ou contre
le code que le contrat décrit — l'**origine de la latence C3** (addendum
1.7 §4.3), la **sortie reduce-only que L2 minte** devant le lecteur de
§6.4 (addendum 1.5 §2), et le **sous-cas « redémarrage avec position
ouverte »** de la sonde de mise à plat (addendum 1.7 §4.9). Les documents
antérieurs restent versionnés tels quels, octet pour octet.

```
contrat 1.2 consolidé
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.2-CONSOLIDATED.md
  sha256  56615c4feabf2850b0944e88e343372de5d61edf4cec8c6604f9df8bbca61cef
  853 lignes, 47 231 octets — inchangé

addendum 1.5
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.5-ADDENDUM.md
  sha256  a7849983e4eeae658e2ff4cdab3f92d6eec748733cc4886d12723b5e067f60d0
  153 lignes, 6 874 octets — inchangé

addendum 1.7
  docs/v5/review-loop/DOSSIER-003/L3-PROOF-CONTRACT-1.7-ADDENDUM.md
  sha256  e8fdaa21c53077f6de93bbc4084d0c182b80fd665c75f453dc0127f55c438544
  426 lignes, 22 945 octets — inchangé
```

**Autorité applicable = 1.2 + 1.3 + 1.4 + 1.5 + 1.6 + 1.7 + le présent
addendum.** Là où ils se contredisent, le plus récent fait foi, et
seulement sur les points qu'il nomme. **Au-dessus de tous, la
spécification gelée** : `docs/MACHINE-V2.md` (révision R8, sha256
`306d1990…5f00`), dont §2ter.5 définit C3 et §2quater.2.3 *(b)* exige la
sonde de mise à plat « après un redémarrage du processus avec position
ouverte ». Cet addendum transpose ; il ne redéfinit pas.

**Ce que cet addendum n'est pas.** Il ne touche aucun octet de
`docs/MACHINE-V2.md`, ne constitue pas une révision R9, n'ouvre aucune
inscription au registre des pré-enregistrements. Il ne modifie ni la
politique de retrait (§7), ni la table des verbes (onze, addendum 1.6), ni
le schéma du transcript (§3), ni les quatre fichiers gelés. **Aucune
mesure n'existe** : rien n'est invalidé (invariant 10/19).

---

## 0 · Les trois constats, adjugés

| constat | adjudication | source | conséquence |
|---|---|---|---|
| 1 · redémarrage avec position ouverte laissé hors campagne | **VALID**, bloquant | §2quater.2.3 *(b)* et *(c)*, §2quater.6 ligne L3 et point 4 : la sonde de mise à plat « après un redémarrage du processus avec position ouverte » est une mesure de classe C publiée sur testnet, précondition du canary ; la colonne « ce qui bloque » de L3 dit « toute propriété de classe C non mesurée ». L'addendum 1.7 §4.9 la laissait « non mesurée » par construction : la porte ne pouvait jamais verdir | §3 ci-dessous : le sous-cas se **provoque**, dans un run dédié, et se prouve par §6.4 ; code dans la livraison qui suit |
| 2 · origine de la latence C3 | **VALID**, bloquant | §2ter.5 : « délai mesuré […] entre l'envoi dont l'accusé a été jeté et la première réponse […] non `unknownOid` ». L'addendum 1.7 §4.3 et `_indexing_latency` partaient de l'`answer` de l'accusé jeté : la durée de l'appel signé était exclue, et un accusé réellement perdu n'a pas d'`answer` d'où partir | §1 ci-dessous ; code et test corrigés dans la livraison qui porte cet addendum |
| 3 · rupture pendant une sortie de mise à plat | **VALID**, important | L2 minte une sortie que le plan ne peut pas déclarer (addendum 1.7 §3), que le port laisse partir (1.2 §6.2) et que §6.4 attend (« soldée par une sortie reduce-only enregistrée ») ; l'addendum 1.5 §2 faisait de tout `call place` sans ligne `plan` un transcript « incohérent ». Reproduit : la campagne tuée juste après cette ligne `call place` finissait `ARMED` puis `BLOCK_TERMINAL` sur une trace saine — pas de perte de sûreté (la reprise met à plat sans condition), mais la garantie de §6.4 perdue exactement là où une position existait. Trois défauts de la même famille, trouvés par la reproduction : le prédicat « sortie reduce-only » du lecteur cherchait un booléen qu'aucune ligne réelle ne porte ; le fill de la sortie que la reprise elle-même minte n'était attribuable à aucune identité (§5.6) ; une identité **positivement rejetée** avant la rupture bloquait à jamais | §2 ci-dessous ; code et tests dans la même livraison |

---

## 1 · La latence C3 part de l'envoi

**Remplace l'addendum 1.7 §4.3, premier paragraphe.** La latence
d'indexation se calcule, elle ne se lit pas : la différence entre le
`t_mono` de la première `answer orderStatus` de classe non `unknownOid`
(étape 2 de 1.7 §4.2) et le `t_mono` de la ligne **`call place`** de
l'envoi dont l'accusé a été jeté (étape 1) — la ligne est écrite **avant**
l'appel (port, `_begin`), c'est l'instant le plus proche de l'envoi que le
transcript porte. Borne basse : le `t_mono` de la dernière `answer`
`unknownOid` qui précède, moins celui de l'envoi ; zéro si aucune. Publiée
avec le nombre de relectures, reconstruite depuis le transcript relu.

La durée de l'appel signé fait partie de la latence : c'est pendant cet
appel que l'accusé se perd, et c'est depuis l'envoi que le coin est
immobilisé. Tout le reste du §4.3 — classe du fait, opérabilité,
non mesuré, inconnu — est inchangé.

---

## 2 · La sortie que L2 minte est une identité engagée hors plan

**Précise l'addendum 1.5 §2, dernier point, et l'étend.**

1. **Le prédicat de sortie est ce que le port écrit.** Une ligne locale ne
   porte aucun booléen (§3.4) : un `call place` est une sortie reduce-only
   quand sa règle de prix est celle de toute clôture
   (`reduce_only_market`, la règle des clôtures déclarées comme celle de
   `L2_EXIT`). Le lecteur de §6.4 et la reprise partagent ce prédicat
   (`recovery.is_an_exit`) ; en écrire deux les ferait diverger.
2. **Une sortie hors plan est engagée, jamais incohérente.** Un `call
   place` de sortie dont le `cloid` n'est déclaré par aucune ligne `plan`
   antérieure est la sortie que L2 a mintée à la mise à plat : son
   identité porte l'instant du blocage et n'existe pas avant l'épisode qui
   la crée. Elle est une **identité engagée** au sens du 1.5 §1, sans la
   première condition. Une **ouverture** hors plan reste un transcript
   incohérent, inchangé.
3. **Le sort de chaque sortie se lit.** Les lectures de clôture de §6.3
   *(3)* interrogent `orderStatus` pour chaque `cloid` du plan **et** pour
   chaque sortie — de la tentative rompue (relue de ses octets, y compris
   quand la queue du journal L1 l'a perdue) comme de la reprise (telle que
   le témoin l'a écrite). §6.4 exige pour chacune une `answer orderStatus`
   de classe terminale portant un `oid`, postérieure à la dernière
   neutralisation ; cet `oid` **attribue ses fills** (§5.6 : la clé
   `(run, tentative, oid)` est inchangée, l'ensemble des `oid` attribuables
   s'étend aux sorties) et la soumet au contrôle « aucun `oid` encore
   ouvert ».
4. **Un rejet positif relu règle l'identité.** Une identité engagée dont
   le `call place` a reçu, dans la chaîne valide du transcript brisé, une
   `answer` conforme à son empreinte et de classe `rejected` (§2ter.4.2 :
   rejet positif, non-exécution) n'a jamais existé pour l'exchange, ne
   produira jamais de fill, et `orderStatus` ne la retrouvera jamais. §6.4
   ne lui demande pas de statut terminal. Sans cette clause, toute
   tentative où une entrée a été rejetée avant la rupture — ce que le
   pilote R7 tolère comme « non mesuré » et poursuit — restait
   `BLOCK_TERMINAL` à jamais.
5. **La doctrine de l'inconnu ne bouge pas.** Une sortie dont le sort
   reste `unknownOid` au terme du budget laisse `ARMED`, puis
   `BLOCK_TERMINAL` par la voie d'incident : l'ordre est peut-être parti,
   et « une exposition qu'on ne sait pas soldée n'est pas une mesure ».

---

## 3 · Le redémarrage avec position ouverte se provoque

**Remplace l'addendum 1.7 §4.9, second paragraphe.** Le sous-cas n'est pas
laissé à une panne future : « une panne accidentelle future ne constitue
pas seule une précondition planifiée ». Il se mesure par un **redémarrage
provoqué**, dans les termes suivants, que la livraison qui suit met en
code — le plan externe décrit alors le runner qui existe.

1. **Un run dédié.** Le redémarrage est une tentative de son propre run :
   son journal L1, son désarmement d'opérateur, son autorisation (neuf
   noms), ses identités distinctes de celles de la campagne (candidat
   suffixé, comme le rejeu de §6.5 le fait pour un successeur). Il ne
   partage rien avec la campagne des cinq scénarios, parce que §6.5 rend
   non probante toute tentative rompue, y compris ses scénarios antérieurs
   à la rupture : provoquer la rupture dans la campagne détruirait ses
   mesures.
2. **La provocation est un verbe du runner, et le seul chemin qui la
   fait.** Le pilote ouvre la tentative comme une campagne (genèse, témoin
   de compte, ligne `plan` du scénario de remplissage), envoie l'ordre
   traversant de *C1-exécutable*, lit l'accusé, relit le statut terminal
   *Exécuté* et la position **non nulle**, écrit durablement dans le
   répertoire de tentative la déclaration du redémarrage provoqué (commit,
   run, `cloid`, `oid`, position relue, date), écrit la ligne `call` de la
   lecture d'état qui suit — et **le processus meurt là**, sans mise à
   plat ni réarmement, comme une panne le laisserait : le transcript se
   termine sur un appel sans retour, rupture au sens de §6.1. Aucun autre
   chemin du pilote ne s'arrête sans repasser par la mise à plat finale.
   Sans position relue non nulle, la provocation n'a pas lieu et la
   tentative finit `BLOCK` par le chemin ordinaire.
3. **La reprise est la voie d'incident, inchangée.** `recover` — genesis
   confronté, queue de journal isolée, mise à plat L2 inconditionnelle
   (armement, inventaire, neutralisation, réconciliation, sortie
   reduce-only, verdict), lectures de clôture — puis le lecteur de §6.4
   avec un budget de sondages épuisé. **`FLAT_PROVEN` sur cette tentative
   est la mesure** : « §2ter.2.6 exécuté après un redémarrage du processus
   avec position ouverte », établi. `BLOCK_TERMINAL` la laisse non établie,
   et Vincent décide ; elle n'ordonne pas de retour en conception, parce
   qu'un lecteur qui refuse de conclure n'a contredit aucune propriété.
4. **Publication.** Le répertoire de tentative porte le transcript rompu,
   la déclaration du redémarrage, le transcript de récupération, la copie
   ancrée du journal et le verdict relu, avec commit, run, réseau, compte
   public et date (§2ter.5 : mesure publiée obligatoire).
5. **Précondition de fenêtre.** §5.6 attribue les fills dans
   `[T0 − Δ, T1 + Δ]`, `Δ = 24 h` : le run de redémarrage et la campagne
   sont séparés d'au moins `Δ`, ou tournent sur des comptes distincts.
   C'est une condition du plan externe, comme la précondition « aucun fill
   pendant les vingt-quatre heures précédentes ».
6. **La déclaration est relue et confrontée, jamais crue sur sa présence**
   (ajouté le 2026-09-20, après le verdict de revue sur `7aad02f`). Le
   verdict publié par la reprise ne qualifie le redémarrage — `restart`
   établi — que si la déclaration est lisible et concorde, champ par
   champ, avec la genèse de la tentative rompue et la sonde courante
   (commit, run, réseau, compte), avec le répertoire (tentative), et avec
   les faits durables du transcript rompu : le `cloid` déclaré par une
   ligne `plan` et engagé par un `call place`, l'`oid` égal à celui de
   l'accusé relu, une `answer orderStatus` de classe *Exécuté* portant cet
   `oid`, la position déclarée non nulle et égale à la dernière lecture
   d'état, et la séquence terminale de la provocation — la dernière ligne
   est un `call clearinghouseState` sans réponse ; date lisible et
   postérieure à la genèse. Toute déclaration absente, illisible,
   incomplète ou divergente laisse la mesure **non établie**, avec son
   motif, et n'interrompt ni la neutralisation ni la preuve de position
   nulle, qui viennent d'abord et n'en dépendent pas.

Le sous-cas « accusé perdu » de la sonde de mise à plat reste celui du
scénario `flat` de la campagne (1.7 §4.9, premier paragraphe).

---

## 4 · Ce que cet addendum ne change pas

- `docs/MACHINE-V2.md` : **aucun octet**.
- La table fermée des faits, les cinq scénarios, les neuf intentions et
  l'empreinte du plan (1.7 §2, §3) : inchangés.
- §3 (schéma), §6.1 à §6.3, §6.5 (rejeu) et §7 (retrait) du 1.2, les
  addenda 1.3, 1.4 et 1.6 : inchangés.
- La règle d'attribution des fills, la clé `(run, tentative, oid)`, la
  fenêtre `[T0 − Δ, T1 + Δ]` (§5.6) : inchangées ; seul l'ensemble des
  `oid` attribuables s'étend aux sorties.
- Les quatre fichiers gelés : intacts, octet pour octet.

---

## 5 · Autorité

Corrections exécutées sous le mandat de Vincent du 2026-09-18, en réponse
au verdict de revue indépendante du 2026-09-19, sous l'inscription
`machine-v2-r7-freeze` du registre. Les §1 et §2 sont mis en code par la
livraison qui porte cet addendum ; le §3 par la suivante. **Aucune mesure
de classe C ne se publie avant que les deux soient mergées et relues**, et
le plan externe le dit à sa place. Fable est **conseiller** ; **Vincent
est l'autorité**.
