"""
==============================================
  Smart Parking System — GUI Application
  gui/app.py
  ✅ + Dynamic Pricing Engine integration
==============================================
"""

import tkinter as tk
from tkinter import ttk, messagebox
import random
import json
import os
import time
import threading
import queue
from datetime import datetime
from collections import defaultdict

from config import (
    NUM_FLOORS, NUM_SLOTS, VIP_PLATES, SAMPLE_PLATES,
    FLOOR_NAMES, FLOOR_COLORS, C, DB_PATH,
    SERIAL_PORT, SERIAL_BAUD, MQTT_BROKER, MQTT_PORT, MQTT_TOPIC,
    TELEGRAM_TOKEN, TELEGRAM_CHAT, WEB_PORT,
    SERIAL_AVAILABLE, MQTT_AVAILABLE, ML_AVAILABLE,
    FLASK_AVAILABLE, REPORTLAB_AVAILABLE, OPENPYXL_AVAILABLE,
    TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, TWILIO_TO,
    REQUIRE_QR_ENTRY, switch_theme, API_SERVER_PORT,
    USE_API_GATEWAY, ENABLE_SERIAL,
)
from database        import ParkingDB
from core            import create_building, building_enter, building_exit, ai_route
from billing         import BillingManager
from iot             import SerialListener, MQTTListener
from services        import (
    TelegramNotifier, OccupancyPredictor, WhatsAppNotifier,
    VoiceService, WeatherService, EmailService
)
from web_dashboard   import start_web_server
from pricing_engine  import DynamicPricingEngine          # ← NEW
from qr_manager      import QRManager                     # ← NEW
from payment_gateway import PaymentGateway               # ← NEW
from translations    import TRANSLATIONS                # ← NEW
from report_scheduler import ReportScheduler            # ← NEW
from services.socket_client import SmartParkingSocketClient
from services.lpr_service import LPRScanner             # ← NEW
from services import bg_pool                            # ← Background Worker Pool

from gui.tabs.parking_tab   import build_tab as build_parking
from gui.tabs.heatmap_tab   import build_tab as build_heatmap
from gui.tabs.dashboard_tab import build_tab as build_dashboard
from gui.tabs.billing_tab   import build_tab as build_billing
from gui.tabs.pricing_tab   import build_tab as build_pricing   # ← NEW
from gui.tabs.booking_tab   import build_tab as build_booking
from gui.tabs.history_tab   import build_tab as build_history
from gui.tabs.predict_tab   import build_tab as build_predict
from gui.tabs.settings_tab  import build_tab as build_settings
from gui.tabs.reports_tab   import build_tab as build_reports     # ← NEW
from gui.tabs.b2b_tab       import build_tab as build_b2b         # ← NEW
from gui.tabs.ev_tab        import build_tab as build_ev          # ← NEW
from gui.tabs.multi_parking_tab import build_tab as build_multi_parking # ← NEW
from gui.tabs.valet_tab import build_tab as build_valet             # ← NEW
from gui.tabs.customers_tab import build_tab as build_customers     # ← NEW
from gui.tabs.maintenance_tab import build_tab as build_maintenance # ← NEW
from gui.tabs.map_tab         import build_tab as build_map         # ← NEW
from gui.tabs.users_tab        import build_tab as build_users        # ← NEW
from gui.tabs.mobile_users_tab import build_tab as build_mobile_users  #   Mobile Control
from gui.tabs.whatsapp_tab import build_tab as build_whatsapp  # ← NEW
from gui.tabs.cameras_tab      import build_tab as build_cameras


# ══════════════════════════════════════════════════════════════════════════════
#   MAIN APPLICATION CLASS
# ══════════════════════════════════════════════════════════════════════════════



