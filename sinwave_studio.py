"""
+=====================================================+
|      WaveStudio for EE — Waveform Viewer            |
|   Sine · Square · Triangle · Custom Freehand        |
+=====================================================+

A professional waveform visualization tool for
Electrical Engineering students and professionals.

Features:
  - Sine, Square, Triangle waveforms
  - Custom freehand drawing on the plot
  - Enter Vpp and Frequency, pick color
  - Overlay multiple waveforms on the same graph
  - Edit existing waveforms by double-click
  - Clean image export (no title, tight borders)
"""

import tkinter as tk
from tkinter import ttk, colorchooser, messagebox, filedialog
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from scipy import signal

# ── Colour palette ──────────────────────────────────────
BG_DARK      = "#1a1a2e"
BG_PANEL     = "#16213e"
BG_INPUT     = "#0f3460"
FG_TEXT       = "#e0e0e0"
ACCENT        = "#e94560"
ACCENT_HOVER  = "#ff6b81"
BORDER        = "#533483"
SUCCESS       = "#00b894"
PLOT_BG       = "#fdfdfd"
GRID_COLOR    = "#d0d0d0"
AXIS_COLOR    = "#333333"
TICK_COLOR    = "#444444"
TITLE_COLOR   = "#1a1a2e"

# Waveform types
WAVE_TYPES = ["Sine", "Square", "Triangle", "Custom"]

# Predefined quick-pick colours
QUICK_COLORS = [
    "#e94560", "#00b894", "#0984e3", "#fdcb6e",
    "#6c5ce7", "#00cec9", "#ff7675", "#55efc4",
    "#fd79a8", "#74b9ff", "#ffeaa7", "#a29bfe",
]


