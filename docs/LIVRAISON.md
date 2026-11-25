# Livraison — le contrat

*Réforme du modèle opérationnel, décision Vincent 2026-09-21, après la
revue CTO du même jour. Ce fichier est la source autoritative du système de
livraison : ce que la CI exige, ce qui se merge seul, ce qui attend Vincent,
et le standard de performance qui juge le tout. Il REMPLACE le contrat du
2026-09-08 (briefs de tranche, plafonds de découpage, scellement, clôture
mécanique, artefact de mutations lié à chaque PR) ; l'ancien texte reste
lisible par `git log -p docs/LIVRAISON.md`.*

**Le principe.** Le produit est une machine de trading qui apprend sur du
capital réel. La preuve est proportionnée au risque économique du
changement, jamais au nombre de fichiers, de tests ou de documents. Une
protection doit coûter moins que le sinistre qu'elle évite. La certification
exhaustive se place aux gates de capital, pas à chaque commit. Aucun
mécanisme n'est conservé parce qu'il existe déjà.

## Trois niveaux de risque, trois niveaux de preuve

| niveau | exemples | preuve exigée avant merge | preuve exigée avant usage réel |
|---|---|---|---|
| **sans capital** — hors ligne, outillage, documents, stratégie en paper | runner, scripts, docs, tests, un correctif du noyau prouvé sur doublures | les tests qui tombent si on retire le changement ; la voie CI qui s'applique, verte ; une PR qui dit résultat, risque et preuve | rien de plus |
| **testnet** — le code qu'une campagne testnet exécute | sonde, transport, lecteur final, canary sur testnet | idem, plus les mutations ciblées du défaut tuées (`scripts/mutate_execution.py --check` et les tests nommés), plus le SHA exact poussé sur GitHub | GO de Vincent au checkpoint ; aucune campagne exhaustive, aucune revue indépendante |
| **capital réel** — ce qui engage ou protège de l'argent | protections de capital, clé, mainnet, sorties reduce-only, retrait, hausse de capital | idem niveau testnet | une campagne complète de mutations sur le SHA candidat (rapport `docs/machine/MUTATION-EXECUTION.json`) ; revue indépendante du SHA ; GO explicite de Vincent ; checkpoint |

**Ce que la campagne complète de mutations est désormais** : un rapport
produit à trois moments — avant le premier capital réel, avant une hausse
matérielle de capital, après une modification des protections de capital et
avant leur usage réel. Elle ne conditionne aucune PR. Le rapport nomme le
SHA mesuré ; il se lit au gate, sur le SHA candidat.

**Ce qui ne s'accélère jamais** : une protection de clé, de capital, de
mainnet ou de position réelle ne se relâche pas pour gagner du temps. Le
mainnet exige un consentement explicite dans le code (`i_know_this_is_real`),
une clé d'agent qualifiée qui n'est jamais la clé maître, et les plafonds du
contrat de capital. Ces protections restent testées dans la voie ordinaire ;
les retirer d'un test est un STOP.

**Ce que vaut une preuve** (décision Vincent 2026-11-08 ; validation technique, à
chaque niveau) :
- **Le contre-cas exact.** Chaque garantie matérielle annoncée se prouve sur
  son contre-cas précis — ancien onglet, réponse retardée, annulation refusée,
  remplissage inattendu — ; un test voisin ou une suite verte ne suffit pas.
  Une objection reçue est reproduite telle qu'elle est décrite avant d'être
  dite fermée.
- **Un test qui échoue sans la correction**, et qui passe avec elle.
- **Le résultat observable, pas l'appel.** Le succès s'établit sur l'état relu
  — le carnet de l'exchange, l'état enregistré, le fichier écrit, l'écran —,
  jamais sur une commande lancée ou une demande envoyée.
- **La garantie, pas l'exemple** (Vincent 2026-11-08). Avant de présenter,
  chaque garantie annoncée est confrontée aux échecs, aux opérations
  partielles, aux changements d'état pendant l'action et à ses propres
  replis ; un repli qui laisse moins de protection ou un autre contrat
  qu'annoncé se corrige ou se présente comme un changement matériel ; les
  conclusions ne disent pas plus que les preuves. Méthode : skill
  `verification-contradictoire`, proportionnée au risque.

## Le chemin ordinaire

```
branche → commits → PR (résultat · risque · preuve) → CI verte → merge
```

- **Une PR dit trois choses** dans sa description : le résultat exécutable,
  le niveau de risque (sans capital, testnet, capital réel), la preuve (les
  tests nommés qui tombent sans le changement ; pour le testnet, les
  mutations ciblées). Pas de brief, pas d'en-tête à valider, pas de contrôle
  de forme.
- **La CI ordinaire vise moins de cinq minutes** (`.github/workflows/
  tests.yml`) : elle se déclenche sur chaque PR, quelle que soit sa base, et
  à la main (`workflow_dispatch`), jamais sur un push nu — pousser sécurise,
  ne teste pas. Ses deux jobs, `tests` et `journeys`, décident chacun leur
  voie sur les chemins du diff contre la base de la PR :
  - **voie documentaire** — chaque chemin est sous `docs/`, sous `memory/`
    ou un `.md` à la racine : aucun test, les deux jobs sont verts ;
  - **voie rapide** (job `tests`), pour tout autre diff : la suite sans
    rendu (`-m "not sdk_contract and not render"`, sur deux processus),
    puis le contrat de forme du SDK dans son environnement exact — seize
    tests nommés, dont aucun ne peut être sauté. **Les tests lourds**
    (marque `heavy`, décision Vincent 2026-11-18 : la reprise et la
    frontière des campagnes de mutations, la passe des faits de Markets
    simulée) n'y tournent que si la PR touche leur périmètre, nommé dans
    `tests.yml` et vérifié par `tests/test_ci_heavy_lane.py` ; une relance
    à la main les joue toujours, sauf en voie documentaire, qui ne joue
    aucun test ;
  - **parcours navigateur** (job `journeys`), sur ce même diff non
    documentaire, à côté de la voie rapide et jamais à sa place : les tests
    marqués `journey` dans un vrai Chromium ; un parcours sauté est un
    échec.

  La protection de `main` (ruleset « Merga ») n'exige que le check `tests` ;
  la CI verte qu'exige « Merger » compte les deux jobs. La validation
  historique est partie avec le moteur de recherche d'edge le 2026-11-09
  (décision Vincent). Aucun legacy par défaut.
