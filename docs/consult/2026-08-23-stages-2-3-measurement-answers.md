# Réponses du comex — `stages-2-3-v1` (2026-08-23)

Round tiré le 2026-08-23 à 20:36 UTC sur `main` à `d0107b9`.
**4/4 voix ont répondu.** Contexte soumis : 102 lignes, sha256
`e1e7b2110d43d308`. Trace brute conservée sur le VPS :
`data/consult/2026-08-23-stages-2-3-measurement-20260823T203653Z.out`,
sha256 `f36786c68c0d9162`.

Notes : ChatGPT **4/5** · Claude (Fable) **3/5** · Gemini **3/5** ·
Grok **2/5**.

Réserve de forme : le round a tourné sous la lentille `comex` (sept
sièges), pas comme un questionnaire Q1-Q4. Seul Claude a étiqueté ses
réponses par question ; pour les trois autres, la correspondance
ci-dessous est une lecture des lignes Risk/CPO/CEO, les phrases sont
verbatim.

## Ce sur quoi les quatre convergent

**1. Plancher à N ≥ 30 résolutions par famille.** Unanime, le MÊME
chiffre, énoncé indépendamment par les quatre voix. Claude « plancher
n≥30 résolutions/famille » · ChatGPT « N_min par famille (ex: 30 cartes
résolues) » · Gemini « Plancher Étape 2 à N≥30 » · Grok « plancher
N=30 ».

**2. UNE seule géométrie alternative, pré-enregistrée AVANT toute
lecture, émise en bras témoin parallèle dès aujourd'hui.** (ChatGPT
seul tolère un ensemble borné de 2.) « Tout balayage multi-paramètres
est interdit » (Claude) · « Pas de balayage » (ChatGPT) · « Le sweep
MFE/MAE rétroactif est du reparamétrage interdit » (Gemini) · « sans
toucher au passé » (Grok).

**3. Sous le plancher, la cellule affiche un état NON LISIBLE avec son
n** — jamais un chiffre bruité. « non lisible (n=X) » (Claude) ·
« mesurable, mais non décisionnel (N<30) » (ChatGPT) · « afficher
"N < 30" ou "Non mesuré" » (Gemini).

**4. La priorité n'est NI l'une NI l'autre étape : c'est de réparer la
sélection qui détruit déjà de la valeur.** 3 voix sur 4, et elles
ajoutent toutes que la lecture d'étape 2 tourne EN PARALLÈLE, pas à la
place. Claude : « la priorité R/heure est de neutraliser
`spot_premium` (−0,706) et `funding` (−0,485) **aujourd'hui** — chaque
jour d'attente coûte −0,247R par trade émis, chiffré et courant. La
lecture famille (1 jour, rétroactive) se fait en parallèle, pas à la
place. » ChatGPT : « Priorité anti-saignement: geler/retirer
immédiatement les axes de sélection prouvés nuisibles ». Gemini :
« Stopper le saignement en sélection (Aujourd'hui) ».

**5. Coût marginal ≈ 0 $** (données déjà capturées, calcul hors ligne).
Le vrai coût est le −0,247R non réparé. CFO Claude : « La seule ligne
rouge du P&L est le −0,247R non réparé. »

**6. L'étape 2 est rétroactive et bon marché** — de ~1 h (Gemini, sur
les 864 lignes du journal) à ~1 jour (Claude).

**7. L'étape 3 se scinde en deux couches** (3 voix sur 4) : une couche
DESCRIPTIVE (rejeu sur MFE/MAE, sous protocole figé) et une couche
DÉCISIONNELLE, qui elle exige la causalité — donc le bras témoin vivant.

## Les divergences — ce qui reste à arbitrer

**D1 — Fusionner les familles qui n'atteindront jamais le plancher ?**
C'est la divergence la plus nette du round.
- Claude, catégorique NON : « **jamais de fusion post-hoc, c'est du
  p-hacking déguisé** ».
- ChatGPT, OUI avec un seau nommé : « autoriser **merge** en
  "Autres/rare" pour éviter du bruit "décisionnel" ».
- Grok, OUI comme règle : « règle « fusion ou abandon » ».
- Gemini se contredit dans la même réponse : siège Risk « (sinon
  agrégation) » contre action n°2 « sans fusion artificielle ».

