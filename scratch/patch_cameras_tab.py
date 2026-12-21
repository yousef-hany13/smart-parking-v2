cameras_tab_code = '''
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
from PIL import Image, ImageTk
import threading
import time

def build_tab(parent, app):
    """
    Build the Cameras tab using frames from app.alpr_entry and app.alpr_exit.
    """
    from config import C
    bg = C.get("bg", "#111")
    fg = C.get("text", "#eee")
    accent = C.get("info", "#3b82f6")

    container = tk.Frame(parent, bg=bg)

    header = tk.Label(container, text="📹 LIVE ALPR SYSTEM FEEDS", font=("Arial", 16, "bold"), bg=bg, fg=accent)
    header.pack(pady=(0, 15))

    grid = tk.Frame(container, bg=bg)
    grid.pack(fill="both", expand=True)

    # --- SIMULATE HIT (Internal to this tab only) ---
    def simulate_hit():
        import os, cv2, numpy as np, datetime
        folder = 'captured_plates'
        if not os.path.exists(folder): os.makedirs(folder)
        dummy = np.zeros((300, 400, 3), np.uint8)
        dummy[:] = (40, 40, 40)
        cv2.putText(dummy, "SIMULATED HIT", (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        cv2.imwrite(f"{folder}/esp32_Entry_{ts}.jpg", dummy)
        app.update_lpr_activity("SIMULATED ENTRY")

    # --- TEST LOCAL IMAGE FILE ---
    def test_local_image():
        path = filedialog.askopenfilename(
            title="Select License Plate Image to Test",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All", "*.*")]
        )
        if not path:
            return
            
        gate_choice = messagebox.askquestion(
            "Select Gate",
            "Choose Target Gate:\\n\\nYes → Entry Gate  |  No → Exit Gate"
        )
        gate = "Entry" if gate_choice == "yes" else "Exit"
        
        app._log(f"Testing LPR on local image: {path} for {gate} Gate...", "INFO")
        
        # Run LPR scan
        res = app.lpr.scan_image(path)
        if isinstance(res, tuple):
            plate, confidence, crop_img = res
        else:
            plate, confidence, crop_img = res, 0.90, None
            
        if plate:
            app._log(f"LPR Test Success: '{plate}' (Confidence: {int(confidence*100)}%)", "OK")
            # Save crop to folder
            import os, datetime
            folder = 'captured_plates'
            if not os.path.exists(folder): os.makedirs(folder)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            crop_path = f"{folder}/crop_test_{gate}_{plate}_{ts}.jpg"
            if crop_img is not None:
                cv2.imwrite(crop_path, crop_img)
            else:
                crop_path = ""
                
            # Update app's state so the UI displays it immediately
            if gate == "Entry":
                app.entry_lpr_data = {"plate": plate, "confidence": confidence, "crop_path": crop_path}
                app.do_enter(plate, manual=False)
            else:
                app.exit_lpr_data = {"plate": plate, "confidence": confidence, "crop_path": crop_path}
                app.do_exit(plate, skip_ui=True)
        else:
            app._log("LPR Test: No valid plate detected in the selected image.", "ERR")
            messagebox.showwarning("LPR Test Failed", "No license plate could be recognized in the image.")

    # Put the buttons inside a local frame attached to the grid
    btn_frame = tk.Frame(grid, bg=bg)
    btn_frame.place(relx=0.25, rely=0.91, relwidth=0.5)
    
    test_btn = tk.Button(btn_frame, text="🧪 SIMULATE CAM HIT", command=simulate_hit, 
                          bg="#1f2937", fg="#fff", font=("Arial", 8, "bold"), padx=10)
    test_btn.pack(side="left", expand=True, padx=5)

    test_file_btn = tk.Button(btn_frame, text="📁 TEST LOCAL IMAGE", command=test_local_image,
                               bg="#0ea5e9", fg="#fff", font=("Arial", 8, "bold"), padx=10)
    test_file_btn.pack(side="left", expand=True, padx=5)

    # --- ENTRY CAMERA ---
    entry_frame = tk.LabelFrame(grid, text=" ENTRY GATE ", bg=bg, fg=fg, font=("Arial", 10, "bold"), bd=2, relief="groove")
    entry_frame.place(relx=0.02, rely=0, relwidth=0.46, relheight=0.66)

    entry_canvas = tk.Label(entry_frame, bg="#000")
    entry_canvas.pack(fill="both", expand=True, padx=10, pady=5)

    # Entry BGR Plate Crop Panel
    entry_info_bar = tk.Frame(entry_frame, bg=bg)
    entry_info_bar.pack(fill="x", padx=10, pady=2)

    entry_crop_label = tk.Label(entry_info_bar, bg="#000", width=120, height=35)
    entry_crop_label.pack(side="left", padx=(0, 10))

    entry_meta_lbl = tk.Label(entry_info_bar, text="Plate: None\\nConfidence: -", font=("Arial", 9, "bold"), bg=bg, fg="#aaa", justify="left")
    entry_meta_lbl.pack(side="left")

    entry_status = tk.Label(entry_frame, text="Waiting for ESP32...", bg=bg, fg="#aaa", font=("Arial", 9))
    entry_status.pack(pady=2)
    
    entry_hb = tk.Label(entry_frame, text="No data received yet", bg=bg, fg="#555", font=("Arial", 8))
    entry_hb.pack()

    # --- EXIT CAMERA ---
    exit_frame = tk.LabelFrame(grid, text=" EXIT GATE ", bg=bg, fg=fg, font=("Arial", 10, "bold"), bd=2, relief="groove")
    exit_frame.place(relx=0.52, rely=0, relwidth=0.46, relheight=0.66)

    exit_canvas = tk.Label(exit_frame, bg="#000")
    exit_canvas.pack(fill="both", expand=True, padx=10, pady=5)

    # Exit BGR Plate Crop Panel
    exit_info_bar = tk.Frame(exit_frame, bg=bg)
    exit_info_bar.pack(fill="x", padx=10, pady=2)

    exit_crop_label = tk.Label(exit_info_bar, bg="#000", width=120, height=35)
    exit_crop_label.pack(side="left", padx=(0, 10))

    exit_meta_lbl = tk.Label(exit_info_bar, text="Plate: None\\nConfidence: -", font=("Arial", 9, "bold"), bg=bg, fg="#aaa", justify="left")
    exit_meta_lbl.pack(side="left")

    exit_status = tk.Label(exit_frame, text="Waiting for ESP32...", bg=bg, fg="#aaa", font=("Arial", 9))
    exit_status.pack(pady=2)
    
    exit_hb = tk.Label(exit_frame, text="No data received yet", bg=bg, fg="#555", font=("Arial", 8))
    exit_hb.pack()

    # --- SENSORS STATUS PANEL ---
    sensor_frame = tk.LabelFrame(grid, text=" 🚗 SENSORS STATUS (NO DB LOGGING) ", bg=bg, fg=fg, font=("Arial", 10, "bold"), bd=2, relief="groove")
    sensor_frame.place(relx=0.02, rely=0.68, relwidth=0.96, relheight=0.21)

    sensor_leds = {}
    led_canvases = {}
    status_lbls = {}

    from config import C

    for i in range(1, 7):
        sensor_frame.columnconfigure(i-1, weight=1)
        
        # A sub-frame for each slot to make it look premium
        sf = tk.Frame(sensor_frame, bg=bg, highlightbackground=C.get("border", "#334155"), highlightthickness=1)
        sf.grid(row=0, column=i-1, padx=8, pady=8, sticky="nsew")
        
        lbl_num = tk.Label(sf, text=f"Spot {i}", font=("Arial", 9, "bold"), bg=bg, fg=fg)
        lbl_num.pack(pady=(4, 2))
        
        # Draw led
        canvas = tk.Canvas(sf, width=20, height=20, bg=bg, highlightthickness=0)
        canvas.pack(pady=2)
        led_circle = canvas.create_oval(2, 2, 18, 18, fill=C.get("success", "#10b981"))
        
        lbl_status = tk.Label(sf, text="EMPTY", font=("Arial", 8, "bold"), bg=bg, fg=C.get("success", "#10b981"))
        lbl_status.pack(pady=(2, 4))
        
        sensor_leds[i] = led_circle
        led_canvases[i] = canvas
        status_lbls[i] = lbl_status
        
        # Add toggle callback on click to simulate it
        def make_toggle(slot_num):
            def toggle(event):
                current = app.sensor_status_display.get(slot_num, "FREE")
                new_state = "FREE" if current == "OCCUPIED" else "OCCUPIED"
                app.sensor_status_display[slot_num] = new_state
                app._log(f"[SIMULATED SENSOR] Spot {slot_num} toggled manually to {new_state}", "INFO")
                # Immediately update colors
                color = C.get("danger", "#ff4444") if new_state == "OCCUPIED" else C.get("success", "#10b981")
                led_canvases[slot_num].itemconfig(sensor_leds[slot_num], fill=color)
                status_lbls[slot_num].config(
                    text="OCCUPIED" if new_state == "OCCUPIED" else "EMPTY",
                    fg=color
                )
            return toggle
            
        # Bind mouse click on all components of the spot box to allow toggle simulation
        sf.bind("<Button-1>", make_toggle(i))
        lbl_num.bind("<Button-1>", make_toggle(i))
        canvas.bind("<Button-1>", make_toggle(i))
        lbl_status.bind("<Button-1>", make_toggle(i))

    def get_latest_image(prefix):
        import os
        try:
            folder = 'captured_plates'
            if not os.path.exists(folder): return None
            files = [f for f in os.listdir(folder) if f.startswith(f"esp32_{prefix}") and f.endswith(".jpg") and not f.startswith("crop_")]
            if not files: return None
            latest_file = max([os.path.join(folder, f) for f in files], key=os.path.getmtime)
            return latest_file
        except: return None

    def update_ui():
        import os
        def _do_update():
            if not parent.winfo_exists(): return
            
            # --- Entry Display ---
            entry_img_path = get_latest_image("Entry")
            if hasattr(app, "alpr_entry") and app.alpr_entry.current_frame is not None:
                # Live stream mode
                frame = app.alpr_entry.current_frame.copy()
                img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(img)
                img = img.resize((440, 210), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                entry_canvas.imgtk = imgtk
                entry_canvas.configure(image=imgtk)
                entry_status.config(text=f"LIVE: {app.alpr_entry.last_detected_plate or 'Scanning...'}", fg="#3b82f6")
            elif entry_img_path:
                # Last captured image mode
                img = Image.open(entry_img_path)
                img = img.resize((440, 210), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                entry_canvas.imgtk = imgtk
                entry_canvas.configure(image=imgtk)
                
                # Update heartbeat from file time
                mtime = time.ctime(os.path.getmtime(entry_img_path))
                entry_status.config(text="ONLINE (Receiving Data)", fg="#10b981")
                entry_hb.config(text=f"Last Hit: {mtime}", fg="#10b981")
            else:
                entry_status.config(text="Entry Camera Offline", fg="#ff4444")

            # --- Update Entry Crop & Metadata ---
            if hasattr(app, "entry_lpr_data") and app.entry_lpr_data.get("plate") != "None":
                plate = app.entry_lpr_data["plate"]
                conf = app.entry_lpr_data["confidence"]
                crop_path = app.entry_lpr_data["crop_path"]
                entry_meta_lbl.config(text=f"Plate: {plate}\\nConfidence: {int(conf*100)}%", fg=C.get("success", "#10b981"))
                if crop_path and os.path.exists(crop_path):
                    try:
                        c_img = Image.open(crop_path)
                        c_img = c_img.resize((120, 35), Image.Resampling.LANCZOS)
                        c_imgtk = ImageTk.PhotoImage(image=c_img)
                        entry_crop_label.imgtk = c_imgtk
                        entry_crop_label.configure(image=c_imgtk)
                    except: pass

            # --- Exit Display ---
            exit_img_path = get_latest_image("Exit")
            if hasattr(app, "alpr_exit") and app.alpr_exit.current_frame is not None:
                frame = app.alpr_exit.current_frame.copy()
                img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(img)
                img = img.resize((440, 210), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                exit_canvas.imgtk = imgtk
                exit_canvas.configure(image=imgtk)
                exit_status.config(text=f"LIVE: {app.alpr_exit.last_detected_plate or 'Scanning...'}", fg="#3b82f6")
            elif exit_img_path:
                img = Image.open(exit_img_path)
                img = img.resize((440, 210), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                exit_canvas.imgtk = imgtk
                exit_canvas.configure(image=imgtk)
                
                mtime = time.ctime(os.path.getmtime(exit_img_path))
                exit_status.config(text="ONLINE (Receiving Data)", fg="#10b981")
                exit_hb.config(text=f"Last Hit: {mtime}", fg="#10b981")
            else:
                exit_status.config(text="Exit Camera Offline", fg="#ff4444")

            # --- Update Exit Crop & Metadata ---
            if hasattr(app, "exit_lpr_data") and app.exit_lpr_data.get("plate") != "None":
                plate = app.exit_lpr_data["plate"]
                conf = app.exit_lpr_data["confidence"]
                crop_path = app.exit_lpr_data["crop_path"]
                exit_meta_lbl.config(text=f"Plate: {plate}\\nConfidence: {int(conf*100)}%", fg=C.get("success", "#10b981"))
                if crop_path and os.path.exists(crop_path):
                    try:
                        c_img = Image.open(crop_path)
                        c_img = c_img.resize((120, 35), Image.Resampling.LANCZOS)
                        c_imgtk = ImageTk.PhotoImage(image=c_img)
                        exit_crop_label.imgtk = c_imgtk
                        exit_crop_label.configure(image=c_imgtk)
                    except: pass

            # --- Update Sensor Status Lights ---
            for slot, led_oval in sensor_leds.items():
                state = app.sensor_status_display.get(slot, "FREE")
                color = C.get("danger", "#ff4444") if state == "OCCUPIED" else C.get("success", "#10b981")
                led_canvases[slot].itemconfig(led_oval, fill=color)
                status_lbls[slot].config(
                    text="OCCUPIED" if state == "OCCUPIED" else "EMPTY",
                    fg=color
                )

            # Schedule next update
            if parent.winfo_exists():
                parent.after(1000, _do_update)
                
        # Start the update loop safely on main thread
        parent.after(1000, _do_update)

    update_ui()

    tk.Label(container, text="ALPR recognition is active. System will automatically log entries and exits.", 
             bg=bg, fg="#666", font=("Arial", 8, "italic")).pack(side="bottom", pady=5)
             
    return container
'''

with open("c:/Users/youse/OneDrive/Desktop/v1/gui/tabs/cameras_tab.py", "w", encoding="utf-8") as f:
    f.write(cameras_tab_code)
print("cameras_tab.py written successfully!")
