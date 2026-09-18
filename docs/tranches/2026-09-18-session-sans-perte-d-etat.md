---
resultat_executable: Une session Scaleway réutilisable enchaîne plusieurs campagnes isolées dans la même période facturée sans perte d'état, sans échec silencieux et sans ressource résiduelle.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 360
branches_non_nominales: 8
budget_semantique: 6
base_integree: 634599908ac9a4b245fc55ff285d5642fefc7b04
fichiers_declares: 9
---

# Tranche — Une session réutilisable qui ne perd ni état ni panne

*Mandat Vincent 2026-09-18. **Nouvelle unité de livraison, pas un
quatrième round de #514**, qui reste en arrêt définitif. Cette unité ferme
ENSEMBLE les quatre défauts fondés que le gate a relevés sur elle. Travail
local seulement jusqu'à la fin de la fenêtre produit exclusive : aucun
push, aucune PR, aucun renouvellement du marqueur, aucune CI, aucune
ressource Scaleway. Base : `3dc7394`, le `main` qui
contient « Les fins du canary et leur journal » (#515) ; le travail n'étant
pas committé, l'intégration n'a réécrit aucun historique. Une seule
campagne et une seule CI au scellement.*

## Incertitude décisionnelle réduite

**Une session réutilisée peut-elle perdre un état, taire une panne ou
laisser une ressource ?** Sur #514, oui, aux quatre endroits que le gate a
nommés : deux écritures concurrentes du registre s'écrasaient, l'échec du
verbe `battre` ne sortait pas de sa boucle, l'état `nettoyage` n'était
consommé par aucune commande, et l'échec de levée du verrou serveur était
avalé par un `|| true`.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la livraison
protège la **vitesse d'amélioration** et le coût d'exploitation — une
unité horaire par session au lieu d'une par campagne — sans toucher une
preuve.

## Pannes, concurrences et preuves

*Table exigée avant toute validation longue (mandat Vincent 2026-09-18).
Chaque scène observe un EFFET DURABLE, et l'ordre y est imposé par des
signaux explicites : aucune temporisation ne sert d'oracle.*

| panne ou concurrence | effet attendu | état durable attendu | preuve |
|---|---|---|---|
| battement et terminaison écrivent le registre en même temps | la seconde écriture attend la première, puis repart de l'état écrit | `session.json` porte les DEUX mutations : campagne terminée **et** battement à jour | `test_deux_ecritures_concurrentes_ne_se_perdent_pas` — le test tient le verrou, lance `battre` en sous-processus, écrit sa propre mutation, relâche, puis joint |
| le registre est écrit pendant un arrêt brutal | aucun fichier tronqué : l'écriture est atomique | `session.json` reste lisible, ou garde sa version précédente | `test_une_ecriture_du_registre_est_atomique` |
| `LEDGER battre` échoue (registre illisible, verrou perdu) | la boucle **s'arrête** et l'écrit | `$STATE/battement` porte la panne ; la campagne rend `battement-perdu` | `test_un_echec_du_registre_arrete_la_boucle_de_battement` — l'échec est injecté par `OI_DEV_LEDGER`, pas par une attente |
| la pose du battement échoue côté Scaleway | idem, la campagne échoue | idem | `test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec` |
| la première pose du verrou échoue | la campagne ne démarre pas, le registre est relâché | `verrou: null`, issue `verrou-non-pose` | `test_un_verrou_qui_ne_se_pose_pas_arrete_la_campagne` |
| la levée du verrou échoue en fin de campagne | l'issue le dit | issue `verrou-non-leve`, campagne en échec | `test_un_verrou_non_leve_est_une_issue_et_non_un_silence` |
| création partielle (serveur sans IP ni volume) | `close` supprime ce qui existe, nommé par le registre | inventaire final vide, session `inactive` | `test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle` |
| propriétaire disparu pendant une campagne | le balayeur supprime la session orpheline | projet vide | `test_une_session_orpheline_est_supprimee_par_le_balayeur` |
| bail échu pendant une campagne vivante | l'expiration l'emporte | projet vide | `test_un_bail_echu_l_emporte_sur_un_battement_frais` |

## Chemin nominal

Inchangé depuis #514 — `up` ouvre la session (bail 55 min par défaut),
`campagne` admet, verrouille, isole (arbre neuf, `TMPDIR` propre),
exécute, relâche ; `close` supprime tout et clôt le registre ;
`OI_DEV_NO_REUSE=1` rétablit une instance par campagne — avec quatre
fermetures :

1. **Le registre écrit sous verrou exclusif, atomiquement** : le cycle
   lire-muter-écrire de `session.py` tient sous un `flock`, et l'écriture
   passe par un fichier temporaire puis `os.replace`.
2. **Toute panne du battement est terminale et durable** : que l'étiquette
   ou le registre échoue, la boucle écrit `$STATE/battement` et sort ; la
   campagne rend `battement-perdu`.
3. **`close` consomme l'état `nettoyage`** : il demande au registre ce qui
   existe (`nettoyer`) et supprime chaque ressource nommée, puis prouve
   l'inventaire vide.
4. **Aucun `|| true` sur le verrou** : une levée qui échoue devient
   l'issue `verrou-non-leve`.

## Chemin d'erreur

Huit branches, huit gestes : fenêtre insuffisante → fermer ou rouvrir ;
verrou pris → attendre ; verrou non posé → la campagne ne démarre pas ;
battement perdu (étiquette **ou** registre) → campagne en échec, machine à
fermer ; verrou non levé → issue explicite, fermer la session ; création
partielle → `close` supprime ce que le registre nomme ; battement figé →
le balayeur supprime la session orpheline ; bail échu → suppression, sans
prolongation silencieuse.

## Interruption

Une interruption pendant une écriture laisse `session.json` lisible :
l'écriture est atomique, le verrou est relâché par le noyau à la mort du
processus.

## Reprise

La reprise exacte d'une campagne est inchangée (six familles
d'empreintes). **Réutiliser la machine ne vaut jamais réutiliser une
preuve.**

## Surfaces jumelles

- la politique de durée et les verbes : `scripts/devbox/oi-dev.sh` ↔
  `docs/DEVBOX.md` — famille cartographiée, document nommé ici ;
- les bornes : écrites une seule fois dans `scripts/devbox/session.py`, la
  borne d'orphelin étant tenue égale à celle de `scripts/devbox/sweeper.py`
  par un test ;
- les issues d'une campagne (`succes`, `verrou-non-pose`,
  `verrou-non-leve`, `battement-perdu`, `echec`) : produites par le shell,
  lues dans le registre, décrites dans `docs/DEVBOX.md`.

