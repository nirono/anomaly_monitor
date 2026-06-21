"""Configuration and theme using dataclasses."""

from dataclasses import dataclass
import psutil


@dataclass(frozen=False)  # Changed to False to allow runtime updates
class MonitorConfig:
    poll_sec: int = 30
    window: int = 120
    display_limit: int = 120
    z_thresh: float = 2.5
    min_samples: int = 10
    num_cores: int = psutil.cpu_count(logical=True) or 1
    ignore_procs: tuple = ("system idle process", "interrupts", "dpcs")


@dataclass(frozen=False)
class DatabaseConfig:
    file: str = "metrics.db"
    max_records: int = 25000


@dataclass(frozen=False)
class AppConfig:
    monitor: MonitorConfig = None
    database: DatabaseConfig = None

    def __post_init__(self):
        if self.monitor is None:
            self.monitor = MonitorConfig()
        if self.database is None:
            self.database = DatabaseConfig()


CONFIG = AppConfig()

THEME = {
    "bg": "#000000", "fg": "#c9d1d9", "accent": "#00ff9c",
    "anomaly": "#ff0055", "header_bg": "#0a0a0a", "header_fg": "#00ff9c",
    "sel_bg": "#1a1a1a", "grid": "#1f1f1f", "border": "#333333",
    "font": ("Consolas", 10), "input_bg": "#0d0d0d"
}