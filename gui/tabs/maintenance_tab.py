import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, ttk

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    tab.columnconfigure(0, weight=3)
    tab.columnconfigure(1, weight=1)
    tab.rowconfigure(0, weight=1)

    # --- Left: Logs ---
    left = ctk.CTkFrame(tab)
    left.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
    left.columnconfigure(0, weight=1)
    left.rowconfigure(1, weight=1)

    ctk.CTkLabel(left, text="Maintenance & Repair Log", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, padx=10, pady=10, sticky="w")

    cols = ("id", "item", "desc", "cost", "status", "date")
    tree = ttk.Treeview(left, columns=cols, show="headings", style="Dark.Treeview")
    tree.heading("id", text="ID")
    tree.heading("item", text="Item/Sensor")
    tree.heading("desc", text="Description")
    tree.heading("cost", text="Cost (EGP)")
    tree.heading("status", text="Status")
    tree.heading("date", text="Date")
    
    for c in cols:
        tree.column(c, width=80)
    tree.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")

    # --- Right: Actions ---
    right = ctk.CTkFrame(tab)
    right.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

    ctk.CTkLabel(right, text="Log New Maintenance", font=("Segoe UI", 14, "bold")).pack(pady=10)

    item_var = ctk.StringVar()
    ctk.CTkLabel(right, text="Item (e.g. Slot S1):").pack(pady=(10, 0))
    ctk.CTkEntry(right, textvariable=item_var).pack(pady=5)

    desc_var = ctk.StringVar()
    ctk.CTkLabel(right, text="Description:").pack(pady=(10, 0))
    ctk.CTkEntry(right, textvariable=desc_var).pack(pady=5)

    cost_var = ctk.StringVar(value="0.0")
    ctk.CTkLabel(right, text="Repair Cost:").pack(pady=(10, 0))
    ctk.CTkEntry(right, textvariable=cost_var).pack(pady=5)

    def refresh_logs():
        tree.delete(*tree.get_children())
        logs = app.db.get_maintenance_logs()
        for l in logs:
            tree.insert("", "end", values=(l['id'], l['item'], l['description'], l['cost'], l['status'], l['logged_at']))

    def add_log():
        it = item_var.get().strip()
        ds = desc_var.get().strip()
        try:
            cs = float(cost_var.get() or 0.0)
        except ValueError:
            return messagebox.showerror("Error", "Invalid cost")
            
        if not it: return
        app.db.log_maintenance(it, ds, cs)
        refresh_logs()
        item_var.set("")
        desc_var.set("")
        cost_var.set("0.0")

    ctk.CTkButton(right, text="Save Log Entry", command=add_log, fg_color="#3b82f6").pack(pady=20, padx=10, fill="x")

    def mark_completed():
        sel = tree.selection()
        if not sel: return
        rid = tree.item(sel[0])['values'][0]
        with app.db._lock:
            app.db.conn.execute("UPDATE maintenance_log SET status='completed' WHERE id=?", (rid,))
            app.db.conn.commit()
        refresh_logs()

    ctk.CTkButton(right, text="Mark as Completed", command=mark_completed, fg_color="#10b981").pack(pady=5, padx=10, fill="x")

    refresh_logs()
    app._maintenance_refresh_fn = refresh_logs
    return tab
