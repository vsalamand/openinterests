---
resultat_executable: le contrat de livraison borne l'effort de preuve d'une unité par ce qu'elle protège, et gèle la machine de livraison jusqu'au premier aller-retour réel
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 0
branches_non_nominales: 0
budget_semantique: 2
base_integree: 252662cd6a9bbec20d18489a503aa48c0f4319f7
fichiers_declares: 4
---

# Tranche — Borner l'effort de preuve, geler la machine de livraison

*Mandat Vincent du 2026-09-18, après l'analyse d'efficacité du projet.
**Round correctif unique**, après revue indépendante ChatGPT sur la tête
`ccc5a31` : verdict GO WITH CONDITIONS, trois corrections bornées —
distinguer capital financé et impact maximal plausible, élargir la seule
seconde exception du moratoire, séparer les deux populations de mesure.
Périmètre inchangé, aucune preuve retirée.
Seconde des deux livraisons du paquet ; la première a remis
`docs/PILOTAGE.md` à une page. **Aucune ligne de production** : deux
documents. Marges : 0 ligne sur une cible de 300 · 4 fichiers sur un
plafond de 12 · 2 morceaux de revue sur un budget de 6. **Cette livraison
ne se merge pas seule** : elle modifie `docs/LIVRAISON.md` et `CLAUDE.md`,
exclus du merge autonome — l'arbitrage est celui de Vincent.*

**Capital financé : aucun. Impact maximal plausible : aucun** — elle
n'exécute rien, ne touche aucun capital, aucune clé, aucun réseau, et ne
porte aucune garantie de sûreté. C'est la première application de la règle
qu'elle écrit, dans sa forme corrigée à deux grandeurs.

## Incertitude décisionnelle réduite

**Jusqu'où une unité doit-elle se prouver ?** Aucune règle ne répondait, et
l'absence de réponse a une direction : faute de borne, la preuve croît
toujours, parce que chaque garantie est défendable seule et qu'aucune n'est
jamais comparée à son enjeu. Les mesures du dépôt au 2026-09-18 le donnent
sans ambiguïté — 14 730 lignes de moteur d'exécution, 30 248 lignes de
tests qui l'importent, 59 751 pour la suite entière, et un capital financé
de 50 dollars au plus. Ce plafond est un capital, jamais une mesure
d'impact : la règle le dit désormais en toutes lettres.

Seconde question, du même défaut : **quand la machine de livraison
cesse-t-elle de se servir elle-même ?** Deux populations, jamais un même
dénominateur : **100 commits de fusion** entre le 3 et le 18 septembre
d'une part ; **97 branches uniques classées à la main par sujet** d'autre
part, dont **44** portaient sur la CI, le gate, les seuils, le manifeste,
les marqueurs, le harnais ou le cadrage. Aucun de ces travaux n'est faux ;
leur somme est le problème.

## Métrique primaire

La **vitesse d'amélioration de R** (`ROADMAP-V5.2` §1.0bis). Aucune preuve
de trading, aucun paramètre, aucun code n'est touché. La règle protège la
capacité du projet à avancer : elle rend explicite un arbitrage qui se
faisait jusqu'ici par défaut, toujours du même côté.

## Chemin nominal

Deux sections neuves dans `docs/LIVRAISON.md`, insérées avant « Sceller,
contrôler, puis seulement payer ». La première demande au brief de publier,
en une ligne, ce que l'unité protège et son ordre de grandeur, et donne une
table de trois bandes d'exposition disant ce qui se justifie seul et ce qui
demande un argument. La seconde interdit, jusqu'au premier aller-retour
réel, toute livraison dont le sujet est la machine de livraison — deux
exceptions nommées. `CLAUDE.md` gagne le pointeur vers les deux, et rien de
plus.

## Chemin d'erreur

La seule erreur possible est une **contradiction avec la spécification
gelée**. Elle est fermée par écrit, en tête de la règle : §2ter,
§2quinquies, les quatre classes de preuve, l'approbation humaine et les
quatre verdicts d'un run d'acceptation sont inchangés ; l'invariant 10/19
interdit qu'un protocole gelé s'allège pour faire passer un critère, et
seule une révision hashée décidée par Vincent le pourrait. La portée de la
règle est bornée aux tranches à venir, ce qui la rend incapable
d'invalider un résultat acquis.

Seconde erreur possible et fermée de la même façon : croire que la règle
autorise à retirer une preuve existante. Le texte dit l'inverse en toutes
lettres — elle borne ce qu'on ajoute, jamais ce qui est déjà tenu.

## Interruption

Les deux fichiers sont suivis ; une écriture interrompue se défait par
`git checkout -- docs/LIVRAISON.md CLAUDE.md`. Aucun état hors du dépôt,
aucun artefact généré, aucun verrou.