- **La voie nocturne, sur `main`** (`.github/workflows/browser-nightly.yml`,
  décision Vincent 2026-11-15) : chaque nuit à 02:40 UTC et à la demande,
  tous les tests qui pilotent un navigateur (`-m browser`, marque posée par
  `tests/conftest.py`, contrat du SDK exclu), environ 13 à 15 minutes. Elle
  ne juge aucune PR et ne conditionne aucun merge ; GitHub signale un échec
  au propriétaire du dépôt. Un test sauté y est un échec ; un échec connu se
  nomme un à un dans son test (`xfail(strict=True)`), jamais par une
  exclusion large. Son job `heavy` joue chaque nuit tous les tests lourds
  (`-m heavy`) ; un test lourd sauté y est aussi un échec. Les preuves
  exigées avant du capital réel ne changent pas : la campagne complète de
  mutations tourne sur la machine de développement à chaque porte de capital.
- **Un cycle correctif ordinaire par PR.** Un second rouge de la même cause
  est un arrêt : on rapporte, on ne force pas.
- **Le contrôle qualité par modèle est un outil à la demande**
  (`.github/workflows/qa.yml`, lancé à la main sur un SHA) : utile sur un
  diff qu'on n'arrive pas à relire seul, jamais un check requis. Un BLOCK
  est un avis à lire. Les autres revues suivent « La chaîne de qualité ».
- **Les documents seuls** empruntent la voie documentaire : ils ne
  déclenchent pas la suite comportementale.

## Ce qui reste protégé par empreinte

Le **contrat de capital**, `docs/CONTRAT-CAPITAL.md` (révision R7,
ratifiée par Vincent : pour chaque utilisateur de la bêta, la clé d'agent
née et gardée dans son navigateur, le consentement Mainnet, chaque ordre
décidé, confirmé et signé par l'utilisateur, aucun automatisme ; le dépôt et
le retrait ses gestes ; les paramètres économiques à son Profil, dont le
drawdown toléré, la taille au minimum de trois ou au risque forcé sous la
perte maximum, un trade manuel jamais bloqué par un Profil incomplet ni par
une volatilité illisible, le levier au plus le maximum de l'actif sur
Hyperliquid, sans aucun montant), seul. Son empreinte en vigueur :

```
sha256 ef59386ec686309170047b62df0fd9d681ab81ccf6efa5a647914836cd7ae3ad
```

Toute modification du contrat de capital, de la clé ou du mainnet est une
révision hashée décidée par Vincent, et une PR qui les touche attend sa
ratification.

Ce que le produit n'utilise plus est de l'histoire (décision Vincent
2026-11-09) : la recherche d'edge (roadmaps V5, protocoles d'expérience,
`PREREGISTRATIONS.jsonl`, `FREEZE.json`), **Machine**, son ancien produit
(`MACHINE-V2.md`, ses preuves, ses briefs) et les chantiers abandonnés sont
rangés sous `docs/history/`, ne sont plus gelés et ne sont plus des
exclusions de merge ; Git garde chaque version. L'invariant 10/19 protégeait des résultats
d'expérience contre la réoptimisation ; aucune expérience n'est ouverte.

## Merger

Une PR se merge seule quand tout ceci tient : la CI est verte sur sa tête ;
elle n'est pas un brouillon ; aucune étiquette `stop` ni `checkpoint` n'est
posée ; son merge n'exécute aucune action externe (ni Telegram réel, ni
testnet, ni exchange, ni clé, ni VPS opérationnel, ni capital) ; elle ne
touche aucune exclusion ci-dessous. Sinon : livrer, rapporter la tête exacte
et ses preuves, attendre la ratification unique de Vincent, puis merger
mécaniquement.

**L'agent est responsable de l'intégration jusqu'au résultat livré**
(règle permanente de Vincent, 2026-11-09). Il ne propose jamais à Vincent
de merger lui-même une PR :
- dans le périmètre autorisé, il fait les vérifications, attend la CI et
  merge, sans confirmation supplémentaire ;
- quand une décision est réservée à Vincent, il lui demande cette décision
  ou la ratification nécessaire, et seulement elle ; dès qu'elle est
  acquise, il merge lui-même. La formulation est « ratifiée par Vincent,
  puis mergée par l'agent », jamais « mergée par Vincent » ;
- un refus de permission ne transfère pas la manipulation à Vincent :
  l'agent en diagnostique la cause et emprunte les voies autorisées ; si
  une intervention dans la configuration personnelle de Vincent est
  indispensable, il présente une correction durable et précisément
  limitée, jamais un déblocage à répéter à chaque PR ; il respecte les
  refus de l'outil, sans les contourner ;
- aucune permission de trading, de Mainnet ou de déploiement ne découle
  de cette règle.

**Ce qu'un merge autonome ne touche jamais** : `docs/CONTRAT-CAPITAL.md` ;
`.github/workflows/` (le juge ne se juge pas seul) ; `deploy/`, à
l'exception de `deploy/run-qa.sh` ; `.claude/skills/checkpoint/` ; ce fichier ;
`CLAUDE.md` ; tout chemin qui nomme un secret (`.env`, `secret`,
`credential`, `.pem`, `.key`) ; `tests/fixtures/momentum/ux/` — les textes
visibles de Telegram validés par Vincent : tout changement visible attend sa
validation (décision Vincent 2026-10-03, « un changement doit être validé,
toujours ») ; `tests/fixtures/momentum/web/` — les pages du tableau de bord
validées, au même titre (décision Vincent 2026-10-04) ; `tests/fixtures/strategies/` — les
textes et pages des recommandations de toutes les stratégies sur le parcours commun ;
`tests/fixtures/ux/` et `tests/test_ux_coverage.py` — le registre des surfaces visibles et sa
dette figée : toute nouvelle page ou tout nouveau message visible exige une référence validée,
sinon la CI échoue (décision Vincent 2026-10-11).

