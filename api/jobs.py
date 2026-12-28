"""SQLite-backed queue for free collection runs on a single worker host."""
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
    return con


def submit(key):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT * FROM jobs WHERE request_key=?',(key,)).fetchone()
        if row:return dict(row)
        if c.execute("SELECT 1 FROM jobs WHERE status IN ('queued','running')").fetchone():
            raise RuntimeError('A run is already active')
        identifier=uuid.uuid4().hex
        c.execute('INSERT INTO jobs VALUES (?,?,?,?,?)',(identifier,key,'queued',time.time(),''))
        return dict(c.execute('SELECT * FROM jobs WHERE id=?',(identifier,)).fetchone())


def rows(identifier=None):
    with connect() as c:
        if identifier:
            row=c.execute('SELECT * FROM jobs WHERE id=?',(identifier,)).fetchone()
            return dict(row) if row else None
        return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 100')]


def run_one():
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        job=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if not job:return False
        c.execute("UPDATE jobs SET status='running' WHERE id=?",(job['id'],))
    folder=ROOT/'data'/'job-runs'/job['id']
    folder.mkdir(parents=True,exist_ok=True)
    # Fixed free-mode command. Paid execution will be integrated separately.
    try:
        result=subprocess.run([sys.executable,str(ROOT/'app/pipeline.py'),'--today','--official','--limit','48','--languages','en','hi','mr','hinglish','--output',str(folder)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        manifests=list(folder.glob('*/manifest.json'))
        output=manifests[0].parent.name if len(manifests)==1 else ''
        status='complete' if result.returncode==0 else 'failed'
    except OSError:
        status,output='failed',''
    with connect() as c:c.execute('UPDATE jobs SET status=?,output=? WHERE id=?',(status,output,job['id']))
    return True


def main():
    # An exclusive host lock prevents a second worker from resetting live jobs.
    import fcntl
    DB.parent.mkdir(parents=True,exist_ok=True)
    with open(str(DB)+'.worker.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with connect() as c:c.execute("UPDATE jobs SET status='interrupted' WHERE status='running'")
        while True:
            if not run_one():time.sleep(2)


if __name__=='__main__':main()
