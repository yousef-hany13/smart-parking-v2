######### booking form####S


"""
gui/tabs/booking_tab.py — Booking Dashboard
======================================
Pre-booking system with AI routing and cross-platform dashboard.
Displays manual, web, and mobile bookings in real-time.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
from datetime import datetime

from config import C, NUM_FLOORS, VIP_PLATES
from core import ai_route
from billing import generate_booking_confirmation_pdf


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])

    # Header
    hdr = tk.Frame(f, bg=C["bg"])
    hdr.pack(fill="x", pady=(4, 10))
    tk.Label(hdr, text="BOOKING DASHBOARD",
             font=(C["mono"], 10, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(side="left")
    
    app.bk_live_lbl = tk.Label(hdr, text="● LIVE SYNC ACTIVE",
                                font=(C["mono"], 8, "bold"),
                                bg=C["bg"], fg=C["success"])
    app.bk_live_lbl.pack(side="right")

    # KPI Row
    kpi_frame = tk.Frame(f, bg=C["bg"])
    kpi_frame.pack(fill="x", pady=(0, 10))
    kpi_frame.columnconfigure((0,1,2,3), weight=1)

    app.bk_stats = {}
    _create_kpi_card(kpi_frame, 0, "TOTAL", "0", C["info"], app, "total")
    _create_kpi_card(kpi_frame, 1, "MANUAL", "0", C["text2"], app, "manual")
    _create_kpi_card(kpi_frame, 2, "WEB", "0", "#3b82f6", app, "web")
    _create_kpi_card(kpi_frame, 3, "MOBILE", "0", "#a855f7", app, "mobile")

    # Main area (Form + List)
    main = tk.Frame(f, bg=C["bg"])
    main.pack(fill="both", expand=True)
    main.columnconfigure(0, weight=2) # Form
    main.columnconfigure(1, weight=3) # List

    _build_form(main, app)
    _build_bookings_list(main, app)

    # Register refresh function
    app._bookings_refresh_fn = lambda: _refresh(app)
    
    # Initial load
    f.after(100, lambda: _refresh(app))

    return f

def _create_kpi_card(parent, col, label, val, color, app, key):
    card = tk.Frame(parent, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    card.grid(row=0, column=col, padx=4, sticky="nsew")
    
    tk.Label(card, text=label, font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]).pack(pady=(8,0))
    lbl = tk.Label(card, text=val, font=(C["mono"], 16, "bold"), bg=C["bg2"], fg=color)
    lbl.pack(pady=(2,8))
    app.bk_stats[key] = lbl

# ══════════════════════════════════
#   FORM
# ══════════════════════════════════

def _build_form(parent, app):
    form_container = tk.Frame(parent, bg=C["bg"])
    form_container.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
    
    tk.Label(form_container, text="NEW RESERVATION",
             font=(C["mono"], 8, "bold"), bg=C["bg"], fg=C["text3"]).pack(anchor="w", pady=(0, 4))

    form = tk.Frame(form_container, bg=C["bg2"],
                    highlightbackground=C["border"], highlightthickness=1)
    form.pack(fill="x")

    app.bk_vars = {}
    for r, (lbl, key, default) in enumerate([
        ("Plate Number:",       "bk_plate",  ""),
        ("Arrival (HH:MM):",   "bk_arrive", datetime.now().strftime("%H:%M")),
        ("Departure (HH:MM):", "bk_depart", "23:59"),
    ]):
        tk.Label(form, text=lbl, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"]
                 ).grid(row=r, column=0, sticky="w", padx=14, pady=8)
        v = tk.StringVar(value=default)
        app.bk_vars[key] = v
        tk.Entry(form, textvariable=v,
                 font=(C["mono"], 10), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=14
                 ).grid(row=r, column=1, padx=8, pady=8, ipady=3)

    tk.Label(form, text="Floor Pref.:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]
             ).grid(row=3, column=0, sticky="w", padx=14, pady=8)
    app.bk_floor = tk.StringVar(value="Any")
    ttk.Combobox(form, textvariable=app.bk_floor,
                 values=["Any"] + [str(i) for i in range(1, NUM_FLOORS + 1)],
                 width=6, state="readonly"
                 ).grid(row=3, column=1, padx=8, pady=8, sticky="w")

    btn_row = tk.Frame(form, bg=C["bg2"])
    btn_row.grid(row=4, column=0, columnspan=2, padx=14, pady=(10, 15), sticky="ew")
    
    app._btn(btn_row, "Confirm Booking",
             lambda: _do_booking(app),
             C["success"], "#fff"
             ).pack(fill="x", pady=(0, 6))

    app._btn(btn_row, "Export Excel Report",
             lambda: _do_report(app),
             C["bg3"], C["text"]
             ).pack(fill="x")

def _do_report(app):
    rows = app.db.get_bookings(500)
    if not rows:
        messagebox.showinfo("Report", "No bookings found.")
        return
        
    try:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        filename = f"bookings_full_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
        df.to_excel(filename, index=False)
        messagebox.showinfo("Success", f"Report saved:\n{filename}")
    except Exception as e:
        messagebox.showerror("Error", str(e))


# ══════════════════════════════════
#   BOOKINGS DASHBOARD LIST
# ══════════════════════════════════

def _build_bookings_list(parent, app):
    list_container = tk.Frame(parent, bg=C["bg"])
    list_container.grid(row=0, column=1, sticky="nsew")
    
    tk.Label(list_container, text="RECENT ACTIVITY (WEB / MOBILE / MANUAL)",
             font=(C["mono"], 8, "bold"), bg=C["bg"], fg=C["text3"]).pack(anchor="w", pady=(0, 4))

    bf = tk.Frame(list_container, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    bf.pack(fill="both", expand=True)

    # Use Treeview for better dashboard feel
    cols = ("plate", "time", "loc", "src", "status")
    app.bk_tree = ttk.Treeview(bf, columns=cols, show="headings", style="Dark.Treeview", height=12)
    
    app.bk_tree.heading("plate",  text="PLATE")
    app.bk_tree.heading("time",   text="SCHEDULE")
    app.bk_tree.heading("loc",    text="LOCATION")
    app.bk_tree.heading("src",    text="SOURCE")
    app.bk_tree.heading("status", text="STAT")

    app.bk_tree.column("plate",  width=80,  anchor="center")
    app.bk_tree.column("time",   width=120, anchor="center")
    app.bk_tree.column("loc",    width=70,  anchor="center")
    app.bk_tree.column("src",    width=70,  anchor="center")
    app.bk_tree.column("status", width=50,  anchor="center")

    app.bk_tree.pack(fill="both", expand=True)
    
    # Scrollbar
    sb = ttk.Scrollbar(bf, orient="vertical", command=app.bk_tree.yview)
    app.bk_tree.configure(yscroll=sb.set)
    sb.pack(side="right", fill="y")

# ══════════════════════════════════
#   ACTIONS
# ══════════════════════════════════

def _do_booking(app):
    plate  = app.bk_vars["bk_plate"].get().strip().upper()
    arrive = app.bk_vars["bk_arrive"].get().strip()
    depart = app.bk_vars["bk_depart"].get().strip()
    fp     = app.bk_floor.get()

    if not plate:
        messagebox.showwarning("Missing", "Enter a plate number.")
        return

    pref_floor = int(fp) if fp != "Any" else 1
    result = ai_route(app.building, plate, pref_floor)

    if result:
        floor, slot = result
        app.building[floor][slot]["reserved"] = True
        msg = f"Manual Booking: {plate} F{floor}S{slot}"
    else:
        floor, slot = None, None
        msg = f"Booking Failed: No space for {plate}"

    app.db.add_booking(plate, floor, slot, arrive, depart, result is not None, source="Manual")
    _refresh(app)
    app._log(msg, "OK" if result else "ERR")
    
    if result:
        app._refresh()
        if messagebox.askyesno("PDF", "Generate receipt?"):
            generate_booking_confirmation_pdf(plate, floor, slot, arrive, depart)
        # Clear form
        app.bk_vars["bk_plate"].set("")

def _refresh(app):
    """Update KPI stats and Treeview."""
    rows = app.db.get_bookings(50)
    
    # Update Stats
    total = len(rows)
    manual = sum(1 for r in rows if "source" in r.keys() and r["source"] == "Manual")
    web    = sum(1 for r in rows if "source" in r.keys() and r["source"] == "Web")
    mobile = sum(1 for r in rows if "source" in r.keys() and r["source"] == "Mobile")
    
    app.bk_stats["total"].configure(text=str(total))
    app.bk_stats["manual"].configure(text=str(manual))
    app.bk_stats["web"].configure(text=str(web))
    app.bk_stats["mobile"].configure(text=str(mobile))

    # Update Treeview
    for item in app.bk_tree.get_children():
        app.bk_tree.delete(item)

    for b in rows:
        status_icon = "✓" if b["confirmed"] else "✗"
        loc_str     = f"F{b['floor']} S{b['slot']}" if b["confirmed"] else "NONE"
        time_str    = f"{b['arrive_time']} - {b['depart_time']}"
        
        try:
            src = b["source"]
        except (IndexError, KeyError):
            src = "Manual"
        
        # Color tagging for source
        tags = (src.lower(),)
        
        app.bk_tree.insert("", "end", values=(
            b["plate"],
            time_str,
            loc_str,
            src.upper(),
            status_icon
        ), tags=tags)

    # Configure tags for colors
    app.bk_tree.tag_configure("manual", foreground=C["text2"])
    app.bk_tree.tag_configure("web",    foreground="#3b82f6")
    app.bk_tree.tag_configure("mobile", foreground="#a855f7")

    # Animation effect on refresh
    app.bk_live_lbl.configure(fg=C["info"])
    app.root.after(500, lambda: app.bk_live_lbl.configure(fg=C["success"]))