#!/usr/bin/env bash
# oi-dev — the ephemeral Scaleway dev machine of OpenInterests, from the Mac.
#
#   oi-dev.sh up [minutes]    create the machine (lease: 55 min by default, max 240) and arm the guard
#   oi-dev.sh campagne <nom> [--oi] -- <cmd…>  run ONE campaign in the session: a fresh tree, a clean TMPDIR
#                             (--oi: as the unprivileged user `oi` — the mutation campaign's way)
#   oi-dev.sh prolonger <min> <motif>  extend the session (≤ 60 min a call): ledger, expires= tag and guard together
#   oi-dev.sh close           end the session: delete everything, then close its ledger
#   oi-dev.sh provision [br]  put GitHub's <br> (default main) on it, verified by SHA, and install
#   oi-dev.sh ssh [cmd…]      open a shell, or run one command
#   oi-dev.sh fetch <branch>  bring a branch committed on the machine back to the Mac, to push it
#   oi-dev.sh down            delete server, IP and volumes, then prove the project is empty
#   oi-dev.sh inventory       list every billable object of the project (exit 1 if any)
#   oi-dev.sh cost            the session's billed hours and cost, from the recorded lifetime
#   oi-dev.sh sweeper-deploy  install or update the independent sweeper (Serverless Job, every 10 min)
#
# Scaleway profile `oi-dev`: an APPLICATION key limited to the openinterests-dev
# project — never a personal key, never the production project.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(git -C "$HERE" rev-parse --show-toplevel)
STATE=${OI_DEV_STATE:-$HOME/.cache/openinterests/devbox}
KEY=${OI_DEV_SSH_KEY:-$HOME/.ssh/openinterests_dev.pub}
ZONE=${OI_DEV_ZONE:-fr-par-1}
TYPE=${OI_DEV_TYPE:-PRO2-S}
DISK_GB=40
IP_EUR_H=0.005            # flexible IPv4, public price 2026-09
SBS_EUR_GB_MONTH=0.087    # block storage 5K, public price 2026-09
POLL=${OI_DEV_POLL:-5}    # seconds between two API polls
TRIES=${OI_DEV_TRIES:-60} # polls before an explicit failure — no endless wait
SCW() { scw -p oi-dev "$@"; }
SESSION="$STATE/session.json"
# Le registre décide, jamais ce script. `OI_DEV_LEDGER` est la couture par
# laquelle les scènes injectent une panne du registre, sans horloge.
LEDGER() { ${OI_DEV_LEDGER:-python3 "$HERE/session.py"} "$@"; }
mkdir -p "$STATE"

die() { echo "oi-dev: $*" >&2; exit 1; }
state() { cat "$STATE/$1" 2>/dev/null || true; }

ssh_config() {
  cat > "$STATE/ssh_config" <<EOF
Host oi-dev
  HostName $(state ip)
  User root
  IdentityFile $KEY
  IdentitiesOnly yes
  ForwardAgent no
  BatchMode yes
  ServerAliveInterval 30
  StrictHostKeyChecking accept-new
  UserKnownHostsFile $STATE/known_hosts
EOF
}
on_box() { ssh -F "$STATE/ssh_config" oi-dev "$@"; }

# 0 = vide et PROUVÉ vide · 1 = des ressources subsistent · 2 = INVÉRIFIABLE.
# Appelée dans une liste `&&`/`||`, cette fonction s'exécute avec `set -e`
# inhibé : une clé refusée rendait une liste vide, donc « projet vide », sur
# des ressources bien facturées. L'IMAGE compte aussi — le balayeur la
# supprime, donc l'inventaire doit la voir.
inventory() {
  local found=0 kind brut out
  for kind in "instance server" "instance ip" "block volume" "block snapshot" \
              "instance snapshot" "instance image"; do
    # shellcheck disable=SC2086
    if ! brut=$(SCW $kind list zone="$ZONE" -o json 2>&1); then
      echo "oi-dev: inventaire invérifiable — $kind : $brut" >&2
      return 2
    fi
    out=$(printf '%s' "$brut" | jq -r '.[] | .name // .address // .id') \
      || { echo "oi-dev: inventaire illisible — $kind" >&2; return 2; }
    echo "$kind: ${out:-(none)}"
    [ -z "$out" ] || found=1
  done
  return $found
}

