---
resultat_executable: Le VPS n'a plus de runner du produit v4 ni de chaîne de flux legacy qui puisse se rallumer, et son code actif se met à jour par `deploy/update.sh`, une avance rapide qui refuse d'écraser un fichier suivi modifié et ne touche jamais un fichier non suivi.
source_autoritative: docs/PILOTAGE.md
lignes_production_estimees: 80
branches_non_nominales: 6
budget_semantique: 4
base_integree: 9fbc21fc676374fd6495391b416437c35fa38d89
fichiers_declares: 11
---

# Tranche — Retirer la chaîne legacy du VPS et lui donner un chemin de mise à jour

*Première des deux livraisons du chantier « Arrêt de la collecte legacy et
clôture de l'instance de la Stratégie Positionnement » (mandat Vincent
2026-09-18, révisé le même jour). La seconde, « Clore l'instance de la
Stratégie Positionnement », journalise la décision dans le registre de la
machine et le pilotage. Paquet complet estimé : environ 80 lignes de
production ici, zéro dans la seconde (documents et registres seulement) ;
dix fichiers ici, cinq là-bas — marge large sous chaque plafond.*

**Capital directement financé : aucun. Impact maximal plausible : non
monétaire** — une mise à jour qui écraserait des données runtime, ou une
chaîne retirée qui se rallumerait seule. Preuve proportionnée : la suite et
le gate, aucune campagne.

## Incertitude décisionnelle réduite

**Le code actif du VPS peut-il se mettre à jour sans les runners du produit
v4, et sans jamais écraser une donnée runtime ?** Constat du 2026-09-18 :
`run-daily.sh` (06:33) et `run-intraday.sh` (13:03, semaine) faisaient
`git reset --hard origin/main` AVANT de lire leur drapeau de décommission,
remettant chaque jour les archives suivies `data/hl/*.gz` à leur version du
31 août — d'où l'univers vide du shadow sur quatre cycles sur six depuis le
14 septembre. Ces runners, la chaîne de flux (`hlflow.service` sans
`linger`, agrégateur `*/5`, positions) et le shadow sont retirés de la
crontab par décision de Vincent. Cette unité ferme la question du chemin de
mise à jour, et celle des mécanismes qui rallumeraient la chaîne.

## Métrique primaire

Métrique 2 protégée (time-to-first-real-risk, `ROADMAP-V5.2` §1.0bis) : le
premier aller-retour réel a besoin d'un VPS dont le code se déploie de façon
explicite et sûre, pas d'un effet de bord d'un produit mort.

## Chemin nominal

1. `deploy/update.sh [ref]`, à la main depuis une session SSH : verrou
   d'arbre partagé avec `run-qa.sh`, refus si un fichier suivi est modifié,
   `git fetch` puis `git merge --ff-only`, impression de l'avant et de
   l'après. Aucun cron ne l'appelle.
2. `deploy/vps-setup.sh` n'installe plus de cron et nomme `update.sh`.
3. `deploy/restart-hlflow.sh` refuse en tête : le canal qui sourçait
   `hlflow-install.sh` (réactivation du service, réinstallation de la ligne
   `*/5`) ne redémarre plus rien, et `hlflow-install.sh` rend la main avant
   toute installation (garde de retour en tête ; le reste du fichier est
   conservé et reste épinglé par ses tests). `run-daily.sh` ne change pas :
   il ne l'atteint qu'après son drapeau de décommission.
4. `.github/workflows/backup.yml` : lancement manuel seul, charge utile
   explicite et vide, refus à vide, aucune lecture ignorée, copie récursive.
5. Registre des briques et limites CI mis à jour ; le tag immuable
   `copie-froide-2026-09-17` a été posé sur `648fd99` avant cette livraison,
   avec l'absence des snapshots forward déclarée dans son message.

## Chemin d'erreur

1. **Fichier suivi modifié localement** → `update.sh` refuse (code 1), nomme
   les fichiers, n'écrit rien ; l'opérateur inspecte et décide.