## Reprise

Relire `git show 6345999:docs/LIVRAISON.md` et ce brief : le texte à
insérer y est décrit section par section, et son point d'ancrage est nommé.
Rien d'autre à reconstituer.

## Surfaces jumelles

**Documents actifs modifiés, nommés comme la règle l'exige** :
`docs/LIVRAISON.md`, `CLAUDE.md`.

Le fait tenu à deux endroits est la **règle de livraison elle-même**.
`docs/LIVRAISON.md` en est la source autoritative ; `CLAUDE.md` y renvoie
sans la recopier — c'est la discipline déjà écrite au contrat, « une règle
écrite à deux endroits diverge le jour où l'un des deux change ». Le
pointeur ajouté à `CLAUDE.md` résume la portée et nomme les deux
exceptions ; il ne reproduit ni la table des bandes d'exposition, ni les
mesures, ni la clause de non-modification de la spec gelée.

Aucune famille de `scripts/ci/`, `analysis/qa.py`, `deploy/run-qa.sh`,
`.github/workflows/` ni `scripts/devbox/` n'est touchée : la table des
surfaces jumelles du workflow n'a donc aucun autre document à exiger. C'est
voulu — un moratoire qui modifierait le code du contrôle pour se faire
respecter s'appliquerait à lui-même.

## Doubles nécessaires

Aucun. Cette unité n'exécute rien et n'a aucune interaction à doubler.

## Bloqueur MVP contre dette

**Bloqueur du MVP 0** : rien. Cette unité ne débloque aucun ordre.

**Dette nommée, avec son point de fermeture** : la ligne d'exposition est
une publication en prose et n'est tenue par aucun contrôle ; un brief qui
l'omet passe. C'est délibéré aujourd'hui — l'ajouter aux sections exigées
par `scripts/ci/tranche_brief.py` serait une livraison dont le sujet est la
machine de livraison, donc la première chose que le moratoire interdit.
Fermeture : à la levée du moratoire, c'est-à-dire au premier aller-retour
réel, et seulement si les briefs de l'intervalle montrent que l'oubli est
fréquent.

## Tests d'effet attendus

Aucun test neuf, et c'est le cœur de cette unité plutôt qu'une omission :
le seul test qu'on pourrait écrire vérifierait qu'une chaîne de caractères
figure dans un document, c'est-à-dire un test de contenu là où le contrat
exige des tests de cohérence. Le texte serait alors tenu à deux endroits —
exactement la classe de défaut que le contrat combat.

Les tests existants qui tomberaient si la livraison cassait quelque chose
ont été exécutés :
`python3 -m pytest tests/test_livraison_autorite.py -q` → **36 passés**,
qui tiennent les égalités mécaniques du contrat (commande de suite,
familles de la reprise, chemins gelés, table des surfaces jumelles) et
vérifient que `CLAUDE.md` ne porte aucun état volatil.

## Règle d'arrêt

Abandonner plutôt que sauver si la règle exige, pour être appliquée, de
modifier `scripts/ci/tranche_brief.py`, `analysis/qa.py` ou un workflow :
une borne au coût de la machine qui coûte une livraison de machine s'est
retournée contre son objet. Abandonner aussi si le gate rend deux fois un
BLOCK fondé de la même famille — arrêt franc, pas de troisième round.

## Garanties et preuves

### Les plafonds publiés par le contrat restent ceux que la CI applique
- preuve: `tests/test_livraison_autorite.py::test_les_plafonds_publies_sont_ceux_que_la_ci_applique`, `tests/test_livraison_autorite.py::test_la_correspondance_publiee_est_celle_que_le_controle_applique`
- exécution: suite CI
- fichiers: `docs/LIVRAISON.md`, `CLAUDE.md`
- autorité: Vincent

### La mémoire projet ne gagne aucun état daté qui se périmerait en silence
- preuve: `tests/test_livraison_autorite.py::test_la_memoire_projet_ne_porte_aucun_etat_volatil`
- exécution: suite CI
- fichiers: `CLAUDE.md`
- autorité: Vincent

### La spécification gelée n'est ni modifiée ni contredite
- scénario: aucun fichier gelé dans le diff, et la portée écrite en tête de la règle
- commande: `git diff --cached --name-only 6345999 -- docs/MACHINE-V2.md docs/ROADMAP-V5.2.md docs/v5/FREEZE.json docs/EXPERIMENT-2-PROPOSAL.md | wc -l`
- attendu: `0` — aucun de ces quatre chemins n'entre dans le diff ; la règle borne les tranches à venir, et l'invariant 10/19 est cité dans son propre texte
- exécution: machine de développement
- fichiers: `docs/LIVRAISON.md`
- autorité: Vincent
