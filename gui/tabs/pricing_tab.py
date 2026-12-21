##################



"""
==============================================
  gui/tabs/pricing_tab.py
  Dynamic Surge Pricing — UI Tab
  Smart Parking System — Graduation Project
==============================================
  Widgets:
    • Status Card  — live rate + tier + toggle
    • Surge Banner — warning when surge predicted
    • Tier Gauge   — canvas 4-color bar + pointer
    • Fee Calculator — plate + times → breakdown
    • 7-Day History Chart — bar chart (canvas)
    • Settings Row — base fee, max mult, toggle
==============================================
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import os

from billing import export_pricing_report_pdf, export_pricing_report_excel

# ── Color palette (mirrors config.py C dict) ──────────────────────────────────
C = {
    "bg":      "#0f1117", "bg2": "#1a1d27", "bg3": "#22263a",
    "border":  "#2e3250", "text": "#e2e8f0", "text2": "#94a3b8", "text3": "#64748b",
    "success": "#22c55e", "danger": "#ef4444", "warning": "#f59e0b", "info": "#3b82f6",
    "mono":    "Courier New", "sans": "Segoe UI",
}

TIER_COLORS = {
    "normal": "#10b981",
    "medium": "#f59e0b",
    "high":   "#ef4444",
    "surge":  "#991b1b",
}

TIER_BG = {
    "normal": "#064e3b",
    "medium": "#78350f",
    "high":   "#7f1d1d",
    "surge":  "#450a0a",
}


# ══════════════════════════════════════════════
#   BUILD FUNCTION  (entry point)
# ══════════════════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    """
    Build the Dynamic Pricing tab and attach all widgets to `app`.

    Parameters:
        parent : tk.Frame  — content container from app.py
        app    : SmartParkingApp

    Returns:
        tk.Frame  — the completed tab frame
    """
    f = tk.Frame(parent, bg=C["bg"])

    # ── Title row ─────────────────────────────────────────────────────────
    title_row = tk.Frame(f, bg=C["bg"])
    title_row.pack(fill="x", pady=(4, 10))
    tk.Label(title_row,
             text="DYNAMIC SURGE PRICING ENGINE",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(side="left")

    # Engine enabled/disabled badge
    app.pricing_enabled_var = tk.BooleanVar(value=True)
    app.pricing_toggle_btn  = tk.Button(
        title_row,
        text="● ENGINE ON",
        font=(C["mono"], 8, "bold"),
        bg="#064e3b", fg=C["success"],
        relief="flat", cursor="hand2",
        command=lambda: _toggle_engine(app),
    )
    app.pricing_toggle_btn.pack(side="right")

    # ── Top row: Status Card + Tier Gauge ─────────────────────────────────
    top = tk.Frame(f, bg=C["bg"])
    top.pack(fill="x", pady=(0, 8))
    top.columnconfigure(0, weight=2)
    top.columnconfigure(1, weight=3)

    _build_status_card(top, app)
    _build_tier_gauge(top, app)

    # ── Surge Banner (hidden until surge predicted) ────────────────────────
    app.surge_banner = tk.Label(
        f,
        text="",
        font=(C["mono"], 9, "bold"),
        bg="#450a0a", fg="#ef4444",
        relief="flat", pady=6,
    )
    # Don't pack yet — shown dynamically by _refresh_pricing()

    # ── Middle row: Fee Calculator + 7-Day History ────────────────────────
    mid = tk.Frame(f, bg=C["bg"])
    mid.pack(fill="both", expand=True, pady=(0, 8))
    mid.columnconfigure(0, weight=1)
    mid.columnconfigure(1, weight=1)

    _build_fee_calculator(mid, app)
    _build_history_chart(mid, app)

    # ── Settings row ──────────────────────────────────────────────────────
    _build_settings_section(f, app)

    # ── Register refresh delegate ─────────────────────────────────────────
    app._pricing_refresh_fn = lambda: _refresh_pricing(app)

    # ── Initial draw ──────────────────────────────────────────────────────
    f.after(100, lambda: _refresh_pricing(app))

    return f


# ══════════════════════════════════════════════
#   STATUS CARD
# ══════════════════════════════════════════════

def _build_status_card(parent, app):
    card = tk.Frame(
        parent, bg=C["bg2"],
        highlightbackground=C["border"], highlightthickness=1,
    )
    card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

    tk.Label(card, text="LIVE RATE",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=14, pady=(12, 0))

    app.pricing_rate_lbl = tk.Label(
        card, text="5.00 EGP/h",
        font=(C["mono"], 28, "bold"),
        bg=C["bg2"], fg=C["success"],
    )
    app.pricing_rate_lbl.pack(padx=14, pady=(4, 0))

    app.pricing_tier_lbl = tk.Label(
        card, text="🟢 NORMAL",
        font=(C["sans"], 10, "bold"),
        bg=C["bg2"], fg=C["success"],
    )
    app.pricing_tier_lbl.pack(padx=14)

    app.pricing_mult_lbl = tk.Label(
        card, text="Multiplier: 1.0x",
        font=(C["mono"], 8),
        bg=C["bg2"], fg=C["text3"],
    )
    app.pricing_mult_lbl.pack(padx=14, pady=(0, 4))

    app.pricing_occ_lbl = tk.Label(
        card, text="Occupancy: 0%",
        font=(C["mono"], 8),
        bg=C["bg2"], fg=C["text2"],
    )
    app.pricing_occ_lbl.pack(padx=14, pady=(0, 12))


# ══════════════════════════════════════════════
#   TIER GAUGE  (Canvas)
# ══════════════════════════════════════════════

def _build_tier_gauge(parent, app):
    card = tk.Frame(
        parent, bg=C["bg2"],
        highlightbackground=C["border"], highlightthickness=1,
    )
    card.grid(row=0, column=1, sticky="nsew")

    tk.Label(card, text="OCCUPANCY GAUGE",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=14, pady=(12, 4))

    app.gauge_canvas = tk.Canvas(
        card, bg=C["bg2"], height=90,
        highlightthickness=0,
    )
    app.gauge_canvas.pack(fill="x", padx=14, pady=(0, 8))
    app.gauge_canvas.bind("<Configure>", lambda e: _draw_gauge(app))

    # Legend
    leg = tk.Frame(card, bg=C["bg2"])
    leg.pack(fill="x", padx=14, pady=(0, 10))
    for label, color in [
        ("0–50%  Normal 1.0x", TIER_COLORS["normal"]),
        ("50–75% Medium 1.6x", TIER_COLORS["medium"]),
        ("75–90% High   2.4x", TIER_COLORS["high"]),
        ("90%+   Surge  3.6x", TIER_COLORS["surge"]),
    ]:
        row = tk.Frame(leg, bg=C["bg2"])
        row.pack(anchor="w")
        tk.Frame(row, bg=color, width=12, height=12).pack(side="left", padx=(0, 6))
        tk.Label(row, text=label, font=(C["mono"], 7),
                 bg=C["bg2"], fg=C["text3"]).pack(side="left")


def _draw_gauge(app):
    """Redraw the 4-color occupancy bar with moving pointer."""
    c = app.gauge_canvas
    c.delete("all")
    c.update_idletasks()
    W = c.winfo_width() or 500
    H = 90
    bar_y0, bar_y1 = 30, 56
    pad = 10

    # ── 4-color segments ──────────────────────────────────────────────────
    segments = [
        (0,   50,  TIER_COLORS["normal"]),
        (50,  75,  TIER_COLORS["medium"]),
        (75,  90,  TIER_COLORS["high"]),
        (90,  100, TIER_COLORS["surge"]),
    ]
    bar_w = W - pad * 2
    for lo, hi, color in segments:
        x0 = pad + int(lo  / 100 * bar_w)
        x1 = pad + int(hi  / 100 * bar_w)
        c.create_rectangle(x0, bar_y0, x1, bar_y1, fill=color, outline="")

    # ── Tick labels ───────────────────────────────────────────────────────
    for pct, label in [(0, "0%"), (50, "50%"), (75, "75%"), (90, "90%"), (100, "100%")]:
        x = pad + int(pct / 100 * bar_w)
        c.create_line(x, bar_y1, x, bar_y1 + 6, fill=C["text3"], width=1)
        c.create_text(x, bar_y1 + 14, text=label,
                      font=(C["mono"], 7), fill=C["text3"], anchor="n")

    # ── Moving pointer ────────────────────────────────────────────────────
    try:
        occ_pct = getattr(app, "_pricing_occ_pct", 0.0)
    except Exception:
        occ_pct = 0.0
    px = pad + int(min(occ_pct, 100) / 100 * bar_w)
    c.create_polygon(px - 7, bar_y0 - 4,
                     px + 7, bar_y0 - 4,
                     px,     bar_y0 + 6,
                     fill=C["text"], outline="")
    c.create_text(px, bar_y0 - 14,
                  text=f"{occ_pct:.0f}%",
                  font=(C["mono"], 8, "bold"), fill=C["text"])


# ══════════════════════════════════════════════
#   FEE CALCULATOR
# ══════════════════════════════════════════════

def _build_fee_calculator(parent, app):
    card = tk.Frame(
        parent, bg=C["bg2"],
        highlightbackground=C["border"], highlightthickness=1,
    )
    card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

    tk.Label(card, text="FEE CALCULATOR",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]
             ).pack(anchor="w", padx=14, pady=(10, 6))

    # ── Input fields ──────────────────────────────────────────────────────
    app.calc_vars = {}
    now_str  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    defaults = [
        ("Plate Number:",  "calc_plate",  "ABC-123"),
        ("Entry Time:",    "calc_entry",  now_str),
        ("Exit Time:",     "calc_exit",   now_str),
    ]
    for lbl_txt, key, default in defaults:
        row = tk.Frame(card, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=lbl_txt, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"], width=14, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.calc_vars[key] = v
        tk.Entry(row, textvariable=v, font=(C["mono"], 9),
                 bg=C["bg3"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", width=22).pack(side="left", ipady=3)

    # Vehicle type
    row_vtype = tk.Frame(card, bg=C["bg2"])
    row_vtype.pack(fill="x", padx=14, pady=(0, 6))
    tk.Label(row_vtype, text="Vehicle Type:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"], width=14, anchor="w").pack(side="left")
    
    app.calc_vars["calc_vtype"] = tk.StringVar(value="car")
    vtype_cb = ttk.Combobox(row_vtype, textvariable=app.calc_vars["calc_vtype"],
                            values=["bike", "car", "truck"], width=10, state="readonly")
    vtype_cb.pack(side="left")

    # Occupancy override
    row_occ = tk.Frame(card, bg=C["bg2"])
    row_occ.pack(fill="x", padx=14, pady=(0, 6))
    tk.Label(row_occ, text="Occupancy %:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"], width=14, anchor="w").pack(side="left")
    app.calc_vars["calc_occ"] = tk.StringVar(value="0")
    tk.Entry(row_occ, textvariable=app.calc_vars["calc_occ"],
             font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=8).pack(side="left", ipady=3)
    tk.Label(row_occ, text="(0–100)", font=(C["mono"], 7),
             bg=C["bg2"], fg=C["text3"]).pack(side="left", padx=4)

    # VIP checkbox
    app.calc_vip_var = tk.BooleanVar(value=False)
    tk.Checkbutton(card, text="VIP Plate (20% off)",
                   variable=app.calc_vip_var,
                   font=(C["sans"], 9),
                   bg=C["bg2"], fg=C["text2"],
                   selectcolor=C["bg3"],
                   activebackground=C["bg2"]).pack(anchor="w", padx=14, pady=(0, 4))

    # Calculate button
    tk.Button(card, text="▶  CALCULATE FEE",
              font=(C["mono"], 9, "bold"),
              bg=C["info"], fg="#fff",
              relief="flat", cursor="hand2", pady=5,
              command=lambda: _do_calculate(app)
              ).pack(fill="x", padx=14, pady=(0, 8))

    # ── Breakdown output ──────────────────────────────────────────────────
    tk.Label(card, text="BREAKDOWN", font=(C["mono"], 7),
             bg=C["bg2"], fg=C["text3"]).pack(anchor="w", padx=14)
    app.calc_result = tk.Text(
        card, font=(C["mono"], 8),
        bg=C["bg3"], fg=C["text2"],
        relief="flat", state="disabled",
        height=8, wrap="word",
    )
    app.calc_result.pack(fill="both", expand=True, padx=14, pady=(4, 12))
    app.calc_result.tag_configure("total", foreground=C["success"],
                                  font=(C["mono"], 10, "bold"))
    app.calc_result.tag_configure("disc",  foreground=C["warning"])
    app.calc_result.tag_configure("tier",  foreground=C["info"])


def _do_calculate(app):
    """Run the fee calculation and display the breakdown."""
    try:
        plate    = app.calc_vars["calc_plate"].get().strip().upper()
        entry    = app.calc_vars["calc_entry"].get().strip()
        exit_    = app.calc_vars["calc_exit"].get().strip()
        occ_pct  = float(app.calc_vars["calc_occ"].get().strip() or "0")
        is_vip   = app.calc_vip_var.get()
        vtype    = app.calc_vars["calc_vtype"].get().lower()

        engine = getattr(app, "pricing_engine", None)
        if not engine:
            messagebox.showwarning("Engine", "Pricing engine not attached to app.")
            return

        has_pre = engine.has_confirmed_booking(plate, app.db)
        result  = engine.calculate_dynamic_fee(
            entry_time=entry, exit_time=exit_,
            plate=plate, is_vip=is_vip,
            db=app.db, occupancy_pct=occ_pct,
            has_prebooking=has_pre,
            vtype=vtype
        )

        txt = app.calc_result
        txt.configure(state="normal")
        txt.delete("1.0", "end")

        for line in result["breakdown"]:
            if "TOTAL" in line:
                txt.insert("end", line + "\n", "total")
            elif "disc" in line.lower() or "discount" in line.lower():
                txt.insert("end", line + "\n", "disc")
            elif "Tier" in line or "Multiplier" in line:
                txt.insert("end", line + "\n", "tier")
            else:
                txt.insert("end", line + "\n")

        if result["savings"] < 0:
            txt.insert("end",
                        f"\n✅ You save {abs(result['savings'])} EGP vs normal rate!\n",
                        "disc")
        elif result["savings"] > 0:
            txt.insert("end",
                        f"\n⚠️ Surge adds {result['savings']} EGP vs normal rate.\n",
                        "tier")

        txt.configure(state="disabled")

        # Log to pricing_log table
        engine.log_pricing_decision(
            app.db, plate, entry, exit_, occ_pct, result
        )
        app._log(
            f"Calc: {plate} | {result['duration_m']}min | "
            f"{result['tier'].upper()} {result['multiplier']}x | "
            f"{result['final_fee']} EGP",
            "INFO"
        )
    except ValueError as e:
        messagebox.showwarning("Input Error",
                               f"Check your input values.\n{e}")
    except Exception as e:
        messagebox.showerror("Error", str(e))


# ══════════════════════════════════════════════
#   7-DAY HISTORY CHART
# ══════════════════════════════════════════════

def _build_history_chart(parent, app):
    card = tk.Frame(
        parent, bg=C["bg2"],
        highlightbackground=C["border"], highlightthickness=1,
    )
    card.grid(row=0, column=1, sticky="nsew")

    hdr = tk.Frame(card, bg=C["bg2"])
    hdr.pack(fill="x", padx=14, pady=(10, 4))
    tk.Label(hdr, text="7-DAY PRICING HISTORY",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(side="left")
             
    # New Export Buttons
    if hasattr(app, "_btn"):
        app._btn(hdr, "PDF", lambda: _export_pdf(app), C["bg3"], C["info"]).pack(side="right", padx=(4, 0))
        app._btn(hdr, "Excel", lambda: _export_excel(app), C["bg3"], C["success"]).pack(side="right", padx=(4, 0))

    tk.Button(hdr, text="↻ Refresh",
              font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"],
              relief="flat", cursor="hand2",
              command=lambda: _draw_history(app)).pack(side="right", padx=(0, 4))

    app.history_canvas = tk.Canvas(
        card, bg=C["bg2"], height=180,
        highlightthickness=0,
    )
    app.history_canvas.pack(fill="both", expand=True, padx=14, pady=(0, 6))
    app.history_canvas.bind("<Configure>", lambda e: _draw_history(app))

    app.history_info = tk.Label(
        card, text="", font=(C["mono"], 7),
        bg=C["bg2"], fg=C["text3"],
    )
    app.history_info.pack(anchor="w", padx=14, pady=(0, 8))


def _draw_history(app):
    """Draw the 7-day avg-multiplier bar chart."""
    c = app.history_canvas
    c.delete("all")
    c.update_idletasks()
    W = c.winfo_width()  or 400
    H = c.winfo_height() or 180

    engine = getattr(app, "pricing_engine", None)
    if not engine:
        c.create_text(W // 2, H // 2, text="Engine not available",
                      fill=C["text3"], font=(C["mono"], 10))
        return

    history = engine.get_pricing_history(app.db, days=7)

    if not history:
        c.create_text(W // 2, H // 2,
                      text="No pricing history yet.\nRun the Fee Calculator to generate data.",
                      fill=C["text3"], font=(C["mono"], 9),
                      justify="center")
        return

    pad_x, pad_y = 40, 16
    bar_area_h   = H - pad_y - 36
    n            = len(history)
    bar_w        = max(16, (W - pad_x * 2) // n - 8)
    spacing      = (W - pad_x * 2) // n
    max_mult     = max(r["avg_multiplier"] for r in history) or 1.0

    for i, rec in enumerate(history):
        x      = pad_x + i * spacing + spacing // 2
        mult   = rec["avg_multiplier"]
        bh     = int((mult / max_mult) * bar_area_h) if max_mult > 0 else 0
        y0     = H - 30
        y1     = y0 - max(bh, 4)
        color  = TIER_COLORS.get(rec["avg_tier"], TIER_COLORS["normal"])

        c.create_rectangle(x - bar_w // 2, y1, x + bar_w // 2, y0,
                           fill=color, outline="")
        c.create_text(x, y0 + 10, text=rec["date"][-5:],
                      font=(C["mono"], 7), fill=C["text3"])
        c.create_text(x, max(y1 - 10, pad_y),
                      text=f"{mult}x",
                      font=(C["mono"], 7, "bold"), fill=color)

    # Baseline at 1.0x
    baseline_y = H - 30 - int((1.0 / max_mult) * bar_area_h)
    c.create_line(pad_x, baseline_y, W - pad_x, baseline_y,
                  fill=C["text3"], dash=(4, 4), width=1)
    c.create_text(pad_x - 4, baseline_y, text="1x",
                  font=(C["mono"], 7), fill=C["text3"], anchor="e")

    total_rev = sum(r["revenue"] for r in history)
    app.history_info.configure(
        text=f"7-day revenue: {round(total_rev, 2)} EGP   "
             f"|   avg multiplier: {round(sum(r['avg_multiplier'] for r in history) / len(history), 2)}x"
    )

def _export_pdf(app):
    history = app.db.get_pricing_history_full(30)
    if not history:
        messagebox.showinfo("Empty", "No data to export.")
        return
    path = export_pricing_report_pdf(history)
    if path:
        app._log(f"Pricing PDF saved: {path}", "OK")
        messagebox.showinfo("Exported", f"PDF saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library", "reportlab not installed.")

def _export_excel(app):
    history = app.db.get_pricing_history_full(30)
    if not history:
        messagebox.showinfo("Empty", "No data to export.")
        return
    path = export_pricing_report_excel(history)
    if path:
        app._log(f"Pricing Excel saved: {path}", "OK")
        messagebox.showinfo("Exported", f"Excel saved to:\n{os.path.abspath(path)}")
    else:
        messagebox.showwarning("Missing Library", "openpyxl not installed.")


# ══════════════════════════════════════════════
#   SETTINGS SECTION
# ══════════════════════════════════════════════

def _build_settings_section(parent, app):
    sec = tk.Frame(
        parent, bg=C["bg2"],
        highlightbackground=C["border"], highlightthickness=1,
    )
    sec.pack(fill="x", pady=(0, 8))
    sec.columnconfigure(1, weight=1)
    sec.columnconfigure(3, weight=1)

    tk.Label(sec, text="PRICING SETTINGS",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]
             ).grid(row=0, column=0, columnspan=6,
                    sticky="w", padx=14, pady=(10, 6))

    # Base fee
    tk.Label(sec, text="Base fee (EGP/h):", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).grid(row=1, column=0, sticky="w", padx=14)
    app.pricing_vars = {}
    app.pricing_vars["base_fee"] = tk.StringVar(value="5.0")

    engine = getattr(app, "pricing_engine", None)
    if engine:
        app.pricing_vars["base_fee"].set(str(engine.BASE_FEE))

    tk.Entry(sec, textvariable=app.pricing_vars["base_fee"],
             font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=8
             ).grid(row=1, column=1, sticky="w", padx=(4, 20), ipady=3)

    # Max multiplier (read-only info)
    tk.Label(sec, text="Max multiplier:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).grid(row=1, column=2, sticky="w")
    tk.Label(sec, text="3.6x  (Surge tier)",
             font=(C["mono"], 9), bg=C["bg2"], fg=C["warning"]
             ).grid(row=1, column=3, sticky="w", padx=(4, 20))

    # Loyalty threshold
    tk.Label(sec, text="Loyalty threshold (visits/wk):", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).grid(row=2, column=0, sticky="w",
                                               padx=14, pady=(4, 0))
    app.pricing_vars["loyalty_th"] = tk.StringVar(value="3")
    tk.Entry(sec, textvariable=app.pricing_vars["loyalty_th"],
             font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=4
             ).grid(row=2, column=1, sticky="w", padx=(4, 20), pady=(4, 0), ipady=3)

    # Prebooking discount
    tk.Label(sec, text="Pre-booking discount %:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).grid(row=2, column=2, sticky="w", pady=(4, 0))
    app.pricing_vars["pre_disc"] = tk.StringVar(value="10")
    tk.Entry(sec, textvariable=app.pricing_vars["pre_disc"],
             font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
             insertbackground=C["text"], relief="flat", width=4
             ).grid(row=2, column=3, sticky="w", padx=(4, 20), pady=(4, 0), ipady=3)

    # Apply button
    tk.Button(sec, text="Apply Settings",
              font=(C["mono"], 9, "bold"),
              bg=C["info"], fg="#fff",
              relief="flat", cursor="hand2", padx=16, pady=5,
              command=lambda: _apply_settings(app)
              ).grid(row=1, column=4, rowspan=2,
                     sticky="e", padx=14, pady=(0, 4))

    tk.Frame(sec, height=8, bg=C["bg2"]).grid(row=3, column=0)


def _apply_settings(app):
    """Write settings back to the engine instance."""
    engine = getattr(app, "pricing_engine", None)
    if not engine:
        messagebox.showwarning("Engine", "No pricing engine attached.")
        return
    try:
        engine.BASE_FEE          = float(app.pricing_vars["base_fee"].get())
        engine.LOYALTY_THRESHOLD = int(app.pricing_vars["loyalty_th"].get())
        engine.PREBOOKING_DISC   = float(app.pricing_vars["pre_disc"].get()) / 100
        app._log(
            f"Pricing settings updated: base={engine.BASE_FEE} EGP/h  "
            f"loyalty_th={engine.LOYALTY_THRESHOLD}  "
            f"pre_disc={int(engine.PREBOOKING_DISC*100)}%",
            "OK"
        )
        _refresh_pricing(app)
    except ValueError:
        messagebox.showwarning("Invalid", "Enter valid numbers.")


# ══════════════════════════════════════════════
#   TOGGLE ENGINE ON/OFF
# ══════════════════════════════════════════════

def _toggle_engine(app):
    engine = getattr(app, "pricing_engine", None)
    if not engine:
        return
    engine.enabled = not engine.enabled
    if engine.enabled:
        app.pricing_toggle_btn.configure(
            text="● ENGINE ON", bg="#064e3b", fg=C["success"])
        app._log("Dynamic pricing ENABLED", "OK")
    else:
        app.pricing_toggle_btn.configure(
            text="○ ENGINE OFF", bg=C["bg3"], fg=C["text3"])
        app._log("Dynamic pricing DISABLED — flat rate active", "INFO")
    _refresh_pricing(app)


# ══════════════════════════════════════════════
#   REFRESH  (called on tab switch + by app)
# ══════════════════════════════════════════════

def _refresh_pricing(app):
    """
    Pull live occupancy from app.building, update all widgets.
    Called by app._pricing_refresh_fn() on every tab switch.
    """
    try:
        from config import NUM_FLOORS, NUM_SLOTS
        engine = getattr(app, "pricing_engine", None)
        if not engine:
            return

        # ── Compute current occupancy ──────────────────────────────────
        total    = NUM_FLOORS * NUM_SLOTS

        building = getattr(app, "building", {})
        occupied = sum(
            1 for f in building.values()
            for s in f.values()
            if s.get("status") == "OCCUPIED"
        )
        occ_pct = round((occupied / total) * 100, 1)
        app._pricing_occ_pct = occ_pct

        tier = engine.get_current_tier(occ_pct)
        color = tier["color"]

        # ── Status card ────────────────────────────────────────────────
        rate_str = f"{tier['current_rate']:.2f} EGP/h"
        if not engine.enabled:
            rate_str = f"{engine.BASE_FEE:.2f} EGP/h"
            color    = C["text3"]

        app.pricing_rate_lbl.configure(text=rate_str, fg=color)
        app.pricing_tier_lbl.configure(
            text=f"{tier['emoji']} {tier['label'].upper()}",
            fg=color,
        )
        app.pricing_mult_lbl.configure(
            text=f"Multiplier: {tier['multiplier']}x" if engine.enabled else "Multiplier: 1.0x (off)",
            fg=color,
        )
        app.pricing_occ_lbl.configure(
            text=f"Occupancy: {occ_pct}%  ({occupied}/{total} slots)",
        )

        # Card background
        bg = TIER_BG.get(tier["label"], C["bg2"])
        if not engine.enabled:
            bg = C["bg2"]
        app.pricing_rate_lbl.master.configure(bg=bg)
        for w in app.pricing_rate_lbl.master.winfo_children():
            try:
                w.configure(bg=bg)
            except Exception:
                pass

        # ── Gauge ──────────────────────────────────────────────────────
        _draw_gauge(app)

        # ── Surge banner ───────────────────────────────────────────────
        predictor = getattr(app, "predictor", None)
        if predictor and engine.enabled:
            surge_info = engine.predict_upcoming_surge(predictor, app.db, current_occ_pct=occ_pct)
            if surge_info["surge_expected"]:
                app.surge_banner.configure(text=f"  {surge_info['message']}  ")
                app.surge_banner.pack(fill="x", pady=(0, 6), before=app.surge_banner.master.winfo_children()[2])
            else:
                app.surge_banner.pack_forget()
        else:
            app.surge_banner.pack_forget()

        # ── Default occupancy in calculator ───────────────────────────
        if hasattr(app, "calc_vars"):
            app.calc_vars["calc_occ"].set(str(occ_pct))

        # ── History chart ──────────────────────────────────────────────
        _draw_history(app)

    except Exception:
        pass