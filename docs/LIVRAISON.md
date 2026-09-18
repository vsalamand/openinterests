# Livraison — le contrat

*Mandat Vincent 2026-09-08. Ce fichier est la source autoritative du
système de livraison : ce que la CI exige, ce que les Skills exécutent, ce
qui bloque. Il REMPLACE le Skill `ship`, dont l'invocation automatique a
été coupée le même jour et dont le fichier est SUPPRIMÉ le 2026-09-13,
ses règles encore applicables absorbées ici — une seule autorité, pas
deux.*

**Où va quoi.** Ce fichier porte les RÈGLES. `CLAUDE.md` y renvoie et dit
quand déclencher les Skills. Les Skills portent les ÉTAPES pratiques et
pointent ici sans recopier une règle : une règle écrite à deux endroits
diverge le jour où l'un des deux change.

## Le chemin, et rien d'autre

```
cadrage de tranche → implémentation → préflight → UN push → QA bornée → merge ou arrêt franc
```

- **Une livraison = un résultat exécutable unique.** Un brief sous
  `docs/tranches/`, validé par `scripts/ci/tranche_brief.py`, en est la
  mesure mécanique : deux briefs sont deux résultats.
- **Deux rounds maximum par livraison** : une soumission, un round
  correctif. Un second blocage de la même famille est un arrêt franc —
  pas un troisième round.
- **Aucun addendum de contrat pendant une unité.** Si la spec manque,
  l'unité s'arrête ; elle ne se re-négocie pas en vol.

## Cadrer avant de coder — cinq principes

*Mandat Vincent 2026-09-12. Ils ne créent AUCUN seuil neuf : les plafonds
ci-dessous restent les seules bornes mécaniques. Ce qu'ils exigent est une
publication, pas une permission.*

1. **Estimer le paquet COMPLET, pas le morceau qu'on s'apprête à écrire.**
   Un chantier annoncé en trois livraisons s'estime en trois livraisons.
   Estimer la première seule fait découvrir le plafond au milieu de la
   deuxième, quand découper ne coûte plus une minute mais un round.

2. **Publier la marge, et justifier une marge faible.** L'estimation
   s'écrit avec ses incertitudes ET avec ce qui reste sous le plafond. Une
   marge étroite n'interdit rien : elle s'explique. Aucun seuil de marge
   n'existe — c'est la publication qui est obligatoire, pas un chiffre.

3. **Les contrats et les preuves s'écrivent AVANT la validation coûteuse.**
   Une campagne de mutations, une suite complète, un run CI se paient une
   fois. Les lancer sur des contrats non arrêtés, c'est les repayer.

4. **Découper depuis la base réelle, jamais depuis un delta.** Une unité se
   mesure depuis `origin/main`. « Vingt et une lignes de plus sur une
   branche non mergée » n'est pas une livraison indépendante : c'est la
   même livraison, plus grosse.