**Ce qu'aucune voix n'a distingué, et qui dissout peut-être le
désaccord** : fusionner pour une DÉCISION (interdit — c'est bien du
p-hacking) n'est pas fusionner pour une LIGNE D'AFFICHAGE (inoffensif,
c'est de la lisibilité). Les deux camps ne parlent pas du même objet.

**D2 — Le rejeu rétroactif est-il acceptable du tout ?** Permis par 2,
restreint par 1, refusé par 1.
- ChatGPT, le plus permissif et le plus précis : descriptif acceptable
  « **avec un protocole figé** avant calcul », plus « Idéal: split
  temporel (train jusqu'à T-14j, test sur 14j) même si imparfait » et
  « publier aussi le résultat négatif ».
- Claude accepte le descriptif mais pose une barrière à l'adoption :
  « **validation hors échantillon obligatoire avant toute adoption** ».
- Gemini, le plus dur : « Le sweep MFE/MAE rétroactif **est du
  reparamétrage interdit** », et « sans modifier l'historique MFE/MAE ».
- Grok exclut le passé : « **sans toucher au passé** ».

Le dénominateur commun que les quatre accepteraient : **pré-
enregistrement d'une alternative unique + protocole figé avant que le
chiffre ne soit calculé.**

**D3 — Quelle décision un R par famille change-t-il ?** Trois réponses
incompatibles.
- Claude nomme une règle exécutable : « **couper une famille sous
  −0,3R à n≥30**, réallouer l'attention détecteur ».
- ChatGPT nomme la FORME mais pas le niveau : « une décision explicite
  (merge/cut) quand un delta vs baseline est négatif avec IC » — un
  delta contre référence, pas un seuil de R absolu. Règle différente.
- Gemini inverse le signe de la question : « **Identifier au moins 1
  famille à R positif constant** … est le seul levier de
  monétisation » — la valeur est de trouver un survivant, pas de couper
  des perdants.
- Grok : « valeur réelle non quantifiée ».

**D4 — L'ordre, et la dissidence de Grok.** Grok est la seule voix dont
le ticket n°1 est le script d'étape 2 et non la neutralisation des axes
nuisibles ; elle ne mentionne jamais `spot_premium` ni `funding`. Elle
est aussi la seule à accepter un délai — « **sortie dans 48 h** » —
contre « aujourd'hui / ce soir » chez les trois autres. Sous la clause
anti-attente du 2026-08-23, c'est le point faible de la voix qui a
justement le plus sanctionné la temporisation.

**Unique à Gemini, ni soutenu ni réfuté par les autres** : « Désactiver
**ou inverser** immédiatement les filtres toxiques ». Inverser un axe
mesuré nuisible est une affirmation plus forte que le désactiver.

## Les modes de défaillance silencieuse — additifs, pas concurrents

Trois voix, trois risques différents, aucun recouvrement. Tous les
trois sont à fermer.

- **Claude** — l'ordre des touches intrabar : « si cible et stop sont
  touchés dans la même bougie, un remplissage optimiste refabrique le
  lookahead qui a déjà brûlé +0,50R. Documenter la convention (pire cas
  d'abord) avant de rejouer. » Seul risque rattaché à un incident réel
  de ce projet.
- **ChatGPT** — « mismatch d'ID carte entre journal intraday et
  resolver, et biais de survivant si seules cartes "résolues" ont
  MFE/MAE. Il faut une lecture déterministe, reproductible, avec hash du
  dataset + version du script. »
- **Gemini** — « déporter l'analyse rétroactive dans un script
  `scripts/backtest_families.py` sans surcharger le resolveur
  `resolver.py` en prod. »

## Ce que le round a corrigé dans le cadrage de la question

Le document demandait « laquelle des deux étapes rapporte le plus vite
du R ». Trois voix ont répondu **aucune des deux**, et le CEO de Claude
l'a dit sans détour : « un cycle COMEX est consommé pour valider
l'évident : quand une étape mesurée détruit −0,247R/trade, elle prime
sur deux étapes non mesurées. **Décider, pas consulter.** »

C'est la réponse à une question que le document ne posait pas — exactement
ce que la clause du 2026-08-15 attend d'un siège.
