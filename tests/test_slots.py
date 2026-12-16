import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import yaml

FILES = Path(__file__).resolve().parents[1] / 'meta-belaybox/recipes-core/pionix-control/files'
spec = importlib.util.spec_from_file_location('slots', FILES / 'slots.py')
slots = importlib.util.module_from_spec(spec)
spec.loader.exec_module(slots)


class Migration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ledger = self.root / 'imported.json'
        self.seed = self.root / 'selected.yaml'
        self.seed.write_text('active_modules: {a: {module: A}}')
        self.config = {'configs': [str(self.seed)], 'config_dirs': [str(self.root)]}
        self.api = Mock()
        self.api.list_all_slots.return_value = {'slots': [
            {'slot_id': 0, 'config_file_path': str(self.seed)}]}
        self.api.load_from_yaml.return_value = {'success': True, 'slot_id': 1}

    def migrate(self):
        slots.migrate(self.api, self.config, self.ledger)

    def test_selected_is_seeded_once_and_custom_import_omits_settings(self):
        custom = self.root / 'extra.yaml'
        original = 'settings: {mqtt_server_port: 1883}\nactive_modules: {b: {module: B}}'
        custom.write_text(original)
        self.config['configs'].append(str(custom))
        self.migrate()
        self.migrate()
        self.api.load_from_yaml.assert_called_once()
        raw, description = self.api.load_from_yaml.call_args.args
        self.assertEqual(yaml.safe_load(raw), {'active_modules': {'b': {'module': 'B'}}})
        self.assertEqual(description, slots.PREFIX + str(custom))
        self.assertEqual(custom.read_text(), original)
        self.api.mark_active_slot.assert_not_called()

    def test_recover_after_interruption(self):
        path = self.root / 'custom.yaml'
        path.write_text(self.seed.read_text())
        self.api.list_all_slots.return_value['slots'].append(
            {'slot_id': 4, 'description': slots.PREFIX + str(path)})
        self.migrate()
        self.api.load_from_yaml.assert_not_called()
        self.api.list_all_slots.return_value['slots'].pop()
        self.migrate()
        self.api.load_from_yaml.assert_not_called()

    def test_bad_file_and_rejected_slot_do_not_block_other_imports(self):
        (self.root / 'bad.yaml').write_text('[')
        for name in ('one.yaml', 'two.yaml'):
            (self.root / name).write_text(self.seed.read_text())
        self.api.load_from_yaml.side_effect = [{'success': False}, {'success': True}, {'success': True}]
        with self.assertLogs('slots', level='WARNING'):
            self.migrate()
            self.migrate()
        self.assertEqual(self.api.load_from_yaml.call_count, 3)

    def test_only_select_existing_slot(self):
        self.api.list_all_slots.return_value['slots'].append({'slot_id': 3, 'description': 'Cloud'})
        self.assertFalse(slots.select(self.api, '/etc/old.yaml'))
        self.api.mark_active_slot.assert_not_called()
        self.api.mark_active_slot.return_value = {'result': 'Success'}
        self.assertTrue(slots.select(self.api, 'Slot 3 - Cloud'))
        self.api.mark_active_slot.assert_called_once_with(3)

    def test_user_overrides(self):
        custom = self.root / "custom.yaml"
        custom.write_text("active_modules: {a: {module: A, config_module: {x: 1, y: 2}}}")
        (self.root / "user-config").mkdir()
        (self.root / "user-config" / custom.name).write_text(
            "active_modules: {a: {config_module: {x: 3, y: null}}}")
        self.migrate()
        raw = self.api.load_from_yaml.call_args.args[0]
        self.assertEqual(yaml.safe_load(raw)["active_modules"]["a"]["config_module"], {"x": 3})

    def test_ocpp_bridge(self):
        modules = yaml.safe_load(next((FILES / 'custom_configs').glob('5_*.yaml')).read_text())['active_modules']
        self.assertEqual(modules['ocpp_api']['module'], 'ocpp_consumer_API')
        self.assertNotIn('DeviceModelConfigPath', modules['ocpp']['config_module'])
        for name, impl in [('ocpp', 'ocpp_generic'), ('data_transfer', 'data_transfer')]:
            self.assertEqual(modules['ocpp_api']['connections'][name],
                             [{'module_id': 'ocpp', 'implementation_id': impl}])
