---
resultat_executable: Une ressource déjà absente compte comme une suppression réussie pour `down`, `close` et le balayeur après vérification, le retour arrière `OI_DEV_NO_REUSE=1` n'est plus bloqué par le registre, le garde nomme le passage fautif du balayeur, et `provision` borne son attente.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 80
branches_non_nominales: 5
budget_semantique: 6
base_integree: a19586ef4976fe6e73b36fc6e98a23be13d9ec9f
fichiers_declares: 8
---

# Tranche — Une ressource déjà absente n'est pas une panne

*Correction des cinq points relevés par la session produit sur l'usage réel
de la machine Scaleway, le 2026-09-18. Hors ligne : doublure stricte du
`scw` et de l'API Scaleway, aucune ressource réelle créée.*

## Incertitude décisionnelle réduite

**L'outil se verrouille-t-il lui-même quand la course la plus banale se
produit — le balayeur supprime la machine avant le `down` ?** Oui, et la
chaîne était complète : `terminate` sur un serveur introuvable comptait
comme un échec, donc `close` refusait, donc le registre restait `active`,
donc `up` refusait, et `OI_DEV_NO_REUSE=1` n'ouvrait aucune porte de
sortie. Un passage du balayeur marqué `failed` par cette même course
interdisait en plus toute session suivante. **Tout cela alors que rien
n'était facturé** : les six espèces étaient vides.

## Métrique primaire

Aucune métrique de `ROADMAP-V5.2` : outillage de développement. La mesure
qu'il protège est le coût — une heure facturée pour zéro campagne, le
2026-09-18, et 56 minutes d'attente dans le vide.

## Chemin nominal

1. `down` : `terminate`, sinon `delete`, sinon **`absent`** — le catalogue
   des serveurs lu ET analysé, l'identifiant introuvable dedans. Le serveur
   n'existe plus : l'objectif « plus rien n'est facturé » est atteint, la
   suite (`prouver_vide`, horodatage) est inchangée.
2. `close` hérite du même `down` : il clôt le registre quand la machine a
   disparu, ce qui est précisément le geste attendu ce jour-là.
3. `OI_DEV_NO_REUSE=1` passe le garde de session ; **après** que
   `prouver_vide` a établi que rien n'est facturé, il clôt lui-même la
   session restée ouverte. Le constat précède l'effacement.
4. Le balayeur : un 404 dit l'absence ; tout autre refus est tranché par
   une relecture. Absente, la ressource n'est pas comptée `failed` — le
   passage réussit, et le garde de `up` ne se referme pas sur une course.
   Le chemin de chaque ressource s'écrit désormais **une** fois : il sert à
   supprimer puis à vérifier.
5. `sweeper_ok` nomme l'état ET l'identifiant du passage fautif ; `provision`
   borne son attente à `TRIES × POLL` et dit quoi faire (`close`).

## Chemin d'erreur

Le refus persiste tant que l'absence n'est pas **prouvée** : `down` s'arrête
(« suppression refusée … et son absence n'est pas prouvée »), le balayeur la
compte `failed`. Le pire cas est nommé : une panne d'outil qui fait échouer
la suppression ET la vérification ne conclut rien — elle échouerait
exactement comme une ressource disparue.

## Interruption

Inchangée : le piège `INT`/`TERM`/`HUP` de la campagne, la garde locale et
le balayeur restent les trois arrêts. Une `provision` interrompue par sa
borne laisse la session ouverte : le message envoie vers `close`.

## Reprise

C'est le sujet même de la tranche : après une disparition de la machine, la
reprise est `close` puis `up`, et le retour arrière `OI_DEV_NO_REUSE=1` est
la sortie de secours garantie.

## Surfaces jumelles

- **Une seule règle pour un seul fait** : « la ressource a disparu » se
  prouve par une lecture réussie, aux deux frontières — `absent` lit le
  catalogue du CLI, `_disparue` lit un 404 de l'API. Aucune des deux ne
  déduit l'absence d'un échec de commande.
- Le chemin API d'une ressource était écrit deux fois dans `sweep_zone` (une
  fois pour supprimer) et l'aurait été trois fois (pour vérifier) : une
  seule variable `ou` le porte.
