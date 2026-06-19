"""Background monitoring thread."""

import time
import threading
from datetime import datetime
import psutil
from .config import CONFIG
from .database import Database
from .detector import AnomalyDetector, ProcessMetrics


class MonitorThread(threading.Thread):
    def __init__(self, db: Database, ui_queue):
        super().__init__(daemon=True)
        self.db = db
        self.ui_queue = ui_queue
        self.detector = AnomalyDetector(threshold=CONFIG.monitor.z_thresh)
        self.tick = 0
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        for p in psutil.process_iter(['cpu_percent']):
            try:
                p.cpu_percent(interval=None)
            except Exception:
                pass

        while not self._stop_event.is_set():
            snapshot = self._collect_snapshot()
            self.tick += 1
            
            current_anomalies = set()
            if self.tick % CONFIG.monitor.poll_sec == 0:
                current_anomalies = self._analyze_and_save(snapshot)

            self.ui_queue.put({'snapshot': snapshot, 'anomalies': current_anomalies})
            self._stop_event.wait(1)

    def _collect_snapshot(self):
        snapshot = {}
        for p in psutil.process_iter(['pid', 'name', 'memory_info']):
            try:
                info = p.info
                name = info['name'].lower()
                if name in CONFIG.monitor.ignore_procs:
                    continue
                raw_cpu = p.cpu_percent(interval=None)
                cpu = max(0.0, min(100.0, raw_cpu / CONFIG.monitor.num_cores))
                mem = info['memory_info'].rss / 1048576.0
                snapshot[info['pid']] = {
                    'pid': info['pid'],
                    'name': info['name'],
                    'cpu': cpu,
                    'mem': mem
                }
            except Exception:
                continue
        return snapshot

    def _analyze_and_save(self, snapshot):
        ts = datetime.now().isoformat()
        batch = []
        anomalies = set()

        for proc in snapshot.values():
            hist = self.db.get_history(proc['pid'], proc['name'], limit=CONFIG.monitor.window)
            is_anom = False
            
            if len(hist) >= CONFIG.monitor.min_samples:
                current = ProcessMetrics(proc['cpu'], proc['mem'])
                result = self.detector.detect(hist, current)
                if result.is_anomaly:
                    is_anom = True
                    anomalies.add(proc['pid'])

            batch.append((ts, proc['pid'], proc['name'], proc['cpu'], proc['mem'], 1 if is_anom else 0))

        self.db.save_batch(batch)
        return anomalies