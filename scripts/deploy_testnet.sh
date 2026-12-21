#!/usr/bin/env bash
# DEPLOY AN EXACT COMMIT OF main TO THE TESTNET VPS, within Vincent's standing authorization of 2026-11-09 (deploy,
# restarts, checks, roll back; never an account, Mainnet, capital or secret). The VPS cannot fetch from GitHub (its
# token is refused), so the commits travel as a git bundle; the VPS only fast-forwards to the exact SHA asked.
#
#   OI_VPS=user@host scripts/deploy_testnet.sh <sha-on-main>
#
# Steps, each stopping the deploy when it fails:
#   1. the SHA is on origin/main, and the commit the VPS serves is its ancestor (fast-forward only);
#   2. a bundle of the commits between them, copied, verified, fetched; the fetched commit must be the SHA;
#   3. fast-forward, then a restart of the long services (the every-minute ones load the new code by themselves);
#   4. checks: the services active, the incident register (`incidents.py check`), the pages served answer 200.
# TESTNET'S PRODUCT STOPPED (deploy/testnet-stop.sh): step 2, then the outside watch run once on the new code
# (`--dry-run`), rolled back to the served commit if it fails (exit 1); nothing started (exit 0). Its state unread: refused.
# The trader's last journal line is printed before its restart: a trade in flight resumes from its registry.
#
# AFTER THE TESTNET SWITCH (deploy/switch-to-session.sh; its mark, /etc/openinterests/session.env, read on the VPS): no
# trader to restart — its unit would not start anyway (oi-no-trader.conf) —, the signer's page restarted with the others,
# and the account's pages checked refused to a visitor without a session (401, the Connect window), Markets and an
# asset's page served to anyone.
set -euo pipefail

SHA="${1:?usage: OI_VPS=user@host scripts/deploy_testnet.sh <sha-on-main>}"
VPS="${OI_VPS:?set OI_VPS=user@host (kept in .claude/settings.local.json env, never committed)}"
REMOTE_DIR="${OI_VPS_REPO:-/root/openinterests}"
SERVICES=(openinterests-momentum-trader openinterests-approval openinterests-admin openinterests-dashboard
          openinterests-momentum-follow openinterests-strategy-editor openinterests-markets-ws)
#: THE LONG SERVICES WHOSE UNIT A DEPLOY INSTALLS when the served one differs (Vincent 2026-11-24 for the candle
#: collector, shadow only: « J'autorise le démarrage du collecteur de bougies en mode ombre »); the others are installed
#: by their own deploy/install-*.sh. Hyperliquid's own flow collector (epic-pre-order-review, design 2.8.0, AD-117) is
#: installed when its unit differs and started when it is not running, never restarted by a deploy: it ends itself each
#: day at 00:00 UTC and starts again on the code installed (a restart would cut an hour of its flow); a start refused
#: is said, the deploy going on
INSTALLED=(openinterests-markets-ws openinterests-hl-flow)
#: THE HOME AND MARKETS AT THEIR ADDRESSES (2026-11-18, lot H1): each answers 200; the root its permanent redirect to the Home
PAGES=("home/" "markets/" "portfolio/" "portfolio/risk/" "asset/btc/" "api/profile/steps")
#: IN SESSION MODE, NOBODY'S ANSWERS: Markets and an asset's page for anyone; the account's pages and routes, 401
SESSION_PAGES=("home/:200" "markets/:200" "asset/btc/:200" "portfolio/:401" "portfolio/risk/:401" "api/profile/steps:401")
#: THE STATE `deploy/testnet-stop.sh stop` WRITES ON THE VPS (its OI_TESTNET_STOP_STATE default)
TESTNET_STOPPED=/var/lib/openinterests-testnet-stop/before
ssh_vps() { ssh -o BatchMode=yes -o ConnectTimeout=15 "$VPS" "$@"; }
CLEAN_BUNDLE=0 TUNNEL=""
cleanup() {
  if [ "$CLEAN_BUNDLE" = 1 ]; then git update-ref -d refs/deploy/testnet 2>/dev/null || true; rm -f "${BUNDLE:-}"; fi
  if [ -n "$TUNNEL" ]; then kill "$TUNNEL" 2>/dev/null || true; fi
}
trap cleanup EXIT

cd "$(git rev-parse --show-toplevel)"
git fetch -q origin
FULL=$(git rev-parse --verify "${SHA}^{commit}")
git merge-base --is-ancestor "$FULL" origin/main || { echo "refused: $FULL is not on origin/main"; exit 1; }

