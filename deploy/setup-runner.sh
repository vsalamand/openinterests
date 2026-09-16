#!/usr/bin/env bash
# Installe / met à jour le runner GitHub Actions AUTO-HÉBERGÉ.
#
# CIBLE (mandat Vincent 2026-09-16, architecture Fable) : un petit hôte
# Linux persistant et dédié au développement/CI — PLUS le VPS de
# production, qui exécute encore les crons de trading et ne doit plus
# rien exécuter pour la CI. `PRODUCTION_ENV_CHECK` (voir plus bas) est le
# seul endroit qui distingue encore les deux cibles possibles.
#
# POURQUOI UN RUNNER AUTO-HÉBERGÉ, À L'ORIGINE (round CTO
# self-hosted-runner-v1, 2026-08-23, GO 4/4) : `qa` et `probe` brûlaient
# 1 179 minutes facturées par cycle — 43,6 % d'un quota consommé à 90 % —
# alors que les deux ne font qu'SSHer sur une machine pour faire leur vrai
# travail. Sur place, le job est gratuit et le saut SSH disparaît. `tests`
# RESTE chez GitHub : 1 586 tests plus chromium sur une machine sans marge
# mémoire est la façon de réveiller l'OOM killer.
#
# CE QUE LE SIÈGE A TRANCHÉ, ET QUI EST APPLIQUÉ ICI :
#
# - `Restart=on-failure`, JAMAIS `always` (3 voix contre 1 ; et c'est la
#   doctrine du 2026-08-13, l'implémentation de référence est construite
#   contre `always`). Claude : « la mort doit crier, jamais boucler ».
#   D'où aussi `StartLimitBurst`/`StartLimitIntervalSec` : un service qui
#   bat de l'aile doit FINIR en échec, pas se réparer en silence.
# - UTILISATEUR DÉDIÉ, SANS SUDO, SANS ACCÈS AUX SECRETS DE PRODUCTION.
#   Claude : « un runner qui lit les clés vendeurs est un incident en
#   attente ». Le `.env` de production porte les clés vendeurs et les
#   jetons Telegram — le contrôle qui suit ne s'arme QUE si on installe
#   effectivement sur cette machine-là.
# - `_work/` HORS de `~/openinterests` (`/var/lib/actions-runner/_work`),
#   et `/tmp/oi-tree.lock` CONSERVÉ : le scan des */5 et les runners
#   quotidiens écrivent le même arbre, le verrou reste nécessaire même
#   en local.
# - VERSION ÉPINGLÉE, auto-update désactivé (`--disableupdate`) : une
#   mise à jour qui casse la compatibilité est un des modes silencieux
#   nommés par deux voix.
# - `SystemMaxUse=` sur journald AVANT d'ajouter un service : hygiène
#   avant l'installation, pas après.
#
# CE QU'IL FAUT FOURNIR : un jeton d'enregistrement, que seule une
# permission d'ADMINISTRATION du dépôt peut émettre — le `GITHUB_TOKEN`
# d'un workflow n'y a pas droit par conception. Passé par
# `RUNNER_REG_TOKEN` (éphémère, ~1 h) ou dérivé d'un PAT À PORTÉE FINE
# (Administration seule) dans `GH_RUNNER_REG_PAT` — jamais un jeton
# d'administration générale du dépôt.
#
# Idempotent : re-lancer ne ré-enregistre rien et ne casse rien.
set -euo pipefail

RUNNER_USER="${RUNNER_USER:-ghrunner}"
RUNNER_HOME="/var/lib/actions-runner"
RUNNER_VERSION="${RUNNER_VERSION:-2.336.0}"
# LE NOM DU SERVICE VIT ICI, UNE FOIS (constat [Q6] du gate, 2026-08-23,
# et il est merite) : ce script fermait la surface jumelle cote
# health_check tout en ecrivant le meme nom a TROIS endroits chez lui.
# `health_check.runner_unit()` lit cette ligne — garder la forme.
UNIT=/etc/systemd/system/actions.runner.openinterests.dev.service
SERVICE=$(basename "$UNIT" .service)
REPO_URL="https://github.com/vsalamand/openinterests"
LABELS="self-hosted,dev"

