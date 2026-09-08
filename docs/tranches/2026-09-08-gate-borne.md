---
resultat_executable: le gate juge en six morceaux sémantiques au plus, sans jamais lire un artefact généré
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 300
branches_non_nominales: 7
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

`analysis/qa.py` retire du découpage les artefacts d'un **registre nommé**,
groupe le reste par unité sémantique (une unité de production, ses tests
directs, les documents normatifs strictement liés), et rend au plus six
morceaux. Le journal dit **ce qui n'a pas été envoyé et qui le vérifie à la
place**. Chaque constat porte sa classe, BLOCKER ou DETTE ; seul BLOCKER
rend le check rouge. L'usage Anthropic du run est publié à la fin.

## Chemin d'erreur

Sept actions correctives distinctes, et toutes bloquent :

1. **régénérer l'artefact** — son garde a disparu du fichier de tests ;
2. **tuer une survivante** — un `detected: false` publié ;
3. **découper la livraison** — plus de six morceaux après groupement ;
4. **corriger un BLOCKER** — le verdict du modèle ;
5. **réparer le gate** — verdict illisible, réponse vide, API morte ;
6. **alléger le lot** — plus de douze fichiers, ou une ligne qu'aucun
   découpage ne fait tenir ;
7. **reclasser** — un `[BLOCKER]` suivi d'un `PASS` est une contradiction,
   lue comme un blocage.

Les quatre premières tombent **avant le premier appel modèle** : c'est le
seul endroit où l'économie se joue encore.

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

**Bloqueur, livré ici** : exclusion et vérification mécanique des
artefacts, groupement sémantique borné à six, classes BLOCKER/DETTE,
publication de l'usage Anthropic, suppression du fichier `ship` et
repointage de ses **trois** lecteurs mécaniques, réduction de
`PILOTAGE.md` à son rôle d'état courant.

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

`tests/test_qa_gate.py`, **14 scènes ajoutées**, 77 vertes en tout. Ce
qu'elles feraient tomber :

- envoyer l'artefact au modèle → deux scènes tombent (le contenu du
  fichier réapparaît dans ce qui est transmis) ;
- exclure sans nommer qui vérifie → la scène du journal tombe ;
- exclure un artefact dont le garde a disparu → la scène du registre
  tombe, et elle vérifie qu'**aucun appel** n'a été payé ;
- accepter un `detected: false` → la scène de la survivante tombe ;
- vérifier un artefact que le diff ne touche pas → la scène de l'artefact
  intact tombe (le gate juge une livraison, pas l'arbre) ;
- séparer un module de son test → la scène du voyage groupé tombe ;
- dépasser six morceaux sans refuser → la scène du plafond tombe ;
- perdre, dupliquer ou réordonner une ligne au groupement → la scène de
  reconstruction **octet pour octet** tombe ;
- rendre rouge sur une DETTE seule, ou vert sur un `[BLOCKER]` → deux
  scènes de sévérité tombent ;
- inventer une colonne « thinking » → la scène qui l'interdit tombe.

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