SERVED=$(ssh_vps "git -C $REMOTE_DIR rev-parse HEAD")
#: TESTNET'S PRODUCT STOPPED OR NOT, READ BEFORE ANYTHING CHANGES: present, absent, or unread — an unread state (ssh
#: failing, any other answer) refuses the deploy, never taken for « running » (adversarial review of 7155fc70)
STOP_STATE=$(ssh_vps "if [ -e $TESTNET_STOPPED ]; then echo stopped; else echo running; fi" 2>/dev/null || true)
case "$STOP_STATE" in
  stopped|running) ;;
  *) echo "refused: Testnet's stop state ($TESTNET_STOPPED) could not be read — nothing changed"; exit 1 ;;
esac
if [ "$SERVED" = "$FULL" ]; then
  echo "already serving $FULL"
else
  git merge-base --is-ancestor "$SERVED" "$FULL" \
    || { echo "refused: the VPS serves $SERVED, not an ancestor of $FULL (no fast-forward)"; exit 1; }
  BUNDLE=$(mktemp -t oi-deploy-XXXXXX).bundle
  git update-ref refs/deploy/testnet "$FULL"
  #: ONE EXIT HANDLER FOR EVERY CLEANUP (Codex review of b52f90f8: a second trap replaced this one): the bundle, then the
  #: walk's tunnel below
  CLEAN_BUNDLE=1
  git bundle create -q "$BUNDLE" refs/deploy/testnet "^$SERVED"
  scp -q -o BatchMode=yes "$BUNDLE" "$VPS:/tmp/oi-deploy.bundle"
  ssh_vps "set -e; cd $REMOTE_DIR
    git bundle verify -q /tmp/oi-deploy.bundle >/dev/null
    git fetch -q /tmp/oi-deploy.bundle refs/deploy/testnet:refs/remotes/bundle/deploy
    test \"\$(git rev-parse refs/remotes/bundle/deploy)\" = $FULL
    git merge --ff-only -q $FULL
    rm -f /tmp/oi-deploy.bundle"
  echo "fast-forwarded $SERVED -> $FULL"
fi

#: TESTNET'S PRODUCT STOPPED (deploy/testnet-stop.sh, its state on the VPS): the code is fast-forwarded and the watch of
#: Mainnet from outside, which runs from it, is run once on it (`--dry-run`: it sends and records nothing); failing, the
#: checkout goes back to the commit it served (`reset --keep`: never over a local change) and the deploy fails. Nothing
#: else: no unit installed, started or restarted (a start would undo the stop in silence), no page checked or walked.
#: `testnet-stop.sh restore` first, to serve it.
if [ "$STOP_STATE" = stopped ]; then
  echo "Testnet's product is stopped ($TESTNET_STOPPED): code fast-forwarded only, no unit started or restarted," \
       "no page checked — run deploy/testnet-stop.sh restore on the VPS first to serve it"
  if ssh_vps "cd $REMOTE_DIR && OI_ALERT_STATE=/var/lib/openinterests/alerts nice -n 10 .venv/bin/python scripts/machine/outside_watch.py --dry-run"; then
    echo "the outside watch ran on $FULL (dry run)"
    exit 0
  fi
  if [ "$SERVED" != "$FULL" ]; then
    if ssh_vps "git -C $REMOTE_DIR reset -q --keep $SERVED"; then echo "rolled back to $SERVED"
    else echo "ROLLBACK FAILED: the VPS may serve $FULL — read git -C $REMOTE_DIR status"; fi
  fi
  echo "refused: the outside watch fails on $FULL"
  exit 1
fi

if ssh_vps "test -f /etc/openinterests/session.env"; then
  echo "switched to session mode: no trader to restart, the signer's page restarted"
  KEPT=()
  for s in "${SERVICES[@]}"; do [ "$s" = openinterests-momentum-trader ] || KEPT+=("$s"); done
  SERVICES=("${KEPT[@]}" openinterests-signer)
  EXPECT=("${SESSION_PAGES[@]}")
else
  echo "trader's last journal line:"
  ssh_vps "tail -n 1 /var/lib/openinterests/momentum-breakout/testnet/trades.jsonl 2>/dev/null | cut -c1-200" || true
  EXPECT=()
  for p in "${PAGES[@]}"; do EXPECT+=("$p:200"); done
fi
ssh_vps "set -e; for s in ${INSTALLED[*]}; do
    if ! cmp -s $REMOTE_DIR/deploy/\$s.service /etc/systemd/system/\$s.service; then
      install -m 644 $REMOTE_DIR/deploy/\$s.service /etc/systemd/system/\$s.service
      systemctl daemon-reload; systemctl enable --quiet \$s.service; echo \"installed \$s.service\"
    fi
  done
  systemctl is-active --quiet openinterests-hl-flow.service || systemctl start openinterests-hl-flow.service \
    || echo 'openinterests-hl-flow did not start'"
