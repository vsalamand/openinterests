---
resultat_executable: Une session Scaleway réutilisable enchaîne plusieurs campagnes isolées dans la même période facturée sans perte d'état, sans échec silencieux et sans ressource résiduelle.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 449
branches_non_nominales: 8
budget_semantique: 6
base_integree: 634599908ac9a4b245fc55ff285d5642fefc7b04
fichiers_declares: 11
---

# Tranche — Une session réutilisable qui ne perd ni état ni panne

*Mandat Vincent 2026-09-18. **Nouvelle unité**, pas un round de #514
(clos) : elle ferme ENSEMBLE les quatre défauts que le gate y a nommés et
les objections des deux revues adverses. Aucun testnet, clé, VPS de
production ni capital. `scripts/devbox/` et `docs/DEVBOX.md` sont des
surfaces jumelles, pas des exclusions du merge autonome (liste dans
`scripts/cloture_livraison.py`) ; Vincent a confié la clôture de #520,
merge compris, le 2026-09-18.*

## Incertitude décisionnelle réduite

**Une session réutilisée peut-elle perdre un état, taire une panne ou
laisser une ressource facturée ?** Douze instances pour ~3 h 45 de calcul :
la réutilisation vaut la peine ; #514 et l'arbitrage disent à quelles
conditions.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : vitesse et coût
d'exploitation, sans toucher une preuve.

## Pannes, concurrences et preuves

*Effets DURABLES, ordonnés par des signaux, jamais par une durée.*

| panne ou concurrence | état durable attendu | preuve |
|---|---|---|
| battement et terminaison écrivent ensemble | les DEUX survivent | `test_deux_ecritures_concurrentes_ne_se_perdent_pas` |
| arrêt brutal pendant une écriture | registre lisible, jamais tronqué | `test_une_ecriture_du_registre_est_atomique` |
| `LEDGER battre` échoue | boucle arrêtée, panne écrite, `battement-perdu` | `test_un_echec_du_registre_arrete_la_boucle_de_battement` |
| pose du battement refusée | idem | `test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec` |
| première pose du verrou refusée | rien ne démarre, registre relâché | `test_un_verrou_qui_ne_se_pose_pas_arrete_la_campagne` |
| levée du verrou refusée | issue `verrou-non-leve` | `test_un_verrou_non_leve_est_une_issue_et_non_un_silence` |
| création partielle | `close` supprime ce que le registre nomme | `test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle` |
| propriétaire disparu | session orpheline supprimée | `test_une_session_orpheline_est_supprimee_par_le_balayeur` |
| bail échu, battement frais | l'expiration l'emporte | `test_un_bail_echu_l_emporte_sur_un_battement_frais` |
| `expire` refusé à la pose | `verrou: null`, `verrou-non-pose`, suivante admise | `test_un_expire_refuse_a_la_pose_laisse_la_session_admissible` |
| `expire` refusé après le démarrage | `battement` écrit, `battement-perdu` | `test_un_expire_refuse_apres_le_demarrage_est_un_battement_perdu` |
| `nettoyer` refusé | rc ≠ 0, aucun `terminate` | `test_close_ne_supprime_rien_sans_savoir_quoi_nettoyer` |
| verrou d'un détenteur mort | histoire conservée, `abandonnee` | `test_close_solde_un_verrou_dont_le_detenteur_est_mort` |
| `up` sur session ouverte | registre intact, rien créé | `test_up_refuse_d_ecraser_une_session_encore_ouverte` |
| `ouvrir` sur session vivante | refus, fichier intact | `test_ouvrir_refuse_d_ecraser_une_session_qui_n_est_pas_inactive` |
| `up` sans durée | aucun `-.verrou` local | `test_up_sans_duree_ne_pose_aucun_verrou_dans_le_repertoire_courant` |
| `INT`, `TERM`, `HUP` | verrou relâché, battement mort | `test_une_interruption_relache_le_verrou_et_tue_le_battement` |

## Chemin nominal

`up` ouvre la session (bail 55 min) ; `campagne` admet — la fenêtre couvre
la durée bornée ET la marge de nettoyage —, verrouille, isole (arbre neuf,
`TMPDIR` propre), exécute, relâche ; `close` supprime tout et clôt le
registre ; `OI_DEV_NO_REUSE=1` rétablit une instance par campagne. Le
registre décide sans réseau ; le balayeur supprime six espèces facturables.

## Chemin d'erreur

Huit branches : fenêtre insuffisante → fermer ou rouvrir ; verrou pris →
attendre ; verrou non posé → rien ne démarre ; battement perdu → campagne
en échec ; verrou non levé → issue explicite ; création partielle →
`close` nettoie ; battement figé → le balayeur supprime ; bail échu →
suppression, jamais prolongée en silence.

## Interruption

