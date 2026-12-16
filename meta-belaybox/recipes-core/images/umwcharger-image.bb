require image_common.inc

SUMMARY = "EVerest image for PIONIX Micro Megawat Charger"

CORE_IMAGE_EXTRA_INSTALL += "\
        ${DISPLAY_PACKAGES} \
        chargebridge \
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
RAUC_COMPATIBLE ?= "${UMWCHARGER_RAUC_COMPATIBLE}"

# A factory WIC has no RAUC installation record yet.
FIRMWARE_VERSION ?= "2.1.3"
write_station_firmware_version() {
    install -d ${IMAGE_ROOTFS}${datadir}/umwcharger
    echo "${FIRMWARE_VERSION}" > ${IMAGE_ROOTFS}${datadir}/umwcharger/firmware-version
}
ROOTFS_POSTPROCESS_COMMAND += "write_station_firmware_version; "
