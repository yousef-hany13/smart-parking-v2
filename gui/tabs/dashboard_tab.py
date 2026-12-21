####bar charts + alerts####



"""
gui/tabs/dashboard_tab.py — Dashboard Tab
==========================================
Analytics dashboard: KPIs + bar chart per floor + recent alerts.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from config import C, NUM_FLOORS, NUM_SLOTS, FLOOR_COLORS

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import pandas as pd
    import sqlite3
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    tk.Label(f, text="ANALYTICS DASHBOARD  (Live from SQLite DB)",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 10))

    # ── KPI cards ─────────────────────────────────────────────────────────
    kpi = tk.Frame(f, bg=C["bg"])
    kpi.pack(fill="x", pady=(0, 10))
    app.kpi_vars = {}

    for col, (lbl, key, color, emoji) in enumerate([
        ("Total Entries",   "kpi_entries", C["info"],    "🚗"),
        ("Total Exits",     "kpi_exits",   C["success"], "🏁"),
        ("Avg Duration (m)","kpi_avg",     C["text"],    "⏱️"),
        ("Revenue (EGP)",   "kpi_rev",     C["warning"], "💰"),
    ]):
        kf = tk.Frame(kpi, bg=C["bg2"],
                      highlightbackground=C["border"], highlightthickness=1)
        kf.grid(row=0, column=col, sticky="ew",
                padx=(0, 10 if col < 3 else 0), pady=5)
        kpi.columnconfigure(col, weight=1)

        # Icon/Emoji + Title
        title_row = tk.Frame(kf, bg=C["bg2"])
        title_row.pack(pady=(12, 0))
        tk.Label(title_row, text=emoji, font=(C["sans"], 16), bg=C["bg2"]).pack(side="left", padx=5)
        tk.Label(title_row, text=lbl, font=(C["sans"], 9, "bold"),
                 bg=C["bg2"], fg=C["text2"]).pack(side="left")
        
        # Value
        v = tk.StringVar(value="0")
        app.kpi_vars[key] = v
        tk.Label(kf, textvariable=v,
                 font=(C["mono"], 24, "bold"),
                 bg=C["bg2"], fg=color).pack(pady=(5, 12))

    # ── Charts Area ─────────────────────────────────────────────────────────
    app.charts_frame = tk.Frame(f, bg=C["bg"])
    app.charts_frame.pack(fill="x", pady=(0, 10))
    
    # ── Bar chart (Occupancy) ──
    app.bar_frame = tk.Frame(app.charts_frame, bg=C["bg2"], height=200, highlightthickness=0)
    app.bar_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
    app.bar_frame.pack_propagate(False)
    
    # ── Line chart (Revenue) ──
    app.line_frame = tk.Frame(app.charts_frame, bg=C["bg2"], height=200, highlightthickness=0)
    app.line_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))
    app.line_frame.pack_propagate(False)

    if MATPLOTLIB_AVAILABLE:
        # Bar Chart
        app.fig_bar = Figure(figsize=(3, 2), dpi=90, facecolor=C["bg2"])
        app.ax_bar = app.fig_bar.add_subplot(111)
        app.ax_bar.set_facecolor(C["bg2"])
        app.mpl_bar = FigureCanvasTkAgg(app.fig_bar, master=app.bar_frame)
        app.mpl_bar.get_tk_widget().pack(fill="both", expand=True)
        
        # Line Chart
        app.fig_line = Figure(figsize=(3, 2), dpi=90, facecolor=C["bg2"])
        app.ax_line = app.fig_line.add_subplot(111)
        app.ax_line.set_facecolor(C["bg2"])
        app.mpl_line = FigureCanvasTkAgg(app.fig_line, master=app.line_frame)
        app.mpl_line.get_tk_widget().pack(fill="both", expand=True)
    else:
        tk.Label(app.bar_frame, text="CHARTS UNAVAILABLE", font=(C["mono"], 8), bg=C["bg2"], fg=C["danger"]).pack(expand=True)
        app.dash_canvas = tk.Canvas(app.bar_frame, bg=C["bg2"], highlightthickness=0)
        app.dash_canvas.pack(fill="both", expand=True)

    # --- Health Row ---
    h_row = tk.Frame(f, bg=C["bg"])
    h_row.pack(fill="x", pady=(0, 10))
    
    for label, text, col in [
        ("DB:",  "ACTIVE",  C["success"]),
        ("API:", "PORT 5001", C["info"]),
        ("IOT:", "SIMULATED", C["warning"])
    ]:
        box = tk.Frame(h_row, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
        box.pack(side="left", fill="both", expand=True, padx=2)
        tk.Label(box, text=label, font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]).pack(side="left", padx=4)
        tk.Label(box, text=text, font=(C["mono"], 7, "bold"), bg=C["bg2"], fg=col).pack(side="left", padx=2)

    # --- Weather Widget ---
    w_cond, w_temp = app.weather.update()
    w_emoji = app.weather.get_status_emoji()
    w_box = tk.Frame(h_row, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    w_box.pack(side="left", fill="both", expand=True, padx=2)
    tk.Label(w_box, text=f"{w_emoji} {w_cond}", font=(C["mono"], 7, "bold"), bg=C["bg2"], fg=C["text"]).pack(side="left", padx=5)
    tk.Label(w_box, text=f"{w_temp}°C", font=(C["mono"], 7), bg=C["bg2"], fg=C["warning"]).pack(side="left", padx=2)

    # ── Alerts box ────────────────────────────────────────────────────────
    tk.Label(f, text="RECENT SYSTEM ALERTS",
             font=(C["mono"], 8), bg=C["bg"], fg=C["text3"]
             ).pack(anchor="w", pady=(0, 4))

    af = tk.Frame(f, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    af.pack(fill="both", expand=True)

    app.alerts_text = tk.Text(af, font=(C["mono"], 8),
                              bg=C["bg2"], fg=C["warning"],
                              relief="flat", state="disabled",
                              height=6, wrap="word")
    app.alerts_text.pack(fill="both", expand=True, padx=8, pady=6)

    # Register draw function
    app._dashboard_draw_fn = lambda: _draw(app)

    return f


# ══════════════════════════════════
#   DRAW
# ══════════════════════════════════

def _draw(app):
    # Per-floor entry counts from heatmap
    heat_data = app.db.get_heatmap()
    per_floor = {
        fl: sum(heat_data[fl][s] for s in range(1, NUM_SLOTS + 1))
        for fl in range(1, NUM_FLOORS + 1)
    }

    if MATPLOTLIB_AVAILABLE:
        # 1. Update Bar Chart
        app.ax_bar.clear()
        floors = [f"F{fl}" for fl in per_floor.keys()]
        counts = list(per_floor.values())
        colors = [FLOOR_COLORS[fl] for fl in per_floor.keys()]
        
        bars = app.ax_bar.bar(floors, counts, color=colors, width=0.6)
        app.ax_bar.set_facecolor(C["bg2"])
        app.ax_bar.tick_params(colors=C["text3"], labelsize=8)
        app.ax_bar.spines['bottom'].set_color(C["border"])
        app.ax_bar.spines['top'].set_color(C["bg2"])
        app.ax_bar.spines['right'].set_color(C["bg2"])
        app.ax_bar.spines['left'].set_color(C["border"])
        app.ax_bar.set_title("Entries Per Floor", color=C["text2"], fontsize=9)
        
        for bar in bars:
            h = bar.get_height()
            app.ax_bar.annotate(str(h), xy=(bar.get_x() + bar.get_width()/2, h),
                                xytext=(0, 2), textcoords="offset points",
                                ha='center', va='bottom', color=C["text"], fontsize=8)
        app.mpl_bar.draw()
        
        # 2. Update Line Chart (Revenue Trend)
        app.ax_line.clear()
        history = app.db.get_pricing_history(7)
        if history:
            dates = [h['day'][-5:] for h in history] # last 5 chars (MM-DD)
            revs  = [h['total_rev'] for h in history]
            app.ax_line.plot(dates, revs, marker='o', color=C["warning"], linewidth=2, markersize=4)
            app.ax_line.fill_between(dates, revs, alpha=0.2, color=C["warning"])
        
        app.ax_line.set_facecolor(C["bg2"])
        app.ax_line.tick_params(colors=C["text3"], labelsize=8)
        app.ax_line.spines['bottom'].set_color(C["border"])
        app.ax_line.spines['top'].set_color(C["bg2"])
        app.ax_line.spines['right'].set_color(C["bg2"])
        app.ax_line.spines['left'].set_color(C["border"])
        app.ax_line.set_title("7-Day Revenue Trend", color=C["text2"], fontsize=9)
        app.mpl_line.draw()

    else:
        c = app.dash_canvas
        c.delete("all")
        c.update_idletasks()
        W = c.winfo_width() or 600
        H = 200
        mx      = max(per_floor.values(), default=1) or 1
        bar_w   = min(80, (W - 80) // NUM_FLOORS - 20)
        spacing = (W - 60) // NUM_FLOORS

        for fi, floor in enumerate(range(1, NUM_FLOORS + 1)):
            val   = per_floor[floor]
            bh    = int((val / mx) * (H - 50)) if mx > 0 else 0
            x     = 40 + fi * spacing + spacing // 2
            y0    = H - 30
            y1    = y0 - bh
            color = FLOOR_COLORS[floor]
            c.create_rectangle(x - bar_w // 2, y1, x + bar_w // 2, y0,
                                fill=color, outline="")
            c.create_text(x, y0 + 12,
                          text=f"Floor {floor}",
                          font=(C["mono"], 8), fill=C["text3"])
            c.create_text(x, max(y1 - 10, 10),
                          text=str(val),
                          font=(C["mono"], 9, "bold"), fill=color)

    # KPIs
    stats = app.db.get_stats()
    app.kpi_vars["kpi_entries"].set(str(stats["total_entries"]))
    app.kpi_vars["kpi_exits"].set(str(stats["total_exits"]))
    app.kpi_vars["kpi_avg"].set(str(stats["avg_duration"]))
    app.kpi_vars["kpi_rev"].set(str(stats["revenue"]))

    # Alerts
    alerts = app.db.get_alerts(15)
    at = app.alerts_text
    at.configure(state="normal")
    at.delete("1.0", "end")
    for row in alerts:
        at.insert("end", f"[{row['alert_time']}] {row['message']}\n")
    at.configure(state="disabled")