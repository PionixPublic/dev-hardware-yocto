"""One-way import of legacy uMWCharger profiles through the manager's slot API."""
import json
import logging
from pathlib import Path
from queue import Empty, Full, Queue
import time

import yaml

LOG = logging.getLogger(__name__)
LEDGER = Path('/var/lib/everest-config/imported.json')
PREFIX = 'Imported: '
requests = Queue(maxsize=8)


def candidates(config):
    files = {Path(p) for p in config.get('configs', [])}
    for directory in config.get('config_dirs', []):
        root = Path(directory)
        for path in root.glob('*'):
            if path.suffix in ('.yaml', '.yml') and not path.is_symlink() and path.is_file():
                files.add(path)
    return sorted({p.resolve() for p in files if p.is_file()})


def merge_patch(base, patch):
    """Match ManagerConfig's JSON Merge Patch for adjacent user-config overrides."""
    if not isinstance(patch, dict):
        return patch
    result = dict(base) if isinstance(base, dict) else {}
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = merge_patch(result.get(key), value)
    return result


def migrate(api, config, ledger=LEDGER):
    # The manager seeded the boot slot from EVEREST_CONFIG. Recognize completed
    # RPCs even if the device lost power before recording the successful import.
    known = set(json.loads(ledger.read_text())) if ledger.exists() else set()
    for row in api.list_all_slots()['slots']:
        if row.get('config_file_path'):
            known.add(str(Path(row['config_file_path']).resolve()))
        description = row.get('description') or ''
        if description.startswith(PREFIX):
            known.add(description[len(PREFIX):])
    for path in candidates(config):
        if str(path) in known:
            continue
        try:
            document = yaml.safe_load(path.read_text())
            override = path.parent / 'user-config' / path.name
            if override.is_file():
                document = merge_patch(document, yaml.safe_load(override.read_text()))
            modules = document['active_modules']
            if not isinstance(modules, dict) or not modules:
                raise ValueError('missing modules')
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
            LOG.warning('Skipping unreadable or invalid configuration %s', path)
            continue
        result = api.load_from_yaml(yaml.safe_dump({'active_modules': modules}), PREFIX + str(path))
        if not result.get('success'):
            LOG.warning('Manager rejected configuration %s', path)
            continue
        known.add(str(path))
    # A cloud rename or deletion must not cause another import on the next boot.
    tmp = ledger.with_suffix('.tmp')
    tmp.write_text(json.dumps(sorted(known)))
    tmp.replace(ledger)


def choices(api):
    labels = {}
    for row in api.list_all_slots()['slots']:
        name = row.get('description') or row.get('config_file_path') or ''
        if name.startswith(PREFIX) or row.get('config_file_path') == name:
            name = Path(name.removeprefix(PREFIX)).name
        labels[f"Slot {row['slot_id']} - {name}"] = row['slot_id']
    return labels


def select(api, label):
    # Never accept a path or a caller-provided integer as a boot target.
    slot = choices(api).get(label)
    if slot is None:
        return False
    result = api.mark_active_slot(slot)
    return result.get('result') == 'Success'


def request(payload=None):
    try:
        requests.put_nowait(payload)
    except Full:
        LOG.warning('Display command queue is full')


def serve(config, publish, restart):
    from .session import Session

    migrated = False
    while True:
        try:
            with Session(host='127.0.0.1', port=1883) as session:
                api = session.configuration
                if not migrated:
                    migrate(api, config)
                    migrated = True
                previous = None
                while True:
                    labels = choices(api)
                    active = api.get_active_slot()['active_slot_id']
                    current = next((k for k, v in labels.items() if v == active), 'unknown')
                    snapshot = (list(labels), current)
                    if snapshot != previous:
                        publish(*snapshot)
                        previous = snapshot
                    try:
                        payload = requests.get(timeout=10)
                    except Empty:
                        continue
                    previous = None
                    if payload is None:
                        continue
                    data = json.loads(payload)
                    if isinstance(data, dict) and select(api, data.get('config_path')):
                        restart()
                        break
                    LOG.warning('Slot selection refused')
        except Exception as exc:
            # EVerest can be starting or restarting. Keep unrelated control
            # commands responsive and never fall back to writing the env file.
            LOG.warning('Management API unavailable (%s)', type(exc).__name__)
        time.sleep(3)
