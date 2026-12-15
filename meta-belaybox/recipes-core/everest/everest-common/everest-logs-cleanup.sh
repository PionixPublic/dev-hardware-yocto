#!/bin/sh
# Deletes the oldest EVerest log entries (a session folder, a pcap, an OCPP or
# TLS key log) until the log folder is under EVEREST_LOG_CAP_MB.
set -eu

ROOT=${EVEREST_LOG_ROOT:-/var/lib/everest/logs}
CAP_KB=$(( ${EVEREST_LOG_CAP_MB:-2048} * 1024 ))
# entries written to in the last minutes belong to a running session
IDLE_MIN=${EVEREST_LOG_IDLE_MIN:-10}

used_kb() { du -sk "$ROOT" | cut -f1; }

[ -d "$ROOT" ] || exit 0
[ "$(used_kb)" -gt "$CAP_KB" ] || exit 0

find "$ROOT" -mindepth 2 -maxdepth 2 -exec stat -c '%Y %n' {} + | sort -n | cut -d' ' -f2- |
while IFS= read -r entry; do
    [ "$(used_kb)" -gt "$CAP_KB" ] || break
    if [ -n "$(find "$entry" -mmin "-$IDLE_MIN" | head -n 1)" ]; then
        continue
    fi
    rm -rf -- "$entry"
    echo "removed $entry"
done

used=$(used_kb)
if [ "$used" -gt "$CAP_KB" ]; then
    echo "still ${used} KiB > cap ${CAP_KB} KiB: the rest was written to in the last ${IDLE_MIN} min"
fi
