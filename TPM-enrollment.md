# Charger OTP enrollment on connector main

This is a pre-release integration. The image uses the scarthgap-next layer and
pins the main-static indexes for connector a91861c and its plugins. When
updating those pins, check the plugin schemas and the ARM64 manifests together.

## Test a new enrollment

1. Build `umwcharger-bundle` with the layers from `./setup --sync` (or
   `./setup --init` on a fresh checkout). Use a test device with a supported
   TPM, trusted EK certificate, network connectivity and correct time. For a
   board without a TPM, select **Software-backed OTP** explicitly. Its client
   key is stored on disk and the cloud records the software trust tier.
2. Open cloud settings. Production and Staging are available by default.
   Choose **Add environment** and enter `sc-main` or the Schöneberg review
   label (for example `sc-lab-123abc`, without the domain). Use **?123** for
   the hyphen and **ABC** to return to letters. Tap **Add**, choose
   **TPM-backed OTP**, then **Switch**. Previously used environments
   appear in the picker. Each environment has its own credentials.
   Changing profiles stops the old connector and disconnects its remote SSH
   sessions. Use the independent rig console for testing.
3. In the same cloud, enable `pki-otp-charger-enrollment` for the test
   company and generate a one-time code for device type Charger. Enter it
   on the display. The helper uses `--otp-stdin` when the connector advertises
   it. The pinned a91861c CLI still takes the code in its process arguments,
   so keep process inspection and command tracing out of test logs.
4. Check `charger-cloud status`, `cloud-connector enrollment status --format json`,
   and the online charger in the chosen cloud. Check the client key type is
   TPM in `/run/charger-cloud/connector.yaml`. Record the charger ID, CN and
   active LDevID serial in the cloud. Run
   `cloud-connector enrollment re-enroll --format json` without another OTP.
   The cloud returns the same valid certificate for same-key retries within
   five minutes of issuance. Repeat after five minutes and check that the
   serial changes while the charger ID and CN stay the same. Restart the
   service and check that the same charger reconnects. Also test a full reboot
   on a disposable image. Verify an invalid OTP, missing TPM or untrusted EK
   fails without sending the code to EST.
5. Repeat with **Software-backed OTP** using a new code. Check
   `cloud-connector enrollment status --format json` reports SoftwareDevice.
   For comparison, use `charger-cloud switch staging-est` from the local console.
   Check `cloud-connector est status --format json`, then switch back with
   `charger-cloud switch sc-main-tpm`. Check the original enrollment returns.
   Run the local profile tests with `python3 -B -m unittest discover tests`
   (PyYAML required).

Each environment has separate TPM OTP, software OTP, station and legacy EST profiles. Only one plugin runs at a time. Production EST continues to use
`/var/lib/cloud-connector`. Other profiles use `/var/lib/pionix-cloud/<profile>`.
On upgrade, the helper renames the previous `/var/lib/charger-cloud` directory
if the new location does not exist. On first start an existing production client certificate selects EST, otherwise
the default is production TPM. There is no automatic fallback after TPM failure.
A successful switch checks local daemon configuration, not cloud reachability.
The test selector permits explicit legacy access. It cannot enforce cloud policy.

## Proposed in-place EST migration (not implemented)

A normal TPM OTP enroll derives a new CN from the TPM public key. Do not use
that flow for an in-place migration. Existing credentials and history will not
automatically follow. A trusted factory IDevID can bootstrap separately without
an OTP, but does not prove which EST row to inherit.

Keep the existing ChargerId and O/OU/CN. Store the TPM key hash separately as
the enrollment anchor. Relevant code in summiteer-cloud includes
`ProductionEnrollmentService.IssueAndPersistAsync`, `EnrollmentIssuanceService`,
`ReEnrollmentService`, EstServer and the EMQX charger authz plugin. Connector
checks are in `common/src/enrollment/cloud/client.rs`.

1. Require an authenticated owner-approved upgrade for this charger. Bind a
   short-lived, single-use grant to tenant, ChargerId, existing certificate,
   expected TPM identity, new public key, cloud and a fresh challenge. Verify
   possession of the old key and the normal TPM proofs over the same transaction.
   If no trusted hardware binding exists, require independent approval of the
   device binding. A copied EST key and an arbitrary TPM must not suffice.
