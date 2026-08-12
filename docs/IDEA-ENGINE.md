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
   les plus rentables toutes les 15 minutes depuis le 2026-08-09. Ce
   qu'ils font est une source d'idées *observée*, pas déclarative : une
   entrée synchronisée de trois comptes rentables sur un niveau est une
   hypothèse en soi.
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

**Hebdomadaire** — la spécification, **3 à 4 idées, pas une**. Le
désaccord du round 1 (ChatGPT voulait garder 1/semaine, Grok ouvrir à
3-4) se résout en séparant deux choses que la v1 confondait :
spécifier est **gratuit** — une fiche complète qui dort dans le pool ne
consomme rien —, alors que **câbler** consomme du N partagé sur la
tape. Le goulot doit donc être au CÂBLAGE, pas à la spécification. On
ouvre l'un et on tient l'autre.

**Par quinzaine** — le câblage. La spécification devient un détecteur en
bras témoin, avec sa ligne au dénominateur partagé. C'est ici que la
cadence est plafonnée, et nulle part ailleurs.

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
- **12 semaines, le moteur entier.** Au moins un détecteur issu du
  moteur doit **battre le bras témoin existant** sur sa métrique
  pré-enregistrée. Sinon tout s'arrête, pas seulement Grok.

Le second est le vrai. Fable l'a formulé ainsi : *« un détecteur câblé
en 8 semaines mesure l'activité, pas l'edge »* — et un moteur jugé sur
son activité produira de l'activité.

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

**Questions du round 2 :**

1. Le verrou temporel (§3bis) ferme-t-il vraiment la faille du
   forking-paths, ou déplace-t-il seulement le problème ?
2. Ouvrir la spécification à 3-4/semaine tout en tenant le câblage à
   une par quinzaine : est-ce la bonne place pour le goulot ?
3. La barre à 12 semaines (« battre le bras témoin existant ») est-elle
   mesurable telle quelle, ou faut-il en préciser la métrique ?
4. Que reste-t-il entre cette version et un 5/5 ?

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
