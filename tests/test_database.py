"""Tests for Database."""

import pytest
import tempfile
import os
from src.database import Database


class TestDatabase:
    def test_save_and_retrieve(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            db = Database(db_path)
            
            records = [
                ("2024-01-01T00:00:00", 1234, "test.exe", 50.0, 100.0, 0),
                ("2024-01-01T00:00:30", 1234, "test.exe", 55.0, 105.0, 0),
            ]
            db.save_batch(records)
            
            history = db.get_history(1234, "test.exe")
            assert len(history) == 2
            assert history[0][2] == 50.0  # CPU
            db.close()

    def test_anomaly_filter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            db = Database(db_path)
            
            records = [
                ("2024-01-01T00:00:00", 1234, "test.exe", 50.0, 100.0, 0),
                ("2024-01-01T00:00:30", 1234, "test.exe", 90.0, 100.0, 1),
            ]
            db.save_batch(records)
            
            anomalies = db.get_history(1234, "test.exe", anomaly_only=True)
            assert len(anomalies) == 1
            assert anomalies[0][3] == 1  # anomaly flag
            db.close()