# « Vide » ne se dit qu'après une vérification RÉUSSIE.
prouver_vide() {
  local rc=0; inventory || rc=$?
  case "$rc" in
    0) echo "project empty: nothing is billed any more" ;;
    2) die "inventaire invérifiable — ne rien conclure, ni vide ni occupé" ;;
    *) die "des ressources subsistent — lancer 'down' ou 'inventory'" ;;
  esac
}

sweeper_id() {
  SCW jobs definition list -o json \
    | jq -r '.[] | select(.name == "oi-dev-sweeper") | .id' | head -1
}
last_run() {
  SCW jobs run list job-definition-id="$1" order-by=created_at_desc -o json \
    | jq -r '"\(.[0].state // "none") \(.[0].id // "sans-identifiant")"'
}

# The independent stop must work BEFORE a machine exists. A missing sweeper,
# or one whose last pass did not succeed, would fail silently exactly when
# the Mac sleeps — so no machine is created until it is healthy.
sweeper_ok() {
  local id state
  id=$(sweeper_id) || die "l'état du balayeur est invérifiable"
  [ -n "$id" ] || die "no sweeper — run 'sweeper-deploy' before any session"
  local passage
  state=$(last_run "$id") || die "l'état du balayeur est invérifiable"
  passage=${state#* }; state=${state%% *}
  [ "$state" = succeeded ] \
    || die "dernier passage du balayeur '$state' (run $passage) — lire ses journaux, ou attendre le passage suivant"
}

# LA SÉANCE RÉELLE AVANT LA MACHINE (Vincent, 2026-11-22 : « pourquoi tu n'attends pas ces tests avant de lancer la
# machine ? ») : le geste réel d'un utilisateur seul sur Testnet — dix minutes, aucune dépense — passe avant toute
# qualification payante. Une machine ne se crée que si la tête de main a sa preuve datée, écrite après la séance
# (`$STATE/seances/<sha>`), ou si `OI_DEV_SANS_SEANCE` dit pourquoi elle n'en a pas besoin (un essai d'outil, pas une
# qualification) — motif gardé dans `$STATE/sans-seance.log`, jamais silencieux.
seance_reelle() {
  local head
  head=$(git -C "$REPO" rev-parse origin/main 2>/dev/null) || die "origin/main illisible : la séance réelle est invérifiable"
  if [ -s "$STATE/seances/$head" ]; then
    echo "oi-dev: séance réelle de ${head:0:8} : $(head -1 "$STATE/seances/$head")"
  elif [ -n "${OI_DEV_SANS_SEANCE:-}" ]; then
    echo "$(date -u +%FT%TZ) ${head:0:8} $OI_DEV_SANS_SEANCE" >> "$STATE/sans-seance.log"
    echo "oi-dev: sans séance réelle — motif : $OI_DEV_SANS_SEANCE"
  else
    die "aucune séance réelle sur ${head:0:8} ($STATE/seances/$head) : le geste réel sur Testnet passe avant la machine payante — ou OI_DEV_SANS_SEANCE=<motif> pour un essai d'outil"
  fi
}

up() {
  local minutes=${1:-}
  [ -n "$minutes" ] || minutes=$(LEDGER defaut -) \
    || die "le registre n'a pas rendu le bail par défaut"
  [ "$minutes" -le 240 ] || die "a lease above 240 min is refused"
  sweeper_ok
  seance_reelle
  # UNE SESSION ENCORE OUVERTE NE S'EFFACE PAS : `ouvrir` écrasait son
  # histoire, campagne interrompue comprise.
  # `OI_DEV_NO_REUSE=1` est le RETOUR ARRIÈRE : il rend le comportement
  # d'avant la réutilisation, ce garde compris — sinon il ne débloque rien
  # le jour où la réutilisation coince.
  [ "${OI_DEV_NO_REUSE:-}" = 1 ] || [ ! -s "$SESSION" ] \
    || [ "$(LEDGER etat "$SESSION")" = inactive ] \
    || die "session encore ouverte — lancer 'close' avant un nouvel 'up'"
  prouver_vide >/dev/null   # ni machine créée à l'aveugle, ni sur un projet occupé
  # Le projet vient d'être prouvé vide : clore une session restée ouverte
  # est alors un CONSTAT, pas un effacement — et c'est la seule façon que le
  # retour arrière ne bute pas à son tour sur le registre.
  if [ "${OI_DEV_NO_REUSE:-}" = 1 ] && [ -s "$SESSION" ] \
     && [ "$(LEDGER etat "$SESSION")" != inactive ]; then
    LEDGER fermer "$SESSION" >/dev/null \
      || die "le registre n'a pas clos la session abandonnée"
  fi
  local expires=$(( $(date +%s) + minutes * 60 ))
  local json
  json=$(SCW instance server create zone="$ZONE" type="$TYPE" image=ubuntu_noble \
          name="oi-dev-$(date -u +%Y%m%d-%H%M)" root-volume="sbs:${DISK_GB}GB" ip=ipv4 \
          tags.0=oi-dev tags.1="expires=$expires" -o json)
  echo "$json" | jq -r .id > "$STATE/id"
  echo "$json" | jq -r '.creation_date' > "$STATE/created"
  rm -f "$STATE/deleted" "$STATE/known_hosts"
  SCW instance server wait "$(state id)" zone="$ZONE" >/dev/null
  SCW instance server get "$(state id)" zone="$ZONE" -o json \
    | jq -r '(.public_ip.address // .public_ips[0].address) // empty' > "$STATE/ip"
  # LE VOLUME SE LIT PAR SA RÉFÉRENCE, jamais par la forme de la sortie du
  # serveur : la CLI rend `Volumes` (majuscule), et une clé absente donnait
  # une session née en nettoyage, incapable d'admettre une campagne
  # (constaté sur la machine réelle le 2026-09-18).
  SCW block volume list zone="$ZONE" -o json \
    | jq -r --arg s "$(state id)" 'map(select(any(.references[]?;
        .product_resource_id == $s))) | .[0].id // empty' > "$STATE/volume"
  ssh_config
  # UNE ÉCRITURE DU REGISTRE QUI ÉCHOUE N'EST JAMAIS UN SUCCÈS. Sans
  # registre, la machine existe sans état récupérable : on la supprime.
  LEDGER ouvrir "$SESSION" serveur="$(state id)" ip="$(state ip)" \
    volume="$(state volume)" bail_min="$minutes" \
    || { rm -f "$SESSION"
         echo "oi-dev: le registre n'a pas enregistré la session — suppression du serveur $(state id)" >&2
         down; die "registre refusé — machine supprimée"; }
  # The local guard: deletes at the lease even if this terminal is closed.
  [ "${OI_DEV_GUARD:-1}" = 0 ] || nohup caffeinate -i sh -c "sleep $(( minutes * 60 )); exec '$HERE/oi-dev.sh' down" \
    > "$STATE/guard.log" 2>&1 &
  [ "${OI_DEV_GUARD:-1}" = 0 ] || echo $! > "$STATE/guard"
  # L'ÉTAT RÉEL SE DIT ICI, pas à la première campagne refusée : une
  # session née `nettoyage` (volume introuvable) n'admet aucune campagne.
  local etat; etat=$(LEDGER etat "$SESSION") || die "registre illisible"
  echo "machine $(state id) at $(state ip), session $etat, deleted at $(date -u -r "$expires" +%H:%MZ) at the latest"
  [ "$etat" = active ] || die "session $etat : aucune campagne ne sera admise — lancer 'close'"
}

