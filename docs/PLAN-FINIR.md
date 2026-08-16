# Le plan pour finir — écrit à partir des réponses du comex

**Source** : `docs/consult/2026-08-15-throughput-question-answers.md`
(4 voix sur 4, notes 2/5 · 2/5 · 2/5). Ce document n'invente rien : chaque
phase cite le siège qui l'a demandée. Un seul arbitrage revient à Vincent,
il est en tête.

---

## 0. Ce que le comex a dit, en trois phrases

1. **La priorité est inversée** (4/4). Le produit lecteur perd
   −0,473R/trade et un contrôle mécanique 2R le bat (−0,166R). Régler la
   sélection du laboratoire pendant que le lecteur perd est le mauvais
   ordre.
2. **Le vrai défaut n'est ni le débit ni le seuil** : c'est une *rupture
   de chaîne causale* entre « candidat » et « mesuré » — `axis_gate` tue
   sans trace, et l'attribution lit le mauvais groupe. **Un problème de
   définition de population avant un problème d'alpha.**
3. **Mesurer d'abord, régler ensuite.** Reconstruire les règles de
   sélection avant d'avoir réparé la lecture qui les mesure est la dérive
   que le CEO signale nommément.

---

## ARBITRAGE — le seul, et il est à Vincent

**Le produit lecteur continue-t-il de publier pendant la réparation ?**

Les quatre voix disent geler ou passer en shadow. C'est une décision de
périmètre produit, donc elle n'est pas à l'agent.

| option | ce que ça coûte | ce que ça évite |
|---|---|---|
| **A — shadow** (recommandé 4/4) | plus de brief publié ; les cartes continuent d'être émises et résolues, sans destinataire | d'accumuler du R négatif et d'approcher l'auto-arrêt à −15R |
| **B — continuer** | −0,47R/trade continue de courir ; la cohorte v1 est à −14,97R contre une ligne d'auto-arrêt à −15R | rien n'est interrompu côté lecture |
| **C — réaligner sur le contrôle** (Gemini) | le produit publie la géométrie mécanique 2R, qui perd moins | garde un flux lecteur sans le lire perdant |

**Défaut si tu ne tranches pas : B**, parce qu'arrêter un produit sans
qu'on me le demande dépasse ce que l'agent décide seul.

---

## PHASE 1 — réparer la chaîne (≈ 1 jour, aucun arbitrage)

Demandée par le CTO dans les quatre voix. Rien ici ne touche un seuil.