class SmartParkingApp:

    def __init__(self, root, role="admin", user_name="admin"):
        self.root = root
        self.role = role
        self.session_user = user_name
        self.lang         = "en"                         # ← NEW
        
        title_suffix = " (Admin)" if role == "admin" else " (Cashier)"
        self.root.title("Smart Parking — Full Stack AI System" + title_suffix)
        self.root.configure(bg=C["bg"])
        self.root.minsize(1100, 720)

        # ── Core state ────────────────────────────────────────────────────────
        if USE_API_GATEWAY:
            from services.api_client import SmartParkingAPIClient
            self.db = SmartParkingAPIClient()
        else:
            self.db             = ParkingDB()
        self.building       = create_building()
        self.elevator_floor = 1
        self.scenario_job   = None
        self.current_tab    = "parking"
        self.usage_count    = self.db.get_heatmap()
        stats               = self.db.get_stats()
        self.total_entries  = stats["total_entries"]
        self.total_exits    = stats["total_exits"]
        self.alerts         = []
        
        # ── Specialized Modules ───────────────────────────────────────────
        self.pricing_engine = DynamicPricingEngine()
        self.qr_manager     = QRManager()
        self.payment        = PaymentGateway()
        self.telegram       = TelegramNotifier(TELEGRAM_TOKEN, TELEGRAM_CHAT)
        self.whatsapp       = WhatsAppNotifier(TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, TWILIO_TO)
        self.scheduler      = ReportScheduler(self.db, self.telegram, self.whatsapp)
        self.current_theme  = "dark"

        # ── Services ─────────────────────────────────────────────────────────
        self.predictor      = OccupancyPredictor()
        self.predictor.train(self.db)
        self.qr_manager     = QRManager()
        self.voice          = VoiceService()
        self.weather        = WeatherService()
        self.email          = EmailService()
        self.lpr            = LPRScanner()
        self.require_qr     = REQUIRE_QR_ENTRY
        
        # ── ALPR Camera Integration ──
        from services.alpr_service import ALPRService
        from config import CAMERA_ENTRY_URL, CAMERA_EXIT_URL
        self.alpr_entry = ALPRService(CAMERA_ENTRY_URL)
        self.alpr_exit  = ALPRService(CAMERA_EXIT_URL)
        
        # Start Auto-Scanning in background (only if URLs are set)
        if CAMERA_ENTRY_URL is not None:
            self.alpr_entry.start_auto_scan(lambda p: self.root.after(0, lambda: self.do_enter(p)))
        if CAMERA_EXIT_URL is not None:
            self.alpr_exit.start_auto_scan(lambda p: self.root.after(0, lambda: self.do_exit(p)))
        
        self.db.ensure_tables()
        self.sensor_status_display = {i: "FREE" for i in range(1, 7)}
        self.entry_lpr_data = {"plate": "None", "confidence": 0.0, "crop_path": "", "received_at": 0.0}
        self.exit_lpr_data  = {"plate": "None", "confidence": 0.0, "crop_path": "", "received_at": 0.0}

        # ── IoT listeners ─────────────────────────────────────────────────────

        # ── IoT listeners ─────────────────────────────────────────────────────
        self.serial_listener = SerialListener(
            SERIAL_PORT, SERIAL_BAUD, self._sensor_callback)
        self.mqtt_listener   = MQTTListener(
            MQTT_BROKER, MQTT_PORT, MQTT_TOPIC, self._sensor_callback)

        # ── Delegate function slots (filled by tabs at build time) ────────────
        self._heatmap_draw_fn    = None
        self._dashboard_draw_fn  = None
        self._history_refresh_fn = None
        self._bookings_refresh_fn= None
        self._predict_fn         = None
        self._billing_summary_fn = None
        self._pricing_refresh_fn = None   # ← NEW
        self._reports_refresh_fn = None
        self._b2b_refresh_fn     = None
        self._ev_refresh_fn      = None
        self._multi_parking_refresh_fn = None
        self._valet_refresh_fn   = None
        self._customers_refresh_fn = None
        self._maintenance_refresh_fn = None
        self._map_refresh_fn         = None

        # ── Start Shift ──
        self.db.start_shift(self.session_user)
        self.shift_collected = 0.0
        
        # Cache for expensive stats
        self._cached_revenue = self.db.get_total_revenue()
        self._cached_rating = self.db.get_avg_rating()
        
        # ── UI Queue ──────────────────────────────────────────────────────────
        self.ui_queue = queue.Queue()
        
        # Load initial state from DB
        self.sync_building_from_db()
        
        # ── Build everything ──────────────────────────────────────────────────
        self._build_ui()
        self._refresh()
        self._update_stats_cache() # Initial trigger
        self._auto_refresh_loop() # Start periodic updates
        self._process_ui_queue() # Start UI queue processor
        self._log("System initialized — Full Stack + Dynamic Pricing", "OK")

        if SERIAL_AVAILABLE and ENABLE_SERIAL:
            self.serial_listener.start()
        else:
            self._log("Serial communication is disabled (not using Arduino)", "INFO")
        self.mqtt_listener.start()

        if FLASK_AVAILABLE:
            start_web_server(self._get_web_state, WEB_PORT)
            import web_dashboard as _wd

            # Start WebSocket client for real-time event-driven updates
            # (no direct coupling with api_server — all communication via SocketIO)
            self.socket_client = SmartParkingSocketClient(self)
            self.socket_client.start()
            self._log(f"SocketIO client started — listening on ws://localhost:{API_SERVER_PORT}", "OK")

            ip = "?"
            try:
                import socket
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
            except: pass

            self._log(f"Web: http://localhost:{WEB_PORT}  |  API: http://{ip}:{API_SERVER_PORT}  |  App: http://{ip}:5173", "OK")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ══════════════════════════════════════════════════════════════════════════
    #   LIFECYCLE
    # ══════════════════════════════════════════════════════════════════════════

    def _process_ui_queue(self):
        try:
            while True:
                task = self.ui_queue.get_nowait()
                if callable(task):
                    try:
                        task()
                    except Exception as e:
                        print(f"Error in UI queue task: {e}")
        except queue.Empty:
            pass
        self.root.after(100, self._process_ui_queue)

    def _on_close(self):
        self.serial_listener.stop()
        self.mqtt_listener.stop()
        if hasattr(self, 'scheduler') and self.scheduler:
            self.scheduler.stop()
        # Stop SocketIO client
        if hasattr(self, 'socket_client') and self.socket_client:
            try:
                self.socket_client.stop()
            except Exception:
                pass
        # Drain background pool gracefully (wait up to 2s)
        try:
            bg_pool.stop(wait=False)
        except Exception:
            pass
        self.db.close()
        self.root.destroy()

    def check_registration_finished(self, plate: str) -> bool:
        """Check if a plate has completed registration (name is no longer 'New Customer')."""
        cust = self.db.get_customer(plate)
        if cust:
            c = dict(cust)
            return c.get("name") != "New Customer" and bool(c.get("phone"))
        return False

    # ══════════════════════════════════════════════════════════════════════════
    #   BUILD UI
    # ══════════════════════════════════════════════════════════════════════════

    def _tr(self, key):
        """Translate a key based on current language."""
        return TRANSLATIONS[self.lang].get(key, key)

    def _build_ui(self):
        # ── Main Layout Container ──────────────────────────────────────────────
        self.main_container = tk.Frame(self.root, bg=C["bg"])
        self.main_container.pack(fill="both", expand=True)

        # 1. Sidebar (Left)
        self.sidebar = tk.Frame(self.main_container, bg=C["bg2"], width=220, highlightbackground=C["border"], highlightthickness=1)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # 2. Main Area (Right)
        self.main_area = tk.Frame(self.main_container, bg=C["bg"])
        self.main_area.pack(side="left", fill="both", expand=True)

        # ── Sidebar Content ───────────────────────────────────────────────────
        logo_f = tk.Frame(self.sidebar, bg=C["bg2"], pady=25)
        logo_f.pack(fill="x")
        tk.Label(logo_f, text="🅿️ SMART\nPARKING", font=(C["mono"], 16, "bold"), bg=C["bg2"], fg=C["text"]).pack()
        tk.Frame(self.sidebar, bg=C["border"], height=1).pack(fill="x", padx=20, pady=(0, 10))

        # Scrollable Sidebar Buttons Area
        sb_canvas = tk.Canvas(self.sidebar, bg=C["bg2"], highlightthickness=0)
        sb_scrollbar = tk.Scrollbar(self.sidebar, orient="vertical", command=sb_canvas.yview)
        self.btn_container = tk.Frame(sb_canvas, bg=C["bg2"])

        self.btn_container.bind("<Configure>", lambda e: sb_canvas.configure(scrollregion=sb_canvas.bbox("all")))
        sb_canvas.create_window((0, 0), window=self.btn_container, anchor="nw", width=200)
        sb_canvas.configure(yscrollcommand=sb_scrollbar.set)
        
        sb_canvas.pack(side="left", fill="both", expand=True)
        sb_scrollbar.pack(side="right", fill="y")
        
        # Mouse-wheel scrolling support
        def _on_mousewheel(event):
            sb_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        sb_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        # Sidebar Footer (User Info)
        side_footer = tk.Frame(self.sidebar, bg=C["bg3"], pady=12)
        side_footer.pack(side="bottom", fill="x")
        tk.Label(side_footer, text=f"👤 {self.session_user.upper()}", font=(C["sans"], 9, "bold"), bg=C["bg3"], fg=C["text"]).pack()
        tk.Label(side_footer, text=f"Role: {self.role}", font=(C["mono"], 7), bg=C["bg3"], fg=C["text3"]).pack()

        # ── Header bar (in Main Area) ─────────────────────────────────────────
        hdr = tk.Frame(self.main_area, bg=C["bg2"],
                       highlightbackground=C["border"], highlightthickness=1)
        hdr.pack(fill="x", padx=10, pady=(10, 0))

        tk.Label(
            hdr, text="SMART PARKING",
            font=(C["sans"], 16, "bold"), bg=C["bg2"], fg=C["text"]
        ).pack(side="left", padx=20, pady=12)

        tk.Label(
            hdr,
            text="|  FULL STACK AI MANAGEMENT",
            font=(C["sans"], 9, "bold"), bg=C["bg2"], fg=C["info"]
        ).pack(side="left")

        self.status_lbl = tk.Label(
            hdr, text=" ● ONLINE", font=(C["sans"], 10, "bold"),
            bg=C["bg2"], fg=C["success"]
        )
        self.status_lbl.pack(side="right", padx=(5, 20))

        # Theme Toggle Button
        theme_icon = "🌙" if self.current_theme == "dark" else "☀️"
        self.theme_btn = tk.Button(
            hdr, text=theme_icon, font=(C["sans"], 12),
            bg=C["bg2"], fg=C["text"], relief="flat", cursor="hand2",
            command=self._toggle_theme
        )
        self.theme_btn.pack(side="right", padx=10)

        # Search bar
        srch_f = tk.Frame(hdr, bg=C["bg2"])
        srch_f.pack(side="right", padx=10)
        tk.Label(srch_f, text="🔍", font=(C["mono"], 10), bg=C["bg2"], fg=C["text3"]).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(srch_f, textvariable=self.search_var, width=15, 
                                     bg=C["bg3"], fg=C["text"], relief="flat", insertbackground="white")
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<Return>", lambda e: self._do_search())

        # ── Connection / status bar ───────────────────────────────────────────
        conn_bar = tk.Frame(self.main_area, bg=C["bg3"],
                            highlightbackground=C["border"], highlightthickness=1)
        conn_bar.pack(fill="x", padx=10, pady=(4, 0))

        self.conn_serial_lbl = tk.Label(
            conn_bar,
            text="Serial: " + ("available" if SERIAL_AVAILABLE else "no pyserial"),
            font=(C["mono"], 8), bg=C["bg3"],
            fg=C["warning"] if SERIAL_AVAILABLE else C["text3"]
        )
        self.conn_serial_lbl.pack(side="left", padx=10, pady=4)

        self.conn_mqtt_lbl = tk.Label(
            conn_bar,
            text="MQTT: connecting..." if MQTT_AVAILABLE else "MQTT: no paho",
            font=(C["mono"], 8), bg=C["bg3"],
            fg=C["warning"] if MQTT_AVAILABLE else C["text3"]
        )
        self.conn_mqtt_lbl.pack(side="left", padx=10)

        for text, ok in [
            ("ML: ready"  if ML_AVAILABLE        else "ML: no sklearn",        ML_AVAILABLE),
            (f"Web: http://localhost:{WEB_PORT}"  if FLASK_AVAILABLE
             else "Web: no flask",                                               FLASK_AVAILABLE),
            ("PDF: ready" if REPORTLAB_AVAILABLE  else "PDF: pip install reportlab", REPORTLAB_AVAILABLE),
            ("Excel: ready" if OPENPYXL_AVAILABLE else "Excel: pip install openpyxl", OPENPYXL_AVAILABLE),
        ]:
            tk.Label(conn_bar, text=text, font=(C["mono"], 8), bg=C["bg3"],
                     fg=C["success"] if ok else C["text3"]).pack(side="left", padx=10)

        # Pricing status label — updated when engine toggles
        self.pricing_status_lbl = tk.Label(
            conn_bar,
            text="Pricing: ON" if self.pricing_engine.enabled else "Pricing: OFF",
            font=(C["mono"], 8), bg=C["bg3"],
            fg=C["success"] if self.pricing_engine.enabled else C["warning"]
        )
        self.pricing_status_lbl.pack(side="left", padx=10)

        # LPR Server status (Port 8000)
        self.lpr_server_f = tk.Frame(conn_bar, bg=C["bg3"])
        self.lpr_server_f.pack(side="left", padx=10)
        
        self.lpr_led = tk.Canvas(self.lpr_server_f, width=10, height=10, bg=C["bg3"], highlightthickness=0)
        self.lpr_led.pack(side="left", padx=(0, 5))
        self.lpr_led_circle = self.lpr_led.create_oval(1, 1, 9, 9, fill=C["success"])
        
        self.lpr_server_lbl = tk.Label(
            self.lpr_server_f,
            text="LPR Server: Port 8000 (Ready)",
            font=(C["mono"], 8), bg=C["bg3"], fg=C["text2"]
        )
        self.lpr_server_lbl.pack(side="left")

        # ── Stats row ─────────────────────────────────────────────────────────
        sf = tk.Frame(self.main_area, bg=C["bg"])
        sf.pack(fill="x", padx=10, pady=(8, 0))
        self.svars = {}

        for col, (lbl, key, color) in enumerate([
            ("TOTAL FREE",    "free",    C["success"]),
            ("OCCUPIED",      "occ",     C["danger"]),
            ("RESERVED",      "res",     C["warning"]),
            ("LOAD %",        "pct",     C["text"]),
            ("TOTAL ENTRIES", "entries", C["info"]),
            ("REVENUE (EGP)", "revenue", C["warning"]),
        ]):
            f = tk.Frame(sf, bg=C["bg2"],
                         highlightbackground=C["border"], highlightthickness=1)
            f.grid(row=0, column=col, sticky="ew", padx=(0, 6 if col < 5 else 0))
            sf.columnconfigure(col, weight=1)
            tk.Label(f, text=lbl, font=(C["mono"], 7),
                     bg=C["bg2"], fg=C["text3"]).pack(pady=(6, 0))
            v = tk.StringVar(value="0")
            self.svars[key] = v
            tk.Label(f, textvariable=v, font=(C["mono"], 18, "bold"),
                     bg=C["bg2"], fg=color).pack(pady=(0, 6))

        # ── Occupancy progress bar ─────────────────────────────────────────────
        bw = tk.Frame(self.main_area, bg=C["bg2"],
                      highlightbackground=C["border"], highlightthickness=1)
        bw.pack(fill="x", padx=10, pady=(6, 0))

        bt = tk.Frame(bw, bg=C["bg2"])
        bt.pack(fill="x", padx=12, pady=(6, 2))
        tk.Label(bt, text="TOTAL OCCUPANCY",
                 font=(C["mono"], 7), bg=C["bg2"], fg=C["text3"]).pack(side="left")
        self.bar_lbl = tk.Label(bt, text=f"0 / {NUM_FLOORS * NUM_SLOTS}",
                                font=(C["mono"], 7), bg=C["bg2"], fg=C["text2"])
        self.bar_lbl.pack(side="right")

        trk = tk.Frame(bw, bg=C["bg3"], height=8)
        trk.pack(fill="x", padx=12, pady=(0, 8))
        trk.pack_propagate(False)
        self.bar_fill = tk.Frame(trk, bg=C["success"], height=8)
        self.bar_fill.place(relx=0, rely=0, relwidth=0.0, relheight=1)

        # ── Tab buttons (Sidebar) ─────────────────────────────────────────────
        self.tab_btns = {}

        tab_defs = [
            ("parking",   "🅿️ Parking"),
            ("heatmap",   "🔥 Heatmap"),
            ("dashboard", "📊 Dashboard"),
            ("billing",   "💰 Billing"),
            ("pricing",   "🏷️ Pricing"),
            ("booking",   "📅 Booking"),
            ("history",   "🕒 History"),
            ("predict",   "📈 Predict"),
            ("settings",  "⚙️ Settings"),
            ("reports",   "📄 Reports"),
            ("b2b",       "🏢 B2B"),
            ("valet",     "🤵 Valet"),
            ("customers", "👥 Loyalty"),
            ("maintenance", "🔧 Maint"),
            ("map",          "🗺️ Map"),
            ("users",        "👤 Users"),
            ("mobile_users", "📱 Mobile Users"),
            ("whatsapp",     "💬 WhatsApp Manager"),
            ("ev",           "⚡ EV"),
            ("multi",        "📍 Locs"),
            ("cameras",   "🎥 Cameras"),
        ]
        
        if self.role == "cashier":
            tab_defs = [
                ("parking",   "🅿️ Parking"),
                ("booking",   "📅 Booking"),
                ("billing",   "💰 Billing"),
                ("valet",     "🤵 Valet"),
                ("ev",        "⚡ EV"),
                ("cameras",   "🎥 Cameras"),
            ]

        for name, label in tab_defs:
            btn_frame = tk.Frame(self.btn_container, bg=C["bg2"])
            btn_frame.pack(fill="x", pady=2, padx=10)
            
            b = tk.Button(
                btn_frame, text=label, font=(C["sans"], 10, "bold"),
                bg=C["bg2"],
                fg=C["text2"],
                activebackground=C["bg3"],
                activeforeground=C["text"],
                relief="flat", cursor="hand2", padx=15, pady=8,
                anchor="w",
                command=lambda n=name: self._switch_tab(n)
            )
            b.pack(fill="x")
            
            def on_ent(e, btn=b):
                if btn["state"] != "disabled":
                    btn.configure(bg=C["bg3"], fg=C["text"])
            def on_lev(e, btn=b, nm=name):
                if self.current_tab != nm:
                    btn.configure(bg=C["bg2"], fg=C["text2"])
                else:
                    btn.configure(bg=C["info"], fg="white")

            b.bind("<Enter>", on_ent)
            b.bind("<Leave>", on_lev)
            self.tab_btns[name] = b

        # ── Content frame ─────────────────────────────────────────────────────
        self.content = tk.Frame(self.main_area, bg=C["bg"])
        self.content.pack(fill="both", expand=True, padx=10, pady=(6, 0))

        # TTK dark style — defined once here before any Treeview is created
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.Treeview",
                        background=C["bg2"], foreground=C["text"],
                        fieldbackground=C["bg2"], rowheight=24,
                        font=(C["mono"], 8))
        style.configure("Dark.Treeview.Heading",
                        background=C["bg3"], foreground=C["text2"],
                        font=(C["mono"], 8, "bold"))
        style.map("Dark.Treeview",
                  background=[("selected", C["border"])],
                  foreground=[("selected", C["text"])])

        # ── Build all tab frames ───────────────────────────────────────────────
        self.tab_frames = {}
        self.tab_frames["parking"]   = build_parking(self.content,   self)
        self.tab_frames["booking"]   = build_booking(self.content,   self)
        self.tab_frames["billing"]   = build_billing(self.content,   self)
        self.tab_frames["ev"]        = build_ev(self.content,        self)
        self.tab_frames["valet"]     = build_valet(self.content,     self)
        
        if self.role == "admin":
            self.tab_frames["heatmap"]   = build_heatmap(self.content,   self)
            self.tab_frames["dashboard"] = build_dashboard(self.content, self)
            self.tab_frames["pricing"]   = build_pricing(self.content,   self)
            self.tab_frames["history"]   = build_history(self.content,   self)
            self.tab_frames["predict"]   = build_predict(self.content,   self)
            self.tab_frames["settings"]  = build_settings(self.content,  self)
            self.tab_frames["reports"]   = build_reports(self.content,   self)
            self.tab_frames["b2b"]       = build_b2b(self.content,       self)
            self.tab_frames["customers"] = build_customers(self.content, self)
            self.tab_frames["maintenance"] = build_maintenance(self.content, self)
            self.tab_frames["map"]         = build_map(self.content, self)
            self.tab_frames["users"]        = build_users(self.content, self)
            self.tab_frames["mobile_users"] = build_mobile_users(self.content, self)
            self.tab_frames["whatsapp"] = build_whatsapp(self.content, self)
            self.tab_frames["multi"]        = build_multi_parking(self.content, self)
            self.tab_frames["cameras"]      = build_cameras(self.content, self)

        self._switch_tab("parking")

        # ── Bottom status bar ─────────────────────────────────────────────────
        bot = tk.Frame(self.main_area, bg=C["bg2"],
                       highlightbackground=C["border"], highlightthickness=1)
        bot.pack(fill="x", padx=10, pady=8)

        self.msg_lbl = tk.Label(bot, text="Ready",
                                font=(C["sans"], 9), bg=C["bg2"], fg=C["text2"])
        self.msg_lbl.pack(side="left", padx=12, pady=5)

        db_size = os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0
        self.db_lbl = tk.Label(
            bot, text=f"DB: {DB_PATH}  ({db_size} bytes)",
            font=(C["mono"], 8), bg=C["bg2"], fg=C["success"]
        )
        self.db_lbl.pack(side="right", padx=12, pady=5)

    # ══════════════════════════════════════════════════════════════════════════
    #   TAB SWITCHING
    # ══════════════════════════════════════════════════════════════════════════

    def _switch_tab(self, name):
        for fr in self.tab_frames.values():
            if fr: # Safety check
                fr.pack_forget()
        if self.tab_frames.get(name):
            self.tab_frames[name].pack(fill="both", expand=True)
        self.current_tab = name

        for n, b in self.tab_btns.items():
            if n == name:
                b.configure(bg=C["info"], fg="white")
            else:
                b.configure(bg=C["bg2"], fg=C["text2"])

        # per-tab refresh calls
        if   name == "heatmap"   and self._heatmap_draw_fn:
            self.root.after(50, self._heatmap_draw_fn)
        elif name == "dashboard" and self._dashboard_draw_fn:
            self.root.after(50, self._dashboard_draw_fn)
        elif name == "history"   and self._history_refresh_fn:
            self.root.after(50, self._history_refresh_fn)
        elif name == "booking"   and self._bookings_refresh_fn:
            self._bookings_refresh_fn()
        elif name == "predict"   and self._predict_fn:
            self.root.after(50, self._predict_fn)
        elif name == "billing"   and self._billing_summary_fn:
            self._billing_summary_fn()
        elif name == "pricing"   and self._pricing_refresh_fn:   # ← NEW
            self.root.after(50, self._pricing_refresh_fn)
        elif name == "reports"   and self._reports_refresh_fn:
            self.root.after(50, self._reports_refresh_fn)
        elif name == "b2b"       and self._b2b_refresh_fn:
            self.root.after(50, self._b2b_refresh_fn)
        elif name == "ev"        and self._ev_refresh_fn:
            self.root.after(50, self._ev_refresh_fn)
        elif name == "valet"     and self._valet_refresh_fn:
            self.root.after(50, self._valet_refresh_fn)
        elif name == "customers" and self._customers_refresh_fn:
            self.root.after(50, self._customers_refresh_fn)
        elif name == "maintenance" and self._maintenance_refresh_fn:
            self.root.after(50, self._maintenance_refresh_fn)
        elif name == "map"         and self._map_refresh_fn:
            self.root.after(50, self._map_refresh_fn)
        elif name == "multi"     and self._multi_parking_refresh_fn:
            self.root.after(50, self._multi_parking_refresh_fn)

    def _toggle_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        switch_theme(self.current_theme)
        
        # Save current tab
        last_tab = self.current_tab
        
        # Destroy and Rebuild UI
        self.main_container.destroy()
        self.root.configure(bg=C["bg"])
        self._build_ui()
        self._switch_tab(last_tab)
        self._refresh()

    def _do_search(self):
        plate = self.search_var.get().strip().upper()
        if not plate: return
        
        found = False
        for f in range(1, NUM_FLOORS + 1):
            for s in range(1, NUM_SLOTS + 1):
                if self.building[f][s]["plate"] == plate:
                    found = True
                    self._switch_tab("map") # or "parking"
                    # Highlight logic for Map
                    self.map_floor_var.set(f)
                    self._map_refresh_fn()
                    # Add a highlight circle on canvas
                    # (In a real app, we'd pass coords)
                    messagebox.showinfo("Search", f"Vehicle {plate} found at Floor {f}, Slot {s}")
                    break
            if found: break
            
        if not found:
            messagebox.showwarning("Search", f"Vehicle {plate} not found in the lot.")
        self.search_var.set("")

    # ══════════════════════════════════════════════════════════════════════════
    #   SENSOR / IOT CALLBACK
    # ══════════════════════════════════════════════════════════════════════════

    def _sensor_callback(self, event_type, data):
        self.root.after(0, self._handle_sensor_event, event_type, data)

    def _handle_sensor_event(self, event_type, data):
        if event_type == "serial_status":
            if data.get("connected"):
                self._log(f"Arduino connected on {data['port']}", "OK")
                self.conn_serial_lbl.configure(
                    text=f"Serial: {data['port']}", fg=C["success"])
            else:
                self._log(f"Serial error: {data.get('error','?')}", "ERR")
                self.conn_serial_lbl.configure(
                    text="Serial: disconnected", fg=C["danger"])

        elif event_type == "mqtt_status":
            if data.get("connected"):
                self._log(f"MQTT connected: {data['broker']}", "OK")
                self.conn_mqtt_lbl.configure(
                    text=f"MQTT: {data['broker']}", fg=C["success"])
            else:
                self.conn_mqtt_lbl.configure(
                    text="MQTT: disconnected", fg=C["danger"])

        elif event_type == "sensor":
            slot  = data.get("slot")
            state = data.get("state", "").upper()
            if slot in self.sensor_status_display:
                self.sensor_status_display[slot] = state
                self._log(f"[SENSOR] Spot {slot} status: {state}", "INFO")



    def _process_exit_billing(self, plate, skip_ui=False):
        """
        Calculate fee using DynamicPricingEngine if enabled,
        otherwise fallback to regular BillingManager.
        """

        open_sess = self.db.get_open_session(plate)
        if not open_sess:
            self.db.log_exit(plate)
            return

        is_vip  = bool(open_sess["is_vip"])
        try:
            vtype = open_sess["vehicle_type"]
        except (IndexError, KeyError):
            vtype = "car"
            
        floor = open_sess["floor"]
        slot  = open_sess["slot"]
        entry_t = open_sess["entry_time"]
        exit_t  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Occupancy الحالي لحساب الـ tier
        total    = NUM_FLOORS * NUM_SLOTS
        occupied = sum(
            1 for f in self.building.values()
            for s in f.values() if s["status"] == "OCCUPIED"
        )
        occ_pct = round((occupied / total) * 100, 1)

        if self.pricing_engine.enabled:
            has_pre = self.db.has_confirmed_booking(plate)
            result  = self.pricing_engine.calculate_dynamic_fee(
                entry_t, exit_t, plate, is_vip, self.db,
                occupancy_pct=occ_pct,
                has_prebooking=has_pre,
                vtype=vtype
            )
            fee        = result["final_fee"]
            duration_m = result["duration_m"]

            # سجّل في pricing_log
            self.db.log_pricing_decision(
                plate, entry_t, exit_t, occ_pct,
                result["tier"], result["multiplier"],
                result["base_fee"], fee,
                json.dumps({
                    "loyalty": result.get("loyalty_discount",    0),
                    "vip":     result.get("vip_discount",        0),
                    "pre":     result.get("prebooking_discount", 0),
                })
            )
            disc = f" | {result['tier'].upper()} {result['multiplier']}x"
            saved = result.get("total_discount", 0)
            if saved:
                disc += f" | -{saved} EGP saved"
        else:
            duration_m, fee = BillingManager.calculate_fee(entry_t, exit_t, is_vip)
            disc = " (VIP 20% off)" if is_vip else ""

        # --- NEW: Payment and Rating Flow ---
        if skip_ui:
            # Automated checkout (e.g. batch or prepaid)
            self.db.log_exit_with_fee(plate, fee, exit_t)
            self._log(f"Automated Exit: {plate} | {fee} EGP", "OK")
            self.shift_collected += fee
            # Broadcast to Web/Mobile via socket client
            if hasattr(self, 'socket_client'):
                # tier is only defined when pricing engine is enabled
                exit_tier = result.get("tier", "normal") if self.pricing_engine.enabled else "normal"
                bg_pool.submit(self.socket_client.broadcast_occupancy, {"event": "exit", "plate": plate, "floor": floor, "slot": slot, "fee": fee, "duration_m": duration_m, "tier": exit_tier})
        else:
            self._handle_payment_ui(plate, fee, exit_t, duration_m, disc, floor, slot)


    def _show_rating_dialog(self, plate, fee, exit_t):
        win = tk.Toplevel(self.root)
        win.title(self._tr("rate_service"))
        win.geometry("300x180")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", lambda: [win.destroy(), self._refresh()])

        tk.Label(win, text=self._tr("how_was_exp"), bg=C["bg"], fg=C["text"], wraplength=250).pack(pady=15)
        
        star_fr = tk.Frame(win, bg=C["bg"])
        star_fr.pack()
        
        def set_rate(n):
            # Session is already closed, just update the rating
            # Use bg_pool to avoid blocking the main thread
            def _write_rating():
                with self.db._lock:
                    cur = self.db.conn.cursor()
                    cur.execute("UPDATE sessions SET rating = ? WHERE plate = ? AND exit_time = ?", (n, plate, exit_t))
                    self.db.conn.commit()
                self.root.after(0, lambda: self._log(f"Session rated with {n} stars.", "OK"))
                self.root.after(0, self._update_stats_cache)
                self.root.after(0, self._refresh)
            bg_pool.submit(_write_rating)
            win.destroy()

        for i in range(1, 6):
            btn = tk.Button(star_fr, text=f"{i}⭐", command=lambda n=i: set_rate(n), 
                      bg=C["bg2"], fg=C["warning"], relief="flat", width=4)
            btn.pack(side="left", padx=2)

    def _handle_payment_ui(self, plate, amount, exit_t, duration_m, disc_text, floor=None, slot=None):
        """Show a custom dialog to select payment method."""
        win = tk.Toplevel(self.root)
        win.title(self._tr("payment_title"))
        win.geometry("350x500")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        # Centre on screen
        win.update_idletasks()
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"350x500+{(sw-350)//2}+{(sh-500)//2}")

        def on_close():
            self._log(f"Exit cancelled for {plate} (Payment aborted)", "ERR")
            win.grab_release()
            win.destroy()
            self._refresh()

        win.protocol("WM_DELETE_WINDOW", on_close)

        # 🔊 Voice farewell with fee
        self.voice.farewell_car(plate, amount)

        loc_text = f"Floor {floor} | Slot {slot}" if floor and slot else ""
        if loc_text:
            tk.Label(win, text=loc_text, font=(C["mono"], 12, "bold"),
                     bg=C["bg"], fg=C["info"]).pack(pady=(15, 5))

        tk.Label(win, text=f"Plate: {plate}", font=(C["sans"], 12),
                 bg=C["bg"], fg=C["text"]).pack(pady=5)

        tk.Label(win, text=f"{self._tr('total')}: {amount:.2f} EGP", font=(C["mono"], 16, "bold"),
                 bg=C["bg"], fg=C["warning"]).pack(pady=10)

        phone_var = tk.StringVar()
        tk.Label(win, text="Phone (for Wallet):", bg=C["bg"], fg=C["text2"]).pack()
        ent = tk.Entry(win, textvariable=phone_var, bg=C["bg3"], fg=C["text"], relief="flat", insertbackground="white")
        ent.pack(pady=5, padx=20, fill="x")

        # Processing status label (hidden until payment starts)
        pay_status = tk.Label(win, text="", font=(C["sans"], 10, "bold"),
                              bg=C["bg"], fg=C["warning"])
        pay_status.pack(pady=2)

        def _process_background_tasks():
            try:
                # 1. Generate REAL PDF
                os.makedirs("receipts", exist_ok=True)
                sess = self.db.get_last_completed_session(plate)
                pdf_path = BillingManager.generate_receipt_pdf(
                    plate=plate,
                    floor=sess["floor"] if sess else 0,
                    slot=sess["slot"] if sess else 0,
                    entry_time=sess["entry_time"] if sess else "N/A",
                    exit_time=exit_t,
                    duration_m=duration_m,
                    fee=amount,
                    is_vip=(plate in VIP_PLATES),
                    output_path=f"receipts/receipt_{plate}_{int(time.time())}.pdf"
                )

                # 2. Get IP and Send WhatsApp with receipt link (via bg_pool with retry)
                import socket
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
                except: ip = "localhost"

                if hasattr(self, "whatsapp") and self.whatsapp.enabled:
                    customer = self.db.get_customer(plate)
                    customer_dict = dict(customer) if customer else {}
                    phone = customer_dict.get("phone")
                    if phone:
                        receipt_url = f"http://{ip}:{API_SERVER_PORT}/receipt/{plate}"
                        receipt_msg = (
                            f"Payment Successful! ✅\n"
                            f"Plate: {plate}\n"
                            f"Amount: {amount:.2f} EGP\n\n"
                            f"Thank you for choosing Smart Parking! 🅿️"
                        )
                        self.send_whatsapp_logged(receipt_msg, phone, pdf_path)
            except Exception as e:
                print(f"Background task error: {e}")

        def _do_pay_task(method, ph):
            try:
                # 1. Process payment
                res = PaymentGateway.process_payment(plate, amount, method, ph)

                if res.success:
                    # 2. Log payment to DB
                    pay_id = PaymentGateway.log_payment(self.db, plate, res)

                    # 3. Update exit status in DB
                    try:
                        self.db.log_exit_with_fee(plate, amount, exit_t)
                    except Exception as db_e:
                        print(f"DB Error during log_exit_with_fee: {db_e}")
                        self.root.after(0, lambda: messagebox.showerror("Database Error", "Failed to finalize exit in DB."))
                        self.root.after(0, _re_enable_btns)
                        return

                    # 3.2. Free the slot in building memory
                    if floor and slot:
                        from core import _free_slot
                        _free_slot(self.building, floor, slot)
                        if hasattr(self, 'socket_client'):
                            try:
                                self.socket_client.broadcast_occupancy({"event": "exit", "plate": plate, "floor": floor, "slot": slot})
                            except Exception as e:
                                print(f"SocketIO broadcast error: {e}")

                    # 3.5. Trigger Hardware Gates, Log Event, Update Stats
                    self.total_exits += 1
                    self._update_db_size()

                    def _trigger_exit_gates():
                        try:
                            self.serial_listener.send_command("GATE_EXIT_OPEN")
                            self.mqtt_listener.send_command("smart_parking/gates", "EXIT_OPEN")
                        except: pass
                    threading.Thread(target=_trigger_exit_gates, daemon=True).start()

                    try:
                        import json, os
                        log_file = "parking_events.json"
                        events = []
                        if os.path.exists(log_file):
                            with open(log_file, "r") as f:
                                events = json.load(f)
                        events.append({"timestamp": exit_t, "action": "Exit",
                                       "plate": plate, "floor": floor, "slot": slot})
                        if len(events) > 1000: events = events[-1000:]
                        with open(log_file, "w") as f:
                            json.dump(events, f, indent=2)
                    except: pass

                    # 4. Callbacks on main thread
                    self.root.after(0, lambda: self._log(f"Payment successful via {method}. ID: {pay_id}", "OK"))
                    self.root.after(0, lambda: self._log(f"Receipt: {plate} | {duration_m} min | {amount} EGP{disc_text}", "INFO"))
                    self.root.after(0, self._update_stats_cache)
                    self.root.after(0, self._refresh)

                    # 5. Background tasks (PDF, WhatsApp)
                    bg_pool.submit(_process_background_tasks)

                    # 6. Close window immediately on main thread, then show rating
                    def _close_and_rate():
                        try:
                            win.grab_release()
                            win.destroy()
                        except Exception:
                            pass
                        self.root.after(200, lambda: self._show_rating_dialog(plate, amount, exit_t))

                    self.root.after(0, _close_and_rate)

                else:
                    # Payment failed — re-enable buttons so user can retry
                    err_msg = getattr(res, 'message', 'Payment failed. Try another method.')
                    self.root.after(0, lambda: messagebox.showerror("Payment Failed", err_msg))
                    self.root.after(0, _re_enable_btns)
                    self.root.after(0, lambda: pay_status.configure(text="❌ Payment failed. Please try again.", fg=C["danger"]))

            except Exception as e:
                print(f"Payment task error: {e}")
                self.root.after(0, lambda: messagebox.showerror("System Error", f"An error occurred: {e}"))
                self.root.after(0, _re_enable_btns)
                self.root.after(0, lambda: pay_status.configure(text="❌ Error. Try again.", fg=C["danger"]))

        # Keep references to buttons for re-enable
        pay_buttons = []

        def _re_enable_btns():
            for b in pay_buttons:
                try:
                    b.configure(state="normal")
                except Exception:
                    pass
            pay_status.configure(text="")

        def pay(method):
            # Show processing state & disable buttons
            pay_status.configure(text=f"⏳ Processing {method.replace('_', ' ').title()}...", fg=C["warning"])
            for b in pay_buttons:
                b.configure(state="disabled")
            threading.Thread(target=_do_pay_task, args=(method, phone_var.get()), daemon=True).start()

        for m in ["fawry", "vodafone_cash", "visa", "instapay", "smart_wallet", "cash"]:
            btn_text = {
                "fawry":        "🔵 Fawry Pay",
                "vodafone_cash": "🔴 Vodafone Cash",
                "visa":         "💳 Visa / Mastercard",
                "instapay":     "🟣 InstaPay",
                "smart_wallet": "📱 Smart Wallet",
                "cash":         "💵 Cash Payment"
            }.get(m, m)
            b = self._btn(win, btn_text, lambda meth=m: pay(meth),
                          C["info"] if m != "cash" else C["success"], "#fff")
            b.pack(fill="x", padx=40, pady=4)
            pay_buttons.append(b)

        # Cancel button
        self._btn(win, "❌ Cancel / Keep In Garage", on_close, C["bg3"], C["danger"]).pack(fill="x", padx=40, pady=(8, 12))


    def get_live_fee(self, plate):
        """Calculate current fee for a car still inside."""
        sess = self.db.get_open_session(plate)
        if not sess: return 0.0, 0
        entry_t = sess["entry_time"]
        exit_t  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        is_vip  = bool(sess["is_vip"])
        
        # Calculate current occupancy
        total    = NUM_FLOORS * NUM_SLOTS
        occupied = sum(1 for f in self.building.values() for s in f.values() if s["status"] == "OCCUPIED")
        occ_pct = (occupied / total) * 100 if total > 0 else 0
        
        res = self.pricing_engine.calculate_dynamic_fee(
            entry_t, exit_t, plate, is_vip, self.db, occupancy_pct=occ_pct
        )
        return res["final_fee"], res["duration_m"]

    # ══════════════════════════════════════════════════════════════════════════
    #   PUBLIC ACTIONS  (called by tab modules)
    # ══════════════════════════════════════════════════════════════════════════

    def do_enter(self, plate=None, manual=True):
        """إدخال سيارة — لو plate=None يأخذ من plate_var أو يختار عشوائي."""
        import json
        import os
        log_file = "parking_events.json"

        if not plate:
            plate = getattr(self, "plate_var", tk.StringVar()).get().strip().upper()
        if hasattr(self, "plate_var"):
            self.plate_var.set("")
            
        if not plate:
            self._log("No plate entered. Showing registration QR.", "INFO")
            if getattr(self, "qr_manager", None) and self.qr_manager.enabled:
                self.root.after(300, lambda: self.qr_manager.show_qr_popup(
                    self.root, "", 0, 0, 0, "", is_new=True
                ))
            else:
                self.root.after(0, lambda: messagebox.showinfo("Info", "No plate entered. Please scan a QR code if available."))
            return

        # 🛡️ VALIDATION: Reject noise/garbage
        plate = plate.strip().upper()
        if len(plate) < 2:
            self._log(f"LPR Noise Filtered: '{plate}' is too short", "INFO")
            return

        # 🔒 QR / Booking Gate Check with registered loyalty customer bypass
        if self.require_qr and plate not in VIP_PLATES:
            is_registered_customer = False
            customer_row = self.db.get_customer(plate)
            if customer_row:
                cust_dict = dict(customer_row)
                if cust_dict.get("is_vip") == 1 or (cust_dict.get("name") and cust_dict.get("name") != "New Customer"):
                    is_registered_customer = True

            if not is_registered_customer and not self.db.has_confirmed_booking(plate):
                msg = (
                    f"Entry DENIED for {plate}!\n\n"
                    "This facility requires a confirmed booking or QR ticket.\n"
                    "Please scan your QR ticket or make a reservation first."
                )
                self._log(f"🔒 GATE DENIED: {plate} — no confirmed booking", "ERR")
                self.voice.speak(f"Entry denied for plate {plate}")
                self.root.after(0, lambda: messagebox.showwarning("🔒 Entry Denied", msg))
                return

        # Check if already parked (Database check is safer)
        if self.db.get_open_session(plate):
            self._log(f"Plate {plate} is already inside.", "INFO")
            self.root.after(0, lambda: messagebox.showwarning("⚠️ Already Inside", f"Vehicle {plate} is already inside the parking lot!"))
            return

        # NEW CUSTOMER CHECK & AUTO-REGISTRATION
        customer = self.db.get_customer(plate)
        if not customer:
            self._log(f"📝 Auto-registering new customer: {plate}", "INFO")
            self.db.register_customer(plate, "New Customer", "")
            customer = self.db.get_customer(plate)

        # REGISTERED CUSTOMER ENTRY
        ok, floor, slot, msg = building_enter(
            self.building, plate, getattr(self, "elevator_floor", 1))
        tag = "VIP" if (ok and plate in VIP_PLATES) else ("OK" if ok else "ERR")
        self._log(msg, tag)

        if ok:
            vtype = "car"  # Default vehicle type since we removed the popup
            is_vip = 1 if plate in VIP_PLATES else 0
            session_id = self.db.log_entry(plate, floor, slot, is_vip=is_vip, vtype=vtype)
            
            # --- JSON LOGGING ---
            event = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": "Entry",
                "plate": plate,
                "floor": floor,
                "slot": slot,
                "manual": manual
            }
            try:
                events = []
                if os.path.exists(log_file):
                    with open(log_file, "r") as f:
                        events = json.load(f)
                events.append(event)
                if len(events) > 1000: events = events[-1000:]
                with open(log_file, "w") as f:
                    json.dump(events, f, indent=2)
            except: pass

            self.db.increment_heatmap(floor, slot)
            self.usage_count[floor][slot] += 1
            self.total_entries += 1
            self.elevator_floor = floor
            if hasattr(self, "elev_var"): self.elev_var.set(floor)
            if hasattr(self, "elevator_lbl"): self.elevator_lbl.configure(text=f"Floor {floor}")
            self._check_alerts()
            
            # Update cache
            self.building[floor][slot]["vehicle_type"] = vtype
            
            # Prepare customer data for notifications
            customer_dict = dict(customer) if customer else {}
            
            # 📱 QR / Location Popup (Always show for guidance)
            is_new = (not customer or customer_dict.get("name") == "New Customer" or not customer_dict.get("phone"))
            
            if getattr(self, "qr_manager", None) and self.qr_manager.enabled:
                entry_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                # If new, QR manager handles registration; if registered, it shows welcome/location
                self.root.after(300, lambda: self.qr_manager.show_qr_popup(
                    self.root, plate, session_id, floor, slot, entry_t, is_new=is_new
                ))
            
            # WhatsApp Notification (via bg_pool with retry)
            if hasattr(self, "whatsapp") and self.whatsapp.enabled:
                phone = customer_dict.get("phone")
                if phone:
                    entry_t_str = datetime.now().strftime("%I:%M %p")
                    wa_msg = (
                        f"Welcome to Smart Parking! 🅿️\n\n"
                        f"🚗 Plate: {plate}\n"
                        f"📍 Spot: S{slot} (Floor {floor})\n"
                        f"⏰ Entry: {entry_t_str}\n\n"
                        f"Enjoy your stay!"
                    )
                    self.send_whatsapp_logged(wa_msg, phone)
            
            # 🔊 Smart Voice Welcome
            if plate in VIP_PLATES:
                self.voice.welcome_vip(plate, floor, slot)
            else:
                self.voice.welcome_car(plate, floor, slot, vtype)
            self._log(f"💡 AI Suggestion: Floor {floor} Slot {slot} is best for your {vtype}!", "INFO")
            
            # 🚪 Hardware Gate Trigger (via bg_pool to prevent UI freeze)
            def _trigger_gates():
                try:
                    self.serial_listener.send_command("GATE_ENTRY_OPEN")
                    self.mqtt_listener.send_command("smart_parking/gates", "ENTRY_OPEN")
                except: pass
            bg_pool.submit(_trigger_gates)
            
            # Real-time broadcast via socket client (re-broadcast by server)
            if hasattr(self, 'socket_client'):
                bg_pool.submit(self.socket_client.broadcast_occupancy, {"event": "entry", "plate": plate, "floor": floor, "slot": slot})
                # Also trigger gate via socket so socket_client handler opens servo
                try:
                    self.socket_client.sio.emit('gate_trigger', {"gate": "entry", "action": "open"})
                except Exception as _ge:
                    print(f"[GateTrigger] socket emit error: {_ge}")
            
        self.root.after(0, self._refresh)

    def do_exit(self, plate=None, skip_ui=False):
        """إخراج سيارة + billing."""
        import json
        import os
        log_file = "parking_events.json"
        if not plate:
            plate = getattr(self, "plate_var", tk.StringVar()).get().strip().upper() or None
        if hasattr(self, "plate_var"):
            self.plate_var.set("")

        # --- FUZZY MATCHING (FIXED) ---
        # If the plate doesn't have a direct session, look for the most similar one inside
        if plate and not self.db.get_open_session(plate):
            import difflib
            all_open = [s["plate"] for s in self.db.get_all_open_sessions()]
            matches = difflib.get_close_matches(plate, all_open, n=1, cutoff=0.7)
            if matches:
                old_p = plate
                plate = matches[0]
                self._log(f"Fuzzy Match: '{old_p}' corrected to '{plate}'", "INFO")

        # DO NOT free the slot yet! Wait until payment is completed successfully.
        from core import find_plate
        ok = False
        msg = ""
        floor, slot = None, None
        
        if plate:
            floor, slot = find_plate(self.building, plate)
            if floor:
                ok = True
                msg = f"Found {plate} at Floor {floor} Slot {slot} for Exit flow."
            else:
                # --- FAIL-SAFE: Sync with DB open session if not found in building memory ---
                open_sess = self.db.get_open_session(plate)
                if open_sess:
                    floor = open_sess["floor"]
                    slot  = open_sess["slot"]
                    ok = True
                    msg = f"Failsafe: Found {plate} in DB at Floor {floor} Slot {slot} for Exit flow."
                else:
                    msg = f"Plate {plate} not found in building or DB."
        else:
            # Random exit
            from core import occupied_slots
            import random
            occ = occupied_slots(self.building)
            if occ:
                floor, slot = random.choice(occ)
                plate = self.building[floor][slot]["plate"]
                ok = True
                msg = f"Selected random car {plate} at Floor {floor} Slot {slot} for Exit flow."
            else:
                msg = "No cars to exit — building is empty"

        self._log(msg, "OK" if ok else "ERR")
        if ok:
            # building_exit يرجع الـ plate الفعلي من الـ slot لو plate كان None
            # نجيبه مباشرة من الـ session في DB عبر get_open_session أو من الـ msg
            exited_plate = plate
            if not exited_plate:
                # Search for any open session for this slot in DB
                open_sess = self.db.get_open_session_by_slot(floor, slot)
                if open_sess:
                    exited_plate = open_sess["plate"]
            
            if exited_plate:
                self._process_exit_billing(exited_plate, skip_ui=skip_ui)
            
            if skip_ui:
                self.total_exits += 1
                self._update_db_size()
                
                # 🚪 Hardware Gate Trigger (Exit) - Backgrounded
                def _trigger_exit_gates():
                    try:
                        self.serial_listener.send_command("GATE_EXIT_OPEN")
                        self.mqtt_listener.send_command("smart_parking/gates", "EXIT_OPEN")
                    except: pass
                threading.Thread(target=_trigger_exit_gates, daemon=True).start()
                # Also trigger gate via socket so socket_client handler opens servo
                if hasattr(self, 'socket_client'):
                    try:
                        self.socket_client.sio.emit('gate_trigger', {"gate": "exit", "action": "open"})
                    except Exception as _ge:
                        print(f"[GateTrigger] socket emit error: {_ge}")

                # --- JSON LOGGING ---
                event = {
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "action": "Exit",
                    "plate": exited_plate,
                    "floor": floor,
                    "slot": slot
                }
                try:
                    events = []
                    if os.path.exists(log_file):
                        with open(log_file, "r") as f:
                            events = json.load(f)
                    events.append(event)
                    if len(events) > 1000: events = events[-1000:]
                    with open(log_file, "w") as f:
                        json.dump(events, f, indent=2)
                except: pass
                self._refresh()

    def do_reserve(self, floor, slot):
        """Toggle reservation لـ slot معين."""
        if self.building[floor][slot]["status"] == "OCCUPIED":
            self._log(f"F{floor}S{slot} is occupied — cannot reserve", "ERR")
            return
        self.building[floor][slot]["reserved"] = \
            not self.building[floor][slot]["reserved"]
        state = "ON" if self.building[floor][slot]["reserved"] else "OFF"
        self._log(f"Reservation F{floor} S{slot}: {state}", "INFO")
        self._refresh()

    def do_reset(self):
        """Reset المبنى — DB records تفضل."""
        self._stop_scenario()
        self.building = create_building()
        self._log("Building reset — all slots cleared (DB records kept)", "INFO")
        self._refresh()

    def _rebuild_building_state(self):
        """Called when location is switched to adapt floors/slots"""
        from core import create_building
        self.building = create_building()
        self.usage_count = self.db.get_heatmap()
        # For a full GUI refresh, ideally we recreate parking_tab UI
        # We will do a basic refresh here.
        self._refresh()

    def update_elevator(self, floor):
        """تحديث موقع المصعد من الـ parking tab."""
        self.elevator_floor = floor
        if hasattr(self, "elevator_lbl"):
            self.elevator_lbl.configure(text=f"Floor {floor}")

    def clear_log(self):
        """مسح الـ activity log."""
        if hasattr(self, "log_text"):
            self.log_text.configure(state="normal")
            self.log_text.delete("1.0", "end")
            self.log_text.configure(state="disabled")

    def run_scenario(self, name):
        """تشغيل أحد الـ 4 سيناريوهات: empty / full / vip / random."""
        self._stop_scenario()
        self.building = create_building()
        self._log(f"Scenario: {name.upper()}", "INFO")

        # ── empty ─────────────────────────────────────────────────────────────
        if name == "empty":
            self._refresh()
            self._log("All slots free", "OK")
            return

        # ── full ──────────────────────────────────────────────────────────────
        if name == "full":
            plates = SAMPLE_PLATES[:NUM_FLOORS * NUM_SLOTS]
            def _full_step(i=0):
                if i >= len(plates):
                    self._log("BUILDING FULL", "ERR")
                    return
                ok, fl, sl, msg = building_enter(self.building, plates[i], 1)
                self._log(msg, "OK" if ok else "ERR")
                if ok:
                    self.db.log_entry(plates[i], fl, sl)
                    self.db.increment_heatmap(fl, sl)
                    self.usage_count[fl][sl] += 1
                    self.total_entries += 1
                self._refresh()
                self.scenario_job = self.root.after(600, lambda: _full_step(i + 1))
            _full_step()
            return

        # ── vip ───────────────────────────────────────────────────────────────
        if name == "vip":
            self.building[1][6]["reserved"] = True
            steps = [
                ("enter", "MNO-222"), ("enter", "ABC-123"), ("enter", "VIP-001"),
                ("enter", "KKK-987"), ("enter", "LLL-654"), ("exit",  "ABC-123"),
                ("enter", "PPP-111"), ("enter", "VIP-002"),
            ]
            def _vip_step(i=0):
                if i >= len(steps):
                    return
                action, plate = steps[i]
                if action == "enter":
                    ok, fl, sl, msg = building_enter(
                        self.building, plate, self.elevator_floor)
                    self._log(msg, "VIP" if plate in VIP_PLATES else "OK")
                    if ok:
                        self.db.log_entry(plate, fl, sl)
                        self.db.increment_heatmap(fl, sl)
                        self.usage_count[fl][sl] += 1
                        self.total_entries += 1
                        self._check_alerts()
                else:
                    ok, fl, sl, msg = building_exit(self.building, plate)
                    self._log(msg, "OK" if ok else "ERR")
                    if ok:
                        self._process_exit_billing(plate)
                        self.total_exits += 1
                self._refresh()
                self.scenario_job = self.root.after(900, lambda: _vip_step(i + 1))
            _vip_step()
            return

        # ── random ────────────────────────────────────────────────────────────
        if name == "random":
            available = SAMPLE_PLATES.copy()
            used = []
            def _rand_step(i=0):
                nonlocal available, used
                if i >= 24:
                    self._log("Random scenario complete", "INFO")
                    return
                occ = sum(1 for f in self.building.values()
                          for s in f.values() if s["status"] == "OCCUPIED")
                action = random.choice(["enter", "enter", "exit"])
                if action == "enter" and occ < NUM_FLOORS * NUM_SLOTS and available:
                    plate = random.choice(available)
                    available.remove(plate)
                    used.append(plate)
                    ok, fl, sl, msg = building_enter(
                        self.building, plate, random.randint(1, NUM_FLOORS))
                    self._log(msg,
                              "VIP" if plate in VIP_PLATES
                              else ("OK" if ok else "ERR"))
                    if ok:
                        self.db.log_entry(plate, fl, sl)
                        self.db.increment_heatmap(fl, sl)
                        self.usage_count[fl][sl] += 1
                        self.total_entries += 1
                        self._check_alerts()
                elif used:
                    plate = random.choice(used)
                    used.remove(plate)
                    available.append(plate)
                    ok, fl, sl, msg = building_exit(self.building, plate)
                    self._log(msg, "OK" if ok else "ERR")
                    if ok:
                        self._process_exit_billing(plate)
                        self.total_exits += 1
                self._refresh()
                self.scenario_job = self.root.after(500, lambda: _rand_step(i + 1))
            _rand_step()

    # ══════════════════════════════════════════════════════════════════════════
    #   ALERTS
    # ══════════════════════════════════════════════════════════════════════════

    def _check_alerts(self):
        total = NUM_FLOORS * NUM_SLOTS
        occ   = sum(1 for f in self.building.values()
                    for s in f.values() if s["status"] == "OCCUPIED")
        pct   = occ / total * 100

        if pct >= 100:
            # 🔊 Announce lot full (via bg_pool to avoid blocking)
            bg_pool.submit(self.voice.announce_full)

        if pct >= 80:
            msg = f"HIGH OCCUPANCY {int(pct)}% — AI Alert"
            self._log(msg, "ERR")
            self.alerts.append(msg)
            self.db.log_alert(msg, "HIGH_OCC")
            self._push_alert(msg)
            # Send notifications in background — never block the UI
            bg_pool.submit(self.telegram.send, msg)
            self.send_whatsapp_logged(msg)

        for fl in self.building.values():
            for sl in fl.values():
                if sl["plate"] in VIP_PLATES:
                    msg2 = f"VIP vehicle {sl['plate']} detected"
                    if msg2 not in self.alerts:
                        self._log(msg2, "VIP")
                        self.alerts.append(msg2)
                        self.db.log_alert(msg2, "VIP")
                        self._push_alert(msg2)
                        bg_pool.submit(self.telegram.send, msg2)
                        self.send_whatsapp_logged(msg2)

    def _push_alert(self, msg):
        if hasattr(self, "alerts_text"):
            at = self.alerts_text
            at.configure(state="normal")
            at.insert("1.0",
                      f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
            at.configure(state="disabled")

    # ══════════════════════════════════════════════════════════════════════════
    #   WEB DASHBOARD STATE
    # ══════════════════════════════════════════════════════════════════════════

    def _get_web_state(self):
        total    = NUM_FLOORS * NUM_SLOTS
        occupied = sum(1 for f in self.building.values()
                       for s in f.values() if s["status"] == "OCCUPIED")
        free = total - occupied
        pct  = int(occupied / total * 100)

        floors_data = {
            fl: {
                sl: {
                    "status":   self.building[fl][sl]["status"],
                    "plate":    self.building[fl][sl]["plate"],
                    "reserved": self.building[fl][sl]["reserved"],
                }
                for sl in range(1, NUM_SLOTS + 1)
            }
            for fl in range(1, NUM_FLOORS + 1)
        }

        predictions = self.predictor.predict_next_hours(6)
        alerts_raw  = self.db.get_alerts(5)
        tier_info   = self.pricing_engine.get_current_tier(pct)

        return {
            "free":               free,
            "occupied":           occupied,
            "pct":                pct,
            "entries":            self.total_entries,
            "revenue":            self.db.get_total_revenue(),
            "floors":             floors_data,
            "predictions":        predictions,
            "alerts":             [(r["message"], r["alert_time"]) for r in alerts_raw],
            # pricing info for web dashboard
            "pricing_tier":       tier_info["label"],
            "pricing_multiplier": tier_info["multiplier"],
            "current_rate":       round(
                self.pricing_engine.BASE_FEE * tier_info["multiplier"], 2),
        }

    # ══════════════════════════════════════════════════════════════════════════
    #   REFRESH UI
    # ══════════════════════════════════════════════════════════════════════════

    def _refresh(self):
        # Always sync with DB truth before redrawing
        self.sync_building_from_db()
        
        total    = NUM_FLOORS * NUM_SLOTS
        occupied = sum(1 for f in self.building.values()
                       for s in f.values() if s["status"] == "OCCUPIED")
        reserved = sum(1 for f in self.building.values()
                       for s in f.values()
                       if s["reserved"] and s["status"] == "FREE")
        free = total - occupied
        pct  = int(occupied / total * 100)

        # stats vars
        self.svars["free"].set(str(free))
        self.svars["occ"].set(str(occupied))
        self.svars["res"].set(str(reserved))
        self.svars["pct"].set(f"{pct}%")
        self.svars["entries"].set(str(self.total_entries))
        self.svars["revenue"].set(f"{self._cached_revenue:.0f} | ⭐{self._cached_rating}")

        # progress bar
        self.bar_lbl.configure(text=f"{occupied} / {total}")
        self.bar_fill.place(relwidth=pct / 100)
        self.bar_fill.configure(
            bg=C["danger"]  if pct >= 100 else
               C["warning"] if pct >= 67  else C["success"])

        # status label
        self.status_lbl.configure(
            text="FULL" if pct >= 100 else "BUSY" if pct >= 67 else "OPEN",
            fg=C["danger"]  if pct >= 100 else
               C["warning"] if pct >= 67  else C["success"])

        # slot widgets (set by parking_tab at build time)
        if hasattr(self, "floor_frames") and hasattr(self, "slot_widgets"):
            for floor in range(1, NUM_FLOORS + 1):
                floor_occ  = sum(1 for s in self.building[floor].values()
                                 if s["status"] == "OCCUPIED")
                floor_free = NUM_SLOTS - floor_occ
                lbl_key = f"lbl_{floor}"
                if lbl_key in self.floor_frames:
                    self.floor_frames[lbl_key].configure(
                        text=f"{floor_free} free  {floor_occ} occupied")
                for slot in range(1, NUM_SLOTS + 1):
                    info = self.building[floor][slot]
                    w    = self.slot_widgets[floor][slot]
                    fr   = w["frame"]
                    if info["reserved"] and info["status"] == "FREE":
                        bg, bd        = C["res_bg"], C["res_bd"]
                        ic_txt, ic_fg = "R", C["res_fg"]
                        pl_txt        = "Reserved"
                    elif info["status"] == "OCCUPIED":
                        is_vip = info["plate"] in VIP_PLATES
                        bg, bd  = (C["vip_bg"], C["vip_bd"]) if is_vip \
                                  else (C["occ_bg"], C["occ_bd"])
                        ic_fg   = C["vip_fg"] if is_vip else C["occ_fg"]
                        ic_txt  = info["plate"]
                        pl_txt  = "" # We'll put the plate in ic_txt
                    else:
                        bg, bd        = C["free_bg"], C["free_bd"]
                        ic_txt, ic_fg = "P", C["free_fg"]
                        pl_txt        = ""
                    fr.configure(bg=bg, highlightbackground=bd)
                    for key in ("num", "icon", "plate"):
                        w[key].configure(bg=bg, fg=ic_fg)
                    
                    # PLATE TEXT DISPLAY: Use the center label for the plate if occupied
                    if info["status"] == "OCCUPIED":
                        # Multi-line or smaller font for long plates
                        fsize = 9 if len(ic_txt) > 8 else 11
                        w["icon"].configure(text=ic_txt, font=(C["mono"], fsize, "bold"))
                        w["plate"].configure(text="EGYPT", font=(C["mono"], 7))
                    else:
                        w["icon"].configure(text=ic_txt, font=(C["mono"], 18, "bold"))
                        w["plate"].configure(text=pl_txt, font=(C["mono"], 7))

        # active-tab live redraws
        if   self.current_tab == "heatmap"   and self._heatmap_draw_fn:
            self._heatmap_draw_fn()
        elif self.current_tab == "dashboard" and self._dashboard_draw_fn:
            self._dashboard_draw_fn()

    # ══════════════════════════════════════════════════════════════════════════
    #   HELPERS
    # ══════════════════════════════════════════════════════════════════════════

    def update_lpr_activity(self, msg="Frame Received"):
        """Update the LPR status indicator and blink the LED."""
        t = datetime.now().strftime("%H:%M:%S")
        self.lpr_server_lbl.configure(text=f"LPR: {msg} ({t})", fg=C["success"])
        self.lpr_led.itemconfig(self.lpr_led_circle, fill=C["info"])
        # Return to normal color after 500ms
        self.root.after(500, lambda: self.lpr_led.itemconfig(self.lpr_led_circle, fill=C["success"]))
        self.root.after(3000, lambda: self.lpr_server_lbl.configure(fg=C["text2"]))

    def _log(self, msg, kind="INFO"):
        if not hasattr(self, "log_text"):
            return
        t = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{t}  ", "TIME")
        self.log_text.insert("end", f"[{kind}]  ", kind)
        self.log_text.insert("end", f"{msg}\n")
        self.log_text.see("end")

    def send_whatsapp_logged(self, message, phone=None, pdf_path=None):
        if not hasattr(self, "whatsapp") or not self.whatsapp.enabled:
            return
        
        target_phone = phone or self.whatsapp.to_num
        if not target_phone:
            return

        def _task():
            ok = self.whatsapp.send(message, to=target_phone, pdf_path=pdf_path)
            status = "Success" if ok else "Failed"
            self.db.log_whatsapp(target_phone, message, pdf_path, status)
            if ok:
                self._log(f"WhatsApp sent to {target_phone}", "OK")
            else:
                self._log(f"WhatsApp failed to {target_phone}", "ERR")
            
            if hasattr(self, "_whatsapp_refresh_fn"):
                self.root.after(0, self._whatsapp_refresh_fn)
                
        from core import bg_pool
        bg_pool.submit(_task)

    def _update_stats_cache(self):
        """Update revenue and rating in the background to avoid UI hangs."""
        def _task():
            rev = self.db.get_total_revenue()
            rat = self.db.get_avg_rating()
            self.root.after(0, self._finalize_stats_update, rev, rat)
            
        threading.Thread(target=_task, daemon=True).start()
        
    def _finalize_stats_update(self, revenue, rating):
        self._cached_revenue = revenue
        self._cached_rating = rating
        self._refresh()

    def sync_building_from_db(self):
        """Sync the in-memory building state with the truth in the database."""
        # 1. Reset building to free/reserved state first
        # We preserve 'reserved' status because it comes from the 'bookings' table
        # but we clear 'OCCUPIED' to rebuild from active sessions.
        for f in self.building:
            for s in self.building[f]:
                self.building[f][s]["status"] = "FREE"
                self.building[f][s]["plate"] = None
        
        # 2. Load active sessions
        sessions = self.db.get_all_open_sessions()
        for sess in sessions:
            f, s, p = sess["floor"], sess["slot"], sess["plate"]
            if f in self.building and s in self.building[f]:
                self.building[f][s].update({
                    "status": "OCCUPIED",
                    "plate": p,
                    "vehicle_type": sess.get("vehicle_type", "car")
                })
        
        # 3. Load confirmed bookings for today/now to show as RESERVED
        # (This is handled by building_state logic usually, but here we keep it simple)
        building_state = self.db.get_building_state()
        for f in building_state:
            for s in building_state[f]:
                if building_state[f][s]["status"] == "RESERVED":
                    if self.building[f][s]["status"] == "FREE":
                        self.building[f][s]["status"] = "RESERVED"
                        self.building[f][s]["reserved"] = True

    def _auto_refresh_loop(self):
        """Periodic background refresh every 3 seconds."""
        self._refresh()
        self.root.after(3000, self._auto_refresh_loop)

    def _stop_scenario(self):
        if self.scenario_job:
            self.root.after_cancel(self.scenario_job)
            self.scenario_job = None

    def _update_db_size(self):
        if os.path.exists(DB_PATH) and hasattr(self, "db_lbl"):
            self.db_lbl.configure(
                text=f"DB: {DB_PATH}  ({os.path.getsize(DB_PATH):,} bytes)")

    def _btn(self, parent, text, cmd, bg=None, fg=None, **kw):
        """Helper — styled button بنفس الـ dark theme."""
        return tk.Button(
            parent, text=text, command=cmd,
            font=(C["sans"], 9, "bold"),
            bg=bg or C["bg3"], fg=fg or C["text"],
            activebackground=C["bg3"], activeforeground=fg or C["text"],
            relief="flat", cursor="hand2", pady=5, **kw
        )

    # ══════════════════════════════════════════════════════════════════════════════
    #   BATCH EXIT
    # ══════════════════════════════════════════════════════════════════════════════

    def check_registration_finished(self, plate: str) -> bool:
        """
        Check if a customer has completed their registration (i.e. has a real name).
        Used by QRManager auto-close logic.
        """
        customer = self.db.get_customer(plate.upper())
        if not customer:
            return False
        c_dict = dict(customer)
        # If the name is no longer 'New Customer' and phone is set, registration is done
        return c_dict.get("name") != "New Customer" and bool(c_dict.get("phone"))

    def do_batch_exit(self, plates: list) -> list:
        """
        Exit multiple cars at once — used by Billing tab Batch Checkout.

        Parameters:
            plates : list of plate strings

        Returns:
            list of result dicts:
            [{"plate": str, "ok": bool, "fee": float, "duration_m": int,
              "tier": str, "msg": str}, ...]
        """
        results = []
        for plate in plates:
            plate = plate.strip().upper()
            if not plate:
                continue

            ok, floor, slot, msg = building_exit(self.building, plate)
            if ok:
                self._process_exit_billing(plate, skip_ui=True)
                self.total_exits += 1

                last = self.db.get_last_completed_session(plate)
                fee  = float(last["fee"]) if last and last["fee"] else 0.0
                # get tier from last pricing_log row
                tier = _get_last_pricing_tier(self.db, plate)
                results.append({
                    "plate":      plate,
                    "ok":         True,
                    "fee":        fee,
                    "duration_m": 0,
                    "tier":       tier,
                    "msg":        msg,
                })
                self._log(f"Batch exit: {plate} | {fee:.2f} EGP", "OK")
            else:
                results.append({
                    "plate": plate, "ok": False,
                    "fee": 0.0, "duration_m": 0, "tier": "-", "msg": msg,
                })
                self._log(f"Batch exit failed: {plate} — {msg}", "ERR")

        self._refresh()
        return results


# ══════════════════════════════════════════════════════════════════════════════
#   MODULE HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _get_last_pricing_tier(db, plate: str) -> str:
    """Return the tier label from the most recent pricing_log entry for a plate."""
    try:
        with db._lock:
            cur = db.conn.cursor()
            cur.execute(
                "SELECT tier FROM pricing_log WHERE plate=? ORDER BY id DESC LIMIT 1",
                (plate,),
            )
            row = cur.fetchone()
            return row["tier"] if row else "normal"
    except Exception:
        return "normal"
