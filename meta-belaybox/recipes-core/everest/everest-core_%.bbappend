FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"
SRC_URI += "file://tryboot"

# everest-core is built from the local checkout (file://), so PV would
# default to "git", which is what ended up in everest_release.json and the
# display app. Use the checked out branch and commit instead. setup leaves
# the checkout on a detached HEAD, so take the branch from the refs that
# point at it. A tag on the checked out commit (e.g. a release) wins over the
# branch. '/' is not allowed in PV (it ends up in paths and file names).
#
# This reads .git directly instead of running git: PV is also evaluated when
# the worker re-parses the recipe for fakeroot tasks under pseudo, where git
# intermittently fails, and a different PV there breaks the task.
def everest_core_pv(d):
    import os
    src = os.path.join(d.getVar('EVEREST_CORE_PARENT_PATH'), d.getVar('EVEREST_CORE_REPONAME'))
    gitdir = os.path.join(src, '.git')
    head_file = os.path.join(gitdir, 'HEAD')
    # re-parse when the checkout moves, the parse cache would keep a stale PV
    bb.parse.mark_dependency(d, head_file)

    try:
        with open(head_file) as f:
            head = f.read().strip()
    except OSError:
        return 'git'

    refs = {}
    try:
        with open(os.path.join(gitdir, 'packed-refs')) as f:
            name = None
            for line in f:
                if line[0] == '#':
                    continue
                if line[0] == '^':
                    # peeled commit of the annotated tag on the line before
                    if name:
                        refs[name] = line[1:].strip()
                    continue
                rev, name = line.split()
                refs[name] = rev
    except OSError:
        pass
    for root, _, files in os.walk(os.path.join(gitdir, 'refs')):
        for name in files:
            path = os.path.join(root, name)
            with open(path) as f:
                refs[os.path.relpath(path, gitdir)] = f.read().strip()

    if head.startswith('ref: '):
        ref = head[len('ref: '):]
        rev = refs.get(ref, '')
        branch = ref[len('refs/heads/'):] if ref.startswith('refs/heads/') else ref
    else:
        rev = head
        # prefer a local branch, else a remote one without the remote name
        heads = sorted(n[len('refs/heads/'):] for n, r in refs.items()
                       if r == rev and n.startswith('refs/heads/'))
        remotes = sorted(n.split('/', 3)[3] for n, r in refs.items()
                         if r == rev and n.startswith('refs/remotes/') and n.count('/') >= 3
                         and not n.endswith('/HEAD'))
        tags = sorted(n[len('refs/tags/'):] for n, r in refs.items()
                      if r == rev and n.startswith('refs/tags/'))
        branch = (tags or heads or remotes or [''])[0]

    if not rev:
        return 'git'
    rev = rev[:9]
    if not branch:
        return rev

    return '%s+%s' % (branch.replace('/', '_'), rev)

PV = "${@everest_core_pv(d)}"

# everest.service comes from the everest-service recipe (one unit for all
# hardware targets, target specifics as everest.service.d drop-ins), so
# everest-core's copy is dropped. chargebridge.service and the everest.service.d
# drop-in (After=chargebridge.service) stay in the chargebridge package, which
# upstream enables through SYSTEMD_SERVICE:chargebridge. Yakalo, BelayBox and uMWCharger
# install it. The unit runs only with a real /etc/chargebridge/*.yaml config.
SYSTEMD_SERVICE:${PN} = ""

do_install:append() {
    install -d ${D}${sbindir}
    install -m 0755 ${WORKDIR}/tryboot ${D}${sbindir}/

    rm -f ${D}${systemd_system_unitdir}/everest.service

    # The images ship their own configs (everest-belaybox, pionix-control),
    # drop upstream's SIL, example and bringup configs and example settings.
    # user-config/ stays, the manager persists runtime config changes there.
    rm -f ${D}${sysconfdir}/everest/config-*.yaml \
          ${D}${sysconfdir}/everest/settings-*.yaml \
          ${D}${sysconfdir}/everest/slac_amp_map_example.yaml \
          ${D}${sysconfdir}/everest/cli_config_*.json \
          ${D}${sysconfdir}/everest/run_tmux_helper.sh
    rm -rf ${D}${sysconfdir}/everest/bringup
    if [ -d ${D}${sysconfdir}/everest/nodered ]; then
        rmdir --ignore-fail-on-non-empty ${D}${sysconfdir}/everest/nodered
    fi
}

FILES:${PN} += "${sbindir}/tryboot"

# MCU flashers and firmware are board specific, each image installs only its
# own (the uMWC firmware comes from the umwc-firmware recipe)
PACKAGES =+ "${PN}-yeti-fwupdate ${PN}-umwc-fwupdate"
FILES:${PN}-yeti-fwupdate = "${bindir}/yeti_fwupdate \
                             ${datadir}/everest/modules/YetiDriver/firmware \
                             "
FILES:${PN}-umwc-fwupdate = "${bindir}/umwc_fwupdate"
INSANE_SKIP:${PN}-yeti-fwupdate = "already-stripped useless-rpaths arch file-rdeps"
INSANE_SKIP:${PN}-umwc-fwupdate = "already-stripped useless-rpaths arch file-rdeps"
