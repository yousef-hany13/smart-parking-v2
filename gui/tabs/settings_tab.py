###└── settings_tab.py ← serial/MQTT/billing config##


"""
gui/tabs/settings_tab.py — Settings Tab
=========================================
إعدادات Serial / MQTT / Telegram / Billing / Web Dashboard.

Functions:
    build_tab(parent, app) -> tk.Frame
"""

import tkinter as tk
from tkinter import messagebox

from config import (
    C, SERIAL_PORT, SERIAL_BAUD, SERIAL_AVAILABLE,
    MQTT_BROKER, MQTT_PORT, MQTT_TOPIC, MQTT_AVAILABLE,
    FLASK_AVAILABLE, WEB_PORT,
    TELEGRAM_TOKEN, TELEGRAM_CHAT,
)
from billing import BillingManager
from iot import SerialListener, MQTTListener
from services import TelegramNotifier


# ══════════════════════════════════
#   BUILD
# ══════════════════════════════════

def build_tab(parent: tk.Frame, app) -> tk.Frame:
    outer = tk.Frame(parent, bg=C["bg"])
    app.settings_vars = {}

    tk.Label(outer, text="SYSTEM SETTINGS",
             font=(C["mono"], 9, "bold"),
             bg=C["bg"], fg=C["text2"]).pack(anchor="w", pady=(4, 14))

    # ── Scrollable container ─────────────────────────────────────────────
    canvas  = tk.Canvas(outer, bg=C["bg"], highlightthickness=0)
    scrollbar = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
    f = tk.Frame(canvas, bg=C["bg"])
    f.bind("<Configure>",
           lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=f, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    _settings_section(f, app, "SERIAL / ARDUINO", [
        ("Port (e.g. COM3 or /dev/ttyUSB0):", "ser_port",  SERIAL_PORT),
        ("Baud Rate:",                         "ser_baud",  str(SERIAL_BAUD)),
    ], "Connect Serial", lambda: _apply_serial(app))

    _settings_section(f, app, "MQTT / ESP32 WIFI", [
        ("Broker Host:", "mqtt_host",  MQTT_BROKER),
        ("Port:",        "mqtt_port",  str(MQTT_PORT)),
        ("Topic:",       "mqtt_topic", MQTT_TOPIC),
    ], "Connect MQTT", lambda: _apply_mqtt(app))

    _settings_section(f, app, "TELEGRAM NOTIFICATIONS", [
        ("Bot Token:", "tg_token", TELEGRAM_TOKEN or ""),
        ("Chat ID:",   "tg_chat",  TELEGRAM_CHAT  or ""),
    ], "Save & Test", lambda: _apply_telegram(app))

    _build_billing_section(f, app)
    _build_surge_pricing_section(f, app)
    _build_web_section(f, app)
    _build_whatsapp_section(f, app)
    _build_email_section(f, app)        # ← NEW: Email SMTP
    _build_qr_gate_section(f, app)      # ← NEW: QR Gate Toggle
    _build_qr_section(f, app)
    _build_maintenance_section(f, app)
    _build_language_section(f, app)
    
    return outer


# ══════════════════════════════════
#   SECTION FACTORY
# ══════════════════════════════════

def _settings_section(parent, app, title, fields, btn_text, btn_cmd):
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text=title, font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    for label, key, default in fields:
        row = tk.Frame(sec, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=label, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"],
                 width=36, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v,
                 font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=28
                 ).pack(side="left", ipady=3)

    app._btn(sec, btn_text, btn_cmd,
             C["info"], "#fff").pack(anchor="w", padx=14, pady=(4, 10))


# ══════════════════════════════════
#   BILLING SECTION
# ══════════════════════════════════

def _build_billing_section(parent, app):
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="BILLING", font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    for label, key, default in [
        ("Fee per hour (EGP):", "fee_per_hour", str(BillingManager.FEE_PER_HOUR)),
        ("VIP Discount (%):",   "vip_discount", str(int(BillingManager.VIP_DISCOUNT * 100))),
    ]:
        row = tk.Frame(sec, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=label, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"],
                 width=36, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v,
                 font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=10
                 ).pack(side="left", ipady=3)

    app._btn(sec, "Apply Billing Settings",
             lambda: _apply_billing(app),
             C["info"], "#fff").pack(anchor="w", padx=14, pady=(4, 10))


# ══════════════════════════════════
#   SURGE PRICING SECTION
# ══════════════════════════════════

def _build_surge_pricing_section(parent, app):
    from pricing_engine import DynamicPricingEngine
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="DYNAMIC SURGE PRICING", font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    engine = app.pricing_engine
    
    # Enable Toggle
    row_en = tk.Frame(sec, bg=C["bg2"])
    row_en.pack(fill="x", padx=14, pady=(0, 6))
    tk.Label(row_en, text="Enable Dynamic Pricing:", font=(C["sans"], 9),
             bg=C["bg2"], fg=C["text2"]).pack(side="left")
    
    en_var = tk.BooleanVar(value=engine.enabled)
    app.settings_vars["surge_enabled"] = en_var
    tk.Checkbutton(row_en, variable=en_var, bg=C["bg2"], activebackground=C["bg2"],
                   selectcolor=C["bg3"]).pack(side="left", padx=10)

    # Thresholds
    fields = [
        ("Base Rate (EGP/h):",      "surge_base",   str(engine.BASE_FEE)),
        ("Loyalty Threshold (visits):","surge_thresh", str(engine.LOYALTY_THRESHOLD)),
        ("Loyalty Discount (%):",    "surge_loy_dsc",str(int(engine.LOYALTY_DISCOUNT * 100))),
        ("Pre-book Discount (%):",   "surge_pre_dsc",str(int(engine.PREBOOKING_DISC * 100))),
    ]
    
    for label, key, default in fields:
        row = tk.Frame(sec, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=label, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"],
                 width=36, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v,
                 font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=10
                 ).pack(side="left", ipady=3)

    app._btn(sec, "Apply Surge Settings",
             lambda: _apply_surge_settings(app),
             C["info"], "#fff").pack(anchor="w", padx=14, pady=(4, 10))


def _apply_surge_settings(app):
    try:
        engine = app.pricing_engine
        engine.enabled           = app.settings_vars["surge_enabled"].get()
        engine.BASE_FEE          = float(app.settings_vars["surge_base"].get())
        engine.LOYALTY_THRESHOLD = int(app.settings_vars["surge_thresh"].get())
        engine.LOYALTY_DISCOUNT  = float(app.settings_vars["surge_loy_dsc"].get()) / 100
        engine.PREBOOKING_DISC   = float(app.settings_vars["surge_pre_dsc"].get()) / 100
        
        # Sync with legacy BillingManager if needed
        BillingManager.FEE_PER_HOUR = engine.BASE_FEE
        
        app._log("Surge Pricing settings updated.", "OK")
    except ValueError:
        messagebox.showwarning("Invalid", "Please enter valid numerical values.")


# ══════════════════════════════════
#   WEB SECTION
# ══════════════════════════════════

def _build_web_section(parent, app):
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="WEB DASHBOARD", font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 4))

    status = (f"Running at http://localhost:{WEB_PORT}"
              if FLASK_AVAILABLE else "Flask not installed — pip install flask flask-socketio")
    tk.Label(sec, text=status, font=(C["mono"], 10),
             bg=C["bg2"],
             fg=C["success"] if FLASK_AVAILABLE else C["danger"]
             ).pack(anchor="w", padx=14, pady=(0, 10))


