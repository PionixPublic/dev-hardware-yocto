LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"
INSANE_SKIP:${PN} = "already-stripped useless-rpaths arch file-rdeps"

SRC_URI = "file://config-belaybox-rpi-pwm.yaml \
           file://config-belaybox-rpi-iso.yaml \
           file://config-belaybox-pwm.yaml \
           file://config-belaybox-iso.yaml \
           file://config-belaybox-pnc.yaml \
           file://ocpp16-pnc-config.json \
           file://everest-rpi.service \
           file://settings.yaml \
           "
PV = "0.1"

do_install() {
    # Make the session directory available before the first session and keep
    # the shared tmp directory from being claimed by another user at boot.
    install -d ${D}${nonarch_libdir}/tmpfiles.d
    echo 'd /tmp/logs 0755 root root -' > ${D}${nonarch_libdir}/tmpfiles.d/everest-belaybox.conf
    install -d ${D}${systemd_system_unitdir}
    install -d ${D}${sysconfdir}/everest
    install -m 0644 ${WORKDIR}/everest-rpi.service ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/config-belaybox-pwm.yaml ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/config-belaybox-iso.yaml ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/config-belaybox-rpi-pwm.yaml ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/config-belaybox-rpi-iso.yaml ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/config-belaybox-pnc.yaml ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/ocpp16-pnc-config.json ${D}${sysconfdir}/everest/
    install -m 0644 ${WORKDIR}/settings.yaml ${D}${sysconfdir}/everest/
    ln -s ${sysconfdir}/everest/config-belaybox-pwm.yaml ${D}${sysconfdir}/everest/everest.yaml
    ln -s ${sysconfdir}/everest/config-belaybox-rpi-pwm.yaml ${D}${sysconfdir}/everest/everest-rpi.yaml
}

FILES:${PN} += "${nonarch_libdir}/tmpfiles.d/everest-belaybox.conf ${datadir}/everest/* \
                ${sysconfdir}/everest/* \
                ${systemd_system_unitdir}/everest-rpi.service \
                "
# Define the package
PACKAGES = "${PN}"

# everest.service is the common unit from everest-service, this pulls in its
# CM4 drop-in. Plain Raspberry Pi boards run everest-rpi.service from here.
RDEPENDS:${PN} += "everest-service-belaybox"

inherit systemd
SYSTEMD_AUTO_ENABLE:${PN} = "enable"
SYSTEMD_PACKAGES = "${PN}"
SYSTEMD_SERVICE:${PN} += "everest-rpi.service"
