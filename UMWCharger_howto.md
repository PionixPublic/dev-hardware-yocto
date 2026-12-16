# uMWCharger cheat sheet

Login over ssh as `root`. Build and general update instructions are in [README.md](README.md).

## Log files

EVerest session logs are written to `/var/everest-logs`. lighttpd serves this folder over HTTP
on port 80 of the charger.

System logs: `journalctl -u everest`, `-u display-app`, `-u cloud-connector`, `-u rauc-commit`.

## EVerest service and configs

EVerest runs as `everest.service`, the same unit as on the Belaybox. The uMWCharger specifics
are in `/usr/lib/systemd/system/everest.service.d/10-umwcharger.conf`
(`systemctl cat everest.service`). `everest-control.service`, the upstream pionix-control name,
is an alias of `everest.service`.

## Persistent configuration

On first boot the manager seeds the default DIN profile from
`/usr/share/pionix-control/profiles` into `/var/lib/everest-config/manager.db`.
pionix-control loads the other shipped profiles through the management API.
The `profiles-seeded` marker prevents later restarts from restoring deleted
profiles. Keep it with the database. Changes to the shipped YAML do not
overwrite configured slots on subsequent updates.

Old custom YAML and the legacy selection in /etc are left untouched for
rollback. They are not imported. Review custom configurations against the
current module manifests before manually loading them into a new slot.

Use Control on the display to select a slot. The service marks it for boot
and restarts EVerest. For cloud tests on an idle lab charger, choose a
non-production connector profile. Check the management console can list slots,
duplicate one, change a parameter on the copy, mark it for boot and restart.
Verify that the display reports the same slot after restart. Select profile 5
to test OCPP device model reads and allowed writes through ocpp_api. The OCPP
device model has separate storage from the manager database.

To inspect the CSMS address in the OCPP Device Model console, add component
`NetworkConfiguration`, component instance `1`, variable `OcppCsmsUrl`,
attribute `Actual`. Leave the other address fields blank. Use the slot listed
first in `OCPPCommCtrlr.NetworkConfigurationPriority` if it differs from 1.
The connector blocks cloud writes to network and security settings. Provision
the slot locally with the CSMS base URL (omit the station ID, which EVerest
appends), matching security profile and credentials. Check that the CSMS accepts
the station identity and returns an accepted BootNotification after reconnect.

The manager exposes read/write lifecycle and configuration APIs on local MQTT.
Only trusted software should have broker access. The production connector
profile disables the cloud management and OCPP capabilities. Switching clouds
does not isolate or reset the charger's module settings.

## Run a development build of EVerest

The image has EVerest under `/usr`. The services start the installation that
`/etc/everest/selected-everest` points to (default `../../usr`). To try a cross-compiled
build, install it to `/var/everest` and switch the link:

```
# host
DESTDIR=dist ninja install/strip && rsync -av dist/var/everest root@<charger>:/var

# charger
ln -sfn /var/everest /etc/everest/selected-everest
systemctl restart everest
```

Point the link back to `../../usr` to return to the image's EVerest.

## Update the charger

Normally the Pionix Cloud updates an enrolled charger (edition `com.pionix.umwcharger`). By hand:

```
rauc install http://<host>:8000/umwcharger-bundle-raspberrypi4-64.raucb
tryboot
```

`rauc-commit.service` makes the new slot permanent only after `everest.service` reported
"EVerest up and running" and `display-app.service` is up, and both stayed up (max. 5 minutes).
Otherwise the next reboot falls back to the previous slot. Check with:

```
journalctl -u rauc-commit -b
rauc status
```

## Upgrade an older charger (kirkstone or early scarthgap)

Chargers from before the current image cannot be updated from the Pionix Cloud. They have no
cloud-connector, or one that is not enrolled, and their RAUC compatible is `Belaybox`, not
`uMWCharger`. The upgrade is a one-time manual install. After it, the charger receives cloud
updates like any other.

1. Get the current `umwcharger-bundle-raspberrypi4-64.raucb`.
2. Check the charger. Note which slot is booted, and that both are healthy if possible:
   ```
   rauc status
   cat /etc/everest/everest_environment.env   # record the old selection for rollback
   ```
   On kirkstone, do **not** run the old `check_system_health.sh` by hand: it runs `dosfsck` on
   `/boot`.
3. Copy the bundle over and install it. `--ignore-compatible` is needed because of the
   `Belaybox` → `uMWCharger` switch:
   ```
   # Replace CHARGER_IP with the address of the uMWCharger.
   # Check available space first. On v1.0.2 /var/tmp is on tmpfs.
   ssh root@CHARGER_IP df -h /var/tmp
   scp umwcharger-bundle-raspberrypi4-64.raucb root@CHARGER_IP:/var/tmp/
   ssh root@CHARGER_IP
   rauc install --ignore-compatible /var/tmp/umwcharger-bundle-raspberrypi4-64.raucb
   rm /var/tmp/umwcharger-bundle-raspberrypi4-64.raucb
   # Only if still on the old slot after a successful install.
   test -s /boot/tryboot.txt && reboot '0 tryboot'
   ```
   The bundle replaces the old RAUC backend during the install, so the new kernel lands in the
   right boot partition. The kirkstone EVerest may reboot into the new slot by itself right
   after the install.
4. After the reboot, log in as `root` with the current image's password and wait for
   `rauc-commit` to mark the slot good (see above). `rauc status` must now show
   `Compatible: uMWCharger`. The old slot stays as the fallback until the next update.
5. Enroll the charger with a one-time code from the Pionix Cloud, via the enrollment dialog on
   the display. Choose the matching [cloud and enrollment method](TPM-enrollment.md).
6. Until its first cloud OTA, the charger reports its version but no edition to the cloud.
   That is expected after a manual install.

## Update the MCU firmware

Stop everything that uses the MCU first:

```
systemctl stop everest
umwc_fwupdate /dev/ttyAMA0 myupdate.bin
```
