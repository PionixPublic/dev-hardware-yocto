FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://charger-cloud file://charger-cloud.conf"
RDEPENDS:${PN} += "python3-core python3-fcntl python3-json python3-pyyaml python3-io python3-shell python3-unixadmin"

# main-static at PionixPro/cloud-connector 0d13d76. Pin the multi-arch
# indexes so a later main build cannot mix daemon and plugin revisions.
python __anonymous() {
    import json
    pins = {
        'cloud-connector': '800d872654552181c813d61f7d0b66fa1142c49f1e07597ff140054100f6260d',
        'cc-plugin-enrollment': 'f8f7cd2afa0c32122c5b5ed7d6b8bbe37b82353fff9f67ecfc8ec04574cdd7c6',
        'cc-plugin-est': 'b4b99a8a60122fa0d44f594f8775b88a3fc8597b424cb8955992a78f3d921e2c',
        'cc-plugin-everest-2026_02': 'f7066d247f3f3f4bfd0651270ae079d7b6a6e19bf611faf1b6c21fa4d2b78995',
        'cc-plugin-remote-ssh': '1a661154bcf79ab268c7feea0cf0eed84144afb8244ec9fcd0410bdd2344e909',
        'cc-plugin-mqtt-bridge': 'e653fcc8e38d91b039f6c5c64d32a69fabcd8ddc09b06a973dcd5d0f6ae21aa4',
        'cc-plugin-systemd': '80544f8703ebebdaa83c6fa5cf6b5f938709baa38af35aac7cf459a8fb4ea1b6',
        'cc-plugin-rauc-updater': 'b497f26900b80cdad62f54bf1c54a6bf80ec2f3744dbc8338f396d0c295c03c5',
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