# UNE PROLONGATION DÉPLACE LES TROIS ARRÊTS ENSEMBLE, ou aucun. `up` borne le
# bail à 240 min, et l'admission exige la durée de la campagne PLUS la marge
# de nettoyage : une campagne complète de 240 min n'était admissible qu'après
# `session.py prolonger` — qui ne déplaçait ni l'étiquette `expires=` du
# balayeur ni la garde locale, laquelle supprimait alors la machine en pleine
# campagne (revue Codex de c2007d8b). Hors campagne seulement : l'étiquette
# posée ici retire le verrou qu'une campagne en cours tient sur le serveur.
prolonger() {
  local minutes=${1:-} motif=${2:-} expire guard
  [[ "$minutes" =~ ^[0-9]+$ ]] || die "prolonger <minutes> <motif> : minutes entières"
  [ -n "$motif" ] || die "une prolongation sans motif n'est pas comptable"
  [ -s "$SESSION" ] && [ "$(LEDGER etat "$SESSION")" = active ] || die "aucune session active à prolonger"
  [ "$(python3 -c 'import json,sys; print(bool(json.load(open(sys.argv[1]))["verrou"]))' "$SESSION")" = False ] \
    || die "une campagne tient la session : prolonger avant de la lancer"
  LEDGER prolonger "$SESSION" minutes="$minutes" motif="$motif" \
    || die "le registre a refusé la prolongation"
  etiquettes || die "registre prolongé, étiquette expires= NON déplacée — relancer 'prolonger' ou 'close'"
  expire=$(LEDGER expire "$SESSION") || die "registre illisible"
  if [ "${OI_DEV_GUARD:-1}" != 0 ]; then
    guard=$(state guard)
    if [ -n "$guard" ]; then pkill -P "$guard" 2>/dev/null || true; kill "$guard" 2>/dev/null || true; fi
    nohup caffeinate -i sh -c "sleep $(( expire - $(date +%s) )); exec '$HERE/oi-dev.sh' down" \
      > "$STATE/guard.log" 2>&1 &
    echo $! > "$STATE/guard"
  fi
  echo "session prolongée de $minutes min : suppression à $expire (epoch) au plus tard, étiquette et garde comprises"
}

