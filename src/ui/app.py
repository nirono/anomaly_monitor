"""
Main application UI.
Assembles the main window with process list, history, and resource graphs.
"""

import os
import queue
import tkinter as tk
from tkinter import ttk
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from ..config import CONFIG, THEME
from ..database import Database
from ..monitor import MonitorThread
from ..settings_manager import SettingsManager
from .justification import JustificationWindow
from .settings import SettingsWindow


class App:
    """Main application class — orchestrates UI, DB, and background monitor."""

    def __init__(self, root):
        self.root = root
        self.manager = SettingsManager()
        self.root.title("AnomalyMonitor // CONSOLE")
        self.root.geometry("1200x700")
        self.root.configure(bg=self.manager.theme["bg"])
        self._apply_theme()

        self._build_layout()
        self._build_statusbar()

        self.db = Database()
        self.ui_queue = queue.Queue()
        self.current_snapshot = {}
        self.latest_anomalies = set()
        self.sort_col, self.sort_rev = "cpu", True
        self.selected_pid = None
        self.selected_name = None
        self.graph_update_id = None

        self.monitor = MonitorThread(self.db, self.ui_queue)
        self.monitor.start()
        self._poll_queue()

    # ─── LAYOUT ──────────────────────────────────────────
    def _build_layout(self):
        t = self.manager.theme

        self.main_pane = tk.PanedWindow(
            self.root, orient=tk.HORIZONTAL, bg=t["bg"],
            sashwidth=4, sashrelief=tk.FLAT
        )
        self.main_pane.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.left_frame = tk.Frame(self.main_pane, bg=t["bg"])
        self.main_pane.add(self.left_frame, width=700, minsize=450)

        self.right_pane = tk.PanedWindow(
            self.main_pane, orient=tk.VERTICAL, bg=t["bg"],
            sashwidth=4, sashrelief=tk.FLAT
        )
        self.main_pane.add(self.right_pane, width=500, minsize=350)

        self._build_left_pane()
        self._build_right_pane()

    def _build_statusbar(self):
        t = self.manager.theme
        self.statusbar = tk.Label(
            self.root, text="[SYSTEM] Booting...",
            bg=t["bg"], fg=t["accent"],
            font=t["font"], anchor=tk.W, padx=10, pady=4
        )
        self.statusbar.pack(fill=tk.X, padx=5, pady=(0, 5))

    def _build_left_pane(self):
        t = self.manager.theme

        header_frame = tk.Frame(self.left_frame, bg=t["header_bg"])
        header_frame.pack(fill=tk.X)

        tk.Label(
            header_frame, text="> PROCESS LIST",
            bg=t["header_bg"], fg=t["header_fg"],
            font=(*t["font"], "bold"), anchor="w", padx=10, pady=6
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.btn_settings = tk.Button(
            header_frame, text="⚙ Settings", bg=t["header_bg"], fg=t["accent"],
            font=t["font"], relief=tk.FLAT, bd=0, cursor="hand2",
            command=self._open_settings
        )
        self.btn_settings.pack(side=tk.RIGHT, padx=10, pady=6)

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(
            self.left_frame, textvariable=self.search_var,
            font=t["font"], style="Search.TEntry"
        )
        self.search_entry.pack(fill=tk.X, padx=8, pady=(0, 5))
        self.search_entry.insert(0, "Search process...")
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self.search_var.trace_add("write", lambda *args: self._render_tree())

        self.tree = ttk.Treeview(
            self.left_frame,
            columns=("name", "pid", "cpu", "mem", "status"),
            show="headings"
        )
        for col, txt, w in [
            ("name", "PROCESS", 340), ("pid", "PID", 60),
            ("cpu", "CPU %", 80), ("mem", "MEM MB", 90), ("status", "STATUS", 100)
        ]:
            self.tree.heading(col, text=txt)
            self.tree.column(col, width=w, minwidth=50, anchor="center")
        self.tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        for col in ("name", "pid", "cpu", "mem", "status"):
            self.tree.heading(col, command=lambda c=col: self._toggle_sort(c))

    def _build_right_pane(self):
        t = self.manager.theme

        # ── History section ──
        self.hist_frame = tk.Frame(self.right_pane, bg=t["bg"])
        self.right_pane.add(self.hist_frame, height=400, minsize=300)

        tk.Label(
            self.hist_frame, text="> HISTORY & DETAILS",
            bg=t["header_bg"], fg=t["header_fg"],
            font=(*t["font"], "bold"), anchor="w", padx=10, pady=6
        ).pack(fill=tk.X)

        f_frame = tk.Frame(self.hist_frame, bg=t["bg"])
        f_frame.pack(fill=tk.X, padx=8, pady=4)
        self.btn_all = tk.Button(
            f_frame, text="ALL", bg="#222", fg=t["fg"],
            font=t["font"], relief=tk.FLAT, bd=1,
            command=lambda: self.set_hist_filter("all")
        )
        self.btn_all.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        self.btn_anom = tk.Button(
            f_frame, text="ANOMALIES", bg="#222", fg=t["fg"],
            font=t["font"], relief=tk.FLAT, bd=1,
            command=lambda: self.set_hist_filter("anomalies")
        )
        self.btn_anom.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        self.tree_hist = ttk.Treeview(
            self.hist_frame,
            columns=("raw_ts", "time", "cpu", "mem", "is_anomaly"),
            show="headings"
        )
        self.tree_hist.column("raw_ts", width=0, minwidth=0, stretch=False)
        self.tree_hist.heading("time", text="Date/Time")
        self.tree_hist.heading("cpu", text="CPU %")
        self.tree_hist.heading("mem", text="RAM MB")
        self.tree_hist.heading("is_anomaly", text="!")
        self.tree_hist.column("time", width=100, anchor="w")
        self.tree_hist.column("cpu", width=55, anchor="center")
        self.tree_hist.column("mem", width=65, anchor="center")
        self.tree_hist.column("is_anomaly", width=20, anchor="center")
        self.tree_hist.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        self.tree_hist.bind("<Double-1>", self.on_hist_double_click)

        style = ttk.Style()
        style.configure(
            "Side.Treeview",
            background=t["bg"], foreground=t["fg"],
            fieldbackground=t["bg"], font=t["font"], rowheight=22
        )
        style.configure(
            "Side.Treeview.Heading",
            background=t["header_bg"], foreground=t["header_fg"],
            font=(*t["font"], "bold")
        )
        style.map('Side.Treeview', background=[('selected', t["sel_bg"])])
        self.tree_hist.configure(style="Side.Treeview")
        self.tree_hist.tag_configure("anomaly", foreground=t["anomaly"])

        self.hist_filter = "all"

        # ── Graph section ──
        self.graph_frame = tk.Frame(self.right_pane, bg=t["bg"])
        self.right_pane.add(self.graph_frame, height=220, minsize=180)

        g_header = tk.Frame(self.graph_frame, bg=t["bg"])
        g_header.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(
            g_header, text="> RESOURCE GRAPH",
            bg=t["header_bg"], fg=t["header_fg"],
            font=(*t["font"], "bold"), anchor="w", padx=8, pady=4
        ).pack(side=tk.LEFT)

        self.btn_draw_graph = tk.Button(
            g_header, text="SHOW GRAPH", bg="#111", fg=t["accent"],
            font=("Consolas", 9), relief=tk.FLAT, bd=1, cursor="hand2",
            state=tk.DISABLED, command=self._draw_embedded_graph
        )
        self.btn_draw_graph.pack(side=tk.RIGHT)

        self.fig, (self.ax1, self.ax2) = plt.subplots(
            2, 1, figsize=(5.5, 2.2), sharex=True,
            facecolor=t["bg"], dpi=100
        )
        self.fig.subplots_adjust(hspace=0.2, left=0.12, right=0.96, top=0.92, bottom=0.18)

        self.line_cpu, = self.ax1.plot(
            [], [], color=t["accent"], marker='o',
            linestyle='-', markersize=3, alpha=0.8, label='CPU'
        )
        self.line_mem, = self.ax2.plot(
            [], [], color="#ffffff", marker='o',
            linestyle='-', markersize=3, alpha=0.8, label='RAM'
        )

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.graph_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        self._setup_graph_axes()

        self.graph_placeholder = tk.Label(
            self.graph_frame, text="Select process and click 'SHOW GRAPH'",
            bg=t["bg"], fg="#444444", font=("Consolas", 9), anchor="c"
        )
        self.graph_placeholder.place(relx=0.5, rely=0.5, anchor="c")

    # ─── GRAPH ───────────────────────────────────────────
    def _setup_graph_axes(self):
        t = self.manager.theme
        for ax in (self.ax1, self.ax2):
            ax.set_facecolor(t["bg"])
            ax.tick_params(colors=t["fg"], labelsize=8)
            ax.grid(linestyle='-', alpha=0.2, color=t["grid"])
            for s in ['top', 'right', 'bottom', 'left']:
                ax.spines[s].set_color(t["grid"])
            ax.tick_params(axis='x', rotation=90)
        self.ax1.set_ylabel('CPU %', color=t["fg"], fontname="Consolas", fontsize=9)
        self.ax2.set_ylabel('RAM MB', color=t["fg"], fontname="Consolas", fontsize=9)
        self.ax2.set_xlabel('Time', color=t["fg"], fontname="Consolas", fontsize=9)
        self.ax2.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m\n%H:%M'))
        self.ax2.xaxis.set_major_locator(mdates.AutoDateLocator())

    def _draw_embedded_graph(self):
        if not self.selected_pid:
            return

        self.graph_placeholder.place_forget()
        t = self.manager.theme

        rows = self.db.get_history(
            self.selected_pid, self.selected_name,
            limit=self.manager.config.monitor.display_limit
        )
        if not rows:
            return

        times = [datetime.fromisoformat(r[0]) for r in rows]
        cpus = [r[1] for r in rows]
        mems = [r[2] for r in rows]

        self.line_cpu.set_data(times, cpus)
        self.line_mem.set_data(times, mems)

        # Update line colors in case theme changed
        self.line_cpu.set_color(t["accent"])

        self.ax1.relim()
        self.ax1.autoscale_view()
        self.ax2.relim()
        self.ax2.autoscale_view()

        self.ax1.legend(facecolor=t["bg"], labelcolor=t["fg"], loc='upper right', fontsize=8)
        self.ax2.legend(facecolor=t["bg"], labelcolor=t["fg"], loc='upper right', fontsize=8)

        self.canvas.draw_idle()

        if self.graph_update_id:
            self.root.after_cancel(self.graph_update_id)
        self.graph_update_id = self.root.after(35000, self._auto_update_graph)

    def _auto_update_graph(self):
        if self.selected_pid and self.root.winfo_exists():
            self._draw_embedded_graph()

    # ─── THEME ───────────────────────────────────────────
    def _apply_theme(self):
        t = self.manager.theme
        style = ttk.Style()
        style.theme_use('clam')
        style.configure(
            "Treeview",
            background=t["bg"], foreground=t["fg"],
            fieldbackground=t["bg"], font=t["font"], rowheight=24
        )
        style.map('Treeview', background=[('selected', t["sel_bg"])])
        style.configure(
            "Treeview.Heading",
            background=t["header_bg"], foreground=t["header_fg"],
            font=(*t["font"], "bold"), relief=tk.FLAT
        )
        style.configure(
            "Search.TEntry",
            background=t["input_bg"], foreground=t["fg"],
            fieldbackground=t["input_bg"], font=t["font"], padding=5
        )

    def _rebuild_theme(self):
        """
        Recursively updates colors of ALL widgets after theme change.
        This is necessary because Tkinter widgets remember their colors
        from creation time and don't react to dict changes.
        """
        t = self.manager.theme

        # 1. Rebuild ttk styles
        self._apply_theme()

        # 2. Update root window
        self.root.configure(bg=t["bg"])

        # 3. Recursively update all tk widgets
        self._update_widget_colors(self.root)

        # 4. Update matplotlib
        self.fig.set_facecolor(t["bg"])
        self.line_cpu.set_color(t["accent"])
        self._setup_graph_axes()
        self.canvas.draw_idle()

        # 5. Update statusbar and graph placeholder explicitly
        self.statusbar.configure(bg=t["bg"], fg=t["accent"])
        self.graph_placeholder.configure(bg=t["bg"])

        # 6. Update button accents
        self.btn_settings.configure(bg=t["header_bg"], fg=t["accent"])
        self.btn_draw_graph.configure(fg=t["accent"])

        # 7. Update tree tag colors
        self.tree.tag_configure("anomaly", foreground=t["anomaly"])
        self.tree.tag_configure("normal", foreground=t["fg"])
        self.tree_hist.tag_configure("anomaly", foreground=t["anomaly"])

    def _update_widget_colors(self, widget):
        """Recursively walk all child widgets and update their colors."""
        t = self.manager.theme
        widget_class = widget.winfo_class()

        try:
            if widget_class in ('Frame', 'Toplevel'):
                widget.configure(bg=t["bg"])
            elif widget_class == 'Label':
                # Don't touch the graph placeholder's grey color
                current_fg = widget.cget("fg")
                if current_fg in ("#444444", "#555555"):
                    widget.configure(bg=t["bg"])
                else:
                    widget.configure(bg=t["bg"], fg=t["fg"])
            elif widget_class == 'PanedWindow':
                widget.configure(bg=t["bg"])
            elif widget_class == 'Canvas':
                widget.configure(bg=t["bg"], highlightbackground=t["bg"])
        except tk.TclError:
            pass

        for child in widget.winfo_children():
            self._update_widget_colors(child)

    # ─── EVENTS ──────────────────────────────────────────
    def _on_search_focus_in(self, event):
        if self.search_var.get() == "Search process...":
            self.search_var.set("")

    def _on_search_focus_out(self, event):
        if self.search_var.get().strip() == "":
            self.search_var.set("Search process...")
            self._render_tree()

    def on_select(self, event):
        item = self.tree.selection()
        if item:
            vals = self.tree.item(item, 'values')
            try:
                self.selected_pid = int(vals[1])
                self.selected_name = str(vals[0])
                self.btn_draw_graph.config(state=tk.NORMAL)
                self.refresh_history()
            except (ValueError, IndexError, TypeError):
                self.selected_pid = None
                self.selected_name = None
                self.btn_draw_graph.config(state=tk.DISABLED)

    def set_hist_filter(self, mode):
        t = self.manager.theme
        self.hist_filter = mode
        self.btn_all.config(
            bg=t["accent"] if mode == "all" else "#222",
            fg="#000" if mode == "all" else t["fg"]
        )
        self.btn_anom.config(
            bg=t["anomaly"] if mode == "anomalies" else "#222",
            fg="#000" if mode == "anomalies" else t["fg"]
        )
        self.refresh_history()

    def refresh_history(self):
        t = self.manager.theme
        for i in self.tree_hist.get_children():
            self.tree_hist.delete(i)
        if not self.selected_pid:
            return
        rows = self.db.get_history(
            self.selected_pid, self.selected_name,
            limit=self.manager.config.monitor.display_limit,
            anomaly_only=(self.hist_filter == "anomalies")
        )
        for r in reversed(rows):
            ts_fmt = datetime.fromisoformat(r[0]).strftime("%d/%m %H:%M:%S")
            is_anom = r[3]
            tag = "anomaly" if is_anom else ""
            self.tree_hist.insert(
                "", tk.END,
                values=(r[0], ts_fmt, f"{r[1]:.1f}", f"{r[2]:.1f}", "1" if is_anom else ""),
                tags=(tag,)
            )

    def on_hist_double_click(self, event):
        item = self.tree_hist.selection()
        if item and self.selected_pid:
            vals = self.tree_hist.item(item, 'values')
            if len(vals) > 4 and vals[4] == "1":
                try:
                    JustificationWindow(
                        self.root, self.db,
                        self.selected_pid, self.selected_name, vals[0]
                    )
                except Exception as e:
                    print(f"Error opening justification: {e}")

    def _toggle_sort(self, col):
        if self.sort_col == col:
            self.sort_rev = not self.sort_rev
        else:
            self.sort_col = col
            self.sort_rev = col not in ("name", "status")
        self._render_tree()

    # ─── SETTINGS ────────────────────────────────────────
    def _open_settings(self):
        SettingsWindow(self.root, on_save_callback=self._apply_settings)

    def _apply_settings(self):
        """Called after settings are saved. Applies theme and restarts monitor."""
        # 1. Rebuild entire UI theme
        self._rebuild_theme()

        # 2. Restart monitor thread with new poll interval
        if self.monitor.is_alive():
            self.monitor.stop()
            self.monitor.join(timeout=2)

        self.monitor = MonitorThread(self.db, self.ui_queue)
        self.monitor.start()

        self.statusbar.config(text="> Settings applied. Theme & monitor updated.")

    # ─── POLLING & RENDER ────────────────────────────────
    def _poll_queue(self):
        latest_data = None
        while not self.ui_queue.empty():
            try:
                latest_data = self.ui_queue.get_nowait()
            except queue.Empty:
                break

        if latest_data:
            self.current_snapshot = latest_data['snapshot']
            self.latest_anomalies = latest_data['anomalies']

        self._render_tree()
        self.root.after(1000, self._poll_queue)

    def _render_tree(self):
        t = self.manager.theme

        items = list(self.current_snapshot.values())
        query = self.search_var.get().strip().lower()
        if query and query != "search process...":
            items = [p for p in items if query in p['name'].lower()]

        for p in items:
            p['status'] = "[!] ANOMALY" if p['pid'] in self.latest_anomalies else "[OK] NORMAL"

        is_num = self.sort_col in ("pid", "cpu", "mem")
        items.sort(
            key=lambda x: float(x.get(self.sort_col, 0)) if is_num else str(x.get(self.sort_col, "")),
            reverse=self.sort_rev
        )

        current_pids = set(self.tree.get_children())
        new_pids = {str(p['pid']) for p in items}

        to_remove = current_pids - new_pids
        for pid in to_remove:
            self.tree.delete(pid)

        for index, p in enumerate(items):
            pid_str = str(p['pid'])
            tag = "anomaly" if p['pid'] in self.latest_anomalies else "normal"
            values = (p['name'], p['pid'], f"{p['cpu']:.1f}", f"{p['mem']:.1f}", p['status'])

            if pid_str in current_pids:
                current_values = self.tree.item(pid_str, 'values')
                if tuple(current_values) != values:
                    self.tree.item(pid_str, values=values, tags=(tag,))

                current_children = list(self.tree.get_children())
                current_index = current_children.index(pid_str)
                if current_index != index:
                    self.tree.move(pid_str, '', index)
            else:
                self.tree.insert('', index, iid=pid_str, values=values, tags=(tag,))

        db_size = os.path.getsize(
            self.manager.config.database.file
        ) // 1024 if os.path.exists(self.manager.config.database.file) else 0

        poll = self.manager.config.monitor.poll_sec
        self.statusbar.config(
            text=f"> SYS.ONLINE | PROCS: {len(items)} | DB: {db_size} KB | ANALYSIS: {poll}s"
        )

    # ─── LIFECYCLE ───────────────────────────────────────
    def close(self):
        if self.graph_update_id:
            self.root.after_cancel(self.graph_update_id)

        if hasattr(self, 'monitor') and self.monitor.is_alive():
            self.monitor.stop()
            self.monitor.join(timeout=2)

        self.db.close()
        plt.close(self.fig)
        self.root.quit()