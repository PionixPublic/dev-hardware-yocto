import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / 'meta-belaybox/recipes-cloudconnector'
loader = importlib.machinery.SourceFileLoader('cloud', str(ROOT / 'cloudconnector/files/charger-cloud'))
cloud = importlib.util.module_from_spec(importlib.util.spec_from_loader('cloud', loader))
loader.exec_module(cloud)
cloud.TEMPLATE = ROOT / 'cloud-connector-configs/cloud-connector-template.yaml'


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cloud.ACTIVE = Path(tmp.name) / 'profiles/active'
        cloud.LEGACY = Path(tmp.name) / 'legacy'
        cloud.RUN = Path(tmp.name) / 'run'
        cloud.OLD_STATE = Path(tmp.name) / 'charger-cloud'
        cloud.REVIEW = Path(tmp.name) / 'review'
        cloud.load_profiles()
        self.assertEqual(set(cloud.CLOUDS), {'production', 'staging'})
        (cloud.ACTIVE.parent / 'sc-main-tpm').mkdir(parents=True)
        cloud.load_profiles()

    def test_custom_switch_persists_after_prepare(self):
        env = 'sc-lab-123def'
        with patch.object(cloud, 'control'), patch.object(cloud, 'ready'):
            cloud.switch(env + '-software')
        cloud.load_profiles()
        self.assertEqual(cloud.selected(), env + '-software')
        self.assertIn(env + '-tpm', cloud.PROFILES)
        self.assertEqual(cloud.CLOUDS['sc-main'][0], 'sc-main.schoneberg.pionix.net')

    def test_saved_environments_are_scoped(self):
        for name in ('sc-lab-123def-est', 'sc-lab-abcdef.example.com-est'):
            (cloud.ACTIVE.parent / name).mkdir()
        cloud.atomic(cloud.ACTIVE, 'production-tpm')
        cloud.load_profiles()
        self.assertEqual(set(cloud.CLOUDS), {'production', 'staging', 'sc-main', 'sc-lab-123def'})
        with patch.object(cloud, 'control') as service:
            with self.assertRaises(ValueError):
                cloud.switch('sc-lab-abcdef.example.com-est')
            service.assert_not_called()

    def test_state_rename(self):
        cloud.ACTIVE = cloud.ACTIVE.parent.parent / 'pionix-cloud/active'
        cloud.atomic(cloud.OLD_STATE / 'active', 'sc-main-tpm')
        cloud.atomic(cloud.OLD_STATE / 'sc-main-tpm/certs/client.crt', 'existing')
        cloud.migrate_state()
        cloud.migrate_state()
        cloud.load_profiles()
        state = cloud.render(cloud.selected())[1]
        self.assertEqual((state / 'certs/client.crt').read_text(), 'existing')
        self.assertFalse(cloud.OLD_STATE.exists())

    def test_review_name_is_scoped(self):
        name = 'sc-lab-123def'
        self.assertEqual(cloud.review_hosts(name), (
            name + '.schoneberg.pionix.net',
            name + '-mqtt.schoneberg.pionix.net:443',
            name + '-est.schoneberg.pionix.net:443'))
        for invalid in ('sc-other', 'sc-lab-abcdef.example.com', 'sc-lab-12345678', '../bad'):
            with self.assertRaises(ValueError):
                cloud.review_hosts(invalid)

    def test_missing_tpm_never_switches_to_software(self):
        cloud.atomic(cloud.ACTIVE, 'staging-est')
        with patch.object(cloud, 'control') as service, patch.object(cloud, 'Path') as path:
            path.return_value.exists.return_value = False
            with self.assertRaises(RuntimeError):
                cloud.switch('sc-main-tpm')
            service.assert_not_called()
        self.assertEqual(cloud.selected(), 'staging-est')

    def test_isolation(self):
        states = set()
        for name, (env, mode) in cloud.PROFILES.items():
            config, state = cloud.render(name)
            self.assertNotIn(state, states)
            states.add(state)
            cc = config['cloud_connector']
            self.assertEqual(cc['database']['directory'], str(state))
            mqtt = cc['mqtt']['cloud']
            host, broker, est = cloud.CLOUDS[env]
            self.assertEqual(mqtt['address'], broker)
            creds = mqtt['tls']['client_credentials']
            self.assertEqual(creds['directory'], str(state / 'certs'))
            libs = {p['id']: p['config'] for p in cc['plugins']['libraries'] if p['enabled']}
            self.assertEqual(libs['remote-ssh']['relay_identity_key'], str(state / 'remote-ssh/relay_key'))
            if mode != 'est':
                self.assertNotIn('est-enrollment', libs)
                pki = libs['pki-enrollment']
                self.assertEqual(pki['backend_url'], 'https://' + host)
                if mode == 'software':
                    self.assertEqual(pki['trust_tier'], 'software-device')
                    self.assertNotIn('tpm_tcti', pki)
                    self.assertEqual(creds['key'], {'type': 'file', 'file': 'client.key'})
                    continue
                self.assertEqual(pki['trust_tier'], 'tpm-backed-device')
                self.assertEqual(creds['key'], {'type': 'tpm', 'tcti': pki['tpm_tcti']})
            else:
                self.assertNotIn('pki-enrollment', libs)
                self.assertEqual(libs['est-enrollment']['hostname'], est)
                self.assertEqual(creds['key'], {'type': 'file', 'file': 'client.key'})

    def test_upgrade(self):
        self.assertEqual(cloud.selected(), 'production-tpm')
        cloud.atomic(cloud.LEGACY / 'certs/client.crt', 'existing')
        self.assertEqual(cloud.selected(), 'production-est')
        self.assertEqual(cloud.render(cloud.selected())[1], cloud.LEGACY)
        cloud.atomic(cloud.ACTIVE, 'sc-main-tpm')
        self.assertEqual(cloud.selected(), 'sc-main-tpm')

    def test_rollback(self):
        cloud.atomic(cloud.ACTIVE, 'sc-main-tpm')
        with patch.object(cloud, 'control') as service, patch.object(cloud, 'ready', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                cloud.switch('staging-est')
            self.assertEqual(cloud.selected(), 'sc-main-tpm')
            self.assertEqual([c.args[0] for c in service.call_args_list], ['stop', 'start', 'stop', 'start'])
            with self.assertRaises(ValueError):
                cloud.switch('../bad')

    def test_enrollment(self):
        for mode, args in [('software', ['enrollment', 'enroll-otp', '--otp']), ('tpm', ['enrollment', 'enroll-otp', '--otp']), ('est', ['est', 'enroll', '--otp-code'])]:
            name = 'sc-main-' + mode
            cloud.atomic(cloud.ACTIVE, name)
            with patch.object(cloud, 'ready'), patch.object(cloud.subprocess, 'check_output', return_value=b'') as help_text, patch.object(cloud.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    cloud.enroll('staging-' + mode)
                with patch('sys.stdin', io.StringIO('bad')), self.assertRaises(ValueError):
                    cloud.enroll(name)
                run.assert_not_called()
                with patch('sys.stdin', io.StringIO('abcd-1234\n')), self.assertRaises(SystemExit):
                    cloud.enroll(name)
                self.assertEqual(run.call_args.args[0][1:4], args)
                help_text.return_value = b'--otp-stdin'
                with patch('sys.stdin', io.StringIO('abcd-1234\n')), self.assertRaises(SystemExit):
                    cloud.enroll(name)
                self.assertNotIn('abcd-1234', run.call_args.args[0])
                self.assertEqual(run.call_args.args[0][3], '--otp-stdin')
                self.assertEqual(run.call_args.kwargs['input'], b'abcd-1234\n')

    def test_daemon_profile(self):
        name = 'staging-est'
        with patch.object(cloud.subprocess, 'check_output', return_value=json.dumps(
                {'running': True, 'config': cloud.render(name)[0]})):
            cloud.ready(name)

    def test_management_only_on_lab_umwcharger(self):
        with patch.object(cloud, 'UMW_CONFIGS', Path(__file__)):
            for name, (env, _) in cloud.PROFILES.items():
                libs = cloud.render(name)[0]['cloud_connector']['plugins']['libraries']
                caps = next(x for x in libs if x['id'] == 'everest-api')['config']['everest']['capabilities']
                self.assertFalse(caps['yaml_config_editing'])
                for key in ('everest_management_api', 'everest_config_write', 'everest_lifecycle_control',
                            'ocpp_device_model', 'ocpp_device_model_write'):
                    self.assertEqual(caps[key], env != 'production')

    def test_station_uses_tpm_without_otp_or_est(self):
        for name, (_, mode) in cloud.PROFILES.items():
            config, state = cloud.render(name)
            libs = {p['id']: p['config'] for p in config['cloud_connector']['plugins']['libraries']}
            pki = libs.get('pki-enrollment', {})
            if mode != 'station':
                self.assertNotIn('station_url', pki)
                continue
            self.assertNotIn('est-enrollment', libs)
            self.assertEqual(pki['station_url'], 'ws://192.168.60.1:8099/ws')
            self.assertEqual(pki['idevid_cert'], str(state / 'certs/idevid.crt'))
            self.assertEqual(pki['production_run_ca'], str(state / 'certs/run-ca.crt'))
            self.assertNotIn('idevid_key', pki)
            cloud.atomic(cloud.ACTIVE, name)
            with self.assertRaisesRegex(ValueError, 'does not accept an OTP'):
                cloud.enroll(name)
            with patch.object(cloud.subprocess, 'check_output', return_value=json.dumps(
                    {'running': True, 'config': config})):
                cloud.ready(name)

    def test_station_requires_tpm_before_stopping_service(self):
        with patch.object(cloud, 'control') as service, patch.object(cloud, 'Path') as path:
            path.return_value.exists.return_value = False
            with self.assertRaisesRegex(RuntimeError, 'TPM unavailable'):
                cloud.switch('production-station')
            service.assert_not_called()

    def station_fixture(self, current='139-1-scarthgap'):
        name = 'sc-main-station'
        cloud.atomic(cloud.ACTIVE, name)
        cloud.PENDING = cloud.RUN / 'tryboot.txt'
        cloud.IMAGE_VERSION = cloud.RUN / 'version'
        slot = {'class': 'rootfs', 'state': 'booted', 'boot_status': 'good',
                'slot_status': {'bundle': {'version': current}}}
        status = {'compatible': 'uMWCharger', 'slots': [{'rootfs.1': slot}]}
        info = {'version': '140-1-scarthgap', 'compatible': 'uMWCharger', 'hash': 'a' * 64}
        return name, status, info

    def test_station_confirmation_pins_signed_manifest(self):
        name, status, info = self.station_fixture()
        with patch.object(cloud.subprocess, 'check_output', side_effect=[
                json.dumps(status), json.dumps(info)] * 2) as read, patch.object(cloud.subprocess, 'run') as run:
            result = cloud.station_update(name)
            run.assert_not_called()
            self.assertEqual(result['hash'], info['hash'])
            self.assertEqual(read.call_args.args[0], ['rauc', 'info', '--output-format=json', cloud.STATION_BUNDLE])
            cloud.station_update(name, result['hash'])
            self.assertEqual(run.call_args_list[0].args[0], [
                'rauc', 'install', '--require-manifest-hash=' + info['hash'], cloud.STATION_BUNDLE])
            self.assertEqual(run.call_args_list[1].args[0], ['/usr/sbin/tryboot'])

    def test_station_refuses_replay_and_incompatible_updates(self):
        name, status, info = self.station_fixture()
        for change in ({'hash': 'b' * 64}, {'version': '139-1-scarthgap'},
                       {'version': '99-1-scarthgap'}, {'version': '3.0.0'},
                       {'compatible': 'Belaybox'}, {'version': '150-1-wrynose'}):
            with self.subTest(change=change), patch.object(cloud.subprocess, 'check_output',
                    side_effect=[json.dumps(status), json.dumps(info | change)]), patch.object(
                    cloud.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    cloud.station_update(name, info['hash'])
                run.assert_not_called()
        cloud.atomic(cloud.PENDING, 'trial')
        with self.assertRaises(ValueError):
            cloud.station_update(name)
        cloud.atomic(cloud.ACTIVE, 'production-tpm')
        with self.assertRaisesRegex(ValueError, 'Select'):
            cloud.station_update(name)

    def test_station_factory_version_and_install_failure(self):
        name, status, info = self.station_fixture(None)
        cloud.atomic(cloud.IMAGE_VERSION, '2.1.3')
        info['version'] = '2.1.10'
        with patch.object(cloud.subprocess, 'check_output', side_effect=[
                json.dumps(status), json.dumps(info)]), patch.object(cloud.subprocess, 'run',
                side_effect=cloud.subprocess.CalledProcessError(1, 'rauc')) as run:
            with self.assertRaises(cloud.subprocess.CalledProcessError):
                cloud.station_update(name, info['hash'])
            self.assertEqual(run.call_count, 1)

    def test_log_roots_match_shipped_profiles_and_ssh_cwd(self):
        import yaml
        recipes = ROOT.parent / 'recipes-core'
        for is_umw, directory, pattern in (
            (False, 'everest/everest-belaybox', 'config-belaybox-*.yaml'),
            (True, 'pionix-control/files/custom_configs', '[0-9]*.yaml'),
        ):
            marker = Path(__file__)
            missing = cloud.RUN / 'missing'
            with patch.object(cloud, 'UMW_CONFIGS', marker if is_umw else missing), \
                    patch.object(cloud, 'BELAYBOX_CONFIG', missing if is_umw else marker):
                config, _ = cloud.render('staging-software')
            plugins = {p['id']: p['config'] for p in config['cloud_connector']['plugins']['libraries']}
            self.assertEqual(plugins['remote-ssh']['remote_cwd'], '/')
            settings = plugins['everest-api']['everest']
            profiles = list((recipes / directory).glob(pattern))
            self.assertTrue(profiles)
            for path in profiles:
                modules = list(yaml.safe_load(path.read_text())['active_modules'].values())
                manager = next(m['config_module'] for m in modules if m['module'] == 'EvseManager')
                self.assertTrue(manager['session_logging'])
                self.assertEqual(settings['ocpp_session_log_path'], manager['session_logging_path'])
                sniffer = next((m for m in modules if m['module'] == 'PacketSniffer'), None)
                if sniffer:
                    capture = sniffer['config_module']['session_logging_path'] or manager['session_logging_path']
                    self.assertEqual(settings['packet_capture_path'], capture)
                else:
                    self.assertNotIn('packet_capture_path', settings)
