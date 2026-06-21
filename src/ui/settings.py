"""
Settings UI Window.
Allows users to modify constants and theme colors.
"""

import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
from ..settings_manager import SettingsManager


class SettingsWindow:
    def __init__(self, parent, on_save_callback=None):
        self.manager = SettingsManager()
        self.top = tk.Toplevel(parent)
        self.top.title("Settings")
        self.top.geometry("500x600")
        self.top.configure(bg=self.manager.theme["bg"])
        self.top.attributes('-topmost', True)
        self.on_save_callback = on_save_callback

        self._build_ui()

    def _build_ui(self):
        # Header
        tk.Label(
            self.top, text=" APPLICATION SETTINGS",
            bg=self.manager.theme["header_bg"], fg=self.manager.theme["accent"],
            font=(*self.manager.theme["font"], "bold"), anchor="w", padx=15, pady=10
        ).pack(fill=tk.X)

        # Notebook for tabs
        notebook = ttk.Notebook(self.top)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self._build_monitor_tab(notebook)
        self._build_theme_tab(notebook)

        # Footer buttons
        btn_frame = tk.Frame(self.top, bg=self.manager.theme["bg"])
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        tk.Button(
            btn_frame, text="Reset to Defaults", bg="#333", fg=self.manager.theme["fg"],
            command=self._reset_defaults
        ).pack(side=tk.LEFT)
        
        tk.Button(
            btn_frame, text="Save & Close", bg=self.manager.theme["accent"], fg="#000",
            font=(*self.manager.theme["font"], "bold"), command=self._save_and_close
        ).pack(side=tk.RIGHT)

    def _build_monitor_tab(self, notebook):
        frame = tk.Frame(notebook, bg=self.manager.theme["bg"])
        notebook.add(frame, text=" Monitoring ")

        m = self.manager.config.monitor
        
        self._add_entry(frame, "Poll Interval (sec):", "poll_sec", m.poll_sec, 0)
        self._add_entry(frame, "Z-Score Threshold:", "z_thresh", m.z_thresh, 1)
        self._add_entry(frame, "Window Size:", "window", m.window, 2)
        self._add_entry(frame, "Min Samples:", "min_samples", m.min_samples, 3)
        self._add_entry(frame, "Display Limit:", "display_limit", m.display_limit, 4)

    def _build_theme_tab(self, notebook):
        frame = tk.Frame(notebook, bg=self.manager.theme["bg"])
        notebook.add(frame, text=" Theme Colors ")

        colors = ["bg", "fg", "accent", "anomaly", "header_bg", "header_fg"]
        for i, color_key in enumerate(colors):
            self._add_color_picker(frame, color_key.upper(), color_key, i)

    def _add_entry(self, parent, label, key, default_val, row):
        tk.Label(parent, text=label, bg=self.manager.theme["bg"], fg=self.manager.theme["fg"], 
                 font=self.manager.theme["font"], anchor="w").grid(row=row, column=0, sticky="w", pady=5)
        
        var = tk.StringVar(value=str(default_val))
        entry = ttk.Entry(parent, textvariable=var, width=10)
        entry.grid(row=row, column=1, sticky="w", padx=10, pady=5)
        setattr(self, f"var_{key}", var)

    def _add_color_picker(self, parent, label, key, row):
        tk.Label(parent, text=label, bg=self.manager.theme["bg"], fg=self.manager.theme["fg"], 
                 font=self.manager.theme["font"], anchor="w").grid(row=row, column=0, sticky="w", pady=5)
        
        btn = tk.Button(parent, text=self.manager.theme[key], bg=self.manager.theme[key], 
                        fg="white" if key in ["bg", "header_bg"] else "black", width=10,
                        command=lambda k=key: self._pick_color(k, btn))
        btn.grid(row=row, column=1, sticky="w", padx=10, pady=5)

    def _pick_color(self, key, btn):
        color = colorchooser.askcolor(initialcolor=self.manager.theme[key])[1]
        if color:
            self.manager.theme[key] = color
            btn.config(text=color, bg=color)

    def _save_and_close(self):
        # Update config from entries
        try:
            self.manager.config.monitor.poll_sec = int(self.var_poll_sec.get())
            self.manager.config.monitor.z_thresh = float(self.var_z_thresh.get())
            self.manager.config.monitor.window = int(self.var_window.get())
            self.manager.config.monitor.min_samples = int(self.var_min_samples.get())
            self.manager.config.monitor.display_limit = int(self.var_display_limit.get())
            
            self.manager.save()
            if self.on_save_callback:
                self.on_save_callback()
            self.top.destroy()
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numbers.")

    def _reset_defaults(self):
        self.manager.reset_to_defaults()
        self.top.destroy()
        # Reopen to show defaults
        SettingsWindow(self.top.master, self.on_save_callback)