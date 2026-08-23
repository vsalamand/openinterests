# Question aux sièges CPO et Risk — le flux QUOTIDIEN de setups publiés
# sur X est jeté chaque jour par conception. Comment le capter sans
# corrompre la mesure ?

**Statut : QUESTION posée avant toute proposition (clause du
2026-08-15). Marqueur de version : daily-x-setups-v1.**

Vincent, 2026-08-23 : *« Les traders sur X publient tous les jours des
setups. Un setup publié un jour est périmé le lendemain. Il faut
l'utiliser quotidiennement pour alimenter les setups intraday du jour ou
du lendemain. »* La direction est donnée ; ce round décide la FORME —
surtout côté intégrité de mesure. Vincent arbitre ensuite.

## 1. Les faits

1. **La moisson X actuelle jette les setups concrets PAR CONCEPTION.**
   Sa question figée exclut « Niveaux d'entrée / stop / target isolés »
   et les « prédictions sans mécanisme » : elle n'extrait que des
   MÉCANISMES durables (« quand X → Y parce que Z »), destinés à
   devenir des détecteurs. C'est le design validé de l'idea engine
   (docs/IDEA-ENGINE.md, cinq rounds notés), et il a produit T6/T7/T8.
   Il ne couvre qu'une moitié de la définition de l'étape 1 donnée par
   Vincent le 2026-08-12 : « découverte d'idées de trade » dans un
   CYCLE QUOTIDIEN. Le flux périssable est perdu chaque jour, et il est
   irrécupérable a posteriori (X ne se rejoue pas).
2. **La contrainte d'intégrité qui empêche de câbler naïvement** : les
   cartes du produit sont « derived from the read (never
   LLM-extracted) » (SPEC-setup-card-v1, CLAUDE.md). Cette clause
   protège le pipeline du BRIEF : une carte doit être dérivée
   déterministiquement d'une lecture, jamais extraite par un LLM. Un
   setup X capté par Grok est, lui, PAR NATURE une extraction LLM d'une
   parole de trader. La question n'est pas de contourner la clause mais
   de décider quel STATUT peut avoir cet objet.
3. **La plomberie existe déjà** : journal témoin
   (data/filtered_cards.jsonl, bras + ruleset par strate), résolveur
   automatique sur bougies Binance 5m (touch, MFE/MAE, R), dédoublonnage
   et verrou temporel du vivier d'idées, registre des refus. La strate
   week-end livrée aujourd'hui montre le coût d'un bras hermétique :
   faible.
4. **Coût** : l'appel Grok mesuré à ~0,07 $ ; un appel quotidien dédié
   ≈ +1,50-2 $/mois contre le plafond de ~50 $. Le résolveur et le
   journal sont à 0 $.
5. **Doctrines qui s'appliquent** : anti-survivorship (TOUT ce qui est
   capté se journalise, gagnants et perdants — sinon on mesure la
   mémoire sélective de X) ; verrou temporel (un setup capté à 06:33
   ne peut être jugé que sur des bougies POSTÉRIEURES à sa capture) ;
   témoin ≠ prudence (à capital nul, tout tourne en parallèle, le label
   décide seulement de ce qui peut COMPTER comme preuve) ; aucun compte
   ni style privilégié (décision du 2026-08-12).

## 2. Les questions

**Au siège CPO** (mode startup, règle durcie de ce jour : jamais une
solution qui attend) :

- **Q1.** La forme : une TROISIÈME question figée quotidienne qui
  extrait les setups CONCRETS du jour (instrument, direction, niveau de
  déclenchement, invalidation, cible, horizon, auteur+URL) — ou
  enrichir l'appel quotidien existant ? Et l'heure du tir : 06:33 avec
  le run quotidien, ou plus près de l'ouverture NY (13:00) où les
  setups intraday du jour sont publiés ?
- **Q2.** La péremption : si « un setup publié un jour est périmé le
  lendemain », quelle durée de vie par défaut pour un setup capté sans
  horizon explicite — l'expiration du jour même ? 24 h ? Une durée
  déclarée par l'auteur quand elle existe ?

**Au siège Risk** (intégrité de la mesure) :

- **Q3.** Le statut de l'objet : (a) archive de capture seule, pas de
  cartes (mais alors rien ne mesure jamais si le flux X a de l'alpha —
  une capture sans lecture est un tiroir) ; (b) BRAS TÉMOIN à part
  entière : chaque setup capté devient une carte témoin dans son propre
  ruleset (`x-setups-1.0`), résolue par notre résolveur, jamais
  publiée, jamais poolée avec quoi que ce soit d'autre — le R par
  auteur et par famille de mécanisme devient mesurable dès la première
  semaine. La clause « never LLM-extracted » reste vraie du produit :
  l'objet mesuré ici n'est PAS notre lecture, c'est l'alpha de X.
  Laquelle, et sous quelles conditions ?
- **Q4.** L'anti-survivorship en pratique : capter TOUT setup
  spécifiable (pas de tri par qualité perçue), dédoublonner par
  (auteur, instrument, niveau, jour), journaliser les refus avec motif
  — le registre existant suffit-il, ou faut-il un compteur dédié ?
- **Q5.** Le risque spécifique que je vois : Grok HALLUCINE des
  niveaux — un prix inventé dans une carte témoin fabrique un R qui a
  l'air mesuré. Contre-mesures candidates : exiger l'URL du post,
  rejeter tout setup dont le niveau est à plus de X % du spot au moment
  de la capture, et recouper le niveau avec la bougie de capture.
  Suffisant ? Autre chose ?

**Aux deux sièges** : qu'est-ce que je ne vois pas ?

## 3. Hors périmètre de ce round

- Publier quoi que ce soit au lecteur (le produit brief est en shadow).
- Toute pondération par popularité ou par style de compte (refusée le
  2026-08-12, deux fois).
- La moisson MÉCANISMES existante et sa petite sœur week-end : intactes
  toutes les deux, ce flux-ci est un troisième objet.