2. Prepare a pending LDevID using the stored subject and attested key. Refuse
   collisions, cross-tenant subjects and stale grants. The connector must check
   the exact authorized subject and CSR key during migration and subsequent
   renewals. Keep normal key-derived CN checks for all other enrollments.
3. Confirm possession of the pending credential through a restricted endpoint.
   Commit the enrollment, consume the grant and set a durable TPM-only floor in
   one transaction. Keep a recoverable pending state for interrupted transfers.
   Apply the floor before granting normal MQTT access. Invalidate old sessions
   and caches. Reject legacy reconnects before MQTT session takeover.
4. Enforce the floor for EST issuance and renewal, software PKI enrollment,
   recovery, alternate company/subject claims and broker authentication. Check
   issuer and active credential binding, not just subject. Refuse stale policy.
   Preserve the restriction across firmware rollback and device reset. Require
   audited owner recovery to bind replacement hardware at equal or higher trust.

Test a copied old key, replay, competing grants, wrong company, wrong EK, lost
commit response, expired LDevID, broker restart, old firmware, and an already
connected EST client. Confirm history, permissions and topic routing survive.

## Headless CM4 bench

Check the wiring before testing an update. The uMWCharger overlay expects its
SLB9670 on SPI1 CE0. The CM4 bench with the LetsTrust add-on uses SPI0 CE1.
For this bench only, keep its original `letstrust-tpm.dtbo` available in the
boot overlays and select `dtoverlay=letstrust-tpm` in place of
`dtoverlay=tpm-slb9670` for the trial boot. Enabling both overlays can leave
the real TPM at `/dev/tpmrm1` when the other probe times out. Verify
`/dev/tpmrm0` and check the kernel log before enrolling.

Without a connected display, Flutter can fail to initialize DRM and the
health gate will leave the old slot as the fallback. On the headless bench,
adding `video=HDMI-A-1:800x480@60D` to the trial slot's kernel command line
enabled Flutter. Let the normal health check run and confirm the committed
slot with a normal reboot. These boot settings are specific to the fixture
and may need to be reapplied after installing a bundle.

## Production mode with an attestation station

On an idle uMWCharger with the vehicle unplugged, connect Ethernet directly
to the station's charger port. In **Cloud connection**, select the same cloud
as the station, then **Attestation station** and **Switch**. Use **Continue**
to reopen the station screen later. Start a TPM-backed run on the station
and follow its serial scan and test prompts. No OTP is required.

The selected profile persists across boots. The enrollment plugin connects
to `ws://192.168.60.1:8099/ws` on the isolated production network. The TPM
holds the IDevID key. The station signs its public key and the connector
uses the resulting IDevID for cloud enrollment. The certificate and run CA
are stored under `/var/lib/pionix-cloud/<environment>-station/certs`.
An enrolled device stops contacting the station for provisioning after
reboot. Returning to the same profile reuses its credentials. Choose another
profile in Cloud settings to leave station mode.

### Firmware on the station

Place a signed uMWCharger bundle on the station at
`/var/image/umwcharger-bundle-raspberrypi4-64.raucb`. The station serves it
at `http://192.168.60.1:8080/umwcharger-bundle-raspberrypi4-64.raucb`.
Keep this network isolated. The file is readable by other devices on it.

Opening the station dialog checks for an update. While open it retries every
30 seconds until a newer bundle is available. You can also tap **Check again**.
The firmware check is independent of the station's provisioning hooks.
The operator must tap **Install and reboot** to start a local RAUC install.
Keep power connected. After reboot, verify the running version and health
gate with `rauc status --detailed` and `journalctl -b -u rauc-commit`.

The charger requires a good boot slot with no pending trial boot. RAUC checks
the signature and compatibility. Installation is pinned to the displayed
manifest hash. Both versions must be numeric releases (e.g. `2.1.3`) or
both must be Scarthgap CI builds (e.g. `139-1-scarthgap`). The station
screen declines same-version, older, unknown and cross-scheme updates.
