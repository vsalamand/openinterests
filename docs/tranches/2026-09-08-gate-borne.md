---
resultat_executable: rien de non cadré ni de non vérifié n'atteint la CI, et le gate juge en six morceaux au plus sans lire un artefact généré
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 300
branches_non_nominales: 8
budget_semantique: 6
---

# Tranche — le gate cesse de payer ce qu'il ne peut pas juger

## Incertitude décisionnelle réduite

*Le contrôle qualité peut-il rendre un verdict utile sans lire 1 308 lignes
d'artefact généré ni consommer 25 appels ?* Mesuré sur l'unité B2 : 25
morceaux, dont **neuf** sont des fragments de `MUTATION-EXECUTION.json` —
153 278 caractères, 47 % du volume envoyé au modèle, sur lesquels neuf
verdicts « PASS, mais je ne peux rien conclure de ce fragment » ont été
rendus et payés.

## Métrique primaire

Métrique 2, *time-to-first-real-risk*. Cibles du mandat : morceaux 25 → 6,
lignes d'artefact envoyées 1 308 → 0, appels −70 % au moins, contrôle
qualité 16 min → 6 min. Ce qui est protégé et ne bouge pas : capital,
secrets, ordres indéterminés, mise à plat, récupération — aucun de ces
invariants n'est touché par un changement de découpage.

## Chemin nominal

`analysis/qa.py` retire du découpage les artefacts d'un **registre nommé**
et rend au plus six morceaux — au-delà, refus sur la forme. Le journal dit **ce qui n'a pas été envoyé et qui le vérifie à la
place**. Chaque constat porte sa classe, BLOCKER ou DETTE ; seul BLOCKER
rend le check rouge.

Et **avant le push**, le même script qui valide le brief refuse un test
d'effet nommé mais absent, une forme de secret dans le diff, et un nombre
de morceaux réels supérieur au budget déclaré — comptés par le découpeur
du gate lui-même.

## Chemin d'erreur

Six actions correctives distinctes, et toutes bloquent :

1. **écrire un brief**, **n'en garder qu'un**, **corriger l'en-tête**,
   **remplir un champ ou une section** — le cadrage ;
2. **découper la tranche** — lignes de production réelles > déclarées ;
3. **retirer un secret** du diff ;
4. **découper encore** — morceaux réels > `budget_semantique` ;
5. **corriger un BLOCKER** — le verdict du modèle ;
6. **réparer le gate** — verdict illisible, réponse vide, API morte, plus
   de six morceaux, plus de douze fichiers, ligne indécoupable.

Les quatre premières tombent **avant le premier appel modèle**.

## Interruption

Le gate n'écrit rien dans l'arbre de production (propriété déjà tenue par
`test_the_gate_never_writes_the_production_tree`). Interrompu entre deux
morceaux, il ne laisse aucun verdict partiel : le verdict n'existe qu'à la
dernière ligne, et son absence est lue comme un blocage.

## Reprise

Relancer le gate sur le même SHA rejuge le même diff : aucune mémoire
entre deux passages, aucun cache de verdict (explicitement hors périmètre
par le mandat). Le coût d'une reprise est donc connu d'avance : le nombre
de morceaux publié au passage précédent.

## Surfaces jumelles

- le registre des artefacts mécaniques (`qa.py`) et les tests qui les
  gardent (`tests/test_execution_core.py`) — le registre **nomme** ses
  gardes et refuse d'exclure un artefact dont un garde a disparu ;
- `budget_semantique` déclaré dans le brief et morceaux réellement produits
  — le préflight confronte les deux ;
- le plafond de douze fichiers (`qa.py`) et la spec gelée
  (`MACHINE-V2.md` §2quater.6) — **inchangés**.

## Doubles nécessaires

Le modèle est doublé par une fonction `call` injectée, **stricte** : elle
enregistre chaque appel, et un appel non déclaré par le scénario fait
échouer le test au lieu de rendre un PASS plausible. Aucun appel réel à
l'API dans la suite.

## Bloqueur MVP contre dette

