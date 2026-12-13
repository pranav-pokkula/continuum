"""A single local owner of the native runner with durable SQLite history."""
import fcntl
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from contextlib import closing

from .catalog import ROOT
from engine.evidence import verify_bundle


class Busy(Exception):
    pass


class Jobs:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = (self.directory / "workstation.lock").open("a")
        try:
            fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise
        self.db = self.directory / "workstation.sqlite"
        self.guard = threading.RLock()
        self.worker = None
        self.process = None
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, scenario TEXT NOT NULL, status TEXT NOT NULL,
                detail TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL)""")
            db.execute("""UPDATE jobs SET status='interrupted', detail='Workstation stopped before acquisition completed',
                       updated=? WHERE status IN ('running','cancelling')""", (time.time(),))

    def connect(self):
        db = sqlite3.connect(self.db, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def list(self):
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute("SELECT * FROM jobs ORDER BY created DESC")]

    def get(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError("unknown experiment")
        return dict(row)

    def set(self, key, status, detail):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE jobs SET status=?, detail=?, updated=? WHERE id=?",
                       (status, detail[-3000:], time.time(), key))

    def output(self, key):
        self.get(key)
        return self.directory / "runs" / key

    def start(self, sid):
        with self.guard:
            if self.worker and self.worker.is_alive():
                raise Busy("another native acquisition is active")
            key = "run-" + uuid.uuid4().hex
            now = time.time()
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?)",
                           (key, sid, "running", "Checking native environment", now, now))
            self.worker = threading.Thread(target=self._execute, args=(key,), daemon=True)
            self.worker.start()
            return self.get(key)

    def _execute(self, key):
        try:
            with self.guard:
                if self.get(key)["status"] == "cancelling":
                    self.set(key, "cancelled", "Cancelled before launch")
                    return
                self.process = subprocess.Popen(
                    [sys.executable, str(ROOT / "scripts/qnx.py"), "run", "--output", str(self.output(key))],
                    cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                proc = self.process
            with proc.stdout:
                for line in proc.stdout:
                    with self.guard:
                        if self.get(key)["status"] == "running":
                            self.set(key, "running", line.strip())
            code = proc.wait()
            with self.guard:
                if self.get(key)["status"] == "cancelling":
                    self.set(key, "cancelled", "Cancelled; any partial acquisition remains incomplete")
                elif code != 0:
                    self.set(key, "failed", self.get(key)["detail"] or f"Native runner exited {code}")
                elif not verify_bundle(self.output(key))["complete"]:
                    self.set(key, "failed", "Incomplete evidence bundle")
                else:
                    self.set(key, "completed", "Acquisition complete; SHA-256 manifest verified")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.set(key, "failed", str(exc))
        finally:
            with self.guard:
                self.process = None

    def cancel(self, key):
        with self.guard:
            row = self.get(key)
            if row["status"] == "running":
                self.set(key, "cancelling", "Waiting for the current bounded operation to stop")
                if self.process and self.process.poll() is None:
                    self.process.terminate()
            return self.get(key)

    def close(self):
        for row in self.list():
            if row["status"] == "running":
                self.cancel(row["id"])
        if self.worker:
            self.worker.join()
        self.lock.close()
