# Moteur d'idées — générer des idées de trades intraday, quotidiennement

Plan **v5**, 2026-08-12, sur demande de Vincent : *« le but est de
générer des idées de trades intraday en quotidien »*. Itéré par la
boucle de validation notée — rounds 1 à 4 : 3,0 → 3,25 → 3,75 → 3,6.
Le journal des objections et de ce qu'elles ont changé est au §8.

## 0. TRANCHÉ : (A), entrée de recherche

« Générer des idées de trades intraday en quotidien » avait deux
lectures — un flux d'HYPOTHÈSES qui alimente la machine (A), ou des
IDÉES DE TRADE que Vincent lit le matin (B).

**Ce plan est (A), et c'est ma décision, pas celle du panel.** La v1
posait la question au comex ; Fable a eu raison de le relever :
*« laisser (A)/(B) au panel était une esquive — un plan doit trancher
lui-même et assumer »*. Le panel a d'ailleurs confirmé (A) à 3 voix sur
4, la quatrième s'abstenant sans défendre (B).

La raison : le problème du système est qu'il ne trouve **aucun** setup
qui paie, pas qu'il n'en affiche pas assez. Publier des idées non
mesurées vers le lecteur avant qu'un seul détecteur n'ait payé serait
une dérive de périmètre, et détruirait l'intégrité des cartes
falsifiables (Gemini).

**Ce que (A) coûte, écrit d'avance** : zéro valeur lecteur pendant au
moins huit semaines. Les quatre voix le notent ; trois le jugent
acceptable **à condition que le brief existant continue de vivre en
parallèle**, ce qui est le cas.

## 1. Le finding qui motive ce plan

En trois jours de travail : beaucoup d'instrumentation, **une seule
nouvelle idée de trade** (T5, le long-gamma liquidity sweep) — et elle
vient d'une consultation ponctuelle, pas d'un mécanisme.

Il n'existe **aucune récupération continue d'idées**. La question
*« est-on capable de tester les idées de trades quotidiennes qui
viennent de X pour apprendre ? »* a été posée deux fois et refermée
deux fois sans réponse.

## 2. La tension centrale, et pourquoi elle a déjà coulé un plan

Le budget de comparaisons multiples est **partagé** et son plafond
dérivé vaut **4 hypothèses simultanées** (`n ≤ log(0,80)/log(0,95)`).
Un plan précédent proposait « 40 candidats par sprint » et a été noté
**2/5** : il détruisait le garde-fou que le reste du plan installait.

Donc **« une idée par jour » ne peut pas vouloir dire « une hypothèse
pré-enregistrée par jour »**. La résolution proposée :

| Étape | Coût | Cadence |
|---|---|---|
| **Capter** une idée | nul | quotidienne, illimitée |
| **Spécifier** en règles exécutables | attention d'agent | **libre** |
| **Câbler** un détecteur en groupe témoin | nul en $ — un témoin ne revendique rien | **libre** |
| **REVENDIQUER** un résultat | **1 jeton sur 4** | rare |

Les idées sont gratuites. Les **revendications** ne le sont pas. Le
moteur produit du volume en haut de l'entonnoir et laisse le
dénominateur mordre en bas — pas l'inverse.

## 3. Les sources, classées par ce qu'elles apportent d'unique