- `last_run` rend maintenant l'état **et** l'identifiant ; ses deux
  appelants (`sweeper_ok`, `sweeper-deploy`) découpent la même chaîne, au
  lieu de deux appels à l'API.
- `docs/DEVBOX.md` tient les trois faits changés : le retour arrière, la
  règle « déjà absente = réussie », l'attente bornée de `provision`.

## Doubles nécessaires

Stricts. Le faux `scw` refuse désormais un `terminate`/`delete` sur un
serveur absent (message réel de la CLI) et honore `FAKE_RUN_ETAT`,
`FAKE_RUN_ID`, `FAKE_SSH_INJOIGNABLE`. La doublure de l'API Scaleway lève
un `HTTP(code)` sur les chemins déclarés et un 404 à la relecture des
chemins déclarés absents ; une lecture non déclarée lève
`LectureNonDeclaree`, **hors de la hiérarchie `Exception`** parce que le
code de production rattrape `Exception` sur sa relecture et avalait donc
l'erreur de test (round 3).

## Bloqueur MVP contre dette

Bloqueur : les cinq points. **Dette nommée** : la comptabilité de session
(rapport du registre, répartition analytique, seconde heure nommée), déjà
décidée le 2026-09-17, inchangée ici. Aucune alerte sur l'échec du balayeur
— c'est toujours le refus de `up` qui le rend visible, mais ce refus ne se
déclenche plus sur une course.

## Tests d'effet attendus

Chacun a été vérifié en retirant le correctif : le test tombe.

| correctif retiré | test qui tombe |
|---|---|
| `absent` dans `down` | `test_un_serveur_deja_absent_est_une_suppression_reussie` |
| `absent` dans `down` | `test_close_clot_le_registre_quand_la_ressource_a_disparu` |
| garde exempté | `test_le_mode_de_securite_ouvre_meme_sur_une_session_restee_active` |
| identifiant du passage | `test_le_garde_nomme_le_passage_du_balayeur_et_son_etat` |
| `_disparue` | `test_une_ressource_disparue_entre_l_inventaire_et_la_suppression_reussit` |
| borne de `provision` | `test_provision_borne_son_attente_quand_la_machine_ne_repond_pas` (budget de tentatives, pas seulement le message) |
| preuve d'absence | `test_une_suppression_refusee_sur_un_catalogue_illisible_ne_conclut_rien` |
| `terminate` d'abord | `test_la_suppression_normale_emet_terminate_et_non_delete` |
| garde de `provision` | `test_provision_sans_machine_refuse_tout_de_suite` |

## Règle d'arrêt

Si une relecture ne suffit pas à trancher l'absence sur la frontière réelle
— la CLI et l'API ne rendant pas le même code —, la tranche s'arrête et le
point remonte à Vincent plutôt que d'élargir la tolérance aux erreurs.

## Garanties et preuves

### Une ressource déjà absente est une suppression réussie, après vérification
- preuve: `tests/test_devbox_pannes.py::test_un_serveur_deja_absent_est_une_suppression_reussie`, `tests/test_devbox_pannes.py::test_close_clot_le_registre_quand_la_ressource_a_disparu`, `tests/test_devbox_sweeper.py::test_une_ressource_disparue_entre_l_inventaire_et_la_suppression_reussit`, `tests/test_devbox_sweeper.py::test_un_refus_sur_une_ressource_devenue_absente_atteint_l_objectif`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/sweeper.py`
- autorité: autonome

### Un refus dont l'absence n'est pas prouvée reste un échec
- preuve: `tests/test_devbox_sweeper.py::test_un_refus_dont_la_ressource_existe_toujours_reste_un_echec`, `tests/test_devbox_sweeper.py::test_one_failed_deletion_never_spares_the_others_and_is_reported`, `tests/test_devbox_pannes.py::test_une_suppression_refusee_sur_un_catalogue_illisible_ne_conclut_rien`, `tests/test_devbox_pannes.py::test_la_suppression_normale_emet_terminate_et_non_delete`
- exécution: suite CI
- fichiers: `scripts/devbox/sweeper.py`
- autorité: autonome

### Le retour arrière ouvre toujours, sur un projet prouvé vide
- preuve: `tests/test_devbox_pannes.py::test_le_mode_de_securite_ouvre_meme_sur_une_session_restee_active`, `tests/test_devbox_pannes.py::test_aucune_machine_n_est_creee_sur_un_inventaire_inverifiable`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`
- autorité: autonome

