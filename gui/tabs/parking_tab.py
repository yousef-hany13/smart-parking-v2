# slot grid, control panel#####
"""
gui/tabs/parking_tab.py — Parking Tab
======================================
الـ tab الرئيسي: عرض الطوابق والـ slots + لوحة التحكم + سجل النشاط.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import random

from config import (
    C, NUM_FLOORS, NUM_SLOTS, FLOOR_NAMES, FLOOR_COLORS,
    SAMPLE_PLATES, QR_AVAILABLE,
)


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    """
    بناء الـ parking tab.

    Parameters:
        parent : tk.Frame  — الـ container الرئيسي
        app    : SmartParkingApp — reference للـ app

    Returns:
        tk.Frame — الـ root frame للـ tab
    """
    f = tk.Frame(parent, bg=C["bg"])
    f.columnconfigure(0, weight=3)
    f.columnconfigure(1, weight=2)
    f.rowconfigure(0, weight=1)

    _build_floors_panel(f, app)
    _build_control_panel(f, app)

    return f


# ══════════════════════════════════
#   FLOORS PANEL (left)
# ══════════════════════════════════

def _build_floors_panel(parent: tk.Frame, app):
    left = tk.Frame(parent, bg=C["bg"])
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

    app.floor_frames  = {}
    app.slot_widgets  = {}

    for floor in range(1, NUM_FLOORS + 1):
        color = FLOOR_COLORS[floor]

        ff = tk.Frame(left, bg=C["bg2"],
                      highlightbackground=color, highlightthickness=1)
        ff.pack(fill="x", pady=(0, 8))
        app.floor_frames[floor] = ff

        # Floor header
        fhdr = tk.Frame(ff, bg=C["bg2"])
        fhdr.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(fhdr,
                 text=f"FLOOR {floor}  -  {FLOOR_NAMES[floor]}",
                 font=(C["mono"], 9, "bold"),
                 bg=C["bg2"], fg=color).pack(side="left")

        lbl = tk.Label(fhdr, text="6 free",
                       font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"])
        lbl.pack(side="right")
        app.floor_frames[f"lbl_{floor}"] = lbl

        # Slot grid
        grid = tk.Frame(ff, bg=C["bg2"])
        grid.pack(fill="x", padx=10, pady=(0, 10))
        for c in range(NUM_SLOTS):
            grid.columnconfigure(c, weight=1)

        app.slot_widgets[floor] = {}
        for slot in range(1, NUM_SLOTS + 1):
            sf = tk.Frame(grid, bg=C["free_bg"],
                          highlightbackground=C["free_bd"], highlightthickness=1)
            sf.grid(row=0, column=slot - 1, sticky="nsew",
                    padx=(0, 5 if slot < NUM_SLOTS else 0))

            n  = tk.Label(sf, text=f"S{slot}",
                          font=(C["mono"], 7, "bold"),
                          bg=C["free_bg"], fg=C["text3"])
            n.pack(anchor="nw", padx=6, pady=(5, 0))

            ic = tk.Label(sf, text="P",
                          font=(C["mono"], 16, "bold"),
                          bg=C["free_bg"], fg=C["free_fg"])
            ic.pack()

            sf.bind("<Button-1>", lambda e, f=floor, s=slot: _on_slot_click(app, f, s))
            ic.bind("<Button-1>", lambda e, f=floor, s=slot: _on_slot_click(app, f, s))
            n.bind("<Button-1>",  lambda e, f=floor, s=slot: _on_slot_click(app, f, s))

            pl = tk.Label(sf, text="",
                          font=(C["mono"], 7),
                          bg=C["free_bg"], fg=C["text2"])
            pl.pack(pady=(0, 5))
            pl.bind("<Button-1>", lambda e, f=floor, s=slot: _on_slot_click(app, f, s))

            app.slot_widgets[floor][slot] = {
                "frame": sf, "num": n, "icon": ic, "plate": pl,
            }

    # Elevator indicator
    ev = tk.Frame(left, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    ev.pack(fill="x", pady=(0, 8))
    tk.Label(ev, text="ELEVATOR",
             font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"]
             ).pack(side="left", padx=10, pady=6)
    app.elevator_lbl = tk.Label(ev, text="Floor 1",
                                font=(C["mono"], 9, "bold"),
                                bg=C["bg2"], fg=C["info"])
    app.elevator_lbl.pack(side="left", padx=6)


# ══════════════════════════════════
#   CONTROL PANEL (right)
# ══════════════════════════════════

def _build_control_panel(parent: tk.Frame, app):
    right = tk.Frame(parent, bg=C["bg"])
    right.grid(row=0, column=1, sticky="nsew")
    right.rowconfigure(1, weight=1)

    # ── Controls box ─────────────────────────────────────────────────────
    cp = tk.Frame(right, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    cp.pack(fill="x", pady=(0, 8))

    tk.Label(cp, text="CONTROL PANEL",
             font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=12, pady=(10, 4))

    # Elevator selector
    er = tk.Frame(cp, bg=C["bg2"])
    er.pack(fill="x", padx=10, pady=(0, 6))
    tk.Label(er, text="Elevator at:",
             font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")
    app.elev_var = tk.IntVar(value=1)
    for fnum in range(1, NUM_FLOORS + 1):
        tk.Radiobutton(er, text=f"F{fnum}",
                       variable=app.elev_var, value=fnum,
                       font=(C["mono"], 9), bg=C["bg2"], fg=C["text"],
                       selectcolor=C["bg3"], activebackground=C["bg2"],
                       command=lambda f=fnum: app.update_elevator(f)
                       ).pack(side="left", padx=4)

    # Plate entry
    pr = tk.Frame(cp, bg=C["bg2"])
    pr.pack(fill="x", padx=10, pady=(0, 6))
    tk.Label(pr, text="Plate:",
             font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")
    app.plate_var = tk.StringVar()
    ent = tk.Entry(pr, textvariable=app.plate_var,
                   font=(C["mono"], 11), bg=C["bg3"], fg=C["text"],
                   insertbackground=C["text"], relief="flat", width=12)
    ent.pack(side="left", padx=(6, 0), ipady=4)
    ent.bind("<Return>", lambda e: app.do_enter())

    # Enter / Exit / QR buttons
    br = tk.Frame(cp, bg=C["bg2"])
    br.pack(fill="x", padx=10, pady=(0, 6))
    app._btn(br, "Enter", app.do_enter,
             C["free_bg"], C["free_fg"]).pack(side="left", expand=True, fill="x", padx=(0, 4))
    app._btn(br, "Exit",  app.do_exit,
             C["occ_bg"],  C["occ_fg"]).pack(side="left", expand=True, fill="x", padx=(0, 4))
    
    app._btn(br, "📷 ALPR", lambda: _scan_alpr_entry(app),
             C["bg3"], C["text"]).pack(side="left", expand=True, fill="x", padx=(0, 4))

    # Reset Lot Button
    def _confirm_reset():
        from tkinter import messagebox
        if messagebox.askyesno("Reset Lot", "Are you sure you want to clear all currently parked cars?\n\n(History will be preserved)"):
            app.db.close_all_open_sessions()
            app.sync_building_from_db()
            app._refresh()
            app._log("Parking lot reset — all slots cleared.", "OK")
            
    app._btn(br, "🧹 Reset All Slots", _confirm_reset, C["danger"], "#fff").pack(side="left", expand=True, fill="x", padx=(0, 4))

    # QR scan exit button — disabled if libraries missing
    qr_state  = "normal" if QR_AVAILABLE else "disabled"
    qr_fg     = C["info"] if QR_AVAILABLE else C["text3"]
    qr_bg     = C["occ_bg"] if QR_AVAILABLE else C["bg3"]
    app.qr_scan_btn = tk.Button(
        br, text="📷 QR Exit",
        font=(C["sans"], 9, "bold"),
        bg=qr_bg, fg=qr_fg,
        activebackground=qr_bg, activeforeground=qr_fg,
        relief="flat", cursor="hand2" if QR_AVAILABLE else "arrow",
        pady=5, state=qr_state,
        command=lambda: _scan_qr_exit(app),
    )
    app.qr_scan_btn.pack(side="left", expand=True, fill="x")
    if not QR_AVAILABLE:
        tk.Label(br, text="pip install opencv-python pyzbar",
                 font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]
                 ).pack(side="left", padx=4)

    # Reserve row
    rr = tk.Frame(cp, bg=C["bg2"])
    rr.pack(fill="x", padx=10, pady=(0, 8))
    tk.Label(rr, text="Reserve F:",
             font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")

    res_floor = tk.StringVar(value="1")
    res_slot  = tk.StringVar(value="1")
    app.res_floor = res_floor
    app.res_slot  = res_slot

    ttk.Combobox(rr, textvariable=res_floor,
                 values=[str(i) for i in range(1, NUM_FLOORS + 1)],
                 width=3, state="readonly").pack(side="left", padx=4)
    tk.Label(rr, text="S:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).pack(side="left")
    ttk.Combobox(rr, textvariable=res_slot,
                 values=[str(i) for i in range(1, NUM_SLOTS + 1)],
                 width=3, state="readonly").pack(side="left", padx=4)
    app._btn(rr, "Toggle",
             lambda: app.do_reserve(int(res_floor.get()), int(res_slot.get())),
             C["res_bg"], C["res_fg"]).pack(side="left", padx=(4, 0))

    # ── Scenarios ─────────────────────────────────────────────────────────
    tk.Frame(cp, bg=C["border"], height=1).pack(fill="x", padx=10, pady=(0, 8))
    tk.Label(cp, text="SCENARIOS",
             font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=12, pady=(0, 6))

    for row_items in [
        [("Empty",       lambda: app.run_scenario("empty")),
         ("Fill All",    lambda: app.run_scenario("full"))],
        [("VIP Priority",lambda: app.run_scenario("vip")),
         ("Random",      lambda: app.run_scenario("random"))],
    ]:
        row = tk.Frame(cp, bg=C["bg2"])
        row.pack(fill="x", padx=10, pady=(0, 4))
        for i, (label, cmd) in enumerate(row_items):
            app._btn(row, label, cmd, C["bg3"], C["text2"]).pack(
                side="left", expand=True, fill="x",
                padx=(0, 4) if i == 0 else 0)

    app._btn(cp, "Reset All", app.do_reset,
             C["bg3"], C["danger"]).pack(fill="x", padx=10, pady=(0, 10))

    # ── Activity log ──────────────────────────────────────────────────────
    lw = tk.Frame(right, bg=C["bg2"],
                  highlightbackground=C["border"], highlightthickness=1)
    lw.pack(fill="both", expand=True)

    lh = tk.Frame(lw, bg=C["bg2"])
    lh.pack(fill="x", padx=10, pady=(8, 4))
    tk.Label(lh, text="ACTIVITY LOG",
             font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"]).pack(side="left")
    tk.Button(lh, text="clear",
              font=(C["mono"], 8), bg=C["bg2"], fg=C["text3"],
              relief="flat", cursor="hand2",
              command=app.clear_log).pack(side="right")

    ls = tk.Frame(lw, bg=C["bg2"])
    ls.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    app.log_text = tk.Text(ls, font=(C["mono"], 8),
                           bg=C["bg3"], fg=C["text2"],
                           relief="flat", state="disabled",
                           wrap="word", cursor="arrow")
    sb = tk.Scrollbar(ls, command=app.log_text.yview, bg=C["bg3"])
    app.log_text.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    app.log_text.pack(fill="both", expand=True)

    for tag, col in [
        ("OK",   C["success"]),
        ("ERR",  C["danger"]),
        ("INFO", C["warning"]),
        ("VIP",  C["vip_fg"]),
        ("TIME", C["text3"]),
    ]:
        app.log_text.tag_configure(tag, foreground=col)


# ══════════════════════════════════
#   QR SCAN EXIT
# ══════════════════════════════════

def _scan_qr_exit(app):
    """
    Open camera to scan a QR ticket and auto-exit the corresponding car.
    Falls back to image-file selection if user prefers.
    """
    qr = getattr(app, "qr_manager", None)
    if not qr or not qr.enabled:
        messagebox.showwarning(
            "QR Scanner",
            "QR libraries not installed.\n"
            "pip install qrcode[pil] opencv-python pyzbar",
        )
        return

    choice = messagebox.askquestion(
        "QR Exit",
        "Scan from camera?\n\nYes → open camera  |  No → select image file",
    )
    if choice == "yes":
        data = qr.decode_qr_from_camera(timeout_sec=30)
    else:
        path = filedialog.askopenfilename(
            title="Select QR Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All", "*.*")],
        )
        data = qr.decode_qr_from_image(path) if path else None

    if data and "plate" in data:
        plate = data["plate"]
        app._log(f"QR scan: plate={plate}  session={data.get('session_id', '?')}", "INFO")
        app.do_exit(plate)
    elif data is not None:
        messagebox.showwarning("QR Exit", "Invalid QR code — plate not found in data.")
    # else: cancelled / timeout — do nothing

def _scan_alpr_entry(app):
    """
    Real AI Plate Recognition from ESP32-CAM or USB Camera.
    """
    app._log("Connecting to Entry Camera...", "INFO")
    
    # 1. Try to read from camera
    detected_plate = app.alpr_entry.capture_and_read()
    
    if detected_plate:
        app._log(f"ALPR: Plate detected → {detected_plate.upper()}", "OK")
        app.do_enter(detected_plate.upper())
    else:
        # Fallback to manual if camera fails or OCR fails
        app._log("ALPR: No plate detected or Camera offline. Manual entry required.", "WARNING")
        msg = "📷 ALPR CAMERA\n\nAI could not detect a plate.\n\nPlease enter plate manually:"
        plate = simpledialog.askstring("ALPR Manual Entry", msg, parent=app.root)
        if plate:
            app.do_enter(plate.upper())

def _on_slot_click(app, floor, slot):
    """
    Show detailed info about a slot.
    """
    data = app.building[floor][slot]
    if data["status"] == "FREE":
        if messagebox.askyesno("Slot Status", f"Floor {floor}, Slot {slot} is FREE.\n\nReserve this slot?"):
            app.do_reserve(floor, slot)
        return

    plate = data["plate"]
    sess = app.db.get_open_session(plate)
    
    msg = f"🚗 VEHICLE INSIDE\n\n"
    msg += f"Plate: {plate}\n"
    msg += f"Location: Floor {floor}, Slot {slot}\n"
    
    if sess:
        msg += f"Entry Time: {sess['entry_time']}\n"
        fee, mins = app.get_live_fee(plate)
        msg += f"Current Duration: {mins} minutes\n"
        msg += f"Current Estimated Fee: {fee:.2f} EGP\n"
        if sess['is_vip']:
            msg += "Status: VIP Member ⭐\n"
    
    msg += "\nWould you like to process exit for this vehicle?"
    
    if messagebox.askyesno("Slot Details", msg):
        app.do_exit(plate)