1. **X / Twitter via Grok.** Grok a un accès live à X que les autres
   voix n'ont pas. « De quoi les traders parlent AUJOURD'HUI » est une
   donnée qu'on ne possède pas et qu'on ne peut pas reconstituer. C'est
   la source la plus différenciante — et la plus bruitée.
   **Le filtre à deux comptes est SUPPRIMÉ** (2026-08-12, Vincent :
   *« c'est quoi cette règle de 2 comptes pour une idée ? n'importe
   quoi, ça n'a aucun sens »*). Il mesurait la POPULARITÉ, pas la
   validité — et pour un edge, un mécanisme que dix comptes répètent
   est plutôt un mécanisme déjà dans les prix. Il mesurait aussi un
   artefact de récupération : le nombre de comptes rapportés dépend du
   regroupement du modèle, pas du marché. Ce qui le remplace n'est pas
   un autre seuil, c'est une exigence d'AUDITABILITÉ : un compte nommé
   dont l'URL de post porte le même auteur.

   **Aucune priorisation de comptes non plus** (Vincent, même jour :
   *« il ne faut pas limiter les comptes au style, ça peut permettre de
   couvrir de nouvelles choses »*). J'avais refusé une liste blanche de
   handles comme circulaire, puis accepté « priorise les traders
   orderflow » sans voir que c'est la même chose en moins visible : un
   mécanisme venu d'un trader macro, d'un spécialiste options ou de
   quelqu'un qui n'emploie pas ce vocabulaire serait enterré. Découvrir,
   c'est être surpris par ce qu'on n'avait pas prévu de regarder.
2. **La cohorte smart-money HL.** On archive les positions des comptes
   les plus rentables toutes les 15 minutes depuis le 2026-08-09.
   **Correction du round 2** (Fable, siège CFO) : la v2 la vendait
   comme une source mûre alors qu'elle a **trois jours d'archive**. Elle
   ne produira rien d'exploitable avant plusieurs semaines, et le dire
   maintenant évite de compter dessus dans le bilan à 4 semaines. Ce
   qu'elle apportera est *observé* et non déclaratif — une entrée
   synchronisée de trois comptes rentables sur un niveau est une
   hypothèse en soi — mais pas avant l'automne.
3. **Les anomalies du système lui-même.** Le journal témoin enregistre
   ce qui a été détecté et non retenu. Les setups à score frontière qui
   ont bien payé, les axes non jugeables corrélés aux pertes, les
   familles bloquées par le sélecteur qui auraient payé : le système
   produit ses propres candidats et personne ne les lit.
4. **Le panel multi-IA.** Déjà outillé (`consult.py`). Bon pour la
   synthèse et la spécification, faible pour la nouveauté — les quatre
   voix ont convergé sur UNE idée, ce qui est un signe de qualité et
   aussi une limite de diversité.

## 3bis. LE VERROU TEMPOREL — la faille qui séparait 3 de 4

Objection de Fable, round 1, et elle est juste :

> *« Moissonner les anomalies de notre propre tape puis câbler sur
> cette même tape, c'est du garden of forking paths institutionnalisé —
> le protocole figé avant test ne protège pas contre une hypothèse née des
> données qu'elle re-testera. »*

Ma source « gratuite » était la plus dangereuse des quatre. Une idée
tirée du journal témoin est déjà ajustée à la tape qu'elle allait
re-tester : pré-enregistrer une hypothèse qu'on vient de lire dans les
données ne pré-enregistre rien.

**La règle, dure** : toute idée née de nos propres données porte sa
**date de capture**, et son détecteur n'est mesuré que sur les données
**POSTÉRIEURES** à cette date. Le journal ne rejoue jamais l'idée sur
la fenêtre qui l'a inspirée. C'est écrit dans le pool à la capture,
pas décidé à la lecture.

**Et ça ne suffit pas** — round 2, 3 voix sur 4. La date de capture
ferme la porte principale ; il restait deux fenêtres, nommées par
ChatGPT : *« le choix des features/axes inspiré par la tape »* et *« la
sélection "quoi câbler" guidée par signaux déjà vus »*. Fable en ajoute
une troisième : cinq idées nées de la MÊME anomalie rouvrent le
forking-paths que la date ne voit pas. Trois fermetures :

1. **Une seule spécification par anomalie-source.** Le pool porte
   l'identifiant de l'anomalie d'origine ; la deuxième idée issue de la
   même est refusée à la capture, avec son motif.
2. **Validation croisée hors-tape.** Une idée née de notre tape doit
   d'abord tenir sur des données exogènes ou sur un **instrument non
   utilisé pour la capture** avant d'être câblée sur l'instrument
   d'origine.

   **Correction, round 4.** Fable maintient que cette fermeture est
   *« décorative jusqu'en octobre »* — et sur la v4 telle qu'écrite,
   il a raison. Mais la v4 avait tort, et c'est une erreur à moi :
   elle confondait **archiver en direct** et **disposer d'un
   historique**. Le verrou temporel porte sur la tape qui a INSPIRÉ
   l'idée (BTC/ETH) ; il ne dit rien de l'historique d'un AUTRE
   instrument, qui n'a inspiré personne. Or les bougies Binance de
   SOL et des alts liquides remontent à des années et sont
   récupérables aujourd'hui.

   Donc la fermeture se scinde selon les axes dont le détecteur a
   besoin :

   | Axes du détecteur | Validation croisée | Disponible |
   |---|---|---|
   | prix / structure / volume | historique d'un instrument non-capteur | **aujourd'hui**, profondeur en années |
   | flux (funding, OI, positionnement, on-chain) | archive live SOL/HYPE | **4 semaines minimum** |

   Ce qui reste vrai de la réserve de Fable : pour un détecteur de
   flux, la fermeture ne mord pas avant l'automne, et une idée
   flux-dépendante née de notre tape le porte comme limite écrite.
   Ce qui devient faux : la majorité des détecteurs candidats sont
   prix/structure, et pour ceux-là la validation croisée est
   exécutable dès la première spécification.
3. **Priorisation PRÉ-ENREGISTRÉE du câblage** (ChatGPT). L'ordre de
   câblage suit un score déterministe — source (exogène > smart-money >
   X > tape), jugeabilité, nouveauté contre la carte des écoles, coût
   de données — avec départage mécanique sur la date de capture. On ne
   câble jamais « ce qui a l'air de marcher ».

Gemini jugeait la fuite fermée par le seul §3bis et a monté sa note à
4/5 pour cette raison ; les trois autres ont vu les fenêtres. Le vote
est 3 contre 1, et la minorité est celle qui note le plus haut — ce qui
est exactement le motif de ne pas la suivre.

Gemini jugeait l'étanchéité « parfaite » et Grok « intacte » ; ils
regardaient le compteur d'hypothèses, qui est effectivement étanche.
La fuite n'était pas là : elle était dans l'ORIGINE des hypothèses, pas
dans leur nombre.

## 3ter. LE VERROU D'ÉTAT — pas de câblage sauvage

Amendement ChatGPT : la séparation capter/spécifier/câbler ne tient que
si elle est **mécanique**. Une idée ne peut pas passer à `câblée` tant
que sa fiche ne porte pas : règles déterministes, variables et leur
disponibilité, fenêtre, invalidation, et le test de jugeabilité (que
vaut l'axe quand la donnée manque ?). Champ manquant = transition
refusée.

Sans ce verrou, la discipline du §2 est une intention. Avec, c'est une
contrainte.

## 4. Le mécanisme proposé

**Quotidien, $0, sans LLM** — la moisson d'anomalies. Un script lit le
journal témoin de la veille et écrit dans le pool tout ce qui mérite un
regard : setups frontière résolus, familles bloquées par le gamma dont
le contrefactuel a payé, axes systématiquement non jugeables. Zéro coût,
zéro appel réseau, et c'est la seule source qui parle de NOTRE tape.

**Quotidien, avec LLM** — la moisson X via Grok. Une question fixe :
*« quels setups intraday BTC/ETH des dernières 24h sont discutés avec
un mécanisme causal explicite, et lesquels sont spécifiables en règles
déterministes ? »* Sortie structurée, une ligne par idée, avec sa
source. Coût estimé : un appel Grok par jour, ~2-4 $/mois.

**Quotidien, $0, sans LLM** — les ÉVÉNEMENTS EXOGÈNES structurés
(source manquante, relevée par ChatGPT) : calendrier macro, expirations
d'options, bornes de funding, déblocages de tokens, clusters de
liquidations. Très spécifiables, déterministes, et ils ne viennent pas
de notre tape — donc ils échappent au verrou temporel du §3bis, ce qui
en fait la source la plus propre du lot.

**Hebdomadaire** — la spécification, **2 idées**, pas 3-4. La v2
ouvrait à 3-4 en arguant que spécifier est gratuit ; **aucune des
quatre voix ne l'a validé**, et Grok a nommé pourquoi : le goulot n'est
ni la spécification ni le câblage, c'est **l'attention** — ~3 h par
semaine, contre 4 $ par mois d'API. Un débit qui ne tient pas ne
régule rien, il produit une file morte.

**LES TROIS RÉGULATEURS SONT SUPPRIMÉS** (2026-08-12, Vincent : *« je
ne vois pas pourquoi on a une limite de capacité de 2 trades par
semaine. Pour du paper trade quel intérêt ? »*). Il a raison, et
l'objection est structurelle, pas de réglage.

Ce que le plafond était censé protéger : un budget d'attention estimé à
~3 h/semaine. Estimé, jamais mesuré — et il porte sur le temps de
l'AGENT, qui n'est pas rare de la même façon que celui d'un humain. À
capital zéro, avec des groupes témoins qui journalisent leur R sans
qu'aucun euro ne bouge, un quota hebdomadaire ne protège rien du tout.

Pire, il contredit le principe que ce document énonce lui-même au §2 :
**les idées sont gratuites, les REVENDICATIONS ne le sont pas.** Le
dénominateur partagé mord au moment où l'on affirme un résultat, pas au
moment où un détecteur tourne. Plafonner le câblage, c'était facturer
la mauvaise étape — et le faire en haut d'un entonnoir affamé à 0,33
setup/jour, ce qui est le contraire de ce qu'il faut faire.

**La règle qui reste, et elle suffit : CÂBLER LIBREMENT, REVENDIQUER
RAREMENT.** Un détecteur peut partir en témoin dès qu'il est
spécifiable — sa seule condition est d'être une fonction déterministe
des bougies et de l'état. Ce qui reste rare et compté, c'est la lecture
qui prétend conclure : elle prend une ligne au dénominateur, elle
s'annonce d'avance, et elle se lit poolée.

Ce qu'on perd en supprimant les plafonds : la latence capture → fiche
reste suivie comme MÉTRIQUE, parce qu'une idée qui dort trois semaines
est une idée qu'on ne spécifiera jamais — mais c'est une observation,
plus une règle.

**Par quinzaine** — le câblage. La spécification devient un détecteur en
groupe témoin, avec sa ligne au dénominateur partagé. C'est ici que la
cadence est plafonnée, et nulle part ailleurs.

## 4bis. Le verrou d'état est MÉCANIQUE, pas textuel

Gemini, round 2 : une fiche en markdown ne bloque rien. Le pool devient
un fichier **structuré** (JSON), validé par un `check_schema.py` en CI.
Champs obligatoires pour passer à `spécifiée` : règles déterministes en
pseudo-code, variables et leur disponibilité, latence de la donnée,
fenêtre, conditions d'invalidation, comportement quand la donnée
manque, anomalie-source (pour la règle du §3bis), et instrument de
validation croisée. Champ manquant = transition refusée par le CI, sans
intervention humaine.

`docs/IDEA-POOL.md` reste la vue LISIBLE, rendue depuis le JSON — jamais
saisie à la main. Deux surfaces, une source.

**Liste blanche de variables** (ChatGPT, round 4) : le même `check_schema.py`
porte, par école de la carte de couverture, les **5 à 10 variables
autorisées** et leurs transformations. Une règle qui invoque une
variable hors liste est refusée par le CI ; l'ajouter est un ticket
`feature-change` qui consomme un **quota mensuel de 2**.

C'est la grammaire du quota P3 appliquée un cran plus bas, et pour la
même raison : sans elle, le forking-paths que la date de capture ferme
se rouvre par l'ingénierie de variables — on ne change pas d'hypothèse,
on change de mesure jusqu'à ce qu'elle passe. Le coût est nul à
l'exécution (c'est une clé du schéma, pas un point de contrôle
supplémentaire).

## 4ter. Ce que « spécifiable » et « jugeable » veulent dire

ChatGPT, round 2 : sans définition opérationnelle, le débit « ne tient
que par héroïsme ».

- **Spécifiable** : les règles se traduisent en une fonction pure des
  bougies et de l'état, sans jugement humain à l'exécution, et chaque
  variable existe dans nos données à l'instant du signal.
- **Jugeable** : l'axe rend vrai/faux plutôt que `None` sur au moins
  70 % des barres de la fenêtre de test. En dessous, l'idée n'est pas
  refusée — elle est marquée `data-limited`, et son détecteur ne compte
  pas dans la barre des 12 semaines tant que la donnée ne s'améliore
  pas.

## 4quater. La bascule vers le lecteur, écrite maintenant

Fable, round 2 : (A) sans porte de sortie devient un tunnel de
recherche. La règle, gravée avant d'en avoir besoin :

> **Si un détecteur issu du moteur passe la barre des 12 semaines, il
> alimente le brief dans les 10 jours**, au format des familles
> existantes (déclencheur / invalidation / cible, tout état-adossé).
> C'est la seule voie de (A) vers (B), et elle passe par une mesure
> réussie — jamais par une décision de communication.

**Garantie sur le brief existant** (Fable, siège CPO) : rien dans ce
plan ne réduit le brief. Si la spécification hebdomadaire entre en
conflit avec la production du brief, **c'est le moteur qui cède**, et
la semaine saute.

## 4quinquies. Un livrable visible AVANT la semaine 12

**Le seul grief unanime des trois rounds** : zéro valeur lecteur
pendant 8 à 12 semaines. Les quatre voix l'ont nommé à chaque round, et
trois ont proposé la même forme de remède.

**Chaque vendredi, une ligne dans le brief existant** : *« le moteur
écoute N sources, a capté X idées, en a spécifié Y, en a refusé Z pour
tel motif »* — plus le **top-3 des idées spécifiées**, en texte, sans
niveaux, sans direction, sans rien qui ressemble à une proposition de
trade.

Zéro triche : ça ne publie aucune idée non mesurée, ça ne crée aucune
attente de performance. Ça rend simplement visible qu'une machine
tourne. Coût : une ligne rendue depuis le JSON du pool.

**Round 4, deux voix : trop abstrait pour être lu.** *« le top-3 sans
niveaux risque d'être illisible ou frustrant »* (Fable), *« trop
abstrait pour créer de l'engagement »* (Grok). Ils ont raison qu'une
liste de titres ne se lit pas. Le remède de Grok tient dans la
contrainte : chaque idée du top-3 porte **une phrase de mécanisme et
sa source** — *« quand X se produit, Y suit, parce que Z ; vu chez
deux comptes le 12 août »* — et toujours **aucun niveau, aucune
direction, aucune échéance**.

La différence est nette et vérifiable : un mécanisme se raconte au
présent général et ne se trade pas ; un setup porte un prix. Le lint
existant refuse déjà tout nombre absent de l'état, ce qui rend la
frontière mécanique plutôt que morale.

Et la mesure, puisque les notes lecteur sont retirées : le retour
arrive **dans la conversation de build**, à la question ouverte du
rituel du vendredi qui existe déjà. Pas de nouveau canal — celui-là
est le canal.

## 4sexies. Le budget d'attention est MESURÉ avant d'être supposé

Les quatre voix ont relevé que les ~3 h/semaine sont une estimation, et
c'est aussi la façon la plus probable dont ce moteur meurt.

**Quinzaine 1 : UNE idée par semaine**, tirée de la source exogène (la
plus propre, la seule immune au verrou temporel). On chronomètre le
coût réel d'agent bout en bout. Le rythme de croisière à 2/semaine
n'est autorisé qu'après cette mesure, et il est révisé à la baisse si
la mesure dépasse l'estimation (Gemini).

Une estimation qu'on n'a pas mesurée est une hypothèse, et ce document
passe son temps à dire qu'on ne construit pas sur des hypothèses non
mesurées.

**Les quatre voix du round 4 relèvent la même chose**, y compris celle
qui juge le coût « sous contrôle » : les 3 h/semaine sont affirmées.
Le chronomètre de la quinzaine 1 porte donc **deux colonnes** dès le
premier jour — process et production (§4nonies) — parce que mesurer le
total sans le partager ne dirait pas si le moteur passe son temps à se
gouverner. Une seule horloge, deux colonnes, aucun instrument
supplémentaire.

## 4septies. Les verrous doivent COÛTER MOINS QU'ILS NE PROTÈGENT

Trois voix sur quatre, round 3 : *« de la rigueur qui frôle la
bureaucratie — si le CI bloque plus qu'il ne protège, personne ne le
mesurera »* (Fable), *« trop de verrous successifs risquent de paralyser
le flux avant tout résultat mesurable »* (Grok).

Le grief est juste et c'est le risque le plus proche de se réaliser.
Deux réponses :

1. **Tout est automatique dès la v1** — `check_schema.py` et les
   transitions d'état tournent en CI, sans intervention. *« Tout ce qui
   reste manuel sera ignoré sous charge »* (Grok), et il a raison.
2. **Purge automatique** : une fiche `spécifiée` non câblée depuis plus
   de 14 jours est rejetée par le CI (Gemini). Le stock ne peut pas
   pourrir en silence.

Et une limite écrite, faute de pouvoir la fermer : **la fuite humaine
est irréductible.** Celui qui écrit les règles déterministes a vu la
tape ; le score de priorisation « pré-enregistré » a lui-même été conçu
après lecture des données (Fable). On ne peut pas s'en abstraire — on
peut l'inscrire au registre comme limite connue, et c'est fait ici.

## 4octies. Ce que le moteur construit comme actif

Les quatre voix, au siège CRO : aucun modèle de revenu. C'est **vrai et
assumé** — le revenu est à zéro PAR DÉCISION pendant la calibration, et
le siège CRO suit la *readiness*, pas le chiffre d'affaires (décision
produit du 2026-08-05).

