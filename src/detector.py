"""Anomaly detection using Z-score."""

import math
from typing import List, Tuple
from dataclasses import dataclass


@dataclass
class ProcessMetrics:
    cpu: float
    mem: float


@dataclass
class AnomalyResult:
    is_anomaly: bool
    z_score: float
    trigger_metric: str


class AnomalyDetector:
    def __init__(self, threshold: float = 2.5, epsilon: float = 1e-6):
        self.threshold = threshold
        self.epsilon = epsilon

    def detect(self, history: List[Tuple], current: ProcessMetrics) -> AnomalyResult:
        if not history:
            return AnomalyResult(False, 0.0, "NONE")

        cpus = [h[1] for h in history]
        mems = [h[2] for h in history]
        m_c, s_c = self._stats(cpus)
        m_m, s_m = self._stats(mems)

        z_c = abs(current.cpu - m_c) / max(s_c, self.epsilon)
        z_m = abs(current.mem - m_m) / max(s_m, self.epsilon)
        z_max = max(z_c, z_m)
        trigger = "CPU" if z_c > z_m else "RAM"

        return AnomalyResult(
            is_anomaly=z_max > self.threshold,
            z_score=z_max,
            trigger_metric=trigger
        )

    @staticmethod
    def _stats(arr: List[float]) -> Tuple[float, float]:
        if not arr:
            return 0.0, 0.0
        m = sum(arr) / len(arr)
        variance = sum((x - m) ** 2 for x in arr) / len(arr)
        return m, math.sqrt(variance)