`INT`, `TERM` ou `HUP` relâche le registre (issue `interrompue`), tue le
battement AVEC ses enfants et retire le verrou de la machine ; écriture
atomique, verrou relâché par le noyau : rien ne reste coincé. Un `kill -9`
laisse le registre verrouillé : `close` le solde en `abandonnee`, histoire
conservée.

## Reprise

Inchangée : six familles d'empreintes. **Réutiliser la machine ne vaut
jamais réutiliser une preuve.**

## Surfaces jumelles

- verbes et politique : `scripts/devbox/oi-dev.sh` ↔ `docs/DEVBOX.md` ;
- bornes : une fois dans `session.py`, borne d'orphelin égale à celle de
  `sweeper.py` par `test_les_bornes_sont_ecrites_une_seule_fois` ;
- issues d'une campagne : produites par le shell, lues dans le registre,
  décrites dans `docs/DEVBOX.md`.

## Doubles nécessaires

Faux Scaleway **avec état** (« introuvable » ≠ « appel en panne »), faux
`ssh` au repli qui échoue, faux registre via `OI_DEV_LEDGER` : sans état,
une scène prouve une émission, pas un effet.

## Bloqueur MVP contre dette

**Bloqueur** : chaque campagne produit paie une unité horaire.

**Dette nommée** : composition exacte du prix invérifiable avec la clé du
projet (`billing consumption` refusé) — checkpoint : un accès facturation ;
comptabilité détaillée = livraison suivante (Vincent, 2026-09-17) ;
`provision` échoue une fois sur deux juste après `up` — checkpoint : aucun.
Trois dettes du second NO-GO (`docs/DEVBOX.md`, « Ce que le mécanisme ne
garantit pas ») : `ssh` sans pseudo-terminal, requête `scw` en vol après la
levée du verrou, fichier temporaire d'un `kill -9` pendant l'écriture.

## Tests d'effet attendus

Les tables nomment chaque test. 81 scènes devbox, passages sans variation
sur ce Mac ; la CI (Linux) rejoue les 81. Campagne Linux réelle du
2026-09-18 : une instance, **deux campagnes**, une suppression, 51 scènes
vertes par passage, `compteur = 2`, **inventaire vide prouvé**, **16 min de
vie, 1 h facturée, 0,230 € HT** ; défaut réel trouvé — la CLI rend
`Volumes`, la session naissait `nettoyage`
(`test_up_enregistre_le_volume_reellement_attache`).

## Ce que l'arbitrage adverse a fermé

*Deux NO-GO adverses (Fable, 2026-09-18) ; chaque MOTIF est fermé, jamais
la seule occurrence. Preuves des items 1 à 6 : « Garanties et preuves ».*

1-6. Fermés au premier NO-GO : `inventory` mentait sur panne d'outil
   (vide prouvé, occupé ou invérifiable ; horodatage après la preuve) ;
   `LEDGER expire` masqué par `local` (bail exigé ENTIER) ; image invisible
   de l'inventaire ; registre refusé à l'ouverture (cause dite AVANT `down`,
   `down || die` inatteignable retiré, scène rouge d'abord) ; Ctrl-C (piège
   `INT`/`TERM`/`HUP`) ; `jq` imprimait `null`.
7-8. Étiquettes relues, pas seulement émises
   (`test_une_campagne_pose_le_verrou_et_le_battement_sur_le_serveur`) ;
   nom de campagne validé avant un `rm -rf` distant
   (`test_un_nom_de_campagne_invalide_est_refuse`).
9. Un `die` dans une fonction de compensation (`etiquettes`) ou une
   substitution (`$(LEDGER nettoyer …)`) tuait la compensation de
   l'appelant. `etiquettes` rend, `nettoyer` est lu hors substitution,
   `defaut` ne prend ni verrou ni fichier, `up` n'écrase pas une session
   non `inactive`, `fermer` solde un verrou d'un détenteur mort — preuves :
   les sept dernières lignes de la table des pannes.

*Gate QA sur `1c781ea` (BLOCK 1/6), vérifié constat par constat :*

10. **Fondé** — `ouvrir` refuse lui-même une session non `inactive`
    (`test_ouvrir_refuse_d_ecraser_une_session_qui_n_est_pas_inactive`).
11. **Prémisse fausse** — « `campagne=` sans `heartbeat=` » : le shell pose
    les deux dans le MÊME appel, prouvé sur chaque pose dans
    `test_une_campagne_pose_le_verrou_et_le_battement_sur_le_serveur`, dit
    à côté du `return True` du balayeur.
12. Borne d'orphelin : son test nommé à côté des constantes. Non bloquants
    repris : piège posé dès le registre ouvert, échecs dits ; effets
    durables dans la scène paramétrée ; attente du démarrage bornée.

## Justification de cohésion

