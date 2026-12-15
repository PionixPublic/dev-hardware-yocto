require image_common.inc

SUMMARY = "EVerest image for PIONIX Micro Megawat Charger"

CORE_IMAGE_EXTRA_INSTALL += "\
        ${DISPLAY_PACKAGES} \
        python3-jinja2 \
        python3-pyyaml \
        python3-requests \
        python3-paho-mqtt \
        python3-dbus \
        python3-python-dotenv \
        pionix-control \
        everest-core-umwc-fwupdate \
        umwc-firmware \
        motd-umwcharger \
        radvd \
"

IMAGE_HOSTNAME = "umwcharger"

CC_DEVICE_MODEL ?= "uMWCharger"
# pionix-control's configs (N_*.yaml), not config-*.yaml in /etc/everest
CC_EVEREST_CONFIG_DIR ?= "${sysconfdir}/everest/custom_configs"
RAUC_COMPATIBLE ?= "${UMWCHARGER_RAUC_COMPATIBLE}"
