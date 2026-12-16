# dev-hardware-yocto

Yocto (scarthgap) build for the PIONIX Raspberry Pi CM4 based products:

| Image | Bundle | Product |
|---|---|---|
| `belaybox-image` | `belaybox-bundle` | BelayBox development kit |
| `umwcharger-image` | `umwcharger-bundle` | Micro Megawatt Charger (uMWCharger) |
| `yakalo-image` | `yakalo-bundle` | BelayBox variant with docker, weston and a chromium kiosk |

All images contain EVerest (pinned in `setup`) and the Pionix cloud-connector and are updated
with RAUC A/B slots. Belaybox and uMWCharger also run the flutter display app.

For working on a uMWCharger (logs, configs, updates, MCU firmware) see
[UMWCharger_howto.md](UMWCharger_howto.md).

See [TPM enrollment and cloud profile testing](TPM-enrollment.md) for the pre-release connector.

## 1. Clone

```
mkdir pionix && cd pionix
git clone git@github.com:PionixPublic/dev-hardware-yocto.git
cd dev-hardware-yocto
```

## 2. Fetch the layers with `setup`

`setup` clones every layer listed at its top into `dev-hardware-yocto/source/` (or `$SOURCEROOT`)
and checks out the pinned revision. Run it from the repository root.

```
./setup --init     # first time: clone all layers, install the git hooks
./setup --sync     # later: move the layers to the revisions in setup
```

`--sync_method {fetch,pull}` (default `fetch`) decides how `--sync` updates a layer that has
local changes.

`--init` copies `.githooks/` into `.git/hooks/`. After that, a `git checkout` or `git pull` that
changes `setup` runs `./setup --sync` by itself.

### Changing a layer
Each layer is one line in the `layers` list of `setup`:

```
{"rev":"<commit or tag>", "branch":"<branch>", "repo":"<org/repo>", "path":"<dir in source/>", "remote":"<name in remotes>"},
```

Change `rev` (and `branch` if the commit is on another branch) and run `./setup --sync`.
For a new layer run `./setup --init` and add it to `build/conf/bblayers.conf`.

## 3. Configure

`build/conf/` holds the checked-in `local.conf` and `bblayers.conf`. Put personal settings
(download/sstate dirs, cloud editions for your own tests) in `build/conf/auto.conf`, which is
not tracked:

```
DL_DIR = "/path/to/downloads"
SSTATE_DIR = "/path/to/sstate-cache"
```

Settings in `local.conf` you may want to change:

```
# Wi-Fi antenna of the CM4: internal (PCB), external (U.FL) or none (Wi-Fi disabled)
WIFI_ANTENNA = "external"

# "1" follows HEAD of some Pionix recipes (AUTOREV) and adds development extras
# (node-red flows, SIL config). Leave at "0" for anything you ship.
BELAYBOX_UNSTABLE = "0"
```

### Per-device Wi-Fi antenna override
`WIFI_ANTENNA` is the default baked into `config.txt`. Every bundle brings its own `config.txt`,
so a device that needs a different antenna is set on the shared boot partition (`/boot`,
`mmcblk0p1`). RAUC updates never touch this file and it applies to both slots:

```
mount -o remount,rw /boot
echo "dtparam=ant1" > /boot/antenna.txt   # ant1 = internal, ant2 = external, or dtoverlay=disable-wifi
mount -o remount,ro /boot
reboot
```

Remove `/boot/antenna.txt` to go back to the build default.

### Firmware version, cloud edition and product identity
The bundles carry what the Pionix Cloud and RAUC match on. Each has a default and can be set in
`auto.conf`/`local.conf`, e.g. to publish bundles to your own cloud organisation:

```
# bundle version; the cloud reports the booted slot's version, so use the same string
# as for "pc-cli bundle upload --version"
FIRMWARE_VERSION = "1.2.0"

# cloud edition, written to [meta.pionixcloud] edition-id of the bundle
CLOUD_EDITION_ID:pn-belaybox-bundle = "com.example.belaybox"
CLOUD_EDITION_ID:pn-umwcharger-bundle = "com.example.charger"

# RAUC compatible of the image (/etc/rauc/system.conf) and of its bundle
BELAYBOX_RAUC_COMPATIBLE = "MyBelaybox"
UMWCHARGER_RAUC_COMPATIBLE = "MyCharger"

# device model the cloud-connector reports
CC_DEVICE_MODEL:pn-umwcharger-image = "MyCharger"
```

