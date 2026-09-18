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

1. `down` : `terminate`, sinon `delete`, sinon **`absent`** — une relecture
   de la ressource. Le serveur n'existe plus : l'objectif « plus rien n'est
   facturé » est atteint, la suite (`prouver_vide`, horodatage) est
   inchangée.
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

Le refus persiste quand la ressource **existe toujours** : `down` s'arrête
(« suppression refusée … et le serveur existe toujours »), le balayeur la
compte `failed`. Une relecture elle-même en panne (ni 404, ni succès) n'est
jamais lue comme une absence.

## Interruption

Inchangée : le piège `INT`/`TERM`/`HUP` de la campagne, la garde locale et
le balayeur restent les trois arrêts. Une `provision` interrompue par sa
borne laisse la session ouverte : le message envoie vers `close`.

## Reprise

C'est le sujet même de la tranche : après une disparition de la machine, la
reprise est `close` puis `up`, et le retour arrière `OI_DEV_NO_REUSE=1` est
la sortie de secours garantie.

## Surfaces jumelles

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
chemins déclarés absents ; une lecture non déclarée reste une erreur de
test, jamais une valeur plausible.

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
| borne de `provision` | `test_provision_borne_son_attente_quand_la_machine_ne_repond_pas` |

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

### Un refus dont la ressource existe toujours reste un échec
- preuve: `tests/test_devbox_sweeper.py::test_un_refus_dont_la_ressource_existe_toujours_reste_un_echec`, `tests/test_devbox_sweeper.py::test_one_failed_deletion_never_spares_the_others_and_is_reported`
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
