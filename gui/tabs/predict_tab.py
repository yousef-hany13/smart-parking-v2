#####


"""
gui/tabs/predict_tab.py — Predict Tab
======================================
ML Occupancy Predictor — Linear Regression — bar chart + history.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from config import C, ML_AVAILABLE

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    tk.Label(f, text="ML OCCUPANCY PREDICTOR - Linear Regression",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 10))

    if not ML_AVAILABLE:
        tk.Label(f,
                 text="scikit-learn not installed.\nRun: pip install scikit-learn numpy",
                 font=(C["mono"], 11), bg=C["bg"], fg=C["danger"]
                 ).pack(pady=40)
        return f

    # Buttons
    cr = tk.Frame(f, bg=C["bg"])
    cr.pack(fill="x", pady=(0, 10))
    app._btn(cr, "Retrain Model",
             lambda: _retrain(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))
    app._btn(cr, "Predict Next 12h",
             lambda: _predict(app),
             C["success"], "#fff").pack(side="left")

    # Chart area
    app.pred_chart_frame = tk.Frame(f, bg=C["bg2"], height=250, highlightthickness=0)
    app.pred_chart_frame.pack(fill="x", pady=(0, 10))
    app.pred_chart_frame.pack_propagate(False)

    if MATPLOTLIB_AVAILABLE:
        app.pred_fig = Figure(figsize=(6, 3), dpi=90, facecolor=C["bg2"])
        app.pred_ax = app.pred_fig.add_subplot(111)
        app.pred_ax.set_facecolor(C["bg2"])
        app.pred_mpl_canvas = FigureCanvasTkAgg(app.pred_fig, master=app.pred_chart_frame)
        app.pred_mpl_canvas.get_tk_widget().pack(fill="both", expand=True)
    else:
        app.pred_canvas = tk.Canvas(app.pred_chart_frame, bg=C["bg2"], highlightthickness=0)
        app.pred_canvas.pack(fill="both", expand=True)

    app.pred_info = tk.Label(f, text="",
                             font=(C["mono"], 9),
                             bg=C["bg"], fg=C["text2"])
    app.pred_info.pack(anchor="w")

    # History text
    tk.Label(f, text="HOURLY ENTRY HISTORY (from DB)",
             font=(C["mono"], 8), bg=C["bg"], fg=C["text3"]
             ).pack(anchor="w", pady=(10, 4))

    app.pred_hist = tk.Text(f, font=(C["mono"], 8),
                            bg=C["bg2"], fg=C["text2"],
                            relief="flat", state="disabled",
                            height=6, wrap="word")
    app.pred_hist.pack(fill="x")

    # Register predict function
    app._predict_fn = lambda: _predict(app)

    return f


# ══════════════════════════════════
#   ACTIONS
# ══════════════════════════════════

def _retrain(app):
    app.predictor.train(app.db)
    app._log("ML model retrained", "OK")
    _predict(app)


def _predict(app):
    if not ML_AVAILABLE:
        return
    if not app.predictor.trained:
        app.predictor.train(app.db)

    preds = app.predictor.predict_next_hours(12)
    
    if MATPLOTLIB_AVAILABLE:
        app.pred_ax.clear()
        hours = [f"{h:02d}:00" for h, _ in preds]
        vals  = [v for _, v in preds]
        
        # Plot line + area
        app.pred_ax.plot(hours, vals, marker='o', color=C["info"], linewidth=2, markersize=5)
        app.pred_ax.fill_between(hours, vals, alpha=0.3, color=C["info"])
        
        app.pred_ax.set_facecolor(C["bg2"])
        app.pred_ax.tick_params(colors=C["text3"], labelsize=8)
        app.pred_ax.spines['bottom'].set_color(C["border"])
        app.pred_ax.spines['top'].set_color(C["bg2"])
        app.pred_ax.spines['right'].set_color(C["bg2"])
        app.pred_ax.spines['left'].set_color(C["border"])
        app.pred_ax.set_title("Occupancy Prediction (Next 12 Hours)", color=C["text"], fontsize=10)
        
        # Add labels on points
        for i, v in enumerate(vals):
            app.pred_ax.annotate(str(v), (hours[i], vals[i]), xytext=(0, 5), 
                                textcoords="offset points", ha='center', color=C["text2"], fontsize=8)
        
        app.pred_fig.tight_layout()
        app.pred_mpl_canvas.draw()
    else:
        c     = app.pred_canvas
        c.delete("all")
        c.update_idletasks()
        W = c.winfo_width() or 700
        H = 220

        if not preds:
            c.create_text(W // 2, H // 2,
                          text="No predictions yet",
                          fill=C["text3"], font=(C["mono"], 12))
            return

        mx   = max(v for _, v in preds) or 1
        bw   = max(20, (W - 80) // len(preds) - 8)
        pad_x = 50
        pad_y = 20
        bar_h = H - pad_y - 50

        for i, (hour, val) in enumerate(preds):
            x   = pad_x + i * (bw + 8)
            bh  = int((val / mx) * bar_h) if mx > 0 else 0
            y0  = H - 40
            y1  = y0 - bh
            frac  = val / mx
            color = C["success"] if frac < 0.5 else C["warning"] if frac < 0.8 else C["danger"]
            c.create_rectangle(x, y1, x + bw, y0, fill=color, outline="")
            c.create_text(x + bw // 2, y0 + 12,
                          text=f"{hour:02d}h",
                          font=(C["mono"], 8), fill=C["text3"])
            c.create_text(x + bw // 2, max(y1 - 10, pad_y),
                          text=str(val),
                          font=(C["mono"], 8, "bold"), fill=color)

    peak = max(preds, key=lambda x: x[1])
    app.pred_info.configure(
        text=f"Next hour ({preds[0][0]:02d}:00): ~{preds[0][1]} entries  |  "
             f"Peak: {peak[0]:02d}:00 (~{peak[1]} entries)")

    # Hourly history
    hourly = app.db.get_hourly_entries()
    ph = app.pred_hist
    ph.configure(state="normal")
    ph.delete("1.0", "end")
    if hourly:
        for h in sorted(hourly.keys()):
            ph.insert("end", f"{h:02d}:00  {'#' * min(hourly[h], 30)}  ({hourly[h]})\n")
    else:
        ph.insert("end", "No historical data yet. Run scenarios to generate data.\n")
    ph.configure(state="disabled")