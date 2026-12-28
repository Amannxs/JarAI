"""Small, atomic progress snapshots for the local worker."""
import json
import os
import time
from pathlib import Path
from threading import Lock

_lock = Lock()
_state = {"events": {}, "approved": {}}


def update(stage, status="started", language=None, **counts):
    destination = os.getenv("JARAI_PROGRESS")
    if not destination:
        return
    path = Path(destination)
    with _lock:
        key = f"{stage}.{status}"
        events = _state["events"]
        events[key] = events.get(key, 0) + 1
        if stage == "review" and status == "passed":
            approved = _state["approved"]
            approved[language] = approved.get(language, 0) + 1
        _state.update(stage=stage, status=status, language=language, updated=time.time(), **counts)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(_state))
        temp.replace(path)
