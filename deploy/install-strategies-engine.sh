#!/usr/bin/env bash
# THE ACTIVE STRATEGIES' ENGINE (activation mandate, ratified 2026-10-09; this script is a
# deploy/ change ratified by Vincent before merge). Installs the engine's unit and timer and
# the cards' unit, enables the timer only — no other service is touched; nothing is activated:
# activation is Vincent's act in the Builder.
#
#     sudo bash deploy/install-strategies-engine.sh
#
# MOMENTUM'S OWN UNITS RETIRED (timeframe mandate §5, lot 6): its detection, its notifier and the three opening
# scans are stopped, disabled and removed FIRST — their files gone, never run again —, then the recommendations'
# notifier takes the minute: one notifier, never two writing the intentions registry at once.
set -euo pipefail
OI_HOME=/root/openinterests
RETIRED_TIMERS="openinterests-momentum-detect.timer openinterests-momentum-notify.timer \
  openinterests-momentum-scan-asia.timer openinterests-momentum-scan-london.timer openinterests-momentum-scan-us.timer"
RETIRED_UNITS="$RETIRED_TIMERS openinterests-momentum-detect.service openinterests-momentum-notify.service \
  openinterests-momentum-scan@.service"
for u in $RETIRED_TIMERS; do
  systemctl disable --now "$u" 2>/dev/null || true
done
for u in $RETIRED_UNITS; do
  #: A RUN STILL GOING of a retired service is stopped too (a template's instances: « x@*.service »), its failed
  #: state cleared, before its file goes
  case "$u" in *.service) systemctl stop "${u/@./@*.}" 2>/dev/null || true
                          systemctl reset-failed "${u/@./@*.}" 2>/dev/null || true ;; esac
  rm -f "/etc/systemd/system/$u"
done
for u in openinterests-strategies-engine.service openinterests-strategies-engine.timer \
         openinterests-recommendations-notify.service openinterests-recommendations-notify.timer \
         openinterests-momentum-charts.service openinterests-strategies-scan.service openinterests-strategies-scan.path \
         openinterests-rdt-swing.service openinterests-rdt-swing.timer; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-strategies-engine.timer
systemctl enable --now openinterests-strategies-scan.path
systemctl enable --now openinterests-recommendations-notify.timer
#: RDT SWING AT EACH 4H CLOSE (lot C5): its timer only; a run on a close already written writes nothing
systemctl enable --now openinterests-rdt-swing.timer
systemctl --no-pager list-timers 'openinterests-strategies-*' 'openinterests-rdt-swing.*' 'openinterests-recommendations-*' 'openinterests-momentum-*' || true