Ce que le moteur construit, en revanche, est nommable : une **base
d'idées scorées et datées**, avec leurs motifs de refus, et des
détecteurs ayant franchi une barre publique. C'est l'actif ; la
question du prix se rouvre quand un détecteur passe la barre stricte,
pas avant. Écrire un prix cible aujourd'hui serait de la fiction, et ce
document en refuse le principe ailleurs.

**Refus enregistré** : la demande d'une esquisse monétisable chiffrée
(Fable, round 3) est refusée pour ce motif. Un refus inscrit vaut mieux
qu'un chiffre inventé.

### Le refus tenait sur le PRIX, pas sur le déclencheur (round 4)

Le round 4 s'est partagé 2-2 sur ce refus, et les trois voix qui le
contestent demandent toutes la même chose — qui n'est pas un prix :
*« un plan d'emballage conditionnel, sinon c'est une esquive
opérationnelle »* (ChatGPT), *« une condition d'activation
commerciale automatique »* (Gemini), *« quel actif est vendable si
AUCUN détecteur ne passe »* (Fable). Grok refuse le refus en bloc,
y compris la readiness.

Ils ont raison et j'avais confondu deux demandes. **Écrire un prix
aujourd'hui reste refusé** — c'est de la fiction, et le motif ne
change pas. **Écrire le DÉCLENCHEUR ne coûte rien et ferme un vrai
trou** : sans lui, le jour où un détecteur passe la barre stricte, on
découvre qu'il faut quatre semaines pour décider quoi en faire.