5. **Un code ne voyage jamais seul — nulle part dans le projet.**
   `L4a-1`, `T1b-ii`, `R7`, `C2`, et tout autant une étiquette inventée en
   cours de travail — « A », « B », « la moitié 2 », le nom d'une branche —
   ne désignent un objet que pour celui qui les a écrits. **Chaque texte
   qu'un humain lit donne le nom compréhensible de ce qu'il désigne à la
   première occurrence** : « Consommer un accord une seule fois (#478) »,
   « T2, contrôle de l'accord et de son utilisation unique ». Cela vaut pour
   les documents, les briefs, les messages de commit, les titres et corps de
   PR, les commentaires de clôture, les rapports, les registres de suivi et
   **les échanges des sessions de travail** (mandat Vincent 2026-09-15). Le
   code abrège ; il ne désigne pas. Cette règle porte sur la présentation :
   elle ne renomme rien dans le code, les registres gelés, les
   pré-enregistrements ni les tests, dont les codes restent la trace d'audit.

## Les plafonds du découpage

Déclarés dans le brief, vérifiés avant toute installation coûteuse — et
pour les lignes de production, c'est la **mesure du diff scellé** qui est
vérifiée, pas le chiffre déclaré.

| grandeur | cible | refus dur | ce qu'elle borne |
|---|---|---|---|
| `lignes_production_estimees` | 300 | 450 | le coût de la revue |
| `branches_non_nominales` | 8 | 8 | les chemins découverts en production |
| `budget_semantique` | 6 | 6 | les appels au modèle du gate |

*Recalibration Vincent 2026-09-16, fondée sur les mesures du projet :
plusieurs paquets cohérents entre 330 et 365 lignes, puis une marge
d'environ 20 %. **Seules les lignes de production sont recalibrées.***

### Ce qui est borné est ce qui est LIVRÉ

*Décision Vincent 2026-09-17, après l'audit des livraisons #485 → #511 et
une revue adverse. **Les deux seuils ne bougent pas** : la clause de
réévaluation ci-dessous reste due.*

Pour les lignes de production, la cible et le refus dur portent sur les
lignes **réellement ajoutées**, mesurées sur le diff scellé :

- **jusqu'à la cible** — accepté si les autres budgets passent, sans
  recalibrage ni arbitrage, que le chiffre déclaré soit au-dessus ou en
  dessous ;
- **entre la cible et le refus dur** — la livraison n'est pas interdite :
  elle s'explique. Son brief porte une section « Justification de
  cohésion » qui dit, en trois lignes au moins, qu'il s'agit d'un seul
  contrat cohérent, que ses preuves en sont inséparables, et pourquoi une
  coupe augmenterait les validations ou retarderait le résultat **sans
  réduire le risque**. **Aucun accord de Vincent** n'est nécessaire si le
  périmètre est inchangé, les autres budgets passent et aucun contenu
  optionnel ne reste ;
- **au-delà du refus dur** — le découpage est obligatoire : c'est une
  livraison qui doit être **découpée avant d'être écrite**, pas un défaut
  de code.

**L'estimation se publie, elle ne se défend plus.**
`lignes_production_estimees` reste exigé, et reste borné par le refus dur :
un brief qui **planifie** au-delà se découpe avant que le code existe, quand
couper coûte une minute. Mais il n'est plus confronté à la mesure. Une
estimation dépassée **ne se réécrit pas** — les deux chiffres restent
lisibles, l'écart s'explique en prose, et le contrôle publie celui qui fait
foi : `lignes_production_mesurees=<n>` sur sa sortie standard, au préflight
comme dans le journal CI. C'est ce nombre que la clôture reprend.

*Pourquoi.* La même valeur servait d'estimation ET de plafond exécutoire,
donc elle se réécrivait pour survivre : sur vingt-cinq livraisons, **neuf
briefs** ont vu leur en-tête remonté, et **huit premiers commits** portant un
brief déclaraient déjà exactement les lignes écrites. Un chiffre qu'on
réécrit pour passer n'est pas une estimation, et aucun programme ne peut
l'ancrer : dans les vingt-cinq cas, le premier commit portant le brief porte
déjà du code. Ce qui est borné est donc ce que git rend — une grandeur que
celui qui écrit le brief ne choisit pas.

**Une extension matérielle de périmètre**, ou le franchissement du refus
dur, reste une décision de Vincent. Un round correctif fondé qui reste dans
le périmètre initial, ferme un défaut constaté par les tests ou le gate et
ne retire aucune preuve n'en demande pas.

Le **plafond de douze fichiers ne bouge pas**. Il vient de la spécification
gelée (`docs/MACHINE-V2.md` §2quater.6), se lit dans `analysis/qa.py` et
n'est jamais recopié. Les branches non nominales et les morceaux de revue
gardent une cible égale à leur plafond : aucune bande n'existe pour elles.

### Clause de réévaluation des deux seuils

*Décidée avec la recalibration, le 2026-09-16. Elle ne crée ni chantier ni
contrôle supplémentaire : les relevés se prennent dans les **clôtures
naturelles** des livraisons, et aucune exécution, campagne ou soumission
n'est provoquée pour elle.*

**Échéance** : après **cinq livraisons** menées sous ce régime — ou plus
tôt si **deux livraisons rencontrent le même blocage de taille**.

**Ce que le bilan rassemble**, livraison par livraison, depuis les
commentaires de clôture déjà écrits :

- lignes estimées et lignes mesurées ;
- nombre de fichiers ;
- morceaux de revue réellement consommés ;
- rounds correctifs et pushes validants ;
- temps cumulé des campagnes de mutations et de la CI ;
- dépassements évités, et découpages encore imposés ;
- défauts qu'une taille supérieure aurait éventuellement laissés passer.

**Ce qu'il conclut** : conserver, relever ou réduire la cible de 300 et le
refus dur de 450. C'est une **recommandation**, jamais un ajustement —
aucun seuil ne bouge automatiquement, et toute modification reste une
décision explicite, précédée de ses preuves.

Le **plafond de douze fichiers reste hors de cette réévaluation**, sauf
révision explicite de la spécification de la machine.

## L'effort de preuve est borné par ce qu'il protège

*Mandat Vincent 2026-09-18, après l'analyse d'efficacité du projet. Cette
règle **ne touche à aucune spécification gelée** : §2ter, §2quinquies, les
quatre classes de preuve, l'approbation humaine et les quatre verdicts d'un
run d'acceptation restent exactement ce qu'ils sont. L'invariant 10/19
l'interdit, et seule une révision hashée décidée par Vincent pourrait les
alléger. Portée : **les tranches à venir, et elles seules.***

**Les mesures qui l'ont motivée**, prises sur le dépôt le 2026-09-18 : le
moteur d'exécution pèse 14 730 lignes, les tests qui l'importent 30 248, la
suite entière du dépôt 59 751 — et le capital exposé par l'étape en cours
est de **50 dollars** au plus. Entre le 3 et le 18 septembre, cent
livraisons ont été fusionnées pour une étape
définie comme « un aller-retour réel minimal, sans stratégie », et aucun
ordre réel n'est parti. **Deux populations distinctes, jamais un même
dénominateur** : cent commits de fusion d'une part ; quatre-vingt-dix-sept
branches uniques classées par sujet d'autre part, dont quarante-quatre
portaient sur la machine de livraison. Le second compte est un classement
fait à la main, pas une mesure automatique.

**Ce que chaque brief publie désormais**, en une ligne mais en **deux
grandeurs qui ne se confondent jamais** :

1. le **capital directement financé** que l'unité met en jeu — un montant,
   ou « aucun » ;
2. l'**impact maximal plausible** contre lequel elle protège — un montant
   s'il en existe un, sinon la mention explicite qu'il est **non borné,
   indéterminé ou non monétaire**.

Une unité hors ligne, prouvée contre des doublures, ne finance rien et ne
protège contre rien de matériel : elle l'écrit. C'est une publication, pas
une permission ; **aucun seuil neuf n'existe**, et aucun contrôle ne refuse
un brief qui l'omet.

**`B_acc ≤ 50 $` n'est PAS une mesure de l'exposition.** C'est le capital
financé, et la spec le dit déjà : ce plafond « n'est jamais une garantie de
perte totale ». Un short, une fuite de secret, une autorité mainnet, un
faux vert et une garantie fail-closed rendue non fiable ont tous un impact
qui **peut dépasser le capital financé**, parfois sans borne et parfois
sans prix. **La proportionnalité ne réduit aucune preuve dans ces cas-là.**
Quand l'impact n'est pas borné par le capital, c'est l'impact qui décide,
et la seule bande applicable est la troisième.

**Ce que l'ordre de grandeur gouverne** — un choix à argumenter, jamais une
obligation :

| impact maximal plausible | se justifie sans autre argument | demande d'être argumenté |
|---|---|---|
| aucun — rien hors ligne n'en sort | la suite et le gate | une campagne de mutations, un relecteur de plus, une classe de preuve neuve |
| borné, et borné par un montant `≤ 50 $` | et une campagne de mutations sur les fichiers qui portent la garantie | une garantie dont le coût dépasse la perte maximale qu'elle évite |
| **non borné, indéterminé, non monétaire, ou supérieur au capital financé** | ce que la spec gelée exige, ni plus ni moins — **aucune réduction** | tout ajout — qui devient une révision, donc une décision de Vincent |

**La question à poser avant d'ajouter une preuve** : que coûte l'événement
qu'elle empêche, et que coûte-t-elle ? Une garantie plus chère que le
sinistre qu'elle évite n'est pas de la prudence. Sans cette question la
preuve croît toujours, parce que chaque garantie est défendable seule et
qu'aucune n'est jamais comparée à son enjeu.

**Ce que la règle n'autorise pas** : retirer un test existant, affaiblir un
double, baisser une couverture acquise, rouvrir une unité mergée. Elle
borne ce qu'on AJOUTE, jamais ce qui est déjà tenu.

## Moratoire sur la machine de livraison

*Mandat Vincent 2026-09-18. Il tombe au premier aller-retour réel — le
fait, pas la date.*

**Aucune livraison dont le sujet est la machine de livraison elle-même** :
CI, gate QA, seuils, manifeste, marqueurs, harnais de campagnes, machine de
développement éphémère, règles de cadrage. Sur les 97 branches fusionnées
entre le 3 et le 18 septembre, **44 avaient ce sujet** — 45 % de la
capacité du projet dépensée à s'outiller pendant que l'étape produit
n'avançait pas.

**Deux exceptions, et elles se nomment dans le brief** :

1. la livraison **débloque** le premier aller-retour réel ;
2. un **défaut démontré** bloque les livraisons, **ou rend non fiable une
   garantie de sûreté ou de validation déjà obligatoire**. Démontré : par
   une observation, pas par une crainte. Cette exception ne couvre **aucune
   optimisation, accélération, propreté ni préparation future**.

« Ce serait plus propre », « cela fera gagner du temps ensuite » et « le
gate l'a demandé » n'en sont pas. Les livraisons déjà ouvertes sur ce sujet
se ferment ou se parquent ; leur sort est une décision de Vincent.

**Ce moratoire n'est tenu par aucun programme, et c'est délibéré.** Écrire
le contrôle qui le ferait respecter serait exactement la première chose
qu'il interdit.

## Sceller, contrôler, puis seulement payer

*Mandat Vincent 2026-09-15, après « Consommer un accord une seule fois »
(#478) : treize fichiers pour un plafond de douze, connus dès le cadrage,
refusés seulement par le gate QA après une suite complète de dix-huit
minutes ; et, plus tôt, un contrôle du brief lancé avant l'indexation, qui
avait rendu vert.*

Pour toute livraison du projet, dans cet ordre et sans exception :

1. **Sceller** le contenu final : tout ce qui part est indexé, rien d'autre
   n'est modifié ni non suivi.
2. **Contrôler le cadrage sur ce contenu exact** :
   `python3 scripts/ci/tranche_brief.py`. Il refuse de conclure (`2`) si un
   fichier reste non indexé ou non suivi ; il refuse (`1`) un brief non
   conforme, plus de lignes de production que déclaré, plus de fichiers que
   le plafond du gate QA — `MAX_FILES` dans `analysis/qa.py`, lu là, jamais
   recopié, marqueur et artefact compris — ou plus de morceaux QA que
   `budget_semantique`, mesurés par le découpeur du gate sur ce même diff.
3. **Seulement ensuite** : campagne de mutations, suite complète, revue par
   modèle, push.

**Aucun contrôle effectué avant l'indexation finale ne vaut preuve.** Un
contenu modifié après le contrôle se rescelle et se recontrôle.

**Un seul contrôle, un seul code, une seule définition du diff** — l'index
contre la base de fusion avec `origin/main`, qui vaut `base...tête` une fois
committé. Il tourne à trois endroits : en local (Skill `preflight`), en
première étape du job `tests` avant toute installation, et dans
`deploy/run-qa.sh` avant tout appel au modèle du gate. Un diff hors limites
arrête le job en quelques secondes.

### Fermer le contrat avant la validation longue

*Mandat Vincent 2026-09-17, après « Câbler l'ordre approuvé » (#504) : une
preuve sur le vrai objet du SDK écrite, jouée, puis retirée parce qu'elle
exigeait un fichier exclu du merge autonome ; et un commit de soumission
qui ne modifiait pas le marqueur.*

Le brief porte une section **« Garanties et preuves »** : une sous-section
par garantie centrale, qui nomme **avant toute campagne** sa preuve, son
exécution, ses fichiers nécessaires et l'autorité de merge qu'elle exige.
Le même contrôle de cadrage la refuse si :

- **la preuve n'est pas exécutable** : en `suite CI`, `étape SDK` ou
  `validation historique`, des nodeids pytest et rien d'autre, présents
  dans le contenu scellé et **réellement exécutés dans ce mode** — nommés
  dans l'étape SDK de `.github/workflows/tests.yml`, inscrits dans la
  validation historique du manifeste, ou ni désélectionnés, ni sautés, ni
  attendus en échec par la suite — `pytestmark` de module, de classe ou de
  fonction, décorateurs `skip`, `skipif`, `xfail`, appels `pytest.skip`,
  `pytest.xfail`, `pytest.importorskip` dans la preuve. Un saut indirect
  venu d'une fixture extérieure n'est pas couvert : **la preuve finale reste
  le résultat réel du mode déclaré.** Un manifeste de gel ou historique
  absent ou illisible est une ignorance, jamais une liste vide ; en
  `machine de développement`, un
  artefact ou un scénario nommé, sa commande entre accents graves — qui
  nomme un fichier du dépôt — et son résultat attendu. La prose seule est
  refusée ;
- **l'autorité manque** : `autonome` ou `Vincent`, rien d'autre ; un
  fichier nécessaire exclu du merge autonome — la liste de « Merger seul »,
  lue dans `scripts/cloture_livraison.py` — impose `Vincent`. **Une preuve
  nécessaire ne se retire ni ne se reporte pour garder le merge autonome** :
  l'autorité se nomme au cadrage, et une preuve absente du contenu scellé
  est un refus.

L'en-tête porte aussi deux compteurs vérifiés :

- `base_integree` — le SHA de l'`origin/main` **explicitement rafraîchi**
  (`git fetch origin main`) et intégré avant le scellement. Avant le commit,
  il doit être l'`origin/main` courant ; après, seulement la base réellement
  intégrée : un merge concurrent ne fait rougir ni la CI ni le gate ;
- `fichiers_declares` — le nombre exact de fichiers du diff scellé.
  L'inventaire réel est nommé dans le refus.

Enfin **la soumission modifie `deploy/.qa`** : dans l'index avant le commit,
dans le commit de tête ensuite — la décision de `scripts/ci/qa_marker.sh`,
appelée et non recopiée.

## Où vit le travail — GitHub, un seul clone, des worktrees temporaires

*Mandat Vincent 2026-09-15, après l'inventaire de `~/Claude` : une dizaine de
dossiers voisins `openinterests-*` et `oi-unit-C`, worktrees du même dépôt,
dont certains portaient des branches seulement locales.*

- **GitHub porte tout travail durable.** Une branche, un commit ou une
  livraison qui n'existe que sur un disque n'existe pas pour le projet : il
  se pousse dès qu'il doit survivre à la session. Pousser une branche sans
  marqueur `deploy/.*` ne déclenche aucun workflow ; ce push sécurise, il ne
  vaut ni validation ni autorisation de merge.
- **Un seul clone OpenInterests reste visible sur le Mac :**
  `~/Claude/openinterests`. **Aucun dossier voisin `openinterests-*`** ne se
  crée, ni sous `~/Claude`, ni ailleurs dans le dossier personnel.
- **Un worktree est une mécanique locale, cachée et temporaire.** Il se crée
  sous `~/.cache/openinterests/worktrees/<branche>`, ou dans le répertoire
  temporaire d'une session de travail — jamais à côté du projet. Il se retire
  après le merge de sa branche.
- **Avant toute suppression** — worktree, branche locale ou dossier : l'arbre
  est propre (aucun changement non commité, aucun fichier non suivi à
  garder), et chacun de ses commits est accessible depuis GitHub ou déjà
  contenu dans une branche mergée. Sinon on ne supprime pas : on pousse, ou
  on demande.
- **Une machine distante repart toujours de GitHub** — VM, session cloud,
  serveur de calcul : jamais d'une copie de disque ni d'un envoi local non
  poussé.
- **Après merge** : retrait du worktree temporaire (`git worktree remove`),
  suppression de la branche locale devenue inutile, puis nettoyage des
  références périmées (`git worktree prune`, `git fetch --prune`).

## Ce qui reste vrai de la mécanique CI

**Le marqueur `deploy/.qa` voyage DANS le commit de code, jamais seul.**
`git add <code> deploy/.qa && git commit && git push` — un commit, un
push. Un commit marqueur-seul paie une suite complète dont le vert
n'atteste rien de neuf, puis le gate attend cette suite.

**Un push sans marqueur n'est pas testé du tout.** Le déclencheur de
`tests.yml` est `paths: ["deploy/.qa"]` : pousser « pour voir si ça
passe » ne montre plus rien.

**Toute réécriture d'histoire coûte un gate.** `--amend`, `push --force`,
`checkout -B` : le job est `skipped`, et un run `skipped` ressemble à un
run terminé. Après toute réécriture, relire la conclusion du gate ; ne
jamais lire `skipped` comme un feu vert. Pour rejuger, il faut un push
NON forcé — un commit porteur, jamais un commit vide.

**Le verdict se lit dans le job `qa / qa` du run `tests.yml`**, pas dans
un run `qa` séparé : chercher « le dernier run qa » ne trouve rien et
ferait conclure à tort qu'il n'a pas tourné.

    gh run view <run-id-de-tests> --log | grep "^QA:"

Le gate lui-même est `analysis/qa.py`. En local, avec une clé :
`python3 analysis/qa.py --base origin/main`.

**On n'écrit plus de boucle d'attente à la main.** Six versions écrites à
la main ont tourné une heure chacune sans rien dire — `set -- $R` ne
découpe pas une expansion non quotée sous zsh, donc la condition était
toujours fausse. L'attente est celle de `gh`, jamais un sondage
artisanal :

    gh run watch <run-id-de-tests> --exit-status

**`scripts/ci/await_run.sh` n'est plus la procédure** (constat Vincent,
2026-09-13) : il a rendu un ÉCHEC sur un run encore actif. Un faux rouge
coûte plus cher qu'une attente lente, parce qu'il fait corriger du code
qui n'a rien. Le script reste dans l'arbre avec ses tests ; il ne sert
plus à conclure.

**Un guetteur ne clôt rien à lui seul.** Avant tout rapport, relire l'état
RÉEL : le `headSha` du run, son `status`, sa `conclusion`, et l'état de la
PR lu directement. Un run relancé rendrait un vert qui n'atteste pas la
livraison. Et **ne jamais conclure d'un guetteur qui n'a rien dit** : son
silence peut être un run en cours ou une boucle cassée, et les deux se
ressemblent exactement.

**Relancer ne repaie jamais la suite** (mandat Vincent 2026-09-13). SHA
inchangé, job `tests` vert, job `qa / qa` échoué → relancer UNIQUEMENT les
jobs échoués du même run :

    gh run rerun <run-id-de-tests> --failed

Jamais un commit porteur, jamais un push : ils referaient payer la suite à
un SHA qui l'a déjà gagnée. Ce comportement n'a pas été provoqué pour être
démontré ; il se vérifie à sa prochaine occurrence naturelle, dans le run
qui doit montrer `tests` non relancé.

**Les coûts RÉELS se déposent dans le COMMENTAIRE DE CLÔTURE DE LA PR**,
après le merge, par le bloc de clôture décrit plus bas :
`minutes_hebergees` — la somme des durées des jobs sur runner GitHub,
relances comprises ; le gate tourne sur le VPS et n'en consomme pas — et
`appels_modele` — le nombre d'appels réellement faits au modèle du gate,
redemandes comprises, lu dans son journal : la ligne `QA-APPELS: n` —
écrite par une frontière unique du gate, immédiatement avant sa seule ligne
`QA:`, `0` sur tout refus avant appel — fait foi quand le gate du SHA jugé
l'écrit ; les deux marqueurs ne se lisent qu'**en tête du message utile**
d'une ligne du journal, après son seul horodatage : cités dans une phrase
du relecteur, ils ne sont pas des marqueurs, et le décompte des morceaux de la
ligne `QA:` ne vaut que pour les anciens journaux ; une valeur nouvelle
absente, multiple, invalide ou contradictoire est une ignorance, jamais
zéro. Le chiffre déclaré au
brief se met à côté, dans la prose. Un chiffre estimé n'est pas une
clôture.

**Et surtout pas dans le brief déjà mergé** (constaté le 2026-09-14 en
essayant). `scripts/ci/tranche_brief.py` compte un brief MODIFIÉ comme un
brief de la livraison en cours : éditer une clôture passée fait refuser la
livraison SUIVANTE — « 3 briefs dans cette livraison ». La section
`## Clôture` du brief pointe donc vers le commentaire de sa PR, et ne
porte aucun chiffre. Aucun fichier de suivi ne s'ajoute non plus : la PR
est déjà l'endroit où la livraison est identifiée par son SHA.

Les mises à jour du manifeste historique paient `full` : leurs minutes ne
s'inscrivent jamais comme une économie, et deux gains rétrospectifs ne
s'additionnent pas sans vérifier qu'ils ne comptent pas les mêmes runs.

## Merger seul — la règle permanente

*Mandat Vincent 2026-09-16. Elle REMPLACE les permissions de merge
accordées au cas par cas dans les briefs et les mandats : un brief rédigé
par le builder ne s'accorde jamais une autorité supérieure à celle-ci.*

Une livraison **hors ligne sûre** se merge sans attendre Vincent quand, et
seulement quand, TOUT ce qui suit tient :

1. **la tête exacte jugée est inchangée** — le SHA dont le run a rendu le
   gate est celui de la PR au moment du merge ;
2. **les contrôles requis sont verts** sur ce SHA — ceux que la règle de la
   branche de base exige, lus sur GitHub, dernière exécution de chacun ;
3. **la PR est proprement intégrable** — `MERGEABLE` et `CLEAN`, ni
   brouillon, ni revue qui demande des changements ;
4. **aucun STOP ni checkpoint humain n'est ouvert** — une étiquette `stop`
   ou `checkpoint` sur la PR ; **un STOP reçu dans l'échange se pose d'abord
   en étiquette `stop`**, avant toute autre action, pour que le programme le
   voie ;
5. **aucune exclusion n'est touchée** — liste ci-dessous, y compris par un
   renommage qui en sort ;
6. **aucune action externe n'est exécutée** par la livraison ni par son
   merge : ni Telegram réel, ni testnet, ni exchange, ni clé, ni VPS
   opérationnel, ni capital.

### Ce qu'un merge autonome ne touche jamais

- `.github/` — les workflows ;
- `deploy/` — l'opérationnel du VPS, **à la seule exception exacte du
  marqueur inerte `deploy/.qa`** ;
- `scripts/ci/` — les contrôles que les workflows lancent ;
- `analysis/qa.py` — le gate ;
- `.claude/` — les Skills, dont `checkpoint`, la seule porte vers une
  action externe ;
- `docs/PREREGISTRATIONS.jsonl` — le registre append-only ;
- `docs/v5/FREEZE.json` — le gel, et **toute spécification dont il porte
  l'empreinte**, lue dans ce fichier à la base de la PR ;
- `docs/LIVRAISON.md` — cette règle : la réécrire n'étend pas l'autorité
  de celui qui la réécrit ;
- `CLAUDE.md` — le renvoi vers elle, lu à chaque session ;
- `scripts/cloture_livraison.py` — son application ;
- `tests/test_cloture_livraison.py` — ses preuves ;
- `tests/test_livraison_autorite.py` — la cohérence entre elle, `CLAUDE.md`
  et les Skills ;
- tout chemin qui nomme un secret (`.env`, `secret`, `credential`, `.pem`,
  `.key`).

**Les contrôles qui jugent une PR tournent depuis la branche de cette PR** :
laisser un candidat modifier seul son juge, c'est le laisser se juger.
Une exclusion touchée n'interdit pas la livraison ; elle en remet le merge
à une autorité explicite de Vincent.

### Juger, puis merger à la tête jugée

    python3 scripts/cloture_livraison.py <pr> --sha <tête jugée>
    gh pr merge <pr> --merge --match-head-commit <tête jugée>

Le programme lit GitHub et n'écrit rien : `0` permis, `1` refusé — chaque
motif nommé, tous à la fois —, `2` ignorance, `3` erreur du programme.
**Seul `0` autorise le merge** ; `2` n'est ni un refus ni un feu vert, il
se rejoue ; `3` se rapporte. Le
`--match-head-commit` rend la condition 1 atomique : si la tête a bougé
entre le jugement et le merge, GitHub refuse.

**Le jugement se vérifie après coup** : lancé sur une PR mergée, le
programme rejoue les conditions encore observables — tête, contrôles,
brouillon, revue, étiquettes, exclusions — et le bloc de clôture les porte.
Seule l'intégrabilité ne se relit plus : `--match-head-commit` et les
contrôles requis de la branche l'ont tenue au moment du merge.

La condition 6 (action externe) ne se lit pas sur GitHub : elle reste la
responsabilité de celui qui merge, et un doute vaut un STOP.

**Aucun nouveau gate** : ce programme ne tourne pas dans la CI, et le
contrôle des chevauchements avec les PR actives reste une vérification
légère au cadrage — pas un système de réservation.

## Le bloc de clôture — ce qui fait foi

Après le merge, le commentaire de clôture de la PR porte le bloc rendu par

    python3 scripts/cloture_livraison.py <pr>

déposé tel quel, entre son marqueur `<!-- cloture/1 -->` et sa clôture de
code. **Ses valeurs sont les seules autoritatives** : SHA jugé, contrôles
requis, état du merge, durées des jobs, minutes hébergées, appels au
modèle du gate, empreintes du brief, de l'artefact de mutation et du
manifeste — toutes lues sur GitHub ou calculées sur le contenu que GitHub
sert au SHA jugé. **La prose autour reste informative** et n'alimente
aucun état officiel. Une grandeur que GitHub ne sert pas vaut `null`,
jamais zéro.

**Deux délais, mesurés séparément :**

- **du scellement au merge** — depuis la date de commit de la tête jugée,
  le plus proche instant du scellement que GitHub conserve ;
- **du merge à la demande de checkpoint**, quand ce merge rend un
  checkpoint externe possible — jusqu'à la création de la première issue
  étiquetée `demande-checkpoint` qui cite le SHA du merge.

Le premier chantier qui rend un checkpoint externe possible **prépare et
soumet sa demande sous 24 heures**. **Soumettre une demande n'autorise
rien** : ni Telegram réel, ni testnet, ni exchange, ni clé, ni VPS
opérationnel, ni capital. L'action attend le GO correspondant de Vincent
et le Skill `checkpoint`.

**Ne jamais imprimer un secret** (`VPS_*`, jetons, valeurs de `.env`).

## Sévérité — deux classes, et une seule bloque

- **BLOCKER** : capital, secret, faux verdict, ordre ou position
  indéterminé, récupération impossible, violation de la spec gelée.
- **DETTE** : défaut réel sans effet démontré sur ces invariants.

Seul BLOCKER rend le check rouge. **En cas d'incertitude de
classification, BLOCKER.** Une dette se publie avec le comportement
concerné, le test manquant (ou la raison qu'aucun test n'existe), et le
checkpoint avant lequel elle doit être fermée.

## Le gate échoue FERMÉ — et il ne relit pas le code

**Trois issues, pas deux.** `analysis/qa.py` sort `0` PASS, `1` BLOCK et
`2` INCOMPLET — au moins un morceau n'a pas été jugé. Une abstention, un
verdict mal formé, une réponse vide, une API morte : aucun n'est un feu
vert. **Un gate qui passe quand il ne peut pas juger est décoratif.** Un
INCOMPLET se rejoue UNE fois sur le même SHA ; s'il persiste, il se
rapporte — il ne se contourne pas.

**Une abstention se redemande dans le gate, pas en rejouant le gate**
(mandat Vincent 2026-09-17, après #504). Un morceau qui ne rend aucune
ligne de verdict est redemandé **une seule fois**, avec les mêmes octets et
le même prompt, et le journal le dit. Un BLOCK explicite, un verdict mal
formé ou une panne ne se redemandent jamais ; une seconde abstention reste
INCOMPLET ; BLOCK et INCOMPLET se rapportent tous les deux. Aucun chemin
sans verdict écrit ne mène à PASS.

**Ce n'est pas `/code-review` une deuxième fois.** `/code-review` lit le
code ; le gate pose une seule question — *la preuve que ça marche est-elle
réelle, ou seulement affirmée ?* Le 2026-08-13, la relecture de code seule
aurait attrapé UN défaut sur sept ; les six autres étaient verts : 1192
tests passants, `health_check` à zéro, le cron qui tirait toutes les cinq
minutes. Rien n'était faux ; tout était muet.

**`/code-review` reste un OUTIL, pas une étape obligatoire** (précision
Vincent 2026-09-13). Il n'y a pas de revue systématique de plus : le seul
passage obligatoire avant merge est le gate. Savoir que l'outil répond à
une question que le gate ne pose pas suffit ; l'invoquer se décide au cas
par cas, sur un diff qu'on n'arrive pas à se relire.

**Un constat se corrige dans la même boucle** plutôt que dans une PR de
suite — le report est exactement la façon dont les six ont survécu.
**Sous réserve des STOP et des budgets déjà posés** : deux rounds maximum,
les plafonds de découpage, un arrêt franc au second blocage de la même
famille. Un constat qui ne tient pas dans ce qui reste ne se force pas
dans la boucle : il se nomme comme dette, avec son checkpoint de
fermeture, ou il rouvre le cadrage.

## Le même fait tenu à deux endroits

C'est la classe de défaut que ce dépôt paie en boucle — la note retirée de
la boîte de décision et laissée sur le graphique, l'exclusion ajoutée au
`health_check` et oubliée dans le runner. Le brief de tranche porte une
section **Surfaces jumelles** pour cela, et `docs/SURFACES.md` recense les
endroits où un même fait est rendu : le balayer dès qu'un fait affiché
change.

**Écrire un test de COHÉRENCE, pas un test de contenu.** « La légende dit
la même chose que la boîte de décision » tient ; « la légende contient X »
casse à chaque changement légitime sans rien attester.

### Surfaces jumelles du workflow

*Mandat Vincent 2026-09-17 : aucun document actif ne dépend plus d'un
rappel.* Une livraison qui touche une famille ci-dessous modifie **dans le
même diff** le document en face, et écrit son chemin dans la section
« Surfaces jumelles » de son brief ; `scripts/ci/tranche_brief.py` la refuse
sinon. La première ligne qui s'applique décide.

| famille de fichiers | document |
|---|---|
| `scripts/ci/tranche_brief.py` | `docs/LIVRAISON.md` |
| `scripts/ci/` | `docs/CI-LIMITS.md` |
| `.github/workflows/` | `docs/CI-LIMITS.md` |
| `analysis/qa.py` | `docs/LIVRAISON.md` |
| `deploy/run-qa.sh` | `docs/LIVRAISON.md` |
| `scripts/cloture_livraison.py` | `docs/LIVRAISON.md` |
| `scripts/devbox/` | `docs/DEVBOX.md` |
| `scripts/mutate_execution.py` | `docs/DEVBOX.md` |

**Le catalogue des mutations n'est pas le harnais** : une modification de
`scripts/mutate_execution.py` dont toutes les lignes tombent dans sa région
structurelle — de l'affectation `CARRIED` à la fin de l'affectation
`MUTATIONS`, lues par analyse syntaxique — n'exige pas `docs/DEVBOX.md`. Une
seule ligne hors de cette région l'exige.

Tout document actif modifié est, lui aussi, nommé dans « Surfaces
jumelles » :

- `CLAUDE.md`
- `docs/LIVRAISON.md`
- `docs/CI-LIMITS.md`
- `docs/DEVBOX.md`
- `docs/PILOTAGE.md`
- `docs/README.md`
- `.claude/skills/`

Le contrôle vérifie qu'un document **change et est nommé**, jamais que sa
prose est vraie : juger le sens du brief et du diff reste le rôle du gate
QA. Les égalités de contenu mécanique — commande de suite, familles de la
reprise, chemins gelés, cette table — sont tenues par
`tests/test_livraison_autorite.py`.

## Ce qui accompagne la livraison

- **Toute affirmation en forme de calendrier se vérifie avec `date -u`**
  avant d'être écrite. « Le prochain est lundi » écrit un jeudi a été une
  simple inattention, et elle a été publiée.
- **`CLAUDE.md` se met à jour dans le MÊME commit — quand, et seulement
  quand, la livraison change réellement** une décision, une convention ou
  l'état vivant. La mémoire projet s'entretient en livrant, pas sur
  demande. Ce n'est PAS une retouche obligatoire à chaque PR : une
  livraison qui ne change aucune de ces trois choses ne touche pas
  `CLAUDE.md`, et un diff documentaire ajouté pour honorer la règle est le
  défaut, pas la règle.
- **Le rapport commence par le résultat**, en français, le détail ensuite.

## Ce que la CI n'atteste jamais

Tout tourne sur doublures — `docs/CI-LIMITS.md`. Aucun code candidat ne
s'exécute sur le VPS avant le niveau de tests autorisé par l'architecture
validée. Aucun testnet, aucune clé, aucun capital sans un GO explicite de
Vincent : c'est l'objet du Skill `checkpoint`, et de lui seul.

## Les trois Skills

`tranche`, `preflight` et `checkpoint` portent les ÉTAPES de ce contrat,
et rien de plus : une règle recopiée dans un Skill diverge le jour où
l'une des deux copies change.

**Leur déclenchement — quand chacun s'invoque, et lequel ne s'invoque
jamais tout seul — est dans [`CLAUDE.md`](../CLAUDE.md)**, lu à chaque
session. Ce fichier-ci ne le redit pas.

Un Skill peut être oublié : c'est pourquoi aucune garantie de ce contrat
ne repose sur son invocation. `scripts/ci/tranche_brief.py` tourne dans la
CI, avant toute installation, et sur le VPS, avant tout appel au modèle du
gate — et fait ÉCHOUER le job.