provision() {
  local ref=${1:-main} sha essais=0
  # UNE MACHINE QUI NE RÉPOND PAS NE S'ATTEND PAS SANS FIN : 56 minutes
  # perdues dans le vide le 2026-09-18, pour une heure facturée et zéro
  # campagne.
  [ -n "$(state id)" ] && [ -f "$STATE/ssh_config" ] \
    || die "aucune machine — lancer 'up' d'abord"
  until ssh -F "$STATE/ssh_config" -o ConnectTimeout=5 oi-dev true 2>/dev/null; do
    essais=$((essais + 1))
    [ "$essais" -lt "$TRIES" ] \
      || die "serveur $(state id) jamais joignable après $((TRIES * POLL)) s — le fermer ('close') plutôt que d'attendre"
    sleep "$POLL"
  done
  sha=$(git -C "$REPO" ls-remote origin "refs/heads/$ref" | cut -f1)
  [ -n "$sha" ] || die "branch $ref is not on GitHub — push it first"
  git -C "$REPO" fetch -q origin "$ref"
  git -C "$REPO" bundle create "$STATE/repo.bundle" "refs/remotes/origin/$ref" 2>/dev/null
  scp -q -F "$STATE/ssh_config" "$STATE/repo.bundle" "$HERE/provision.sh" oi-dev:/root/
  on_box "set -e
    [ -d /root/openinterests ] || git init -q -b main /root/openinterests
    cd /root/openinterests
    git remote get-url origin >/dev/null 2>&1 || git remote add origin https://github.com/vsalamand/openinterests.git
    git fetch -q /root/repo.bundle refs/remotes/origin/$ref:refs/remotes/origin/$ref
    git checkout -q -B $ref $sha
    test \"\$(git rev-parse HEAD)\" = $sha
    bash /root/provision.sh"
  echo "machine at GitHub $ref = $sha"
}

fetch() {
  local branch=${1:?branch name}
  GIT_SSH_COMMAND="ssh -F $STATE/ssh_config" \
    git -C "$REPO" fetch "oi-dev:/root/openinterests" "$branch:$branch"
  echo "branch $branch is now on the Mac: git push origin $branch"
}

