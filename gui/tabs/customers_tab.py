import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, ttk, simpledialog
import threading
from billing import BillingManager
import os
from config import C

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    tab.columnconfigure(0, weight=1)
    tab.rowconfigure(1, weight=4)   # table gets 4× more space than the message panel
    tab.rowconfigure(3, weight=1)   # message center stays compact

    # --- Top: Stats & Search ---
    top = ctk.CTkFrame(tab)
    top.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

    ctk.CTkLabel(top, text="Customer Loyalty & CRM", font=("Segoe UI", 18, "bold")).pack(side="left", padx=20, pady=15)

    search_var = ctk.StringVar()
    search_entry = ctk.CTkEntry(top, textvariable=search_var, placeholder_text="Search Plate or Name...", width=200)
    search_entry.pack(side="right", padx=10)
    search_entry.bind("<KeyRelease>", lambda e: refresh_customers(search_var.get()))

    ctk.CTkButton(top, text="Search", width=80, command=lambda: refresh_customers(search_var.get())).pack(side="right", padx=5)

    # --- Middle: Customer Table ---
    cols = ("plate", "name", "phone", "email", "visits", "points", "vip", "last")

    style = ttk.Style()
    style.configure("Custom.Treeview", background="#1e293b", foreground="white",
                    fieldbackground="#1e293b", borderwidth=0, rowheight=34, font=("Segoe UI", 11))
    style.map("Custom.Treeview", background=[('selected', '#3b82f6')])
    style.configure("Custom.Treeview.Heading", background="#0f172a", foreground="white",
                    relief="flat", font=("Segoe UI", 12, "bold"))

    tree_frame = ctk.CTkFrame(tab)
    tree_frame.grid(row=1, column=0, padx=10, pady=(5, 5), sticky="nsew")
    tree_frame.columnconfigure(0, weight=1)
    tree_frame.rowconfigure(0, weight=1, minsize=300)  # minimum 300 px tall

    # Allow the tree frame to expand and fill available space
    tree_frame.grid_propagate(True)

    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", style="Custom.Treeview")
    tree.heading("plate",  text="🔑 Plate");   tree.column("plate",  width=120, minwidth=100, anchor="center")
    tree.heading("name",   text="👤 Name");     tree.column("name",   width=160, minwidth=120, anchor="center")
    tree.heading("phone",  text="📞 Phone");    tree.column("phone",  width=140, minwidth=110, anchor="center")
    tree.heading("email",  text="📧 Email");    tree.column("email",  width=200, minwidth=150, anchor="center")
    tree.heading("visits", text="🔢 Visits");   tree.column("visits", width=80,  minwidth=60,  anchor="center")
    tree.heading("points", text="⭐ Points");   tree.column("points", width=80,  minwidth=60,  anchor="center")
    tree.heading("vip",    text="👑 VIP");      tree.column("vip",    width=90,  minwidth=70,  anchor="center")
    tree.heading("last",   text="🕒 Last Visit"); tree.column("last", width=160, minwidth=130, anchor="center")

    tree.grid(row=0, column=0, sticky="nsew")
    scrollbar = ctk.CTkScrollbar(tree_frame, orientation="vertical", command=tree.yview)
    scrollbar.grid(row=0, column=1, sticky="ns")
    tree.configure(yscrollcommand=scrollbar.set)

    # --- Bottom: Controls & Export ---
    bot = ctk.CTkFrame(tab)
    bot.grid(row=2, column=0, padx=10, pady=(5, 0), sticky="ew")

    # ════════════════════════════════════════
    #   Message Center Panel
    # ════════════════════════════════════════
    msg_panel = ctk.CTkFrame(tab)
    msg_panel.grid(row=3, column=0, padx=10, pady=(5, 10), sticky="ew")
    msg_panel.columnconfigure(1, weight=1)

    ctk.CTkLabel(msg_panel, text="📧 Message Center",
                 font=("Segoe UI", 14, "bold")).grid(
        row=0, column=0, columnspan=3, sticky="w", padx=15, pady=(10, 5))

    # Subject
    ctk.CTkLabel(msg_panel, text="Subject:", width=80).grid(row=1, column=0, padx=(15,5), pady=3, sticky="w")
    subject_var = ctk.StringVar(value="Message from Smart Parking 🅿️")
    ctk.CTkEntry(msg_panel, textvariable=subject_var, width=400).grid(row=1, column=1, columnspan=2, padx=5, pady=3, sticky="ew")

    # Body
    ctk.CTkLabel(msg_panel, text="Message: (Supports {name} and {plate})", width=80).grid(row=2, column=0, padx=(15,5), pady=3, sticky="nw")
    body_text = ctk.CTkTextbox(msg_panel, height=60, width=400)
    body_text.grid(row=2, column=1, columnspan=2, padx=5, pady=3, sticky="ew")
    body_text.insert("1.0",
        "Dear {name},\n\nThank you for using Smart Parking!\n\n"
        "Your plate: {plate}\n\nBest regards,\nSmart Parking Team")

    # Status label
    status_lbl = ctk.CTkLabel(msg_panel, text="", font=("Segoe UI", 11))
    status_lbl.grid(row=4, column=0, columnspan=3, pady=(2, 8))

    # ── Helpers ──────────────────────────────────────────────────────────────

    def refresh_customers(filter_text=""):
        tree.delete(*tree.get_children())
        with app.db._lock:
            cur = app.db.conn.cursor()
            if filter_text:
                cur.execute(
                    "SELECT * FROM customers WHERE plate LIKE ? OR name LIKE ?",
                    (f"%{filter_text}%", f"%{filter_text}%"))
            else:
                cur.execute("SELECT * FROM customers ORDER BY visit_count DESC")
            rows = cur.fetchall()
            for r in rows:
                cols_available = r.keys() if hasattr(r, 'keys') else []
                email_val = r['email'] if 'email' in cols_available else ""
                tree.insert("", "end", values=(
                    r['plate'],
                    r['name'] or "N/A",
                    r['phone'] or "N/A",
                    email_val or "—",
                    r['visit_count'],
                    r['points'],
                    "⭐ VIP" if r['is_vip'] else "Standard",
                    r['last_visit'] or "Never"
                ))

    def get_selected_customer_dict():
        """Return the selected customer as a dict from DB, or None."""
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Warning", "Select a customer first.")
            return None
        plate = tree.item(sel[0])['values'][0]
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT * FROM customers WHERE plate=?", (plate,))
            row = cur.fetchone()
        return dict(row) if row else None

    def get_all_customers_list():
        customers = []
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT * FROM customers ORDER BY plate")
            rows = cur.fetchall()
            for r in rows:
                customers.append(dict(r))
        return customers

    # ── CRUD ─────────────────────────────────────────────────────────────────

    def update_customer():
        sel = tree.selection()
        if not sel:
            return messagebox.showwarning("Warning", "Select a customer first")
        plate = tree.item(sel[0])['values'][0]
        
        # Get current data
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT name, phone, email FROM customers WHERE plate=?", (plate,))
            old = cur.fetchone()
            
        win = tk.Toplevel(app.root)
        win.title(f"Update Customer: {plate}")
        win.geometry("400x330")
        win.configure(bg=C["bg"])
        win.transient(app.root)
        win.grab_set()

        tk.Label(win, text="Name:", bg=C["bg"], fg=C["text"], font=("Segoe UI", 10, "bold")).pack(pady=(15, 2))
        name_entry = tk.Entry(win, width=30, bg=C["bg2"], fg=C["text"], insertbackground="white", relief="flat", font=("Segoe UI", 11))
        name_entry.pack(ipady=4)
        name_entry.insert(0, old['name'] or "")

        tk.Label(win, text="Phone:", bg=C["bg"], fg=C["text"], font=("Segoe UI", 10, "bold")).pack(pady=(10, 2))
        phone_entry = tk.Entry(win, width=30, bg=C["bg2"], fg=C["text"], insertbackground="white", relief="flat", font=("Segoe UI", 11))
        phone_entry.pack(ipady=4)
        phone_entry.insert(0, old['phone'] or "")

        tk.Label(win, text="Email:", bg=C["bg"], fg=C["text"], font=("Segoe UI", 10, "bold")).pack(pady=(10, 2))
        email_entry = tk.Entry(win, width=30, bg=C["bg2"], fg=C["text"], insertbackground="white", relief="flat", font=("Segoe UI", 11))
        email_entry.pack(ipady=4)
        email_entry.insert(0, old['email'] or "")
        
        def save():
            n = name_entry.get().strip()
            p = phone_entry.get().strip()
            e = email_entry.get().strip()
            
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute(
                    "UPDATE customers SET name=?, phone=?, email=? WHERE plate=?",
                    (n, p, e, plate)
                )
                app.db.conn.commit()
            refresh_customers()
            win.destroy()
            
        tk.Button(win, text="Save Changes", command=save, bg=C["success"], fg="white", activebackground=C["success"], activeforeground="white", relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2", width=20).pack(pady=20, ipady=5)

    def delete_customer():
        sel = tree.selection()
        if not sel:
            return messagebox.showwarning("Warning", "Select a customer first")
        plate = tree.item(sel[0])['values'][0]
        
        confirm = messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete customer {plate}?\nThis will remove all their loyalty points and history!")
        if confirm:
            with app.db._lock:
                cur = app.db.conn.cursor()
                cur.execute("DELETE FROM customers WHERE plate=?", (plate,))
                app.db.conn.commit()
            refresh_customers()
            messagebox.showinfo("Success", f"Customer {plate} has been removed.")

    def toggle_vip():
        sel = tree.selection()
        if not sel:
            return
        plate = tree.item(sel[0])['values'][0]
        
        from config import VIP_PLATES
        
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("SELECT is_vip FROM customers WHERE plate=?", (plate,))
            current_vip = cur.fetchone()[0]
            
            new_vip = 1 - current_vip
            cur.execute("UPDATE customers SET is_vip = ? WHERE plate=?", (new_vip, plate))
            app.db.conn.commit()
            
        if new_vip == 1:
            if plate not in VIP_PLATES:
                VIP_PLATES.append(plate)
        else:
            if plate in VIP_PLATES:
                VIP_PLATES.remove(plate)
                
        refresh_customers()

    # ── Export ───────────────────────────────────────────────────────────────

    def export_pdf():
        customers = get_all_customers_list()
        if not customers:
            return messagebox.showinfo("Info", "No customers to export")
        path = BillingManager.export_customers_pdf(customers)
        if path:
            messagebox.showinfo("Success", f"PDF exported:\n{os.path.abspath(path)}")
            if hasattr(os, 'startfile'):
                os.startfile(path)
        else:
            messagebox.showerror("Error", "PDF Export failed. Ensure reportlab is installed.")

    def export_excel():
        customers = get_all_customers_list()
        if not customers:
            return messagebox.showinfo("Info", "No customers to export")
        path = BillingManager.export_customers_excel(customers)
        if path:
            messagebox.showinfo("Success", f"Excel exported:\n{os.path.abspath(path)}")
            if hasattr(os, 'startfile'):
                os.startfile(path)
        else:
            messagebox.showerror("Error", "Excel Export failed. Ensure openpyxl is installed.")

    # ── Messaging ─────────────────────────────────────────────────────────────

    def _set_status(text, color="#10b981"):
        status_lbl.configure(text=text, text_color=color)

    def _do_send_to_all():
        customers = app.db.get_all_customers_with_email()
        if not customers:
            return _set_status("⚠️ No customers with email found.", "#f59e0b")

        subj = subject_var.get().strip() or "Message from Smart Parking"
        body = body_text.get("1.0", "end").strip()
        if not body:
            return _set_status("⚠️ Please write a message first.", "#f59e0b")

        _set_status(f"📤 Sending to {len(customers)} customers...", "#3b82f6")

        def _worker():
            sent, failed = app.email.broadcast(customers, subj, body)
            app.root.after(0, lambda: _set_status(
                f"✅ Sent: {sent}  |  ❌ Failed: {failed}", "#10b981" if sent else "#ef4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _do_send_to_selected():
        c = get_selected_customer_dict()
        if not c:
            return
        email_addr = c.get("email", "")
        if not email_addr or "@" not in email_addr:
            return _set_status(f"⚠️ {c['plate']} has no email. Use 'Update Info' to add one.", "#f59e0b")

        subj = subject_var.get().strip() or "Message from Smart Parking"
        raw  = body_text.get("1.0", "end").strip()
        name = c.get("name") or c["plate"]
        body = raw.replace("{name}", name).replace("{plate}", c["plate"])

        _set_status(f"📤 Sending to {email_addr}...", "#3b82f6")

        def _worker():
            ok, err = app.email.send(email_addr, subj, body)
            app.root.after(0, lambda: _set_status(
                f"✅ Sent to {email_addr}" if ok else f"❌ Failed: {err}",
                "#10b981" if ok else "#ef4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _do_send_invoice():
        c = get_selected_customer_dict()
        if not c:
            return
        email_addr = c.get("email", "")
        if not email_addr or "@" not in email_addr:
            return _set_status(f"⚠️ {c['plate']} has no email. Use 'Update Info' to add one.", "#f59e0b")

        sessions = app.db.get_customer_sessions(c["plate"], limit=10)
        if not sessions:
            return _set_status(f"⚠️ No completed sessions found for {c['plate']}.", "#f59e0b")

        _set_status(f"📤 Sending invoice to {email_addr}...", "#3b82f6")

        def _worker():
            ok, err = app.email.send_invoice(c, sessions)
            app.root.after(0, lambda: _set_status(
                f"✅ Invoice sent to {email_addr}" if ok else f"❌ Failed: {err}",
                "#10b981" if ok else "#ef4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _do_send_whatsapp():
        c = get_selected_customer_dict()
        if not c:
            return
        phone = c.get("phone", "")
        if not phone:
            return _set_status(f"⚠️ {c['plate']} has no phone number. Update Info first.", "#f59e0b")

        raw  = body_text.get("1.0", "end").strip()
        name = c.get("name") or c["plate"]
        body = raw.replace("{name}", name).replace("{plate}", c["plate"])

        _set_status(f"📤 Sending WhatsApp to {phone}...", "#3b82f6")
        app.send_whatsapp_logged(body, phone)
        app.root.after(1000, lambda: _set_status(f"🚀 WhatsApp process sent to background", "#10b981"))

    # ── Message Center Buttons ────────────────────────────────────────────────

    btn_frame = ctk.CTkFrame(msg_panel, fg_color="transparent")
    btn_frame.grid(row=3, column=0, columnspan=3, padx=10, pady=5, sticky="w")

    ctk.CTkButton(btn_frame, text="📤 Send to All",
                  command=_do_send_to_all,
                  fg_color="#2563eb", hover_color="#1d4ed8", width=130).pack(side="left", padx=5)

    ctk.CTkButton(btn_frame, text="📩 Send to Selected",
                  command=_do_send_to_selected,
                  fg_color="#7c3aed", hover_color="#6d28d9", width=140).pack(side="left", padx=5)

    ctk.CTkButton(btn_frame, text="🧾 Send Invoice",
                  command=_do_send_invoice,
                  fg_color="#059669", hover_color="#047857", width=130).pack(side="left", padx=5)

    ctk.CTkButton(btn_frame, text="💬 Send WhatsApp",
                  command=_do_send_whatsapp,
                  fg_color="#10b981", hover_color="#059669", width=140).pack(side="left", padx=5)

    # ── Bottom customer action buttons ────────────────────────────────────────

    left_btns = ctk.CTkFrame(bot, fg_color="transparent")
    left_btns.pack(side="left", padx=10)

    ctk.CTkButton(left_btns, text="Update Info", command=update_customer, width=120).pack(side="left", padx=5, pady=10)
    ctk.CTkButton(left_btns, text="Toggle VIP", command=toggle_vip, fg_color="#9333ea", width=100).pack(side="left", padx=5)
    ctk.CTkButton(left_btns, text="Delete Customer", command=delete_customer, fg_color="#ef4444", hover_color="#dc2626", width=120).pack(side="left", padx=5)

    right_btns = ctk.CTkFrame(bot, fg_color="transparent")
    right_btns.pack(side="right", padx=10)

    ctk.CTkButton(right_btns, text="Export PDF",   command=export_pdf,   fg_color="#ef4444", hover_color="#dc2626", width=100).pack(side="left", padx=5)
    ctk.CTkButton(right_btns, text="Export Excel", command=export_excel, fg_color="#10b981", hover_color="#059669", width=100).pack(side="left", padx=5)
    ctk.CTkButton(right_btns, text="Refresh",      command=refresh_customers, width=80).pack(side="left", padx=5)

    def auto_refresh_loop():
        if hasattr(tab, "_destroyed") and tab._destroyed:
            return
            
        if app.current_tab != "customers":
            tab.after(5000, auto_refresh_loop)
            return
            
        refresh_customers(search_var.get())
        tab.after(3000, auto_refresh_loop)

    refresh_customers()
    app._customers_refresh_fn = refresh_customers
    
    # Start auto-refresh loop
    tab._destroyed = False
    tab.bind("<Destroy>", lambda e: setattr(tab, "_destroyed", True))
    tab.after(3000, auto_refresh_loop)
    
    return tab
