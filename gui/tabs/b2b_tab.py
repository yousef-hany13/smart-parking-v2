import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, ttk, simpledialog
from b2b_manager import B2BManager
from datetime import datetime
from billing import generate_b2b_invoice_pdf
import os

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    
    if not hasattr(app, "b2b"):
        app.b2b = B2BManager(app.db)
        
    tab.columnconfigure(0, weight=2)
    tab.columnconfigure(1, weight=1)
    tab.rowconfigure(0, weight=1)
    
    # --- Left: Companies List ---
    left_panel = ctk.CTkFrame(tab)
    left_panel.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
    left_panel.columnconfigure(0, weight=1)
    left_panel.rowconfigure(1, weight=1)
    
    ctk.CTkLabel(left_panel, text="B2B Companies", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, padx=10, pady=5, sticky="w")
    
    comp_tree_frame = ctk.CTkFrame(left_panel)
    comp_tree_frame.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
    
    comp_cols = ("id", "name", "contact", "slots", "price", "start", "end")
    comp_tree = ttk.Treeview(comp_tree_frame, columns=comp_cols, show="headings", selectmode="browse", style="Dark.Treeview")
    comp_tree.heading("id", text="ID")
    comp_tree.heading("name", text="Company Name")
    comp_tree.heading("contact", text="Contact")
    comp_tree.heading("slots", text="Slots")
    comp_tree.heading("price", text="Price/M")
    comp_tree.heading("start", text="Start Date")
    comp_tree.heading("end", text="End Date")
    
    comp_tree.column("id", width=40)
    comp_tree.column("name", width=140)
    comp_tree.column("contact", width=100)
    comp_tree.column("slots", width=60)
    comp_tree.column("price", width=80)
    comp_tree.column("start", width=80)
    comp_tree.column("end", width=80)
    comp_tree.pack(fill="both", expand=True)
    
    comp_actions = ctk.CTkFrame(left_panel, fg_color="transparent")
    comp_actions.grid(row=2, column=0, padx=10, pady=10, sticky="ew")
    
    # --- Right: Plates List ---
    right_panel = ctk.CTkFrame(tab)
    right_panel.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
    right_panel.columnconfigure(0, weight=1)
    right_panel.rowconfigure(1, weight=1)
    
    lbl_company_plates = ctk.CTkLabel(right_panel, text="Company Plates", font=("Segoe UI", 16, "bold"))
    lbl_company_plates.grid(row=0, column=0, padx=10, pady=5, sticky="w")
    
    plate_tree_frame = ctk.CTkFrame(right_panel)
    plate_tree_frame.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
    
    plate_cols = ("plate", "employee", "added")
    plate_tree = ttk.Treeview(plate_tree_frame, columns=plate_cols, show="headings", selectmode="browse", style="Dark.Treeview")
    plate_tree.heading("plate", text="Plate")
    plate_tree.heading("employee", text="Employee")
    plate_tree.heading("added", text="Added At")
    plate_tree.pack(fill="both", expand=True)
    
    plate_actions = ctk.CTkFrame(right_panel, fg_color="transparent")
    plate_actions.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

    selected_cid = ctk.IntVar(value=0)
    
    def refresh_companies():
        comp_tree.delete(*comp_tree.get_children())
        companies = app.b2b.get_all_companies()
        for c in companies:
            comp_tree.insert("", "end", values=(
                c['id'], c['name'], c.get('contact_phone', ''), 
                c.get('monthly_slots', 0), c.get('price_per_month', 0.0), 
                c.get('start_date', ''), c.get('end_date', 'None')
            ))
        plate_tree.delete(*plate_tree.get_children())
        lbl_company_plates.configure(text="Company Plates")
        selected_cid.set(0)

    def on_company_select(event):
        sel = comp_tree.selection()
        if not sel: return
        item = comp_tree.item(sel[0])
        cid = int(item['values'][0])
        name = item['values'][1]
        selected_cid.set(cid)
        lbl_company_plates.configure(text=f"Plates for {name}")
        refresh_plates(cid)

    def refresh_plates(cid):
        plate_tree.delete(*plate_tree.get_children())
        plates = app.b2b.get_company_plates(cid)
        for p in plates:
            plate_tree.insert("", "end", values=(p['plate'], p.get('employee_name', ''), p['added_at']))

    comp_tree.bind("<<TreeviewSelect>>", on_company_select)

    # --- Actions ---
    def open_company_form(existing=None):
        win = tk.Toplevel(app.root)
        win.title("Edit Company" if existing else "Add Company")
        win.geometry("400x480")
        win.configure(bg="#1f2937")
        win.transient(app.root)
        win.grab_set()

        entries = {}
        fields = [
            ("name", "Company Name:", str),
            ("contact_name", "Manager Name:", str),
            ("contact_phone", "Phone:", str),
            ("contact_email", "Email:", str),
            ("monthly_slots", "Reserved Slots:", int),
            ("price", "Price per Month:", float),
            ("start_date", "Start Date (YYYY-MM-DD):", str),
            ("end_date", "End Date (YYYY-MM-DD):", str),
        ]
        
        for i, (key, label, typ) in enumerate(fields):
            tk.Label(win, text=label, bg="#1f2937", fg="white").grid(row=i, column=0, padx=10, pady=10, sticky="w")
            e = tk.Entry(win, width=30)
            e.grid(row=i, column=1, padx=10, pady=10)
            entries[key] = e
            
        if existing:
            entries["name"].insert(0, existing.get("name", ""))
            entries["contact_name"].insert(0, existing.get("contact_name", ""))
            entries["contact_phone"].insert(0, existing.get("contact_phone", ""))
            entries["contact_email"].insert(0, existing.get("contact_email", ""))
            entries["monthly_slots"].insert(0, existing.get("monthly_slots", 0))
            entries["price"].insert(0, existing.get("price_per_month", 0.0))
            entries["start_date"].insert(0, existing.get("start_date", ""))
            entries["end_date"].insert(0, existing.get("end_date", "") or "")
        else:
            entries["start_date"].insert(0, datetime.now().strftime("%Y-%m-%d"))

        def save():
            try:
                name = entries["name"].get().strip()
                cname = entries["contact_name"].get().strip()
                phone = entries["contact_phone"].get().strip()
                email = entries["contact_email"].get().strip()
                slots = int(entries["monthly_slots"].get() or 0)
                price = float(entries["price"].get() or 0.0)
                start = entries["start_date"].get().strip()
                end = entries["end_date"].get().strip()
                
                if not name:
                    messagebox.showerror("Error", "Company Name is required")
                    return
                
                if existing:
                    app.b2b.update_company(existing['id'], name, cname, phone, email, slots, price, start, end)
                else:
                    new_id = app.b2b.register_company(name, cname, phone, email, slots, price)
                    app.b2b.update_company(new_id, name, cname, phone, email, slots, price, start, end)
                    
                win.destroy()
                refresh_companies()
            except ValueError:
                messagebox.showerror("Error", "Invalid numeric values! Check Slots and Price.")

        tk.Button(win, text="Save", bg="#2563eb", fg="white", command=save, width=15).grid(row=len(fields), column=0, columnspan=2, pady=20)

    def add_company():
        open_company_form()

    def edit_company():
        sel = comp_tree.selection()
        if not sel:
            return messagebox.showwarning("Warning", "Select a company to edit")
        cid = int(comp_tree.item(sel[0])['values'][0])
        company = next((c for c in app.b2b.get_all_companies() if c['id'] == cid), None)
        if company:
            open_company_form(company)

    def delete_company():
        sel = comp_tree.selection()
        if not sel: return messagebox.showwarning("Warning", "Select a company to delete")
        cid = int(comp_tree.item(sel[0])['values'][0])
        name = comp_tree.item(sel[0])['values'][1]
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{name}'?"):
            app.b2b.delete_company(cid)
            refresh_companies()

    def generate_invoice():
        sel = comp_tree.selection()
        if not sel: return messagebox.showwarning("Warning", "Select a company first")
        cid = int(comp_tree.item(sel[0])['values'][0])
        company = next((c for c in app.b2b.get_all_companies() if c['id'] == cid), None)
        today = datetime.now()
        start = f"{today.year}-{today.month:02d}-01"
        end = today.strftime("%Y-%m-%d")
        invoice = app.b2b.generate_company_invoice(cid, start, end)
        usage = app.b2b.get_company_usage(cid, start, end)
        
        path = generate_b2b_invoice_pdf(company, usage, invoice)
        if path and os.path.exists(path):
            messagebox.showinfo("Success", f"Invoice generated:\n{path}")
            if hasattr(os, 'startfile'):
                os.startfile(path)

    def generate_usage_report():
        sel = comp_tree.selection()
        if not sel: return messagebox.showwarning("Warning", "Select a company first")
        cid = int(comp_tree.item(sel[0])['values'][0])
        company = next((c for c in app.b2b.get_all_companies() if c['id'] == cid), None)
        usage = app.b2b.get_company_usage(cid)
        
        from billing import export_company_report_pdf
        path = export_company_report_pdf(company, usage)
        if path and os.path.exists(path):
            messagebox.showinfo("Success", f"Usage Report generated:\n{path}")
            if hasattr(os, 'startfile'):
                os.startfile(path)

    ctk.CTkButton(comp_actions, text="Add Company", command=add_company, width=110).pack(side="left", padx=5)
    ctk.CTkButton(comp_actions, text="Edit", command=edit_company, width=60).pack(side="left", padx=5)
    ctk.CTkButton(comp_actions, text="Delete", fg_color="#ef4444", hover_color="#dc2626", command=delete_company, width=60).pack(side="left", padx=5)
    ctk.CTkButton(comp_actions, text="Invoice PDF", fg_color="#10b981", hover_color="#059669", command=generate_invoice, width=100).pack(side="right", padx=5)
    ctk.CTkButton(comp_actions, text="Usage Report", fg_color="#3b82f6", hover_color="#2563eb", command=generate_usage_report, width=100).pack(side="right", padx=5)

    def add_plate():
        cid = selected_cid.get()
        if not cid: return messagebox.showwarning("Warning", "Select a company first")
        
        plate = tk.simpledialog.askstring("Add Plate", "Enter Plate Number:", parent=app.root)
        if not plate: return
        emp = tk.simpledialog.askstring("Employee Name", "Enter Employee Name (Optional):", parent=app.root)
        
        app.b2b.add_company_plate(cid, plate.upper(), emp or "")
        refresh_plates(cid)

    def delete_plate():
        cid = selected_cid.get()
        sel = plate_tree.selection()
        if not sel: return messagebox.showwarning("Warning", "Select a plate to delete")
        plate = plate_tree.item(sel[0])['values'][0]
        if messagebox.askyesno("Confirm Delete", f"Delete plate {plate}?"):
            app.b2b.delete_company_plate(cid, plate)
            refresh_plates(cid)

    ctk.CTkButton(plate_actions, text="Add Plate", command=add_plate).pack(side="left", padx=5)
    ctk.CTkButton(plate_actions, text="Delete Plate", fg_color="#ef4444", hover_color="#dc2626", command=delete_plate).pack(side="left", padx=5)

    refresh_companies()
    app._b2b_refresh_fn = refresh_companies
    
    return tab
