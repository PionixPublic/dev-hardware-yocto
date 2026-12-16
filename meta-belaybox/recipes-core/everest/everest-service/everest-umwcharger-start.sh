#!/bin/sh
set -eu

# Read the legacy selection via systemd's EnvironmentFile. Never edit it:
# the fallback RAUC slot still uses it.
dir=/etc/everest/custom_configs
seed=${EVEREST_CONFIG:-}
default=$dir/1_CCS_DIN_SPEC_70121-offline.yaml
if [ "$seed" = /etc/everest/everest.yaml ] || [ -z "$seed" ]; then
    seed=$default
elif [ ! -f "$seed" ] || grep -Eq 'module:[[:space:]]+PionixCloud([[:space:]]|$)' "$seed"; then
    old=$seed
    case "$seed" in
        "$dir/1_config-dc-dinspec.yaml") seed=$default ;;
        "$dir/2_config-dc-iso2.yaml") seed=$dir/2_CCS_ISO-15118-2-offline.yaml ;;
        "$dir/20_config-dc-iso20.yaml") seed=$dir/20_CCS_ISO-15118-20-offline.yaml ;;
        *) seed=$default ;;
    esac
    echo "Legacy profile $old unavailable or incompatible. Using $seed as database seed" >&2
fi
exec /etc/everest/selected-everest/bin/manager --config "$seed" \
    --db /var/lib/everest-config/manager.db --configuration-api=rw --lifecycle-api=rw