> **Déclencheur, pré-écrit** : dès que **deux** détecteurs issus du
> moteur franchissent la barre STRICTE, la question du format payant
> est portée à Vincent — avec, prêts : le format exact de la carte
> lecteur (celui des familles existantes), la cadence tenable mesurée
> sur les douze semaines écoulées, et le compte de détecteurs vivants.
> **Aucun prix, aucune grille, aucun engagement commercial** : la
> décision est la sienne, ce document prépare seulement le dossier.

Et la réponse à Fable, siège CRO — *si aucun détecteur ne passe*, il
n'y a pas d'actif vendable, et c'est le résultat correct. Une base
d'idées refusées n'a de valeur que pour qui construit ; la vendre
serait vendre le processus d'un moteur qui vient d'échouer.

## 4nonies. LA GOUVERNANCE NE DOIT PAS GROSSIR PLUS VITE QUE LA PRODUCTION

C'est l'objection qui tient Fable à 3/5 depuis deux rounds, et elle est
plus grave que les autres parce qu'elle vise ce que ce document est
devenu : *« le plan a désormais plus de verrous que de sources
productives ; le risque n°1 n'est plus la dérive, c'est un moteur
parfaitement gouverné qui ne produit rien, et aucun ratio
process/production n'est suivi »*.

Le round 4 pose d'ailleurs deux exigences contradictoires — Grok veut
**supprimer** des verrous (*« éviter la paralysie bureaucratique »*),
Fable et Gemini veulent en **ajouter** (données exogènes nommées,
protocole aveugle). Aucun goût ne tranche ça. Un chiffre, si.

