SUMMARY = "On-device evcc optimizer with CBC and the loopback scheduling API"
HOMEPAGE = "https://github.com/evcc-io/optimizer"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=f74e8e73dff9517e3b1c14b194e2f6c7 \
                    file://${UNPACKDIR}/pulp-4.4.0.dist-info/licenses/LICENSE;md5=8055149e8444c35e8a1f8e63e8b16a47 \
                    file://${UNPACKDIR}/orloge-1.1.3.dist-info/licenses/LICENSE.txt;md5=4e8c02b821322c9ed7d59bedbc3f96a6"

inherit systemd python3-dir
# The PuLP wheel contains a CPython 3.14 ARMv7 hard-float extension.
COMPATIBLE_HOST = "arm.*-linux-gnueabi"
COMPATIBLE_MACHINE = "raspberrypi4$"
SRC_URI = "git://github.com/evcc-io/optimizer.git;protocol=https;branch=main \
           https://files.pythonhosted.org/packages/1d/9a/7f9ebe64b6a58776e992196ecfcbf4e052174df20cf6d63db41b36c45782/pulp-4.4.0-cp314-cp314-manylinux2014_armv7l.manylinux_2_17_armv7l.whl;name=pulp;downloadfilename=pulp-4.4.0-cp314-armv7l.zip \
           https://files.pythonhosted.org/packages/0f/d3/48ed2654d5c7cc9ca67b4f54c6a34c25dced5f90251ddb53c315e8998f97/orloge-1.1.3-py3-none-any.whl;name=orloge;downloadfilename=orloge-1.1.3.zip \
           file://server.py file://settings.py file://evcc-optimizer.service"
SRCREV = "dcfbcc95b5e9c90a0839ef20f47cdfbb159a38b5"
SRC_URI[pulp.sha256sum] = "f3eac0fb2ccc1cf12f5dc1ac48933a4e316cc80ff6c1560a00e3cf2fc883e3b5"
SRC_URI[orloge.sha256sum] = "e32c017dd1693be73fbaf69d4dc750b182ac3c6105b866a798c45849bbfa9265"

SYSTEMD_SERVICE:${PN} = "evcc-optimizer.service"
RDEPENDS:${PN} += "coinor-cbc python3-numpy python3-modules"
INSANE_SKIP:${PN} += "already-stripped"

do_compile[noexec] = "1"

do_install() {
    test "${PYTHON_BASEVERSION}" = "3.14"
    dest=${D}${libexecdir}/evcc-optimizer
    install -d "$dest/optimizer"
    install -m0644 ${S}/src/optimizer/__init__.py ${S}/src/optimizer/optimizer.py \
        ${UNPACKDIR}/settings.py "$dest/optimizer/"
    install -m0644 ${UNPACKDIR}/server.py "$dest/"
    cp -R --no-preserve=ownership ${UNPACKDIR}/pulp ${UNPACKDIR}/pulp-*.dist-info \
        ${UNPACKDIR}/orloge ${UNPACKDIR}/orloge-*.dist-info "$dest/"
    # CBC only. Avoid loading the optional HiGHS and CP-SAT stacks.
    sed -i '/^import highspy$/d' "$dest/optimizer/optimizer.py"
    sed -i '/^from .cpsat import CPSAT$/d; /"CPSAT": CPSAT,/d; s/"CPSAT", //g' "$dest/orloge/__init__.py"
    rm -rf "$dest/pulp/tests"
    install -Dm0644 ${UNPACKDIR}/evcc-optimizer.service ${D}${systemd_system_unitdir}/evcc-optimizer.service
    sed -i 's|/usr/libexec/|${libexecdir}/|g; s|/usr/bin/python3|${bindir}/python3|g' ${D}${systemd_system_unitdir}/evcc-optimizer.service
}
