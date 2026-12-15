# uMWCharger cheat sheet

Login over ssh as `root`. Build and general update instructions are in [README.md](README.md).

## Log files

EVerest logs are written to `/var/log/everest`, a link to the persistent `/var/lib/everest/logs`:
`session/` (EvseManager session logs), `pcap/` (PacketSniffer), `ocpp/` (OCPP messages) and
`tls-keys/` (TLS key log, root only). lighttpd serves this folder over HTTP on port 80 of the
charger, except `tls-keys/`. `everest-logs-cleanup.timer` deletes the oldest entries hourly once
the folder is over 2 GB (`EVEREST_LOG_CAP_MB` in `everest-logs-cleanup.service`).

System logs: `journalctl -u everest`, `-u display-app`, `-u cloud-connector`, `-u rauc-commit`.

## EVerest service and configs

EVerest runs as `everest.service`, the same unit as on the Belaybox. The uMWCharger specifics
are in `/usr/lib/systemd/system/everest.service.d/10-umwcharger.conf`
(`systemctl cat everest.service`). `everest-control.service`, the upstream pionix-control name,
is an alias of `everest.service`.

The active config is `EVEREST_CONFIG` in `/etc/everest/everest_environment.env`. pionix-control
writes it. Custom configs go into `/etc/everest/custom_configs`.

`/etc` and `/var` are overlays on a separate partition, so changes there survive updates and
apply to both slots.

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
rauc install http://<host>:8000/umwcharger-bundle-raspberrypi4.raucb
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

1. Get the current `umwcharger-bundle-raspberrypi4.raucb`.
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
   scp umwcharger-bundle-raspberrypi4.raucb root@<charger>:/var/tmp/   # on the large overlay partition
   ssh root@<charger>
   rauc install --ignore-compatible /var/tmp/umwcharger-bundle-raspberrypi4.raucb
   rm /var/tmp/umwcharger-bundle-raspberrypi4.raucb
   tryboot
   ```
   The bundle replaces the old RAUC backend during the install, so the new kernel lands in the
   right boot partition. The kirkstone EVerest may reboot into the new slot by itself right
   after the install.
4. After the reboot, log in as `root` with the current image's password and wait for
   `rauc-commit` to mark the slot good (see above). `rauc status` must now show
   `Compatible: uMWCharger`. The old slot stays as the fallback until the next update.
5. Enroll the charger with a one-time code from the Pionix Cloud, via the enrollment dialog on
   the display or `cloud-connector est enroll --otp-code <CODE>`.
6. Until its first cloud OTA, the charger reports its version but no edition to the cloud.
   That is expected after a manual install.

## Update the MCU firmware

Stop everything that uses the MCU first:

```
systemctl stop everest
umwc_fwupdate /dev/ttyAMA0 myupdate.bin
```
