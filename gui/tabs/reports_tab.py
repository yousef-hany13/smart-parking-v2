import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog
import os
from datetime import datetime
from report_scheduler import ReportScheduler

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    """Builds the Reports & Scheduling tab."""
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    
    # Initialize scheduler if not present on app
    if not hasattr(app, "scheduler"):
        app.scheduler = ReportScheduler(app.db)

    # Layout: 2 columns
    tab.columnconfigure(0, weight=2)
    tab.columnconfigure(1, weight=1)
    tab.rowconfigure(0, weight=1)

    left_panel = ctk.CTkFrame(tab)
    left_panel.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

    right_panel = ctk.CTkFrame(tab)
    right_panel.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

    # --- LEFT PANEL: Generate & List ---
    left_panel.columnconfigure(0, weight=1)
    
    lbl_title = ctk.CTkLabel(left_panel, text="Manual Report Generation", font=("Segoe UI", 16, "bold"))
    lbl_title.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
    
    form_frame = ctk.CTkFrame(left_panel, fg_color="transparent")
    form_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
    
    # Report Type
    ctk.CTkLabel(form_frame, text="Report Type:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
    type_var = ctk.StringVar(value="daily")
    types = ["daily", "weekly", "monthly", "b2b_invoice", "shift_summary"]
    cb_type = ctk.CTkOptionMenu(form_frame, variable=type_var, values=types)
    cb_type.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
    
    # Generate Button
    def generate_now():
        rtype = type_var.get()
        path = app.scheduler.run_now(rtype)
        if path and os.path.exists(path):
            messagebox.showinfo("Success", f"Report generated:\n{path}")
            load_recent_reports()
        else:
            messagebox.showerror("Error", "Failed to generate report or feature unavailable.")

    btn_gen = ctk.CTkButton(form_frame, text="Generate Now", command=generate_now)
    btn_gen.grid(row=1, column=0, columnspan=2, pady=10, sticky="ew")
    
    # Recent Reports List
    ctk.CTkLabel(left_panel, text="Recent Reports", font=("Segoe UI", 14, "bold")).grid(row=2, column=0, padx=20, pady=(20, 10), sticky="w")
    
    list_frame = ctk.CTkScrollableFrame(left_panel)
    list_frame.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
    left_panel.rowconfigure(3, weight=1)
    
    def load_recent_reports():
        for w in list_frame.winfo_children():
            w.destroy()
            
        reports_dir = "reports"
        if not os.path.exists(reports_dir):
            return
            
        files = [f for f in os.listdir(reports_dir) if f.endswith('.pdf') or f.endswith('.xlsx')]
        files.sort(key=lambda x: os.path.getmtime(os.path.join(reports_dir, x)), reverse=True)
        
        for f in files[:10]:
            fpath = os.path.join(reports_dir, f)
            size = os.path.getsize(fpath) / 1024
            
            row = ctk.CTkFrame(list_frame)
            row.pack(fill="x", pady=2)
            row.columnconfigure(0, weight=1)
            
            lbl = ctk.CTkLabel(row, text=f"{f} ({size:.1f} KB)")
            lbl.grid(row=0, column=0, padx=5, pady=5, sticky="w")
            
            btn = ctk.CTkButton(row, text="Open", width=60, command=lambda p=fpath: os.startfile(p) if hasattr(os, 'startfile') else None)
            btn.grid(row=0, column=1, padx=5, pady=5)

    # --- RIGHT PANEL: Scheduling ---
    lbl_sched = ctk.CTkLabel(right_panel, text="Automated Scheduling", font=("Segoe UI", 16, "bold"))
    lbl_sched.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
    
    sched_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
    sched_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
    
    weekly_var = ctk.BooleanVar(value=False)
    monthly_var = ctk.BooleanVar(value=False)
    dest_var = ctk.StringVar(value="file")
    
    def apply_schedules():
        dest = dest_var.get()
        
        # cancel old
        for job in app.scheduler.get_scheduled_jobs():
            app.scheduler.cancel_job(job['id'])
            
        if weekly_var.get():
            app.scheduler.schedule_report("weekly", dest)
        if monthly_var.get():
            app.scheduler.schedule_report("monthly", dest)
            
        messagebox.showinfo("Success", "Schedules updated successfully.")
        
    ctk.CTkSwitch(sched_frame, text="Auto Weekly Report (Sunday 23:55)", variable=weekly_var).pack(anchor="w", pady=10)
    ctk.CTkSwitch(sched_frame, text="Auto Monthly Report (Last Day 23:55)", variable=monthly_var).pack(anchor="w", pady=10)
    
    ctk.CTkLabel(sched_frame, text="Delivery Method:").pack(anchor="w", pady=(10,0))
    ctk.CTkRadioButton(sched_frame, text="Save to File Only", variable=dest_var, value="file").pack(anchor="w", pady=5)
    ctk.CTkRadioButton(sched_frame, text="File + WhatsApp", variable=dest_var, value="whatsapp").pack(anchor="w", pady=5)
    ctk.CTkRadioButton(sched_frame, text="File + Telegram", variable=dest_var, value="telegram").pack(anchor="w", pady=5)
    
    btn_apply = ctk.CTkButton(sched_frame, text="Apply Schedule", command=apply_schedules)
    btn_apply.pack(fill="x", pady=20)
    
    # Initialize
    # Shift History
    ctk.CTkLabel(right_panel, text="Recent Shifts", font=("Segoe UI", 16, "bold")).grid(row=2, column=0, padx=20, pady=(20, 10), sticky="w")
    shift_frame = ctk.CTkScrollableFrame(right_panel, height=150)
    shift_frame.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
    right_panel.rowconfigure(3, weight=1)

    def load_shifts():
        for w in shift_frame.winfo_children(): w.destroy()
        shifts = app.db.get_shifts()
        for s in shifts[:5]:
            txt = f"👤 {s['user_name']} | 💰 {s['total_collected']} EGP\nStart: {s['start_time'][-8:]} | End: {s['end_time'][-8:] if s['end_time'] else 'ONGOING'}"
            lbl = ctk.CTkLabel(shift_frame, text=txt, font=("Consolas", 10), justify="left", anchor="w")
            lbl.pack(fill="x", pady=2)
            ctk.CTkFrame(shift_frame, height=1, fg_color="gray").pack(fill="x", pady=2)

    # Initialize
    load_recent_reports()
    load_shifts()
    
    # Register refresh callback
    def _full_refresh():
        load_recent_reports()
        load_shifts()
    app._reports_refresh_fn = _full_refresh
    
    return tab