Au-dessus de la cible de 300, sous le refus dur de 450, et ne se coupe pas :
un seul contrat (session réutilisable sans perte d'état, sans échec
silencieux ni ressource résiduelle) ; des preuves inséparables — la
concurrence n'a de sens que si la panne de battement est terminale, l'état
`nettoyage` que si `close` le consomme ; couper paierait deux CI.

## Estimation et marge

230 au cadrage (mandat 120-220) ; paquet complet de #514 : 332, coupé par
Vincent → 275 ; round du gate 285 ; frontière réelle 360 ; gardes et causes
composées 379 ; premier arbitrage 448 ; second 462, au-dessus du refus dur,
redescendu à 447 sur de la redondance réelle (jamais une preuve) ; **449**
avec le refus d'`ouvrir` (shell 185, registre 228, balayeur 36).
**11 fichiers**, marqueur compris ; 6 morceaux QA mesurés au scellement.

## Règle d'arrêt

Arrêt et rapport si fermer un défaut en rouvre un autre, si le paquet
dépasse 450 lignes ou 12 fichiers, ou si une scène concurrente exige une
temporisation pour être déterministe.

## Clôture

Bloc `cloture/1` en commentaire de la PR, déploiement unique du balayeur,
rapport de la première session réelle à plusieurs campagnes.

## Garanties et preuves

### Le registre ne perd jamais une écriture
- preuve: `tests/test_devbox_session.py::test_deux_ecritures_concurrentes_ne_se_perdent_pas`, `tests/test_devbox_session.py::test_une_ecriture_du_registre_est_atomique`
- exécution: suite CI
- fichiers: `scripts/devbox/session.py`, `tests/test_devbox_session.py`
- autorité: autonome

### Aucune panne du battement, du verrou ou du registre n'est avalée
- preuve: `tests/test_devbox_pannes.py::test_un_echec_du_registre_arrete_la_boucle_de_battement`, `tests/test_devbox_campagne.py::test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec`, `tests/test_devbox_pannes.py::test_un_verrou_non_leve_est_une_issue_et_non_un_silence`, `tests/test_devbox_pannes.py::test_aucune_ecriture_du_registre_ne_passe_inapercue`, `tests/test_devbox_pannes.py::test_les_deux_causes_sont_conservees`, `tests/test_devbox_pannes.py::test_un_expire_refuse_a_la_pose_laisse_la_session_admissible`, `tests/test_devbox_pannes.py::test_un_expire_refuse_apres_le_demarrage_est_un_battement_perdu`, `tests/test_devbox_pannes.py::test_close_ne_supprime_rien_sans_savoir_quoi_nettoyer`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/session.py`
- autorité: autonome

### Aucun outil en panne ne fait dire « projet vide »
- preuve: `tests/test_devbox_pannes.py::test_un_inventaire_inverifiable_n_est_jamais_un_projet_vide`, `tests/test_devbox_pannes.py::test_aucune_machine_n_est_creee_sur_un_inventaire_inverifiable`, `tests/test_devbox_pannes.py::test_une_image_residuelle_empeche_de_conclure_au_projet_vide`, `tests/test_devbox_pannes.py::test_une_expiration_illisible_n_ecrit_aucune_etiquette`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `tests/devbox_double.py`
- autorité: autonome

### Une interruption ne laisse ni verrou, ni battement, ni ressource sans état
- preuve: `tests/test_devbox_pannes.py::test_une_interruption_relache_le_verrou_et_tue_le_battement`, `tests/test_devbox_pannes.py::test_un_registre_refuse_a_l_ouverture_nomme_ce_qui_reste`, `tests/test_devbox_pannes.py::test_une_ip_absente_donne_une_session_en_nettoyage`, `tests/test_devbox_pannes.py::test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle`, `tests/test_devbox_pannes.py::test_close_solde_un_verrou_dont_le_detenteur_est_mort`, `tests/test_devbox_pannes.py::test_up_refuse_d_ecraser_une_session_encore_ouverte`, `tests/test_devbox_pannes.py::test_up_sans_duree_ne_pose_aucun_verrou_dans_le_repertoire_courant`, `tests/test_devbox_session.py::test_ouvrir_refuse_d_ecraser_une_session_qui_n_est_pas_inactive`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/session.py`
- autorité: autonome

### Rien ne survit à l'expiration, et une session orpheline est supprimée
- preuve: `tests/test_devbox_sweeper.py::test_une_session_orpheline_est_supprimee_par_le_balayeur`, `tests/test_devbox_sweeper.py::test_une_campagne_au_battement_valide_n_est_pas_supprimee`, `tests/test_devbox_sweeper.py::test_un_bail_echu_l_emporte_sur_un_battement_frais`, `tests/test_devbox_sweeper.py::test_volume_ip_snapshot_et_image_residuels_sont_detectes`
- exécution: suite CI
- fichiers: `scripts/devbox/sweeper.py`, `tests/test_devbox_sweeper.py`
- autorité: autonome
