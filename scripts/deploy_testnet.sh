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
          openinterests-momentum-follow openinterests-strategy-editor)
#: MARKETS AT ITS ADDRESS (2026-11-18): `/markets/` answers 200; the root its permanent redirect there, checked below
PAGES=("markets/" "portfolio/" "portfolio/risk/" "asset/btc/" "api/profile/steps")
#: IN SESSION MODE, NOBODY'S ANSWERS: Markets and an asset's page for anyone; the account's pages and routes, 401
SESSION_PAGES=("markets/:200" "asset/btc/:200" "portfolio/:401" "portfolio/risk/:401" "api/profile/steps:401")
ssh_vps() { ssh -o BatchMode=yes -o ConnectTimeout=15 "$VPS" "$@"; }

cd "$(git rev-parse --show-toplevel)"
git fetch -q origin
FULL=$(git rev-parse --verify "${SHA}^{commit}")
git merge-base --is-ancestor "$FULL" origin/main || { echo "refused: $FULL is not on origin/main"; exit 1; }

SERVED=$(ssh_vps "git -C $REMOTE_DIR rev-parse HEAD")
if [ "$SERVED" = "$FULL" ]; then
  echo "already serving $FULL"
else
  git merge-base --is-ancestor "$SERVED" "$FULL" \
    || { echo "refused: the VPS serves $SERVED, not an ancestor of $FULL (no fast-forward)"; exit 1; }
  BUNDLE=$(mktemp -t oi-deploy-XXXXXX).bundle
  git update-ref refs/deploy/testnet "$FULL"
  trap 'git update-ref -d refs/deploy/testnet 2>/dev/null || true; rm -f "$BUNDLE"' EXIT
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
#: THE ROOT, A BOOKMARK'S AND THE SSH TUNNEL'S HABIT, LEADS TO MARKETS: a 301 to /markets/
root=$(ssh_vps "curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://127.0.0.1:8787/" || echo 000)
echo "/ $root"
[ "$root" = "301 http://127.0.0.1:8787/markets/" ] || { echo "refused: / answers $root, not 301 to /markets/"; exit 1; }
echo "serving $(ssh_vps "git -C $REMOTE_DIR rev-parse --short HEAD")"