# LA BRANCHE « DEJA ROOT » N'A JAMAIS PU FONCTIONNER (constat [Q4] du
# gate) : avec SUDO="", `$SUDO -u "$RUNNER_USER" curl ...` devenait la
# commande invalide `-u ghrunner curl ...`, et sous `set -euo pipefail`
# l'installation cassait au premier telechargement. `sudo -u` n'a de sens
# que si `sudo` existe ; en root c'est `runuser` qui fait le travail.
if [ "$(id -u)" -ne 0 ]; then
  if sudo -n true 2>/dev/null; then SUDO="sudo -n"; else
    echo "FATAL: pas root et sudo sans mot de passe indisponible."
    exit 1
  fi
  as_runner() { sudo -n -u "$RUNNER_USER" "$@"; }
else
  SUDO=""
  as_runner() { runuser -u "$RUNNER_USER" -- "$@"; }
fi

# --- Le jeton d'enregistrement -------------------------------------------
# Éphémère par construction. S'il n'est pas fourni directement, on le
# dérive d'un PAT — mais JAMAIS on ne l'imprime.
TOKEN="${RUNNER_REG_TOKEN:-}"
if [ -z "$TOKEN" ] && [ -n "${GH_RUNNER_REG_PAT:-}" ]; then
  TOKEN=$(curl -sS -X POST \
    -H "Authorization: Bearer ${GH_RUNNER_REG_PAT}" \
    -H "Accept: application/vnd.github+json" \
    "https://api.github.com/repos/vsalamand/openinterests/actions/runners/registration-token" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin).get("token",""))')
fi

# --- Hygiène journald, AVANT d'ajouter un service -------------------------
# 107 Mo de journal sur 961 Mo de RAM : borner avant, pas après.
if ! grep -q "^SystemMaxUse=" /etc/systemd/journald.conf 2>/dev/null; then
  echo "SystemMaxUse=200M" | $SUDO tee -a /etc/systemd/journald.conf >/dev/null
  $SUDO systemctl restart systemd-journald || true
  echo "journald borné à 200M"
fi

# --- L'utilisateur dédié --------------------------------------------------
if ! id "$RUNNER_USER" >/dev/null 2>&1; then
  $SUDO useradd --system --create-home --home-dir "$RUNNER_HOME" \
    --shell /usr/sbin/nologin "$RUNNER_USER"
  echo "utilisateur $RUNNER_USER créé (système, sans shell, sans sudo)"
fi
$SUDO mkdir -p "$RUNNER_HOME/_work"
$SUDO chown -R "$RUNNER_USER:$RUNNER_USER" "$RUNNER_HOME"

# LE `.env` DE PRODUCTION RESTE HORS DE PORTÉE — MAIS SEULEMENT SUR LA
# MACHINE QUI EN A UN. `PRODUCTION_ENV_CHECK=1` arme le contrôle
# fail-closed d'origine (VPS) ; par défaut (0, l'hôte de dev/CI), il n'y
# a structurellement jamais de `.env` de production à protéger — l'armer
# quand même FATALerait tous les jours pour une machine qui n'a rien à
# cacher, et une alerte qui se déclenche à vide est une alerte qu'on
# arrête de lire (même doctrine que `RUNNER_EXPECTED_SINCE`).
if [ "${PRODUCTION_ENV_CHECK:-0}" = "1" ]; then
  # On le vérifie plutôt que de l'affirmer : un commentaire ne protège
  # rien.
  ENV_FILE="$(getent passwd "${HOST_USER:-$(logname 2>/dev/null || echo root)}" \
    | cut -d: -f6)/openinterests/.env"
  if [ -f "$ENV_FILE" ]; then
    $SUDO chmod 600 "$ENV_FILE"
    if as_runner test -r "$ENV_FILE" 2>/dev/null; then
      echo "FATAL: $RUNNER_USER peut lire le .env de production — refus d'installer."
      exit 1
    fi
    echo "vérifié : $RUNNER_USER ne peut pas lire le .env de production"
  else
    # LE CONSTAT [Q2], ET IL VISE JUSTE. Le commit precedent affirmait
    # « verifie, pas asserte, parce qu'un commentaire ne protege rien » —
    # et une mauvaise resolution de $HOST_USER sautait le controle EN
    # SILENCE, rendant vert un contrôle jamais execute. L'inverse exact de
    # ce qui etait promis, dans la ligne qui le promettait. Cette branche
    # ne s'atteint que si PRODUCTION_ENV_CHECK=1 : sur cette machine-là,
    # l'absence est toujours une résolution cassée, jamais un fait normal.
    echo "FATAL: .env introuvable a $ENV_FILE — impossible de verifier que"
    echo "       $RUNNER_USER n'y a pas acces. Refus d'installer : un runner"
    echo "       qui lit les cles vendeurs est un incident en attente."
    exit 1
  fi
