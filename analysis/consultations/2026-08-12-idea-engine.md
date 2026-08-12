# Moteur d'idées — générer des idées de trades intraday, quotidiennement

Plan v1, 2026-08-12, sur demande de Vincent : *« le but est de générer
des idées de trades intraday en quotidien »*. Soumis au panel pour
notation.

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

## 1. Le constat qui motive ce plan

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
| **Spécifier** en règles exécutables | attention humaine/agent | quelques-unes par semaine |
| **Câbler** un détecteur en bras témoin | nul en $, mais consomme du **N** partagé sur la tape | ~1 par quinzaine |
| **REVENDIQUER** un résultat | **1 jeton sur 4** | rare |

Les idées sont gratuites. Les **revendications** ne le sont pas. Le
moteur produit du volume en haut de l'entonnoir et laisse le
dénominateur mordre en bas — pas l'inverse.

## 3. Les sources, classées par ce qu'elles apportent d'unique

1. **X / Twitter via Grok.** Grok a un accès live à X que les autres
   voix n'ont pas. « De quoi les traders parlent AUJOURD'HUI » est une
   donnée qu'on ne possède pas et qu'on ne peut pas reconstituer. C'est
   la source la plus différenciante — et la plus bruitée.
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
> le pré-enregistrement ne protège pas contre une hypothèse née des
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
   utilisé pour la capture** (SOL, HYPE — archivés depuis le
   2026-08-11 précisément pour ce genre d'usage) avant de pouvoir être
   câblée sur l'instrument d'origine.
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

Donc trois régulateurs, chacun sur ce qu'il régule vraiment :

- **Flux : 2 spécifications/semaine pendant 6 semaines** (Grok), puis
  relecture. C'est un test de soutenabilité, pas un plafond de
  principe.
- **Stock : 10 fiches spécifiées non câblées maximum** (Gemini). Au
  plafond, la moisson quotidienne **s'interrompt automatiquement** —
  accumuler des idées qu'on ne câblera pas est du gaspillage
  d'attention déguisé en productivité.
- **Latence : capture → fiche complète ≤ 7 jours** (ChatGPT), suivie
  comme métrique et non comme règle. Une idée qui dort trois semaines
  avant spécification est une idée qu'on ne spécifiera jamais.

**Par quinzaine** — le câblage. La spécification devient un détecteur en
bras témoin, avec sa ligne au dénominateur partagé. C'est ici que la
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
- **12 semaines, le moteur entier.** Écrit ci-dessous, chiffré.

Le second est le vrai. Fable l'a formulé ainsi : *« un détecteur câblé
en 8 semaines mesure l'activité, pas l'edge »* — et un moteur jugé sur
son activité produira de l'activité.

### La barre à 12 semaines, chiffrée — le blocage unanime du round 2

Les **quatre voix** ont refusé « battre le bras témoin » comme critère :
*« un plan qui ne sait pas mesurer sa propre réussite n'est pas prêt »*
(Fable). Voici la formule, inscrite au registre **avant tout câblage**
(durcissement de Grok : c'est une précondition de transition d'état, pas
une intention).

> **Métrique** : espérance nette par trade, en R, nette du modèle de
> friction — l'unité native du projet. *Pas* le Sharpe : sur 30 trades
> intraday il est dominé par le bruit d'échantillonnage, et Gemini
> proposait « Sharpe > 1,2 à N ≥ 30 » sans que ce seuil soit dérivable.
>
> **Comparateur** : le MEILLEUR bras témoin existant à la date de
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
| « Battre le bras témoin » n'est pas mesurable | **4/4** | §6, formule chiffrée, mécanique, avant tout câblage |
| Le verrou temporel rétrécit la fuite sans la fermer | 3/4 | §3bis, trois fermetures supplémentaires |
| 3-4 spécifications/semaine n'est validé par personne | 4/4 (aucun soutien) | ramené à 2/sem, plus stock et latence |
| Le verrou d'état est textuel, donc inopérant | Gemini | §4bis, JSON + CI |
| « Spécifiable »/« jugeable » non définis | ChatGPT | §4ter |
| (A) sans porte de sortie est un tunnel | Fable | §4quater, règle de bascule |
| La cohorte HL est survendue (3 jours d'archive) | Fable | §3, corrigé |
| Rien ne protège le brief existant | Fable | §4quater, le moteur cède |

**Questions du round 3 :**

1. La formule de la barre à 12 semaines est-elle falsifiable et
   calculable telle qu'écrite ? Où triche-t-elle encore ?
2. Les trois fermetures du §3bis suffisent-elles, ou reste-t-il un
   canal par lequel la tape informe ce qu'on câble ?
3. Trois régulateurs de débit (flux, stock, latence) : est-ce de la
   rigueur ou de l'accumulation d'amendements ?
4. Que reste-t-il, précisément, entre cette version et 5/5 ?

## 6bis. Le coût qui n'était pas chiffré

Trois voix sur quatre ont relevé que le vrai coût n'est pas l'API mais
**l'attention de spécification**, absente de la v1. Chiffré : ~30-45
minutes d'agent par idée spécifiée, soit ~2 h par semaine à 3-4 idées,
et ~1 h par quinzaine pour un câblage (détecteur, tests,
pré-enregistrement). Environ **3 h par semaine**, contre ~4 $/mois d'API.

Ce coût est aussi le mécanisme d'arrêt le plus probable : si la
spécification glisse, le moteur meurt d'inanition sans que personne ne
le décide. La métrique de suivi est donc le **délai capture → fiche
complète**, pas seulement le compte d'idées.

Termine par une **NOTE: x/5** et les trois améliorations qui gagnent le
plus de points.
