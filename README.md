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
source ../source/openembedded-core/oe-init-build-env .
bitbake umwcharger-bundle
```

Build one image or bundle per `bitbake` call. All images write the same
`tmp/deploy/images/raspberrypi4/boot.tar.xz`, and building two at once can put the wrong boot
files into a bundle.

Results in `build/tmp/deploy/images/raspberrypi4/`:

- `<product>-image-raspberrypi4.rootfs.wic.bz2` + `.wic.bmap`: full SD card / eMMC image
- `<product>-bundle-raspberrypi4.raucb`: RAUC update bundle

## 5. Install

### Full image (SD card or eMMC in USB boot mode)
> **Warning:** check the device name twice. Writing to the wrong device destroys your host's data.

```
cd build/tmp/deploy/images/raspberrypi4/
sudo umount /dev/sdX*
sudo bmaptool copy belaybox-image-raspberrypi4.rootfs.wic.bz2 /dev/sdX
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
rauc install /path/to/belaybox-bundle-raspberrypi4.raucb   # or http://<host>:8000/...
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

The device certificate is stored in `/var/lib/cloud-connector/certs`. A device that was only
updated by hand still reports the edition of its last cloud OTA (or none) until its first cloud
OTA.

## evcc on BelayBox

The BelayBox image starts evcc with one EVerest AC charger and loadpoint in
off mode. Open http://belaybox.local:7070 or use the device IP on port 7070.
Set the administrator password on a trusted network. Check the phase count
and current range in the UI before enabling charging. The adapter accepts
6 to 16 A per phase, including fractional amperes. Keep the installation limits in EVerest.

Add the site grid meter, solar inverters and battery in the UI. For two
Sungrow SH series inverters, add each as a PV source and use the meter at
the grid connection only once. The image contains no site addresses.
The evcc database is stored at /var/lib/evcc/evcc.db on the persistent
overlay. The charger definition is in /etc/evcc.yaml.

The two services use the local Mosquitto listener. Check them with
`journalctl -b -u evcc -u everest-evcc -u everest-rpi -u everest`. The bridge reads
session_info and powermeter from evse_manager_consumer_API and sends
set_external_limits to external_energy_limits_consumer_API on the grid
EnergyNode. Do not configure another writer on that interface. After an
update, check for old configs in the /etc overlay that may hide the new
evcc_limits_api or reference removed modules. An EVerest restart restores
the local fuse limit until the first external schedule arrives.

After each charger command, evcc runs `settle.py` to check local MQTT
feedback. For a lower current or a stop, it waits for the enforced limit
and fresh measurements on all three phases. If the command is still
unconfirmed after 8.5 seconds, check the feedback in the evcc log.

Inspect session state, phase voltages, requested and enforced current,
and adapter health on the device with the installed MQTT client library.

```sh
python3 - <<'END'
import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_message = lambda c, u, msg: print(msg.topic, msg.payload.decode())
client.connect("127.0.0.1", 1883)
client.subscribe("evcc_bridge/#")
client.loop_forever()
END
```

The adapter uses the public EVerest APIs. The optional `evse_bsp`
connection supplies phase count and cable information.

The evcc recipe pins the upstream ARM binary and carries the EVerest
feature/evcc-mqtt commit as a git-format patch against the release
unpack directory. It adds only applications/evcc and can be reapplied
without access to a private Git remote. To update the adapter, export the
commit touching applications/evcc from the EVerest branch with
`git format-patch`, refresh the patch list in the recipe and run
`python3 -m unittest` in applications/evcc with paho-mqtt 2.1 installed.

### Local optimizer

The 32-bit Raspberry Pi 4 image runs the upstream evcc scheduling model
with the COIN-OR CBC solver on the device. `evcc-optimizer.service` only
listens on `127.0.0.1:7050`. The evcc service sets `OPTIMIZER_URI` to
this address. The local service implements schedule calculation and a
health check. Cloud explanations and feedback are unavailable.

Enable Experimental and Optimizer in evcc's configuration to get a plan.
Automatic control is a per-site choice. Full control replaces the saved
battery price threshold and manages eligible EV charging. The optimizer
needs one reading for each quarter-hour of the day in the household
history. It uses the grid import tariff for the forecast horizon. A merged
tariff can extend supplier prices with estimates, including local fees.

Check `curl http://127.0.0.1:7050/health` and
`journalctl -b -u evcc-optimizer -u evcc`. The solver log reports schedule
length and time. To test the API independently, post the `request` object
from an upstream optimizer test case as JSON to
`http://127.0.0.1:7050/optimize/charge-schedule`. This calculates a plan
without controlling devices. The PuLP wheel is specific to ARMv7 hard
float and Python 3.14. Recheck it when upgrading Python or the machine.
