"""Tests for AnomalyDetector."""

import pytest
from src.detector import AnomalyDetector, ProcessMetrics


class TestAnomalyDetector:
    def test_normal_metrics(self):
        detector = AnomalyDetector(threshold=2.5)
        history = [(f"ts{i}", 50.0, 100.0) for i in range(20)]
        current = ProcessMetrics(cpu=51.0, mem=101.0)
        result = detector.detect(history, current)
        assert not result.is_anomaly
        assert result.z_score < 2.5

    def test_anomaly_detected(self):
        detector = AnomalyDetector(threshold=2.5)
        history = [(f"ts{i}", 50.0, 100.0) for i in range(20)]
        current = ProcessMetrics(cpu=90.0, mem=100.0)
        result = detector.detect(history, current)
        assert result.is_anomaly
        assert result.trigger_metric == "CPU"
        assert result.z_score > 2.5

    def test_empty_history(self):
        detector = AnomalyDetector()
        current = ProcessMetrics(cpu=50.0, mem=100.0)
        result = detector.detect([], current)
        assert not result.is_anomaly
        assert result.z_score == 0.0

    def test_zero_variance(self):
        detector = AnomalyDetector(threshold=2.5)
        history = [(f"ts{i}", 50.0, 100.0) for i in range(20)]
        current = ProcessMetrics(cpu=51.0, mem=100.0)
        result = detector.detect(history, current)
        assert result.is_anomaly