# UNE RESSOURCE DÉJÀ ABSENTE EST UNE SUPPRESSION RÉUSSIE : l'objectif est
# « plus rien de facturé », pas « j'ai appuyé sur le bouton ». Compter ce
# refus comme un échec a verrouillé l'outil entier le 2026-09-18 — `close`
# refusait, donc le registre restait ouvert, donc `up` refusait.
# UNE ABSENCE SE PROUVE, elle ne se déduit jamais d'un échec : une panne
# réseau, un jeton expiré ou un quota font échouer la lecture exactement
# comme le ferait une machine disparue. Le catalogue lu ET analysé, la
# ressource introuvable dedans : c'est une preuve. Illisible : aucune
# conclusion. Même règle que `_disparue` du balayeur, sur l'autre frontière.
absent() {
  local brut vus
  brut=$(SCW instance server list zone="$ZONE" -o json) || return 1
  vus=$(printf '%s' "$brut" | jq -r '.[].id') || return 1
  ! printf '%s\n' "$vus" | grep -qx "$1"
}

down() {
  local id; id=$(state id)
  if [ -n "$id" ]; then
    SCW instance server terminate "$id" zone="$ZONE" with-ip=true with-block=true \
      || SCW instance server delete "$id" zone="$ZONE" with-ip=true with-volumes=all \
      || absent "$id" \
      || die "suppression refusée pour $id, et son absence n'est pas prouvée"
    local tries=0
    while SCW instance server get "$id" zone="$ZONE" >/dev/null 2>&1; do
      tries=$((tries + 1))
      [ "$tries" -lt "$TRIES" ] \
        || die "server $id still exists after $((TRIES * POLL)) s — delete it in the console"
      sleep "$POLL"
    done
  fi
  # macOS `caffeinate` keeps the ORIGINAL pid for the command it runs: the
  # recorded guard pid is the process that becomes this very `down` at the
  # lease. Stop the guard only when it is another process, with its children.
  local guard; guard=$(state guard)
  if [ -n "$guard" ] && [ "$guard" != "$$" ]; then
    pkill -P "$guard" 2>/dev/null || true
    kill "$guard" 2>/dev/null || true
  fi
  sleep "${OI_DEV_SETTLE:-10}"   # the volume detaches after the server is gone
  prouver_vide
  # L'HORODATAGE DE SUPPRESSION, qui nourrit le coût, n'est écrit qu'APRÈS
  # la preuve : l'écrire avant faisait dater une suppression non vérifiée.
  [ -s "$STATE/deleted" ] || date -u +%Y-%m-%dT%H:%M:%SZ > "$STATE/deleted"
}

# UNE SESSION, PLUSIEURS CAMPAGNES — et une seule à la fois.
#
# Le verrou et le battement vivent sur les ÉTIQUETTES du serveur : le
# balayeur ne lit que Scaleway, jamais ce Mac. Sans elles, il ne saurait pas
# distinguer une campagne vivante d'une session dont le propriétaire a
# disparu.
etiquettes() {
  # LE BAIL POSÉ SUR LA MACHINE VIENT DU REGISTRE : une lecture qui échoue
  # écrivait `expires=` vide, que le balayeur lit comme « pas de bail » et
  # remplace par sa borne de secours — une PROLONGATION SILENCIEUSE. Le bail
  # est validé comme un ENTIER, pas comme « non vide ».
  # ELLE REND, ELLE NE SORT PAS : appelée en `||`, un `exit` ici tuerait la
  # compensation de l'appelant — registre laissé verrouillé, panne muette.
  local expire
  expire=$(LEDGER expire "$SESSION") && [[ "$expire" =~ ^[0-9]+$ ]] \
    || { echo "oi-dev: le registre n'a pas rendu une expiration lisible (« $expire »)" >&2; return 1; }
  local args=(tags.0=oi-dev "tags.1=expires=$expire")
  [ -z "${1:-}" ] || args+=("tags.2=campagne=$1" "tags.3=heartbeat=$2")
  SCW instance server update "$(state id)" zone="$ZONE" "${args[@]}" >/dev/null
}

