# Un runner auto-hébergé sur le VPS pour `qa` et `probe` — question au siège CTO

MARQUEUR DE VERSION : `self-hosted-runner-v1`

Suite directe du round `qa-gate-polling-v1` (2026-08-23, 4/4 à 3/5).
Ce siège y a proposé, en une ligne et sans que personne ne la reprenne :

> *« Basculer l'étape d'attente (ou le gate entier) sur le runner
> auto-hébergé du VPS : minutes facturées ≈ 0, sémantique inchangée,
> aucune des trois questions ouvertes. »*

Vincent a validé d'aller la creuser (*« Ok go »*), puis d'en valider la
forme ici avant livraison. **Décision d'architecture** au sens de la
clause du 2026-08-13 : un processus long de plus sur la machine de
production, et une modification de la sémantique de supervision d'un
garde-fou de livraison.

## Les mesures, prises sur le VPS le 2026-08-23 à 21:11 UTC

| | mesuré |
|---|---|
| Mémoire | 961 Mo total · 324 utilisés · **636 disponibles** · swap 511 (32 utilisés) |
| Événements OOM sur 14 j | **0** |
| Disque | 5,7 Go / 20 Go — 13 Go libres |
| CPU | **1 cœur**, charge moyenne **0,04** |
| Plus gros consommateur | `systemd-journal` à **107,6 Mo** (inhabituellement gros) |
| Services longs déjà en place | caddy, cron, dbus, fwupd, multipathd, polkit, qemu-guest-agent, rsyslog, ssh, systemd-journald |
| Runner déjà installé | aucun (`~/actions-runner` absent, 0 service) |
| Dépôt | **privé**, 0 fork — la faille classique du runner auto-hébergé (une PR exécutant du code arbitraire) ne s'applique pas |

## Ce que ça récupère

Le gain n'est pas seulement l'attente : sur un runner auto-hébergé,
**la totalité du job est gratuite**.

| workflow | min/cycle | sur le VPS |
|---|---:|---|
| `qa` | 754 (27,9 %) | → 0 |
| `probe` | 425 (15,7 %) | → 0 |
| **total** | **1 179 (43,6 %)** | **récupérées** |

À comparer aux 272 min que `workflow_run` aurait sauvées, au prix des
trois pannes silencieuses que ce siège a jugées disqualifiantes.

Les deux workflows sont déjà de simples relais : ils SSHent sur ce même
VPS pour faire leur travail réel (`run-qa.sh`, `deploy/.probe`). Sur
place, le saut SSH disparaît aussi.

**`tests` RESTE chez GitHub, délibérément** : 1 586 tests plus Chromium
sur 1 cœur et 961 Mo est précisément la façon de réveiller l'OOM
killer que ce siège avait signalé. `qa` et `probe` sont liés aux
entrées/sorties (SSH, un appel modèle), pas au calcul.

## LE MODE DE PANNE QUE PERSONNE N'A EXAMINÉ

L'option a été proposée en une ligne, saluée par aucune autre voix,
réfutée par aucune — donc **son propre mode de défaillance n'a jamais
été regardé**. Il en a un, et il est exactement du type le plus cher
ici :

**Un runner auto-hébergé hors ligne ne fait pas échouer les jobs : il
les met en file d'attente, indéfiniment.** Pas de rouge, pas d'alerte,
pas de délai d'expiration côté dépôt. Le gate ne rend simplement jamais
de verdict — et l'agent fusionne par API. C'est « vert par absence »
déplacé d'un cran, la classe de défaut que ce projet paie en boucle, et
que ce dépôt a vécue trois fois aujourd'hui même (le gate `skipped` d'un
push forcé, `prereg` jamais appelé, le chart qui fuitait).

Il est fermable, contrairement aux trois de `workflow_run` — l'état d'un
runner est interrogeable par API — mais le garde-fou doit partir DANS le
même lot que l'installation, jamais après. C'est littéralement la leçon
de `prereg` de ce soir : un mécanisme livré sans sa vérification d'effet
peut ne jamais tourner pendant huit jours sans que personne le voie.

## Les questions

1. **Le mode de panne ci-dessus.** Le garde-fou envisagé :
   `health_check` interroge quotidiennement l'état du runner par API et
   rend FAIL s'il est `offline`, plus une détection des jobs en file
   au-delà de N minutes. Est-ce suffisant ? **Quels AUTRES modes
   silencieux** ouvre un runner auto-hébergé que ni le round précédent
   ni ce document n'ont nommés ?

2. **La supervision.** Le runner s'installe en service systemd. La
   position connue de ce siège est que l'implémentation de référence est
   construite CONTRE `Restart=always` — *« un service qui redémarre en
   silence pour toujours est la panne que ce projet paie le plus »*.
   Quelles sont les bonnes sémantiques de redémarrage pour un service
   dont la mort est silencieuse PAR CONSTRUCTION (la file d'attente
   remplace l'échec) ? Le raisonnement anti-`Restart=always` tient-il
   ici, ou s'inverse-t-il ?

3. **L'isolation par rapport à la production.** Le job tournerait sur la
   machine qui exécute les runners de production. Aujourd'hui `qa.yml`
   SSHe puis prend `/tmp/oi-tree.lock` avant de toucher
   `~/openinterests`. En local, le verrou d'arbre est-il toujours
   nécessaire (oui a priori — le scan des */5 et les runners quotidiens
   écrivent dans le même arbre), et le **workspace propre du runner**
   (`_work/`) risque-t-il d'entrer en collision avec l'arbre de
   production, ou faut-il au contraire l'y contraindre explicitement ?
   Le disque supporte-t-il les deux (13 Go libres) ?

4. **Le périmètre.** `qa` + `probe` sur le VPS, `tests` chez GitHub :
   est-ce le bon découpage sur 1 cœur / 961 Mo ? Y a-t-il un workflow
   que j'aurais tort de laisser chez GitHub, ou un que j'aurais tort de
   déplacer ?

5. **Les identifiants.** Le runner porte un jeton d'enregistrement et
   une identité machine sur une boîte qui héberge déjà le `.env` de
   production (clés vendeurs, jetons Telegram). Quelle posture — quel
   utilisateur, quels droits, quelle rotation ?

**Contraintes permanentes rappelées.** (a) Toute recommandation
d'ATTENDRE chiffre ce que l'attente coûte : ici l'inaction coûte
~43 % du quota par cycle, sur un quota consommé à 90 % avec 9 jours à
tenir. (b) Le but est de FAIRE MARCHER, pas de retrancher : cette
proposition n'enlève rien et ne réduit aucune couverture — si une
réponse consiste à voir moins (moins de sondes, moins de gates, un
périmètre réduit), elle doit démontrer le coût de GARDER.
