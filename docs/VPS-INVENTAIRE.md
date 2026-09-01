# Inventaire du VPS — constat du 2026-09-01

**Ceci est un CONSTAT, pas un plan d'arrêt.** Rien n'a été arrêté, désactivé ni
modifié. Le classement définitif d'un cron et tout ordre d'arrêt se décident
ailleurs, avec [`BRIQUES.md`](BRIQUES.md) sous les yeux.

Source : workflow `vps-inventory.yml` v2, run
[33488491958](https://github.com/vsalamand/openinterests/actions/runs/33488491958),
lecture seule, exécutée sous l'utilisateur du VPS via le canal SSH existant.

---

## Le fait qui corrige la mémoire projet

> **Le repo déclarait UN cron** (`run-daily.sh`, dans `deploy/vps-setup.sh`).
> **Il y en a NEUF.**

Et surtout : **l'archivage du substrat est déployé.** `docs/ETAT.md` le listait
en dette 🔴 irréversible — « ~1 060 bougies 4h meurent définitivement par jour
sans ce cron ». **C'est faux depuis son déploiement.** La dette est close.

---

## Les neuf crons

| Horaire (UTC) | Ce qu'il exécute | Étiquette |
|---|---|---|
| `10 6 * * *` | `archive_hl.py candles` puis `funding` | 🟥 **Substrat — irremplaçable** |
| `15 * * * *` | `archive_hl.py snapshot` | 🟥 **Substrat — irremplaçable** (horaire) |
| `*/5 * * * *` | `hlflow_ws.py --once` + `hlpos_cron.py`, sous `flock` | 🟥 **Collecteurs protégés** — arrêt = escalade Vincent |
| `5 0,4,8,12,16,20 * * *` | `shadow_m1c1.py` | 🟦 **Experiment #3** — collecte shadow du candidat M1-C1 |
| `30 5 * * *` | `smoke.py` | 🟩 Socle gardé (V5.2 partie 13) |
| `40 7 * * *` | `watchdog.py` | 🟩 Socle gardé (V5.2 partie 13) |
| `*/5 * * * *` | `run-scan.sh` | ⬜ **À qualifier** — scan intraday v4 |
| `3 13 * * 1-5` | `run-intraday.sh --skip-if-published` | ⬜ **À qualifier** — produit éditorial v4 |
| `33 6 * * *` | `run-daily.sh` | ⬜ **À qualifier** — brief quotidien v4 |

**Six des neuf sont protégés ou gardés.** Le périmètre « crons legacy » se
réduit à trois lignes, toutes du produit éditorial décommissionné par V5.2
partie 13 — et leur sort reste une décision de Vincent.

## Services

| Unité | État |
|---|---|
| `hlflow.service` (scope **`systemctl --user`**) | `loaded, active, running` — « OpenInterests — Hyperliquid taker-flow collector », `enabled` |
| `actions.runner.openinterests.vps.service` (scope système) | `active, running` |

## La collecte tourne — vérifié, pas supposé

```
data/hlflow_5m_*.jsonl        écrits le 1er sept. à 08:40 UTC
journal cron                  « ok collecteur hlflow (octets écrits)
                                — dernier effet 2026-09-01T07:35Z (0 h, budget 48 h) »
```

Contrôle effectué à 08:43 UTC : les fichiers avaient **trois minutes**.

## Machine

`vps-fr` · 39 j d'uptime · charge 0,00 · disque **5,9 G / 20 G (32 %)** ·
dépôt à jour sur `2bbd2c5`.

---

## Deux points à instruire, sans conclusion hâtive

**1. `hlflow.service` a peut-être besoin de `loginctl enable-linger`.**
Au moment du contrôle il affichait `active (running) since … 1s ago` — il
venait de démarrer, très probablement parce que la connexion SSH de
l'inventaire a réveillé le gestionnaire `--user`. Sans *linger*, un gestionnaire
utilisateur s'arrête à la dernière déconnexion : le service ne tournerait donc
qu'en présence d'une session ouverte.
**Ce n'est pas une perte de données** — le cron `*/5` appelle `hlflow_ws.py --once`
et c'est lui qui écrit, comme le prouve la fraîcheur ci-dessus. Mais si le
service est censé collecter en continu, il ne le fait pas ; et s'il est
redondant avec le cron, autant le savoir. **À vérifier :
`loginctl show-user <user> | grep Linger`.**

**2. L'inventaire v1 était aveugle, et il rassurait à tort.**
Il tournait sur le runner auto-hébergé, sous `ghrunner`, alors que le projet
vit sous un autre utilisateur. Il ne pouvait lire ni sa crontab ni ses unités
`--user`, et rapportait donc « aucun cron, aucun service projet ». Un
inventaire qui ne voit pas ce qu'il inventorie est pire que pas d'inventaire :
il invite à décider. C'est la raison de la v2.
