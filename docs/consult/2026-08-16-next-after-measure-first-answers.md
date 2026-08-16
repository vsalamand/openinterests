# Réponses — 2026-08-16-next-after-measure-first.md

Lentille : Comex multi-IA, 4 voix sur 4. Contexte soumis : 120 lignes,
sha256 `d560ff1696999777`, head effectif `b6b2474`. Notes : claude 3/5,
gemini 2,5/5, grok 4/5 (plan a) · 2/5 (plan b) · 1/5 (plan c), chatgpt
sans note chiffrée.

**Provenance de la trace** : ce round a tourné sur le canal v2, qui
effaçait la sortie brute après lecture — la trace de référence est donc
le log du run GitHub Actions `31947977742` (job `95166920851`, tir du
2026-08-16T12:46Z), horodaté ligne à ligne, et cette copie en est la
transcription. Le gate QA a bloqué ce défaut le jour même : depuis, le
canal v3 (`deploy/consult_probe.sh`) CONSERVE la sortie brute datée et
hashée dans `data/consult/` sur le VPS, et le fichier -answers.md des
rounds futurs cite ce hash.

**Convergence des quatre voix** : (c) est rejeté par tous ; le fait
alarmant n'est pas les trois étapes muettes mais **la sélection à zéro
carte contre 8 requises par côté** — le cadrage « instrumenter vs
grossir vs attendre » ratait ce point comme « débit » ratait « lecture »
au round précédent. Ordre convergé : (a) minimal recentré sur la
sélection d'abord (journaliser la raison de rejet de chaque carte
candidate — lecture pure), le hardening CTO avant tout ajout
d'instrument, la stratification par version de ruleset obligatoire, et
`perp_cvd` inversé au registre comme hypothèse pré-enregistrée, rien
d'autre.

## claude [claude-fable-5] — NOTE: 3/5

> Cadrage honnête, mesure réparée, mais le trilemme (a)/(b)/(c) est un
> faux découpage et le coût du shadow zéro n'est chiffré nulle part.

- **CEO** — Le cadrage rate probablement le vrai problème comme
  « débit » ratait « lecture » : le résultat le plus alarmant n'est pas
  les 3 étapes muettes, c'est **la sélection à 0 carte contre 8
  requises** — sans elle, ni sortie de shadow ni verdict, quel que soit
  l'ordre choisi.
- **CPO** — Ordre : (a-minimal sur l'étape 4) → (b) → jamais (c) pur.
  Coût de l'attente non chiffré : chaque semaine de shadow zéro est une
  semaine **sèche** pour la cohorte lecteur (N≥40 gelé) — (c) repousse
  le verdict produit d'autant, ce que le document tait. Condition de
  sortie : ≥8 cartes sélectionnées/côté + une lecture `select_verdict`
  complète.
- **Risk** — Stratifier par version de ruleset est **obligatoire**, le
  tampon ne suffit pas : la persistance 3-dimanches comparerait deux
  populations si (b) démarre entre-temps. MFE/MAE alternatif = lecture
  légitime SI géométries pré-enregistrées avant recalcul, sinon
  reparamétrage déguisé. `perp_cvd` inversé : registre + hypothèse
  pré-enregistrée, jugée sur cartes futures uniquement — rien d'autre.
- **CTO** — Avant le premier instrument : instrumenter le résolveur
  (chevauchement de fills corrélés) et le test d'indépendance de
  `LINK_MIN_N` ; les quotas API peuvent attendre le symptôme. (a) est
  constructible en lectures pures pour les étapes 3 et 6 ; le lien
  idée→carte exige une nouvelle persistance — le document ne le
  distingue pas, c'est de la dette cachée.
- **CRO** — Rien n'est vendable pendant le shadow ; l'actif monétisable
  (cohorte lecteur vs contrôle 2R) est précisément celui qui est gelé.
  Priorité économique alignée sur le déblocage de la sélection.
- **CDO** — La lecture dominicale scellée est lisible et bien formée ;
  mais un brief avec 3 étapes muettes sur 7 n'est pas montrable à un
  lecteur payant.
- **CFO** — 0 $ de shadow contre 50 $/mois : trivialement tenable. Le
  vrai coût est temporel, pas API — le document confond les deux.

**Les 3 améliorations qui gagneraient le plus de points :**
1. **Recadrer le chantier n°1 sur la sélection à zéro** : journaliser
   la raison de rejet de chaque carte candidate (lecture pure sur
   journaux existants), diagnostiquer avant d'instrumenter les étapes
   2/3 ou de grossir.
2. **Chiffrer le shadow zéro** : semaines de N gelé sur la cohorte
   lecteur, et proposer à Vincent un shadow partiel (génération de
   cartes réactivée, judge/panels coupés) avec son coût mensuel.
3. **Pré-enregistrer maintenant** au registre : hypothèse `perp_cvd`
   inversé, stratification par version de ruleset, et les géométries
   MFE/MAE — avant tout ajout d'instrument, sinon toute lecture future
   est contestable.

## chatgpt

**Ordre recommandé : (a) → (b) → (c) en arrière-plan (attente
minimale).** Raison simple : aujourd'hui le goulet n'est pas « trop peu
de cartes » mais « trop peu de cartes *comparables* parce que 3/7
étapes n'émettent aucune mesure, et la sélection est à 0 ».
Instrumenter (a) transforme chaque jour de data en apprentissage ; (b)
avant (a) amplifie surtout le bruit + les risques d'indépendance ; (c)
seul maximise le temps mort.

- **CEO** — Le bon cadrage n'est pas « instrumenter vs grossir vs
  attendre » mais **« rendre la chaîne attribuable bout-à-bout »** :
  idée→catégorie→plan→sélection. Tant que ces liens sont muets, grossir
  N ne rapproche pas du verdict.
- **CPO** — 1) Coût d'attendre (c) : si un verdict lisible arrive en
  1-2 semaines *à débit constant*, l'attente coûte ~1-2 cycles hebdo
  sans gain d'information sur 3 étapes, et retarde mécaniquement la
  sortie de shadow. 2) Pour « sélection mesurée proprement » il manque
  concrètement : un **taux de sélection non nul** (atteindre 8/side) OU
  une mesure expliquant les « 0 sélection » ; un **journal de raisons
  de non-sélection** (par carte candidate) ; un **lien plan→sélection**
  (quelle géométrie a été retenue, sinon sélection = boîte noire).
