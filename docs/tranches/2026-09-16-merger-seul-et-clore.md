---
resultat_executable: Une livraison hors ligne sûre se merge sans attendre Vincent quand un programme en lecture seule, lisant GitHub, établit les conditions fermées du contrat, et le même programme rend le bloc de clôture dont les valeurs font foi.
source_autoritative: docs/LIVRAISON.md
lignes_production_estimees: 385
branches_non_nominales: 6
budget_semantique: 5
---

# Tranche — Merger seul, et clore mécaniquement

*Mandat Vincent 2026-09-16 : réduire le temps perdu entre un travail
techniquement terminé et son résultat utile, sans réduire les preuves ni
ouvrir une action externe. Base réelle : `1077347` (`origin/main`). Plan
matériel déjà relu adversairement par Fable ; aucune nouvelle revue de
conception.*

## Incertitude décisionnelle réduite

**Qui décide qu'une livraison terminée devient utile, et sur quelle
preuve ?** Jusqu'ici, chaque brief ou mandat accordait — ou non — le droit
de merger, au cas par cas ; `CLAUDE.md` et le préflight disaient encore
« aucun auto-merge » pendant que le contrat portait une exception. Et la
clôture recopiait à la main des chiffres que GitHub détient déjà. La
question se ferme par **une règle permanente et fermée**, appliquée par un
programme qui ne lit que GitHub, et par **un bloc de clôture** dont les
valeurs ne viennent jamais de la prose.

## Métrique primaire

Aucune métrique de la machine n'est touchée. La livraison protège la
**vitesse d'amélioration** (cap de `ROADMAP-V5.2` §1.0bis, repris dans
`docs/PILOTAGE.md`) : le délai entre un vert et son merge, puis entre ce
merge et la demande de checkpoint qu'il rend possible, devient mesuré.

## Chemin nominal

1. Le builder lit la tête jugée — le `headSha` du run dont le gate a rendu
   PASS — et lance `scripts/cloture_livraison.py <pr> --sha <tête>`.
2. Le programme lit sur GitHub : la PR (tête, intégrabilité, brouillon,
   revue, étiquettes, commits), les contrôles requis par la règle de la
   branche de base, les check-runs du SHA jugé, les fichiers de la PR (et
   le chemin d'origine d'un renommage), `FREEZE.json` à la base.
3. Toutes les conditions tiennent → sortie `0`, bloc imprimé.
4. Le builder merge par `gh pr merge <pr> --merge --match-head-commit
   <tête>` : une tête qui bouge entre-temps fait refuser GitHub.
5. Après le merge, `scripts/cloture_livraison.py <pr>` rend le bloc final :
   délais, coût (tous les jobs de tous les SHA de la PR, relances
   comprises ; minutes des seuls runners hébergés ; morceaux soumis au
   modèle, lus dans le journal du gate), empreintes (brief, artefact de
   mutation, manifeste) au SHA jugé, et la demande de checkpoint qui cite
   ce merge s'il en existe une. Le bloc se dépose tel quel dans le
   commentaire de clôture.

## Chemin d'erreur

Six branches, six gestes distincts :

1. **GitHub illisible** (échec `gh`, réponse non JSON, champ absent) →
   sortie `2`, **aucun bloc**. Geste : rejouer ; ce n'est ni un refus ni un
   feu vert.
2. **Condition mécanique non tenue** (tête changée ou non fournie,
   contrôle requis non vert ou absent, aucune règle requise lue, PR non
   `MERGEABLE`/`CLEAN`, brouillon, changements demandés, étiquette `stop`
   ou `checkpoint`) → sortie `1`, **tous** les motifs nommés. Geste :
   corriger ou attendre, puis rejuger ; ne pas merger.
3. **Exclusion touchée** → sortie `1`, motif « exclusion touchée : <chemin> ».
   Geste : rapporter et attendre une autorité explicite de Vincent — ce
   n'est pas un défaut à corriger.
4. **Journal du gate sans ligne `QA:`, ou durée de job inconnue** →
   `appels_modele` ou `minutes_hebergees` à `null`, jamais zéro. Geste :
   rapporter l'inconnu tel quel.
5. **Aucune demande de checkpoint ne cite le merge** → délai `null`. Geste :
   si ce merge rend un checkpoint externe possible, préparer et soumettre la
   demande sous 24 heures — sans jamais exécuter l'action.
