import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, simpledialog
from ev_manager import EVChargingManager
from datetime import datetime

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    
    if not hasattr(app, "ev_manager"):
        app.ev_manager = EVChargingManager(app.db)
        
    tab.columnconfigure(0, weight=3)
    tab.columnconfigure(1, weight=1)
    tab.rowconfigure(0, weight=1)
    
    left_panel = ctk.CTkScrollableFrame(tab)
    left_panel.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
    
    right_panel = ctk.CTkFrame(tab)
    right_panel.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
    
    # --- LEFT: Stations Grid ---
    ctk.CTkLabel(left_panel, text="EV Charging Stations", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=10, padx=10)
    
    grid_frame = ctk.CTkFrame(left_panel, fg_color="transparent")
    grid_frame.pack(fill="both", expand=True)
    
    def refresh_stations():
        for w in grid_frame.winfo_children():
            w.destroy()
            
        stations = app.ev_manager.get_all_stations()
        
        row, col = 0, 0
        for st in stations:
            card = ctk.CTkFrame(grid_frame, border_width=1)
            card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
            
            ctk.CTkLabel(card, text=f"F{st['floor']} S{st['slot']}", font=("Segoe UI", 14, "bold")).pack(pady=5)
            ctk.CTkLabel(card, text=f"{st['charger_type']}", text_color="#34d399").pack()
            
            if st['status'] == 'charging':
                ctk.CTkLabel(card, text="CHARGING", text_color="#ef4444", font=("Segoe UI", 12, "bold")).pack()
                ctk.CTkLabel(card, text=f"Plate: {st['current_plate']}").pack()
                
                # compute live cost
                start = datetime.strptime(st['charge_start'], "%Y-%m-%d %H:%M:%S")
                dur = max(1, int((datetime.now() - start).total_seconds() / 60))
                en, cost = app.ev_manager.calculate_ev_cost(dur, st['charger_type'], st['price_per_kwh'])
                
                ctk.CTkLabel(card, text=f"{dur} min | {en:.2f} kWh").pack()
                ctk.CTkLabel(card, text=f"{cost:.2f} EGP", font=("Segoe UI", 12, "bold"), text_color="#f59e0b").pack(pady=5)
                
                ctk.CTkButton(card, text="Stop", fg_color="#ef4444", command=lambda s=st['id']: stop_charging(s)).pack(pady=5)
            else:
                ctk.CTkLabel(card, text="AVAILABLE", text_color="#3b82f6", font=("Segoe UI", 12, "bold")).pack()
                ctk.CTkButton(card, text="Start", command=lambda s=st['id'], ct=st['charger_type']: start_charging(s, ct)).pack(pady=20)
                
            col += 1
            if col > 2:
                col = 0
                row += 1
                
        # Update stats
        stats = app.ev_manager.get_ev_stats()
        lbl_stats.configure(text=f"Active Sessions: {stats['active_sessions']}\nAvailable: {stats['available_count']}\nEnergy Today: {stats['total_energy_today']:.2f} kWh\nRevenue: {stats['total_ev_revenue']:.2f} EGP")
                
    # --- RIGHT: Stats & Controls ---
    ctk.CTkLabel(right_panel, text="EV Statistics", font=("Segoe UI", 16, "bold")).pack(pady=10)
    lbl_stats = ctk.CTkLabel(right_panel, text="", justify="left", font=("Segoe UI", 14))
    lbl_stats.pack(pady=10)
    
    # Add station form
    ctk.CTkLabel(right_panel, text="Add Station", font=("Segoe UI", 14, "bold")).pack(pady=(30, 10))
    
    ctk.CTkLabel(right_panel, text="Floor:").pack()
    floor_var = ctk.StringVar(value="1")
    ctk.CTkEntry(right_panel, textvariable=floor_var).pack(pady=5)
    
    ctk.CTkLabel(right_panel, text="Slot:").pack()
    slot_var = ctk.StringVar(value="1")
    ctk.CTkEntry(right_panel, textvariable=slot_var).pack(pady=5)
    
    ctk.CTkLabel(right_panel, text="Type:").pack()
    type_var = ctk.StringVar(value="AC_7kW")
    ctk.CTkOptionMenu(right_panel, variable=type_var, values=["AC_7kW", "DC_50kW", "DC_150kW"]).pack(pady=5)
    
    def add_station():
        f = int(floor_var.get())
        s = int(slot_var.get())
        t = type_var.get()
        with app.db._lock:
            cur = app.db.conn.cursor()
            cur.execute("INSERT INTO ev_stations (floor, slot, charger_type, created_at) VALUES (?, ?, ?, ?)",
                        (f, s, t, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            app.db.conn.commit()
        refresh_stations()
        
    ctk.CTkButton(right_panel, text="Add Station", command=add_station).pack(pady=10)

    # Actions
    def start_charging(station_id, ctype):
        plate = simpledialog.askstring("Start EV Charging", "Enter Plate Number:", parent=app.root)
        if plate:
            app.ev_manager.start_charging(station_id, plate.upper(), ctype)
            refresh_stations()
            
    def stop_charging(station_id):
        if messagebox.askyesno("Confirm", "Stop charging session?"):
            res = app.ev_manager.stop_charging(station_id)
            if res:
                msg = f"Session Ended for {res['plate']}\nDuration: {res['duration_m']} min\nEnergy: {res['energy_kwh']:.2f} kWh\nCost: {res['cost_egp']:.2f} EGP"
                messagebox.showinfo("Session Summary", msg)
            refresh_stations()

    refresh_stations()
    app._ev_refresh_fn = refresh_stations
    
    return tab
