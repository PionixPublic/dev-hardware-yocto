"""Seed packaged uMWCharger profiles through the manager's slot API."""
import json
import logging
from pathlib import Path
from queue import Empty, Full, Queue
import time

import yaml

LOG = logging.getLogger(__name__)
PROFILES = Path('/usr/share/pionix-control/profiles')
SEEDED = Path('/var/lib/everest-config/profiles-seeded')
PREFIX = 'Stock: '
requests = Queue(maxsize=8)


def seed_profiles(api, directory=PROFILES, marker=SEEDED):
    if marker.exists():
        return
    # Slot zero is seeded by the manager. Recognize completed loads after
    # interruption even when the final marker has not been written yet.
    known = set()
    for row in api.list_all_slots()['slots']:
        if row.get('config_file_path'):
            known.add(Path(row['config_file_path']).name)
        description = row.get('description') or ''
        if description.startswith(PREFIX):
            known.add(description[len(PREFIX):])
    complete = True
    for path in sorted(directory.glob('*.yaml')):
        if path.name in known:
            continue
        modules = yaml.safe_load(path.read_text())['active_modules']
        result = api.load_from_yaml(yaml.safe_dump({'active_modules': modules}), PREFIX + path.name)
        if not result.get('success'):
            LOG.warning('Manager rejected profile %s', path.name)
            complete = False
    if complete:
        marker.touch()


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


def serve(publish, restart):
    from .session import Session

    while True:
        try:
            with Session(host='127.0.0.1', port=1883) as session:
                api = session.configuration
                seed_profiles(api)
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