class SinWaveStudio:
    """Main application class."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("WaveStudio — EE Waveform Viewer")
        self.root.configure(bg=BG_DARK)
        self.root.minsize(1100, 700)

        # Store drawn waveforms: list of dicts
        self.waves: list[dict] = []
        self.selected_color = QUICK_COLORS[0]
        self.editing_index: int | None = None  # index of wave being edited

        # Custom drawing state
        self.drawing_mode = False
        self.custom_points: list[tuple[float, float]] = []  # (x, y) in data coords
        self._draw_cid_press = None
        self._draw_cid_motion = None
        self._draw_cid_release = None
        self._draw_line = None  # live preview line on canvas
        self._is_mouse_down = False

        self._build_styles()
        self._build_layout()
        self._draw_empty_plot()

    # ── ttk styles ──────────────────────────────────────
    def _build_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("Dark.TFrame", background=BG_DARK)
        style.configure("Panel.TFrame", background=BG_PANEL)
        style.configure(
            "Dark.TLabel",
            background=BG_PANEL,
            foreground=FG_TEXT,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Header.TLabel",
            background=BG_PANEL,
            foreground=ACCENT,
            font=("Segoe UI", 13, "bold"),
        )
        style.configure(
            "SmallHeader.TLabel",
            background=BG_PANEL,
            foreground="#a29bfe",
            font=("Segoe UI", 10, "bold"),
        )
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="#fff",
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
            padding=(16, 8),
        )
        style.map(
            "Accent.TButton",
            background=[("active", ACCENT_HOVER)],
        )
        style.configure(
            "Edit.TButton",
            background="#0984e3",
            foreground="#fff",
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
            padding=(16, 8),
        )
        style.map(
            "Edit.TButton",
            background=[("active", "#74b9ff")],
        )
        style.configure(
            "Draw.TButton",
            background="#00b894",
            foreground="#fff",
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
            padding=(16, 8),
        )
        style.map(
            "Draw.TButton",
            background=[("active", "#55efc4")],
        )
        style.configure(
            "Cancel.TButton",
            background="#636e72",
            foreground="#fff",
            font=("Segoe UI", 9),
            borderwidth=0,
            padding=(12, 6),
        )
        style.map(
            "Cancel.TButton",
            background=[("active", "#b2bec3")],
        )
        style.configure(
            "Secondary.TButton",
            background=BG_INPUT,
            foreground=FG_TEXT,
            font=("Segoe UI", 9),
            borderwidth=0,
            padding=(12, 6),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", BORDER)],
        )

    # ── Layout ──────────────────────────────────────────
    def _build_layout(self):
        # Left control panel — scrollable
        panel_outer = tk.Frame(self.root, bg=BG_PANEL, width=340)
        panel_outer.pack(side=tk.LEFT, fill=tk.Y)
        panel_outer.pack_propagate(False)

        # Canvas + Scrollbar for scrollable panel
        self._panel_canvas = tk.Canvas(
            panel_outer, bg=BG_PANEL, highlightthickness=0, width=320,
        )
        self._panel_scrollbar = tk.Scrollbar(
            panel_outer, orient=tk.VERTICAL, command=self._panel_canvas.yview,
            bg=BG_INPUT, troughcolor=BG_PANEL, activebackground=ACCENT,
        )
        self._panel_canvas.configure(yscrollcommand=self._panel_scrollbar.set)

        self._panel_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._panel_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Inner frame that holds all controls
        self.panel = tk.Frame(self._panel_canvas, bg=BG_PANEL)
        self._panel_window = self._panel_canvas.create_window(
            (0, 0), window=self.panel, anchor="nw",
        )

        # Update scroll region when the inner frame changes size
        self.panel.bind("<Configure>", self._on_panel_configure)
        self._panel_canvas.bind("<Configure>", self._on_canvas_configure)

        # Mouse wheel scrolling
        self._panel_canvas.bind_all("<MouseWheel>", self._on_panel_mousewheel)

        # Right plot area
        self.plot_frame = ttk.Frame(self.root, style="Dark.TFrame")
        self.plot_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_panel()
        self._build_plot()

    def _on_panel_configure(self, event):
        """Update scroll region when panel content changes."""
        self._panel_canvas.configure(scrollregion=self._panel_canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        """Stretch inner frame to canvas width."""
        self._panel_canvas.itemconfig(self._panel_window, width=event.width)

    def _on_panel_mousewheel(self, event):
        """Scroll panel with mouse wheel."""
        # Only scroll if mouse is over the panel area
        widget = event.widget
        try:
            # Walk up parent chain to check if widget is inside panel
            w = widget
            while w:
                if w == self._panel_canvas or w == self.panel:
                    self._panel_canvas.yview_scroll(-1 * (event.delta // 120), "units")
                    return
                w = w.master
        except (AttributeError, tk.TclError):
            pass

    # ── Control Panel ───────────────────────────────────
    def _build_panel(self):
        pad = {"padx": 16, "pady": (6, 2)}

        # Title
        ttk.Label(
            self.panel, text="WaveStudio", style="Header.TLabel"
        ).pack(pady=(20, 4), padx=16, anchor="w")
        ttk.Label(
            self.panel,
            text="EE Waveform Viewer",
            style="Dark.TLabel",
            font=("Segoe UI", 9),
        ).pack(padx=16, anchor="w")

        # Separator
        sep = tk.Frame(self.panel, height=2, bg=BORDER)
        sep.pack(fill=tk.X, padx=16, pady=(14, 10))

        # ── Waveform Type ───────────────────────────────
        ttk.Label(self.panel, text="Waveform Type", style="Dark.TLabel").pack(**pad, anchor="w")

        type_frame = tk.Frame(self.panel, bg=BG_PANEL)
        type_frame.pack(padx=16, pady=(0, 6), fill=tk.X)

        self.wave_type_var = tk.StringVar(value="Sine")
        for i, wt in enumerate(WAVE_TYPES):
            rb = tk.Radiobutton(
                type_frame,
                text=wt,
                variable=self.wave_type_var,
                value=wt,
                bg=BG_PANEL,
                fg=FG_TEXT,
                selectcolor=BG_INPUT,
                activebackground=BG_PANEL,
                activeforeground=FG_TEXT,
                font=("Segoe UI", 9),
                indicatoron=True,
                cursor="hand2",
                command=self._on_wave_type_change,
            )
            rb.grid(row=0, column=i, padx=(0, 8), sticky="w")

        # ── Swap container for parametric / custom inputs ─
        self.swap_container = tk.Frame(self.panel, bg=BG_PANEL)
        self.swap_container.pack(fill=tk.X)

        # ── Parametric inputs frame ──────────────────────
        self.param_frame = tk.Frame(self.swap_container, bg=BG_PANEL)
        self.param_frame.pack(fill=tk.X)

        # ── Vpp ─────────────────────────────────────────
        ttk.Label(self.param_frame, text="Vpp  (Peak-to-Peak Voltage)", style="Dark.TLabel").pack(**pad, anchor="w")

        vpp_row = tk.Frame(self.param_frame, bg=BG_PANEL)
        vpp_row.pack(padx=16, pady=(0, 4), fill=tk.X)

        self.vpp_var = tk.StringVar(value="10")
        vpp_entry = tk.Entry(
            vpp_row,
            textvariable=self.vpp_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Consolas", 12),
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightcolor=ACCENT,
            highlightbackground=BORDER,
        )
        vpp_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6)

        # Unit dropdown (V / mV)
        self.vpp_unit_var = tk.StringVar(value="V")
        unit_menu = tk.OptionMenu(vpp_row, self.vpp_unit_var, "V", "mV")
        unit_menu.configure(
            bg=BG_INPUT, fg=FG_TEXT, activebackground=BORDER,
            activeforeground=FG_TEXT, font=("Segoe UI", 10, "bold"),
            highlightthickness=0, relief="flat", bd=0,
            indicatoron=True, width=3,
        )
        unit_menu["menu"].configure(
            bg=BG_INPUT, fg=FG_TEXT, activebackground=ACCENT,
            activeforeground="#fff", font=("Segoe UI", 10),
        )
        unit_menu.pack(side=tk.LEFT, padx=(6, 0), ipady=4)

        # ── Frequency ───────────────────────────────────
        ttk.Label(self.param_frame, text="Frequency", style="Dark.TLabel").pack(**pad, anchor="w")
        self.freq_var = tk.StringVar(value="50")
        freq_entry = tk.Entry(
            self.param_frame,
            textvariable=self.freq_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Consolas", 12),
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightcolor=ACCENT,
            highlightbackground=BORDER,
        )
        freq_entry.pack(padx=16, pady=(0, 4), fill=tk.X, ipady=6)

        ttk.Label(self.param_frame, text="Hertz (Hz)", style="Dark.TLabel",
                  font=("Segoe UI", 8)).pack(padx=18, anchor="w")

        # ── Phase ───────────────────────────────────────
        ttk.Label(self.param_frame, text="Phase Offset", style="Dark.TLabel").pack(**pad, anchor="w")
        self.phase_var = tk.StringVar(value="0")
        phase_entry = tk.Entry(
            self.param_frame,
            textvariable=self.phase_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Consolas", 12),
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightcolor=ACCENT,
            highlightbackground=BORDER,
        )
        phase_entry.pack(padx=16, pady=(0, 4), fill=tk.X, ipady=6)

        ttk.Label(self.param_frame, text="Degrees (deg)", style="Dark.TLabel",
                  font=("Segoe UI", 8)).pack(padx=18, anchor="w")

        # ── Custom draw instructions (inside swap_container, hidden by default) ─
        self.custom_frame = tk.Frame(self.swap_container, bg=BG_PANEL)
        # Not packed yet — shown only when Custom is selected

        ttk.Label(self.custom_frame, text="Freehand Drawing", style="SmallHeader.TLabel").pack(padx=16, anchor="w", pady=(6, 4))
        ttk.Label(
            self.custom_frame,
            text="Draw ONE period of your waveform.\nThe software will repeat it\nautomatically across the graph.",
            style="Dark.TLabel",
            font=("Segoe UI", 9),
            justify="left",
        ).pack(padx=16, anchor="w", pady=(0, 6))

        self.draw_btn = ttk.Button(
            self.custom_frame, text="Start Drawing", style="Draw.TButton",
            command=self._toggle_drawing_mode,
        )
        self.draw_btn.pack(padx=16, fill=tk.X, pady=(0, 4))

        self.clear_draw_btn = ttk.Button(
            self.custom_frame, text="Clear Drawing", style="Secondary.TButton",
            command=self._clear_custom_points,
        )
        self.clear_draw_btn.pack(padx=16, fill=tk.X, pady=(0, 4))

        self.draw_status_var = tk.StringVar(value="No points drawn yet")
        ttk.Label(
            self.custom_frame,
            textvariable=self.draw_status_var,
            style="Dark.TLabel",
            font=("Segoe UI", 8),
        ).pack(padx=18, anchor="w", pady=(0, 4))

        # Repeat count
        ttk.Label(self.custom_frame, text="Repeat (periods)", style="Dark.TLabel").pack(padx=16, pady=(6, 2), anchor="w")
        self.repeat_var = tk.StringVar(value="3")
        repeat_entry = tk.Entry(
            self.custom_frame,
            textvariable=self.repeat_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Consolas", 12),
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightcolor=ACCENT,
            highlightbackground=BORDER,
        )
        repeat_entry.pack(padx=16, pady=(0, 4), fill=tk.X, ipady=6)
        ttk.Label(self.custom_frame, text="Number of times to repeat the drawn period", style="Dark.TLabel",
                  font=("Segoe UI", 8)).pack(padx=18, anchor="w")

        # ── Legend Name ─────────────────────────────────
        ttk.Label(self.panel, text="Legend Name", style="Dark.TLabel").pack(**pad, anchor="w")
        self.legend_var = tk.StringVar(value="")
        legend_entry = tk.Entry(
            self.panel,
            textvariable=self.legend_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=("Consolas", 12),
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightcolor=ACCENT,
            highlightbackground=BORDER,
        )
        legend_entry.pack(padx=16, pady=(0, 4), fill=tk.X, ipady=6)

        ttk.Label(self.panel, text="Optional — auto-generated if empty", style="Dark.TLabel",
                  font=("Segoe UI", 8)).pack(padx=18, anchor="w")

        # ── Color Picker ────────────────────────────────
        sep2 = tk.Frame(self.panel, height=2, bg=BORDER)
        sep2.pack(fill=tk.X, padx=16, pady=(12, 8))

        ttk.Label(self.panel, text="Waveform Color", style="SmallHeader.TLabel").pack(padx=16, anchor="w", pady=(0, 6))

        color_frame = tk.Frame(self.panel, bg=BG_PANEL)
        color_frame.pack(padx=16, fill=tk.X)

        # Quick-pick swatches
        for i, c in enumerate(QUICK_COLORS):
            btn = tk.Button(
                color_frame,
                bg=c,
                activebackground=c,
                width=2,
                height=1,
                relief="flat",
                bd=0,
                cursor="hand2",
                command=lambda col=c: self._set_color(col),
            )
            btn.grid(row=i // 6, column=i % 6, padx=2, pady=2)

        # Custom colour button + preview
        custom_row = tk.Frame(self.panel, bg=BG_PANEL)
        custom_row.pack(padx=16, pady=(8, 0), fill=tk.X)

        self.color_preview = tk.Canvas(
            custom_row, width=28, height=28, bg=self.selected_color,
            highlightthickness=2, highlightbackground=BORDER, cursor="hand2",
        )
        self.color_preview.pack(side=tk.LEFT)
        self.color_preview.bind("<Button-1>", lambda e: self._pick_custom_color())

        ttk.Button(
            custom_row, text="Custom...", style="Secondary.TButton",
            command=self._pick_custom_color,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # ── Action buttons ──────────────────────────────
        sep3 = tk.Frame(self.panel, height=2, bg=BORDER)
        sep3.pack(fill=tk.X, padx=16, pady=(16, 10))

        self.add_btn = ttk.Button(
            self.panel, text="Add Wave", style="Accent.TButton",
            command=self._add_wave,
        )
        self.add_btn.pack(padx=16, fill=tk.X, pady=(0, 6))

        # Cancel-edit button (hidden by default)
        self.cancel_btn = ttk.Button(
            self.panel, text="Cancel Edit", style="Cancel.TButton",
            command=self._cancel_edit,
        )
        # Not packed yet — shown only during editing

        btn_row = tk.Frame(self.panel, bg=BG_PANEL)
        btn_row.pack(padx=16, fill=tk.X, pady=(0, 6))

        ttk.Button(
            btn_row, text="Undo Last", style="Secondary.TButton",
            command=self._undo_last,
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        ttk.Button(
            btn_row, text="Clear All", style="Secondary.TButton",
            command=self._clear_all,
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        # ── Oscillations slider ───────────────────────────
        sep_osc = tk.Frame(self.panel, height=2, bg=BORDER)
        sep_osc.pack(fill=tk.X, padx=16, pady=(10, 6))

        ttk.Label(self.panel, text="Oscillations in Chart", style="SmallHeader.TLabel").pack(padx=16, anchor="w")

        self.periods_var = tk.IntVar(value=3)
        osc_frame = tk.Frame(self.panel, bg=BG_PANEL)
        osc_frame.pack(padx=16, fill=tk.X, pady=(4, 2))

        self.osc_slider = tk.Scale(
            osc_frame,
            from_=1, to=20,
            orient=tk.HORIZONTAL,
            variable=self.periods_var,
            bg=BG_PANEL,
            fg=FG_TEXT,
            troughcolor=BG_INPUT,
            activebackground=ACCENT,
            highlightthickness=0,
            font=("Segoe UI", 9),
            length=200,
            sliderlength=20,
            command=self._on_oscillation_change,
        )
        self.osc_slider.pack(fill=tk.X)

        ttk.Label(self.panel, text="Number of periods shown on the chart", style="Dark.TLabel",
                  font=("Segoe UI", 8)).pack(padx=18, anchor="w")

        # ── Wave list ───────────────────────────────────
        sep4 = tk.Frame(self.panel, height=2, bg=BORDER)
        sep4.pack(fill=tk.X, padx=16, pady=(10, 6))

        ttk.Label(self.panel, text="Active Waveforms  (double-click to edit)", style="SmallHeader.TLabel").pack(padx=16, anchor="w")

        list_container = tk.Frame(self.panel, bg=BG_PANEL)
        list_container.pack(padx=16, pady=(4, 10), fill=tk.BOTH, expand=True)

        self.wave_listbox = tk.Listbox(
            list_container,
            bg=BG_INPUT,
            fg=FG_TEXT,
            font=("Consolas", 9),
            relief="flat",
            bd=0,
            highlightthickness=0,
            selectbackground=ACCENT,
            selectforeground="#fff",
        )
        self.wave_listbox.pack(fill=tk.BOTH, expand=True)
        self.wave_listbox.bind("<Double-Button-1>", self._on_listbox_double_click)

    # ── Wave type change handler ────────────────────────
    def _on_oscillation_change(self, value=None):
        """Redraw chart when oscillation count changes."""
        if self.waves and not self.drawing_mode:
            self._redraw()

    def _on_wave_type_change(self):
        """Show/hide parameter inputs vs custom drawing UI."""
        wt = self.wave_type_var.get()
        if wt == "Custom":
            self.param_frame.pack_forget()
            self.custom_frame.pack(fill=tk.X)
        else:
            self.custom_frame.pack_forget()
            self.param_frame.pack(fill=tk.X)
            # Stop drawing if active
            if self.drawing_mode:
                self._stop_drawing_mode()

    # ── Plot area ───────────────────────────────────────
    def _build_plot(self):
        self.fig = Figure(figsize=(8, 5), dpi=100, facecolor="#e8e8e8")
        self.ax = self.fig.add_subplot(111)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Toolbar
        toolbar_frame = tk.Frame(self.plot_frame, bg=BG_DARK)
        toolbar_frame.pack(fill=tk.X)
        self.toolbar = NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.toolbar.update()

        # Override the save button to export a clean chart
        self.toolbar.save_figure = self._save_clean_image

    def _save_clean_image(self, *args):
        """Save the chart without the title and with minimal borders."""
        filetypes = [
            ("PNG Image", "*.png"),
            ("JPEG Image", "*.jpg"),
            ("SVG Vector", "*.svg"),
            ("PDF Document", "*.pdf"),
            ("All Files", "*.*"),
        ]
        filepath = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=filetypes,
            title="Save Chart Image",
        )
        if not filepath:
            return

        # Temporarily hide the title
        original_title = self.ax.get_title()
        self.ax.set_title("")

        # Save with tight bounding box and white background
        self.fig.savefig(
            filepath,
            dpi=200,
            bbox_inches="tight",
            pad_inches=0.15,
            facecolor="#ffffff",
            edgecolor="none",
        )

        # Restore the title for the on-screen view
        self.ax.set_title(original_title, color=TITLE_COLOR, fontsize=14,
                          fontweight="bold", fontfamily="Segoe UI", pad=14)
        self.canvas.draw_idle()

    # ── Plotting helpers ────────────────────────────────
    def _style_axes(self):
        self.ax.set_facecolor(PLOT_BG)
        self.ax.set_xlabel("Time (s)", color=AXIS_COLOR, fontsize=11, fontfamily="Segoe UI", fontweight="bold")
        # Auto-pick Y-axis unit label
        parametric_waves = [w for w in self.waves if w.get("wave_type") != "Custom"]
        if parametric_waves and all(w.get("display_unit") == "mV" for w in parametric_waves):
            y_label = "Voltage (mV)"
        else:
            y_label = "Voltage (V)"
        self.ax.set_ylabel(y_label, color=AXIS_COLOR, fontsize=11, fontfamily="Segoe UI", fontweight="bold")
        self.ax.set_title("Waveforms", color=TITLE_COLOR, fontsize=14,
                          fontweight="bold", fontfamily="Segoe UI", pad=14)
        self.ax.tick_params(colors=TICK_COLOR, labelsize=9, direction="in", length=4)
        for spine in self.ax.spines.values():
            spine.set_color(AXIS_COLOR)
            spine.set_linewidth(1.2)
        self.ax.grid(True, color=GRID_COLOR, linestyle="-", linewidth=0.6, alpha=0.8)
        self.ax.minorticks_on()
        self.ax.grid(True, which="minor", color="#e4e4e4", linestyle=":", linewidth=0.4, alpha=0.6)

    def _draw_empty_plot(self):
        self.ax.clear()
        self._style_axes()
        self.ax.text(
            0.5, 0.5, "Add a waveform to get started",
            transform=self.ax.transAxes, ha="center", va="center",
            fontsize=14, color="#999", fontfamily="Segoe UI", fontstyle="italic",
        )
        self.canvas.draw()

    def _generate_waveform(self, w, t, all_mv):
        """Generate y-values for a parametric wave dict over time array t."""
        wave_type = w.get("wave_type", "Sine")
        vp = w["vpp"] / 2  # amplitude
        phase_rad = np.deg2rad(w["phase"])
        omega_t = 2 * np.pi * w["freq"] * t + phase_rad

        if wave_type == "Sine":
            y = vp * np.sin(omega_t)
        elif wave_type == "Square":
            y = vp * signal.square(omega_t)
        elif wave_type == "Triangle":
            y = vp * signal.sawtooth(omega_t, width=0.5)
        else:
            y = vp * np.sin(omega_t)  # fallback

        if all_mv:
            y = y * 1000
        return y

    def _redraw(self):
        self.ax.clear()
        self._style_axes()

        if not self.waves:
            self._draw_empty_plot()
            return

        # Separate parametric and custom waves
        parametric = [w for w in self.waves if w.get("wave_type") != "Custom"]
        custom = [w for w in self.waves if w.get("wave_type") == "Custom"]

        # Determine time axis from lowest frequency of parametric waves
        periods = self.periods_var.get()
        if parametric:
            min_freq = min(w["freq"] for w in parametric)
            t_end = periods / min_freq
            t = np.linspace(0, t_end, 5000)
        else:
            t = None
            t_end = None

        # If all parametric waves are in mV, plot in mV
        all_mv = bool(parametric) and all(w.get("display_unit") == "mV" for w in parametric)

        # Collect peak values for each wave (for axis markers)
        peak_values = []

        # ── Plot parametric waves ────────────────────────
        for w in parametric:
            y = self._generate_waveform(w, t, all_mv)
            disp_val = w["display_vpp"]
            disp_unit = w["display_unit"]

            y_max = float(np.max(y))
            y_min = float(np.min(y))
            peak_values.append((y_max, y_min, w["color"]))

            # Legend
            legend_name = w.get("legend_name", "").strip()
            if not legend_name:
                wtype = w.get("wave_type", "Sine")
                legend_name = f'{wtype} | {disp_val} {disp_unit}pp | {w["freq"]}Hz | phase={w["phase"]}deg'

            self.ax.plot(
                t, y,
                color=w["color"],
                linewidth=2.0,
                label=legend_name,
                alpha=0.92,
            )

        # ── Plot custom waves (tiled) ─────────────────────
        for w in custom:
            pts = w.get("custom_data", [])
            if len(pts) < 2:
                continue
            repeats = w.get("repeats", 3)

            # The stored points are normalized: x in [0, 1], y in original volts
            norm_xs = np.array([p[0] for p in pts])
            norm_ys = np.array([p[1] for p in pts])

            # Determine period length to use on the time axis
            if t_end is not None and parametric:
                # Match the parametric time scale: one period = t_end / 3
                one_period = t_end / 3.0
            else:
                one_period = 0.02  # default 20ms (50Hz equivalent)

            # Tile: repeat the normalized pattern
            all_xs = []
            all_ys = []
            for r in range(repeats):
                offset = r * one_period
                all_xs.extend(norm_xs * one_period + offset)
                all_ys.extend(norm_ys)

            total_t_end = one_period * repeats
            if t_end is None or total_t_end > t_end:
                t_end = total_t_end

            y_max = float(np.max(all_ys))
            y_min = float(np.min(all_ys))
            peak_values.append((y_max, y_min, w["color"]))

            legend_name = w.get("legend_name", "").strip()
            if not legend_name:
                legend_name = f"Custom ({repeats} periods)"

            self.ax.plot(
                all_xs, all_ys,
                color=w["color"],
                linewidth=2.5,
                label=legend_name,
                alpha=0.92,
            )

        if not peak_values:
            self._draw_empty_plot()
            return

        # ── Draw Vmax / Vmin dashed lines for each wave ──
        extra_ticks = set()
        extra_ticks.add(0.0)
        for y_max, y_min, color in peak_values:
            self.ax.axhline(y_max, color=color, linewidth=1.0, linestyle="--", alpha=0.55)
            self.ax.axhline(y_min, color=color, linewidth=1.0, linestyle="--", alpha=0.55)
            extra_ticks.add(round(y_max, 4))
            extra_ticks.add(round(y_min, 4))

        # ── Merge peak values into Y-axis ticks ──────────
        self.ax.figure.canvas.draw_idle()
        auto_ticks = list(self.ax.get_yticks())
        merged = sorted(set(round(v, 4) for v in auto_ticks) | extra_ticks)
        self.ax.set_yticks(merged)

        tick_labels = [f"{val:g}" for val in merged]
        self.ax.set_yticklabels(tick_labels)

        # Color the peak tick labels
        ytick_labels = self.ax.get_yticklabels()
        for label_obj in ytick_labels:
            try:
                val = float(label_obj.get_text())
            except (ValueError, TypeError):
                continue
            if round(val, 4) in extra_ticks and val != 0.0:
                for y_max, y_min, color in peak_values:
                    if round(val, 4) == round(y_max, 4) or round(val, 4) == round(y_min, 4):
                        label_obj.set_color(color)
                        label_obj.set_fontweight("bold")
                        break

        # Padding
        overall_max = max(v[0] for v in peak_values)
        overall_min = min(v[1] for v in peak_values)
        margin = (overall_max - overall_min) * 0.12 if overall_max != overall_min else 1.0
        self.ax.set_ylim(overall_min - margin, overall_max + margin)

        self.ax.axhline(0, color="#888", linewidth=0.5, linestyle="-")
        self.ax.legend(
            loc="upper right",
            fontsize=9,
            facecolor="#ffffff",
            edgecolor="#aaaaaa",
            labelcolor=AXIS_COLOR,
            framealpha=0.95,
            shadow=True,
            borderpad=1.0,
            handlelength=2.5,
        )
        self.canvas.draw()

    # ── Custom Drawing ──────────────────────────────────
    def _toggle_drawing_mode(self):
        if self.drawing_mode:
            self._stop_drawing_mode()
        else:
            self._start_drawing_mode()

    def _start_drawing_mode(self):
        """Enable freehand drawing on the plot — single period canvas."""
        self.drawing_mode = True
        self.draw_btn.configure(text="Stop Drawing", style="Cancel.TButton")
        self.toolbar.pack_forget()  # hide toolbar to avoid conflicts

        # Set up a 1-period canvas for drawing
        self.ax.clear()
        self._style_axes()
        self.ax.set_xlim(0, 1)  # normalized 0→1 for one period
        self.ax.set_ylim(-5, 5)
        self.ax.set_xlabel("One Period (0 to 1)", color=AXIS_COLOR, fontsize=11,
                           fontfamily="Segoe UI", fontweight="bold")
        self.ax.set_title("DRAW ONE PERIOD — click and drag", color="#e94560",
                          fontsize=13, fontweight="bold", fontfamily="Segoe UI")
        self.ax.axhline(0, color="#888", linewidth=0.8)
        # Draw existing waves faintly in background
        # Add vertical guides at 0, 0.25, 0.5, 0.75, 1.0
        for xg in [0, 0.25, 0.5, 0.75, 1.0]:
            self.ax.axvline(xg, color="#cccccc", linewidth=0.6, linestyle="--", alpha=0.5)
        self.canvas.draw()

        # Connect mouse events
        self._is_mouse_down = False
        self._draw_cid_press = self.canvas.mpl_connect("button_press_event", self._on_draw_press)
        self._draw_cid_motion = self.canvas.mpl_connect("motion_notify_event", self._on_draw_motion)
        self._draw_cid_release = self.canvas.mpl_connect("button_release_event", self._on_draw_release)

    def _stop_drawing_mode(self):
        """Disable freehand drawing."""
        self.drawing_mode = False
        self._is_mouse_down = False
        self.draw_btn.configure(text="Start Drawing", style="Draw.TButton")

        # Disconnect events
        if self._draw_cid_press:
            self.canvas.mpl_disconnect(self._draw_cid_press)
        if self._draw_cid_motion:
            self.canvas.mpl_disconnect(self._draw_cid_motion)
        if self._draw_cid_release:
            self.canvas.mpl_disconnect(self._draw_cid_release)
        self._draw_cid_press = None
        self._draw_cid_motion = None
        self._draw_cid_release = None
        self._draw_line = None

        # Restore toolbar
        self.toolbar.pack(fill=tk.X)

        # Restore title
        self._redraw() if self.waves else self._draw_empty_plot()

    def _on_draw_press(self, event):
        """Mouse button down — start collecting points."""
        if event.inaxes != self.ax:
            return
        self._is_mouse_down = True
        self.custom_points.append((event.xdata, event.ydata))
        self._update_draw_preview()

    def _on_draw_motion(self, event):
        """Mouse move while drawing."""
        if not self._is_mouse_down or event.inaxes != self.ax:
            return
        self.custom_points.append((event.xdata, event.ydata))
        self._update_draw_preview()

    def _on_draw_release(self, event):
        """Mouse button up — stop collecting for this stroke."""
        self._is_mouse_down = False
        self._update_draw_status()

    def _update_draw_preview(self):
        """Update the live preview line on the canvas — thick with dots."""
        if not self.custom_points:
            return

        xs = [p[0] for p in self.custom_points]
        ys = [p[1] for p in self.custom_points]

        if self._draw_line is not None:
            self._draw_line.set_data(xs, ys)
        else:
            self._draw_line, = self.ax.plot(
                xs, ys,
                color=self.selected_color,
                linewidth=4.0,
                alpha=0.85,
                marker="o",
                markersize=3,
                markerfacecolor=self.selected_color,
                markeredgecolor="none",
            )
        self.canvas.draw_idle()
        self._update_draw_status()

    def _update_draw_status(self):
        n = len(self.custom_points)
        self.draw_status_var.set(f"{n} points drawn")

    def _clear_custom_points(self):
        """Clear all custom drawn points."""
        self.custom_points.clear()
        self._draw_line = None
        self.draw_status_var.set("No points drawn yet")
        if self.drawing_mode:
            # Re-enter clean drawing canvas
            self._start_drawing_mode_canvas()

    def _start_drawing_mode_canvas(self):
        """Redraw the clean 1-period drawing canvas."""
        self.ax.clear()
        self._style_axes()
        self.ax.set_xlim(0, 1)
        self.ax.set_ylim(-5, 5)
        self.ax.set_xlabel("One Period (0 to 1)", color=AXIS_COLOR, fontsize=11,
                           fontfamily="Segoe UI", fontweight="bold")
        self.ax.set_title("DRAW ONE PERIOD — click and drag", color="#e94560",
                          fontsize=13, fontweight="bold", fontfamily="Segoe UI")
        self.ax.axhline(0, color="#888", linewidth=0.8)
        for xg in [0, 0.25, 0.5, 0.75, 1.0]:
            self.ax.axvline(xg, color="#cccccc", linewidth=0.6, linestyle="--", alpha=0.5)
        self._draw_line = None
        self.canvas.draw()

    # ── Actions ─────────────────────────────────────────
    def _set_color(self, color: str):
        self.selected_color = color
        self.color_preview.configure(bg=color)

    def _pick_custom_color(self):
        result = colorchooser.askcolor(
            initialcolor=self.selected_color, title="Pick Waveform Color"
        )
        if result and result[1]:
            self._set_color(result[1])

    def _validate_inputs(self):
        """Validate and return (vpp, freq, phase) or None on error."""
        try:
            vpp = float(self.vpp_var.get())
            if vpp <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Vpp", "Please enter a positive number for Vpp.")
            return None

        try:
            freq = float(self.freq_var.get())
            if freq <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Frequency", "Please enter a positive number for Frequency.")
            return None

        try:
            phase = float(self.phase_var.get())
        except ValueError:
            messagebox.showerror("Invalid Phase", "Please enter a valid number for Phase.")
            return None

        return vpp, freq, phase

    def _build_wave_dict(self, vpp, freq, phase):
        """Build a wave dict from validated inputs."""
        unit = self.vpp_unit_var.get()
        vpp_volts = vpp / 1000.0 if unit == "mV" else vpp
        legend_name = self.legend_var.get().strip()
        wave_type = self.wave_type_var.get()
        return {
            "wave_type": wave_type,
            "vpp": vpp_volts,
            "freq": freq,
            "phase": phase,
            "color": self.selected_color,
            "display_vpp": vpp,
            "display_unit": unit,
            "legend_name": legend_name,
        }

    def _build_custom_wave_dict(self):
        """Build a wave dict from custom drawn points, normalizing x to [0, 1]."""
        legend_name = self.legend_var.get().strip()

        # Validate repeat count
        try:
            repeats = int(self.repeat_var.get())
            if repeats < 1:
                repeats = 3
        except ValueError:
            repeats = 3

        # Normalize x coordinates to [0, 1]
        pts = list(self.custom_points)
        xs = [p[0] for p in pts]
        x_min, x_max = min(xs), max(xs)
        x_range = x_max - x_min if x_max != x_min else 1.0
        normalized = [(( p[0] - x_min) / x_range, p[1]) for p in pts]

        return {
            "wave_type": "Custom",
            "color": self.selected_color,
            "legend_name": legend_name,
            "custom_data": normalized,
            "repeats": repeats,
            # Placeholder values for compatibility
            "vpp": 0,
            "freq": 0,
            "phase": 0,
            "display_vpp": 0,
            "display_unit": "V",
        }

    def _refresh_listbox(self):
        """Rebuild the listbox from self.waves."""
        self.wave_listbox.delete(0, tk.END)
        for i, w in enumerate(self.waves):
            legend = w.get("legend_name", "").strip()
            wtype = w.get("wave_type", "Sine")
            if wtype == "Custom":
                reps = w.get("repeats", 3)
                display_label = legend if legend else f"Custom ({reps} periods)"
            else:
                vpp = w["display_vpp"]
                unit = w["display_unit"]
                freq = w["freq"]
                display_label = legend if legend else f"{wtype} | {vpp}{unit}pp | {freq}Hz"
            self.wave_listbox.insert(tk.END, f"  #{i+1}  |  {display_label}")
            self.wave_listbox.itemconfig(i, fg=w["color"])

    def _add_wave(self):
        # If in edit mode, redirect to update
        if self.editing_index is not None:
            self._update_wave()
            return

        wave_type = self.wave_type_var.get()

        if wave_type == "Custom":
            # Custom wave from drawn points
            if len(self.custom_points) < 2:
                messagebox.showerror("No Drawing", "Please draw a waveform on the chart first.\n\nClick 'Start Drawing', then click and drag on the chart.")
                return

            # Stop drawing mode if active
            if self.drawing_mode:
                self._stop_drawing_mode()

            wave = self._build_custom_wave_dict()
            self.waves.append(wave)
            self.custom_points.clear()
            self._draw_line = None
            self.draw_status_var.set("No points drawn yet")
        else:
            # Parametric wave
            result = self._validate_inputs()
            if result is None:
                return
            vpp, freq, phase = result
            wave = self._build_wave_dict(vpp, freq, phase)
            self.waves.append(wave)

        self._refresh_listbox()
        self._redraw()

    # ── Editing ─────────────────────────────────────────
    def _on_listbox_double_click(self, event):
        """Double-click a wave in the list to start editing it."""
        sel = self.wave_listbox.curselection()
        if not sel:
            return
        self._start_edit(sel[0])

    def _start_edit(self, index: int):
        """Load wave[index] into the input fields and switch to edit mode."""
        if index < 0 or index >= len(self.waves):
            return

        # Stop drawing mode if active
        if self.drawing_mode:
            self._stop_drawing_mode()

        self.editing_index = index
        w = self.waves[index]
        wtype = w.get("wave_type", "Sine")

        # Set wave type
        self.wave_type_var.set(wtype)
        self._on_wave_type_change()

        if wtype == "Custom":
            # Load custom points for re-drawing
            self.custom_points = list(w.get("custom_data", []))
            self.repeat_var.set(str(w.get("repeats", 3)))
            self._update_draw_status()
        else:
            # Populate parametric fields
            self.vpp_var.set(str(w["display_vpp"]))
            self.vpp_unit_var.set(w["display_unit"])
            self.freq_var.set(str(w["freq"]))
            self.phase_var.set(str(w["phase"]))

        self.legend_var.set(w.get("legend_name", ""))
        self._set_color(w["color"])

        # Switch button to "Update" mode
        self.add_btn.configure(text="Update Wave", style="Edit.TButton")

        # Show cancel button
        self.cancel_btn.pack(padx=16, fill=tk.X, pady=(0, 6),
                             after=self.add_btn)

        # Highlight the selected item
        self.wave_listbox.selection_clear(0, tk.END)
        self.wave_listbox.selection_set(index)
        self.wave_listbox.see(index)

    def _update_wave(self):
        """Apply edits to the wave at editing_index."""
        if self.editing_index is None:
            return

        wave_type = self.wave_type_var.get()

        if wave_type == "Custom":
            if len(self.custom_points) < 2:
                messagebox.showerror("No Drawing", "Please draw a waveform on the chart first.")
                return
            if self.drawing_mode:
                self._stop_drawing_mode()
            wave = self._build_custom_wave_dict()
            self.custom_points.clear()
            self._draw_line = None
            self.draw_status_var.set("No points drawn yet")
        else:
            result = self._validate_inputs()
            if result is None:
                return
            vpp, freq, phase = result
            wave = self._build_wave_dict(vpp, freq, phase)

        self.waves[self.editing_index] = wave

        self._exit_edit_mode()
        self._refresh_listbox()
        self._redraw()

    def _cancel_edit(self):
        """Cancel editing and restore the add mode."""
        self._exit_edit_mode()

    def _exit_edit_mode(self):
        """Switch back to add mode."""
        self.editing_index = None
        self.add_btn.configure(text="Add Wave", style="Accent.TButton")
        self.cancel_btn.pack_forget()
        self.wave_listbox.selection_clear(0, tk.END)

    def _undo_last(self):
        if self.editing_index is not None:
            self._exit_edit_mode()
        if self.drawing_mode:
            self._stop_drawing_mode()
        if self.waves:
            self.waves.pop()
            self.wave_listbox.delete(tk.END)
            self._redraw()

    def _clear_all(self):
        if self.editing_index is not None:
            self._exit_edit_mode()
        if self.drawing_mode:
            self._stop_drawing_mode()
        self.waves.clear()
        self.wave_listbox.delete(0, tk.END)
        self._draw_empty_plot()


# ── Entry point ─────────────────────────────────────────
def main():
    root = tk.Tk()
    root.state("zoomed")  # start maximised on Windows
    SinWaveStudio(root)
    root.mainloop()


if __name__ == "__main__":
    main()
