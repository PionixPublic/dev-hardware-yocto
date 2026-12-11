LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI = "git://git@github.com/PionixPublic/pionix-control.git;branch=main;protocol=https \
           file://charger_info.yaml \
           file://everest_configs.yaml \
           file://custom_configs \
           file://setup.yaml \
           file://setup-settings.yaml \
           file://everest-setup.service \
           "

# file:// directories are copied over the previous unpack without removing
# files that were deleted from the layer, so start from an empty directory
do_unpack[cleandirs] += "${UNPACKDIR}/custom_configs"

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

do_install:append() {
    install -d ${D}${systemd_system_unitdir}
    install -d ${D}${sysconfdir}
    install -d ${D}${sysconfdir}/everest
    install -d ${D}${sysconfdir}/everest/custom_configs
    install -m 0644 ${S}/pionix-control.service ${D}${systemd_system_unitdir}
    install -m 0644 ${UNPACKDIR}/everest-setup.service ${D}${systemd_system_unitdir}
    install -m 0644 ${UNPACKDIR}/charger_info.yaml ${D}${sysconfdir}/everest
    install -m 0644 ${UNPACKDIR}/everest_configs.yaml ${D}${sysconfdir}/everest
    install -m 0644 ${UNPACKDIR}/custom_configs/* ${D}${sysconfdir}/everest/custom_configs/
    install -m 0644 ${UNPACKDIR}/setup.yaml ${D}${sysconfdir}/everest
    install -m 0644 ${UNPACKDIR}/setup-settings.yaml ${D}${sysconfdir}/everest

    # the cloud-connector EVerest plugin edits configs here (CC_EVEREST_CONFIG_DIR
    # of umwcharger-image) and only offers editing if it can write the directory
    install -d ${D}${nonarch_libdir}/tmpfiles.d
    echo "z ${sysconfdir}/everest/custom_configs 0775 root cloud-connector -" \
        > ${D}${nonarch_libdir}/tmpfiles.d/pionix-control-cloud-connector.conf
}

FILES:${PN} += "${systemd_system_unitdir}/pionix-control.service \
                ${systemd_system_unitdir}/everest-setup.service \
                ${sysconfdir}/everest/* \
                ${nonarch_libdir}/tmpfiles.d/pionix-control-cloud-connector.conf \
               "