**L'instrument.** Dès la semaine 1, on chronomètre deux compteurs :
le temps passé sur les verrous, le CI, le schéma et les fiches
(**process**) et le temps passé à écrire des règles déterministes
(**production**). Ils sont mesurés par la même horloge que le budget
d'attention du §4sexies — pas un nouvel instrument, une seconde
colonne.

> **Seuil : > 40 % de process à la relecture des 6 semaines →
> simplification OBLIGATOIRE.** Pas « à discuter » : le plan désigne
> d'avance ce qui saute en premier — le plafond de stock, puis la
> purge à 14 jours, puis le score de priorisation — dans cet ordre,
> parce que c'est l'ordre inverse de ce qu'ils protègent.

**Le compte net de verrous, tenu à jour.** v4 : verrou temporel,
verrou d'état/schéma CI, une-spécification-par-anomalie, validation
croisée, priorisation pré-enregistrée, plafond de flux, plafond de
stock, purge 14 jours, deux barres = **10**. v5 ajoute le filtre de
source X, la liste blanche de variables et le protocole aveugle, et
**absorbe les trois dans des mécanismes existants** — le filtre dans
la moisson, la liste blanche dans `check_schema.py`, l'aveugle dans le
gabarit de fiche. Aucun n'est un point de contrôle nouveau, aucun ne
demande une décision humaine. **v5 : 10.** Si ce compte monte au
round suivant, c'est que j'ai eu tort ici.

