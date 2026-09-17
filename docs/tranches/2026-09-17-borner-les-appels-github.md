---
resultat_executable: Un appel à GitHub du programme de clôture qui ne répond pas dans son délai est arrêté et rend une ignorance (sortie 2, aucun bloc), au lieu de faire pendre le programme.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 20
branches_non_nominales: 1
budget_semantique: 2
---

# Tranche — Borner les appels à GitHub du programme de clôture

*GO Vincent 2026-09-17, dernière dette nommée de
`scripts/cloture_livraison.py` (clôtures de #496 et #498). Base réelle :
`7532247`. Autorisation explicite de modifier le programme (exclu du merge
autonome), ses tests, ce brief et le marqueur. Brief écrit AVANT le code.*

## Incertitude décisionnelle réduite

**Le jugement de merge et la clôture peuvent-ils pendre sans fin ?** Oui
aujourd'hui : `gh()` lance `subprocess.run` sans délai. Un GitHub qui ne
répond pas (réseau, limite de débit) bloque le programme, et un guetteur
silencieux ressemble à un travail en cours.

## Métrique primaire

Aucune métrique de la machine : la fiabilité du jugement de merge et du
bloc de clôture.

## Chemin nominal

`gh()` passe `timeout=DELAI_GH` à `subprocess.run`. Une réponse dans le
délai est rendue comme aujourd'hui ; un code non nul reste une ignorance.
`DELAI_GH` vaut 120 s : un appel paginé ou le téléchargement d'un journal
de gate tient largement dedans, une panne ne dure pas indéfiniment.

## Chemin d'erreur

Une branche : **délai dépassé** → `subprocess.run` tue le processus `gh`,
et `gh()` lève `Ignorance` en nommant l'appel et le délai. `main()` la
rend déjà en sortie `2`, sans bloc : ni refus, ni feu vert — elle se
rejoue. Geste : relancer plus tard.

## Interruption

Le processus `gh` expiré est tué par `subprocess.run` avant que `gh()` ne
rende la main : rien ne reste vivant.

## Reprise

Aucun état : relancer relit GitHub.

## Surfaces jumelles

La sortie `2` et son sens sont déjà écrits dans `docs/LIVRAISON.md`
(« Merger seul ») ; rien n'y change, le fichier n'est pas touché.

## Doubles nécessaires

Un faux exécutable `gh` placé en tête du `PATH`, dans le dossier
temporaire de la scène : il répond, échoue ou s'endort selon la scène, et
écrit son pid pour qu'on vérifie sa mort. Aucun appel réel à GitHub. Le
délai est réduit par la scène, jamais par le code.

## Bloqueur MVP contre dette

**Bloqueur** : un jugement de merge qui pend ne rend ni `0` ni `1`, et
bloque la livraison sans rien dire.

**Hors périmètre** : nouvelles tentatives automatiques, délai
configurable par l'environnement, tout autre fichier.

## Tests d'effet attendus

| garantie | scène |
|---|---|
| un `gh` muet est arrêté au délai, rapidement | `test_un_gh_muet_est_arrete_au_delai` |
| le processus expiré ne survit pas | même scène, pid vérifié mort |
| le programme entier rend `2` sans bloc | `test_un_github_muet_rend_une_ignorance_sans_bloc` |
| une réponse dans le délai est rendue telle quelle | `test_un_gh_qui_repond_a_temps_est_rendu_tel_quel` |
| un `gh` en échec reste une ignorance nommée | `test_un_gh_en_echec_reste_une_ignorance` |
| le délai est bien celui du programme | `test_le_delai_est_passe_a_chaque_appel` |

**Ordre suivi** : brief, puis scènes écrites rouges (trois tombaient,
deux gardaient le comportement existant), puis le code. **Passe de
mutations manuelles** : six défauts (délai retiré, délai annulé sous une
seconde, expiration avalée en réponse vide, délai nul, délai d'une heure,
échec de code 1 accepté) — **six tués**.

## Règle d'arrêt

L'unité s'abandonne si elle exige un autre fichier que le programme, ses
tests, ce brief et le marqueur, ou une modification de la règle de merge.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | 20 | 280 sous la cible | mesurée : 17, constante commentée et une branche d'exception |
| `branches_non_nominales` | 1 | 7 sur 8 | — |
| `budget_semantique` | 2 | 4 sur 6 | programme et tests en deux morceaux au plus |
| fichiers | 4 | 8 sur 12 | programme, tests, brief, marqueur |

**Chevauchement** : aucune PR ouverte ne touche ces fichiers (#399, #402,
#405, #428).

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
par le bloc de `scripts/cloture_livraison.py`.