**1.1 — Journaliser `axis_gate`.** C'est la seule vraie perte de
capture : un setup tué faute de donnée n'existe nulle part, donc « pas
d'alpha » et « pas de données » sont aujourd'hui indiscernables.
Forme retenue — **majorité 3 voix contre 1** : un enregistrement
**séparé**, `dropped_axis_gate`, avec `missing_axes`, `reason`, `asset`,
`family`, horodatage, **exclu explicitement de toute métrique R**.
*Pas* de carte `raw` à axes `None` : Claude, Gemini et ChatGPT disent que
ça contamine les dénominateurs et le résolveur (Grok était pour, il est
minoritaire et le risque qu'il ignore est nommé par les trois autres).

**1.2 — Asserter détection == émission.** Le CTO conditionne mon §2 à
cela : « le §2 tient *si* l'émission `raw` est inconditionnelle
post-détection ». Un test qui échoue si un chemin de code peut détecter
sans émettre.

**1.3 — `r_attribution` dérive l'étape sélection du `sel_score`** sur
la population `raw`, et cesse de lire le groupe `selected`. Le groupe
`selected` **n'est pas supprimé** — il garde une valeur d'archive
d'émission (fills, dédoublonnage), et le CTO dit explicitement « cessez
de le lire, ne le supprimez pas encore ».

**1.4 — Vérifier ce que `selected` encode d'autre.** VÉRIFIÉ le
2026-08-16, par lecture du code (scripts/intraday_scan.py) : le jumeau
est un `dict(setup)` pur — même géométrie, même expiry, même clé
d'épisode que le raw (le bras fait partie de la clé, symétriquement).
Aucune règle propre : pas d'anti-chevauchement, pas de cap, pas de
dédoublonnage spécifique. C'est un duplicata mort de la décision de
seuil ; conformément à la consigne du CTO il reste émis comme archive,
et la lecture l'ignore déjà (`derive_arms` → « jumeau (archive) »).
Rien à migrer sur `raw`. L'énoncé d'origine, pour mémoire : si ce n'est que le
seuil, c'est un duplicata mort ; s'il porte du dédoublonnage ou de
l'anti-chevauchement, ces règles deviennent des champs sur `raw`
(ChatGPT). À trancher par lecture du code, pas par supposition.

## PHASE 2 — verrouiller le protocole AVANT de décider (≈ ½ jour)

Demandée par Risk dans les quatre voix, et elle contraint la suite.

**2.1 — Le script de diagnostic d'aujourd'hui est étiquetée EXPLORATOIRE.** Risk est
unanime sur le fond : regarder la *performance par seuil* grille la
prétention confirmatoire sur ces 17 cartes. Aucune décision ne sortira
d'elles.

**2.2 — Un registre immuable de protocole figé avant test** : seuil, population,
exclusions, métriques, horodatage. Tout seuil candidat n'est jugé que sur
des cartes **futures**, out-of-sample.

## PHASE 3 — reconstruire la sélection (après 1 et 2)

Le CPO donne les quatre points, et l'ordre compte :
(i) définition du « setup candidat » **incluant `axis_gate`** ;
(ii) calibration du score sur un **set gelé** ;
(iii) séparation **train/test temporelle** ;
(iv) métrique orientée lecteur : **R/trade net de frictions**.

C'est ici que « revoyons les règles de sélection » se fait — après la
réparation, pas avant. Le score de confluence actuel n'a jamais été
mesuré : il a été choisi.

## PHASE 4 — le compteur démarre

**RÉVISÉ le 2026-08-16** (Vincent : *« 4 semaines c'est trop… À la
semaine »* ; comex 4/4, verrous adoptés — voir
`consult/2026-08-16-weekly-cadence-phase3-answers.md` et
`INTRADAY-CYCLE.md` §7, la version de référence) : les critères sont
**événementiels, N-gatés**, plus calendaires. Lecture chaque dimanche
sur le journal cumulé ; un critère tombe quand son N tombe :

- **Premier terme dominant** : première lecture dominicale lisible
  (8 résolutions par côté) où un terme domine.
- **Levier jugé** : à la première lecture lisible suivante de son
  groupe contrefactuel.
- **Produit vs flux nu** : N poolé ≥ 40, sans date.

Barre de persistance avant tout bump de la règle vive : **3 lectures
lisibles consécutives OU N ≥ 16 par côté** (option B, arbitrage de
Vincent). Au débit mesuré (13 instruments), le premier terme lisible
est attendu en **1 à 2 semaines** — le calendrier de 4 semaines était
conservateur, et surtout il était la mauvaise forme de porte.

La phase 3 démarre en parallèle, sans attendre : calibration par axe
exploratoire immédiate, recalibrée chaque dimanche
(`analysis/axis_calibration.py`), règle candidate figée au registre à
la promotion seulement.

## Ce qui reste hors plan, et pourquoi

- **L'étape 5 (exécution simulée)** est câblée : le livre rejoue cinq
  politiques de portefeuille en parallèle. Aucune n'est vive parce que
  **le niveau du plafond est un arbitrage de Vincent** (clause du
  2026-08-12). L'agent a chiffré ; il n'a pas à choisir.
- **L'étape 7 (optimisation)** est câblée depuis le 15 août
  (`analysis/optimise.py`, le dimanche) mais n'a pas encore fermé un
  tour. Elle ne peut pas :
  elle consomme la décomposition que la phase 1 répare. Elle vient après
  la phase 4, pas avant.
- **Le débit.** Je l'avais annoncé comme la contrainte structurelle du
  projet. Le comex dit que c'était le mauvais cadrage, et il a raison :
  le problème est la définition de population, pas le volume.