## 4decies. Le protocole AVEUGLE — la fuite humaine, partiellement fermée

La v4 inscrivait la fuite humaine comme limite irréductible : celui qui
écrit les règles a vu la tape. Gemini propose une fermeture partielle
qui ne coûte rien à l'exécution : **masquer le nom de l'actif et les
dates réelles** pendant la rédaction des règles déterministes.

Ce que ça ferme : on ne peut plus écrire « seuil à 0,6 % » parce qu'on
se souvient que le 14 août BTC a bougé de 0,6 %. Ce que ça ne ferme
pas : on se souvient quand même de la forme générale du marché. La
limite reste écrite — elle rétrécit, elle ne disparaît pas.

Mécaniquement : le gabarit de fiche présente les données d'appui
anonymisées (`instrument A`, `J`, `J+1`), et l'identité n'est révélée
qu'à la transition `spécifiée` → `câblée`, quand les règles sont
figées. C'est un champ du schéma, donc c'est le CI qui l'applique.

## 5. Le pool comme artefact

`docs/IDEA-POOL.md` existe déjà (synthèse à 4 voix du 2026-08-11) et
n'a jamais été alimenté depuis. Il devient une **file**, pas une
archive : chaque idée porte sa date, sa source, son école (carte de
couverture), son statut (`captée` / `spécifiée` / `câblée` / `refusée
— folklore` / `refusée — déjà couverte`), et le motif du refus.

Un refus laisse une trace pour la même raison que dans le registre P3 :
sans trace, un refus est indiscernable d'une idée jamais captée, et la
suite des refus mesure la qualité de la source.

## 6. Comment on saura que ça marche

Métriques du moteur, lues au mois :
- **taux de conversion** capté → spécifié → câblé ;
- **par source** : laquelle produit des idées qui survivent à la
  spécification ? Si X produit 30 idées par mois dont zéro spécifiable,
  la source est coupée et on l'écrit ;
- **nouveauté** : part des idées qui tombent dans une case déjà
  couverte de la carte des écoles.

**Les critères d'échec, pré-écrits, à DEUX niveaux.** Le round 1 a
jugé la version à un seul niveau trop molle, et les deux remèdes
proposés ne s'excluent pas — on prend les deux.

- **4 semaines, la source X.** Si moins de 10 % des idées Grok sont
  jugées spécifiables, l'API payante est coupée. Quatre semaines font
  ~30 appels : assez pour savoir (Gemini, ChatGPT).
- **4 semaines, la preuve d'APPRENTISSAGE** (ChatGPT, round 4 : *« il
  manque une preuve d'apprentissage avant la semaine 12 »*). Deux
  nombres, calculés par script, sans lecteur : la part des idées
  spécifiées qui passent le test de jugeabilité (≥ 70 % de barres
  non-`None`), et le délai médian capture → fiche complète. **Seuil
  d'échec : moins de 50 % de jugeables** → la source est coupée ou
  les axes simplifiés, au choix, mais l'un des deux. Ce n'est pas une
  mesure d'edge — c'est la mesure que la machine APPREND quelque chose
  avant douze semaines, qui est un objet différent et qui manquait.
- **12 semaines, le moteur entier.** Écrit ci-dessous, chiffré.

Le second est le vrai. Fable l'a formulé ainsi : *« un détecteur câblé
en 8 semaines mesure l'activité, pas l'edge »* — et un moteur jugé sur
son activité produira de l'activité.

### La barre à 12 semaines, chiffrée — le blocage unanime du round 2

Les **quatre voix** ont refusé « battre le groupe témoin » comme critère :
*« un plan qui ne sait pas mesurer sa propre réussite n'est pas prêt »*
(Fable). Voici la formule, inscrite au registre **avant tout câblage**
(durcissement de Grok : c'est une précondition de transition d'état, pas
une intention).

> **Métrique** : espérance nette par trade, en R, nette du modèle de
> friction — l'unité native du projet. *Pas* le Sharpe : sur 30 trades
> intraday il est dominé par le bruit d'échantillonnage, et Gemini
> proposait « Sharpe > 1,2 à N ≥ 30 » sans que ce seuil soit dérivable.
>
> **Comparateur** : le MEILLEUR groupe témoin existant à la date de
> câblage, gelé à cette date pour que la barre ne se déplace pas sous
> les pieds du candidat.
>
> **N minimum** : 30 résolutions du détecteur, POSTÉRIEURES à sa date
> de capture (verrou temporel du §3bis).
>
> **Seuil** : la borne BASSE de l'IC bootstrap à 90 % de l'espérance du
> détecteur doit dépasser l'espérance PONCTUELLE du témoin gelé. À
> N=30, l'IC vaut environ ±0,33R — donc seule une différence large est
> détectable, et **c'est délibéré** : à ce N, une barre plus fine
> serait du bruit habillé en décision.
>
> **Règle de décision** : mécanique, calculée par script au jour 84.
> Aucun arbitrage, aucun délai de grâce. Si aucun détecteur ne passe,
> le moteur s'arrête entièrement.

