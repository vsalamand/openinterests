# Moteur d'idées — générer des idées de trades intraday, quotidiennement

Plan v1, 2026-08-12, sur demande de Vincent : *« le but est de générer
des idées de trades intraday en quotidien »*. Soumis au panel pour
notation.

## 0. L'ambiguïté qu'il faut trancher avant tout

« Générer des idées de trades intraday en quotidien » a deux lectures
qui donnent deux produits différents :

- **(A) Entrée de recherche** — un flux quotidien d'HYPOTHÈSES à
  spécifier, tester, et faire mourir. Le lecteur ne les lit pas ; elles
  alimentent la machine.
- **(B) Sortie produit** — des IDÉES DE TRADE quotidiennes que Vincent
  lit le matin, comme le brief.

Ce plan est écrit pour **(A)** parce que c'est le fil de tout le
travail récent — le problème du système est qu'il ne trouve aucun setup,
pas qu'il n'en affiche pas assez. Mais si la vraie demande est (B), la
quasi-totalité de ce document est à jeter. **Le panel doit trancher.**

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

**Hebdomadaire** — la spécification. Les idées du pool sont triées
(nouveauté vs déjà couvert par la carte des écoles, spécifiabilité avec
nos données, mécanisme causal ou folklore) et **une seule** est écrite
en règles exécutables.

**Par quinzaine** — le câblage. La spécification devient un détecteur en
bras témoin, avec sa ligne au dénominateur partagé.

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

**Le critère d'échec, pré-écrit** : si après 8 semaines aucune idée
captée n'a produit un détecteur câblé, le moteur est un générateur de
bruit et il s'arrête. La moisson d'anomalies ($0) survit ; la moisson X
(payante) meurt en premier.

## 7. Ce que ce plan NE FAIT PAS

- Il ne promet pas plus de détecteurs. Le dénominateur ne bouge pas
  parce qu'on a plus d'idées.
- Il ne publie rien vers le lecteur — sauf si le panel tranche pour la
  lecture (B) du §0.
- Il ne remplace pas la rotation des écoles ; il l'alimente.
- Il n'automatise pas la spécification. Transformer une idée en règles
  déterministes reste le travail difficile, et c'est délibérément le
  goulot.

## 8. Les questions au panel

1. **§0 : (A) entrée de recherche ou (B) sortie produit ?** Tranche, et
   dis ce que ça change.
2. La résolution de la tension au §2 tient-elle, ou est-ce un
   déguisement de la contradiction qui a coulé le plan à 2/5 ?
3. Les quatre sources : laquelle couperais-tu, et laquelle manque ?
4. Le goulot est la SPÉCIFICATION (une idée par semaine). Est-ce le bon
   goulot, ou faut-il l'ouvrir ?
5. Le critère d'échec à 8 semaines est-il assez mordant ?

Termine par une **NOTE: x/5** et les trois améliorations qui gagnent le
plus de points.
