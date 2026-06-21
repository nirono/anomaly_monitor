"""Justification window for anomaly details."""

import math
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from ..config import CONFIG
from ..database import Database
from ..settings_manager import SettingsManager


class JustificationWindow:
    def __init__(self, parent, db: Database, pid, name, ts_iso):
        self.manager = SettingsManager()
        t = self.manager.theme

        self.top = tk.Toplevel(parent)
        self.top.title(f"Justification: {name} @ {ts_iso[11:19]}")
        self.top.geometry("800x550")
        self.top.configure(bg=t["bg"])
        self.top.attributes('-topmost', True)

        tk.Label(
            self.top, text="ANOMALY JUSTIFICATION & RAW DATA",
            bg=t["header_bg"], fg=t["accent"],
            font=(*t["font"], "bold"), anchor="w", padx=15, pady=10
        ).pack(fill=tk.X)

        window = db.get_window_for_ts(pid, name, ts_iso, limit=self.manager.config.monitor.window)
        if not window:
            tk.Label(
                self.top, text="Error: No data found in database.",
                bg=t["bg"], fg=t["anomaly"]
            ).pack(expand=True)
            return

        self._build_stats_section(window)
        self._build_data_table(window)
        self.top.protocol("WM_DELETE_WINDOW", self.top.destroy)

    def _build_stats_section(self, window):
        t = self.manager.theme
        z_thresh = self.manager.config.monitor.z_thresh

        cpus = [r[1] for r in window]
        mems = [r[2] for r in window]
        curr_cpu, curr_mem = cpus[-1], mems[-1]

        m_c, s_c = self._stats(cpus)
        m_m, s_m = self._stats(mems)
        z_c = abs(curr_cpu - m_c) / max(s_c, 1e-6)
        z_m = abs(curr_mem - m_m) / max(s_m, 1e-6)
        z_max = max(z_c, z_m)

        info_frame = tk.Frame(self.top, bg=t["bg"], padx=15, pady=10)
        info_frame.pack(fill=tk.X)

        row = 0

        def add_row(label, val, color=t["fg"]):
            nonlocal row
            tk.Label(
                info_frame, text=label, bg=t["bg"], fg=t["header_fg"],
                font=t["font"], width=14, anchor="w"
            ).grid(row=row, column=0, sticky="w", padx=(0, 10))
            tk.Label(
                info_frame, text=str(val), bg=t["bg"], fg=color,
                font=t["font"], anchor="w"
            ).grid(row=row, column=1, sticky="w")
            row += 1

        add_row("CPU Mean:", f"{m_c:.5f}%")
        add_row("CPU Std:", f"{s_c:.5f}%")
        add_row("CPU Current:", f"{curr_cpu:.5f}%", t["accent"] if z_c > z_thresh else t["fg"])
        add_row("CPU Z-score:", f"{z_c:.5f}", t["anomaly"] if z_c > z_thresh else t["fg"])

        row += 1
        tk.Frame(info_frame, height=1, bg=t["border"]).grid(
            row=row - 1, column=0, columnspan=2, sticky="ew", pady=8
        )

        add_row("RAM Mean:", f"{m_m:.5f} MB")
        add_row("RAM Std:", f"{s_m:.5f} MB")
        add_row("RAM Current:", f"{curr_mem:.5f} MB", t["accent"] if z_m > z_thresh else t["fg"])
        add_row("RAM Z-score:", f"{z_m:.5f}", t["anomaly"] if z_m > z_thresh else t["fg"])

        row += 1
        tk.Frame(info_frame, height=1, bg=t["border"]).grid(
            row=row - 1, column=0, columnspan=2, sticky="ew", pady=8
        )

        trigger_metric = "RAM" if z_m > z_c else "CPU"
        add_row(f"Max Z ({trigger_metric}):", f"{z_max:.5f}", t["anomaly"])
        add_row("Threshold:", f"{z_thresh:.5f}", t["fg"])
        add_row(
            "Result:", "ANOMALY" if z_max > z_thresh else "NORMAL",
            t["anomaly"] if z_max > z_thresh else t["accent"]
        )

        tk.Label(
            self.top,
            text=f"Formula: Z = |Value - Mean| / max(Std, 1e-6)  |  Threshold: {z_thresh}",
            bg=t["bg"], fg="#555555", font=t["font"], anchor="w", padx=15
        ).pack(fill=tk.X, pady="5 10")

        tk.Label(
            self.top,
            text=f"Window Data ({len(window)} points used for calculation):",
            bg=t["bg"], fg=t["header_fg"], font=t["font"], anchor="w", padx=15
        ).pack(fill=tk.X)

    def _build_data_table(self, window):
        t = self.manager.theme
        z_thresh = self.manager.config.monitor.z_thresh

        tree = ttk.Treeview(self.top, columns=("ts", "cpu", "mem"), show="headings")
        tree.heading("ts", text="Timestamp")
        tree.heading("cpu", text="CPU %")
        tree.heading("mem", text="RAM MB")
        tree.column("ts", width=140, anchor="w")
        tree.column("cpu", width=70, anchor="center")
        tree.column("mem", width=80, anchor="center")
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        style = ttk.Style()
        style.configure(
            "Just.Treeview",
            background=t["bg"], foreground=t["fg"],
            fieldbackground=t["bg"], font=t["font"]
        )
        tree.configure(style="Just.Treeview")

        # Only highlight last row if it's actually an anomaly
        cpus = [r[1] for r in window]
        mems = [r[2] for r in window]
        m_c, s_c = self._stats(cpus)
        m_m, s_m = self._stats(mems)
        z_c = abs(cpus[-1] - m_c) / max(s_c, 1e-6)
        z_m = abs(mems[-1] - m_m) / max(s_m, 1e-6)
        is_actual_anomaly = max(z_c, z_m) > z_thresh

        for i, r in enumerate(window):
            ts_fmt = datetime.fromisoformat(r[0]).strftime("%d/%m %H:%M:%S")
            is_last = (i == len(window) - 1)
            tag = "anom_line" if (is_last and is_actual_anomaly) else ""
            tree.insert("", tk.END, values=(ts_fmt, f"{r[1]:.2f}", f"{r[2]:.2f}"), tags=(tag,))

        tree.tag_configure("anom_line", background="#330000", foreground=t["anomaly"])

    @staticmethod
    def _stats(arr):
        if not arr:
            return 0.0, 0.0
        m = sum(arr) / len(arr)
        variance = sum((x - m) ** 2 for x in arr) / len(arr)
        return m, math.sqrt(variance)