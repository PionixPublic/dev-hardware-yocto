LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

FILESEXTRAPATHS:prepend := "${EVEREST_CORE_PATH}/applications/utils/everest-management-api-cli/src/everest_management_api_cli:${THISDIR}/${PN}:"

SRC_URI = "git://git@github.com/PionixPublic/pionix-control.git;branch=main;protocol=https \
           file://0002-use-management-slots.patch \
           file://slots.py \
           file://session.py \
           file://mqtt_rpc.py \
           file://configuration_api.py \
           file://lifecycle_api.py \
           file://charger_info.yaml \
           file://everest_configs.yaml \
           file://custom_configs \
           file://setup.yaml \
           file://setup-settings.yaml \
           file://everest-setup.service \
           "

S = "${WORKDIR}/git"

# file:// directories are copied over the previous unpack without removing
# files that were deleted from the layer, so start from an empty directory
do_unpack[cleandirs] += "${WORKDIR}/custom_configs"

SRCREV = "a8a79b205b54f5a307a044bb34ac06244970ef4c"
PR = "r1"

DEPENDS += " \
    python3-jinja2 \
    python3-pyyaml \
    python3-requests \
    python3-paho-mqtt \
    python3-dbus \
    python3-python-dotenv \
    python3-pyyaml \
"

RDEPENDS:${PN} = " \
    python3-jinja2 \
    python3-pyyaml \
    python3-requests \
    python3-paho-mqtt \
    python3-dbus \
    python3-python-dotenv \
"

INSANE_SKIP:${PN} = "already-stripped useless-rpaths arch file-rdeps"

# EVerest itself runs as the common everest.service (everest-service recipe);
# upstream's everest-control.service is not installed. everest-service-umwcharger
# takes over its settings and provides everest-control.service as an alias,
# which pionix-control restarts over D-Bus. It also ships selected-everest.
RDEPENDS:${PN} += "everest-service-umwcharger"

inherit setuptools3
inherit systemd

SYSTEMD_AUTO_ENABLE:${PN} = "enable"
SYSTEMD_PACKAGES = "${PN}"

SYSTEMD_SERVICE:${PN} += "pionix-control.service"
SYSTEMD_SERVICE:${PN} += "everest-setup.service"

# Use the client from exactly the same EVerest checkout as the manager.
do_configure:prepend() {
    for module in slots session mqtt_rpc configuration_api lifecycle_api; do
        install -m 0644 ${WORKDIR}/$module.py ${S}/src/pionix_control/
    done
}

do_install:append() {
    install -d ${D}${systemd_system_unitdir}
    install -d ${D}${sysconfdir}
    install -d ${D}${sysconfdir}/everest
    install -d ${D}${sysconfdir}/everest/custom_configs
    install -m 0644 ${S}/pionix-control.service ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/everest-setup.service ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/charger_info.yaml ${D}${sysconfdir}/everest
    install -m 0644 ${WORKDIR}/everest_configs.yaml ${D}${sysconfdir}/everest
    install -d ${D}${datadir}/pionix-control/profiles
    install -m 0644 ${WORKDIR}/custom_configs/*.yaml ${D}${datadir}/pionix-control/profiles/
    install -m 0644 ${WORKDIR}/setup.yaml ${D}${sysconfdir}/everest
    install -m 0644 ${WORKDIR}/setup-settings.yaml ${D}${sysconfdir}/everest
}

FILES:${PN} += "${datadir}/pionix-control/profiles \
                ${systemd_system_unitdir}/pionix-control.service \
                ${systemd_system_unitdir}/everest-setup.service \
                ${sysconfdir}/everest/* \
               "
