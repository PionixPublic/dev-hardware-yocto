LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"
INSANE_SKIP:${PN} = "already-stripped useless-rpaths arch file-rdeps"

SRC_URI = "file://get_remote_modem_info.sh \
           file://everest-logs.conf \
           file://everest-logs-cleanup.sh \
           file://everest-logs-cleanup.service \
           file://everest-logs-cleanup.timer \
          "
PV = "0.1"

inherit systemd

SYSTEMD_SERVICE:${PN} = "everest-logs-cleanup.timer"

do_install() {
    install -d ${D}${bindir}
    install -m 0700 ${UNPACKDIR}/get_remote_modem_info.sh ${D}${bindir}/get_remote_modem_info.sh
    install -m 0755 ${UNPACKDIR}/everest-logs-cleanup.sh ${D}${bindir}/everest-logs-cleanup.sh

    # /var/log/everest -> /var/lib/everest/logs, see everest-logs.conf
    install -D -m 0644 ${UNPACKDIR}/everest-logs.conf ${D}${nonarch_libdir}/tmpfiles.d/everest-logs.conf

    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${UNPACKDIR}/everest-logs-cleanup.service ${D}${systemd_system_unitdir}/
    install -m 0644 ${UNPACKDIR}/everest-logs-cleanup.timer ${D}${systemd_system_unitdir}/
}

FILES:${PN} += "${bindir}/get_remote_modem_info.sh \
                ${bindir}/everest-logs-cleanup.sh \
                ${nonarch_libdir}/tmpfiles.d/everest-logs.conf \
                ${systemd_system_unitdir}/everest-logs-cleanup.service \
                ${systemd_system_unitdir}/everest-logs-cleanup.timer \
                "
# Define the package
PACKAGES = "${PN}"