# ══════════════════════════════════
#   APPLY ACTIONS
# ══════════════════════════════════

def _apply_serial(app):
    port = app.settings_vars["ser_port"].get()
    baud = int(app.settings_vars["ser_baud"].get())
    app.serial_listener.stop()
    app.serial_listener = SerialListener(port, baud, app._sensor_callback)
    if SERIAL_AVAILABLE:
        app.serial_listener.start()
        app._log(f"Serial restarted on {port}@{baud}", "OK")
    else:
        app._log("pyserial not installed", "ERR")


def _apply_mqtt(app):
    host  = app.settings_vars["mqtt_host"].get()
    port  = int(app.settings_vars["mqtt_port"].get())
    topic = app.settings_vars["mqtt_topic"].get()
    app.mqtt_listener.stop()
    app.mqtt_listener = MQTTListener(host, port, topic, app._sensor_callback)
    app.mqtt_listener.start()
    app._log(f"MQTT started: {host}:{port}/{topic}", "OK")


def _apply_telegram(app):
    token   = app.settings_vars["tg_token"].get()
    chat_id = app.settings_vars["tg_chat"].get()
    app.telegram = TelegramNotifier(token, chat_id)
    if token and chat_id:
        app.telegram.send("Smart Parking connected! Notifications enabled.")
        app._log("Telegram configured and test message sent", "OK")
    else:
        app._log("Telegram: empty token/chat - disabled", "INFO")


