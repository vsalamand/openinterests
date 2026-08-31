# Réponse à la revue de la semaine — session Fable du 2026-08-15

**Entrée** : `docs/REVUE-SEMAINE-2026-08-15.md`, plus une relecture
directe du code (deux passes d'exploration, la suite de tests exécutée :
1420 verts, 3 skips). Ce document répond aux questions que la revue
laisse ouvertes et enregistre les findings nouveaux. Les propositions
qui en découlent sont dans le rapport de session ; celles qui exigent un
siège comex le nomment.

---

## 1. Les chiffres du §3 — oui, d'autres ne se réconcilient pas

**Le débit.** La ligne dit « 4,67 résolutions/jour sur 3 jours ».
Aucune population du tableau ne donne ce chiffre : 44 résolutions
(17 raw + 27 null) sur 3 jours font 14,7/jour ; 17 raw seules font
5,7/jour. La seule arithmétique qui tombe juste est **14 ÷ 3 = 4,67 —
les cartes NOTÉES, pas les résolutions**. Le libellé et la population
ne disent pas la même chose : c'est la classe
numérateur/dénominateur que la revue elle-même signale (le 4 %).
À confirmer sur le VPS, mais l'étiquette est fausse dans au moins une
des deux lectures.

**Les bumps.** Trois comptes coexistent pour la même grandeur :

| compte | valeur | source |
|---|---|---|
| lignes datées attrapées par `bumps_in_window` | **21** | vérifié : la regex de `analysis/optimise.py` rejouée sur `docs/RULESET.md`, fenêtre 08-08 → 08-15, identique aux trois derniers commits |
| « bumps de ruleset » dans la revue | **14** | §7 de la revue |
| bumps de VERSION réels (2.3→2.8, swing-2.3, câblages T) | **~12** | lecture manuelle du changelog |

La cause : `bumps_in_window` compte **toute ligne datée** du changelog —
morts, re-mesures P3, câblages de groupes témoins — comme un « bump ».
L'instrument mesure un fichier de prose avec une regex : éditer la
prose change la « mesure ». Et la conclusion « quatorze bumps rendent
le compteur de R vide de sens » est trop dure : les câblages de
groupes témoins ne contaminent pas le R produit (ils sont témoins par
construction), et la clé de cohorte fait que l'évidence s'accumule PAR
version. Le vrai problème d'attribution est réel mais plus petit que
le chiffre affiché.

**Le mot « débit » et le mot « bump » cachent chacun une distinction**
— trois populations sous « débit » (résolutions, cartes notées, setups
sélectionnés/jour), trois événements sous « bump » (version, mort ou
re-mesure, câblage témoin). C'est la réponse à la question du §8 : oui,
il y a d'autres mots maison qui fusionnent des choses distinctes, et
les deux se sont trouvés par réconciliation de comptes voisins.

## 2. L'étape 7 (§7) — la conclusion « 6/7 sans métrique » n'est pas établie

Lecture du code (`analysis/optimise.py`, `stage_readings`) :

- Les étapes **2 et 3 rendent « non mesurée » EN DUR**, quel que soit
  l'état du monde.
- L'étape 1 ne rend une mesure que si `data/idea_pool.jsonl` est
  présent et non vide **là où le script tourne**.
- Les étapes 4, 5 et 6 ne rendent une mesure que si le journal
  `filtered_cards.jsonl` porte une cohorte résolue — or l'étape 6
  rend TOUJOURS une chaîne (« X terme(s) calculé(s) ») dès qu'une
  cohorte existe. Le laboratoire porte 44 résolutions : si le rapport
  avait lu ce journal, l'étape 6 au moins serait mesurée.

Donc « six étapes sur sept sans métrique » implique que la première
exécution n'a **pas vu le journal** (tournée hors VPS, ou avant
synchronisation) — le même mode de défaut que la règle de sélection le
même jour : l'instrument regarde au mauvais endroit et rend un résultat
d'apparence normale. Par ailleurs des métriques d'étape EXISTENT que le
tableau ne lit pas : `dropped_axis_gate.jsonl` et le funnel pour
l'étape 4, le replay des cinq politiques (`book.py`) pour l'étape 5, la
progression vers `N_FRONTIER_MIN` pour le verdict. Le constat honnête
est : **les métriques existent en majorité, c'est le tableau de
l'étape 7 qui ne les lit pas encore.**

## 3. Les erreurs du §6 — la cause commune, et le garde-fou sans l'agent

Les classes (inattention, affirmation avant vérification, doubles
implémentations, tests tautologiques, assertions sur du texte source)
ont une cause commune plus profonde que « lots trop gros » :
**l'agent est vérifié par des artefacts que l'agent écrit lui-même, et
rien d'indépendant ne les exécute.** Vérifié dans le repo :

- **Aucun workflow n'exécute pytest.** 1 420 tests, 24 500 lignes de
  tests, et la seule invocation est une ligne de prose dans le skill de
  ship. Un merge où l'agent saute l'étape passe sans trace.
