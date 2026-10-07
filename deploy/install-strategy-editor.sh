#!/usr/bin/env bash
# THE STRATEGY EDITOR'S INSTALLATION (mandate §10: Vincent's decision, never run by
# the builder). Installs the editor's unit and the dashboard's forwarding flag,
# starts the editor and restarts the dashboard only — no other service is touched
# (the approval service and the trader keep running).
#
#     sudo bash deploy/install-strategy-editor.sh
set -euo pipefail
OI_HOME=/root/openinterests
install -m 644 "$OI_HOME/deploy/openinterests-strategy-editor.service" /etc/systemd/system/openinterests-strategy-editor.service
install -m 644 "$OI_HOME/deploy/openinterests-dashboard.service" /etc/systemd/system/openinterests-dashboard.service
systemctl daemon-reload
systemctl enable --now openinterests-strategy-editor.service
systemctl restart openinterests-dashboard.service
systemctl --no-pager --lines=3 status openinterests-strategy-editor.service openinterests-dashboard.service || true
