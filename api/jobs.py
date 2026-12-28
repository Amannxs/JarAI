"""SQLite-backed queue for collection and generation on a single worker host."""
import json
import re
from datetime import datetime, timedelta, timezone
import os
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DB=Path(os.getenv('JARAI_JOBS_DB',ROOT/'data/jobs.sqlite3'))


def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(DB,timeout=10)
    con.row_factory=sqlite3.Row
    con.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, request_key TEXT UNIQUE, status TEXT, created REAL, output TEXT)')
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active ON jobs((1)) WHERE status IN ('queued','running')")
    con.execute("CREATE TABLE IF NOT EXISTS admins(username TEXT PRIMARY KEY, salt BLOB, digest BLOB)")
    con.execute("CREATE TABLE IF NOT EXISTS sessions(digest BLOB PRIMARY KEY, username TEXT, expires REAL)")
    with con:
        con.execute("BEGIN IMMEDIATE")
        if 'mode' not in {r[1] for r in con.execute("PRAGMA table_info(jobs)")}:
            con.execute("ALTER TABLE jobs ADD COLUMN mode TEXT DEFAULT 'collect'")
            con.execute("ALTER TABLE jobs ADD COLUMN max_calls INTEGER DEFAULT 0")
        if 'parent' not in {r[1] for r in con.execute("PRAGMA table_info(jobs)")}:
            con.execute("ALTER TABLE jobs ADD COLUMN parent TEXT")
    return con


def submit(key, mode="collect", max_calls=0, parent=None):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT * FROM jobs WHERE request_key=?',(key,)).fetchone()
        if row:
            if (row["mode"], row["max_calls"], row["parent"]) != (mode, max_calls, parent):
                raise RuntimeError("Request key already used with different options")
            return dict(row)
        if c.execute("SELECT 1 FROM jobs WHERE status IN ('queued','running')").fetchone():
            raise RuntimeError('A run is already active')
        identifier=uuid.uuid4().hex
        c.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)',(identifier,key,'queued',time.time(),'',mode,max_calls,parent))
        return dict(c.execute('SELECT * FROM jobs WHERE id=?',(identifier,)).fetchone())


def rows(identifier=None):
    with connect() as c:
        if identifier:
            row=c.execute('SELECT * FROM jobs WHERE id=?',(identifier,)).fetchone()
            if not row:
                return None
            result = dict(row)
            try:
                result["progress"] = json.loads(progress_path(identifier).read_text())
            except (OSError, ValueError):
                result["progress"] = None
            return result
        return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 100')]


def progress_path(identifier):
    return DB.parent / "progress" / (identifier + ".json")


def run_one(lock_fd=None):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        job=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if not job:return False
        c.execute("UPDATE jobs SET status='running' WHERE id=?",(job['id'],))
    identifier = job["id"]
    root = Path(os.getenv("JARAI_RUNS_DIR", ROOT/"data/runs")).resolve()
    folder = root / identifier
    status, output = "failed", ""
    try:
        progress = progress_path(identifier)
        progress.parent.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, JARAI_PROGRESS=str(progress), JARAI_JOB_ID=identifier)
        env.pop("JARAI_ADMIN_TOKEN", None)
        command = [str(ROOT/"scripts/daily_edition.sh"), "--output", str(root)]
        if job["mode"] in ("generate","retry"):
            if not env.get("ANTHROPIC_API_KEY"):
                progress.write_text(json.dumps({"stage":"configuration","error":"Missing Anthropic key"}))
                raise ValueError("Missing key")
            if job["mode"] == "retry":
                parent = root/job["parent"]/"manifest.json"
                if parent.is_symlink() or parent.parent.is_symlink() or parent.resolve().parent.parent != root:
                    raise ValueError("Invalid recovery path")
                command = [sys.executable, str(ROOT/"app/recover_translations.py"), str(parent)]
            command.extend(["--spend", "--max-calls", str(job["max_calls"])])
        else:
            env.pop("ANTHROPIC_API_KEY", None)
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, pass_fds=() if lock_fd is None else (lock_fd,))
        report = json.loads((folder/"manifest.json").read_text())
        output = identifier
        expected = "complete" if job["mode"] in ("generate","retry") else "collection_complete"
        if result.returncode == 0 and report.get("run_status") == expected:
            status = expected
        elif report.get("run_status") == "incomplete" and not report.get("fatal_error"):
            status = "incomplete"
    except (OSError, ValueError):
        pass
    with connect() as c:c.execute('UPDATE jobs SET status=?,output=? WHERE id=?',(status,output,job['id']))
    return True


IST = timezone(timedelta(hours=5, minutes=30))


def schedule_collection(at, now=None):
    """Queue today's free run once, including after a same-day restart."""
    if not at:
        return None
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at):
        raise ValueError("JARAI_COLLECT_IST must use HH:MM")
    local = (now or datetime.now(IST)).astimezone(IST)
    if local.strftime("%H:%M") < at:
        return None
    try:
        return submit("daily-" + local.date().isoformat())
    except RuntimeError:
        return None  # Retry after the active job finishes.


def main():
    # An exclusive host lock prevents a second worker from resetting live jobs.
    import fcntl
    DB.parent.mkdir(parents=True,exist_ok=True)
    with open(str(DB)+'.worker.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with connect() as c:c.execute("UPDATE jobs SET status='interrupted' WHERE status='running'")
        next_check = 0
        while True:
            if time.monotonic() >= next_check:
                schedule_collection(os.getenv("JARAI_COLLECT_IST"))
                next_check = time.monotonic() + 30
            if not run_one(lock.fileno()):time.sleep(2)


if __name__=='__main__':main()