- **CTO** — 3) Avant d'ajouter 1 instrument : (i) chevauchement/
  corrélation de fills au résolveur, (ii) compteur d'appels API par
  source + alerte budget, (iii) métrique d'indépendance effective
  (clusters par événement). Le reste peut attendre symptôme. 4) (a)
  **oui sans nouveau démon** : lectures pures sur `jsonl` existants +
  job batch ; seule exigence : sorties écrites comme artefacts scellés
  (hash) comme stage7.
- **Risk** — 5) Le bump versionné **ne suffit pas** si la population
  change : stratifier (univers/famille/instrument + version) et
  n'agréger qu'à population constante pour la persistance. 6) MFE/MAE :
  légitime si **catalogue de géométries pré-enregistré** (petit, figé),
  évalué sans choix adaptatif par carte — la ligne : **pas
  d'optimisation conditionnelle sur la carte**. 7) `perp_cvd` inversé :
  registre + hypothèse falsifiable gelée, rien avant n lisible.
- **CRO** — Le plus court chemin vers valeur lisible : expliquer les
  0 sélection + plans mesurés.
- **CDO** — Rendre les trois étapes muettes **visibles en 1 écran**
  (« où ça meurt, pourquoi, quel impact R »).
- **CFO** — (a) quasi gratuit (batch sur logs). (b) fait exploser les
  coûts cachés. Donc **a d'abord**.

**3 améliorations actionnables :**
1. Journal « candidate → (reason dropped) » à l'étape 4 pour expliquer
   0 sélection, + compteur par raison.
2. Mesure étape 3 : 3-5 géométries pré-enregistrées via MFE/MAE sur
   fills existants, sorties scellées.
3. Stratification population : tag univers/version/instrument partout ;
   persistance calculée par strates stables avant agrégation.

## gemini — NOTE: 2,5/5

- **CEO** — Le cadrage est à côté : instrumenter l'amont (a) alors que
  l'étape 4 est bloquée à 0 sélection est une dérive analytique qui
  masque l'absence de produit livrable.
- **CPO** — L'option (c) coûte 14 jours de runway pour un résultat net
  nul sur le goulot (N_sélection = 0) ; le shadow ne sera débloqué
  qu'en traitant la sélection.
- **Risk** — `perp_cvd` inversé consigné au registre sans modification
  de code ; le recalcul MFE/MAE est une lecture légitime uniquement si
  les paramètres d'entrée demeurent strictement figés.
- **CTO** — Défaillance critique : le résolveur et le contrôle
  d'indépendance de `LINK_MIN_N` casseront en silence dès la montée en
  charge (b) si les garde-fous de collision ne sont pas codés au
  préalable.
- **CRO** — Valeur monétisable nulle tant que la chaîne stagne à zéro
  carte sélectionnée.
- **CDO** — Masquer l'étape 4 crée une rupture complète dans l'histoire
  de performance.
- **CFO** — 0 $/mois tenable, mais gaspillage indirect par
  immobilisation du temps sur des étapes non critiques.

**3 priorités :** (1) débloquer l'étape 4 en priorité absolue —
ajuster les critères d'éligibilité pour atteindre N ≥ 8/côté [NOTE
agent : un niveau de seuil est l'arbitrage de Vincent, jamais celui du
comex — la clause du 2026-08-12 s'applique] ; (2) hardening CTO avant
tout scaling ; (3) encadrer MFE/MAE par protocole figé, interdisant
toute réinjection automatique de seuils.

## grok — plan (a) 4/5 · plan (b) 2/5 · plan (c) 1/5

**(a) 4/5** — CPO : réduit le temps-jusqu'à-sélection-mesurée de 3-5
semaines ; coût < 4 j.homme. CTO : faisable sur journaux existants,
zéro nouvelle persistance ; vérifier le résolveur sur recalculs.
Améliorations : spécifier « lecture descriptive » vs reparamétrage au
registre avant tout recalcul ; test n≥8 par axe sur catégorisation ;
journaliser les refus de sélection comme métrique bloquante.

**(b) 2/5** — Risk : tampon ruleset insuffisant, lectures dominicales
non comparables sans stratification. CTO : résolveur et quotas
instrumentés avant le premier nouvel instrument. CFO : +50-80 $/mois
pour zéro retour tant que 0 sélection. Amélioration : conditionner tout
ajout à 8 sélections minimum.

**(c) 1/5** — CPO : 3-6 semaines de plus avant verdict, shadow gelé.
Améliorations : date butoir 2026-09-01 avec critère « 3 sélections » ;
`perp_cvd` au registre dès maintenant ; revenir à (a) si N stagne deux
dimanches de suite.

---

4/4 voices answered.
