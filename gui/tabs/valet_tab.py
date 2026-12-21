"""
gui/tabs/valet_tab.py — Valet Management Tab
==========================================
خدمة الفاليت: تسجيل استلام السيارات وتسليمها.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from config import C

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    f = tk.Frame(parent, bg=C["bg"])
    f.columnconfigure(0, weight=3)
    f.columnconfigure(1, weight=2)
    f.rowconfigure(0, weight=1)

    # --- Left: Active Valet Records ---
    left_panel = tk.Frame(f, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    left_panel.grid(row=0, column=0, padx=(0, 10), pady=10, sticky="nsew")
    left_panel.columnconfigure(0, weight=1)
    left_panel.rowconfigure(1, weight=1)

    tk.Label(left_panel, text="ACTIVE VALET SESSIONS", 
             font=(C["mono"], 10, "bold"), bg=C["bg2"], fg=C["info"]).grid(row=0, column=0, padx=15, pady=15, sticky="w")

    cols = ("ID", "Plate", "Driver", "Key Tag", "Status", "Notes", "Parked At")
    tree_frame = tk.Frame(left_panel, bg=C["bg2"])
    tree_frame.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
    
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", style="Dark.Treeview")
    for c in cols:
        tree.heading(c, text=c)
        tree.column(c, width=80, anchor="center")
    
    vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)

    # --- Right: Actions ---
    right_panel = tk.Frame(f, bg=C["bg2"], highlightbackground=C["border"], highlightthickness=1)
    right_panel.grid(row=0, column=1, padx=0, pady=10, sticky="nsew")

    tk.Label(right_panel, text="VALET CONTROLS", 
             font=(C["mono"], 10, "bold"), bg=C["bg2"], fg=C["text2"]).pack(pady=15)

    def _create_entry(label, var):
        tk.Label(right_panel, text=label, font=(C["sans"], 9), bg=C["bg2"], fg=C["text3"]).pack(anchor="w", padx=20)
        e = tk.Entry(right_panel, textvariable=var, font=(C["mono"], 11), 
                     bg=C["bg3"], fg=C["text"], insertbackground="white", relief="flat")
        e.pack(fill="x", padx=20, pady=(2, 10), ipady=4)
        return e

    plate_var = tk.StringVar()
    driver_var = tk.StringVar()
    tag_var = tk.StringVar()
    notes_var = tk.StringVar()

    _create_entry("Plate Number:", plate_var)
    _create_entry("Valet Driver:", driver_var)
    _create_entry("Key Tag ID:", tag_var)
    _create_entry("Notes:", notes_var)

    def refresh_valet():
        tree.delete(*tree.get_children())
        records = app.db.get_active_valet()
        for r in records:
            tree.insert("", "end", values=(
                r['id'], r['plate'], r['driver_name'], r['key_tag'], 
                r['status'].upper(), r['notes'], r['created_at']
            ))

    def add_valet():
        p = plate_var.get().strip().upper()
        d = driver_var.get().strip()
        t = tag_var.get().strip()
        n = notes_var.get().strip()
        if not p: 
            messagebox.showerror("Error", "Plate Number is required")
            return
        
        # 1. Register in system (if not already entered)
        app.do_enter(p)
        
        # 2. Record valet details
        app.db.add_valet_record(p, d, t, n)
        app._log(f"Valet session started for {p}", "OK")
        refresh_valet()
        
        # Clear fields
        for v in [plate_var, driver_var, tag_var, notes_var]: v.set("")

    app._btn(right_panel, "Start Valet Session", add_valet, C["info"], "#fff").pack(pady=10, padx=20, fill="x")

    def update_status(new_status):
        sel = tree.selection()
        if not sel: 
            messagebox.showwarning("Warning", "Please select a valet record first.")
            return
            
        item = tree.item(sel[0])
        rid = item['values'][0]
        plate = item['values'][1]
        
        app.db.update_valet_status(rid, new_status)
        app._log(f"Valet {plate} status: {new_status}", "INFO")
        
        if new_status == "delivered":
            app.do_exit(plate)
            
        refresh_valet()

    tk.Frame(right_panel, bg=C["border"], height=1).pack(fill="x", padx=20, pady=10)
    
    app._btn(right_panel, "Mark as Retrieving ⏳", lambda: update_status("retrieving"), 
             C["warning"], "#fff").pack(pady=5, padx=20, fill="x")
    
    app._btn(right_panel, "Mark as Delivered ✅", lambda: update_status("delivered"), 
             C["success"], "#fff").pack(pady=5, padx=20, fill="x")

    refresh_valet()
    app._valet_refresh_fn = refresh_valet
    return f
