# ui.py
import os
import sys
import json
import urllib.request
import time
import webbrowser
import subprocess
import copy
from collections import deque
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from utils import BASE_DIR, CONFIG_FILE
from config import cfg, save_config, DEFAULT_CONFIG, ACTION_DESCRIPTIONS, CURRENT_VERSION, GITHUB_REPO, ensure_config_defaults
from game_start import start_game_process
from controller import ControllerMappingWindow
from mouse_curve import MouseCurveWindow
import mapper
import config
import macro

class ScrollableFrame(ttk.Frame):
    def __init__(self, container, width=860, height=700, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        
        self.canvas = tk.Canvas(
            self, 
            borderwidth=0, 
            highlightthickness=0, 
            width=width, 
            height=height, 
            bg="#f8f9fa"
        )
        
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas, style="TFrame")
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas_frame = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        self._bind_mouse_wheel(self)

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_frame, width=event.width)

    def _bind_mouse_wheel(self, widget):
        widget.bind("<MouseWheel>", self._on_mouse_wheel)
        widget.bind("<Button-4>", self._on_mouse_wheel)
        widget.bind("<Button-5>", self._on_mouse_wheel)
        for child in widget.winfo_children():
            self._bind_mouse_wheel(child)

    def _on_mouse_wheel(self, event):
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        mapper.app_instance = self
        self.title("vgamepad Mapping Toolkit")
        self.geometry("1040x920")
        self.configure(bg="#f8f9fa")

        self.status_var = tk.StringVar(value="Ready")
        self.active_config_name_var = tk.StringVar(value=os.path.basename(CONFIG_FILE))
        self.pt_enabled_var = tk.BooleanVar(value=cfg.get("controller_passthrough", {}).get("enabled", False))

        pt_key = cfg.get("hotkeys", {}).get("toggle_passthrough", "f8")
        if pt_key:
            self.bind(f"<{pt_key.upper()}>", lambda e: self.toggle_passthrough_shortcut())

        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.style.configure(".", font=("Segoe UI", 10), background="#f8f9fa", foreground="#212529")
        self.style.configure("TFrame", background="#f8f9fa")
        self.style.configure("TNotebook", background="#f8f9fa", borderwidth=0)
        self.style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=[20, 8], background="#e9ecef", foreground="#495057")
        self.style.map("TNotebook.Tab", background=[("selected", "#ffffff")], foreground=[("selected", "#007bff")])

        self.style.configure("Header.TLabel", font=("Segoe UI", 11, "bold"), foreground="#111111", padding=5)
        self.style.configure("SubHeader.TLabel", font=("Segoe UI", 10, "bold"), foreground="#495057")
        self.style.configure("KeyBind.TLabel", font=("Consolas", 10), background="#ffffff", relief="solid", borderwidth=1, anchor="center")

        self.style.configure("TButton", font=("Segoe UI", 10), padding=[12, 4], background="#e9ecef", foreground="#212529", borderwidth=1)
        self.style.map("TButton", background=[("active", "#dee2e6")])
        self.style.configure("Action.TButton", font=("Segoe UI", 10, "bold"), background="#007bff", foreground="#ffffff")
        self.style.map("Action.TButton", background=[("active", "#0056b3")])

        try:
            if getattr(sys, 'frozen', False):
                icon_path = os.path.join(sys._MEIPASS, "app.ico")
            else:
                icon_path = os.path.join(BASE_DIR, "app.ico")

            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
            elif os.path.exists(os.path.join(BASE_DIR, "app.ico")):
                self.iconbitmap(os.path.join(BASE_DIR, "app.ico"))
        except Exception:
            pass

        self.custom_widgets = []
        self.custom_rows_pool = []
        self.menu_ui_elements = []
        self.default_labels = {}

        self.mouse_profile_var = tk.StringVar(value="soldier")
        self.smooth_var = tk.IntVar(value=cfg.get("mouse", {}).get("smoothing_samples", 1))

        # Ladataan makrot alustuksessa
        macro.load_macros(getattr(config, "current_config_path", CONFIG_FILE))

        self.create_widgets()
        self.rebuild_custom_inputs_ui()
        self.load_mouse_profile_ui()

    def create_widgets(self):
        top_bar = tk.Frame(self, bg="#ffffff", height=60, bd=0, highlightthickness=1, highlightbackground="#dee2e6")
        top_bar.pack(side="top", fill="x")
        top_bar.pack_propagate(False)

        title_lbl = tk.Label(top_bar, text="vgamepad Remapper Toolkit", font=("Segoe UI", 14, "bold"), bg="#ffffff", fg="#212529")
        title_lbl.pack(side="left", padx=20)

        start_btn = ttk.Button(top_bar, text="▶ Start Game", style="Action.TButton", command=self.start_game)
        start_btn.pack(side="right", padx=(10, 20))

        cfg_info_frame = tk.Frame(top_bar, bg="#ffffff")
        cfg_info_frame.pack(side="right", padx=10)

        cfg_title_lbl = tk.Label(cfg_info_frame, text="Config:", font=("Segoe UI", 9, "bold"), bg="#ffffff", fg="#6c757d")
        cfg_title_lbl.pack(side="left", padx=(0, 4))

        cfg_name_lbl = tk.Label(cfg_info_frame, textvariable=self.active_config_name_var, font=("Segoe UI", 9, "bold"), bg="#e9ecef", fg="#007bff", padx=8, pady=2, relief="flat")
        cfg_name_lbl.pack(side="left")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=20, pady=15)

        sf_keys = ScrollableFrame(nb, width=1120, height=740)
        sf_mouse = ScrollableFrame(nb, width=1120, height=740)
        sf_settings = ScrollableFrame(nb, width=1120, height=740)
        sf_macros = ScrollableFrame(nb, width=1120, height=740)

        nb.add(sf_keys, text="⌨️Keyboard Mapping")
        nb.add(sf_mouse, text="🖱️Mouse Input Settings")
        nb.add(sf_settings, text="⚙️Application Settings")
        nb.add(sf_macros, text="🧩Macros")

        self.keys_frame = sf_keys.scrollable_frame
        mouse_frame = sf_mouse.scrollable_frame
        self.settings_frame = sf_settings.scrollable_frame
        macros_frame = sf_macros.scrollable_frame

        self.create_macros_section(macros_frame)

        # === KEYBOARD TAB MOUSE PROFILE SELECTOR ===
        self.keys_profile_frame = ttk.LabelFrame(self.keys_frame, text="Active Context Profile", padding=10)
        self.keys_profile_frame.grid(column=0, row=0, columnspan=7, sticky=tk.W, padx=20, pady=(15, 5))

        self.rb_k_soldier = ttk.Radiobutton(self.keys_profile_frame, text="Soldier", variable=self.mouse_profile_var, value="soldier", command=self.on_mouse_profile_tab_changed)
        self.rb_k_soldier.pack(side="left", padx=5)
        self.rb_k_vehicle = ttk.Radiobutton(self.keys_profile_frame, text="Vehicle", variable=self.mouse_profile_var, value="vehicle", command=self.on_mouse_profile_tab_changed)
        self.rb_k_vehicle.pack(side="left", padx=5)
        self.rb_k_plane = ttk.Radiobutton(self.keys_profile_frame, text="Plane", variable=self.mouse_profile_var, value="plane", command=self.on_mouse_profile_tab_changed)
        self.rb_k_plane.pack(side="left", padx=5)

        main_desc = ttk.Label(self.keys_frame, text="Configure keyboard inputs to emulate controller actions. Press 'Bind' to set a key.", style="SubHeader.TLabel")
        main_desc.grid(column=0, row=1, columnspan=7, sticky=tk.W, pady=(10, 15), padx=20)

        self.keys_frame.grid_columnconfigure(1, weight=0)
        for c in range(4, 7):
            self.keys_frame.grid_columnconfigure(c, weight=1)

        headers = ["Gamepad Target", "Current Binding", "Action", "Clear Action", "Soldier Context", "Vehicle Context"]
        for i, h in enumerate(headers):
            lbl_h = ttk.Label(self.keys_frame, text=h, font=("Segoe UI", 9, "bold"), foreground="#6c757d")
            pad_x = (15, 8) if i == 5 else 8
            lbl_h.grid(column=i, row=2, padx=pad_x, pady=8, sticky=tk.W if i != 1 else tk.EW)
        lbl_aircraft = ttk.Label(self.keys_frame, text="Aircraft Context", font=("Segoe UI", 9, "bold"), foreground="#6c757d")
        lbl_aircraft.grid(column=5, row=2, padx=(152, 8), pady=8, sticky=tk.W)

        self.bind_widgets = {}
        row = 3
        for ps_key, entry in cfg.get("keyboard", {}).items():
            display = entry.get("display", ps_key)
            ttk.Label(self.keys_frame, text=display, font=("Segoe UI", 10, "bold"), width=12).grid(column=0, row=row, padx=(10, 2), pady=6, sticky=tk.W)

            lbl = ttk.Label(self.keys_frame, text=entry.get("bind_key", ""), width=12, style="KeyBind.TLabel", padding=4)
            lbl.grid(column=1, row=row, padx=2, pady=6, sticky=tk.EW)

            btn_bind = ttk.Button(self.keys_frame, text="Bind", width=5, command=lambda t="keyboard", k=ps_key, w=lbl: mapper.start_recording(t, k, w))
            btn_bind.grid(column=2, row=row, padx=2, pady=6)

            btn_clear = ttk.Button(self.keys_frame, text="Clear", width=5, command=lambda t="keyboard", k=ps_key, w=lbl: mapper.clear_binding(t, k, w))
            btn_clear.grid(column=3, row=row, padx=(2, 6), pady=6)

            desc = ACTION_DESCRIPTIONS.get(ps_key, {"soldier": "-", "vehicle": "-", "airplane": "-"})
            ttk.Label(self.keys_frame, text=desc.get("soldier", "-"), foreground="#495057", width=16, anchor="w").grid(column=4, row=row, padx=6, pady=6, sticky=tk.W)
            ttk.Label(self.keys_frame, text=desc.get("vehicle", "-"), foreground="#495057", width=16, anchor="w").grid(column=5, row=row, padx=(15, 6), pady=6, sticky=tk.W)
            ttk.Label(self.keys_frame, text=desc.get("airplane", "-"), foreground="#495057", width=16, anchor="w").grid(column=5, row=row, padx=(152, 6), pady=6, sticky=tk.W)

            self.bind_widgets[ps_key] = lbl
            row += 1

        row = self.create_section_divider(self.keys_frame, row, "Left Analog Stick Emulation")

        self.leftstick_labels = {}
        for dirk in ("up", "down", "left", "right"):
            ttk.Label(self.keys_frame, text=f"Stick {dirk.capitalize()}", font=("Segoe UI", 10), width=15).grid(column=0, row=row, padx=10, pady=5, sticky=tk.W)
            lbl = ttk.Label(self.keys_frame, text=cfg.get("left_stick", {}).get(dirk, ""), width=16, style="KeyBind.TLabel", padding=4)
            lbl.grid(column=1, row=row, padx=10, pady=5, sticky=tk.EW)

            btn_bind = ttk.Button(self.keys_frame, text="Bind", width=6, command=lambda t="leftstick", k=dirk, w=lbl: mapper.start_recording(t, k, w))
            btn_bind.grid(column=2, row=row, padx=(5, 2), pady=5)

            btn_clear = ttk.Button(self.keys_frame, text="Clear", width=6, command=lambda t="leftstick", k=dirk, w=lbl: mapper.clear_binding(t, k, w))
            btn_clear.grid(column=3, row=row, padx=(2, 5), pady=5)

            self.leftstick_labels[dirk] = lbl
            row += 1

        row = self.create_section_divider(self.keys_frame, row, "Right Analog Stick Emulation")

        self.rightstick_labels = {}
        for dirk in ("up", "down", "left", "right"):
            ttk.Label(self.keys_frame, text=f"Right Stick {dirk.capitalize()}", font=("Segoe UI", 10), width=18).grid(column=0, row=row, padx=10, pady=5, sticky=tk.W)
            lbl = ttk.Label(self.keys_frame, text=cfg.get("right_stick", {}).get(dirk, ""), width=16, style="KeyBind.TLabel", padding=4)
            lbl.grid(column=1, row=row, padx=10, pady=5, sticky=tk.EW)

            btn_bind = ttk.Button(self.keys_frame, text="Bind", width=6, command=lambda t="rightstick", k=dirk, w=lbl: mapper.start_recording(t, k, w))
            btn_bind.grid(column=2, row=row, padx=(5, 2), pady=5)

            btn_clear = ttk.Button(self.keys_frame, text="Clear", width=6, command=lambda t="rightstick", k=dirk, w=lbl: mapper.clear_binding(t, k, w))
            btn_clear.grid(column=3, row=row, padx=(2, 5), pady=5)

            self.rightstick_labels[dirk] = lbl
            row += 1

        # STICK LIMITER
        ttk.Label(self.keys_frame, text="Stick Limiter(Walk)", font=("Segoe UI", 10), width=15).grid(column=0, row=row, padx=10, pady=5, sticky=tk.W)

        self.limiter_lbl = ttk.Label(self.keys_frame, text=cfg.get("left_stick_limiter", {}).get("bind_key", "ctrl_l"), width=16, style="KeyBind.TLabel", padding=4)
        self.limiter_lbl.grid(column=1, row=row, padx=10, pady=5, sticky=tk.EW)

        btn_lim_bind = ttk.Button(self.keys_frame, text="Bind", width=6, command=lambda t="limiter", k="bind_key", w=self.limiter_lbl: mapper.start_recording(t, k, w))
        btn_lim_bind.grid(column=2, row=row, padx=(5, 2), pady=5)

        btn_lim_clear = ttk.Button(self.keys_frame, text="Clear", width=6, command=lambda t="limiter", k="bind_key", w=self.limiter_lbl: mapper.clear_binding(t, k, w))
        btn_lim_clear.grid(column=3, row=row, padx=(2, 5), pady=5)

        self.limiter_toggle_var = tk.BooleanVar(value=cfg.get("left_stick_limiter", {}).get("is_toggle", False))
        chk_lim = ttk.Checkbutton(self.keys_frame, text="Toggle Mode", variable=self.limiter_toggle_var, command=self.on_limiter_toggle_changed)
        chk_lim.grid(column=4, row=row, sticky=tk.W, padx=10, pady=5)

        slider_frame = ttk.Frame(self.keys_frame)
        slider_frame.grid(column=5, row=row, padx=10, pady=5, sticky=tk.W)
        
        lbl_rate = ttk.Label(slider_frame, text="Rate: ")
        lbl_rate.pack(side="left")

        self.limiter_val_var = tk.DoubleVar(value=cfg.get("left_stick_limiter", {}).get("value", 0.55))
        sld_lim = ttk.Scale(slider_frame, from_=0.1, to=1.0, variable=self.limiter_val_var, orient=tk.HORIZONTAL, length=120, command=lambda e: self.on_limiter_val_changed())
        sld_lim.pack(side="left", padx=5)

        self.limiter_val_lbl = ttk.Label(slider_frame, text=f"{self.limiter_val_var.get():.2f}", font=("Consolas", 10))
        self.limiter_val_lbl.pack(side="left", padx=5)

        lbl_rate_def = ttk.Label(slider_frame, text=f"({DEFAULT_CONFIG['left_stick_limiter']['value']})", foreground="#6c757d")
        lbl_rate_def.pack(side="left", padx=(0, 5))

        row += 1

        self.run_disables_limiter_var = tk.BooleanVar(value=cfg.get("left_stick_limiter", {}).get("disable_on_run", True))

        def on_run_disable_toggle():
            cfg["left_stick_limiter"]["disable_on_run"] = self.run_disables_limiter_var.get()
            save_config(cfg)

        chk_run_disable = ttk.Checkbutton(
            self.keys_frame,
            text="Run input (L3) turns off Toggle",
            variable=self.run_disables_limiter_var,
            command=on_run_disable_toggle
        )
        chk_run_disable.grid(column=4, row=row, columnspan=2, padx=10, pady=(0, 5), sticky=tk.W)

        row += 1
        
        btn_reset_kb = ttk.Button(self.keys_frame, text="Reset Keyboard Defaults", command=self.reset_keyboard_defaults)
        btn_reset_kb.grid(column=0, row=row, columnspan=2, padx=10, pady=15, sticky=tk.W)
        row += 1

        self.custom_sep = ttk.Separator(self.keys_frame, orient=tk.HORIZONTAL)
        self.custom_title_lbl = ttk.Label(self.keys_frame, text="Custom Keys", style="Header.TLabel")
        self.custom_start_row = row + 2

        self.menu_labels = {}

        # === MOUSE TAB ===
        ttk.Label(mouse_frame, text="Fine-tune Emulated Right Stick Sensitivity and Curves", style="SubHeader.TLabel").grid(column=0, row=0, columnspan=3, sticky=tk.W, pady=(15, 15), padx=20)

        self.mouse_profile_frame = ttk.LabelFrame(mouse_frame, text="Mouse Profiles", padding=10)
        self.mouse_profile_frame.grid(column=0, row=1, columnspan=3, sticky=tk.W, padx=20, pady=5)

        self.rb_m_soldier = ttk.Radiobutton(self.mouse_profile_frame, text="Soldier", variable=self.mouse_profile_var, value="soldier", command=self.on_mouse_profile_tab_changed)
        self.rb_m_soldier.pack(side="left", padx=5)
        self.rb_m_vehicle = ttk.Radiobutton(self.mouse_profile_frame, text="Vehicle", variable=self.mouse_profile_var, value="vehicle", command=self.on_mouse_profile_tab_changed)
        self.rb_m_vehicle.pack(side="left", padx=5)
        self.rb_m_plane = ttk.Radiobutton(self.mouse_profile_frame, text="Plane", variable=self.mouse_profile_var, value="plane", command=self.on_mouse_profile_tab_changed)
        self.rb_m_plane.pack(side="left", padx=5)

        if not cfg.get("profiles_enabled", False):
            self.rb_m_vehicle.state(["disabled"])
            self.rb_m_plane.state(["disabled"])
            self.rb_k_vehicle.state(["disabled"])
            self.rb_k_plane.state(["disabled"])

        def create_entry(parent, var, row_idx):
            ent = ttk.Entry(parent, textvariable=var, width=8)
            ent.grid(column=2, row=row_idx, padx=10, pady=8, sticky=tk.W)
            ent.bind("<KeyRelease>", lambda e: self.update_mouse_config(from_entry=True))
            return ent

        def create_label(parent, main_text, row_idx):
            ttk.Label(parent, text=f"{main_text}:").grid(column=0, row=row_idx, padx=20, pady=8, sticky=tk.W)

        def create_default_label(parent, key, row_idx):
            lbl = ttk.Label(parent, text="", foreground="#6c757d")
            lbl.grid(column=4, row=row_idx, padx=(0, 10), pady=8, sticky=tk.W)
            self.default_labels[key] = lbl
            return lbl

        create_label(mouse_frame, "Sensitivity X", 2)
        self.sens_x_var = tk.DoubleVar(value=cfg["mouse"]["sensitivity_x"])
        self.sens_x_scale = ttk.Scale(mouse_frame, from_=0.1, to=10.0, variable=self.sens_x_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.sens_x_scale.grid(column=1, row=2, padx=10, pady=8, sticky=tk.W)
        self.sens_x_ent = create_entry(mouse_frame, self.sens_x_var, 2)
        create_default_label(mouse_frame, "sensitivity_x", 2)

        create_label(mouse_frame, "Sensitivity Y", 3)
        self.sens_y_var = tk.DoubleVar(value=cfg["mouse"]["sensitivity_y"])
        self.sens_y_scale = ttk.Scale(mouse_frame, from_=0.1, to=10.0, variable=self.sens_y_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.sens_y_scale.grid(column=1, row=3, padx=10, pady=8, sticky=tk.W)
        self.sens_y_ent = create_entry(mouse_frame, self.sens_y_var, 3)
        create_default_label(mouse_frame, "sensitivity_y", 3)

        create_label(mouse_frame, "Deadzone X", 4)
        self.dead_x_var = tk.DoubleVar(value=cfg["mouse"]["deadzone_x"])
        self.dead_x_scale = ttk.Scale(mouse_frame, from_=0.0, to=0.5, variable=self.dead_x_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.dead_x_scale.grid(column=1, row=4, padx=10, pady=8, sticky=tk.W)
        self.dead_x_ent = create_entry(mouse_frame, self.dead_x_var, 4)
        create_default_label(mouse_frame, "deadzone_x", 4)

        create_label(mouse_frame, "Deadzone Y", 5)
        self.dead_y_var = tk.DoubleVar(value=cfg["mouse"]["deadzone_y"])
        self.dead_y_scale = ttk.Scale(mouse_frame, from_=0.0, to=0.5, variable=self.dead_y_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.dead_y_scale.grid(column=1, row=5, padx=10, pady=8, sticky=tk.W)
        self.dead_y_ent = create_entry(mouse_frame, self.dead_y_var, 5)
        create_default_label(mouse_frame, "deadzone_y", 5)

        create_label(mouse_frame, "Anti-Deadzone X", 6)
        self.adz_x_var = tk.DoubleVar(value=cfg["mouse"].get("anti_deadzone_x", 0.25))
        self.adz_x_scale = ttk.Scale(mouse_frame, from_=0.0, to=1.0, variable=self.adz_x_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.adz_x_scale.grid(column=1, row=6, padx=10, pady=8, sticky=tk.W)
        self.adz_x_ent = create_entry(mouse_frame, self.adz_x_var, 6)
        create_default_label(mouse_frame, "anti_deadzone_x", 6)

        create_label(mouse_frame, "Anti-Deadzone Y", 7)
        self.adz_y_var = tk.DoubleVar(value=cfg["mouse"].get("anti_deadzone_y", 0.25))
        self.adz_y_scale = ttk.Scale(mouse_frame, from_=0.0, to=1.0, variable=self.adz_y_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.adz_y_scale.grid(column=1, row=7, padx=10, pady=8, sticky=tk.W)
        self.adz_y_ent = create_entry(mouse_frame, self.adz_y_var, 7)
        create_default_label(mouse_frame, "anti_deadzone_y", 7)

        create_label(mouse_frame, "Linearity X (Gamma)", 8)
        self.gamma_x_var = tk.DoubleVar(value=cfg["mouse"].get("linearity_x", 1.0))
        self.gamma_x_scale = ttk.Scale(mouse_frame, from_=0.1, to=2.0, variable=self.gamma_x_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.gamma_x_scale.grid(column=1, row=8, padx=10, pady=8, sticky=tk.W)
        self.gamma_x_ent = create_entry(mouse_frame, self.gamma_x_var, 8)
        create_default_label(mouse_frame, "linearity_x", 8)

        create_label(mouse_frame, "Linearity Y (Gamma)", 9)
        self.gamma_y_var = tk.DoubleVar(value=cfg["mouse"].get("linearity_y", 1.0))
        self.gamma_y_scale = ttk.Scale(mouse_frame, from_=0.1, to=2.0, variable=self.gamma_y_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.gamma_y_scale.grid(column=1, row=9, padx=10, pady=8, sticky=tk.W)
        self.gamma_y_ent = create_entry(mouse_frame, self.gamma_y_var, 9)
        create_default_label(mouse_frame, "linearity_y", 9)

        self.invert_y_var = tk.BooleanVar(value=cfg["mouse"]["invert_y"])
        self.invert_y_chk = ttk.Checkbutton(mouse_frame, text="Invert Y Axis", variable=self.invert_y_var, command=self.update_mouse_config)
        self.invert_y_chk.grid(column=0, row=10, columnspan=2, padx=20, pady=8, sticky=tk.W)

        create_label(mouse_frame, "Pixel to Unit Factor", 11)
        self.pt_unit_var = tk.DoubleVar(value=cfg["mouse"].get("pixel_to_unit", 100.0))
        self.pt_unit_scale = ttk.Scale(mouse_frame, from_=5.0, to=100.0, variable=self.pt_unit_var, orient=tk.HORIZONTAL, length=200, command=lambda e: self.update_mouse_config())
        self.pt_unit_scale.grid(column=1, row=11, padx=10, pady=8, sticky=tk.W)
        self.pt_unit_ent = create_entry(mouse_frame, self.pt_unit_var, 11)
        create_default_label(mouse_frame, "pixel_to_unit", 11)
        
        ttk.Label(mouse_frame, text="Update Rate (Hz):").grid(row=13, column=0, sticky="w", padx=20, pady=8)
        
        hz_var = tk.IntVar(value=cfg.get("update_rate_hz", 120))
        hz_dropdown = ttk.Combobox(mouse_frame, textvariable=hz_var, values=[30, 60, 100, 120], width=10, state="readonly")
        hz_dropdown.grid(row=13, column=1, sticky="w", padx=10, pady=8)
        
        def on_hz_change(event):
            cfg["update_rate_hz"] = int(hz_var.get())
            save_config(cfg)
        
        hz_dropdown.bind("<<ComboboxSelected>>", on_hz_change)
        
        mouse_btn_frame = ttk.Frame(mouse_frame)
        mouse_btn_frame.grid(column=0, row=12, columnspan=3, padx=20, pady=15, sticky=tk.W)

        btn_reset_mouse = ttk.Button(mouse_btn_frame, text="Reset Mouse Defaults", command=self.reset_mouse_defaults)
        btn_reset_mouse.pack(side="left", padx=(0, 10))

        btn_graph = ttk.Button(mouse_btn_frame, text="📈 Linear Graph", command=self.open_mouse_curve_window)
        btn_graph.pack(side="left")

        # --- APPLICATION SETTINGS TAB ---
        ttk.Label(self.settings_frame, text="System Hotkeys & Global Emulation State", style="SubHeader.TLabel").grid(column=0, row=0, columnspan=3, sticky=tk.W, pady=(15, 10), padx=20)

        self.emulation_enabled_var = tk.BooleanVar(value=cfg.get("emulation_enabled", True))
        chk_master = ttk.Checkbutton(self.settings_frame, text="Master Emulation Active (Uncheck to suspend all background inputs completely)", variable=self.emulation_enabled_var, command=self.on_master_toggle_changed)
        chk_master.grid(column=0, row=1, columnspan=3, padx=20, pady=5, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Toggle Mouse Lock Hotkey:").grid(column=0, row=2, padx=20, pady=6, sticky=tk.W)
        self.hk_lock_lbl = ttk.Label(self.settings_frame, text=cfg.get("hotkeys", {}).get("toggle_lock", "f5"), width=12, style="KeyBind.TLabel", padding=4)
        self.hk_lock_lbl.grid(column=1, row=2, padx=10, pady=6, sticky=tk.W)
        btn_hl = ttk.Button(self.settings_frame, text="Bind", width=6, command=lambda t="hotkey_lock", k="toggle_lock", w=self.hk_lock_lbl: mapper.start_recording(t, k, w))
        btn_hl.grid(column=2, row=2, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Toggle Emulation Hotkey:").grid(column=0, row=3, padx=20, pady=6, sticky=tk.W)
        self.hk_emu_lbl = ttk.Label(self.settings_frame, text=cfg.get("hotkeys", {}).get("toggle_emulation", "f6"), width=12, style="KeyBind.TLabel", padding=4)
        self.hk_emu_lbl.grid(column=1, row=3, padx=10, pady=6, sticky=tk.W)
        btn_he = ttk.Button(self.settings_frame, text="Bind", width=6, command=lambda t="hotkey_emu", k="toggle_emulation", w=self.hk_emu_lbl: mapper.start_recording(t, k, w))
        btn_he.grid(column=2, row=3, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Custom Macro Row Allocation Count (0-20):").grid(column=0, row=4, padx=20, pady=12, sticky=tk.W)
        self.custom_count_var = tk.IntVar(value=cfg.get("custom_count", 4))
        sp_cc = tk.Spinbox(self.settings_frame, from_=0, to=20, textvariable=self.custom_count_var, width=6, command=self.on_custom_count_changed)
        sp_cc.grid(column=1, row=4, padx=10, pady=12, sticky=tk.W)
        sp_cc.bind("<KeyRelease>", lambda e: self.on_custom_count_changed())

        ttk.Label(self.settings_frame, text="Hardware Controller Mixed Passthrough (Direct input injection coexistence)", style="SubHeader.TLabel").grid(column=0, row=5, columnspan=3, sticky=tk.W, pady=(15, 10), padx=20)

        pt_frame = ttk.Frame(self.settings_frame)
        pt_frame.grid(column=0, row=6, columnspan=3, padx=20, pady=8, sticky=tk.W)

        btn_open_controller_window = ttk.Button(
            pt_frame, 
            text="⚙️ Configure Controller Passthrough & Bindings", 
            command=self.open_controller_mapping_window
        )
        btn_open_controller_window.pack(side="left", padx=(0, 10))

        chk_pt = ttk.Checkbutton(
            pt_frame, 
            text="Enable Passthrough", 
            variable=self.pt_enabled_var, 
            command=self.on_passthrough_toggled
        )
        chk_pt.pack(side="left")

        ttk.Label(self.settings_frame, text="Toggle Passthrough Hotkey:").grid(column=0, row=7, padx=20, pady=6, sticky=tk.W)
        
        pt_hotkey = cfg.get("hotkeys", {}).get("toggle_passthrough", "f8")
        self.hk_passthrough_lbl = ttk.Label(self.settings_frame, text=pt_hotkey, width=12, style="KeyBind.TLabel", padding=4)
        self.hk_passthrough_lbl.grid(column=1, row=7, padx=10, pady=6, sticky=tk.W)
        
        btn_pt_hk = ttk.Button(
            self.settings_frame, 
            text="Bind", 
            width=6, 
            command=lambda t="hotkey_passthrough", k="toggle_passthrough", w=self.hk_passthrough_lbl: mapper.start_recording(t, k, w)
        )
        btn_pt_hk.grid(column=2, row=7, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Target Software / Environment Settings", style="SubHeader.TLabel").grid(column=0, row=8, columnspan=3, sticky=tk.W, pady=(20, 10), padx=20)

        ttk.Label(self.settings_frame, text="Game Executable Path:").grid(column=0, row=9, padx=20, pady=6, sticky=tk.W)
        self.exec_path_var = tk.StringVar(value=cfg.get("game_settings", {}).get("executable_path", ""))
        exec_entry = ttk.Entry(self.settings_frame, textvariable=self.exec_path_var, width=45)
        exec_entry.grid(column=1, row=9, padx=10, pady=6, sticky=tk.W)
        exec_entry.bind("<KeyRelease>", lambda e: self.save_game_settings())

        btn_browse = ttk.Button(self.settings_frame, text="Browse...", command=self.browse_executable)
        btn_browse.grid(column=2, row=9, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Launch Arguments:").grid(column=0, row=10, padx=20, pady=6, sticky=tk.W)
        self.exec_args_var = tk.StringVar(value=cfg.get("game_settings", {}).get("arguments", ""))
        args_entry = ttk.Entry(self.settings_frame, textvariable=self.exec_args_var, width=45)
        args_entry.grid(column=1, row=10, padx=10, pady=6, sticky=tk.W)
        args_entry.bind("<KeyRelease>", lambda e: self.save_game_settings())

        ttk.Label(self.settings_frame, text="Context Profiles Settings", style="SubHeader.TLabel").grid(column=0, row=11, columnspan=3, sticky=tk.W, pady=(20, 10), padx=20)
        self.profiles_enabled_var = tk.BooleanVar(value=cfg.get("profiles_enabled", False))
        chk_prof = ttk.Checkbutton(self.settings_frame, text="Enable Context Profiles (Soldier / Vehicle / Plane)", variable=self.profiles_enabled_var, command=self.on_profiles_toggled)
        chk_prof.grid(column=0, row=12, columnspan=3, padx=20, pady=5, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Soldier Profile Key:").grid(column=0, row=13, padx=20, pady=6, sticky=tk.W)
        self.soldier_key_lbl = ttk.Label(self.settings_frame, text=cfg.get("soldier_key", "z"), width=12, style="KeyBind.TLabel", padding=4)
        self.soldier_key_lbl.grid(column=1, row=13, padx=10, pady=6, sticky=tk.W)
        btn_sk = ttk.Button(self.settings_frame, text="Bind", width=6, command=lambda t="soldier_bind", k="soldier_key", w=self.soldier_key_lbl: mapper.start_recording(t, k, w))
        btn_sk.grid(column=2, row=13, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Vehicle Profile Key:").grid(column=0, row=14, padx=20, pady=6, sticky=tk.W)
        self.vehicle_key_lbl = ttk.Label(self.settings_frame, text=cfg.get("vehicle_key", "x"), width=12, style="KeyBind.TLabel", padding=4)
        self.vehicle_key_lbl.grid(column=1, row=14, padx=10, pady=6, sticky=tk.W)
        btn_vk = ttk.Button(self.settings_frame, text="Bind", width=6, command=lambda t="vehicle_bind", k="vehicle_key", w=self.vehicle_key_lbl: mapper.start_recording(t, k, w))
        btn_vk.grid(column=2, row=14, padx=5, pady=6, sticky=tk.W)

        ttk.Label(self.settings_frame, text="Plane Profile Key:").grid(column=0, row=15, padx=20, pady=6, sticky=tk.W)
        self.plane_key_lbl = ttk.Label(self.settings_frame, text=cfg.get("plane_key", "v"), width=12, style="KeyBind.TLabel", padding=4)
        self.plane_key_lbl.grid(column=1, row=15, padx=10, pady=6, sticky=tk.W)
        btn_pk = ttk.Button(self.settings_frame, text="Bind", width=6, command=lambda t="plane_bind", k="plane_key", w=self.plane_key_lbl: mapper.start_recording(t, k, w))
        btn_pk.grid(column=2, row=15, padx=5, pady=6, sticky=tk.W)

        self.disable_autosave_var = tk.BooleanVar(value=cfg.get("disable_autosave", False))
        chk_autosave = ttk.Checkbutton(
            self.settings_frame,
            text="Disable Autosave",
            variable=self.disable_autosave_var,
            command=self.on_disable_autosave_toggled
        )
        chk_autosave.grid(column=0, row=16, columnspan=3, padx=20, pady=(15, 5), sticky=tk.W)

        cfg_btn_frame = ttk.Frame(self.settings_frame)
        cfg_btn_frame.grid(column=0, row=17, columnspan=3, padx=20, pady=15, sticky=tk.EW)

        ttk.Button(cfg_btn_frame, text="Save Config File", command=self.save_config_file).pack(side="left", padx=5)
        ttk.Button(cfg_btn_frame, text="Load Config File", command=self.load_config_file).pack(side="left", padx=5)
        ttk.Button(cfg_btn_frame, text="Add new Config", command=self.add_new_config_file).pack(side="left", padx=5)
        ttk.Button(cfg_btn_frame, text="Check for Updates", command=lambda: self.check_update(silent=False)).pack(side="left", padx=5)

        self.version_lbl = ttk.Label(cfg_btn_frame, text=f"Active Local Software Version: {CURRENT_VERSION}", foreground="#6c757d")
        self.version_lbl.pack(side="right", padx=5)

    def create_macros_section(self, parent):
        """Luo Macros-välilehden sisällön."""
        macro_frame = ttk.LabelFrame(parent, text="Macros Management", padding=15)
        macro_frame.pack(fill="both", expand=True, padx=20, pady=20)

        top_btn_frame = ttk.Frame(macro_frame)
        top_btn_frame.pack(anchor="w", fill="x", padx=5, pady=5)

        btn_add = ttk.Button(top_btn_frame, text="Add Macro", command=self.open_add_macro_dialog)
        btn_add.pack(side="left", padx=(0, 15))

        self.interrupt_global_var = tk.BooleanVar(value=cfg.get("macro_interrupt_previous", False))
        chk_global_interrupt = ttk.Checkbutton(
            top_btn_frame, 
            text="Interrupt previous macro", 
            variable=self.interrupt_global_var, 
            command=self.on_global_interrupt_changed
        )
        chk_global_interrupt.pack(side="left")

        # Taulukko makroille (Nimi, Bind Key, Actions Count)
        columns = ("name", "bind", "actions")
        self.macro_tree = ttk.Treeview(macro_frame, columns=columns, show="headings", height=8)
        self.macro_tree.heading("name", text="Macro Name")
        self.macro_tree.heading("bind", text="Bind Key")
        self.macro_tree.heading("actions", text="Actions Count")
        
        self.macro_tree.column("name", width=200)
        self.macro_tree.column("bind", width=150)
        self.macro_tree.column("actions", width=120)
        self.macro_tree.pack(fill="both", expand=True, padx=5, pady=5)

        # Hallintapainikkeet taulukon alapuolella
        btn_action_frame = ttk.Frame(macro_frame)
        btn_action_frame.pack(fill="x", padx=5, pady=10)

        self.btn_edit_name = ttk.Button(btn_action_frame, text="Edit Name", command=self.edit_selected_macro_name, state="disabled")
        self.btn_edit_name.pack(side="left", padx=5)
        
        self.btn_edit_macro = ttk.Button(btn_action_frame, text="Edit Macro", command=self.edit_selected_macro_actions, state="disabled")
        self.btn_edit_macro.pack(side="left", padx=5)
        
        self.btn_remove_macro = ttk.Button(btn_action_frame, text="Remove", command=self.remove_selected_macro, state="disabled")
        self.btn_remove_macro.pack(side="left", padx=5)

        # --- UUDET BIND JA CLEAR -PAINIKKEET VALITULLE MAKROLLE ---
        self.btn_bind_macro = ttk.Button(btn_action_frame, text="Bind", command=self.start_macro_recording, state="disabled")
        self.btn_bind_macro.pack(side="left", padx=(20, 5))

        self.btn_clear_macro = ttk.Button(btn_action_frame, text="Clear", command=self.clear_selected_macro_binding, state="disabled")
        self.btn_clear_macro.pack(side="left", padx=5)

        def update_main_macro_buttons(*args):
            sel = self.macro_tree.selection()
            st = "normal" if sel else "disabled"
            self.btn_edit_name.configure(state=st)
            self.btn_edit_macro.configure(state=st)
            self.btn_remove_macro.configure(state=st)
            self.btn_bind_macro.configure(state=st)
            self.btn_clear_macro.configure(state=st)

        self.macro_tree.bind("<<TreeviewSelect>>", update_main_macro_buttons)
        self.refresh_macro_tree()

    def start_macro_recording(self):
        """Käynnistää näppäimen tallennuksen valitulle makrolle suoraan ui-logiikalla."""
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        m = macro.loaded_macros[idx]
        mapper.start_recording("macro", str(idx), self.btn_bind_macro)
        self.btn_bind_macro.config(text="[Press Key...]")

    def clear_selected_macro_binding(self):
        """Tyhjentää valitun makron näppäinsidonnan."""
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        m = macro.loaded_macros[idx]
        m["bind_key"] = ""
        macro.save_macros()
        self.refresh_macro_tree()
        self.status_var.set(f"Cleared binding for macro: {m.get('name')}")

        def update_main_macro_buttons(*args):
            sel = self.macro_tree.selection()
            st = "normal" if sel else "disabled"
            self.btn_edit_name.configure(state=st)
            self.btn_edit_macro.configure(state=st)
            self.btn_remove_macro.configure(state=st)
            self.btn_bind_macro.configure(state=st)

        self.macro_tree.bind("<<TreeviewSelect>>", update_main_macro_buttons)
        self.refresh_macro_tree()

    def on_global_interrupt_changed(self):
        cfg["macro_interrupt_previous"] = self.interrupt_global_var.get()
        save_config(cfg)

    def edit_selected_macro_name(self):
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        m = macro.loaded_macros[idx]

        dialog = tk.Toplevel(self)
        dialog.title("Edit Macro Name")
        dialog.geometry("350x180")
        dialog.grab_set()

        ttk.Label(dialog, text="Macro Name:", font=("Segoe UI", 10)).pack(anchor="w", padx=15, pady=(15, 2))
        name_var = tk.StringVar(value=m.get("name"))
        ent_name = ttk.Entry(dialog, textvariable=name_var, width=30)
        ent_name.pack(padx=15, pady=2)

        def save_edit():
            m["name"] = name_var.get()
            macro.save_macros()
            self.refresh_macro_tree()
            dialog.destroy()

        ttk.Button(dialog, text="Update", command=save_edit).pack(pady=20)

    def edit_selected_macro_actions(self):
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        m = macro.loaded_macros[idx]

        editor = tk.Toplevel(self)
        editor.title(f"Macro Editor: {m.get('name')}")
        editor.geometry("780x680")
        editor.grab_set()

        top_f = ttk.Frame(editor, padding=10)
        top_f.pack(fill="x")
        ttk.Label(top_f, text=f"Editing Macro: {m.get('name')}", font=("Segoe UI", 11, "bold")).pack(side="left", padx=5)

        # --- Asetukset ---
        settings_frame = ttk.LabelFrame(editor, text="Macro Execution Settings", padding=10)
        settings_frame.pack(fill="x", padx=10, pady=5)

        row1_f = ttk.Frame(settings_frame)
        row1_f.pack(fill="x", pady=2)

        ttk.Label(row1_f, text="Playback Mode:").pack(side="left", padx=5)
        playback_var = tk.StringVar(value=m.get("playback_mode", "On Keypress"))
        cb_playback = ttk.Combobox(row1_f, textvariable=playback_var, values=["On Keypress", "On Release", "While Pressed", "Toggle"], state="readonly", width=15)
        cb_playback.pack(side="left", padx=5)

        ttk.Label(row1_f, text="Repeat Mode:").pack(side="left", padx=(20, 5))
        repeat_var = tk.StringVar(value=m.get("repeat_mode", "No Repeat"))
        cb_repeat = ttk.Combobox(row1_f, textvariable=repeat_var, values=["No Repeat", "Repeat", "Repeat Constantly"], state="readonly", width=16)
        cb_repeat.pack(side="left", padx=5)

        row2_f = ttk.Frame(settings_frame)
        row2_f.pack(fill="x", pady=(5, 2))

        ttk.Label(row2_f, text="Repeat Count:").pack(side="left", padx=5)
        repeat_count_var = tk.IntVar(value=int(m.get("repeat_count", 1)))
        ent_repeat_count = ttk.Entry(row2_f, textvariable=repeat_count_var, width=8)
        ent_repeat_count.pack(side="left", padx=5)

        ttk.Label(row2_f, text="Repeat Delay (ms):").pack(side="left", padx=(20, 5))
        delay_var = tk.IntVar(value=int(m.get("repeat_delay", 0)))
        ent_delay = ttk.Entry(row2_f, textvariable=delay_var, width=8)
        ent_delay.pack(side="left", padx=5)

        def save_macro_settings(e=None):
            m["playback_mode"] = playback_var.get()
            m["repeat_mode"] = repeat_var.get()
            try:
                m["repeat_count"] = int(repeat_count_var.get())
            except ValueError:
                m["repeat_count"] = 1
            try:
                m["repeat_delay"] = int(delay_var.get())
            except ValueError:
                m["repeat_delay"] = 0
            macro.save_macros()

        cb_playback.bind("<<ComboboxSelected>>", save_macro_settings)
        cb_repeat.bind("<<ComboboxSelected>>", save_macro_settings)
        ent_repeat_count.bind("<KeyRelease>", save_macro_settings)
        ent_delay.bind("<KeyRelease>", save_macro_settings)

        # --- Toimintojen lista ---
        list_f = ttk.LabelFrame(editor, text="Macro Actions Sequence", padding=10)
        list_f.pack(fill="both", expand=True, padx=10, pady=10)

        columns = ("type", "details")
        actions_tree = ttk.Treeview(list_f, columns=columns, show="headings", height=10)
        actions_tree.heading("type", text="Action Type")
        actions_tree.heading("details", text="Configuration Details")
        actions_tree.column("type", width=150)
        actions_tree.column("details", width=420)
        actions_tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(list_f, orient="vertical", command=actions_tree.yview)
        scrollbar.pack(side="right", fill="y")
        actions_tree.configure(yscrollcommand=scrollbar.set)

        def deselect_on_click(event):
            # Tarkistetaan klikattiinko suoraan puunäkymän riviä vai tyhjää aluetta
            region = actions_tree.identify("region", event.x, event.y)
            if region not in ("cell", "tree", "item"):
                for sel in actions_tree.selection():
                    actions_tree.selection_remove(sel)

        actions_tree.bind("<Button-1>", deselect_on_click)

        def update_active_highlight(active_idx):
            try:
                if not actions_tree.winfo_exists():
                    return
                actions_tree.selection_remove(actions_tree.selection())
                if active_idx is not None:
                    item_id = str(active_idx)
                    if actions_tree.exists(item_id):
                        actions_tree.selection_set(item_id)
                        actions_tree.see(item_id)
            except Exception:
                pass

        macro.set_action_callback(m.get("id"), update_active_highlight)

        def on_editor_close():
            macro.set_action_callback(m.get("id"), None)
            editor.destroy()

        editor.protocol("WM_DELETE_WINDOW", on_editor_close)

        add_frame = ttk.Frame(editor, padding=10)
        add_frame.pack(fill="x")

        mgmt_frame = ttk.Frame(editor, padding=10)
        mgmt_frame.pack(fill="x")

        btn_edit_act = ttk.Button(mgmt_frame, text="Edit", state="disabled")
        btn_edit_act.pack(side="left", padx=2)

        btn_remove_act = ttk.Button(mgmt_frame, text="Remove", state="disabled")
        btn_remove_act.pack(side="left", padx=2)

        btn_down = ttk.Button(mgmt_frame, text="Move Down", state="disabled")
        btn_down.pack(side="right", padx=2)

        btn_up = ttk.Button(mgmt_frame, text="Move Up", state="disabled")
        btn_up.pack(side="right", padx=2)

        def update_button_states(*args):
            selected_act = actions_tree.selection()
            state = "normal" if selected_act else "disabled"
            btn_edit_act.configure(state=state)
            btn_remove_act.configure(state=state)
            btn_up.configure(state=state)
            btn_down.configure(state=state)

        def refresh_actions_list():
            for item in actions_tree.get_children():
                actions_tree.delete(item)
            for act_idx, act in enumerate(m.get("actions", [])):
                t = act.get("type")
                if t in ("press", "release"):
                    details = f"Target: {act.get('target')} ({t.upper()})"
                elif t == "delay":
                    secs = act.get('seconds', 0)
                    msecs = act.get('milliseconds', 0)
                    details = f"Time: {secs}s {msecs}ms"
                elif t == "axis":
                    details = f"Axis: {act.get('axis')} | Direction: {act.get('direction')} | Power: {act.get('percent')}%"
                else:
                    details = str(act)
                actions_tree.insert("", "end", iid=str(act_idx), values=(t.capitalize(), details))
            update_button_states()

        actions_tree.bind("<<TreeviewSelect>>", update_button_states)

        # Muokattu commit_action: Lisää uuden käskyn valitun alapuolelle tai loppuun
        def commit_action(action_data, add_timer_var, existing_idx=None):
            actions_list = m.setdefault("actions", [])
            selected_sel = actions_tree.selection()

            if existing_idx is not None:
                actions_list[existing_idx] = action_data
                target_idx = existing_idx
            else:
                if selected_sel:
                    insert_idx = int(selected_sel[0]) + 1
                else:
                    insert_idx = len(actions_list)
                
                actions_list.insert(insert_idx, action_data)
                target_idx = insert_idx

                if add_timer_var and add_timer_var.get():
                    timer_action = {"type": "delay", "seconds": 0, "milliseconds": 50}
                    actions_list.insert(insert_idx + 1, timer_action)
                    target_idx = insert_idx + 1  # Valinta siirtyy ajastimelle

            macro.save_macros()
            refresh_actions_list()
            self.refresh_macro_tree()

            try:
                actions_tree.selection_set(str(target_idx))
                actions_tree.see(str(target_idx))
            except Exception:
                pass

            # Valitaan lisätty/muokattu rivi automaattisesti aktiiviseksi
            try:
                actions_tree.selection_set(str(target_idx))
                actions_tree.see(str(target_idx))
            except Exception:
                pass

        def add_or_edit_press_release(act_type, existing_act=None, existing_idx=None):
            dlg = tk.Toplevel(editor)
            dlg.title("Edit Action" if existing_act else f"Add {act_type.capitalize()} Action")
            dlg.geometry("320x220")
            dlg.grab_set()

            ttk.Label(dlg, text="Action Type:").pack(padx=10, pady=(10, 2))
            type_var = tk.StringVar(value=existing_act.get("type", act_type) if existing_act else act_type)
            cb_type = ttk.Combobox(dlg, textvariable=type_var, values=["press", "release"], state="readonly", width=15)
            cb_type.pack(padx=10, pady=2)

            ttk.Label(dlg, text="Select Gamepad Button:").pack(padx=10, pady=(10, 2))
            targets = ["cross", "circle", "square", "triangle", "l1", "r1", "l2", "r2", "l3", "r3", "dpad_up", "dpad_down", "dpad_left", "dpad_right"]
            default_target = existing_act.get("target", "cross") if existing_act else "cross"
            target_var = tk.StringVar(value=default_target)
            cb = ttk.Combobox(dlg, textvariable=target_var, values=targets, state="readonly", width=15)
            cb.pack(padx=10, pady=2)

            add_timer_var = tk.BooleanVar(value=False)
            if existing_idx is None:
                chk_timer = ttk.Checkbutton(dlg, text="Add timer (50ms)", variable=add_timer_var)
                chk_timer.pack(padx=10, pady=10)

            def save_act():
                action_data = {"type": type_var.get(), "target": target_var.get()}
                commit_action(action_data, add_timer_var if existing_idx is None else None, existing_idx)
                dlg.destroy()

            ttk.Button(dlg, text="Save" if existing_act else "Add", command=save_act).pack(pady=10)

        def add_or_edit_time(existing_act=None, existing_idx=None):
            dlg = tk.Toplevel(editor)
            dlg.title("Edit Time Delay" if existing_act else "Add Time Delay")
            dlg.geometry("400x260")
            dlg.grab_set()

            ttk.Label(dlg, text="Configure Delay (Seconds & Milliseconds):", font=("Segoe UI", 10, "bold")).pack(padx=10, pady=10)

            sec_frame = ttk.Frame(dlg)
            sec_frame.pack(padx=15, pady=5, fill="x")
            ttk.Label(sec_frame, text="Seconds:", width=12).pack(side="left")
            
            sec_var = tk.IntVar(value=int(existing_act.get("seconds", 0)) if existing_act else 0)
            ent_sec = ttk.Entry(sec_frame, textvariable=sec_var, width=8)
            ent_sec.pack(side="left", padx=5)

            sld_sec = ttk.Scale(sec_frame, from_=0, to=60, orient="horizontal", command=lambda v: sec_var.set(int(float(v))))
            sld_sec.set(sec_var.get())
            sld_sec.pack(side="left", fill="x", expand=True, padx=5)

            ms_frame = ttk.Frame(dlg)
            ms_frame.pack(padx=15, pady=5, fill="x")
            ttk.Label(ms_frame, text="Milliseconds:", width=12).pack(side="left")
            
            ms_var = tk.IntVar(value=int(existing_act.get("milliseconds", 50)) if existing_act else 50)
            ent_ms = ttk.Entry(ms_frame, textvariable=ms_var, width=8)
            ent_ms.pack(side="left", padx=5)

            sld_ms = ttk.Scale(ms_frame, from_=0, to=999, orient="horizontal", command=lambda v: ms_var.set(int(float(v))))
            sld_ms.set(ms_var.get())
            sld_ms.pack(side="left", fill="x", expand=True, padx=5)

            def save_act():
                try: s = int(sec_var.get())
                except ValueError: s = 0
                try: ms = int(ms_var.get())
                except ValueError: ms = 0

                action_data = {"type": "delay", "seconds": s, "milliseconds": ms}
                commit_action(action_data, None, existing_idx)
                dlg.destroy()

            ttk.Button(dlg, text="Save" if existing_act else "Add", command=save_act).pack(pady=15)

        def add_or_edit_axis(existing_act=None, existing_idx=None):
            dlg = tk.Toplevel(editor)
            dlg.title("Edit Axis Action" if existing_act else "Add Axis Action")
            dlg.geometry("380x340")
            dlg.grab_set()

            ttk.Label(dlg, text="Select Axis:").pack(padx=10, pady=2)
            axes = ["Left Stick X", "Left Stick Y", "Right Stick X", "Right Stick Y"]
            axis_var = tk.StringVar(value=existing_act.get("axis", "Left Stick X") if existing_act else "Left Stick X")
            cb_axis = ttk.Combobox(dlg, textvariable=axis_var, values=axes, state="readonly", width=25)
            cb_axis.pack(padx=10, pady=2)

            ttk.Label(dlg, text="Direction / Action:").pack(padx=10, pady=2)
            dir_var = tk.StringVar(value=existing_act.get("direction", "Right") if existing_act else "Right")
            dir_frame = ttk.Frame(dlg)
            dir_frame.pack(pady=2)
            
            dir_lbl1 = ttk.Radiobutton(dir_frame, variable=dir_var)
            dir_lbl2 = ttk.Radiobutton(dir_frame, variable=dir_var)
            dir_lbl3 = ttk.Radiobutton(dir_frame, text="Center (0)", value="Center", variable=dir_var)

            def update_directions(event=None):
                if "X" in axis_var.get():
                    dir_lbl1.configure(text="Left (-)", value="Left")
                    dir_lbl2.configure(text="Right (+)", value="Right")
                    if dir_var.get() not in ("Left", "Right", "Center"): dir_var.set("Right")
                else:
                    dir_lbl1.configure(text="Up (-)", value="Up")
                    dir_lbl2.configure(text="Down (+)", value="Down")
                    if dir_var.get() not in ("Up", "Down", "Center"): dir_var.set("Down")

            cb_axis.bind("<<ComboboxSelected>>", update_directions)
            update_directions()
            dir_lbl1.pack(side="left", padx=5)
            dir_lbl2.pack(side="left", padx=5)
            dir_lbl3.pack(side="left", padx=5)

            ttk.Label(dlg, text="Power Percent (%):").pack(padx=10, pady=2)
            pct_var = tk.DoubleVar(value=float(existing_act.get("percent", 100.0)) if existing_act else 100.0)
            
            p_frame = ttk.Frame(dlg)
            p_frame.pack(padx=10, pady=5, fill="x")
            ent_pct = ttk.Entry(p_frame, textvariable=pct_var, width=8)
            ent_pct.pack(side="left", padx=5)
            
            sld_pct = ttk.Scale(p_frame, from_=0.0, to=100.0, variable=pct_var, orient="horizontal",
                                command=lambda v: pct_var.set(round(float(v), 1)))
            sld_pct.pack(side="left", fill="x", expand=True, padx=5)

            add_timer_var = tk.BooleanVar(value=False)
            if existing_idx is None:
                chk_timer = ttk.Checkbutton(dlg, text="Add timer (50ms)", variable=add_timer_var)
                chk_timer.pack(padx=10, pady=5)

            def save_act():
                action_data = {
                    "type": "axis",
                    "axis": axis_var.get(),
                    "direction": dir_var.get(),
                    "percent": round(pct_var.get(), 1) if dir_var.get() != "Center" else 0.0
                }
                commit_action(action_data, add_timer_var if existing_idx is None else None, existing_idx)
                dlg.destroy()

            ttk.Button(dlg, text="Save" if existing_act else "Add", command=save_act).pack(pady=10)

        def edit_selected_action():
            selected_act = actions_tree.selection()
            if not selected_act: return
            act_idx = int(selected_act[0])
            act = m["actions"][act_idx]
            t = act.get("type")

            if t in ("press", "release"):
                add_or_edit_press_release(t, existing_act=act, existing_idx=act_idx)
            elif t == "delay":
                add_or_edit_time(existing_act=act, existing_idx=act_idx)
            elif t == "axis":
                add_or_edit_axis(existing_act=act, existing_idx=act_idx)

        def remove_selected_action():
            selected_acts = actions_tree.selection()
            if not selected_acts:
                return
            
            indices_to_remove = sorted([int(item_id) for item_id in selected_acts], reverse=True)
            
            for idx in indices_to_remove:
                if 0 <= idx < len(m["actions"]):
                    del m["actions"][idx]
            
            macro.save_macros()
            refresh_actions_list()
            self.refresh_macro_tree()

        def move_action(direction_step):
            selected_acts = actions_tree.selection()
            if not selected_acts:
                return
            
            actions_list = m.setdefault("actions", [])
            indices = [int(item_id) for item_id in selected_acts]

            if direction_step < 0:
                indices.sort()
                if indices[0] + direction_step < 0:
                    return
            else:
                # Siirretään alaspäin -> järjestetään laskevasti
                indices.sort(reverse=True)
                if indices[0] + direction_step >= len(actions_list):
                    return

            new_indices = []
            for idx in indices:
                item = actions_list.pop(idx)
                new_idx = idx + direction_step
                actions_list.insert(new_idx, item)
                new_indices.append(str(new_idx))

            macro.save_macros()
            refresh_actions_list()
            
            actions_tree.selection_set(new_indices)
            if new_indices:
                actions_tree.see(new_indices[0])
            self.refresh_macro_tree()

        btn_edit_act.configure(command=edit_selected_action)
        btn_remove_act.configure(command=remove_selected_action)
        btn_up.configure(command=lambda: move_action(-1))
        btn_down.configure(command=lambda: move_action(1))

        # Lisäyspainikkeet
        ttk.Button(add_frame, text="+ Press", command=lambda: add_or_edit_press_release("press")).pack(side="left", padx=2)
        ttk.Button(add_frame, text="+ Release", command=lambda: add_or_edit_press_release("release")).pack(side="left", padx=2)
        ttk.Button(add_frame, text="+ Time", command=add_or_edit_time).pack(side="left", padx=2)
        ttk.Button(add_frame, text="+ Axis", command=add_or_edit_axis).pack(side="left", padx=2)

        refresh_actions_list()

    def refresh_macro_tree(self):
        """Päivittää makrotaulun näkymän muistista."""
        for item in self.macro_tree.get_children():
            self.macro_tree.delete(item)
        
        for idx, m in enumerate(macro.loaded_macros):
            self.macro_tree.insert("", "end", iid=str(idx), values=(
                m.get("name", "Nimetön"),
                m.get("bind_key", "None"),
                len(m.get("actions", []))
            ))

    def open_add_macro_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Add New Macro")
        dialog.geometry("350x180")
        dialog.grab_set()

        ttk.Label(dialog, text="Macro Name:").pack(anchor="w", padx=15, pady=(15, 2))
        name_var = tk.StringVar(value=f"Macro {len(macro.loaded_macros)+1}")
        ent_name = ttk.Entry(dialog, textvariable=name_var, width=30)
        ent_name.pack(padx=15, pady=2)

        def save_new():
            new_m = {
                "id": f"macro_{time.time()}",
                "name": name_var.get(),
                "bind_key": "",
                "actions": []
            }
            macro.loaded_macros.append(new_m)
            macro.save_macros()
            self.refresh_macro_tree()
            dialog.destroy()

        ttk.Button(dialog, text="Save", command=save_new).pack(pady=20)

    def remove_selected_macro(self):
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        del macro.loaded_macros[idx]
        macro.save_macros()
        self.refresh_macro_tree()

    def bind_selected_macro(self):
        selected = self.macro_tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        m = macro.loaded_macros[idx]

        def on_key_captured(event):
            key_name = event.keysym.lower()
            m["bind_key"] = key_name
            macro.save_macros()
            self.refresh_macro_tree()
            top.destroy()
            self.unbind("<Key>")

        top = tk.Toplevel(self)
        top.title("Bind Macro Key")
        top.geometry("250x120")
        top.grab_set()
        ttk.Label(top, text=f"Paina näppäintä makrolle:\n{m.get('name')}", font=("Segoe UI", 10)).pack(pady=20)
        self.bind("<Key>", on_key_captured)

    def create_section_divider(self, parent, row, title):
        sep = ttk.Separator(parent, orient=tk.HORIZONTAL)
        sep.grid(column=0, row=row, columnspan=7, sticky=tk.EW, pady=(15, 10))
        lbl = ttk.Label(parent, text=title, style="Header.TLabel")
        lbl.grid(column=0, row=row + 1, columnspan=7, sticky=tk.W, padx=10, pady=(0, 10))
        return row + 2

    def refresh_keyboard_bindings_ui(self):
        ctx = mapper.current_profile_context
        for ps_key, lbl_widget in self.bind_widgets.items():
            bind_val = cfg.get("keyboard", {}).get(ps_key, {}).get("bind_key", "")
            if cfg.get("profiles_enabled", False) and ctx == "vehicle":
                bind_val = cfg.get("keyboard_vehicle", {}).get(ps_key, bind_val)
            elif cfg.get("profiles_enabled", False) and ctx == "plane":
                bind_val = cfg.get("keyboard_plane", {}).get(ps_key, bind_val)
            lbl_widget.config(text=bind_val)

    def load_mouse_profile_ui(self):
        ctx = mapper.current_profile_context
        if cfg.get("profiles_enabled", False) and ctx in ("vehicle", "plane"):
            p_data = cfg.get("mouse_profiles", {}).get(ctx, {})
            def_data = DEFAULT_CONFIG.get("mouse_profiles", {}).get(ctx, {})
        else:
            p_data = cfg.get("mouse", {})
            def_data = DEFAULT_CONFIG.get("mouse", {})

        self.sens_x_var.set(p_data.get("sensitivity_x", def_data.get("sensitivity_x", 3.0)))
        self.sens_y_var.set(p_data.get("sensitivity_y", def_data.get("sensitivity_y", 3.2)))
        self.dead_x_var.set(p_data.get("deadzone_x", def_data.get("deadzone_x", 0.0)))
        self.dead_y_var.set(p_data.get("deadzone_y", def_data.get("deadzone_y", 0.0)))
        self.adz_x_var.set(p_data.get("anti_deadzone_x", def_data.get("anti_deadzone_x", 0.25)))
        self.adz_y_var.set(p_data.get("anti_deadzone_y", def_data.get("anti_deadzone_y", 0.25)))
        self.gamma_x_var.set(p_data.get("linearity_x", def_data.get("linearity_x", 1.0)))
        self.gamma_y_var.set(p_data.get("linearity_y", def_data.get("linearity_y", 1.0)))
        self.invert_y_var.set(p_data.get("invert_y", def_data.get("invert_y", True)))

        if hasattr(self, "default_labels"):
            for key, lbl in self.default_labels.items():
                if key in def_data:
                    lbl.config(text=f"({def_data[key]})")
                elif key in DEFAULT_CONFIG["mouse"]:
                    lbl.config(text=f"({DEFAULT_CONFIG['mouse'][key]})")

    def on_mouse_profile_tab_changed(self):
        new_ctx = self.mouse_profile_var.get()
        mapper.set_profile_context(new_ctx)

    def update_mouse_config(self, from_entry=False):
        try:
            sx = float(self.sens_x_var.get())
            sy = float(self.sens_y_var.get())
            dx = float(self.dead_x_var.get())
            dy = float(self.dead_y_var.get())
            ax = float(self.adz_x_var.get())
            ay = float(self.adz_y_var.get())
            gx = float(self.gamma_x_var.get())
            gy = float(self.gamma_y_var.get())
            pu = float(self.pt_unit_var.get())
        except (tk.TclError, ValueError):
            return

        if not from_entry:
            sx, sy = round(sx, 2), round(sy, 2)
            dx, dy = round(dx, 2), round(dy, 2)
            ax, ay = round(ax, 2), round(ay, 2)
            gx, gy = round(gx, 2), round(gy, 2)
            pu = round(pu, 2)
            
            self.sens_x_var.set(sx)
            self.sens_y_var.set(sy)
            self.dead_x_var.set(dx)
            self.dead_y_var.set(dy)
            self.adz_x_var.set(ax)
            self.adz_y_var.set(ay)
            self.gamma_x_var.set(gx)
            self.gamma_y_var.set(gy)
            self.pt_unit_var.set(pu)

        ctx = mapper.current_profile_context
        if cfg.get("profiles_enabled", False) and ctx in ("vehicle", "plane"):
            if "mouse_profiles" not in cfg: cfg["mouse_profiles"] = {}
            if ctx not in cfg["mouse_profiles"]: cfg["mouse_profiles"][ctx] = {}
            cfg["mouse_profiles"][ctx]["sensitivity_x"] = sx
            cfg["mouse_profiles"][ctx]["sensitivity_y"] = sy
            cfg["mouse_profiles"][ctx]["deadzone_x"] = dx
            cfg["mouse_profiles"][ctx]["deadzone_y"] = dy
            cfg["mouse_profiles"][ctx]["anti_deadzone_x"] = ax
            cfg["mouse_profiles"][ctx]["anti_deadzone_y"] = ay
            cfg["mouse_profiles"][ctx]["linearity_x"] = gx
            cfg["mouse_profiles"][ctx]["linearity_y"] = gy
            cfg["mouse_profiles"][ctx]["invert_y"] = self.invert_y_var.get()
        else:
            cfg["mouse"]["sensitivity_x"] = sx
            cfg["mouse"]["sensitivity_y"] = sy
            cfg["mouse"]["deadzone_x"] = dx
            cfg["mouse"]["deadzone_y"] = dy
            cfg["mouse"]["anti_deadzone_x"] = ax
            cfg["mouse"]["anti_deadzone_y"] = ay
            cfg["mouse"]["linearity_x"] = gx
            cfg["mouse"]["linearity_y"] = gy
            cfg["mouse"]["invert_y"] = self.invert_y_var.get()

        cfg["mouse"]["pixel_to_unit"] = pu
        save_config(cfg)

        if hasattr(self, 'mouse_curve_win') and self.mouse_curve_win.winfo_exists():
            self.mouse_curve_win.refresh()

    def reset_mouse_defaults(self):
        ctx = mapper.current_profile_context
        if cfg.get("profiles_enabled", False) and ctx in ("vehicle", "plane"):
            if "mouse_profiles" not in cfg: cfg["mouse_profiles"] = {}
            cfg["mouse_profiles"][ctx] = DEFAULT_CONFIG["mouse_profiles"][ctx].copy()
        else:
            cfg["mouse"] = DEFAULT_CONFIG["mouse"].copy()

        save_config(cfg)
        self.load_mouse_profile_ui()
        self.pt_unit_var.set(cfg["mouse"]["pixel_to_unit"])
        if hasattr(self, 'mouse_curve_win') and self.mouse_curve_win.winfo_exists():
            self.mouse_curve_win.refresh()

    def reset_keyboard_defaults(self):
        cfg["keyboard"] = DEFAULT_CONFIG["keyboard"].copy()
        cfg["left_stick"] = DEFAULT_CONFIG["left_stick"].copy()
        cfg["left_stick_limiter"] = DEFAULT_CONFIG["left_stick_limiter"].copy()
        save_config(cfg)
        self.refresh_keyboard_bindings_ui()

    def open_controller_mapping_window(self):
        ControllerMappingWindow(self)

    def open_mouse_curve_window(self):
        if hasattr(self, 'mouse_curve_win') and self.mouse_curve_win.winfo_exists():
            self.mouse_curve_win.lift()
            return
        self.mouse_curve_win = MouseCurveWindow(self)

    def rebuild_custom_inputs_ui(self):
        for elem in getattr(self, "menu_ui_elements", []):
            try:
                if elem.winfo_exists(): elem.destroy()
            except tk.TclError: pass
        self.menu_ui_elements = []

        for w_dict in self.custom_widgets:
            for w in w_dict.values():
                try:
                    if w.winfo_exists(): w.destroy()
                except tk.TclError: pass
        self.custom_widgets.clear()

        c_count = int(cfg.get("custom_count", len(cfg.get("custom_inputs", []))))
        curr_row = self.custom_start_row

        if c_count > 0:
            self.custom_sep.grid(column=0, row=curr_row, columnspan=7, sticky=tk.EW, pady=(15, 10))
            self.custom_title_lbl.grid(column=0, row=curr_row + 1, columnspan=7, sticky=tk.W, padx=10, pady=(0, 10))
            curr_row += 2

            targets = list(cfg.get("keyboard", {}).keys())
            targets.extend(["dpad_left", "dpad_right", "soldier_profile", "vehicle_profile", "plane_profile"])

            for i in range(c_count):
                while len(cfg["custom_inputs"]) <= i:
                    cfg["custom_inputs"].append({"name": f"Custom {i+1}", "target": "cross", "bind_key": ""})

                ci = cfg["custom_inputs"][i]
                lbl_name = ttk.Label(self.keys_frame, text=f"Custom {i+1}", font=("Segoe UI", 10, "bold"), width=15)
                lbl_name.grid(column=0, row=curr_row, padx=10, pady=5, sticky=tk.W)

                lbl_bind = ttk.Label(self.keys_frame, text=ci.get("bind_key", ""), width=16, style="KeyBind.TLabel", padding=4)
                lbl_bind.grid(column=1, row=curr_row, padx=10, pady=5, sticky=tk.EW)

                btn_bind = ttk.Button(self.keys_frame, text="Bind", width=6, command=lambda t="custom", k=str(i), w=lbl_bind: mapper.start_recording(t, k, w))
                btn_bind.grid(column=2, row=curr_row, padx=(5, 2), pady=5)

                btn_clear = ttk.Button(self.keys_frame, text="Clear", width=6, command=lambda t="custom", k=str(i), w=lbl_bind: mapper.clear_binding(t, k, w))
                btn_clear.grid(column=3, row=curr_row, padx=(2, 5), pady=5)

                target_var = tk.StringVar(value=ci.get("target", "cross"))
                cb_target = ttk.Combobox(self.keys_frame, textvariable=target_var, values=targets, width=14, state="readonly")
                cb_target.grid(column=4, row=curr_row, padx=10, pady=5, sticky=tk.W)
                cb_target.bind("<<ComboboxSelected>>", lambda e, idx=i, var=target_var: self.on_custom_target_changed(idx, var.get()))

                name_var = tk.StringVar(value=ci.get("name", f"Custom {i+1}"))
                ent_name = ttk.Entry(self.keys_frame, textvariable=name_var, width=25)
                ent_name.grid(column=5, row=curr_row, columnspan=2, padx=10, pady=5, sticky=tk.W)
                ent_name.bind("<KeyRelease>", lambda e, idx=i, var=name_var: self.on_custom_name_changed(idx, var.get()))

                self.custom_widgets.append({
                    "lbl_name": lbl_name, "lbl_bind": lbl_bind, "btn_bind": btn_bind, 
                    "btn_clear": btn_clear, "cb_target": cb_target, "ent_desc": ent_name
                })
                curr_row += 1
        else:
            self.custom_sep.grid_remove()
            self.custom_title_lbl.grid_remove()

        menu_sep = ttk.Separator(self.keys_frame, orient=tk.HORIZONTAL)
        menu_sep.grid(column=0, row=curr_row, columnspan=7, sticky=tk.EW, pady=(20, 10))
        
        menu_title_lbl = ttk.Label(self.keys_frame, text="Menu Navigation Shortcuts (Select->A, Back->B Directly)", style="Header.TLabel")
        menu_title_lbl.grid(column=0, row=curr_row + 1, columnspan=7, sticky=tk.W, padx=10, pady=(0, 10))
        
        self.menu_ui_elements.extend([menu_sep, menu_title_lbl])
        curr_row += 2

        for mkey, mname in [("select", "Select/Accept"), ("back", "Back/Cancel"), ("up", "Menu Up"), ("down", "Menu Down"), ("left", "Menu Left"), ("right", "Menu Right")]:
            lbl_m = ttk.Label(self.keys_frame, text=mname, font=("Segoe UI", 10), width=20)
            lbl_m.grid(column=0, row=curr_row, padx=10, pady=5, sticky=tk.W)

            lbl_b = ttk.Label(self.keys_frame, text=cfg.get("menu_buttons", {}).get(mkey, ""), width=16, style="KeyBind.TLabel", padding=4)
            lbl_b.grid(column=1, row=curr_row, padx=10, pady=5, sticky=tk.EW)

            btn_r = ttk.Button(self.keys_frame, text="Record", width=9, command=lambda t="menu", k=mkey, w=lbl_b: mapper.start_recording(t, k, w))
            btn_r.grid(column=2, row=curr_row, padx=10, pady=5)

            self.menu_ui_elements.extend([lbl_m, lbl_b, btn_r])
            curr_row += 1

    def on_custom_target_changed(self, idx, new_target):
        if idx < len(cfg.get("custom_inputs", [])):
            cfg["custom_inputs"][idx]["target"] = new_target
            save_config(cfg)

    def on_custom_name_changed(self, idx, new_name):
        if idx < len(cfg.get("custom_inputs", [])):
            cfg["custom_inputs"][idx]["name"] = new_name
            save_config(cfg)

    def on_custom_count_changed(self):
        try:
            val = int(self.custom_count_var.get())
            val = max(0, min(20, val))
            cfg["custom_count"] = val
            save_config(cfg)
            self.rebuild_custom_inputs_ui()
        except Exception: pass

    def on_limiter_toggle_changed(self):
        cfg["left_stick_limiter"]["is_toggle"] = self.limiter_toggle_var.get()
        save_config(cfg)

    def on_limiter_val_changed(self):
        val = round(self.limiter_val_var.get(), 2)
        cfg["left_stick_limiter"]["value"] = val
        save_config(cfg)
        if hasattr(self, 'limiter_val_lbl'):
            self.limiter_val_lbl.config(text=f"{val:.2f}")

    def on_master_toggle_changed(self):
        state = self.emulation_enabled_var.get()
        cfg["emulation_enabled"] = state
        save_config(cfg)
        status = "ENABLED" if state else "DISABLED"
        self.status_var.set(f"Remap hooks state shifted: {status}")
        if not state and mapper.mouse_locked: mapper.toggle_mouse_lock()

    def on_passthrough_toggled(self):
        if "controller_passthrough" not in cfg: cfg["controller_passthrough"] = {}
        state = self.pt_enabled_var.get()
        cfg["controller_passthrough"]["enabled"] = state
        save_config(cfg)

    def on_profiles_toggled(self):
        state = self.profiles_enabled_var.get()
        cfg["profiles_enabled"] = state
        save_config(cfg)
        if state:
            self.rb_m_vehicle.state(["!disabled"])
            self.rb_m_plane.state(["!disabled"])
            self.rb_k_vehicle.state(["!disabled"])
            self.rb_k_plane.state(["!disabled"])
        else:
            self.rb_m_vehicle.state(["disabled"])
            self.rb_m_plane.state(["disabled"])
            self.rb_k_vehicle.state(["disabled"])
            self.rb_k_plane.state(["disabled"])
            self.mouse_profile_var.set("soldier")
            self.on_mouse_profile_tab_changed()

    def save_game_settings(self):
        if "game_settings" not in cfg: cfg["game_settings"] = {}
        cfg["game_settings"]["executable_path"] = self.exec_path_var.get()
        cfg["game_settings"]["arguments"] = self.exec_args_var.get()
        save_config(cfg)

    def browse_executable(self):
        file_selected = filedialog.askopenfilename(filetypes=[("Executable Files", "*.exe"), ("All Files", "*.*")])
        if file_selected:
            self.exec_path_var.set(file_selected)
            self.save_game_settings()

    def toggle_passthrough_shortcut(self):
        new_state = not self.pt_enabled_var.get()
        self.pt_enabled_var.set(new_state)
        self.on_passthrough_toggled()

    def rebind_passthrough_shortcut(self):
        pt_key = cfg.get("hotkeys", {}).get("toggle_passthrough", "f8")
        if pt_key:
            self.bind(f"<{pt_key.upper()}>", lambda e: self.toggle_passthrough_shortcut())

    def save_config_file(self):
        current_path = getattr(config, "current_config_path", CONFIG_FILE)
        initial_filename = os.path.basename(current_path) if current_path else "config.json"

        file_path = filedialog.asksaveasfilename(
            initialdir=BASE_DIR, initialfile=initial_filename,
            defaultextension=".json", filetypes=[("JSON Files", "*.json")], title="Save Config File As"
        )
        if file_path:
            try:
                save_config(cfg, custom_path=file_path)
                config.current_config_path = file_path
                self.active_config_name_var.set(os.path.basename(file_path))
                messagebox.showinfo("Config Saved", f"Configuration saved to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save configuration:\n{e}")

    def load_config_file(self):
        file_path = filedialog.askopenfilename(initialdir=BASE_DIR, filetypes=[("JSON Files", "*.json")])
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    sanitized = ensure_config_defaults(loaded)
                    cfg.clear()
                    cfg.update(sanitized)

                config.current_config_path = file_path
                save_config(cfg)
                macro.load_macros(file_path)
                self.refresh_macro_tree()

                self.disable_autosave_var.set(cfg.get("disable_autosave", False))
                self.active_config_name_var.set(os.path.basename(file_path))
                self.refresh_keyboard_bindings_ui()
                self.load_mouse_profile_ui()
                self.custom_count_var.set(cfg.get("custom_count", 4))
                self.rebuild_custom_inputs_ui()
                self.emulation_enabled_var.set(cfg.get("emulation_enabled", True))
                self.pt_enabled_var.set(cfg.get("controller_passthrough", {}).get("enabled", False))
                self.profiles_enabled_var.set(cfg.get("profiles_enabled", False))
                messagebox.showinfo("Config Loaded", f"Configuration loaded from:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load configuration:\n{e}")

    def add_new_config_file(self):
        file_path = filedialog.asksaveasfilename(
            initialdir=BASE_DIR, defaultextension=".json",
            filetypes=[("JSON Files", "*.json")], title="Create New Config File"
        )
        if file_path:
            try:
                new_cfg = copy.deepcopy(DEFAULT_CONFIG)
                save_config(new_cfg, custom_path=file_path)
                cfg.clear()
                cfg.update(new_cfg)
                config.current_config_path = file_path
                save_config(cfg)
                macro.load_macros(file_path)
                self.refresh_macro_tree()
                self.active_config_name_var.set(os.path.basename(file_path))
                messagebox.showinfo("New Config Created", f"New default configuration created and loaded:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to create new configuration:\n{e}")

    def on_disable_autosave_toggled(self):
        state = self.disable_autosave_var.get()
        cfg["disable_autosave"] = state
        save_config(cfg, custom_path=config.current_config_path)

    def start_game(self):
        start_game_process(self)

    def check_update(self, silent=True):
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                raw_tag = data.get("tag_name", "")
                latest_str = raw_tag.lstrip('vV').strip()
                current_str = str(CURRENT_VERSION).lstrip('vV').strip()

                def parse_version(v_str):
                    return tuple(int(''.join(filter(str.isdigit, p)) or 0) for p in v_str.split('.'))

                if parse_version(latest_str) > parse_version(current_str):
                    if messagebox.askyesno("Update Available", f"A new version ({raw_tag}) is available!\nWould you like to open the releases page?"):
                        webbrowser.open(data.get("html_url", f"https://github.com/{GITHUB_REPO}/releases"))
                elif not silent:
                    messagebox.showinfo("Up to Date", f"You are running the latest version ({CURRENT_VERSION}).")
        except Exception as e:
            if not silent:
                messagebox.showerror("Check Failed", f"Could not check for updates:\n{e}")