def _apply_billing(app):
    try:
        fee  = float(app.settings_vars["fee_per_hour"].get())
        disc = float(app.settings_vars["vip_discount"].get()) / 100
        BillingManager.FEE_PER_HOUR = fee
        BillingManager.VIP_DISCOUNT = disc
        app._log(f"Billing updated: {fee} EGP/h  |  VIP discount: {int(disc * 100)}%", "OK")
    except ValueError:
        messagebox.showwarning("Invalid", "Enter valid numbers for fee and discount.")


# ══════════════════════════════════
#   WHATSAPP SETTINGS
# ══════════════════════════════════

def _build_whatsapp_section(parent, app):
    """WhatsApp notification settings (Twilio or CallMeBot)."""
    from config import TWILIO_AVAILABLE, WHATSAPP_SERVICE, CALLMEBOT_PHONE, CALLMEBOT_APIKEY
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="WHATSAPP NOTIFICATIONS",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    wa = getattr(app, "whatsapp", None)
    
    # ── Service Selector ─────────────────────────────────────────────────────
    row_svc = tk.Frame(sec, bg=C["bg2"])
    row_svc.pack(fill="x", padx=14, pady=(0, 10))
    tk.Label(row_svc, text="Service Type:", font=(C["sans"], 9, "bold"),
             bg=C["bg2"], fg=C["text2"], width=20, anchor="w").pack(side="left")
    
    svc_var = tk.StringVar(value=(wa.service if wa else WHATSAPP_SERVICE))
    app.settings_vars["wa_service"] = svc_var
    
    for s_name, s_val in [("Twilio (Paid)", "twilio"), ("CallMeBot (Free)", "callmebot")]:
        tk.Radiobutton(row_svc, text=s_name, variable=svc_var, value=s_val,
                       bg=C["bg2"], fg=C["text2"], selectcolor=C["bg3"],
                       activebackground=C["bg2"], font=(C["sans"], 8)).pack(side="left", padx=10)

    # ── Twilio Frame ─────────────────────────────────────────────────────────
    tw_f = tk.LabelFrame(sec, text=" Twilio Settings ", bg=C["bg2"], fg=C["text3"], font=(C["sans"], 8))
    tw_f.pack(fill="x", padx=14, pady=5)
    
    fields_tw = [
        ("Account SID:", "wa_sid",   (wa.sid      if wa else "")),
        ("From Number:",  "wa_from",  (wa.from_num if wa else "whatsapp:+14155238886")),
        ("To Number:",    "wa_to",    (wa.to_num   if wa else "")),
    ]
    for label, key, default in fields_tw:
        row = tk.Frame(tw_f, bg=C["bg2"])
        row.pack(fill="x", padx=10, pady=2)
        tk.Label(row, text=label, font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"], width=20, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v, font=(C["mono"], 9), bg=C["bg3"], fg=C["text"], relief="flat", width=28).pack(side="left", ipady=2)

    row_tok = tk.Frame(tw_f, bg=C["bg2"])
    row_tok.pack(fill="x", padx=10, pady=2)
    tk.Label(row_tok, text="Auth Token:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"], width=20, anchor="w").pack(side="left")
    v_tok = tk.StringVar(value=(wa.token if wa else ""))
    app.settings_vars["wa_token"] = v_tok
    tk.Entry(row_tok, textvariable=v_tok, font=(C["mono"], 9), bg=C["bg3"], fg=C["text"], relief="flat", width=28, show="*").pack(side="left", ipady=2)

    # ── CallMeBot Frame ──────────────────────────────────────────────────────
    cmb_f = tk.LabelFrame(sec, text=" CallMeBot (Free) Settings ", bg=C["bg2"], fg=C["text3"], font=(C["sans"], 8))
    cmb_f.pack(fill="x", padx=14, pady=10)
    
    fields_cmb = [
        ("Phone Number:", "wa_cmb_phone", (wa.cmb_phone  if wa else CALLMEBOT_PHONE)),
        ("API Key:",      "wa_cmb_key",   (wa.cmb_apikey if wa else CALLMEBOT_APIKEY)),
    ]
    for label, key, default in fields_cmb:
        row = tk.Frame(cmb_f, bg=C["bg2"])
        row.pack(fill="x", padx=10, pady=2)
        tk.Label(row, text=label, font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"], width=20, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v, font=(C["mono"], 9), bg=C["bg3"], fg=C["text"], relief="flat", width=28).pack(side="left", ipady=2)

    # Buttons
    btn_row = tk.Frame(sec, bg=C["bg2"])
    btn_row.pack(fill="x", padx=14, pady=(4, 10))
    app._btn(btn_row, "Save & Test",
             lambda: _apply_whatsapp(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))
    
    wa_enabled = getattr(app.whatsapp, "enabled", False) if wa else False
    app.wa_status_lbl = tk.Label(
        sec, text="WhatsApp Status: " + ("READY ✅" if wa_enabled else "OFF — check credentials"),
        font=(C["mono"], 8, "bold"), bg=C["bg2"],
        fg=C["success"] if wa_enabled else C["warning"],
    )
    app.wa_status_lbl.pack(anchor="w", padx=14, pady=(0, 8))


def _apply_whatsapp(app):
    service    = app.settings_vars.get("wa_service", tk.StringVar()).get()
    sid        = app.settings_vars.get("wa_sid",   tk.StringVar()).get().strip()
    token      = app.settings_vars.get("wa_token", tk.StringVar()).get().strip()
    from_num   = app.settings_vars.get("wa_from",  tk.StringVar()).get().strip()
    to_num     = app.settings_vars.get("wa_to",    tk.StringVar()).get().strip()
    cmb_phone  = app.settings_vars.get("wa_cmb_phone", tk.StringVar()).get().strip()
    cmb_apikey = app.settings_vars.get("wa_cmb_key",   tk.StringVar()).get().strip()

    app.whatsapp.reconfigure(
        service=service,
        sid=sid,
        token=token,
        from_num=from_num,
        to_num=to_num,
        cmb_phone=cmb_phone,
        cmb_apikey=cmb_apikey
    )

    if app.whatsapp.enabled:
        res = app.whatsapp.test_send(f"Configuration test for {service.upper()}")
        if res == "OK":
            app._log(f"WhatsApp {service} test sent successfully.", "OK")
            if hasattr(app, "wa_status_lbl"):
                app.wa_status_lbl.configure(text=f"WhatsApp ({service}): READY ✅", fg=C["success"])
            messagebox.showinfo("WhatsApp", f"Test message via {service} sent successfully!")
        else:
            app._log(f"WhatsApp {service} test failed: {res}", "ERR")
            messagebox.showerror("WhatsApp", f"Failed to send test message via {service}:\n\n{res}")
    else:
        app._log(f"WhatsApp {service} disabled - missing fields", "INFO")
        if hasattr(app, "wa_status_lbl"):
            app.wa_status_lbl.configure(text=f"WhatsApp ({service}): OFF — check credentials", fg=C["warning"])


def _test_whatsapp(app):
    if not app.whatsapp.enabled:
        messagebox.showwarning("WhatsApp", "WhatsApp is disabled. Save credentials first.")
        return
    res = app.whatsapp.test_send("Test from Smart Parking ✅")
    if res == "OK":
        messagebox.showinfo("WhatsApp", "Test message sent successfully!")
    else:
        messagebox.showerror("WhatsApp", f"Failed to send:\n\n{res}")


# ══════════════════════════════════
#   QR CODE SETTINGS
# ══════════════════════════════════

def _build_qr_section(parent, app):
    """QR Code ticket system settings."""
    from config import QR_AVAILABLE, QR_SAVE_DIR, QR_CAMERA_IDX
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="QR CODE TICKET SYSTEM",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    dep_txt = "qrcode + opencv + pyzbar: OK ✅" if QR_AVAILABLE else \
              "pip install qrcode[pil] opencv-python pyzbar"
    dep_col = C["success"] if QR_AVAILABLE else C["danger"]
    tk.Label(sec, text=dep_txt, font=(C["mono"], 7),
             bg=C["bg2"], fg=dep_col).pack(anchor="w", padx=14, pady=(0, 6))

    qr = getattr(app, "qr_manager", None)

    for label, key, default in [
        ("QR Save Directory:", "qr_dir",    qr.save_dir   if qr else QR_SAVE_DIR),
        ("Camera Index:",      "qr_cam_idx", str(qr.camera_idx if qr else QR_CAMERA_IDX)),
    ]:
        row = tk.Frame(sec, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=label, font=(C["sans"], 9),
                 bg=C["bg2"], fg=C["text2"],
                 width=26, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        w = 6 if key == "qr_cam_idx" else 26
        tk.Entry(row, textvariable=v,
                 font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=w,
                 ).pack(side="left", ipady=3)

    btn_row = tk.Frame(sec, bg=C["bg2"])
    btn_row.pack(fill="x", padx=14, pady=(4, 10))
    app._btn(btn_row, "Apply QR Settings",
             lambda: _apply_qr_settings(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))
    app._btn(btn_row, "Test Camera",
             lambda: _test_qr_camera(app),
             C["bg3"], C["text2"]).pack(side="left")


def _apply_qr_settings(app):
    qr = getattr(app, "qr_manager", None)
    if not qr:
        return
    qr.save_dir   = app.settings_vars.get("qr_dir",     tk.StringVar()).get().strip()
    try:
        qr.camera_idx = int(app.settings_vars.get("qr_cam_idx", tk.StringVar()).get().strip())
    except ValueError:
        pass
    app._log(f"QR settings: dir={qr.save_dir}  camera={qr.camera_idx}", "OK")


def _test_qr_camera(app):
    from config import QR_AVAILABLE
    if not QR_AVAILABLE:
        messagebox.showwarning("QR Camera", "opencv-python not installed.\npip install opencv-python pyzbar")
        return
    qr = getattr(app, "qr_manager", None)
    if not qr:
        return
    try:
        import cv2
        idx = qr.camera_idx
        cap = cv2.VideoCapture(idx)
        if cap.isOpened():
            cap.release()
            messagebox.showinfo("QR Camera", f"Camera {idx} is accessible ✅")
        else:
            messagebox.showerror("QR Camera", f"Cannot open camera {idx}. Try a different index.")
    except Exception as e:
        messagebox.showerror("QR Camera", str(e))


# ══════════════════════════════════
#   MAINTENANCE & BACKUP
# ══════════════════════════════════

def _build_maintenance_section(parent, app):
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="SYSTEM MAINTENANCE & BACKUP", font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    btn_row = tk.Frame(sec, bg=C["bg2"])
    btn_row.pack(fill="x", padx=14, pady=(4, 10))
    
    app._btn(btn_row, "📦 Backup Database",
             lambda: _backup_db(app),
             C["success"], "#fff").pack(side="left", padx=(0, 8))
             
    app._btn(btn_row, "🗑️ Clear Alerts",
             lambda: _clear_alerts(app),
             C["bg3"], C["danger"]).pack(side="left", padx=(0, 8))
             
    app._btn(btn_row, "🔄 Factory Reset (DB)",
             lambda: _factory_reset(app),
             C["bg3"], C["danger"]).pack(side="left")


def _backup_db(app):
    import shutil
    import os
    from datetime import datetime
    from tkinter import filedialog
    
    src = "parking_data.db"
    if not os.path.exists(src):
        return messagebox.showerror("Error", "Database file not found.")
        
    dst = filedialog.asksaveasfilename(
        defaultextension=".db",
        initialfile=f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db",
        title="Save Database Backup"
    )
    
    if dst:
        try:
            shutil.copy2(src, dst)
            app._log(f"Database backed up to: {os.path.basename(dst)}", "OK")
            messagebox.showinfo("Backup", "Database backup successful!")
        except Exception as e:
            messagebox.showerror("Error", f"Backup failed: {e}")


def _clear_alerts(app):
    if messagebox.askyesno("Confirm", "Delete all system alerts?"):
        with app.db._lock:
            app.db.conn.execute("DELETE FROM alerts")
            app.db.conn.commit()
        app._log("System alerts cleared", "INFO")


def _factory_reset(app):
    msg = "⚠️ WARNING: This will delete ALL data (sessions, companies, logs).\n\nAre you ABSOLUTELY sure?"
    if messagebox.askyesno("Factory Reset", msg):
        import os
        app.db.close()
        if os.path.exists("parking_data.db"):
            os.remove("parking_data.db")
        messagebox.showinfo("Reset", "System reset successful. Please restart the application.")
        app.root.destroy()


# ══════════════════════════════════
#   EMAIL SETTINGS
# ══════════════════════════════════

def _build_email_section(parent, app):
    """Gmail SMTP email settings for customer messaging."""
    from config import EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_SMTP_HOST, EMAIL_SMTP_PORT
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="EMAIL / SMTP SETTINGS (FREE)",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 2))
    tk.Label(sec,
             text="Use Gmail App Password (Google → Security → 2FA → App Passwords)",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=14, pady=(0, 8))

    em = getattr(app, "email", None)
    fields = [
        ("Sender Gmail:",    "em_sender",  (em.sender   if em else EMAIL_SENDER)),
        ("SMTP Host:",       "em_host",    (em.host     if em else EMAIL_SMTP_HOST)),
        ("SMTP Port:",       "em_port",    str(em.port  if em else EMAIL_SMTP_PORT)),
    ]
    for label, key, default in fields:
        row = tk.Frame(sec, bg=C["bg2"])
        row.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(row, text=label, font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"],
                 width=22, anchor="w").pack(side="left")
        v = tk.StringVar(value=default)
        app.settings_vars[key] = v
        tk.Entry(row, textvariable=v, font=(C["mono"], 9), bg=C["bg3"], fg=C["text"],
                 insertbackground=C["text"], relief="flat", width=30
                 ).pack(side="left", ipady=3)

    # Password field (masked)
    row_pw = tk.Frame(sec, bg=C["bg2"])
    row_pw.pack(fill="x", padx=14, pady=(0, 4))
    tk.Label(row_pw, text="App Password:", font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"],
             width=22, anchor="w").pack(side="left")
    v_pw = tk.StringVar(value=(em.password if em else EMAIL_PASSWORD))
    app.settings_vars["em_password"] = v_pw
    tk.Entry(row_pw, textvariable=v_pw, show="*", font=(C["mono"], 9),
             bg=C["bg3"], fg=C["text"], insertbackground=C["text"],
             relief="flat", width=30).pack(side="left", ipady=3)

    # Buttons
    btn_row = tk.Frame(sec, bg=C["bg2"])
    btn_row.pack(fill="x", padx=14, pady=(4, 6))
    app._btn(btn_row, "Save & Test Email",
             lambda: _apply_email(app),
             C["info"], "#fff").pack(side="left", padx=(0, 8))

    em_ok = getattr(em, "enabled", False)
    app.em_status_lbl = tk.Label(
        sec,
        text="Email: " + ("READY ✅" if em_ok else "OFF — enter sender & password"),
        font=(C["mono"], 8, "bold"), bg=C["bg2"],
        fg=C["success"] if em_ok else C["warning"],
    )
    app.em_status_lbl.pack(anchor="w", padx=14, pady=(0, 8))