arreter_battement() {
  [ -n "${battement:-}" ] || return 0
  pkill -P "$battement" 2>/dev/null || true   # l'appel `scw` en vol d'abord
  kill "$battement" 2>/dev/null || true
  wait "$battement" 2>/dev/null || true
  battement=""
}
battement_perdu() { echo "$1 $(date -u +%H:%M:%SZ)" >> "$STATE/battement"; exit 1; }

campagne() {
  local nom=${1:-} motif issue=succes battement comme=root arbre clone lance
  case "$nom" in
    ''|*[!A-Za-z0-9._-]*) die "nom de campagne invalide : « $nom »" ;;
  esac
  shift
  [ "${1:-}" != "--oi" ] || { comme=oi; shift; }
  [ "${1:-}" = "--" ] && shift
  local duree=${OI_DEV_CAMPAGNE_MIN:-25}
  # LE MODE DE SÉCURITÉ : une instance par campagne, comme avant ce
  # chantier. Il ne réutilise rien, et se retire par une seule variable.
  if [ "${OI_DEV_NO_REUSE:-}" = 1 ]; then up "$((duree + 10))" >/dev/null; fi
  [ -s "$SESSION" ] || die "aucune session ouverte — lancer 'up' d'abord"
  motif=$(LEDGER admettre "$SESSION" duree_min="$duree") \
    || die "campagne $nom refusée : $motif"
  LEDGER demarrer "$SESSION" campagne="$nom" duree_min="$duree" \
    || die "le registre n'a pas ouvert la campagne $nom"
  # UN BATTEMENT QUI SURVIT À LA COMMANDE re-pose le verrou d'une campagne
  # morte, invente une cause à la suivante, et fait croire au balayeur qu'une
  # session tuée travaille encore. Il meurt AVEC ses enfants ; le registre
  # est relâché avant de sortir, un relâchement qui échoue est DIT. Posé dès
  # le registre ouvert : la pose du verrou est un appel réseau, interruptible.
  trap 'arreter_battement
        LEDGER terminer "$SESSION" issue=interrompue || echo "oi-dev: registre non relâché — close le soldera" >&2
        etiquettes || echo "oi-dev: verrou laissé sur le serveur — le balayeur le lira comme orphelin" >&2
        die "campagne $nom interrompue"' INT TERM HUP
  # LE VERROU EST POSÉ, OU RIEN NE COMMENCE. Sans cette étiquette, le
  # balayeur ne distingue plus cette campagne d'une session abandonnée.
  rm -f "$STATE/battement"
  etiquettes "$nom" "$(date +%s)" || {
    LEDGER terminer "$SESSION" issue="verrou-non-pose" \
      || die "le registre n'a pas relâché la campagne $nom"
    die "campagne $nom: le verrou n'a pas pu être posé sur le serveur"; }
  # Détaché, mais JAMAIS muet sur sa panne : un battement qui se fige en
  # silence laisserait le balayeur supprimer la machine vingt minutes plus
  # tard sans que personne ait vu passer l'échec (constat du gate).
  ( while sleep "${OI_DEV_BATTEMENT:-300}"; do
      etiquettes "$nom" "$(date +%s)" || battement_perdu étiquette
      LEDGER battre "$SESSION" || battement_perdu registre
    done ) >/dev/null 2>&1 & battement=$!
  # UN ARBRE NEUF PAR CAMPAGNE : réutiliser la machine ne vaut jamais
  # réutiliser une preuve. Le clone, le TMPDIR et les caches repartent de
  # zéro ; le journal de reprise, lui, est contractuel et reste.
  # `pipefail` N'EST PAS UN CONFORT : sans lui, un `| tee | tail` chez
  # l'appelant ne rend que le statut de `tail`, et une campagne MORTE est
  # enregistrée `succes` (première utilisation réelle, 2026-09-18).
  #
  # LE TMPDIR VA EN MÉMOIRE. `/tmp` est un tmpfs ; le disque du serveur est
  # un volume réseau où la campagne attend ses écritures — mesuré neuf fois
  # plus lent, campagne inutilisable. L'isolation ne vaut rien si elle
  # déplace le travail sur le mauvais disque.
  #
  # LE TMPDIR VAUT POUR TOUTE LA COMMANDE, pas pour son premier maillon : posé
  # en préfixe (`TMPDIR=… $*`), il ne valait que pour la première commande
  # d'une commande composée — l'essai à 24 travailleurs du 2026-11-24 a bâti
  # ses arbres directement sous /tmp. Il est exporté.
  #
  # `--oi` : LA CAMPAGNE DE MUTATIONS TOURNE SANS PRIVILÈGE. `orders/mainnet_go.py`
  # refuse une version installée sous un dossier que son service peut écrire ;
  # en root, tout dossier l'est, et le socle du chemin d'ordre était rouge sur
  # 26 tests (ad5f2dfc, 2026-11-24). L'arbre est alors un clone autonome chez
  # `oi` — ni objets partagés ni liens durs vers /root, qu'il ne lit pas —, la
  # limite de fichiers est levée avant de quitter root (`setpriv` la garde), et
  # l'environnement est celui de `oi` : HOME (le journal de reprise y vit),
  # USER et LOGNAME (pytest nomme son dossier temporaire d'après eux), TMPDIR.
  arbre=/root/campagnes/$nom clone="git clone -q --shared"
  lance="ulimit -n 65536 && export TMPDIR=/tmp/oi-campagne-$nom && $*"
  if [ "$comme" = oi ]; then
    arbre=/home/oi/campagnes/$nom clone="git clone -q --no-hardlinks"
    lance="ulimit -n 65536 && chown -R oi:oi $arbre /tmp/oi-campagne-$nom && setpriv --reuid=oi --regid=oi --init-groups env HOME=/home/oi USER=oi LOGNAME=oi TMPDIR=/tmp/oi-campagne-$nom PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright bash -eo pipefail -c $(printf '%q' "$*")"
  fi
  on_box "set -eo pipefail
    rm -rf $arbre /tmp/oi-campagne-$nom
    mkdir -p ${arbre%/*}
    $clone /root/openinterests $arbre
    find $arbre -name __pycache__ -prune -exec rm -rf {} +
    mkdir -p /tmp/oi-campagne-$nom
    cd $arbre && $lance" || issue=echec
  arreter_battement
  # LES CAUSES S'AJOUTENT, ELLES NE S'ÉCRASENT PAS : un échec de campagne
  # recouvert par une panne d'infrastructure ferait chercher au mauvais
  # endroit. La première cause reste en tête, la levée du verrou comprise —
  # la taire laisserait la machine porter un verrou que personne ne sait
  # périmé (constats du gate). `succes` ne s'ajoute à rien : il s'efface.
  [ ! -s "$STATE/battement" ] || issue="$issue+battement-perdu"
  etiquettes || issue="$issue+verrou-non-leve"
  issue=${issue#succes+}
  LEDGER terminer "$SESSION" issue="$issue" \
    || die "le registre n'a pas clos la campagne $nom (issue $issue)"
  [ "${OI_DEV_NO_REUSE:-}" != 1 ] || close
  [ "$issue" = succes ] \
    || die "campagne $nom: $issue ($(state battement | tail -1))"
  echo "campagne $nom: $issue ($motif)"
}

close() {
  # CE QUE LE REGISTRE NOMME EST SUPPRIMÉ, y compris après une création
  # partielle où `down` n'a pas d'identifiant à supprimer. La lecture est
  # gardée HORS de la substitution : un `die` à l'intérieur ne sort que du
  # sous-shell, et `close` continuait en rendant 0.
  local kind id nettoyage
  nettoyage=$(LEDGER nettoyer "$SESSION") \
    || die "le registre n'a pas dit quoi nettoyer"
  while read -r kind id; do
    [ -n "${id:-}" ] || continue
    case "$kind" in
      serveur) [ "$id" = "$(state id)" ] && continue   # `down` s'en charge
               SCW instance server terminate "$id" zone="$ZONE" \
                 with-ip=true with-block=true >/dev/null 2>&1 || true ;;
      ip) SCW instance ip delete "$id" zone="$ZONE" >/dev/null 2>&1 || true ;;
      volume) SCW block volume delete "$id" zone="$ZONE" >/dev/null 2>&1 || true ;;
    esac
  done <<< "$nettoyage"
  down
  LEDGER fermer "$SESSION" || die "le registre n'a pas clos la session"
}

cost() {
  local created end
  created=$(state created); [ -n "$created" ] || die "no recorded session"
  end=$(state deleted); end=${end:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}
  local server_eur_h
  server_eur_h=$(SCW instance server-type list zone="$ZONE" -o json \
    | jq -r --arg t "$TYPE" '.[] | select(.name == $t) | .hourly_price
                             | if type == "object" then .units + .nanos / 1e9 else . end')
  python3 - "$created" "$end" "$server_eur_h" "$IP_EUR_H" "$SBS_EUR_GB_MONTH" "$DISK_GB" <<'PY'
import sys, math, re, datetime as d
# whole seconds: the API writes 5 fractional digits, which Python 3.9 refuses
parse = lambda s: d.datetime.fromisoformat(re.sub(r"\.\d+", "", s).replace("Z", "+00:00"))
a, b = parse(sys.argv[1]), parse(sys.argv[2])
server, ip, sbs, gb = map(float, sys.argv[3:7])
minutes = (b - a).total_seconds() / 60
billed = max(1, math.ceil(minutes / 60))           # CPU instances: per started hour
ht = billed * (server + ip) + gb * sbs / 730 * minutes / 60
print(f"lifetime {minutes:.0f} min, billed {billed} h, "
      f"cost {ht:.3f} EUR excl. VAT ({ht * 1.2:.3f} incl. VAT)")
PY
}

sweeper_deploy() {
  local project secret id state i verb
  project=$(SCW config get default-project-id)
  secret=$(SCW config get secret-key)
  local spec=(cpu-limit=100 memory-limit=128 local-storage-capacity=1024 job-timeout=300s
    image-uri=docker.io/library/python:3.12-alpine
    startup-command.0=python startup-command.1=-c
    startup-command.2="import base64,os;exec(base64.b64decode(os.environ['SWEEPER']))"
    environment-variables.SCW_PROJECT_ID="$project" environment-variables.ZONES="$ZONE"
    environment-variables.SWEEPER="$(base64 < "$HERE/sweeper.py" | tr -d '\n')"
    environment-variables.SCW_SECRET_KEY="$secret"
    cron-schedule.schedule='*/10 * * * *' cron-schedule.timezone=UTC)
  id=$(sweeper_id)
  if [ -n "$id" ]; then
    # One sweeper only: a fix to sweeper.py reaches the job already running.
    SCW jobs definition update "$id" "${spec[@]}" >/dev/null
    verb=updated
  else
    id=$(SCW jobs definition create name=oi-dev-sweeper project-id="$project" \
          "${spec[@]}" -o json | jq -r .id)
    verb=created
  fi
  # Created is not working: run it once now, and fail unless that run succeeds.
  SCW jobs definition start "$id" >/dev/null
  for i in $(seq "$TRIES"); do
    state=$(last_run "$id"); state=${state%% *}   # ici, l'état suffit
    case "$state" in
      succeeded) echo "sweeper job $id $verb, ran once, scheduled every 10 min"; return 0 ;;
      failed|interrupted) die "the sweeper's first run $state — read its logs in the console" ;;
    esac
    sleep "$POLL"
  done
  die "the sweeper's first run is still '$state' after $((TRIES * POLL)) s"
}

case "${1:-}" in
  up) shift; up "$@" ;;
  provision) shift; provision "$@" ;;
  ssh) shift; on_box "$@" ;;
  fetch) shift; fetch "$@" ;;
  down) down ;;
  campagne) shift; campagne "$@" ;;
  prolonger) shift; prolonger "$@" ;;
  close) close ;;
  inventory) inventory ;;
  cost) cost ;;
  sweeper-deploy) sweeper_deploy ;;
  *) sed -n '2,15p' "$0"; exit 2 ;;
esac