ssh_vps "for s in ${SERVICES[*]}; do systemctl restart \$s.service; done"
sleep 20
ssh_vps "bad=0; for s in ${SERVICES[*]}; do st=\$(systemctl is-active \$s.service); echo \"\$s \$st\"; [ \"\$st\" = active ] || bad=1; done; exit \$bad"
#: exit 1 when an incident has stayed open a day without analysis: the deploy is then reported failed (pipefail keeps
#: that status through the tail that shortens the output)
ssh_vps "set -o pipefail; cd $REMOTE_DIR && OI_ALERT_STATE=/var/lib/openinterests/alerts .venv/bin/python scripts/machine/incidents.py check | tail -3"

for e in "${EXPECT[@]}"; do
  p="${e%:*}" want="${e##*:}" code=000
  #: up to two minutes: a page the dashboard renders each minute (Markets' first render at its address) has its time
  for _ in $(seq 24); do
    code=$(ssh_vps "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/$p" || echo 000)
    [ "$code" = "$want" ] && break
    sleep 5
  done
  echo "/$p $code"
  [ "$code" = "$want" ] || { echo "refused: /$p answers $code, not $want"; exit 1; }
done
#: THE ROOT, A BOOKMARK'S AND THE SSH TUNNEL'S HABIT, LEADS TO THE HOME (lot H1): a 301 to /home/
root=$(ssh_vps "curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1:8787/" || echo 000)
echo "/ $root"
[ "$root" = "301 http://127.0.0.1:8787/home/" ] || { echo "refused: / answers $root, not 301 to /home/"; exit 1; }
echo "serving $(ssh_vps "git -C $REMOTE_DIR rev-parse --short HEAD")"

#: THE SERVED PRODUCT WALKED BY A BROWSER, EVERY DEPLOYMENT (Vincent, 2026-11-21: « fais ce qu'il faut pour déclencher les
#: règles automatiquement à travers les sessions et les chantiers »; skill `qualite`, §5, « Les contrôles de parcours,
#: systématiques », « Après un déploiement »): every page a visitor reaches, at 400 and 1280 px, read only
#: (`scripts/journey_check.py`), compared with the last deployment's walk. Its own tunnel, on its own port; the walk kept
#: under ~/.cache/openinterests/journeys/<sha>, `last` the previous one. Never skipped in silence: not walked, or anything
#: new, the deploy says so and ends 3 — the service stays as deployed; the report decides a rollback.
WALKS="${OI_JOURNEYS_DIR:-$HOME/.cache/openinterests/journeys}"
PY="${OI_RENDER_PY:-$HOME/.cache/openinterests/venv312/bin/python}"
SERVED_NOW=$(ssh_vps "git -C $REMOTE_DIR rev-parse --short HEAD")
mkdir -p "$WALKS"
ssh -o BatchMode=yes -o ExitOnForwardFailure=yes -fN -L 18787:127.0.0.1:8787 "$VPS" \
  || { echo "journeys: not walked — the tunnel did not open"; exit 3; }
TUNNEL=$(pgrep -f "18787:127.0.0.1:8787" | head -1 || true)
#: EACH WALK ITS OWN FOLDER (Codex review of b52f90f8: the same commit deployed again erased the walk it is compared with)
RUN="$WALKS/$SERVED_NOW-$(date -u +%Y%m%dT%H%M%SZ)"
#: ITS OWN FINDINGS LISTED (`with findings:`); THE DEPLOY JUDGED ON WHAT IS NEW against the last walk — what the last one
#: already had is the review's list, never a reason to refuse every later deploy
walked=0
"$PY" "$(dirname "$0")/journey_check.py" run "$RUN" --base http://127.0.0.1:18787/ --idle 30 | tail -2 || walked=$?
[ -f "$RUN/journeys.json" ] || { echo "journeys: not walked"; exit 3; }
new=0
if [ -L "$WALKS/last" ] && [ -f "$WALKS/last/journeys.json" ]; then
  echo "journeys: what is new against $(basename "$(readlink "$WALKS/last")")"
  "$PY" "$(dirname "$0")/journey_check.py" compare "$WALKS/last" "$RUN" || new=1
else
  #: A FIRST WALK IS NO REFERENCE BY ITSELF (Codex review of b52f90f8): its own findings are said and end the deploy 3
  echo "journeys: first walk, nothing to compare with — its own findings judged"
  new=$walked
fi
ln -sfn "$RUN" "$WALKS/last"
if [ "$new" != 0 ]; then
  echo "journeys: findings on $SERVED_NOW — read $RUN/journeys.json before saying the deploy is done"
  exit 3
fi
echo "journeys: walked, nothing new"