def _apply_email(app):
    sender   = app.settings_vars.get("em_sender",   tk.StringVar()).get().strip()
    password = app.settings_vars.get("em_password", tk.StringVar()).get().strip()
    host     = app.settings_vars.get("em_host",     tk.StringVar()).get().strip()
    try:
        port = int(app.settings_vars.get("em_port", tk.StringVar()).get().strip())
    except ValueError:
        port = 587

    app.email.reconfigure(sender, password, host, port)
    if app.email.enabled:
        import threading
        def _test():
            res = app.email.test()
            app.root.after(0, lambda: _finish_email_test(app, res))
        threading.Thread(target=_test, daemon=True).start()
        app._log("Email: testing connection...", "INFO")
    else:
        app._log("Email disabled — enter sender & password.", "INFO")
        if hasattr(app, "em_status_lbl"):
            app.em_status_lbl.configure(
                text="Email: OFF — enter sender & password", fg=C["warning"])


def _finish_email_test(app, res):
    if res == "OK":
        app._log("Email test sent to self ✅", "OK")
        if hasattr(app, "em_status_lbl"):
            app.em_status_lbl.configure(text="Email: READY ✅", fg=C["success"])
        messagebox.showinfo("Email", "Test email sent to yourself ✅\nCheck your inbox!")
    else:
        app._log(f"Email test failed: {res}", "ERR")
        if hasattr(app, "em_status_lbl"):
            app.em_status_lbl.configure(text=f"Email: ERROR — {res[:60]}", fg=C["danger"])
        messagebox.showerror("Email", f"Failed:\n{res}")


