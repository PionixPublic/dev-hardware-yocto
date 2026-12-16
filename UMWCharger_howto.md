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

## Persistent configuration and migration

The manager seeds the boot slot in `/var/lib/everest-config/manager.db` from
`EVEREST_CONFIG` in `/etc/everest/everest_environment.env`. A populated boot
slot wins on restart. The original environment file and YAML remain available
to the old firmware on rollback. Both /etc and /var use persistent overlays.

At pionix-control startup, the other YAML files listed in
`/etc/everest/everest_configs.yaml` or found in its config directories are
imported as separate slots. Only module settings are imported, including
adjacent `user-config/<filename>` merge patches. The manager validates each
profile. Check `journalctl -u pionix-control -u everest` for rejected files.
Correct a rejected file and restart pionix-control to retry. Once imported,
the slot is authoritative. Changing the YAML, renaming a slot or deleting it
does not implicitly reimport that file. Keep `imported.json` with the database.

An update replaces unmodified stock files. Legacy DIN, ISO 15118-2 and
ISO 15118-20 offline selections map to their successors when missing or
dependent on PionixCloud. Other unavailable selections fall back to the
offline DIN seed with a warning. Back up custom profiles before updating.
Legacy profiles with removed modules require manual adaptation. Changes made
through slots are not exported back to the rollback firmware.

Use Control on the display to select a slot. The service marks it for boot
and restarts EVerest. For cloud tests on an idle lab charger, choose a
non-production connector profile. Check the management console can list slots,
duplicate one, change a parameter on the copy, mark it for boot and restart.
Verify that the display reports the same slot after restart. Select profile 5
to test OCPP device model reads and allowed writes through ocpp_api. The OCPP
device model has separate storage from the manager database.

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
   cat /etc/everest/everest_environment.env   # active config, re-check it afterwards
   ```
   On kirkstone, do **not** run the old `check_system_health.sh` by hand: it runs `dosfsck` on
   `/boot`.
3. Copy the bundle over and install it. `--ignore-compatible` is needed because of the
   `Belaybox` → `uMWCharger` switch:
   ```
   scp umwcharger-bundle-raspberrypi4-64.raucb root@<charger>:/var/tmp/   # on the large overlay partition
   ssh root@<charger>
   rauc install --ignore-compatible /var/tmp/umwcharger-bundle-raspberrypi4-64.raucb
   rm /var/tmp/umwcharger-bundle-raspberrypi4-64.raucb
   tryboot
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
