FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://charger-cloud file://charger-cloud.conf"
RDEPENDS:${PN} += "python3-core python3-fcntl python3-json python3-pyyaml python3-io python3-shell python3-unixadmin"

# main-static at PionixPro/cloud-connector f5f28b5. Pin the multi-arch
# indexes so a later main build cannot mix daemon and plugin revisions.
python __anonymous() {
    import json
    pins = {
        'cloud-connector': 'fb4c686b629d25f63f8a17ed6b5940c044f965a604e769bf4a174caea1ea87a2',
        'cc-plugin-enrollment': 'eaad86eaf616bf37f0720dbb53ac2898580b6517cefd0227b029d023c9efc2a9',
        'cc-plugin-est': '0c613c38ae57359680cdd1edcd755a9b8240714f19b8a4a7571584c7a4fd557c',
        'cc-plugin-everest-2026_02': '4c48b059033e8ec9a49c2d8fa8aef4fdcb48fbc402078655360ee15db89f6b73',
        'cc-plugin-remote-ssh': 'fcd174e77d34dd2cc2cd410a8152fdf059747f789fc7b3bc82565a2ccb232dc7',
        'cc-plugin-mqtt-bridge': '3bc9d12ed44f2a7c553e23342f153c67f77399964fd88e25726fcc35f99ef217',
        'cc-plugin-systemd': '0d17271129e32d80cd982f55fe849e36040438aa4bcdc709af0185374608cb7c',
        'cc-plugin-rauc-updater': 'e58172476e6c7e60618da944ce6bc6b5663efb7d3936e6751f79042388286980',
    }
    def pin(ref):
        name, tag = ref.rsplit(':', 1)
        if tag != 'main-static':
            return ref
        return name + '@sha256:' + pins[name.rsplit('/', 1)[-1]]
    d.setVar('CC_REF', pin(d.getVar('CC_REF')))
    plugins = json.loads(d.getVar('OCI_PLUGINS_JSON'))
    for plugin in plugins:
        src = plugin['source']
        src['_ref'] = pin(src['_ref'])
    d.setVar('OCI_PLUGINS_JSON', json.dumps(plugins))
}

python do_install:append() {
    import shutil
    from pathlib import Path
    root = Path(d.getVar('D'))
    unit = root / d.getVar('systemd_system_unitdir').lstrip('/') / 'cloud-connector.service.d'
    unit.mkdir(parents=True, exist_ok=True)
    work = Path(d.getVar('WORKDIR'))
    shutil.copyfile(work / 'charger-cloud.conf', unit / 'charger-cloud.conf')
    cli = root / 'usr/bin/charger-cloud'
    shutil.copyfile(work / 'charger-cloud', cli)
    cli.chmod(0o755)
}
FILES:${PN} += "${bindir}/charger-cloud ${systemd_system_unitdir}/cloud-connector.service.d"
