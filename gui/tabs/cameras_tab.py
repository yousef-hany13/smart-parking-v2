
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
from PIL import Image, ImageTk
import threading
import time
import os

# ══════════════════════════════════════════════════════════════════════════════
#   ENTRY SMART FLOW POPUP
#   يظهر عند كشف لوحة على كاميرا الدخول
#   - لو عميل جديد: QR تسجيل + form
#   - لو عميل موجود: QR للمكان مباشرة
# ══════════════════════════════════════════════════════════════════════════════

_active_entry_popup = None   # منع أكتر من popup في نفس الوقت

def _show_entry_flow_popup(app, plate: str):
    """
    Main smart entry flow popup:
      - New customer  → show registration QR + data form
      - Known customer → proceed with entry and show location QR
    Called from the camera update loop when a plate is detected.
    """
    global _active_entry_popup

    # Avoid duplicate popups for the same plate
    if _active_entry_popup and _active_entry_popup.get("plate") == plate:
        return
    if _active_entry_popup and _active_entry_popup.get("win") and \
            _active_entry_popup["win"].winfo_exists():
        return

    from config import C, VIP_PLATES
    bg    = C.get("bg", "#111827")
    bg2   = C.get("bg2", "#1f2937")
    bg3   = C.get("bg3", "#374151")
    text_ = C.get("text", "#f9fafb")
    success = C.get("success", "#10b981")
    danger  = C.get("danger", "#ef4444")
    info    = C.get("info",    "#3b82f6")
    warning = C.get("warning", "#f59e0b")
    mono    = C.get("mono",    "Courier New")
    sans    = C.get("sans",    "Segoe UI")

    # ── Check if customer exists ───────────────────────────────────────────────
    customer_row = app.db.get_customer(plate)
    is_registered = False
    if customer_row:
        c = dict(customer_row)
        is_registered = (
            c.get("name") and c.get("name") != "New Customer"
            and bool(c.get("phone"))
        )

    # ── Check if already inside ────────────────────────────────────────────────
    if app.db.get_open_session(plate):
        app._log(f"[Camera] Plate {plate} already inside — skipping popup.", "INFO")
        return

    # ══════════════════════════════════════════════════════════════════════════
    #   REGISTERED CUSTOMER → proceed to parking + show location QR
    # ══════════════════════════════════════════════════════════════════════════
    if is_registered:
        app._log(f"[Camera] ✅ Known customer {plate} — processing entry.", "OK")
        # Trigger the standard entry flow (assigns floor/slot, logs to DB, etc.)
        app.root.after(0, lambda: app.do_enter(plate, manual=False))
        # The QR location popup is already shown inside do_enter via qr_manager.show_qr_popup
        return

    # ══════════════════════════════════════════════════════════════════════════
    #   NEW / INCOMPLETE CUSTOMER → show registration popup
    # ══════════════════════════════════════════════════════════════════════════
    app._log(f"[Camera] 🆕 New customer detected: {plate} — showing registration popup.", "INFO")

    # Auto-register with placeholder data so DB has the plate
    if not customer_row:
        app.db.register_customer(plate, "New Customer", "")

    win = tk.Toplevel(app.root)
    win.title(f"🆕 تسجيل عميل جديد — {plate}")
    win.configure(bg=bg)
    win.resizable(False, False)
    win.attributes("-topmost", True)

    # Center — compact size
    win.update_idletasks()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    win.geometry(f"560x420+{(sw-560)//2}+{(sh-420)//2}")

    _active_entry_popup = {"plate": plate, "win": win}

    def on_close():
        global _active_entry_popup
        _active_entry_popup = None
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", on_close)

    # ── Header ────────────────────────────────────────────────────────────────
    hdr = tk.Frame(win, bg=warning, pady=8)
    hdr.pack(fill="x")
    tk.Label(hdr, text="🅿  SMART PARKING — تسجيل عميل جديد",
             font=(mono, 11, "bold"), bg=warning, fg=bg).pack()

    # ── Plate badge ──────────────────────────────────────────────────────────
    badge_f = tk.Frame(win, bg=bg2, pady=6)
    badge_f.pack(fill="x", padx=16, pady=(10, 0))
    tk.Label(badge_f, text="اللوحة المكتشفة: ", font=(mono, 8),
             bg=bg2, fg=C.get("text3", "#64748b")).pack(side="left")
    tk.Label(badge_f, text=plate, font=(mono, 16, "bold"),
             bg=bg2, fg=warning).pack(side="left")

    status_lbl = tk.Label(win, text="⏳ في انتظار بيانات التسجيل...",
                          font=(sans, 8), bg=bg, fg=warning)
    status_lbl.pack(pady=(6, 0))

    # ── Body: QR (left) + Form (right) ────────────────────────────────────────
    body = tk.Frame(win, bg=bg)
    body.pack(fill="both", expand=True, padx=16, pady=8)

    # LEFT — QR code (small)
    qr_col = tk.Frame(body, bg=bg2, padx=10, pady=10)
    qr_col.pack(side="left", fill="y", padx=(0, 12))

    tk.Label(qr_col, text="📲 امسح QR:",
             font=(sans, 8, "bold"), bg=bg2, fg=info).pack()

    qr_img_lbl = tk.Label(qr_col, bg=bg2)
    qr_img_lbl.pack(pady=4)

    import socket as _socket, urllib.parse
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
        if ip.startswith("127."):
            raise Exception("loopback")
    except:
        ip = "172.20.10.5"

    from config import WEB_PORT
    reg_url = f"http://{ip}:{WEB_PORT}/register?plate={urllib.parse.quote(plate)}"

    try:
        import qrcode
        _qr = qrcode.QRCode(version=1,
                             error_correction=qrcode.constants.ERROR_CORRECT_L,
                             box_size=4, border=2)
        _qr.add_data(reg_url)
        _qr.make(fit=True)
        qr_pil = _qr.make_image(fill_color="black", back_color="white")
        qr_pil = qr_pil.resize((120, 120), Image.LANCZOS)
        qr_tk  = ImageTk.PhotoImage(qr_pil)
        qr_img_lbl.config(image=qr_tk)
        qr_img_lbl.image = qr_tk
    except Exception:
        tk.Label(qr_col, text="[pip install\nqrcode[pil]]",
                 font=(mono, 7), bg=bg2, fg=danger).pack()

    tk.Label(qr_col, text=ip, font=(mono, 6),
             bg=bg2, fg=C.get("text3", "#64748b"), wraplength=130).pack()

    # RIGHT — Manual form
    form_col = tk.Frame(body, bg=bg)
    form_col.pack(side="left", fill="both", expand=True)

    tk.Label(form_col, text="أو أدخل البيانات يدوياً:",
             font=(sans, 9, "bold"), bg=bg, fg=text_).pack(anchor="w", pady=(0, 6))

    form_f = tk.Frame(form_col, bg=bg2, padx=14, pady=10)
    form_f.pack(fill="x")

    def _lbl(parent, text):
        return tk.Label(parent, text=text, font=(mono, 8), bg=bg2,
                        fg=C.get("text3", "#94a3b8"), anchor="w")

    def _ent(parent, var):
        return tk.Entry(parent, textvariable=var, font=(sans, 10),
                        bg=bg3, fg=text_, insertbackground="white",
                        relief="flat", bd=0)

    name_var  = tk.StringVar()
    phone_var = tk.StringVar()
    email_var = tk.StringVar()

    _lbl(form_f, "الاسم:").pack(fill="x")
    name_entry = _ent(form_f, name_var)
    name_entry.pack(fill="x", pady=(2, 6), ipady=4)

    _lbl(form_f, "رقم الهاتف:").pack(fill="x")
    phone_entry = _ent(form_f, phone_var)
    phone_entry.pack(fill="x", pady=(2, 8), ipady=5)

    _lbl(form_f, "البريد (اختياري):").pack(fill="x")
    email_entry = _ent(form_f, email_var)
    email_entry.pack(fill="x", pady=(2, 4), ipady=4)

    name_entry.focus()

    # ── Buttons (under form column) ───────────────────────────────────────────
    btn_f = tk.Frame(form_col, bg=bg)
    btn_f.pack(fill="x", pady=(8, 0))

    def _save_and_enter():
        name  = name_var.get().strip()
        phone = phone_var.get().strip()
        email = email_var.get().strip()

        if not name or not phone:
            messagebox.showwarning("بيانات ناقصة",
                                   "الاسم ورقم الهاتف مطلوبان.",
                                   parent=win)
            return

        try:
            # Update customer record
            app.db.update_customer(plate, name=name, phone=phone, email=email)
            status_lbl.config(text=f"✅ تم التسجيل! جاري تخصيص مكان...",
                              fg=success)
            win.update()
            time.sleep(0.4)
        except Exception as e:
            app._log(f"Registration error: {e}", "ERR")
            try:
                # Fallback: use raw DB
                with app.db._lock:
                    cur = app.db.conn.cursor()
                    cur.execute(
                        "UPDATE customers SET name=?, phone=?, email=? WHERE plate=?",
                        (name, phone, email, plate)
                    )
                    app.db.conn.commit()
            except Exception as e2:
                messagebox.showerror("خطأ", f"فشل التسجيل: {e2}", parent=win)
                return

        on_close()
        # Now process the entry — will show location QR popup via do_enter
        app.root.after(100, lambda: app.do_enter(plate, manual=False))

    def _skip_and_enter():
        """دخول بدون تسجيل بيانات كاملة (العميل رفض التسجيل)."""
        on_close()
        app.root.after(100, lambda: app.do_enter(plate, manual=False))

    save_btn = tk.Button(btn_f, text="✅ حفظ البيانات والدخول",
                         font=(sans, 10, "bold"), bg=success, fg="white",
                         relief="flat", cursor="hand2", pady=8,
                         command=_save_and_enter)
    save_btn.pack(fill="x", pady=(0, 6))

    skip_btn = tk.Button(btn_f, text="⏩ دخول بدون تسجيل الآن",
                         font=(sans, 9), bg=bg3, fg=warning,
                         relief="flat", cursor="hand2", pady=6,
                         command=_skip_and_enter)
    skip_btn.pack(fill="x", pady=(0, 4))

    cancel_btn = tk.Button(btn_f, text="❌ إلغاء",
                           font=(sans, 9), bg=bg3, fg=danger,
                           relief="flat", cursor="hand2", pady=5,
                           command=on_close)
    cancel_btn.pack(fill="x")

    # ── Auto-poll: if customer registers via web QR → auto close ─────────────
    def _poll_web_registration():
        if not win.winfo_exists():
            return
        if app.check_registration_finished(plate):
            status_lbl.config(text="✅ تم التسجيل عبر الجوال! جاري الدخول...",
                              fg=success)
            win.after(800, lambda: [on_close(),
                                    app.root.after(100, lambda: app.do_enter(plate, manual=False))])
            return
        win.after(2500, _poll_web_registration)

    win.after(2500, _poll_web_registration)


