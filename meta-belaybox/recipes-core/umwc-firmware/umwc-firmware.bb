SUMMARY = "Firmware for the uMWCharger MCU (uYeti)"
DESCRIPTION = "Nothing flashes it automatically. Flash manually with \
umwc_fwupdate /dev/ttyAMA0 <file> (package everest-core-umwc-fwupdate)."
LICENSE = "CLOSED"

SRC_URI = "file://uMWC_firmware_v1_1.bin"
PV = "1.1"

S = "${UNPACKDIR}"

inherit allarch

FW_DIR = "${datadir}/everest/modules/MicroMegaWattBSP/firmware"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${FW_DIR}
    install -m 0644 ${UNPACKDIR}/uMWC_firmware_v1_1.bin ${D}${FW_DIR}/
}

FILES:${PN} = "${FW_DIR}"
# STM32 image, not for the target CPU
INSANE_SKIP:${PN} = "arch"