**Bloqueur, livré ici** : exclusion des artefacts du contenu envoyé au
modèle et résumé fermé à cinq champs, plafond de six morceaux, classes
BLOCKER/DETTE,
préflight déterministe avant le push (tests d'effet, secrets, morceaux
réels), clôture non bloquante, `CLAUDE.md` sans état périmé, suppression
du fichier `ship` et repointage de ses **trois** lecteurs mécaniques.

**Dette déclarée, à fermer avant le premier checkpoint externe** : porter
les contrôles de préflight AVANT le push (correspondance chemin → test
d'effet, doubles stricts, tests non vacuaires, scan de secrets, morceaux
réels ≤ `budget_semantique`, compteur des trois échecs). Mesuré : ils
demandent plus de 300 lignes de production à eux seuls, donc **une tranche
à eux**. Les y forcer ici ferait dépasser le plafond que cette livraison
fait justement appliquer. Aujourd'hui ces propriétés sont tenues par les
six questions du gate APRÈS le push ; `.claude/skills/preflight/SKILL.md`
le dit en clair plutôt que de les promettre.

## Tests d'effet attendus

**Le gate** — `tests/test_qa_gate.py` : l'artefact ne repart pas au modèle ;
le résumé se limite aux **cinq champs** et ne nomme ni survivante ni garde ;
un artefact illisible ne fait pas tomber le gate, qui ne l'ouvre pas ; plus
de six morceaux refuse sur la forme sans payer un appel ; une DETTE seule ne
rougit pas, un `[BLOCKER]` concluant `PASS` bloque.

**Le préflight** — `tests/test_tranche_brief.py` : brief absent, deux briefs
ajoutés, section vide, plafond dépassé, lignes réelles > déclarées, clé
privée et forme `.env` refusées, sha256 de manifeste ignoré, scan couvrant
aussi `tests/`, clôture d'un brief déjà mergé acceptée, morceaux réels >
budget refusés.

Chaque propriété conservée a été vérifiée **en la cassant** : la mutation
fait tomber la scène, et pour la bonne raison.

**Ce qu'aucun de ces tests ne prétend établir** : qu'un test est vivant,
pertinent ou discriminant. La discriminance d'un test est établie
uniquement par les mutations ciblées du préflight — casser la propriété
doit faire tomber le test pour la bonne raison. Elle n'est établie ni par
le contrôle qualité ni par le statut `passed` de pytest.

## Règle d'arrêt

Si les cibles chiffrées exigeaient de retirer, sauter ou affaiblir un test,
la tranche s'arrête. Si le plafond de 300 lignes de production est atteint
avant que les contrôles de préflight décidables soient tous écrits, ils
partent en dette nommée — la tranche ne se découpe pas en une troisième PR
sans arbitrage de Vincent.

## Clôture

*Six lignes, remplies au merge. Les deux dernières demandent un jugement
humain : Vincent les renseigne, Claude ne les invente pas.*

cycles_ci: (à remplir au merge)
delai_push_merge:
constats_tardifs:
cout_anthropic:
interventions_vincent: (Vincent)
blocages_injustifies: (Vincent)

## Dettes enregistrées par ce hard stop

1. **La phrase d'autorité manque dans `docs/CI-LIMITS.md`.** Elle est dans
   la docstring du gate et dans le Skill `preflight` ; le troisième
   emplacement demandé aurait été un **treizième fichier** sous un plafond
   gelé de douze. Texte exact à porter :
   « La discriminance d'un test est établie uniquement par les mutations
   ciblées du préflight — casser la propriété doit faire tomber le test
   pour la bonne raison. Elle n'est établie ni par le contrôle qualité ni
   par le statut `passed` de pytest. »
2. **Aucun test du dépôt n'exige zéro survivante.** La campagne le publie,
   les empreintes disent sur quoi elle a porté, rien ne relit ce qu'elle a
   trouvé. Le gate ne le fera pas — tout calcul de validité appartient à la
   suite —, donc l'assertion manque dans `tests/test_execution_core.py`.
   Comportement concerné : un `detected: false` publié passerait inaperçu.
   À fermer avant le premier checkpoint externe.