**La convergence vers Mainnet, déléguée** (décision Vincent, 2026-11-22 : « Je te délègue la convergence jusqu'à une
application prête à ouvrir sur Mainnet, dans le périmètre produit déjà ratifié »). Jusqu'au dossier final de cette
phase, une PR intermédiaire qui touche le chemin des ordres se merge, puis se déploie sur Testnet, sans ratification
individuelle, quand tout ceci tient :
- les tests pertinents, dont un qui échoue sans le changement ;
- la CI verte sur la tête finale (`scripts/merge_when_green.sh`) ;
- la revue adverse obtenue (`scripts/codex_review.py adversarial`, code de sortie 0) ;
- aucun constat BLOCKER ou IMPORTANT non résolu — un constat mineur se déclare dans la PR et peut être reporté.

Elle n'assouplit aucun seuil, ne retire aucun contrôle de sécurité, ne réduit pas la réserve des sorties, n'accepte
aucun risque et n'ajoute aucun périmètre produit ; sinon, la ratification de Vincent redevient nécessaire. Les autres
exclusions ci-dessus restent applicables. La dépense de machine éphémère de la phase tient dans une enveloppe de 10 €
TTC cumulés, décomptée dans le dossier final, chaque ressource supprimée. Avant toute exposition Mainnet restent
exigés les preuves prévues, l'acceptation explicite des risques, le GO d'essai privé de Vincent puis son GO
d'ouverture : cette délégation n'autorise aucun ordre ni aucune activation Mainnet.

**Une réécriture d'histoire** (`--amend`, `push --force`) se relit : la CI
rejuge la nouvelle tête sur la PR, et c'est ce verdict-là qui compte.

## Revue de product designer — à chaque livraison d'écrans

*Décision Vincent 2026-10-17 (checkpoint A du chantier unité de temps). Règle
permanente ; elle n'ajoute aucun checkpoint.*

À chaque livraison de maquettes ou d'écrans réels destinés à validation, le
constructeur fait cette revue spontanément, avant de les présenter : Vincent
n'a plus à la demander. Elle couvre : les questions auxquelles l'écran doit
répondre ; une note sur 5, justifiée ; ce qui fonctionne et ce qui reste
confus ; les améliorations prioritaires et leur intérêt concret. Elle regarde
le parcours entier, téléphone et ordinateur, pas seulement le dernier bloc
modifié. Les défauts ordinaires sont corrigés directement dans le périmètre
autorisé ; les changements matériels de parcours, de règles ou de budget sont
soumis à Vincent.

**Chaque modification d'écran passe d'abord par le point de vue de
l'utilisateur** (décision Vincent 2026-11-13), y compris la plus petite et
celle faite sur un commentaire de Vincent, avant d'être republiée ou poussée :
la passe courte de `revue-produit-ux`, §0 bis. Un commentaire dit ce qui gêne ;
il ne dispense pas de se demander ce que l'utilisateur veut voir en premier, ni
si ce qu'on ajoute existe déjà ailleurs sur l'écran. La trace tient en deux
lignes, dans la réponse au commentaire ou dans le dossier : le besoin de
l'utilisateur, ce que l'écran modifié lui demande. Origine : le 2026-11-13, une
lecture du marché ajoutée doublait la liste en dessous, des soldes passaient
devant les positions au téléphone, un mot (« Manual ») restait sans sens —
trois défauts que Vincent a dû relever lui-même.

Quand celui qui revoit a construit les écrans, la revue se nomme
**auto-revue** : elle ne remplace pas une revue indépendante lorsqu'elle est
requise. Aucun objectif artificiel de 5/5, aucune boucle de perfectionnement
illimitée, aucune validation systématique nouvelle. La revue se joint au
dossier de captures (`openinterests-reviews`) et se cite dans la PR qui livre
les écrans.

Le Skill `revue-produit-ux` (`.claude/skills/revue-produit-ux/`) guide cette
auto-revue et le traitement de toute revue produit ou UX reçue (décision
Vincent 2026-10-31) ; il ne change ni cette règle, ni les autorisations, ni
le rôle de `checkpoint`, seul Skill de livraison.

### Une page publique : revue produit et revue marketing

*Décision Vincent 2026-11-25 (« je veux un process de review product UX et marketing avant validation finale, avec pour
but de maximiser la note » ; « assure toi que cette règle soit appliquée automatiquement à travers le projet, chaque
session, et à l'intérieur des sessions lors de mises à jour importantes. Je ne veux pas qu'on perde cela »).*

Une page publique (la présentation sous `web/landing/`, ses sous-pages, son image de partage, ses métadonnées) ou un
texte marketing ne se présente pas à la validation de Vincent sans deux revues indépendantes, à contexte neuf, en plus
de l'auto-revue :
- **produit et UX** : le parcours du visiteur avec et sans méthode, au téléphone et à l'ordinateur, la hiérarchie, la
  fidélité aux mots et aux capacités de l'app, la finition à 400 et 1 280 px ;
- **marketing** : d'abord 5 à 8 pages de produits de référence, avec leurs liens et ce qu'elles établissent ; puis
  l'accroche, le sous-titre, les boutons, les titres de section, les métadonnées et l'image de partage, avec des
  remplacements exacts.

Chacune note sur 5. Le constructeur reproduit chaque constat, corrige, puis fait relire ce qui a changé. **Ici, viser la
meilleure note est l'objectif** : on itère tant qu'un constat matériel reste ouvert ou qu'une correction change ce que
lit le visiteur, et on s'arrête quand deux passes ne changent plus rien pour lui. Les règles de la page tiennent
toujours : aucune petite phrase explicative, aucune capacité que l'app n'a pas. La présentation donne les notes avant
et après, les constats et leur sort. Toute mise à jour importante d'une page publique repasse par ces deux revues ; une
retouche d'un mot ou d'un chiffre fait la passe courte.

