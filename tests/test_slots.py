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


class StockProfiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.marker = self.root / 'seeded'
        self.api = Mock()
        self.api.list_all_slots.return_value = {'slots': [
            {'slot_id': 0, 'config_file_path': str(self.root / 'one.yaml')}]}
        self.api.load_from_yaml.return_value = {'success': True}
        for name in ('one.yaml', 'two.yaml', 'three.yaml'):
            (self.root / name).write_text('active_modules: {a: {module: A}}')

    def test_seed_only_once(self):
        slots.seed_profiles(self.api, self.root, self.marker)
        slots.seed_profiles(self.api, self.root, self.marker)
        self.assertEqual(self.api.load_from_yaml.call_count, 2)
        self.api.mark_active_slot.assert_not_called()

    def test_resume_partial_seed(self):
        self.api.list_all_slots.return_value['slots'].append(
            {'slot_id': 2, 'description': 'Stock: two.yaml'})
        self.api.load_from_yaml.return_value = {'success': False}
        with self.assertLogs('slots', level='WARNING'):
            slots.seed_profiles(self.api, self.root, self.marker)
        self.assertFalse(self.marker.exists())
        self.api.load_from_yaml.assert_called_once()
        self.assertEqual(self.api.load_from_yaml.call_args.args[1], 'Stock: three.yaml')

    def test_only_select_existing_slot(self):
        self.api.list_all_slots.return_value['slots'].append({'slot_id': 3, 'description': 'Cloud'})
        self.assertFalse(slots.select(self.api, '/etc/old.yaml'))
        self.api.mark_active_slot.assert_not_called()
        self.api.mark_active_slot.return_value = {'result': 'Success'}
        self.assertTrue(slots.select(self.api, 'Slot 3 - Cloud'))
        self.api.mark_active_slot.assert_called_once_with(3)

    def test_ocpp_bridge(self):
        modules = yaml.safe_load(next((FILES / 'custom_configs').glob('5_*.yaml')).read_text())['active_modules']
        self.assertEqual(modules['ocpp_api']['module'], 'ocpp_consumer_API')
        self.assertNotIn('DeviceModelConfigPath', modules['ocpp']['config_module'])
        for name, impl in [('ocpp', 'ocpp_generic'), ('data_transfer', 'data_transfer')]:
            self.assertEqual(modules['ocpp_api']['connections'][name],
                             [{'module_id': 'ocpp', 'implementation_id': impl}])