| Variable | Belaybox / Yakalo | uMWCharger |
|---|---|---|
| `FIRMWARE_VERSION` | set in `belaybox-bundle.bb` | set in `umwcharger-bundle.bb` |
| `CLOUD_EDITION_ID` | `com.pionix.belaybox` | `com.pionix.umwcharger` |
| `*_RAUC_COMPATIBLE` | `Belaybox` | `uMWCharger` |
| `CC_DEVICE_MODEL` | `BelayBox` | `uMWCharger` |

CI overrides `FIRMWARE_VERSION` for its builds.

A device only accepts bundles with its own compatible. To install a bundle of another
compatible, use `rauc install --ignore-compatible <bundle>` locally. A cloud OTA cannot do
that, so the first switch to a new compatible always has to be installed by hand.

## 4. Build

```
cd build
source ../source/poky/oe-init-build-env .
bitbake umwcharger-bundle
```

Build one image or bundle per `bitbake` call. All images write the same
`tmp/deploy/images/raspberrypi4-64/boot.tar.xz`, and building two at once can put the wrong boot
files into a bundle.

The default CM4 target is `raspberrypi4-64`. Its machine definition selects the ARM64 kernel and boot command. Use a fresh build directory when changing architectures.

Results in `build/tmp/deploy/images/raspberrypi4-64/`:

- `<product>-image-raspberrypi4-64.rootfs.wic.bz2` + `.wic.bmap`: full SD card / eMMC image
- `<product>-bundle-raspberrypi4-64.raucb`: RAUC update bundle

## 5. Install

### Full image (SD card or eMMC in USB boot mode)
> **Warning:** check the device name twice. Writing to the wrong device destroys your host's data.

```
cd build/tmp/deploy/images/raspberrypi4-64/
sudo umount /dev/sdX*
sudo bmaptool copy belaybox-image-raspberrypi4-64.rootfs.wic.bz2 /dev/sdX
```

### Bundle, through the Pionix Cloud
An enrolled device on an image with cloud-connector updates itself when a newer bundle is
published to the edition and release channel it follows. The bundle's version must be the
version given to `pc-cli bundle upload --version`.

### Bundle, by hand
Copy the bundle to the device (scp, USB stick) or serve it over HTTP from your host. RAUC
streams bundles and needs a server with range requests, e.g.
`pip install rangehttpserver && python3 -m RangeHTTPServer`. Then on the device:

```
rauc install /path/to/belaybox-bundle-raspberrypi4-64.raucb   # or http://<host>:8000/...
tryboot
```

`rauc install` writes the other slot and arms it in `/boot/tryboot.txt`. `tryboot` reboots into
it once. A plain `reboot` boots the old slot again.

After booting the new slot, `rauc-commit.service` waits up to 5 minutes for EVerest
("EVerest up and running") and, on images with a display, the display app to come up and stay up. Only then is the slot
marked good and made permanent. If not, nothing is committed and the next reboot goes back to
the previous slot. Check with:

```
journalctl -u rauc-commit -b
rauc status
```

### Cloud enrollment
cloud-connector enrolls with a one-time code from the Pionix Cloud, either from the enrollment
dialog of the display app or on the device:

```
cloud-connector est enroll --otp-code <CODE>
```

The production EST certificate is stored in `/var/lib/cloud-connector/certs`. Other profiles use `/var/lib/pionix-cloud/<profile>/certs`. A device that was only
updated by hand still reports the edition of its last cloud OTA (or none) until its first cloud
OTA.

### Session files and remote SSH

In the cloud, open a completed session and choose **Logs → Request Files**.
The stock BelayBox profiles write `eventlog.csv` under `/tmp/logs`. Request
the file before rebooting because this directory is temporary. These profiles
do not record Ethernet dumps. The stock uMWCharger profiles write session
logs under `/var/everest-logs/session`, where the connector also looks for
PacketSniffer captures when present.

Remote SSH commands and interactive shells start in `/` as the unprivileged
`cloud-connector` service user. The relay login name does not grant root access.