# ══════════════════════════════════════════════════════════════════════════════
#   MAIN TAB BUILDER
# ══════════════════════════════════════════════════════════════════════════════

def build_tab(parent, app):
    """
    Build the Cameras tab with:
    - Live ALPR feed for Entry & Exit cameras
    - Smart entry flow: check customer → show registration QR or location QR
    - Sensor status panel
    """
    from config import C
    bg = C.get("bg", "#111")
    fg = C.get("text", "#eee")
    accent = C.get("info", "#3b82f6")
    success = C.get("success", "#10b981")
    danger  = C.get("danger",  "#ef4444")
    warning = C.get("warning", "#f59e0b")
    bg2 = C.get("bg2", "#1f2937")
    mono = C.get("mono", "Courier New")
    sans = C.get("sans", "Segoe UI")

    container = tk.Frame(parent, bg=bg)

    # ── Header ────────────────────────────────────────────────────────────────
    hdr_f = tk.Frame(container, bg=bg2,
                     highlightbackground=C.get("border", "#334155"),
                     highlightthickness=1)
    hdr_f.pack(fill="x", pady=(0, 10))

    tk.Label(hdr_f, text="📹  LIVE ALPR SYSTEM FEEDS",
             font=(sans, 14, "bold"), bg=bg2, fg=accent).pack(side="left",
                                                               padx=20, pady=10)

    # Smart entry toggle status
    smart_status = tk.Label(hdr_f,
                            text="🧠 Smart Entry: ACTIVE",
                            font=(mono, 9, "bold"), bg=bg2, fg=success)
    smart_status.pack(side="right", padx=20)

    # ── Camera grid ──────────────────────────────────────────────────────────
    grid = tk.Frame(container, bg=bg)
    grid.pack(fill="both", expand=True)

    # ── ENTRY CAMERA ─────────────────────────────────────────────────────────
    entry_frame = tk.LabelFrame(grid, text=" 🚗 ENTRY GATE ",
                                 bg=bg, fg=fg,
                                 font=(sans, 10, "bold"), bd=2, relief="groove")
    entry_frame.place(relx=0.01, rely=0, relwidth=0.48, relheight=0.62)

    entry_canvas = tk.Label(entry_frame, bg="#000")
    entry_canvas.pack(fill="both", expand=True, padx=8, pady=5)

    entry_info_bar = tk.Frame(entry_frame, bg=bg)
    entry_info_bar.pack(fill="x", padx=8, pady=2)

    entry_crop_label = tk.Label(entry_info_bar, bg="#000", width=120, height=35)
    entry_crop_label.pack(side="left", padx=(0, 8))

    entry_meta_lbl = tk.Label(entry_info_bar,
                               text="Plate: —\nConfidence: —",
                               font=(sans, 9, "bold"), bg=bg, fg="#aaa",
                               justify="left")
    entry_meta_lbl.pack(side="left")

    entry_status = tk.Label(entry_frame, text="⏳ Waiting for camera...",
                             bg=bg, fg="#aaa", font=(mono, 8))
    entry_status.pack(pady=2)

    entry_hb = tk.Label(entry_frame, text="No data received yet",
                         bg=bg, fg="#555", font=(mono, 7))
    entry_hb.pack()

    # Smart detection status badge for entry
    entry_detect_badge = tk.Label(entry_frame, text="",
                                   font=(sans, 8, "bold"), bg=bg, fg=success)
    entry_detect_badge.pack(pady=2)

    # ── EXIT CAMERA ───────────────────────────────────────────────────────────
    exit_frame = tk.LabelFrame(grid, text=" 🏁 EXIT GATE ",
                                bg=bg, fg=fg,
                                font=(sans, 10, "bold"), bd=2, relief="groove")
    exit_frame.place(relx=0.51, rely=0, relwidth=0.48, relheight=0.62)

    exit_canvas = tk.Label(exit_frame, bg="#000")
    exit_canvas.pack(fill="both", expand=True, padx=8, pady=5)

    exit_info_bar = tk.Frame(exit_frame, bg=bg)
    exit_info_bar.pack(fill="x", padx=8, pady=2)

    exit_crop_label = tk.Label(exit_info_bar, bg="#000", width=120, height=35)
    exit_crop_label.pack(side="left", padx=(0, 8))

    exit_meta_lbl = tk.Label(exit_info_bar,
                              text="Plate: —\nConfidence: —",
                              font=(sans, 9, "bold"), bg=bg, fg="#aaa",
                              justify="left")
    exit_meta_lbl.pack(side="left")

    exit_status = tk.Label(exit_frame, text="⏳ Waiting for camera...",
                            bg=bg, fg="#aaa", font=(mono, 8))
    exit_status.pack(pady=2)

    exit_hb = tk.Label(exit_frame, text="No data received yet",
                        bg=bg, fg="#555", font=(mono, 7))
    exit_hb.pack()

    # ── SENSORS STATUS PANEL ──────────────────────────────────────────────────
    sensor_frame = tk.LabelFrame(grid, text=" 🚦 SENSORS STATUS ",
                                  bg=bg, fg=fg,
                                  font=(sans, 10, "bold"), bd=2, relief="groove")
    sensor_frame.place(relx=0.01, rely=0.64, relwidth=0.98, relheight=0.19)

    sensor_leds    = {}
    led_canvases   = {}
    status_lbls    = {}

    for i in range(1, 7):
        sensor_frame.columnconfigure(i - 1, weight=1)
        sf = tk.Frame(sensor_frame, bg=bg,
                      highlightbackground=C.get("border", "#334155"),
                      highlightthickness=1)
        sf.grid(row=0, column=i - 1, padx=6, pady=6, sticky="nsew")

        tk.Label(sf, text=f"Spot {i}", font=(sans, 9, "bold"),
                 bg=bg, fg=fg).pack(pady=(4, 2))

        canvas = tk.Canvas(sf, width=20, height=20, bg=bg,
                           highlightthickness=0)
        canvas.pack(pady=2)
        led_circle = canvas.create_oval(2, 2, 18, 18,
                                        fill=C.get("success", "#10b981"))

        lbl_s = tk.Label(sf, text="EMPTY", font=(sans, 8, "bold"),
                         bg=bg, fg=success)
        lbl_s.pack(pady=(2, 4))

        sensor_leds[i]  = led_circle
        led_canvases[i] = canvas
        status_lbls[i]  = lbl_s

        def make_toggle(slot_num):
            def toggle(event):
                current   = app.sensor_status_display.get(slot_num, "FREE")
                new_state = "FREE" if current == "OCCUPIED" else "OCCUPIED"
                app.sensor_status_display[slot_num] = new_state
                app._log(f"[SENSOR] Spot {slot_num} toggled to {new_state}", "INFO")
                color = (C.get("danger", "#ef4444")
                         if new_state == "OCCUPIED"
                         else C.get("success", "#10b981"))
                led_canvases[slot_num].itemconfig(sensor_leds[slot_num], fill=color)
                status_lbls[slot_num].config(
                    text="OCCUPIED" if new_state == "OCCUPIED" else "EMPTY",
                    fg=color
                )
            return toggle

        sf.bind("<Button-1>", make_toggle(i))
        for child in sf.winfo_children():
            child.bind("<Button-1>", make_toggle(i))

    # ── ACTION BUTTONS ────────────────────────────────────────────────────────
    btn_frame = tk.Frame(grid, bg=bg)
    btn_frame.place(relx=0.01, rely=0.85, relwidth=0.98, relheight=0.13)

    def simulate_hit():
        import numpy as np, datetime
        folder = "captured_plates"
        os.makedirs(folder, exist_ok=True)
        dummy = np.zeros((300, 400, 3), np.uint8)
        dummy[:] = (40, 40, 40)
        cv2.putText(dummy, "SIMULATED HIT", (50, 150),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        cv2.imwrite(f"{folder}/esp32_Entry_{ts}.jpg", dummy)
        if hasattr(app, "update_lpr_activity"):
            app.update_lpr_activity("SIMULATED ENTRY")

    def test_local_image():
        path = filedialog.askopenfilename(
            title="Select License Plate Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All", "*.*")]
        )
        if not path:
            return

        gate_choice = messagebox.askquestion(
            "Select Gate",
            "Choose Target Gate:\n\nYes → Entry Gate  |  No → Exit Gate"
        )
        gate = "Entry" if gate_choice == "yes" else "Exit"
        endpoint = "upload_entry" if gate == "Entry" else "upload_exit"
        app._log(f"Testing LPR on {path} → {gate} Gate...", "INFO")

        def _run_test():
            import requests
            from config import API_SERVER_PORT
            url = f"http://127.0.0.1:{API_SERVER_PORT}/{endpoint}"
            try:
                with open(path, "rb") as f:
                    resp = requests.post(
                        url,
                        files={"image": (os.path.basename(path), f, "image/jpeg")},
                        timeout=30
                    )
                data = resp.json()
                plate = data.get("plate", "Unknown")
                gate_open = data.get("open_gate", False)
                msg = data.get("message", "")
                status_msg = (f"LPR Test: plate='{plate}' | "
                              f"gate={'OPEN ✅' if gate_open else 'CLOSED ❌'} | {msg}")
                app.ui_queue.put(lambda: app._log(status_msg,
                                                   "OK" if gate_open else "ERR"))
                if not gate_open and plate and plate != "Unknown":
                    app.ui_queue.put(lambda: messagebox.showwarning(
                        "Gate Denied",
                        f"Plate: {plate}\nReason: {msg}"
                    ))
                elif not plate or plate == "Unknown":
                    app.ui_queue.put(lambda: messagebox.showwarning(
                        "LPR Test Failed",
                        "No plate recognized. Use a clear image."
                    ))
            except Exception as ex:
                app.ui_queue.put(lambda: app._log(f"LPR Test Error: {ex}", "ERR"))

        threading.Thread(target=_run_test, daemon=True,
                         name="LPR_TestThread").start()

    # Manual trigger for testing the smart entry flow
    def manual_check_plate():
        """Opens a dialog to manually enter a plate and trigger the smart entry check."""
        win = tk.Toplevel(parent)
        win.title("Manual Plate Check")
        win.configure(bg=bg)
        win.geometry("320x160")
        win.attributes("-topmost", True)
        win.update_idletasks()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry(f"320x160+{(sw-320)//2}+{(sh-160)//2}")

        tk.Label(win, text="أدخل رقم اللوحة للفحص:",
                 font=(sans, 10, "bold"), bg=bg, fg=fg).pack(pady=(16, 4))
        plate_var = tk.StringVar()
        ent = tk.Entry(win, textvariable=plate_var, font=(sans, 12),
                       bg=bg2, fg=fg, insertbackground="white", justify="center")
        ent.pack(padx=30, fill="x", ipady=6)
        ent.focus()

        def _check():
            p = plate_var.get().strip().upper()
            if not p:
                return
            win.destroy()
            app.root.after(100, lambda: _show_entry_flow_popup(app, p))

        ent.bind("<Return>", lambda e: _check())
        tk.Button(win, text="🔍 فحص", font=(sans, 10, "bold"),
                  bg=accent, fg="white", relief="flat", cursor="hand2",
                  command=_check).pack(pady=12, padx=30, fill="x")

    tk.Button(btn_frame, text="🧪 SIMULATE HIT",
              command=simulate_hit,
              bg=bg2, fg=fg, font=(sans, 8, "bold"),
              relief="flat", cursor="hand2", pady=6).pack(
        side="left", expand=True, padx=4, pady=4, fill="x")

    tk.Button(btn_frame, text="📁 TEST LOCAL IMAGE",
              command=test_local_image,
              bg=accent, fg="white", font=(sans, 8, "bold"),
              relief="flat", cursor="hand2", pady=6).pack(
        side="left", expand=True, padx=4, pady=4, fill="x")

    tk.Button(btn_frame, text="🔍 يدوي — فحص لوحة",
              command=manual_check_plate,
              bg=warning, fg=bg, font=(sans, 8, "bold"),
              relief="flat", cursor="hand2", pady=6).pack(
        side="left", expand=True, padx=4, pady=4, fill="x")

    def test_entry_gate():
        app._log("Testing Entry Gate manually", "INFO")
        result_lines = []
        # Serial test
        try:
            from config import ENABLE_SERIAL
            if not ENABLE_SERIAL:
                result_lines.append("ℹ️ Serial: معطل (لا تحتاج لتوصيل كابل Arduino USB)")
            else:
                sl = getattr(app, "serial_listener", None)
                if sl and sl.connected and sl.ser and sl.ser.is_open:
                    if sl.send_command("GATE_ENTRY_OPEN"):
                        result_lines.append("✅ Serial: أمر GATE_ENTRY_OPEN أُرسل للسيريال")
                    else:
                        result_lines.append("❌ Serial: فشل إرسال الأمر للسيريال")
                elif sl:
                    result_lines.append(f"⚠️ Serial: البورت مش متصل — {getattr(sl, 'port', '?')}")
                else:
                    result_lines.append("❌ Serial: serial_listener غير موجود")
        except Exception as e:
            result_lines.append(f"❌ Serial Error: {e}")
        # MQTT test
        try:
            ml = getattr(app, "mqtt_listener", None)
            if ml and ml.connected:
                if ml.send_command("smart_parking/gates", "ENTRY_OPEN"):
                    result_lines.append("✅ MQTT: أمر ENTRY_OPEN أُرسل")
                else:
                    result_lines.append("❌ MQTT: فشل إرسال أمر MQTT")
            elif ml:
                result_lines.append("⚠️ MQTT: غير متصل بالوسيط (Broker)")
            else:
                result_lines.append("⚠️ MQTT: mqtt_listener غير موجود")
        except Exception as e:
            result_lines.append(f"❌ MQTT Error: {e}")
        messagebox.showinfo("اختبار بوابة الدخول", "\n".join(result_lines), parent=parent)

    def test_exit_gate():
        app._log("Testing Exit Gate manually", "INFO")
        result_lines = []
        # Serial test
        try:
            from config import ENABLE_SERIAL
            if not ENABLE_SERIAL:
                result_lines.append("ℹ️ Serial: معطل (لا تحتاج لتوصيل كابل Arduino USB)")
            else:
                sl = getattr(app, "serial_listener", None)
                if sl and sl.connected and sl.ser and sl.ser.is_open:
                    if sl.send_command("GATE_EXIT_OPEN"):
                        result_lines.append("✅ Serial: أمر GATE_EXIT_OPEN أُرسل للسيريال")
                    else:
                        result_lines.append("❌ Serial: فشل إرسال الأمر للسيريال")
                elif sl:
                    result_lines.append(f"⚠️ Serial: البورت مش متصل — {getattr(sl, 'port', '?')}")
                else:
                    result_lines.append("❌ Serial: serial_listener غير موجود")
        except Exception as e:
            result_lines.append(f"❌ Serial Error: {e}")
        # MQTT test
        try:
            ml = getattr(app, "mqtt_listener", None)
            if ml and ml.connected:
                if ml.send_command("smart_parking/gates", "EXIT_OPEN"):
                    result_lines.append("✅ MQTT: أمر EXIT_OPEN أُرسل")
                else:
                    result_lines.append("❌ MQTT: فشل إرسال أمر MQTT")
            elif ml:
                result_lines.append("⚠️ MQTT: غير متصل بالوسيط (Broker)")
            else:
                result_lines.append("⚠️ MQTT: mqtt_listener غير موجود")
        except Exception as e:
            result_lines.append(f"❌ MQTT Error: {e}")
        messagebox.showinfo("اختبار بوابة الخروج", "\n".join(result_lines), parent=parent)

    tk.Button(btn_frame, text="🚪 الدخول (اختبار)",
              command=test_entry_gate,
              bg="#2563eb", fg="white", font=(sans, 8, "bold"),
              relief="flat", cursor="hand2", pady=6).pack(
        side="left", expand=True, padx=4, pady=4, fill="x")

    tk.Button(btn_frame, text="🚪 الخروج (اختبار)",
              command=test_exit_gate,
              bg="#2563eb", fg="white", font=(sans, 8, "bold"),
              relief="flat", cursor="hand2", pady=6).pack(
        side="left", expand=True, padx=4, pady=4, fill="x")

    # ── HELPERS ───────────────────────────────────────────────────────────────

    def get_latest_image(prefix):
        try:
            folder = "captured_plates"
            if not os.path.exists(folder):
                return None
            files = [
                f for f in os.listdir(folder)
                if f.startswith(f"esp32_{prefix}") and f.endswith(".jpg")
                and not f.startswith("crop_")
            ]
            if not files:
                return None
            return max([os.path.join(folder, f) for f in files],
                       key=os.path.getmtime)
        except:
            return None

    # Track last plate seen on entry camera to avoid re-triggering
    _last_entry_plate = {"plate": None, "ts": 0.0}

    # ── MAIN UPDATE LOOP ──────────────────────────────────────────────────────

    def update_ui():
        def _do_update():
            if not parent.winfo_exists():
                return

            # ── Entry camera ─────────────────────────────────────────────────
            entry_img_path = get_latest_image("Entry")
            if hasattr(app, "alpr_entry") and app.alpr_entry.current_frame is not None:
                frame = app.alpr_entry.current_frame.copy()
                img   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img   = Image.fromarray(img)
                img   = img.resize((430, 200), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                entry_canvas.imgtk = imgtk
                entry_canvas.configure(image=imgtk)
                detected = app.alpr_entry.last_detected_plate or "Scanning..."
                entry_status.config(text=f"🔴 LIVE: {detected}", fg=accent)
            elif entry_img_path:
                img   = Image.open(entry_img_path)
                img   = img.resize((430, 200), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                entry_canvas.imgtk = imgtk
                entry_canvas.configure(image=imgtk)
                mtime = time.ctime(os.path.getmtime(entry_img_path))
                entry_status.config(text="🟢 ONLINE — Receiving Data", fg=success)
                entry_hb.config(text=f"Last Hit: {mtime}", fg=success)
            else:
                entry_status.config(text="🔴 Entry Camera Offline", fg=danger)

            # ── Entry plate metadata + SMART FLOW TRIGGER ────────────────────
            if hasattr(app, "entry_lpr_data"):
                lpr = app.entry_lpr_data
                plate = lpr.get("plate", "None")
                conf  = lpr.get("confidence", 0.0)

                if plate and plate != "None":
                    entry_meta_lbl.config(
                        text=f"Plate: {plate}\nConf: {int(conf * 100)}%",
                        fg=success
                    )
                    # Update crop image
                    crop_path = lpr.get("crop_path", "")
                    if crop_path and os.path.exists(crop_path):
                        try:
                            c_img  = Image.open(crop_path)
                            c_img  = c_img.resize((120, 35), Image.Resampling.LANCZOS)
                            c_imgtk = ImageTk.PhotoImage(image=c_img)
                            entry_crop_label.imgtk = c_imgtk
                            entry_crop_label.configure(image=c_imgtk)
                        except:
                            pass

                    # ── SMART ENTRY TRIGGER ──────────────────────────────────
                    # Only fires when a TRULY FRESH plate arrives from camera
                    # lpr_data["received_at"] is set by socket_client on each new event
                    now = time.time()
                    lpr_ts   = lpr.get("received_at", 0.0)   # 0 = old/no-event
                    is_fresh = (now - lpr_ts) < 30            # event < 30s old
                    is_new   = plate != _last_entry_plate["plate"]
                    cooldown = (now - _last_entry_plate["ts"]) > 90  # 90s same-plate cooldown

                    if is_fresh and (is_new or cooldown):
                        _last_entry_plate["plate"] = plate
                        _last_entry_plate["ts"]    = now

                        # Trigger the smart entry flow popup
                        parent.after(200, lambda p=plate:
                                     _show_entry_flow_popup(app, p))

                    # Update badge always
                    customer_row = app.db.get_customer(plate)
                    is_reg = False
                    if customer_row:
                        c = dict(customer_row)
                        is_reg = (c.get("name") and
                                  c.get("name") != "New Customer" and
                                  bool(c.get("phone")))
                    if is_reg:
                        entry_detect_badge.config(
                            text=f"✅ عميل معروف — {plate}",
                            fg=success)
                    else:
                        entry_detect_badge.config(
                            text=f"🆕 عميل جديد — {plate}",
                            fg=warning)

            # ── Exit camera ──────────────────────────────────────────────────
            exit_img_path = get_latest_image("Exit")
            if hasattr(app, "alpr_exit") and app.alpr_exit.current_frame is not None:
                frame = app.alpr_exit.current_frame.copy()
                img   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img   = Image.fromarray(img)
                img   = img.resize((430, 200), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                exit_canvas.imgtk = imgtk
                exit_canvas.configure(image=imgtk)
                detected = app.alpr_exit.last_detected_plate or "Scanning..."
                exit_status.config(text=f"🔴 LIVE: {detected}", fg=accent)
            elif exit_img_path:
                img   = Image.open(exit_img_path)
                img   = img.resize((430, 200), Image.Resampling.LANCZOS)
                imgtk = ImageTk.PhotoImage(image=img)
                exit_canvas.imgtk = imgtk
                exit_canvas.configure(image=imgtk)
                mtime = time.ctime(os.path.getmtime(exit_img_path))
                exit_status.config(text="🟢 ONLINE — Receiving Data", fg=success)
                exit_hb.config(text=f"Last Hit: {mtime}", fg=success)
            else:
                exit_status.config(text="🔴 Exit Camera Offline", fg=danger)

            # Exit plate metadata
            if hasattr(app, "exit_lpr_data"):
                lpr = app.exit_lpr_data
                plate = lpr.get("plate", "None")
                conf  = lpr.get("confidence", 0.0)
                if plate and plate != "None":
                    exit_meta_lbl.config(
                        text=f"Plate: {plate}\nConf: {int(conf * 100)}%",
                        fg=success
                    )
                    crop_path = lpr.get("crop_path", "")
                    if crop_path and os.path.exists(crop_path):
                        try:
                            c_img  = Image.open(crop_path)
                            c_img  = c_img.resize((120, 35), Image.Resampling.LANCZOS)
                            c_imgtk = ImageTk.PhotoImage(image=c_img)
                            exit_crop_label.imgtk = c_imgtk
                            exit_crop_label.configure(image=c_imgtk)
                        except:
                            pass

            # ── Sensors ──────────────────────────────────────────────────────
            for slot, led_oval in sensor_leds.items():
                state = app.sensor_status_display.get(slot, "FREE")
                color = (C.get("danger", "#ef4444")
                         if state == "OCCUPIED"
                         else C.get("success", "#10b981"))
                led_canvases[slot].itemconfig(led_oval, fill=color)
                status_lbls[slot].config(
                    text="OCCUPIED" if state == "OCCUPIED" else "EMPTY",
                    fg=color
                )

            if parent.winfo_exists():
                parent.after(1200, _do_update)

        parent.after(1200, _do_update)

    update_ui()

    # ── Footer note ──────────────────────────────────────────────────────────
    tk.Label(
        container,
        text="🧠 Smart Entry: لو العميل جديد → QR تسجيل  |  لو موجود → QR مكان مباشرة",
        bg=bg, fg="#555", font=(sans, 8, "italic")
    ).pack(side="bottom", pady=5)

    return container