**Ce que cette barre admet** : elle ne peut pas détecter un edge fin.
C'est la même limite de puissance que partout ailleurs dans ce projet
(±0,4R d'IC à n=20), et la nommer vaut mieux que promettre une
sensibilité qu'on n'a pas.

### DEUX barres, parce qu'il y a deux décisions (round 3)

Le round 3 a produit une contradiction apparente : Fable veut la barre
**plus dure** — *« la borne basse doit dépasser max(témoin gelé, 0R) ;
sans ce seuil minimum, battre un témoin perdant déclenche la bascule vers le
lecteur »* — et Grok la veut **plus détectable** — *« n=40 avec IC 80 %
pour rendre la décision détectable sans exiger un edge large »*.

Ils ne se contredisent pas : ils parlent de **deux décisions
différentes**, et la v3 les confondait sous une seule barre.

| Décision | Erreur chère | Barre |
|---|---|---|
| **Le moteur survit-il ?** | tuer un moteur qui marche | **permissive** : n ≥ 40, IC 80 %, borne basse > témoin gelé |
| **Un détecteur va-t-il au lecteur ?** | publier un détecteur perdant | **stricte** : n ≥ 30, IC 90 %, borne basse > `max(témoin gelé, 0R net de friction)` |

**Le seuil minimum manquait du côté SURVIE (Fable, round 4).** La v4 posait
le seuil minimum absolu sur la barre stricte seulement, et Fable a trouvé le
trou que ça laissait : *« un détecteur à −0,1R maintient le moteur en
vie indéfiniment »*, puisque tous nos témoins gelés sont négatifs. Un
moteur qui survit en produisant du −0,1R est un tunnel de recherche
financé à perte — exactement ce que le §4quater prétendait empêcher.

Le seuil minimum passe donc des deux côtés, et **ce qui distingue les deux
barres n'est plus la présence du seuil minimum mais l'estimateur qu'on lui
oppose** :

| Décision | n | IC | Contre le témoin gelé | Contre 0R net de friction |
|---|---|---|---|---|
| **Survie du moteur** | ≥ 40 | 80 % | borne basse > témoin | **espérance PONCTUELLE > 0R** |
| **Bascule lecteur** | ≥ 30 | 90 % | borne basse > témoin | **borne BASSE > 0R** |

La séparation tient : la survie demande que le moteur ne perde PAS
d'argent en moyenne, la publication demande qu'on soit *confiant* qu'il
en gagne. C'est la même quantité, jugée à deux niveaux de preuve —
donc un vrai gradient, pas deux seuils arbitraires.

C'est la doctrine du faux négatif appliquée à sa propre gouvernance :
là où l'erreur chère est de tuer trop tôt, on est permissif ; là où
l'erreur chère est de publier du faux, on est strict. Fable a raison sur
la seconde, Grok sur la première, et la v3 avait tort d'avoir une seule
barre pour les deux.

**Le trou que Fable a trouvé est réel et sérieux** : tous nos groupes
témoins sont actuellement négatifs. « Battre le meilleur témoin » était
donc une barre proche de zéro — un détecteur à −0,1R passait devant un
témoin à −0,3R, et partait vers le lecteur. Le seuil minimum absolu ferme ça.

### Preuve d'exécutabilité avant le premier câblage (ChatGPT)

La formule ne compte que si elle tourne. Avant tout câblage :
`analysis/engine_bar.py`, script unique et reproductible — entrées
gelées, bootstrap avec graine fixe, modèle de friction versionné,
témoin gelé **haché** — plus un dry-run sur historique qui prouve que
la barre est calculable telle qu'écrite. Un critère qu'on n'a jamais
fait tourner est un critère qu'on découvrira incalculable le jour où il
tranche.

## 7. Ce que ce plan NE FAIT PAS

- Il ne promet pas plus de détecteurs. Le dénominateur ne bouge pas
  parce qu'on a plus d'idées.
- Il ne publie rien vers le lecteur — sauf si le panel tranche pour la
  lecture (B) du §0.
- Il ne remplace pas la rotation des écoles ; il l'alimente.
- Il n'automatise pas la spécification. Transformer une idée en règles
  déterministes reste le travail difficile, et c'est délibérément le
  goulot.

## 8. Ce que le round 1 a changé, et les questions du round 2

Round 1 : **3/5, 3/5, 3/5, 3/5** — unanimité, « lançable avec des
lacunes d'exécution ». Adopté depuis :

| Objection | Voix | Réponse en v2 |
|---|---|---|
| Les anomalies de notre tape sont un forking-paths déguisé | Fable | §3bis, verrou temporel |
| Rien n'empêche mécaniquement un câblage sauvage | ChatGPT | §3ter, verrou d'état |
| Il manque les événements exogènes structurés | ChatGPT | 4ᵉ source, §4 |
| Le goulot de spécification est mal placé | Grok | ouvert à 3-4/sem, plafond déplacé au câblage |
| Le critère d'échec mesure l'activité, pas l'edge | Fable | 2 niveaux, dont la barre à 12 sem. |
| Trancher (A)/(B) soi-même | Fable | §0, tranché et assumé |
| Le coût réel est l'attention humaine, non chiffrée | 3 voix | §6bis |

Round 2 : **3/5, 3/5, 4/5, 3/5**. Une seule voix a bougé. Adopté en v3 :

| Objection | Voix | Réponse en v3 |
|---|---|---|
| « Battre le groupe témoin » n'est pas mesurable | **4/4** | §6, formule chiffrée, mécanique, avant tout câblage |
| Le verrou temporel rétrécit la fuite sans la fermer | 3/4 | §3bis, trois fermetures supplémentaires |
| 3-4 spécifications/semaine n'est validé par personne | 4/4 (aucun soutien) | ramené à 2/sem, plus stock et latence |
| Le verrou d'état est textuel, donc inopérant | Gemini | §4bis, JSON + CI |
| « Spécifiable »/« jugeable » non définis | ChatGPT | §4ter |
| (A) sans porte de sortie est un tunnel | Fable | §4quater, règle de bascule |
| La cohorte HL est survendue (3 jours d'archive) | Fable | §3, corrigé |
| Rien ne protège le brief existant | Fable | §4quater, le moteur cède |

Round 3 : **4/5, 4/5, 4/5, 3/5** — moyenne 3,75. Adopté en v4 :

| Objection | Voix | Réponse en v4 |
|---|---|---|
| Zéro valeur lecteur pendant 8-12 semaines | **4/4** aux 3 rounds | §4quinquies, ligne hebdo sans triche |
| Le budget d'attention est supposé, pas mesuré | **4/4** | §4sexies, quinzaine à 1 idée/sem |
| Aucun modèle de revenu | **4/4** | §4octies — **refus enregistré**, avec son motif |
| Les verrous risquent de paralyser le flux | 3/4 | §4septies, tout automatique + purge CI |
| Un témoin gelé perdant suffit à passer la barre | Fable | seuil minimum absolu, barre STRICTE |
| La barre n'est pas assez détectable | Grok | barre PERMISSIVE pour la survie du moteur |
| La barre n'a jamais tourné | ChatGPT | `engine_bar.py` + dry-run avant câblage |
| SOL/HYPE : 1 jour d'archive | Fable | 4 semaines minimum pour qualifier |
| La fuite humaine sur « quoi spécifier » | Fable, ChatGPT | inscrite comme limite connue |

Round 4 : **3/5, 4/5, 4,5/5, 3/5** — moyenne 3,6. Les deux voix qui
répondent explicitement à la question de la double barre la valident
(*« ce n'est pas un compromis mou, c'est la bonne séparation des
erreurs »*, ChatGPT ; *« irréprochable »*, Gemini) et aucune ne la
conteste ; ce qui reste bloquant est ailleurs. Adopté en v5 :

| Objection | Voix | Réponse en v5 |
|---|---|---|
| Le seuil minimum 0R manque du côté SURVIE — un −0,1R vit indéfiniment | Fable | §6, seuil minimum des deux côtés ; les barres se distinguent par l'ESTIMATEUR |
| La gouvernance grossit plus vite que la production | Fable (2 rounds) | §4nonies, ratio process/production + compte net de verrous inchangé |
| Le refus revenu est une esquive opérationnelle | 3/4 | §4octies, refus MAINTENU sur le prix, déclencheur pré-écrit |
| La validation croisée est décorative jusqu'en octobre | Fable | §3bis, correction : l'historique d'un autre instrument est disponible aujourd'hui pour les axes prix/structure |
| Aucune preuve d'apprentissage avant la semaine 12 | ChatGPT | §6, bilan à 4 semaines, seuil 50 % de jugeables |
| Le forking-paths se rouvre par l'ingénierie de variables | ChatGPT | §4bis, liste blanche + quota `feature-change` |
| La fuite humaine reste ouverte | Gemini, Grok | §4decies, protocole aveugle |
| Le top-3 hebdo est trop abstrait pour être lu | Fable, Grok | §4quinquies, une phrase de mécanisme + source, toujours sans niveaux |
| La file X va s'engorger de bruit | Gemini | §3, deux comptes distincts minimum |
| Trop de verrous, risque de paralysie | Grok | §4nonies, l'ordre de démontage est écrit d'avance |

**Questions du round 5 :**

1. Le seuil minimum « espérance ponctuelle > 0R » pour la survie et
   « borne basse > 0R » pour la publication est-il un vrai gradient de
   preuve, ou deux seuils arbitraires habillés ?
2. Le ratio process/production avec démontage pré-ordonné répond-il à
   « plus de verrous que de sources productives », ou n'est-ce qu'un
   onzième verrou déguisé en remède ?
3. Le déclencheur de monétisation sans prix est-il l'objet que vous
   demandiez, ou l'esquive continue-t-elle ?
4. Reste-t-il quelque chose entre cette version et 5/5 ? Si oui,
   nomme-le précisément et dis ce qu'il vaut en points. Si non,
   dis-le.

## 6bis. Le coût qui n'était pas chiffré

Trois voix sur quatre ont relevé que le vrai coût n'est pas l'API mais
**l'attention de spécification**, absente de la v1. Chiffré : ~30-45
minutes d'agent par idée spécifiée, soit ~2 h par semaine à 3-4 idées,
et ~1 h par quinzaine pour un câblage (détecteur, tests,
protocole figé avant test). Environ **3 h par semaine**, contre ~4 $/mois d'API.

Ce coût est aussi le mécanisme d'arrêt le plus probable : si la
spécification glisse, le moteur meurt d'inanition sans que personne ne
le décide. La métrique de suivi est donc le **délai capture → fiche
complète**, pas seulement le compte d'idées.

Termine par une **NOTE: x/5** et les trois améliorations qui gagnent le
plus de points.