### Aucune attente n'est illimitée, et chaque refus nomme sa cause
- preuve: `tests/test_devbox_pannes.py::test_provision_borne_son_attente_quand_la_machine_ne_repond_pas`, `tests/test_devbox_pannes.py::test_le_garde_nomme_le_passage_du_balayeur_et_son_etat`, `tests/test_devbox_sweeper.py::test_no_machine_is_created_while_the_sweeper_is_not_healthy`, `tests/test_devbox_sweeper.py::test_down_gives_up_explicitly_on_a_server_that_never_disappears`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`
- autorité: autonome

## Constats du gate, round 2

*Gate QA sur `f6b686d` (BLOCK 2/2 morceaux, 5 constats), vérifié constat par
constat — tous fondés, tous corrigés.*

1. **[Q2] `absent` déduisait l'absence d'un échec** de `scw … get` : une
   panne réseau, un jeton expiré ou un quota produisent exactement le même
   échec qu'une machine disparue. Le garde d'aval (`prouver_vide`) aurait
   attrapé le cas, mais la règle elle-même était fausse. `absent` prouve
   désormais par une **lecture réussie** du catalogue, et la panne double —
   suppression ET vérification en échec — a sa scène rouge.
2. **[Q6] Deux règles pour un seul fait** (`absent` laxiste,
   `_disparue` stricte) : la règle est maintenant unique, appliquée aux deux
   frontières, et nommée dans « Surfaces jumelles » et dans `docs/DEVBOX.md`.
3. **[Q5] La borne de `provision` n'était pas prouvée** — le message d'échec
   finit aussi par arriver sans borne. Le test compte désormais les
   tentatives réellement consommées (`OI_DEV_TRIES`).
4. **[Q5] Le retour arrière ne prouvait pas la clôture** de la session
   périmée : le test relit le registre et exige un enregistrement neuf,
   actif, au compteur remis à zéro — qu'un simple contournement de la garde
   ne peut pas produire, puisque `ouvrir` refuse une session non inactive.
5. **[Q6] Le verbe de suppression n'était fixé nulle part** : la doublure
   accepte `terminate` et `delete` sur la même branche. Le chemin normal
   émet `terminate`, et un test le fixe.

## Constats de l'arbitre adverse, round 3

*Revue adverse (Fable) sur `ec877d3`, avant le verdict du gate — aucun faux
succès trouvé, trois constats démontrés, tous corrigés.*

1. **La doublure stricte de l'API ne l'était plus sur la relecture** :
   `_disparue` rattrape `Exception`, ce qui **avalait** l'`AssertionError`
   d'une lecture non déclarée. Deux scènes passaient sans jamais relire, et
   l'affirmation « une lecture non déclarée reste une erreur de test » était
   fausse sur ce chemin. La doublure lève désormais `LectureNonDeclaree`,
   qui dérive de `BaseException` — rien ne peut l'avaler —, et la scène du
   refus modélise vraiment une **vérification en panne**.
2. **Régression d'usage introduite par la borne** : `provision` sans
   machine attendait `TRIES × POLL` (cinq minutes en production) avant
   d'échouer avec un identifiant vide ; avant le diff, `scp` échouait tout
   de suite. Un garde refuse maintenant d'emblée, avec sa scène.
3. **`docs/DEVBOX.md` promettait une fermeture que le code ne fait pas** :
   `provision` renvoie vers `close`, il ne ferme rien. La doc le dit.
