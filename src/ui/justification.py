"""Justification window for anomaly details."""

import math
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from ..config import CONFIG, THEME
from ..database import Database


class JustificationWindow:
    def __init__(self, parent, db: Database, pid, name, ts_iso):
        self.top = tk.Toplevel(parent)
        self.top.title(f"Justification: {name} @ {ts_iso[11:19]}")
        self.top.geometry("800x550")
        self.top.configure(bg=THEME["bg"])
        self.top.attributes('-topmost', True)

        tk.Label(self.top, text="ANOMALY JUSTIFICATION & RAW DATA", bg=THEME["header_bg"], fg=THEME["accent"],
                 font=(*THEME["font"], "bold"), anchor="w", padx=15, pady=10).pack(fill=tk.X)

        window = db.get_window_for_ts(pid, name, ts_iso, limit=CONFIG.monitor.window)
        if not window:
            tk.Label(self.top, text="Error: No data found in database.", bg=THEME["bg"], fg=THEME["anomaly"]).pack(expand=True)
            return

        self._build_stats_section(window)
        self._build_data_table(window)
        self.top.protocol("WM_DELETE_WINDOW", self.top.destroy)

    def _build_stats_section(self, window):
        cpus = [r[1] for r in window]
        mems = [r[2] for r in window]
        curr_cpu, curr_mem = cpus[-1], mems[-1]

        m_c, s_c = self._stats(cpus)
        m_m, s_m = self._stats(mems)
        z_c = abs(curr_cpu - m_c) / max(s_c, 1e-6)
        z_m = abs(curr_mem - m_m) / max(s_m, 1e-6)
        z_max = max(z_c, z_m)

        info_frame = tk.Frame(self.top, bg=THEME["bg"], padx=15, pady=10)
        info_frame.pack(fill=tk.X)

        row = 0

        def add_row(label, val, color=THEME["fg"]):
            nonlocal row
            tk.Label(info_frame, text=label, bg=THEME["bg"], fg=THEME["header_fg"],
                     font=THEME["font"], width=14, anchor="w").grid(row=row, column=0, sticky="w", padx=(0, 10))
            tk.Label(info_frame, text=str(val), bg=THEME["bg"], fg=color,
                     font=THEME["font"], anchor="w").grid(row=row, column=1, sticky="w")
            row += 1

        add_row("CPU Mean:", f"{m_c:.5f}%")
        add_row("CPU Std:", f"{s_c:.5f}%")
        add_row("CPU Current:", f"{curr_cpu:.5f}%", THEME["accent"] if z_c > CONFIG.monitor.z_thresh else THEME["fg"])
        add_row("CPU Z-score:", f"{z_c:.5f}", THEME["anomaly"] if z_c > CONFIG.monitor.z_thresh else THEME["fg"])

        row += 1
        tk.Frame(info_frame, height=1, bg=THEME["border"]).grid(row=row - 1, column=0, columnspan=2, sticky="ew", pady=8)

        add_row("RAM Mean:", f"{m_m:.5f} MB")
        add_row("RAM Std:", f"{s_m:.5f} MB")
        add_row("RAM Current:", f"{curr_mem:.5f} MB", THEME["accent"] if z_m > CONFIG.monitor.z_thresh else THEME["fg"])
        add_row("RAM Z-score:", f"{z_m:.5f}", THEME["anomaly"] if z_m > CONFIG.monitor.z_thresh else THEME["fg"])

        row += 1
        tk.Frame(info_frame, height=1, bg=THEME["border"]).grid(row=row - 1, column=0, columnspan=2, sticky="ew", pady=8)

        trigger_metric = "RAM" if z_m > z_c else "CPU"
        add_row(f"Max Z ({trigger_metric}):", f"{z_max:.5f}", THEME["anomaly"])
        add_row("Threshold:", f"{CONFIG.monitor.z_thresh:.5f}", THEME["fg"])
        add_row("Result:", "ANOMALY" if z_max > CONFIG.monitor.z_thresh else "NORMAL",
                THEME["anomaly"] if z_max > CONFIG.monitor.z_thresh else THEME["accent"])

        tk.Label(self.top, text=f"Formula: Z = |Value - Mean| / max(Std, 1e-6)  |  Threshold: {CONFIG.monitor.z_thresh}",
                 bg=THEME["bg"], fg="#555555", font=THEME["font"], anchor="w", padx=15).pack(fill=tk.X, pady="5 10")

        tk.Label(self.top, text=f"Window Data ({len(window)} points used for calculation):",
                 bg=THEME["bg"], fg=THEME["header_fg"], font=THEME["font"], anchor="w", padx=15).pack(fill=tk.X)

    def _build_data_table(self, window):
        tree = ttk.Treeview(self.top, columns=("ts", "cpu", "mem"), show="headings")
        tree.heading("ts", text="Timestamp")
        tree.heading("cpu", text="CPU %")
        tree.heading("mem", text="RAM MB")
        tree.column("ts", width=140, anchor="w")
        tree.column("cpu", width=70, anchor="center")
        tree.column("mem", width=80, anchor="center")
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        style = ttk.Style()
        style.configure("Just.Treeview", background=THEME["bg"], foreground=THEME["fg"], fieldbackground=THEME["bg"], font=THEME["font"])
        tree.configure(style="Just.Treeview")

        for i, r in enumerate(window):
            ts_fmt = datetime.fromisoformat(r[0]).strftime("%d/%m %H:%M:%S")
            is_last = (i == len(window) - 1)
            tag = "anom_line" if is_last else ""
            tree.insert("", tk.END, values=(ts_fmt, f"{r[1]:.2f}", f"{r[2]:.2f}"), tags=(tag,))

        tree.tag_configure("anom_line", background="#330000", foreground=THEME["anomaly"])

    @staticmethod
    def _stats(arr):
        if not arr:
            return 0.0, 0.0
        m = sum(arr) / len(arr)
        variance = sum((x - m) ** 2 for x in arr) / len(arr)
        return m, math.sqrt(variance)