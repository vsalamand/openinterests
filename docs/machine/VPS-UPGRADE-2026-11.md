# Passage du VPS à 2 vCPU et 4 Go — préparation (2026-11-04)

*Décision de Vincent du 2026-11-03 (mandat du trade manuel, §0septies.5) : « oui au passage à 2 vCPU et 4 Go. Prépare
la migration et son coût. Procède dans l'enveloppe d'hébergement déjà autorisée ; si elle est dépassée, remonte
uniquement cet écart budgétaire. »*

## 1 · Le constat qui motive le changement

Chiffres mesurés le 2026-11-03 sur le VPS, avec `sar` et `vmstat` :
- le serveur échange en continu avec la mémoire de disque, à raison de 300 à 500 pages par seconde ;
- c'était déjà le cas la veille ;
- la charge monte à 20 et 28 lors des pics de 18:10 et 19:05 UTC, pour un seul cœur ;
- toutes les tâches en échec depuis le 2026-11-02 sont des dépassements de délai ;
- la génération des pages (`paper.py run`, chaque minute) prend environ 210 Mo et 40 % du processeur ; le négociant
  occupe 168 Mo.

## 2 · L'hébergement actuel et son coût

**Scaleway Dedibox, offre « VPS-START-2-XS »** : 1 vCPU, 1 Go, 20 Go, 4,99 € HT par mois (5,99 € TTC). Source : la
facture d'août 2026, n° 5419722. Le bloc d'adresses 64.31.63.0/24 est enregistré chez Limestone Networks (whois),
qui n'est pas l'hébergeur.

L'enveloppe d'hébergement autorisée n'est écrite nulle part dans le dépôt. La dépense en cours, 4,99 € HT par mois,
est la seule référence. La seule autre enveloppe documentée, au plus 10 € par mois, concerne la machine de
développement éphémère (`docs/DEVBOX.md`), pas la production.

## 3 · Les options au gabarit demandé

Les prix ont été lus par moteur de recherche le 2026-11-04 : les pages officielles refusent les robots. **Ils sont à
confirmer dans la console avant tout engagement.**

| Option | Gabarit | Prix mensuel HT | Écart avec aujourd'hui | Migration |
|---|---|---|---|---|
| A · Dedibox « VPS-START-2-M » | 3 vCPU, 4 Go, 40 Go | 14,49 € | **+9,50 € HT** (+11,40 € TTC) | Même hébergeur ; sur place si la console le permet, sinon un nouveau VPS (§4) |
| B · Hetzner Cloud « CX22 » (UE) | 2 vCPU, 4 Go, 40 Go | ≈ 4,59 € | dans l'enveloppe actuelle | Nouveau compte chez un nouvel hébergeur, nouvelle adresse, migration complète (§4) |

Dans la même gamme, la Dedibox « VPS-START-2-S » (2 vCPU, 2 Go, 6,99 €) n'atteint pas 4 Go.

**Recommandation : A, si la console permet le changement d'offre sur place.** Le système reste le même, l'adresse
aussi, et l'interruption est la plus courte.

Ce choix dépasse l'enveloppe actuelle de **9,50 € HT par mois**. C'est le seul écart que la décision demande de
remonter.

B tient dans l'enveloppe actuelle, mais il demande :
- un compte que seul Vincent peut ouvrir ;
- une migration complète ;
- la nouvelle adresse dans le tunnel et le suivi.

## 4 · La migration, quand elle se fait

Ce qui doit être conservé, relevé le 2026-11-04 :

| Élément | Où | Taille | Remarque |
|---|---|---|---|
| Code | `/root/openinterests` (clone git) | 845 Mo | Redéployé par bundle git, comme chaque déploiement |
| État de production | `/var/lib/openinterests` | 151 Mo | Journaux du négociant, registre d'approbation, préparations, captures, alertes, incidents |
| Secrets | `/etc/openinterests/*.env` (admin, approval, coingecko, paper) | 20 Ko | Copiés de serveur à serveur, jamais par ce Mac ni par git |
| Clé Testnet | `/run/openinterests-momentum/testnet.env` | — | En mémoire vive : un redémarrage l'efface. Vincent la redépose avec `scripts/machine/momentum_testnet_key.sh` |
| Unités systemd | `deploy/install-*.sh` | — | 14 unités activées, 6 services longs ; le négociant n'est jamais activé au démarrage |
| Caddy | `/etc/caddy/Caddyfile` | — | — |
| Crontab root | — | — | Vide aujourd'hui (collectes legacy arrêtées le 2026-09-18) |

**Option A, changement d'offre sur place**, dans la console Dedibox de Vincent :
1. Vérifier le compte Testnet : positions et ordres. Les protections restent chez l'exchange pendant l'arrêt du
   négociant.
2. Changer d'offre ; le VPS redémarre.
3. Contrôler la mémoire et le nombre de cœurs (`free -m`, `nproc`) ; vérifier que les services longs sont actifs.
4. Vincent redépose la clé Testnet, puis le négociant est redémarré à la main. Contrôler dans son journal
   `code_running`, `refused_permission` et `campaign_open`.
5. Mesurer : `sar -W` (échange avec le disque proche de 0) ; temps de la page SOL et de la page DOGE sur le VPS.

**Option B, ou A sans changement sur place, avec un nouveau serveur :**
1. Installer Ubuntu 24.04 et le clone au même commit que la production.
2. Copier l'état et les secrets de serveur à serveur.
3. Installer les unités avec `deploy/install-*.sh`.
4. Arrêter l'ancien négociant, recopier l'état modifié depuis, puis démarrer le nouveau, sur le même modèle qu'en A.
5. Vérifier comme en A.
6. Mettre la nouvelle adresse dans le tunnel, `known_hosts` et la mémoire du projet.
7. Garder l'ancien serveur une semaine, éteint, avant de le résilier.

## 5 · Ce qui attend Vincent

1. **L'écart budgétaire, si A est retenu : +9,50 € HT par mois.** B ne demande pas d'écart, mais un compte chez un
   nouvel hébergeur.
2. Le changement d'offre, ou l'ouverture du nouveau serveur, dans sa console : je n'y ai pas accès et n'y entre aucun
   identifiant.
3. Le redépôt de la clé Testnet après le redémarrage.

Tout le reste — vérifications, déploiement, redémarrages, mesures — se fait ensuite dans les bornes de
`docs/LIVRAISON.md`.
