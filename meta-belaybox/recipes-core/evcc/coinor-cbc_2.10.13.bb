SUMMARY = "COIN-OR branch-and-cut solver for the evcc optimizer"
HOMEPAGE = "https://github.com/coin-or/Cbc"
LICENSE = "EPL-2.0"
LIC_FILES_CHKSUM = "file://LICENSE;md5=44f12365016145dc45da7854fe1d6c8e"

SRC_URI = "git://github.com/coin-or/Cbc.git;protocol=https;nobranch=1;name=cbc \
           git://github.com/coin-or/CoinUtils.git;protocol=https;nobranch=1;name=utils;destsuffix=CoinUtils \
           git://github.com/coin-or/Osi.git;protocol=https;nobranch=1;name=osi;destsuffix=Osi \
           git://github.com/coin-or/Clp.git;protocol=https;nobranch=1;name=clp;destsuffix=Clp \
           git://github.com/coin-or/Cgl.git;protocol=https;nobranch=1;name=cgl;destsuffix=Cgl"
SRCREV_FORMAT = "cbc_utils_osi_clp_cgl"
SRCREV_cbc = "8e898d0a4ab7bb5b202c2ebbf3f2d2c0823c1e9d"
SRCREV_utils = "cc644574ef1899f14b7318e6cdb7f460bbee5212"
SRCREV_osi = "d979b7b890a32a7e69c53920bb39eef17bd599b8"
SRCREV_clp = "9a3efaa9ecefeb2a6088a447c9f66c6f31edbed9"
SRCREV_cgl = "1d91b9ccb57eafbb7c07e994089a0f124358ffbd"
inherit pkgconfig

# The upstream top-level configure script builds the sibling COIN projects
# together. Link them statically so only the command-line solver is shipped.
do_configure() {
    for component in CoinUtils Osi Clp Cgl; do
        cp -R ${UNPACKDIR}/$component/$component ${S}/
    done
    # Use the siblings' *-uninstalled.pc files with build-tree paths.
    unset PKG_CONFIG_DISABLE_UNINSTALLED PKG_CONFIG_SYSROOT_DIR
    ./configure --build=${BUILD_SYS} --host=${HOST_SYS} --prefix=${prefix} \
        --disable-shared --enable-static --disable-dependency-tracking \
        --without-blas --without-lapack --without-readline --without-bzlib --without-zlib
}

do_install() {
    install -Dm0755 ${S}/Cbc/src/cbc ${D}${bindir}/cbc
}