## Doubles nécessaires

Horloge simulée, API Scaleway stricte, faux `ssh` et faux registre
(`OI_DEV_LEDGER`). **Les scènes concurrentes sont ordonnées par des
signaux de fichiers**, jamais par une durée : un test qui dort est un test
qui ment un jour sur deux — celui de #514 l'a fait, vert sur ce Mac et
rouge en CI.

## Bloqueur MVP contre dette

**Bloqueur** : chaque campagne produit paie encore une unité horaire.

**Dette nommée** :

- la composition exacte du prix horaire reste invérifiable avec la clé du
  projet (`billing consumption` → « Insufficient permissions ») ; le calcul
  est lu au catalogue, le volume et l'IPv4 sont observés comme ressources
  distinctes. Checkpoint : un accès facturation, décision de Vincent ;
- la comptabilité détaillée (rapport de session, répartition analytique,
  seconde heure nommée) reste la livraison suivante, comme décidé le
  2026-09-17 ;
- `provision` échoue une fois sur deux juste après `up` : la session
  réduit la friction sans la corriger. Checkpoint : aucun.

## Tests d'effet attendus

Chaque ligne de la table ci-dessus nomme son test. Les douze preuves du
mandat initial restent vertes, les deux scènes du battement comprises.

## Justification de cohésion

Cette unité pèse plus que la cible de 300 lignes, et ne se coupe pas :

1. **Un seul contrat** — « une session réutilisable sans perte d'état,
   sans échec silencieux ni ressource résiduelle » : les quatre défauts
   sont les quatre façons dont ce contrat se perd.
2. **Des preuves inséparables** — la scène de concurrence n'a de sens que
   si le battement échoue de façon terminale, et l'état `nettoyage` n'a de
   sens que si `close` le consomme. Couper séparerait un état de son
   consommateur.
3. **Couper coûterait plus cher sans réduire le risque** — chaque moitié
   paierait sa CI et sa campagne complète, et la première laisserait en
   place un défaut déjà connu et nommé par le gate.

## Estimation et marge

**Quatre chiffres.** Mesure finale après la campagne : **360 lignes**
(shell 104, registre 219, balayeur 37) — cinq de plus que les 355
annoncées, entièrement dues à la lecture du volume par sa référence, le
défaut trouvé sur la frontière réelle. Base reprise de #514 : **285** lignes de production
(shell 75, registre 173, balayeur 37). Estimation des quatre fermetures :
**+35**, soit 320 déclarées au cadrage. **Mesure réelle : 355** — shell 99,
registre 219, balayeur 37. L'écart de 35 lignes vient de trois endroits
sous-estimés : le verrou et l'écriture atomique forment deux primitives
nommées et documentées plutôt que deux lignes (+22 au registre), la
consommation de l'état `nettoyage` par `close` demande une boucle par
espèce de ressource (+14 au shell), et la précédence des issues une
condition explicite. Rien n'a été retiré pour faire baisser le compteur.

