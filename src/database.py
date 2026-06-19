"""Thread-safe SQLite database layer."""

import sqlite3
import threading
from .config import CONFIG


class Database:
    def __init__(self, path=CONFIG.database.file):
        self.path = path
        self.local = threading.local()
        self.lock = threading.Lock()
        self._init()

    def _get_conn(self):
        if not hasattr(self.local, 'conn') or self.local.conn is None:
            conn = sqlite3.connect(self.path, timeout=10)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self.local.conn = conn
        return self.local.conn

    def _init(self):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS metrics
                       (ts TEXT, pid INTEGER, name TEXT, cpu REAL, mem REAL, anomaly INTEGER DEFAULT 0)''')
        try:
            conn.execute("ALTER TABLE metrics ADD COLUMN anomaly INTEGER DEFAULT 0")
            conn.commit()
        except sqlite3.OperationalError:
            pass
        cur.execute('CREATE INDEX IF NOT EXISTS idx_proc_ts ON metrics(pid, name, ts)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_ts ON metrics(ts)')
        conn.commit()

    def save_batch(self, records):
        conn = self._get_conn()
        cur = conn.cursor()
        with self.lock:
            cur.executemany("INSERT INTO metrics VALUES (?,?,?,?,?,?)", records)
            cur.execute(
                "DELETE FROM metrics WHERE ts < "
                "(SELECT ts FROM metrics ORDER BY ts DESC LIMIT 1 OFFSET ?)",
                (CONFIG.database.max_records,)
            )
            conn.commit()

    def get_history(self, pid, name, limit=CONFIG.monitor.display_limit, anomaly_only=False):
        conn = self._get_conn()
        cur = conn.cursor()
        if anomaly_only:
            cur.execute(
                "SELECT ts, cpu, mem, anomaly FROM metrics "
                "WHERE pid=? AND name=? AND anomaly=1 ORDER BY ts DESC LIMIT ?",
                (pid, name, limit)
            )
        else:
            cur.execute(
                "SELECT ts, cpu, mem, anomaly FROM metrics "
                "WHERE pid=? AND name=? ORDER BY ts DESC LIMIT ?",
                (pid, name, limit)
            )
        return cur.fetchall()[::-1]

    def get_window_for_ts(self, pid, name, ts_iso, limit=CONFIG.monitor.window):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT ts, cpu, mem FROM metrics "
            "WHERE pid=? AND name=? AND ts <= ? ORDER BY ts DESC LIMIT ?",
            (pid, name, ts_iso, limit)
        )
        return cur.fetchall()[::-1]

    def close(self):
        if hasattr(self.local, 'conn') and self.local.conn:
            self.local.conn.close()
            self.local.conn = None