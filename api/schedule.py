"""Read-only status of the public JarAI GitHub Actions schedule."""
import json
import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from urllib.request import urlopen

import yaml

IST = timezone(timedelta(hours=5, minutes=30))
WORKFLOW = "daily-newspaper.yml"
REPO = "Amannxs/JarAI"
API = f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/.github/workflows/{WORKFLOW}"
_lock = Lock()
_cached = None
_expiry = 0


def read_status():
    global _cached, _expiry
    with _lock:
        if time.monotonic() >= _expiry:
            try:
                with urlopen(API, timeout=5) as response:
                    workflow = json.load(response)
                with urlopen(RAW, timeout=5) as response:
                    triggers = yaml.load(response, Loader=yaml.BaseLoader)["on"]
                with urlopen(API + "/runs?event=schedule&per_page=1", timeout=5) as response:
                    runs = json.load(response)["workflow_runs"]
                try:
                    with urlopen("https://amannxs.github.io/JarAI/archive.json", timeout=5) as response:
                        dates = json.load(response)
                        workflow["latest"] = max(datetime.strptime(d, "%Y-%m-%d").date() for d in dates)
                except (OSError, ValueError, TypeError):
                    workflow["latest"] = None
                _cached = (workflow, triggers, runs, datetime.now(IST))
            except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
                _cached = None
            _expiry = time.monotonic() + 180
        return _cached


def summary(workflow, triggers, runs, checked, now):
    slots = triggers.get("schedule", [])
    enabled = workflow["state"] == "active" and bool(slots)
    times = []
    for slot in slots:
        minute, hour, *days = slot["cron"].split()
        if days != ["*", "*", "*"] or slot.get("timezone", "UTC") != "UTC":
            raise ValueError("Unsupported schedule")
        local = now.astimezone(timezone.utc).replace(
            hour=int(hour), minute=int(minute), second=0, microsecond=0
        ).astimezone(IST)
        times.append(datetime.combine(now.date(), local.time(), IST))
    times.sort()
    due = times[0] if times else None
    upcoming = None
    if enabled:
        upcoming = next((t for t in times if t > now), due + timedelta(days=1))
    last = None
    today = "No run recorded"
    if runs:
        run = runs[0]
        created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00")).astimezone(IST)
        result = (run["conclusion"] or run["status"]).replace("_", " ").capitalize()
        last = dict(result=result, created=created, id=int(run["id"]))
        if created.date() == now.date():
            today = result
    if today == "No run recorded" and enabled:
        if now < due:
            today = "Scheduled"
        elif datetime.fromisoformat(workflow["created_at"].replace("Z", "+00:00")) > due:
            today = "Created after today’s slot"
        elif upcoming.date() == now.date():
            today = "No run yet · backup pending"
    return dict(enabled=enabled, daily=due, today=today, last=last, checked=checked,
                backup=times[1] if len(times) > 1 else None,
                upcoming=upcoming, latest=workflow.get("latest"))


def schedule_status():
    snapshot = read_status()
    if snapshot:
        try:
            return summary(*snapshot, datetime.now(IST))
        except (KeyError, ValueError, TypeError, AttributeError):
            pass
    return {"enabled": None}