2. **Arbre divergé** (HEAD n'est pas un ancêtre de la référence) → refus,
   rien n'est écrit ; l'opérateur décide d'un rebase ou d'un abandon.
3. **Fetch impossible** → refus, à rejouer quand le réseau revient.
4. **Verrou d'arbre occupé plus de 15 min** → refus ; le gate QA tient
   peut-être l'arbre, attendre.
5. **Charge utile de sauvegarde vide** → le workflow échoue avant tout SSH ;
   remplir `PAYLOAD` quand les journaux de Machine V2 existent.
6. **Push du marqueur `deploy/.hlflow`** → `restart-hlflow.sh` refuse ;
   relancer le collecteur est une décision de Vincent.

## Interruption

`update.sh` interrompu avant le merge n'a rien écrit ; interrompu pendant,
git laisse une avance rapide atomique ou l'arbre d'avant. Le verrou est
libéré à la sortie du shell.

## Reprise

Relancer `update.sh` : un arbre déjà à jour rend « déjà à jour » et code 0.

## Surfaces jumelles

- **Fermée** : le verrou d'arbre est le même fichier que `run-qa.sh`
  (`/tmp/oi-tree.lock`), pas une copie.
- **Déclarée** : `docs/CI-LIMITS.md` (document du workflow, modifié) décrit
  le nouveau contrat de `backup.yml` ; `docs/BRIQUES.md` porte les statuts
  arrêtés. `docs/PILOTAGE.md` n'est pas modifié ici — c'est l'objet de la
  seconde livraison.
- **Retirée** : `tests/test_findings.py` n'épingle plus la présence de
  `findings.jsonl` dans `backup.yml`, que la sauvegarde ne porte plus.

## Doubles nécessaires

Aucun double : les tests d'`update.sh` construisent un vrai dépôt git nu et
un vrai clone, avec des fichiers suivis, non suivis et ignorés.

## Bloqueur MVP contre dette

**Bloqueur** : un chemin de mise à jour non destructif, et aucun mécanisme
qui rallume la chaîne retirée.

**Dette nommée** : le branchement de la prochaine sauvegarde critique
(journaux d'intentions, décisions, exécution, fills, soldes du canary) se
fait quand ces fichiers existent sur le VPS — checkpoint : la livraison qui
les y écrit. Le code de la chaîne legacy reste dans l'arbre, sans
suppression, jusqu'à décision de Vincent.

## Tests d'effet attendus

- Avance rapide : le code avance, les fichiers non suivis et ignorés sont
  intacts, l'archive suivie inchangée — tombe si le script réécrit.
- Fichier suivi modifié : refus, HEAD inchangé, modification conservée —
  tombe si le script remet un `reset` ou un `checkout --`.
- Arbre divergé : refus sans écriture — tombe si `--ff-only` disparaît.
- Déjà à jour : code 0 et message — tombe si le script traite l'égalité
  comme une erreur.

## Règle d'arrêt

Si un composant actif s'avère dépendre d'un runner legacy, ou si
`update.sh` ne peut pas être isolé des données runtime, l'unité s'arrête
et rapporte — elle ne contourne pas.

## Garanties et preuves

### La mise à jour avance et ne touche pas les données runtime
- preuve: `tests/test_update_sh.py::test_a_fast_forward_updates_the_code_and_leaves_runtime_files_alone`, `tests/test_update_sh.py::test_an_up_to_date_tree_says_so_and_exits_zero`
- exécution: suite CI
- fichiers: `deploy/update.sh`, `tests/test_update_sh.py`
- autorité: Vincent

### Un fichier suivi modifié ou un arbre divergé fait refuser, rien n'est écrit
- preuve: `tests/test_update_sh.py::test_a_locally_modified_tracked_file_makes_the_update_refuse`, `tests/test_update_sh.py::test_a_diverged_tree_makes_the_update_refuse_without_writing`
- exécution: suite CI
- fichiers: `deploy/update.sh`, `tests/test_update_sh.py`
- autorité: Vincent

### Le registre lecteur des findings ne dépend plus de la sauvegarde
- preuve: `tests/test_findings.py::test_the_fold_in_reads_the_path_the_backup_actually_writes`
- exécution: suite CI
- fichiers: `tests/test_findings.py`, `.github/workflows/backup.yml`
- autorité: Vincent

## Constat VPS avant / après — relevés en lecture seule

*Avant : 2026-09-18 13:25 UTC. Arrêt exécuté par Vincent à 14:20 UTC
(script relu et borné : copie de la crontab, service désactivé, chaque
ligne commentée — rien de supprimé). Après : 14:22 UTC. Les relevés
complets sont cités dans le commentaire de clôture de la PR.*

| observable | avant (13:25 UTC) | après (14:22 UTC) |
|---|---|---|
| crontab root | 9 lignes actives : smoke 05:30, run-scan `*/5`, agrégateur + positions `*/5`, run-intraday 13:03, run-daily 06:33, watchdog 07:40, shadow 6×/j, archive 06:10, snapshot horaire | les 9 mêmes lignes, **toutes commentées** `# retire 2026-09-18 (decision Vincent) : …` ; dernier tir cron 14:20:01, rechargement 14:21:01 |
| copie de la crontab | — | `~/crontab-retiree-2026-09-18.txt`, 9 lignes, sha256 `7350ceb56aa8bc0a3140151cc51354771c99822da22ca4005a9b3e3a63bab0a9` |
| `hlflow.service` (`systemctl --user`) | `active running`, `enabled`, démarré à la seconde de chaque session SSH (`Linger=no`) | `inactive dead`, `disabled` ; fichier d'unité conservé, lien `default.target.wants` retiré |
| processus OpenInterests | `deploy/hlflow_ws.py` (démon) | aucun |
| services système | runner Actions, Caddy, cron | inchangés |
| Telegram / Machine V2 sur la machine | aucun service, aucun journal (seuls `telegram_offset*.json` du produit v4, 3 août) | idem — rien n'y dépendait des lignes retirées |
| archives suivies `data/hl/*.gz` | identiques au blob HEAD (31/08) | identiques, mêmes empreintes |
| OOM (dmesg) | 16 | 16 |

**Aucune ligne de l'ancienne crontab n'est nécessaire au premier
aller-retour réel.** `smoke.py` vérifie le pipeline éditorial v4 (14 échecs
sur 51 chaque matin) ; `watchdog.py` surveille neuf mécanismes dont sept
sont rouges depuis le 31 août et envoyait chaque matin une alerte Telegram
sans objet ; ni l'un ni l'autre ne lit un composant de Machine V2 ou de
Telegram, qui ne sont pas déployés sur la machine. La crontab reste donc
commentée telle quelle ; aucune restauration sélective n'est préparée.

**Tailles à 14:22 UTC, base de la vérification « ne croît plus »** (octets) :
`hlwal_HYPE.jsonl` 118 103 933 · `shadow_oi_binance.jsonl` 86 660 445 ·
`shadow_m1c1.jsonl` 27 047 · `hl/forward_2026-09-18.jsonl.gz` 234 025 ·
`hlflow_5m_HYPE.jsonl` 33 577 · `hlpos_HYPE.jsonl` 267 461. Le relevé de
contrôle, après au moins un intervalle de chaque cadence retirée, est dans
la clôture.

## Clôture

Voir le commentaire de clôture de la PR.