# ══════════════════════════════════
#   QR GATE CONTROL
# ══════════════════════════════════

def _build_qr_gate_section(parent, app):
    """Toggle whether a confirmed booking/QR is required for car entry."""
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="🔒 QR GATE CONTROL",
             font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 4))
    tk.Label(sec,
             text="When ON, cars without a confirmed booking or QR ticket are denied entry.",
             font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]
             ).pack(anchor="w", padx=14, pady=(0, 8))

    row = tk.Frame(sec, bg=C["bg2"])
    row.pack(fill="x", padx=14, pady=(0, 4))
    tk.Label(row, text="Require Booking / QR for Entry:",
             font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"]).pack(side="left")

    qr_gate_var = tk.BooleanVar(value=getattr(app, "require_qr", False))
    app.settings_vars["require_qr"] = qr_gate_var

    def _toggle():
        app.require_qr = qr_gate_var.get()
        state = "ON 🔒" if app.require_qr else "OFF 🔓"
        app._log(f"QR Gate: {state}", "OK" if app.require_qr else "INFO")
        gate_lbl.configure(
            text=f"Gate: {state}",
            fg=C["danger"] if app.require_qr else C["success"])

    tk.Checkbutton(
        row, variable=qr_gate_var,
        bg=C["bg2"], activebackground=C["bg2"], selectcolor=C["bg3"],
        command=_toggle,
    ).pack(side="left", padx=10)

    state_now = getattr(app, "require_qr", False)
    gate_lbl = tk.Label(
        sec,
        text=f"Gate: {'ON 🔒' if state_now else 'OFF 🔓'}",
        font=(C["mono"], 9, "bold"), bg=C["bg2"],
        fg=C["danger"] if state_now else C["success"],
    )
    gate_lbl.pack(anchor="w", padx=14, pady=(0, 10))


# ══════════════════════════════════
#   REGIONAL & LANGUAGE
# ══════════════════════════════════

def _build_language_section(parent, app):
    sec = tk.Frame(parent, bg=C["bg2"],
                   highlightbackground=C["border"], highlightthickness=1)
    sec.pack(fill="x", pady=(0, 10))

    tk.Label(sec, text="REGIONAL & LANGUAGE", font=(C["mono"], 8, "bold"),
             bg=C["bg2"], fg=C["text2"]).pack(anchor="w", padx=14, pady=(10, 6))

    btn_row = tk.Frame(sec, bg=C["bg2"])
    btn_row.pack(fill="x", padx=14, pady=(4, 10))
    
    app._btn(btn_row, "🇺🇸 English",
             lambda: _change_lang(app, "en"),
             C["bg3"], "#fff").pack(side="left", padx=(0, 8))
             
    app._btn(btn_row, "🇪🇬 العربية",
             lambda: _change_lang(app, "ar"),
             C["bg3"], "#fff").pack(side="left")

def _change_lang(app, code):
    if app.lang == code: return
    app.lang = code
    messagebox.showinfo("Language", "Language changed. Restarting UI...")
    # Refresh the UI (simplest way is to rebuild the nav and tabs)
    # For now, we'll just log it. In a real app, you'd trigger a full re-render.
    app._log(f"Language set to {code}", "OK")
    # For demo purposes, we'll just destroy and recreate the nav
    # But for a robust project, a restart is often cleaner.
    import sys
    import os
    os.execv(sys.executable, ['python'] + sys.argv)