else
  echo "PRODUCTION_ENV_CHECK non posé : hôte non-production, aucun .env attendu ici — contrôle ignoré."
fi

# --- Le runner ------------------------------------------------------------
if [ ! -f "$RUNNER_HOME/config.sh" ]; then
  TARBALL="actions-runner-linux-x64-${RUNNER_VERSION}.tar.gz"
  as_runner curl -sS -o "/tmp/$TARBALL" -L \
    "https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/${TARBALL}"
  $SUDO tar xzf "/tmp/$TARBALL" -C "$RUNNER_HOME"
  $SUDO chown -R "$RUNNER_USER:$RUNNER_USER" "$RUNNER_HOME"
  rm -f "/tmp/$TARBALL"
  echo "runner v${RUNNER_VERSION} déployé (version ÉPINGLÉE)"
fi

if [ ! -f "$RUNNER_HOME/.runner" ]; then
  if [ -z "$TOKEN" ]; then
    echo "FATAL: aucun jeton d'enregistrement (RUNNER_REG_TOKEN ou GH_RUNNER_REG_PAT)."
    echo "       Le runner est déployé mais NON enregistré — rien ne tourne."
    exit 1
  fi
  as_runner bash -c "cd '$RUNNER_HOME' && ./config.sh \
    --unattended --replace --disableupdate \
    --url '$REPO_URL' --token '$TOKEN' \
    --name 'dev' --labels '$LABELS' --work '_work'"
  echo "runner enregistré (labels: $LABELS, auto-update DÉSACTIVÉ)"
fi

# --- Le service, avec les sémantiques que le siège a tranchées ------------
$SUDO tee "$UNIT" >/dev/null <<UNITEOF
[Unit]
Description=GitHub Actions self-hosted runner (openinterests / dev)
After=network-online.target
# LA MORT DOIT CRIER, JAMAIS BOUCLER (siège CTO, 3 voix contre 1, et
# doctrine du 2026-08-13). on-failure restaure la capacité ; la limite
# de rafale garantit qu'un service qui bat de l'aile FINIT en échec au
# lieu de se réparer en silence pour toujours.
#
# CES DEUX CLÉS VIVENT ICI, DANS [Unit], JAMAIS DANS [Service] : sondé
# en production le 2026-08-24, StartLimitIntervalSec= sous [Service]
# est une clé INCONNUE pour ce systemd (« Unknown key name
# 'StartLimitIntervalSec' in section 'Service', ignoring » — vu dans
# systemd-analyze verify ET le journal), donc la limite retombait sur
# le défaut de 10s. Avec RestartSec=30 > 10s, le compteur de rafale ne
# s'accumule JAMAIS et le service aurait redémarré à l'infini — l'exact
# défaut que ce réglage devait fermer. Voir test_start_limit_lives_in_
# the_unit_section.
StartLimitBurst=4
StartLimitIntervalSec=600

[Service]
User=$RUNNER_USER
WorkingDirectory=$RUNNER_HOME
ExecStart=$RUNNER_HOME/run.sh
KillMode=process
KillSignal=SIGTERM
TimeoutStopSec=5min
# ATTENTION : ce heredoc est NON QUOTÉ (les variables $RUNNER_USER /
# $RUNNER_HOME doivent s'y développer) — donc tout backtick ou toute
# substitution de commande dans ces commentaires serait EXÉCUTÉE par
# bash. N'en mets jamais ici — voir test_no_command_substitution_risk.
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target
UNITEOF
$SUDO systemctl daemon-reload
$SUDO systemctl enable --now "$SERVICE"
sleep 3
STATE=$($SUDO systemctl is-active "$SERVICE" || true)
echo "service: $STATE"
[ "$STATE" = "active" ] || { echo "FATAL: le service n'est pas actif."; exit 1; }
echo "OK — cibler ce runner : runs-on: [self-hosted, dev] côté workflow."
