SUMMARY = "evcc smart charging with the EVerest MQTT charger"
HOMEPAGE = "https://evcc.io/"
LICENSE = "MIT & Apache-2.0"
LIC_FILES_CHKSUM = "file://LICENSE.evcc;md5=cea242e0f1f75b3f0d4feba46c1d24c8 \
                    file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

inherit systemd

# The upstream ARMv6 static Go release runs on the 32-bit CM4 image.
COMPATIBLE_HOST = "arm.*-linux"
SRC_URI = "https://github.com/evcc-io/evcc/releases/download/${PV}/evcc_${PV}_linux-armv6.tar.gz;subdir=${BP} \
           file://LICENSE.evcc;subdir=${BP} \
           file://evcc.service \
           file://everest-evcc.service \
           file://0001-everest-evcc.patch \
           "
SRC_URI[sha256sum] = "bf5b1a9bbe8998b93a2f2fd9973526eeaa0d46454583e3174577e8fbad636bff"

SYSTEMD_SERVICE:${PN} = "evcc.service everest-evcc.service"
RDEPENDS:${PN} += "mosquitto python3-paho-mqtt python3-json python3-datetime python3-math python3-logging python3-crypt"
INSANE_SKIP:${PN} += "already-stripped"
CONFFILES:${PN} += "${sysconfdir}/evcc.yaml"

do_install() {
    install -Dm0755 ${S}/evcc ${D}${bindir}/evcc
    install -Dm0644 ${S}/applications/evcc/bridge.py ${D}${libexecdir}/everest-evcc/bridge.py
    install -Dm0644 ${S}/applications/evcc/settle.py ${D}${libexecdir}/everest-evcc/settle.py
    install -Dm0644 ${S}/applications/evcc/evcc.yaml ${D}${sysconfdir}/evcc.yaml
    for unit in evcc everest-evcc; do
        install -Dm0644 ${UNPACKDIR}/$unit.service ${D}${systemd_system_unitdir}/$unit.service
    done
    sed -i 's|/usr/libexec/|${libexecdir}/|g' ${D}${systemd_system_unitdir}/everest-evcc.service
    sed -i 's|/usr/libexec/|${libexecdir}/|g; s|/usr/bin/python3|${bindir}/python3|g' ${D}${sysconfdir}/evcc.yaml
}
