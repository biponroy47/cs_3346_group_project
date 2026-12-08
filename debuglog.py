"""Low-overhead, per-process debug logging for the simulator pipeline."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from threading import Lock
import traceback
import uuid


class RunLogger:
    """Write structured stage events to a unique log file for one app run."""

    def __init__(self, directory=None):
        root = Path(directory) if directory else Path(__file__).with_name("runs") / "logs"
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        self.run_id = f"{stamp}_{uuid.uuid4().hex[:8]}"
        self.path = root / f"run_{self.run_id}.jsonl"
        self._lock = Lock()
        self._logger = logging.getLogger(f"parking.run.{self.run_id}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        handler = logging.FileHandler(self.path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        self._logger.addHandler(handler)
        self._counts = {}
        self._closed = False
        self.event("run.started", log_file=str(self.path), python=sys.version.split()[0])

    def event(self, stage, level=logging.INFO, **fields):
        item = {
            "time": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "stage": stage,
            **fields,
        }
        with self._lock:
            self._logger.log(level, json.dumps(item, default=str, separators=(",", ":")))
            for handler in self._logger.handlers:
                handler.flush()

    def exception(self, stage, error, **fields):
        self.event(stage, logging.ERROR, error=str(error), error_type=type(error).__name__,
                   traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)),
                   **fields)

    def every(self, key, interval, stage, **fields):
        """Record an event every N calls; useful for hot-loop diagnostics."""
        count = self._counts.get(key, 0) + 1
        self._counts[key] = count
        if count == 1 or count % interval == 0:
            self.event(stage, calls=count, **fields)

    def close(self, outcome="stopped"):
        if self._closed:
            return
        self.event("run.finished", outcome=outcome)
        with self._lock:
            for handler in tuple(self._logger.handlers):
                handler.flush()
                handler.close()
                self._logger.removeHandler(handler)
            self._closed = True