- **`report.yml` jette le code de sortie de `health_check.py`** (137
  checks, promesse « exit 1 = FAIL » — rien ne le lit), et ce workflow
  n'est pas planifié : il ne tourne que si l'agent touche le marqueur.
- **85 des 137 checks de `health_check` grep du texte source**, pas un
  effet — la classe que le fichier dénonce lui-même en commentaire.
- **~20 `|| true` dans les runners**, dont `select_min_read.py` (la
  lecture pré-enregistrée du seuil) : un crash y devient une section
  vide dans un log, indiscernable d'un jour sans données.

Le garde-fou qui tourne **sans l'agent** existe déjà à moitié — il faut
le brancher, pas l'inventer : (1) un job CI qui exécute pytest sur
chaque PR, bloquant ; (2) `report.yml` planifié quotidiennement avec
les codes de sortie honorés (health_check + smoke qui échouent =
rouge visible) ; (3) un check de **réconciliation** quotidien qui
recompte depuis les journaux les paires de comptes voisins (émis vs
résolus, notées vs doublons, score vs règle complète) — le détecteur
de défauts le moins cher du projet, automatisé. Point (1) et (2) sont
des décisions d'architecture : **siège CTO d'abord** (clause du
2026-08-13).

## 4. Findings nouveaux de cette relecture (à corriger)

1. **`analysis/prereg_read.py` ré-implémente la règle de sélection.**
   `score_split` = `sel_score >= seuil`, appliqué aux QUATRE entrées du
   registre — y compris la quatrième, dont l'hypothèse déclarée est la
   règle complète de production (veto de structure + minimum d'axes +
   part de 4/6). C'est le défaut R corrigé dans `r_attribution` LE MÊME
   JOUR, reproduit dans l'instrument au statut le plus élevé (le
   readout confirmatoire), et il tourne chaque matin dans `run-daily`.
   Correction : l'entrée règle-complète doit évaluer via
   `select_verdict` importé ; les entrées score-seul peuvent garder le
   seuil nu (il est fidèle à ce qu'elles déclarent).
2. **Deux sources de vérité pour le tampon de ruleset.**
   `cards/ruleset.py` dit `intraday-1.0` ; `scripts/intraday_scan.py`
   porte son propre `RULESET_ID = "intraday-2.8"`. Le tampon est la clé
   de cohorte : deux constantes indépendantes pour la même clé, c'est
   la surface jumelle dans la donnée la plus structurante du projet.
3. **`docs/RULESET.md` a dérivé de son code** : les en-têtes de section
   disent 2.2 et 1.0 pendant que le changelog porte 2.3→2.8 ;
   `swing-2.3` (valeur active du code) n'a pas de section. Le péché
   que le fichier nomme lui-même — la dérive silencieuse — dans le
   fichier qui le nomme.
4. **`bumps_in_window` surcompte** (21 contre ~12 réels) — voir §1.
   Correction candidate : compter les **tampons de version distincts
   sur les cartes émises dans la fenêtre** (le journal, la vérité de
   production) au lieu d'une regex sur la prose.
5. **37 tests de chart passent par skip silencieux** hors VPS, et
   l'installation de chromium est en `|| true` — la classe V-57 déjà
   payée, toujours ouverte à l'échelle du fichier.
6. **Dette de duplication mesurée** : trois générations de détecteurs
   (2.0 partiellement vivant, 2.1 mort mais importé par son replayer,
   2.2+ vif), deux replayers de gate jumeaux, `MIN_STOP_PCT` défini
   deux fois, trois frictions (`read.py`, `replay.py`,
   `intraday_gate.py`), trois implémentations de stats de funnel/cohorte
   (`r_attribution.funnel`, `round1_readout._funnel`,
   `weekly_report._cohort_stats`). Le test anti-ré-implémentation ne
   scanne que `analysis/` : les doublons DANS `src/` lui sont
   invisibles.

## 5. Compatibilité des sept décisions du 15 août (§9)

Vérifiée par lecture croisée : pas d'incompatibilité dure. Deux
tensions à connaître : `cap5` (politique vive) vit côté laboratoire
pendant que le produit lecteur est en shadow — cohérent, mais le
dashboard doit dire clairement que la courbe du compte en paper trading
mesure le laboratoire, pas le produit publié ; et « consulter le siège
avant toute proposition » frotte avec « run long » — la clause est déjà
bornée aux PROPOSALS, la friction est acceptable.

## 6. Ce que cette relecture confirme de bon

Pour l'équilibre du dossier : la doctrine écrite est exceptionnellement
nette (les en-têtes de `health_check`, `test_no_reimplementation`,
`RULESET.md` nomment exactement les défauts que ce document liste) ; le
pivot vers le cycle et le R est le bon ; le shadow était la seule
position défendable ; la mise en réconciliation des comptes voisins —
la méthode de la revue — a encore produit ici les deux findings les
plus utiles (débit, bumps). Le déficit n'est pas de lucidité, il est
d'**exécution automatique de la doctrine** : les garde-fous existent en
prose et en code, et rien ne les fait tourner sans l'agent.
