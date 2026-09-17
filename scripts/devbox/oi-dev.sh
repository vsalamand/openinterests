#!/usr/bin/env bash
# oi-dev — the ephemeral Scaleway dev machine of OpenInterests, from the Mac.
#
#   oi-dev.sh up [minutes]    create the machine (lease: 120 min, max 240) and arm the local guard
#   oi-dev.sh provision [br]  put GitHub's <br> (default main) on it, verified by SHA, and install
#   oi-dev.sh ssh [cmd…]      open a shell, or run one command
#   oi-dev.sh fetch <branch>  bring a branch committed on the machine back to the Mac, to push it
#   oi-dev.sh down            delete server, IP and volumes, then prove the project is empty
#   oi-dev.sh inventory       list every billable object of the project (exit 1 if any)
#   oi-dev.sh cost            the session's billed hours and cost, from the recorded lifetime
#   oi-dev.sh sweeper-deploy  install the independent sweeper (Serverless Job, every 10 min)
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
SCW() { scw -p oi-dev "$@"; }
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

inventory() {
  local found=0 kind out
  for kind in "instance server" "instance ip" "block volume" "block snapshot" "instance snapshot"; do
    # shellcheck disable=SC2086
    out=$(SCW $kind list zone="$ZONE" -o json | jq -r '.[] | .name // .address // .id')
    echo "$kind: ${out:-(none)}"
    [ -z "$out" ] || found=1
  done
  return $found
}

up() {
  local minutes=${1:-120}
  [ "$minutes" -le 240 ] || die "a lease above 240 min is refused"
  inventory >/dev/null || die "the project is not empty — run 'down' or 'inventory' first"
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
    | jq -r '.public_ip.address // .public_ips[0].address' > "$STATE/ip"
  ssh_config
  # The local guard: deletes at the lease even if this terminal is closed.
  nohup caffeinate -i sh -c "sleep $(( minutes * 60 )); exec '$HERE/oi-dev.sh' down" \
    > "$STATE/guard.log" 2>&1 &
  echo $! > "$STATE/guard"
  echo "machine $(state id) at $(state ip), deleted at $(date -r "$expires" +%H:%M) at the latest"
}

provision() {
  local ref=${1:-main} sha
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

down() {
  local id; id=$(state id)
  if [ -n "$id" ]; then
    SCW instance server terminate "$id" zone="$ZONE" with-ip=true with-block=true \
      || SCW instance server delete "$id" zone="$ZONE" with-ip=true with-volumes=all
    while SCW instance server get "$id" zone="$ZONE" >/dev/null 2>&1; do sleep 5; done
    [ -s "$STATE/deleted" ] || date -u +%Y-%m-%dT%H:%M:%SZ > "$STATE/deleted"
  fi
  local guard; guard=$(state guard)
  [ -z "$guard" ] || [ "$guard" = "$PPID" ] || kill "$guard" 2>/dev/null || true
  sleep 10   # the volume detaches after the server is gone
  inventory && echo "project empty: nothing is billed any more"
}

cost() {
  local created end
  created=$(state created); [ -n "$created" ] || die "no recorded session"
  end=$(state deleted); end=${end:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}
  local server_eur_h
  server_eur_h=$(SCW instance server-type list zone="$ZONE" -o json \
    | jq -r --arg t "$TYPE" '.[] | select(.name == $t) | .hourly_price')
  python3 - "$created" "$end" "$server_eur_h" "$IP_EUR_H" "$SBS_EUR_GB_MONTH" "$DISK_GB" <<'PY'
import sys, math, datetime as d
parse = lambda s: d.datetime.fromisoformat(s.replace("Z", "+00:00"))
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
  local project secret
  project=$(scw -p oi-dev config get default-project-id)
  secret=$(scw -p oi-dev config get secret-key)
  SCW jobs definition create name=oi-dev-sweeper project-id="$project" \
    cpu-limit=100 memory-limit=128 local-storage-capacity=1024 job-timeout=300s \
    image-uri=docker.io/library/python:3.12-alpine \
    startup-command.0=python startup-command.1=-c \
    startup-command.2="import base64,os;exec(base64.b64decode(os.environ['SWEEPER']))" \
    environment-variables.SCW_PROJECT_ID="$project" environment-variables.ZONES="$ZONE" \
    environment-variables.SWEEPER="$(base64 < "$HERE/sweeper.py" | tr -d '\n')" \
    environment-variables.SCW_SECRET_KEY="$secret" \
    cron-schedule.schedule='*/10 * * * *' cron-schedule.timezone=UTC -o json \
    | jq -r '"sweeper job \(.id) scheduled every 10 min"'
}

case "${1:-}" in
  up) shift; up "$@" ;;
  provision) shift; provision "$@" ;;
  ssh) shift; on_box "$@" ;;
  fetch) shift; fetch "$@" ;;
  down) down ;;
  inventory) inventory ;;
  cost) cost ;;
  sweeper-deploy) sweeper_deploy ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac
