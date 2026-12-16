FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://charger-cloud file://charger-cloud.conf"
RDEPENDS:${PN} += "python3-core python3-fcntl python3-json python3-pyyaml python3-io python3-shell python3-unixadmin"

# main-static at PionixPro/cloud-connector a91861c. Pin the multi-arch
# indexes so a later main build cannot mix daemon and plugin revisions.
python __anonymous() {
    import json
    pins = {
        'cloud-connector': '3f0728b7c6bd981b17981932acf7c24d477b2ed18ea1f5b589b53b87ab430fbe',
        'cc-plugin-enrollment': '9db1bbd9867e505b6ef0088f99776c6b535316d508214743cc007bf843551c92',
        'cc-plugin-est': '8b8a12f4aecba23d134dd8dbca392f33b080f311c0e4d1929781428b287ca640',
        'cc-plugin-everest-2026_02': '758289bf3864d0863f1c1e8cb215999234e34d80a63697f6101527cf36cda66f',
        'cc-plugin-remote-ssh': '36f05004d768e6cacc842d3fd2b1799928743b0c0ebf526b90c222a0a55758bb',
        'cc-plugin-mqtt-bridge': '201180e5a2878e3959f54ebd7c1e6c0257be5f0c5d391c9e3ef07b3c9c68f09e',
        'cc-plugin-systemd': 'b302ace31f66e4554c6eff0699992eff41c514716d2440a920f9b585a510b957',
        'cc-plugin-rauc-updater': 'b38f92d6aa3372557d1f389e5dab7e0a6e6c78b93f0f5bb9aec56bd0feeab683',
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