Sous le refus dur de **450**, au-dessus de la cible de **300** : d'où la
justification ci-dessus. **Neuf fichiers au scellement**, marqueur compris
(marge de trois) : les scènes
sont réparties en deux fichiers — le registre et la commande — parce que
le découpeur du gate rendait **sept** morceaux pour un plafond de six, le
fichier de tests neuf en pesant trois à lui seul. Aucune preuve n'a été
retirée ; elles ont changé de fichier. Morceaux QA et
lignes seront remesurés au scellement, après le rebase sur le `main` qui
contiendra la prochaine livraison produit.

## Campagne fonctionnelle sur Linux — ce que la frontière réelle a rendu

*Fenêtre ouverte par Vincent au merge de « Borner la mesure, pas la
déclaration » (#516). Une seule instance créée, deux campagnes, une seule
suppression.*

**Un défaut réel, trouvé et fermé.** À la création, le volume n'était pas
enregistré : `scw instance server get -o json` rend `Volumes`, pas
`volumes`. La session naissait donc en `nettoyage` et **refusait toute
campagne** — la réutilisation était morte, et aucune doublure ne le disait.
Le volume se lit désormais par sa référence au serveur dans la liste des
volumes de bloc ; les doublures portent la forme réelle de la CLI (le
volume n'apparaît qu'après la création et disparaît avec le `terminate`).
Scène ajoutée : `test_up_enregistre_le_volume_reellement_attache`.

**Ce que la campagne a prouvé sur la machine** (Ubuntu 24.04, Python
3.12.3, `flock` et processus réels), 51 scènes vertes à chaque passage :

| exigence | preuve exécutée sur Linux |
|---|---|
| lire-modifier-écrire sous verrou exclusif, remplacement atomique | `test_deux_ecritures_concurrentes_ne_se_perdent_pas`, `test_une_ecriture_du_registre_est_atomique` |
| conservation des deux mutations concurrentes | `test_deux_ecritures_concurrentes_ne_se_perdent_pas` |
| panne d'étiquette pendant le battement | `test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec` |
| panne de registre pendant le battement | `test_un_echec_du_registre_arrete_la_boucle_de_battement` |
| consommation effective de `a_nettoyer` | `test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle` |
| issue `verrou-non-leve`, sans `|| true` | `test_un_verrou_non_leve_est_une_issue_et_non_un_silence` |
| conservation de la première cause | `test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec` (la levée échoue aussi ; l'issue reste `battement-perdu`) |

**Le mécanisme lui-même, éprouvé** : `up` une fois, `campagne c1` puis
`campagne c2` sur la MÊME instance (registre : `compteur = 2`, deux
`succes`), `close` une fois. Inventaire final vide sur les cinq espèces de
ressources. **Coût : 16 minutes de vie, 1 heure facturée, 0,230 € HT.**
Contrefactuel mesuré chez la session produit le même soir : douze
instances, douze unités horaires pour ~3 h 45 de calcul, dont deux paires
lancées dans la même heure.

## Règle d'arrêt

Arrêt et rapport si : la fermeture d'un défaut en rouvre un autre ; le
paquet dépasse 450 lignes ou 12 fichiers ; une scène concurrente ne peut
être rendue déterministe sans temporisation.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`), après la fenêtre
produit exclusive : un seul rebase, une seule campagne, une seule CI.

## Garanties et preuves

### Le registre ne perd jamais une écriture
- preuve: `tests/test_devbox_session.py::test_deux_ecritures_concurrentes_ne_se_perdent_pas`, `tests/test_devbox_session.py::test_une_ecriture_du_registre_est_atomique`
- exécution: suite CI
- fichiers: `scripts/devbox/session.py`, `tests/test_devbox_session.py`
- autorité: Vincent

### Aucune panne du battement ou du verrou n'est avalée
- preuve: `tests/test_devbox_campagne.py::test_un_echec_du_registre_arrete_la_boucle_de_battement`, `tests/test_devbox_campagne.py::test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec`, `tests/test_devbox_campagne.py::test_un_verrou_qui_ne_se_pose_pas_arrete_la_campagne`, `tests/test_devbox_campagne.py::test_un_verrou_non_leve_est_une_issue_et_non_un_silence`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/session.py`
- autorité: Vincent

### Une création partielle est nettoyée par la commande, pas seulement par le registre
- preuve: `tests/test_devbox_campagne.py::test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle`, `tests/test_devbox_session.py::test_une_creation_partielle_est_nettoyee`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/session.py`
- autorité: Vincent

### Rien ne survit à l'expiration, et une session orpheline est supprimée
- preuve: `tests/test_devbox_sweeper.py::test_une_session_orpheline_est_supprimee_par_le_balayeur`, `tests/test_devbox_sweeper.py::test_une_campagne_au_battement_valide_n_est_pas_supprimee`, `tests/test_devbox_sweeper.py::test_un_bail_echu_l_emporte_sur_un_battement_frais`, `tests/test_devbox_sweeper.py::test_volume_ip_snapshot_et_image_residuels_sont_detectes`
- exécution: suite CI
- fichiers: `scripts/devbox/sweeper.py`, `tests/test_devbox_sweeper.py`
- autorité: Vincent