6. **Réponse de forme inattendue ou erreur du programme** → sortie `3`,
   trace imprimée, aucun bloc. Geste : rapporter ; ce n'est pas un GitHub
   muet qu'on rejoue.

## Interruption

Le programme n'écrit rien, ni localement ni sur GitHub (un test le relit
pour s'en assurer). Interrompu, il ne laisse aucune trace ; le merge, lui,
est un appel unique borné par `--match-head-commit`.

## Reprise

Aucun état : relancer le programme sur la même PR relit GitHub et redonne
le verdict du moment. Un merge interrompu se constate sur la PR avant toute
nouvelle tentative.

## Surfaces jumelles

- **La liste des exclusions** : publiée dans le contrat, appliquée par le
  programme. Un test compare les deux ensembles et vérifie que le marqueur
  et les trois étiquettes sont nommés.
- **La règle de merge** : écrite dans le seul contrat. `CLAUDE.md` et le
  préflight y renvoient ; un test interdit « auto-merge » et la commande de
  merge hors du contrat — c'est exactement la contradiction qui existait.
- **Les spécifications gelées** : jamais recopiées ; lues dans
  `FREEZE.json` à la base de la PR.
- **Les contrôles requis** : jamais recopiés ; lus dans la règle de la
  branche sur GitHub.

## Doubles nécessaires

Une doublure **stricte** de `gh` : chaque appel doit être déclaré, par son
chemin exact ; un appel inconnu fait échouer le test. Elle sert tout commit
existant (pas seulement la tête), pour qu'une tête jugée périmée se lise et
que ce soit le programme qui refuse. Elle **refuse toute forme d'écriture**
(verbe, champ, corps, sous-commande autre que `pr view`) : chaque scène
atteste ainsi, par effet, que le programme ne fait que lire.

*Observation, pas preuve* : lancé sur la PR réelle #495 (« Répondre aux
clics »), le programme a rendu 4 jobs, 11,82 minutes hébergées, 8 appels au
modèle, 528 s du scellement au merge, et un merge permis rejoué après coup
— cohérent avec sa clôture écrite à la main. Les preuves sont les scènes
sur la doublure ; cette observation ne se rejoue pas en CI.

## Bloqueur MVP contre dette

**Bloqueur** : sans règle permanente, chaque livraison attend une
permission ; sans bloc mécanique, les deux délais ne se mesurent pas.

**Dette nommée** :

- **le scellement réel n'est pas observable sur GitHub** : le bloc utilise
  la date de commit de la tête jugée, instant le plus proche que GitHub
  conserve. Checkpoint de fermeture : aucun tant que le contrat ne scelle
  pas par un objet GitHub.
- **un STOP dans l'échange et une action externe ne se lisent pas tous sur
  GitHub** : ils restent la responsabilité de celui qui merge, et le
  contrat le dit.
- **un secret se reconnaît au nom du fichier**, jamais au contenu, pour ne
  jamais l'imprimer.

## Tests d'effet attendus

| garantie | ce qui tombe si on la retire |
|---|---|
| une PR propre, verte, jugée à sa tête est mergeable | scène nominale |
| sans tête fournie, pas de merge | scène sans `--sha` |
| tête bougée → refus | scène à tête différente |
| contrôle requis rouge, annulé, sans conclusion ou absent → refus | quatre scènes |
| un check-run d'un autre SHA ne compte pas | scène à `head_sha` différent |
| la relance la plus récente fait foi, quel que soit l'ordre servi | scène à deux ordres |
| aucune règle requise lue → refus | scène sans règle |
| `BEHIND`, `BLOCKED`, conflit, inconnu, brouillon, changements demandés, `STOP`, `checkpoint` → refus | huit scènes |
| chaque exclusion, gelés et secrets compris → refus | vingt et une scènes |
| sortir un fichier de `deploy/` touche `deploy/` | scène de renommage |
| le marqueur seul ne refuse pas | scène nominale |
| les motifs s'additionnent | scène à trois motifs |
| GitHub illisible → `2`, aucun bloc | six pannes et une réponse non JSON |
| empreintes du contenu servi, `null` si absent | scène d'empreintes |
| minutes des seuls jobs hébergés, appels lus au journal | scène de coût |
| appels : `N` morceaux, `0` avant modèle ou découpeur fautif, `null` sans ligne | quatre journaux |
| une durée inconnue rend le total inconnu | scène sans fin de job |
| le coût couvre tous les SHA de la PR | scène à deux commits |
| délai scellement → merge ; demande la plus ancienne citant le merge | deux scènes |
| aucune lecture d'issues avant merge | scène PR ouverte |
| aucune écriture sur GitHub | la doublure refuse toute écriture, dans chaque scène |
| le jugement se rejoue après merge, intégrabilité exclue | deux scènes après merge |
| aucun job, ou aucun gate, n'est pas zéro | deux scènes |
| forme inattendue ou type faux : sortie `3`, trace | deux scènes |
| exclusions publiées = appliquées ; règle écrite une seule fois | trois tests de cohérence |

