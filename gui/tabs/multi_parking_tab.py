import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from location_manager import LocationManager

def build_tab(parent: ctk.CTkFrame, app) -> ctk.CTkFrame:
    tab = ctk.CTkFrame(parent, fg_color="transparent")
    
    if not hasattr(app, "loc_manager"):
        app.loc_manager = LocationManager(app.db)
        
    tab.columnconfigure(0, weight=1)
    tab.columnconfigure(1, weight=2)
    tab.rowconfigure(1, weight=1)
    
    # --- TOP: Summary ---
    top_frame = ctk.CTkFrame(tab)
    top_frame.grid(row=0, column=0, columnspan=2, padx=10, pady=10, sticky="ew")
    
    lbl_summary = ctk.CTkLabel(top_frame, text="All Locations Summary", font=("Segoe UI", 16, "bold"))
    lbl_summary.pack(pady=10)
    
    # --- LEFT: Location List ---
    left_panel = ctk.CTkScrollableFrame(tab)
    left_panel.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
    
    def refresh_locations():
        for w in left_panel.winfo_children():
            w.destroy()
            
        locs = app.loc_manager.get_all_locations()
        for loc in locs:
            stats = app.loc_manager.get_location_stats(loc['id'])
            
            card = ctk.CTkFrame(left_panel, border_width=1)
            card.pack(fill="x", padx=5, pady=5)
            
            ctk.CTkLabel(card, text=loc['name'], font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=10, pady=(5,0))
            ctk.CTkLabel(card, text=f"{loc['address']} | Floors: {loc['total_floors']}, Slots: {loc['total_slots']}").pack(anchor="w", padx=10)
            ctk.CTkLabel(card, text=f"Occupancy: {stats['occupancy']:.1f}% | Rev: {stats['revenue_today']:.2f} EGP", text_color="#f59e0b").pack(anchor="w", padx=10)
            
            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(fill="x", padx=10, pady=5)
            
            is_active = getattr(app, "active_location_id", 1) == loc['id']
            btn_text = "Active" if is_active else "Switch"
            btn_color = "#10b981" if is_active else "#3b82f6"
            
            ctk.CTkButton(btn_frame, text=btn_text, fg_color=btn_color, 
                          command=lambda i=loc['id']: switch_loc(i)).pack(side="left")
            
        combined = app.loc_manager.get_combined_stats()
        lbl_summary.configure(text=f"All Locations Summary | Total Slots: {combined['total_capacity']} | Total Occupied: {combined['total_occupied']} | Rev Today: {combined['total_revenue_today']:.2f} EGP")
            
    # --- RIGHT: Dashboard / Add Form ---
    right_panel = ctk.CTkFrame(tab)
    right_panel.grid(row=1, column=1, padx=10, pady=10, sticky="nsew")
    
    ctk.CTkLabel(right_panel, text="Add New Location", font=("Segoe UI", 16, "bold")).pack(pady=10)
    
    form = ctk.CTkFrame(right_panel, fg_color="transparent")
    form.pack(pady=10, padx=20, fill="x")
    
    ctk.CTkLabel(form, text="Name:").grid(row=0, column=0, pady=5, sticky="e")
    name_var = ctk.StringVar()
    ctk.CTkEntry(form, textvariable=name_var).grid(row=0, column=1, pady=5, padx=5, sticky="ew")
    
    ctk.CTkLabel(form, text="Address:").grid(row=1, column=0, pady=5, sticky="e")
    address_var = ctk.StringVar()
    ctk.CTkEntry(form, textvariable=address_var).grid(row=1, column=1, pady=5, padx=5, sticky="ew")
    
    ctk.CTkLabel(form, text="Floors:").grid(row=2, column=0, pady=5, sticky="e")
    floors_var = ctk.StringVar(value="3")
    ctk.CTkEntry(form, textvariable=floors_var).grid(row=2, column=1, pady=5, padx=5, sticky="ew")
    
    ctk.CTkLabel(form, text="Slots/Floor:").grid(row=3, column=0, pady=5, sticky="e")
    slots_var = ctk.StringVar(value="6")
    ctk.CTkEntry(form, textvariable=slots_var).grid(row=3, column=1, pady=5, padx=5, sticky="ew")
    
    def add_loc():
        app.loc_manager.add_location(name_var.get(), address_var.get(), int(floors_var.get()), int(slots_var.get()), 0.0, 0.0)
        messagebox.showinfo("Success", "Location added!")
        refresh_locations()
        
    ctk.CTkButton(form, text="Add Location", command=add_loc).grid(row=4, column=0, columnspan=2, pady=10)
    
    def switch_loc(loc_id):
        app.loc_manager.switch_active_location(app, loc_id)
        refresh_locations()
        messagebox.showinfo("Switched", f"Switched active location to ID {loc_id}")
        
    refresh_locations()
    app._multi_parking_refresh_fn = refresh_locations
    
    return tab
