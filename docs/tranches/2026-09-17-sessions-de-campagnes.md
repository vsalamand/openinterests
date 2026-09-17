---
resultat_executable: Une session Scaleway bornée exécute plusieurs campagnes séquentielles et isolées sur une seule instance, refuse une campagne qui ne tiendrait pas avant l'expiration, et compte la session — non la campagne — comme unité facturable.
source_autoritative: docs/DEVBOX.md
lignes_production_estimees: 285
branches_non_nominales: 7
budget_semantique: 6
base_integree: 323a86d6630401dc65949c1cb95e0ac39a448f60
fichiers_declares: 8
---

# Tranche — Une session Scaleway pour plusieurs campagnes

*Mandat Vincent 2026-09-17. Ce chantier ne touche ni les mutations, ni
leurs oracles, ni les tests portés, ni la stratégie de trading. Aucun
testnet, aucune clé de trading, aucun VPS de production, aucun capital.
`scripts/devbox/` et `docs/DEVBOX.md` sont exclus du merge autonome : le
merge attend Vincent.*

## Incertitude décisionnelle réduite

**Combien d'unités horaires coûte une soirée de campagnes ?** Aujourd'hui
une par campagne : la session produit a créé et supprimé **quatre
instances ce soir, quatre unités facturées pour environ deux heures de
calcul réel**, et au moins quatre campagnes suivent. Scaleway facture
chaque ressource à l'heure entamée : plusieurs campagnes dans une même
heure doivent coûter une unité, pas quatre.

## Métrique primaire

Aucune métrique de la machine (`ROADMAP-V5.2` §1.0bis) : la livraison
protège la **vitesse d'amélioration** (frictions de création par campagne)
et le coût d'exploitation, sans toucher une seule preuve.

## Chemin nominal

1. `scripts/devbox/session.py` — le registre, **pur, sans réseau** :
   identifiant stable, ressources créées (serveur, IP, volume), début réel
   de facturation, expiration enregistrée dès la création, état (`active`,
   `nettoyage`, `inactive`), liste et compteur des campagnes, verrou
   d'exclusion. Il décide : `admet()` (la fenêtre restante couvre la durée
   bornée **et** la marge de nettoyage), `demarrer()`/`terminer()` (une
   campagne à la fois), `battre()` (le battement), `prolonger()` (bornée,
   enregistrée, motivée).
2. `scripts/devbox/oi-dev.sh` — les verbes : `up` pose un bail par défaut
   de **55 minutes** ; `campagne` admet, verrouille, pose les étiquettes
   `campagne=` et `heartbeat=` sur le serveur, **crée un arbre de travail
   neuf** et un `TMPDIR` propre, exécute, puis relâche ; `close` supprime
   tout et clôt la session ; `cost` rend le coût de la session.
   `OI_DEV_NO_REUSE=1` rétablit le comportement actuel : une instance par
   campagne, création puis destruction immédiate.
3. `scripts/devbox/sweeper.py` — deuxième niveau, indépendant du Mac : il
   ne supprime jamais une campagne dont le verrou et le battement sont
   valides avant l'expiration ; il supprime une session **orpheline**
   (battement figé au-delà de la borne) sans attendre l'expiration ; il
   supprime toujours ce qui a dépassé l'expiration absolue, et l'inventaire
   final reste vide.

## Chemin d'erreur

Sept branches, sept gestes :

1. **fenêtre insuffisante** → la campagne est refusée avant de démarrer :
   fermer la session, ou en ouvrir une neuve ;
2. **verrou pris** → attendre la fin de la campagne en cours ;
3. **création partielle** (serveur créé, IP ou volume manquants, ou panne
   pendant la suppression) → nettoyage de ce qui existe, puis refus ;
4. **battement figé** → le balayeur supprime la session orpheline ;
5. **expiration atteinte pendant une campagne** → la campagne bornée finit
   ou est perdue, la ressource est supprimée : l'expiration absolue ne se
   prolonge jamais en silence ;
6. **prolongation demandée** → bornée, enregistrée avec son motif ; elle
   rend une seconde unité horaire due, que la livraison suivante nomme ;
7. **environnement changé** → fermeture explicite, puis session neuve.

## Interruption

Le registre est un fichier JSON écrit après chaque transition : une
interruption laisse la session dans un état lisible, et `close` la ferme.