## Règle d'arrêt

L'unité s'abandonne si elle exige : un nouveau gate ou une étape de CI, un
registre manuel, une écriture sur GitHub par le programme, une modification
d'un workflow, de `deploy/` hors marqueur, de `scripts/ci/`, du gate, d'une
spécification gelée ou du registre, ou plus de douze fichiers.

## Justification de cohésion

Un seul contrat : la règle de merge et son application ne se séparent pas —
publiée sans programme, elle redevient une permission lue de mémoire.
Ses preuves sont inséparables : les exclusions, les refus et le bloc
partagent la même lecture de GitHub et la même doublure stricte.
Couper le bloc de clôture du jugement de merge ferait deux lectures des
mêmes objets GitHub, deux validations complètes et deux revues pour le même
risque, et laisserait le premier délai sans mesure pendant une livraison.

## Estimation, mesure et marge

| grandeur | déclaré | marge | incertitude |
|---|---|---|---|
| `lignes_production_estimees` | **385** (estimée 345) | 65 sous le refus dur de 450, **au-dessus de la cible de 300** | mesurée : 343 au premier push, **365 après le round correctif** — la sixième branche (erreur du programme) et le jugement rejoué après merge, nés des constats du gate |
| `branches_non_nominales` | **6** (estimée 5) | 2 sur 8 | la sixième vient du round correctif |
| `budget_semantique` | 5 | 1 sur 6 | mesuré : 4 au premier push ; 7 au premier scellement du round correctif, ramené à 5 en compactant le fichier de tests sous la taille d’un morceau, sans retirer de scène |
| fichiers | **9** | 3 sur 12 | brief, programme, deux tests, contrat, `CLAUDE.md`, préflight, marqueur, manifeste si périmé |

**Chevauchement avec les PR actives** (vérification légère au cadrage) :
#399, #402, #405 et #428 sont ouvertes et anciennes ; seule #399 touche
un de ces fichiers, `CLAUDE.md`, sans rapport avec le paragraphe du merge. Aucun worktree actif hors du clone ; la session produit ne
possède aucun de ces fichiers.

## Round correctif — constats du gate au premier push

Run `35147554190` (tête `dcbe2f2`) : `tests` vert, gate **BLOCK** sur le
morceau du contrat, abstention sur celui du programme. Constats tenus pour
fondés et corrigés dans ce round :

- **la liste d'exclusions ne protégeait pas les renvois** vers la règle :
  `CLAUDE.md`, les Skills et le test de cohérence pouvaient être réécrits
  par un merge autonome. `CLAUDE.md`, tout `.claude/` et
  `tests/test_livraison_autorite.py` sont désormais exclus ;
- **le jugement n'était pas vérifiable après coup** : le programme le rejoue
  sur une PR mergée, sur tout ce qui reste observable ;
- **un STOP reçu dans l'échange était invisible** : il se pose d'abord en
  étiquette `stop` ;
- **aucun job ou aucun gate rendait `0`** au lieu de `null` ;
- **une erreur du programme se confondait avec un GitHub muet** : elle sort
  désormais en `3`, avec sa trace ;
- **la preuve de lecture seule relisait le texte du programme** : c'est
  désormais la doublure qui refuse toute écriture, par effet ;
- **l'essai sur #495 se lisait comme une preuve** : il est requalifié en
  observation.

Non retenu : imposer techniquement le programme avant `gh pr merge` —
un contrôle requis de plus serait un nouveau gate, que le mandat exclut ;
le rejeu après coup en tient lieu.

Passe de mutations manuelles après correction : **vingt-trois défauts
injectés, vingt-trois tués** (une survivante au premier passage — l'erreur
de type — a reçu sa scène).

## Clôture

Les coûts réels se déposent dans le **commentaire de clôture de la PR**,
par le bloc de `scripts/cloture_livraison.py`.