Déclenchement : la ligne `revue` de la liste avant de présenter (injectée à chaque session et après chaque résumé), le
contrôle `pr-says` (une PR qui touche `web/landing/` ne fusionne pas sans **Marketing review.**) et le Skill
`revue-produit-ux`, §9.

### Les contrôles de parcours, systématiques

*Décision Vincent 2026-11-13, après la revue des parcours : ces vérifications
se font sans qu'il ait à les demander. Elles complètent la revue ci-dessus ;
elles n'ajoutent ni checkpoint, ni registre, ni validation.*

**Avant de présenter une livraison qui change ce qu'un utilisateur voit ou
fait**, le constructeur :

1. **Suit réellement les parcours concernés** dans le navigateur — arrivée,
   choix, action, résultat, retour —, au téléphone (400 px) et à l'ordinateur
   (1 280 px), en commençant par nommer ces parcours.
2. **Vérifie la cohérence d'un même objet entre les pages** : ses chiffres,
   son origine et son état, à données et instants comparables (une position
   dans Portfolio et sur la page de l'actif ; un trade fermé dans le Journal
   et dans History). Une différence voulue se comprend à l'écran ; sinon,
   c'est un défaut.
3. **Regarde le rendu final**, menus et feuilles ouverts : alignements,
   débordements, éléments masqués ou rognés, stabilité de la navigation
   (onglets, colonne choisie, lien qui mène à l'objet). Puis **en juge
   l'esthétique d'ensemble**, par écrit dans `REVIEW.md`, à part de la revue
   fonctionnelle (Vincent, 2026-11-13) : hiérarchie, densité, rythme,
   espaces vides, équilibre de la page à l'ordinateur comme au téléphone,
   comparés à une référence du marché (Hyperliquid, pump.fun). Conforme aux
   références ne veut pas dire réussi.
4. **Couvre les états utiles** : vide, chargement, donnée manquante, refus,
   utilisateur sans configuration. Quand le compte de Vincent ne les montre
   pas, une scène isolée les montre, dite comme telle — jamais une écriture
   sur son compte.
5. **Fait une seule revue indépendante consolidée** au checkpoint prévu, à
   l'échelle des parcours concernés (`revue-produit-ux`, §8), puis corrige en
   autonomie les défauts ordinaires. Aucun objectif obligatoire de 5/5,
   aucune boucle de revues : la cible est un parcours utilisable, des
   chiffres cohérents et aucun défaut important restant.

**Les références d'écran se complètent de tests de comportement.** Un défaut
rencontré devient un test durable de sa famille, pas de son seul cas :
- **chiffres divergents** — un même objet calculé par une seule fonction,
  et un test qui compare ce que deux surfaces en disent ;
- **navigation qui saute** — la place des onglets et la colonne choisie,
  stables d'une page et d'un rafraîchissement à l'autre ;
- **lien sans destination utile** — chaque ligne mène à son objet, y compris
  hors de l'app ;
- **aperçu inutilisable** — un aperçu répond à toute heure, ou dit pourquoi.

Un comportement porté par le serveur se teste dans la suite rapide ; un
comportement du script de la page, dans un test de rendu (`-m render`) ;
marqué aussi `journey` quand il est essentiel à un parcours, il est joué par
la voie CI des parcours (`tests.yml`, job `journeys`, un vrai navigateur ;
un test sauté y est un échec).

**Une validation, un seul push** (Vincent, 2026-11-13 : « regroupe
réépinglage et nommage des références en un seul push, en conservant les
contrôles et la CI sur la tête finale ») : pendant la construction, les
références se réépinglent une fois, avec la tête présentée ; après la
validation de Vincent, le réépinglage (`OI_UX_GOLDENS=write`) et le nommage
de ses mots dans les manifestes (`scripts/name_validation.py`) font un seul
commit et un seul push, dont la CI juge la tête finale. Une page ajoutée ou
retirée ne se nomme jamais en silence (le script refuse, elle s'enregistre
à la main).

**Le résumé tient dans ce qui existe** : le `REVIEW.md` du dossier de revue et
la description de la PR disent brièvement le périmètre et la tête examinés,
les parcours suivis, **les outils réellement utilisés et l'issue de chacun**,
les défauts corrigés et les limites. Aucun nouveau registre.

**Après un déploiement**, le constructeur vérifie que le produit servi est le
résultat validé : le SHA servi, puis les parcours concernés relus sur le
produit, en lecture seule. Cela n'autorise aucun ordre ni aucune opération
réelle de plus.

**Une livraison dont ces contrôles restent à faire ne se présente pas comme
terminée** : ce qui manque se dit. Seuls les arbitrages matériels et les
blocages réels remontent à Vincent.

## Décider et avancer

*Décision Vincent 2026-11-23 (« J'attends de toi une recommandation assumée et un résultat livré, pas une succession de
choix à faire à ta place » ; « et que cela soit ancré automatiquement, à travers les sessions et le projet »). Le hook
de démarrage (`scripts/session_rules.py`) injecte cette section, son texte même, à chaque session et après chaque
résumé.*

- **Comparer avant un travail important** : le résultat utile, le temps total jusqu'à la livraison, le coût, la
  complexité ajoutée et les garanties conservées. Pour une architecture ou une tenue en charge : d'abord ce que font les produits de
  référence à grande échelle et l'enveloppe d'usage visée (« Recherche avant toute proposition »). Privilégier la réutilisation et la correction la plus simple qui
  résout réellement le problème.
- **Vérifier vite l'hypothèse** qui pourrait invalider un gros chantier, avant de le construire — sans faire de cette
  vérification un nouveau chantier.
- **Choisir soi-même, annoncer, avancer** : une ligne « Approche retenue : …, parce que … », puis l'exécution, sans
  attendre de réponse. Jamais un menu d'options à trancher à la place de l'agent.
- **Solliciter Vincent seulement** si la décision change matériellement le périmètre, le risque ou le contrat, dépasse
  le budget autorisé, ou exige un geste humain réservé. Une correction ordinaire n'attend jamais son accord, même
  au-delà d'une heure.
- **Un test réel se prépare** : chaque geste demandé à un humain a d'abord été joué par l'agent, ses chiffres vérifiés
  contre les bornes ; un cas technique (réponse perdue, refus, panne) se provoque par un test automatique, jamais par une
  manipulation demandée à Vincent.
- **Une seule présentation consolidée** à la livraison ; pas de nouvelle validation du plan entre-temps.

## Avant de présenter à Vincent — la liste

*Décision Vincent 2026-11-15 (« je veux surtout que cette règle soit complètement intégrée et durable […] ça vaut pour
toutes les règles d'améliorations de la livraison et de la qualité »). Les règles ci-dessous existaient déjà ; elles
n'étaient pas appliquées parce que rien ne les rappelait au moment de présenter, qu'un résumé de conversation les
perdait et qu'aucune revue ne portait sur la page présentée. Cette liste les rassemble, et l'outil la fait appliquer.*

Toute page qui demande à Vincent une décision, une validation ou une ratification porte un encadré « Ce que j'ai
vérifié » (`id="oi-checklist"`), une ligne par point (`data-check="<clé>"`), chacune remplie d'un fait — ou de ce qui
manque et pourquoi :

<!-- checklist -->
- `besoin` — le besoin de l'utilisateur dans ses mots et ce que l'écran lui demande, l'écart en une ligne (skill `revue-produit-ux`, §0 bis).
- `sources` — pour chaque option soumise : les produits de référence et sources primaires consultés, avec leurs liens, ce qu'ils établissent et ce qui reste une inférence ; sinon pourquoi aucune recherche n'était nécessaire (« Rechercher avant de proposer »).
- `recommandation` — une recommandation par décision, jamais des options nues ; ce qui n'est pas réservé à Vincent est tranché, pas demandé.
- `ecrans` — les écrans regardés à 400 et 1 280 px, menus ouverts, contre leur référence validée (« Les contrôles de parcours, systématiques »).
- `servi` — le produit servi relu en lecture seule après déploiement, ou ce qui reste à relire et quand.
- `preuves` — les tests qui échouent sans le changement, les mesures avec leur nombre, ce qui n'a pas été observé (« Ce que vaut une preuve »).
- `revue` — la revue indépendante de la page elle-même et du code : outil, tête, issue, sort des constats (« La chaîne de qualité ») ; pour une page publique ou un texte marketing, les deux revues indépendantes, produit et marketing, leurs notes avant et après (« Une page publique : revue produit et revue marketing »).
- `mots` — seuls ses mots nomment une validation ; le retour d'un relecteur, même transmis par lui, n'est pas sa décision.
- `limites` — les limites dites ; une échéance d'affichage distinguée des contrôles serveur qui valident l'exécution.
<!-- /checklist -->

**La liste vaut pour toute demande de décision, de validation ou de ratification**, où qu'elle soit posée : dans une
page publiée, dans le chat, dans une description de PR ou un dossier de revue. Hors d'une page publiée, les neuf points
se disent dans la demande elle-même, sans encadré. Leur contrôle automatique se limite aux pages publiées : ailleurs, le
constructeur les applique lui-même.

**Comment l'outil la fait appliquer** — sans registre ni gate de merge :
- le hook de démarrage (`scripts/session_rules.py`), joué aussi après chaque résumé de conversation, en injecte le texte
  même, pas un renvoi ;
- avant toute publication de page (`Artifact`), un hook (`scripts/presentation_check.py`) refuse la publication d'une
  page qui demande une décision sans son encadré complet, et redonne la liste ;
- la revue indépendante de la page (Codex en mode cadrage, sinon un agent à contexte neuf) la confronte à la liste avant
  publication ; son issue va dans `REVIEW.md` et dans la ligne `revue`.

## La chaîne de qualité — chaque étape, ses contrôles, leur déclenchement

*Décision Vincent 2026-11-13 (« l'intégration durable concerne toute la chaîne de qualité »). Cette section fait foi ;
`CLAUDE.md` et les skills y renvoient. Ni la mémoire personnelle ni le cache des plugins ne font autorité, et les
fichiers installés des plugins ne se modifient jamais. Elle n'ajoute ni registre, ni validation, ni revue à chaque
réponse ou à chaque commit : chaque livraison prend les contrôles qui s'appliquent.*

| étape | contrôles | outil, et comment il se déclenche |
|---|---|---|
| **Recherche avant toute proposition** (avant d'offrir des options à Vincent, de lui demander de trancher, ou de fixer une règle, un libellé, un seuil, un comportement — **et avant tout choix d'architecture ou de tenue en charge**) | ce que font les produits de référence (plateformes et apps de trading, outils d'analyse), ce que définissent les sources primaires et les praticiens, ce que l'utilisateur se demande réellement ; **trancher d'après cette étude** et présenter une recommandation sourcée, jamais une liste d'options nues | agent de recherche (outil Agent, recherche web ; skill `anthropic-skills:deep-research` pour une étude large), appelé par Claude **avant** la question ; notes et sources jointes au dossier du chantier (`openinterests-reviews/<chantier>/`) |
| **Cadrage et plan** (choix matériels) | existant compris, besoin de l'utilisateur, parcours, réutilisation, architecture, périmètre, budget, preuves | agents `feature-dev:code-explorer` et `feature-dev:code-architect` (outil Agent, appelés par Claude ; la commande guidée `/feature-dev` impose ses phases et ses questions, elle n'est pas le chemin) ; skill `revue-produit-ux` ; **revue Codex du cadrage**, en lecture seule, sur le dossier nommé : `scripts/codex_review.py framing --cwd <dépôt> --dir <dossier> --brief <fichier>` |
| **Conception frontend** | cohérence avec les écrans validés, hiérarchie, lisibilité, alignements, téléphone et ordinateur | skill `frontend-design` dans le système visuel existant (jetons `--oi-*`, composants validés) ; son appel ne remplace jamais l'inspection du rendu : captures regardées à 400 et 1 280 px (skill `capture-ecrans`) |
| **Construction et interactions** | vrais gestes, transitions, rafraîchissements, retours, états utiles ; un même objet garde ses chiffres, son origine et son état | « Les contrôles de parcours, systématiques » ci-dessus ; tests de comportement, voie CI `journeys` |
| **Revue du code** | correction, régressions, maintenabilité, sur la tête réellement livrée | **revue Codex** : `scripts/codex_review.py code --cwd <worktree> --base origin/main` ; **adverse** quand le risque l'appelle (ordres, capital, autorisations, isolation), ciblée sur les garanties annoncées et relue contre le cadrage du chantier, rangée dans son dossier : `… adversarial --focus "<garanties>" --framing <dossier>/CADRAGE.md --out <dossier>/codex-adversarial-<tête>.md` — le script dit les passes déjà faites depuis la dernière mise à jour du cadrage et, à la troisième ou quand un constat revient au même endroit, le retour au cadrage avant toute correction ; skill `verification-contradictoire` |
| **Sécurité** | accès, sessions, données personnelles, clés, permissions, opérations sensibles | plugin `security-guidance`, **automatique** (avertissements à l'édition, revue du diff en fin de tour et au commit) ; et, quand le changement touche l'un de ces sujets, **une revue explicite** : skill intégré `security-review` (appelé par Claude) ou revue Codex adverse ciblée. Les alertes automatiques ne remplacent pas cette revue ; aucune absence d'alerte ne vaut garantie |
| **Après déploiement** | le produit servi est le résultat validé, parcours relus | skill `deployer-testnet`, puis lecture seule du produit servi |
| **Pilotage** | les cinq lignes DORA | skill `dora` (section suivante) |

**Rechercher avant de proposer** (décision Vincent, 2026-11-13 : « toujours faire ce genre de recherche avant de me
proposer, de me demander de trancher ou de me proposer des options à choisir […] trouver ce qui se fait de mieux dans
les standards et d'après ce que veulent les utilisateurs »). Avant toute question de décision à Vincent, et avant de
fixer une règle produit, un libellé, un seuil ou un comportement, Claude étudie : les produits de référence, les sources
primaires (documentation d'échange, auteurs de l'indicateur, praticiens reconnus), ce que l'utilisateur se demande. Il
distingue ce que font les produits, ce que définissent les sources et son inférence ; il tranche lui-même ce qui ne lui
est pas réservé et présente la recommandation avec ses sources. Les décisions réservées à Vincent (règles d'exécution,
capital, autorisations, changement matériel de parcours) lui arrivent avec cette étude et une recommandation, jamais
comme des options nues. Exemple d'origine : une lecture « Downtrend · 1D » soumise sans regarder comment TradingView,
Wilder ou Elder traitent le sens et les unités de temps. Cette recherche n'est pas une revue de plus : elle précède la
proposition, une fois par sujet.

**L'architecture et la tenue en charge aussi** (décision Vincent, 2026-11-23 : « J'autorise l'extension de la règle de
recherche à l'architecture et à la tenue en charge dans LIVRAISON. »). Avant de choisir ou d'étendre une architecture —
qui lit quoi, où, combien de fois, pour combien d'utilisateurs —, le cadrage part de **ce que font les produits de
référence à grande échelle** (sources citées) et de **l'enveloppe d'usage visée** (utilisateurs simultanés, gestes par
minute), et dit combien d'utilisateurs le modèle tient. Un manque de capacité est d'abord une question d'architecture,
avant d'être un réglage. Exemple d'origine : trois jours à répartir le budget de lectures d'une seule adresse IP entre
les entrées, les pages et les tâches de fond, alors que les applications de trading bâties sur Hyperliquid font lire
chaque utilisateur depuis son navigateur, partagent les données de marché par abonnement temps réel et s'appuient sur
des fournisseurs de données sans plafond.

**La note juge la solution pour l'utilisateur, jamais le document** (décision Vincent, 2026-11-14 : « Je me fous
d'avoir la meilleure note du document. Je veux la meilleure note sur la solution pour l'utilisateur »). Toute revue, de
Claude, d'un agent ou de Codex, et toute note sur cinq, répondent à une seule question : **l'utilisateur obtient-il ce
qu'il veut**, son besoin dans ses mots, par le chemin le plus court, avec les bons défauts, des écrans vrais et son
risque tenu ?
- **On juge au plus près du produit** : prototype cliquable, scène de test, produit servi. Un cadrage est un moyen ; sa
  cohérence interne, ses citations et ses numéros se corrigent sans nouvelle revue.
- **Des preuves d'usage avant de choisir quoi construire** : ce que disent les données de nos utilisateurs (journal
  Testnet : idées confirmées, ordres au carnet, remplissages, sorties) et, quand c'est possible, des traders ; la valeur
  pour l'utilisateur est pesée contre la complexité avant de construire, et ce qu'il demande le plus passe d'abord.
- **Une passe de revue de plus seulement si elle peut changer ce que l'utilisateur obtient ou risque.** Deux passes sur un
  document sans changement pour lui : s'arrêter, puis prototyper ou mesurer.
- **Un défaut du produit en service trouvé en chemin part seul et tout de suite**, test d'abord, sans attendre la
  ratification d'une règle nouvelle.
Exemple d'origine : le §5 du cadrage 61 — cinq passes de revue, la note du document de 3 à 3,5, sept défauts réels du
négociant en service retenus derrière une ratification, aucune donnée d'usage, et l'entrée la plus complexe à construire
contredisait le besoin écrit par chaque revue (« je suis dedans tout de suite »).

**Pourquoi un script pour Codex.** Les commandes du plugin (`/codex:review`,
`/codex:adversarial-review`) sont `disable-model-invocation` : seul un
humain peut les taper. `scripts/codex_review.py` (suivi dans Git) lance le
même moteur, celui du plugin (`codex-companion.mjs`), qu'il trouve par
l'enregistrement que Claude Code tient de l'installation
(`~/.claude/plugins/installed_plugins.json`) — jamais un chemin de cache
figé —, et le CLI Codex sur le PATH ou sous nvm. Il tourne dans le worktree
ou le dossier nommé, en lecture seule (la revue de code et le cadrage n'ont
pas `--write` ; l'état git du dossier est comparé avant et après), et dit
son issue : **0 seulement** est une revue obtenue ; 2 plugin absent, 3 CLI
ou connexion indisponible, 4 délai dépassé, 5 résultat inexploitable, 6
dossier modifié, 7 arguments manquants (un cadrage sans dossier nommé n'est
jamais « rien à revoir »). Le plugin `code-review` officiel est désactivé ici
et n'est pas un chemin. Le skill `codex:rescue` et l'agent `codex-rescue`
délèguent une tâche, pas une revue : ils ne la remplacent pas.

**Quand.** Codex tient **la revue indépendante prévue** — celle du
checkpoint (`revue-produit-ux`, §8) —, pas une revue de plus : au cadrage
matériel, la revue du dossier de cadrage ; avant de présenter une livraison
de code, la revue du code sur sa branche et sa base ; pour les ordres, le
capital, les autorisations et l'isolation, de préférence la revue adverse.
Une revue de code ne compte comme revue visuelle que si les captures ont été
regardées. **Un changement de tests ou de CI se juge par son effet sur les
garanties** : s'il retire, affaiblit, saute ou remplace la preuve d'une
garantie, il prend les contrôles de cette garantie ; sinon, la voie
ordinaire suffit. Aucune revue Codex n'est imposée à chaque PR.

**Codex relit, Claude corrige.** Codex reste en lecture seule. Claude
reproduit chaque constat (un avis n'est pas une preuve), corrige en
autonomie les défauts ordinaires dans le mandat en cours, sans redemander ;
les changements matériels et les opérations externes gardent leurs
autorisations propres.

**Si l'outil échoue** (plugin ou CLI absent, connexion indisponible, délai
dépassé, résultat inexploitable), la revue n'a pas eu lieu : le repli est un
agent à contexte neuf (`revue-produit-ux`, §8), nommé comme tel, et l'échec
de Codex est dit. Jamais un remplacement silencieux, jamais un avis Codex
écrit sans sortie obtenue, jamais une revue lancée et non récupérée comptée
comme faite.

**À chaque session — démarrage, reprise, autre worktree.** Le hook de
démarrage du projet, versionné (`.claude/settings.json` →
`scripts/session_rules.py`), nomme cette autorité telle qu'elle est sur
`main` et compare les instructions du worktree (`docs/LIVRAISON.md`,
`CLAUDE.md`, `.claude/skills`) à celles de `main` : un worktree parti d'une
base plus ancienne, aux instructions différentes, est dit **périmé**, avec
la façon de lire celles de `main`. Le dépôt de revues
(`vsalamand/openinterests-reviews`) porte un `CLAUDE.md` qui renvoie ici et
le même hook (`tools/session_rules.py`), qui lit l'autorité et
`scripts/codex_review.py` par `gh`, sans clone ni chemin personnel. Aucun
des deux ne bloque une session ; aucun ne recopie de règle.

**Une session contrainte** (relecture, vérification sur session neuve) :
`--allowedTools` **ajoute** des permissions à celles du projet, il ne
confine rien ; `--tools <liste>` retire les autres outils intégrés, mais les
connecteurs MCP (Drive, Notion…) restent, sauf avec `--strict-mcp-config
--mcp-config '{"mcpServers":{}}'`. Une restriction revendiquée se prouve
par une action interdite effectivement refusée, et les commandes réellement
lancées se relisent dans le journal de la session.

**La trace** : dans `REVIEW.md` et la PR, une ligne par contrôle — l'outil
réellement utilisé, le périmètre et la tête examinés, l'issue (obtenue ou
échouée, et pourquoi), le sort des constats (reproduit et corrigé, écarté et
pourquoi, porté à Vincent). La sortie de Codex se garde dans le dossier de
revue.

## Ce qui se déclenche seul

*Vincent, 2026-11-21 : « Nous avons souvent mis à jour les règles de cadrage livraison et qualité mais elles ont
quasiment toutes sautées automatiquement […] fais ce qu'il faut pour déclencher les règles automatiquement à travers
les sessions et les chantiers. »* Une règle écrite que rien ne déclenche est une consigne, pas une garantie : une
règle qui compte se raccorde à l'un de ces mécanismes, ou se dit comme une consigne.

| quand | mécanisme | ce qu'il empêche d'oublier |
|---|---|---|
| chaque session, et après chaque résumé | hook `SessionStart` → `scripts/session_rules.py` | les règles en vigueur sur main, la liste avant de présenter, **le dernier parcours du produit servi** et ses constats |
| chaque PR, chaque modification de sa description | workflow `pr-says` → `scripts/pr_says.py`, exigé par `scripts/merge_when_green.sh` | les trois points ; **Review.** pour du code ; **Journeys.** pour ce qu'un utilisateur voit ou fait ; **Marketing review.** pour une page publique (`web/landing/`) |
| chaque déploiement | `scripts/deploy_testnet.sh` → `scripts/journey_check.py` | **le produit servi parcouru** par un navigateur, en lecture seule, à 400 et 1 280 px : erreurs, échecs, décalages, apparitions furtives, requêtes empilées, comparé au déploiement précédent ; tout constat nouveau fait sortir le déploiement en 3 |
| chaque publication d'une page | hook `PreToolUse` Artifact → `scripts/presentation_check.py` | l'encadré « Ce que j'ai vérifié » d'une page qui demande une décision |
| chaque PR qui touche une page validée | les références épinglées (`tests/fixtures/`) | un changement visible sans les mots de Vincent |
| chaque PR, selon son état | workflow `tests` : en brouillon ou sous `stop`, ses jobs échouent à leur première étape | **une suite complète par tête qui va fusionner**, pas par poussée en attente ; un check rouge, jamais sauté ; chaque test lourd sur son seul périmètre (Vincent, 2026-11-21 : dépense GitHub Actions) |
| chaque commande de test sur le Mac | hook `PreToolUse` Bash → `scripts/local_tests_guard.py` ; `scripts/local_tests.py` | **pas de suite entière, ni plusieurs processus, ni tous les parcours ici** : les tests que le changement concerne, un processus, `nice -n 19` ; la suite entière et les parcours en CI (Vincent, 2026-11-21) |
| chaque session, chaque merge | `scripts/actions_minutes.py` (hook `SessionStart`, `scripts/merge_when_green.sh`) | **la dépense GitHub Actions** : minutes du mois, rythme, projection au-delà des 3 000 incluses ; les minutes de chaque PR ; et la consigne de regrouper les PR liées en une intégration |

Ce que ces mécanismes ne voient pas — les pages d'un compte connecté sur le produit servi, le jugement esthétique, la
justesse d'un parcours — reste la revue d'ensemble, menée à chaque phase et avant toute ouverture.

## DORA — le standard permanent de performance technique

*Décision Vincent 2026-09-21. Cadre global, permanent et obligatoire de
pilotage de toute la livraison logicielle : il s'applique par défaut à toute
modification présente ou future, quels que soient son auteur, sa branche,
son environnement, son composant ou sa nature. Aucun chantier, sous-projet,
agent ou document ne crée de régime séparé, n'ignore DORA ni ne lui
substitue des métriques locales sans décision explicite de Vincent.*

**Les cinq métriques**, calculées depuis les sources déjà disponibles — git,
les PR et les runs GitHub, le journal du VPS — sans nouveau registre,
artefact ni gate :

| métrique | définition ici | source |
|---|---|---|
| **Change Lead Time** — le KPI principal | du premier commit d'un changement à son déploiement réussi dans l'environnement visé : `main` pour le code sans capital, le VPS pour le code qu'il exécute, le compte testnet ou mainnet pour une campagne | `git log --format=%cI` du premier commit de la branche → `mergedAt` de la PR (`gh pr view <n> --json mergedAt`), ou l'heure de `deploy/update.sh` sur le VPS |
| **Deployment Frequency** | merges sur `main` et mises à jour du VPS par période | `git log --merges --since`, journal de `deploy/update.sh` |
| **Change Fail Rate** | part des déploiements qui exigent un correctif, un retour arrière ou qui laissent la CI ou le VPS rouge | PR dont le titre ou le corps nomme un correctif d'une PR précédente, reverts, runs rouges sur `main` |
| **Failed Deployment Recovery Time** | du déploiement défaillant au déploiement qui le répare | `mergedAt` du correctif moins `mergedAt` du déploiement défaillant |
| **Deployment Rework Rate** | part des PR qui ont eu plus d'une soumission avant merge (rouge puis nouveau push) | runs `tests.yml` par PR : plus d'un run non annulé = reprise |

**Cibles permanentes** :

- changements sans capital : Change Lead Time **médian sous une heure**,
  **90e percentile sous quatre heures**, livraison possible à la demande ;
- changements engageant du capital réel : livraison **en moins d'une
  journée ouvrée** après les autorisations économiques ; récupération d'un
  déploiement défaillant **en moins d'une heure** ; aucune accélération par
  affaiblissement d'une protection de clé, de capital, de mainnet ou de
  position.

**Où les lire.** Cinq lignes par semaine dans `docs/PILOTAGE.md`, calculées
par le skill `dora` (`scripts/dora_week.py`) sur la semaine écoulée, la
semaine d'avant entre crochets. Une métrique qu'on ne sait pas calculer
s'écrit « inconnue », jamais zéro.

**Sans rappel** (Vincent, 2026-11-13) : le constructeur les écrit à la
clôture de chaque chantier livré et au moins une fois par semaine. Le délai
court jusqu'au merge ; le reflog du dépôt du VPS date chaque **mise à jour
du dépôt VPS** et chaque retour arrière, ce n'est **pas une mise en
service** : l'avance précède les redémarrages et les contrôles, et aucune
preuve de mise en service réussie n'est gardée — la mise en service reste
« inconnue » (objection de Vincent, 2026-11-13). Le taux d'échec se lit aux
titres des PR (un correctif autrement titré échappe), la reprise à toute
relance de CI (réépinglages d'écrans et relances instables compris) : ces
limites s'écrivent avec les chiffres. La comparaison des
semaines dit si la chaîne de qualité réduit les correctifs après livraison
(Change Fail Rate) et les reprises (Rework Rate) sans allonger le délai ; une
dégradation fait corriger le processus, jamais affaiblir une protection de
capital.

**Ce qu'elle sert.** DORA mesure la performance technique globale. Les
résultats ultimes restent économiques — R net réel, délai jusqu'au premier
risque réel, délai jusqu'au verdict économique, vitesse d'amélioration du R
— et une livraison rapide qui n'en approche aucun n'est pas un succès.

## Où vit le travail

GitHub porte tout travail durable : une branche qui n'existe que sur un
disque n'existe pas pour le projet. Un seul clone visible sur le Mac,
`~/Claude/openinterests` ; les worktrees vivent sous
`~/.cache/openinterests/worktrees/<branche>` et se retirent après merge
(`git worktree remove`, branche locale supprimée, `git fetch --prune`).
Une machine distante repart toujours de GitHub. Avant toute suppression,
chaque commit est accessible depuis GitHub.

## Le legacy

Ce qui n'a plus de consommateur actif se conserve par un **tag vérifié**
(`legacy-v4-<date>`), puis se retire de `main` et de la CI. Le registre
`docs/BRIQUES.md` renvoie au tag : la capacité reste récupérable par git,
elle ne pèse plus sur chaque run.

## Ce que la CI n'atteste jamais

Tout tourne sur doublures — `docs/CI-LIMITS.md`. Aucun testnet, aucune
clé, aucun capital sans un GO explicite de Vincent : c'est l'objet du Skill
`checkpoint`, seul Skill de livraison, qui ne se charge jamais seul.

## Rapporter

Le rapport commence par le résultat, en français, le détail ensuite.
`CLAUDE.md` se met à jour dans le même commit quand, et seulement quand, une
livraison change une décision, une convention ou l'état vivant. Toute
affirmation en forme de calendrier se vérifie avec `date -u` avant d'être
écrite.
