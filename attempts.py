"""Persistent attempts and comparable per-map Human/AI parking times."""

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from math import isfinite
from pathlib import Path


DEFAULT_RECORD_PATH = Path(__file__).with_name('runs') / 'attempts.jsonl'


def comparison_key(scenario, config):
    definition = asdict(scenario.definition)
    definition.pop('category', None)  # Presentation metadata must not invalidate existing best times.
    definition.pop('difficulty', None)
    definition.pop('briefing', None)
    # Authored parking entrance direction is encoded by the bay barrier geometry.
    # Keep legacy comparison keys stable when the convenience field is present.
    definition.pop('parking_entrance_heading', None)
    payload = {'map': definition, 'parking': asdict(scenario.parking) if scenario.parking else None,
               'vehicle': asdict(config)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class AttemptRecords:
    """Append each result once; preserve successful baselines across retries."""

    def __init__(self, path=DEFAULT_RECORD_PATH):
        self.path = Path(path) if path is not None else None
        self.attempts = []
        self._best = {}
        self.error = None
        if self.path and self.path.exists():
            try:
                for line in self.path.read_text().splitlines():
                    try:
                        item = json.loads(line)
                        if (item.get('mode') in ('human', 'ai')
                                and item.get('result') in ('success', 'failure', 'aborted')
                                and isinstance(item.get('driving_seconds'), (float, int))
                                and isinstance(item.get('comparison_key'), str)):
                            self.attempts.append(item)
                            self._index_best(item)
                    except (ValueError, AttributeError):
                        continue  # A truncated last line must not hide earlier results.
            except OSError as error:
                self.error = str(error)

    def latest_success(self, key, mode):
        return next((item for item in reversed(self.attempts)
                     if item['comparison_key'] == key and item['mode'] == mode
                     and item['result'] == 'success'), None)

    def _index_best(self, item):
        seconds = item['driving_seconds']
        if item['result'] != 'success' or not isfinite(seconds) or seconds < 0:
            return
        key = (item['comparison_key'], item['mode'])
        previous = self._best.get(key)
        if previous is None or seconds < previous['driving_seconds']:
            self._best[key] = item

    def best_success(self, key, mode):
        """Fastest matching successful drive across all saved sessions."""
        return self._best.get((key, mode))

    def record(self, scenario, config, mode, result, driving_seconds, planning_seconds,
               algorithm=None):
        item = {
            'recorded_at': datetime.now(timezone.utc).isoformat(),
            'comparison_key': comparison_key(scenario, config),
            'map_id': scenario.definition.id, 'map_name': scenario.definition.name,
            'mode': mode, 'algorithm': algorithm if mode == 'ai' else None,
            'result': result,
            'driving_seconds': round(driving_seconds, 6),
            'planning_seconds': round(planning_seconds, 6),
            'total_seconds': round(driving_seconds + planning_seconds, 6),
            'vehicle': asdict(config), 'scenario': asdict(scenario.definition),
        }
        self.attempts.append(item)
        self._index_best(item)
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open('ab+') as stream:
                    if stream.tell():
                        stream.seek(-1, 2)
                        if stream.read(1) != b'\n':
                            stream.write(b'\n')
                    stream.write((json.dumps(item) + '\n').encode())
                self.error = None
            except OSError as error:
                self.error = str(error)
        return item