## Reprise

La reprise exacte d'une campagne interrompue est inchangée
(`docs/DEVBOX.md`, six familles d'empreintes). **Réutiliser la machine ne
vaut jamais réutiliser une preuve** : chaque campagne repart d'un arbre
neuf, et son environnement est vérifié avant de démarrer.

## Surfaces jumelles

- la politique de durée et le verbe de fermeture : `scripts/devbox/oi-dev.sh`
  ↔ `docs/DEVBOX.md` — famille cartographiée, le document est nommé ici ;
- les bornes (bail par défaut, marge de nettoyage, borne d'orphelin) :
  définies dans `scripts/devbox/session.py`, lues par le shell et par
  `scripts/devbox/sweeper.py` — jamais recopiées dans le document, qui les
  nomme sans les chiffrer deux fois ;
- le coût : `cost` rend celui de la SESSION, et `docs/DEVBOX.md` dit qu'un
  coût par campagne ne se déclare plus.

## Doubles nécessaires

Une horloge simulée et une API Scaleway **stricte** : tout appel non
déclaré fait échouer le test. Le shell est exercé avec un faux `scw` et un
faux `ssh` qui journalisent leurs arguments.

## Bloqueur MVP contre dette

**Bloqueur** : quatre campagnes à venir, une unité horaire chacune.

**Dette nommée** :

- la composition exacte des 0,23 €/h n'est pas vérifiable avec la clé
  actuelle (`billing consumption` → « Insufficient permissions ») : le prix
  du calcul est lu au catalogue (PRO2-S **0,22338 €/h**), le volume
  `sbs_5k` 40 Go et l'IPv4 routée sont observés comme ressources
  facturables distinctes, mais leurs prix unitaires restent ceux de la
  grille publique inscrite dans le script. Checkpoint : un accès
  facturation, décision de Vincent ;
- `provision` échoue une fois sur deux juste après `up` (« scp: Connection
  closed »), et refuse une branche absente de GitHub : une session
  réutilisable réduit ces frictions sans les corriger. Checkpoint : aucun.

## Tests d'effet attendus

| preuve du mandat | test |
|---|---|
| 1. trois campagnes < 60 min, une création, une suppression | `test_trois_campagnes_ne_creent_qu_une_instance_et_une_suppression` |
| 2. jamais deux campagnes simultanées | `test_une_seconde_campagne_est_refusee_tant_que_le_verrou_tient` |
| 3. arbre neuf, aucun cache interdit | `test_chaque_campagne_recoit_un_arbre_neuf_et_un_tmpdir_propre` |
| 4. fenêtre insuffisante | `test_une_campagne_qui_ne_tient_pas_avant_l_expiration_est_refusee` |
| 5. fermeture explicite | `test_une_fermeture_explicite_supprime_toutes_les_ressources` |
| 6. création partielle nettoyée | `test_une_creation_partielle_est_nettoyee` |
| 7. session orpheline | `test_une_session_orpheline_est_supprimee_par_le_balayeur` |
| 8. campagne vivante préservée | `test_une_campagne_au_battement_valide_n_est_pas_supprimee` |
| 9. résidus détectés | `test_volume_ip_snapshot_et_image_residuels_sont_detectes` |
| 10 et 11 (comptabilité) | **livraison suivante**, découpage décidé par Vincent : registre de rapport, répartition analytique, seconde heure |
| 12. mode de sécurité | `test_le_mode_de_securite_retrouve_une_instance_par_campagne` |
| verrou non posé, battement perdu (constats du gate) | `test_un_verrou_qui_ne_se_pose_pas_arrete_la_campagne`, `test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec` |

## Estimation du paquet complet

**Trois chiffres, et la coupe qui les sépare.** Estimation au cadrage :
**230** (indication du mandat : 120 à 220). **Paquet complet mesuré :
332** — registre 220, shell 75, balayeur 37 ; l'écart venait de la
comptabilité et du nettoyage d'une création partielle. Le mandat exige de
couper au-delà de 300 : **Vincent a tranché le 2026-09-17, la comptabilité
part en seconde livraison**. Celle-ci mesure **275** (registre 173, shell
65, balayeur 37), marge de 25 lignes sous la cible, 8 fichiers sur 12,
morceaux QA mesurés au scellement ; la suivante portera le registre de
rapport (≈ 50 lignes) et les preuves 10 et 11.

**Round correctif (gate, run `35269503054`, tête `c9f9adb`)** : deux BLOCK
fondés, vérifiés avant correction — la boucle de battement taisait ses
échecs (`/dev/null 2>&1` sur toute la durée), et la première pose du verrou
n'était pas contrôlée ; un test de l'arbre neuf ne vérifiait pas le code de
retour des campagnes. Corrigés scènes rouges d'abord : le verrou non posé
arrête la campagne et relâche le registre, un battement perdu est écrit,
nommé et rend la campagne en échec. **Lignes : 275 → 285, recalibrées par
Vincent** (après le premier push) ; `main` intégré à `323a86d` avant le
rescellement.

**Troisième soumission (GO exceptionnel de Vincent, 2026-09-17)** — une
**reprise de processus évitable**, à consigner comme telle : ma scène du
battement perdu dépendait du temps (la campagne simulée finissait avant le
premier battement), verte sur ce Mac, rouge en CI. Elle est désormais
ORDONNÉE par la doublure : la campagne signale son démarrage et attend, le
battement tente sa pose, la doublure la fait échouer et signale l'échec
observé, la campagne est alors libérée. **Aucune ligne de production ne
change** ; trois exécutions locales consécutives sont vertes.

L'expiration **n'est pas séparée** de la réutilisation qu'elle sécurise :
admission, verrou, battement, bail et balayeur sont tous ici. Ce qui part
est la facture détaillée, dont `cost` rend déjà la valeur de session.

## Règle d'arrêt

Arrêt et rapport si : le paquet dépasse 300 lignes ou 12 fichiers ; la
protection du balayeur exige un accès que la clé n'a pas ; la validation
externe demanderait plus de deux unités horaires ; second blocage de la
même famille au gate.

## Clôture

Commentaire de clôture de la PR (bloc `cloture/1`), puis le rapport de la
première session réelle à plusieurs campagnes.

## Garanties et preuves

### Une seule instance pour plusieurs campagnes, et une seule suppression
- preuve: `tests/test_devbox_session.py::test_trois_campagnes_ne_creent_qu_une_instance_et_une_suppression`, `tests/test_devbox_session.py::test_une_fermeture_explicite_supprime_toutes_les_ressources`, `tests/test_devbox_session.py::test_le_mode_de_securite_retrouve_une_instance_par_campagne`
- exécution: suite CI
- fichiers: `scripts/devbox/oi-dev.sh`, `scripts/devbox/session.py`
- autorité: Vincent

### Une campagne ne démarre que si elle tient, et jamais à deux
- preuve: `tests/test_devbox_session.py::test_une_campagne_qui_ne_tient_pas_avant_l_expiration_est_refusee`, `tests/test_devbox_session.py::test_une_seconde_campagne_est_refusee_tant_que_le_verrou_tient`, `tests/test_devbox_session.py::test_chaque_campagne_recoit_un_arbre_neuf_et_un_tmpdir_propre`
- exécution: suite CI
- fichiers: `scripts/devbox/session.py`, `scripts/devbox/oi-dev.sh`
- autorité: Vincent

### Rien ne survit à l'expiration, et une session orpheline est supprimée
- preuve: `tests/test_devbox_sweeper.py::test_une_session_orpheline_est_supprimee_par_le_balayeur`, `tests/test_devbox_sweeper.py::test_une_campagne_au_battement_valide_n_est_pas_supprimee`, `tests/test_devbox_sweeper.py::test_volume_ip_snapshot_et_image_residuels_sont_detectes`, `tests/test_devbox_session.py::test_une_creation_partielle_est_nettoyee`
- exécution: suite CI
- fichiers: `scripts/devbox/sweeper.py`, `tests/test_devbox_sweeper.py`
- autorité: Vincent

### L'expiration ne se prolonge jamais en silence
- preuve: `tests/test_devbox_session.py::test_une_expiration_ne_se_prolonge_pas_en_silence`, `tests/test_devbox_sweeper.py::test_un_bail_echu_l_emporte_sur_un_battement_frais`, `tests/test_devbox_sweeper.py::test_une_session_sans_campagne_vit_jusqu_a_son_bail`
- exécution: suite CI
- fichiers: `scripts/devbox/session.py`, `scripts/devbox/sweeper.py`
- autorité: Vincent
