"""
==============================================
  qr_manager.py
  QR Code Ticket System
  Smart Parking System — Graduation Project
==============================================
  Generates QR codes on car entry and decodes
  them on exit via camera or image file.

  Dependencies (all optional — graceful fallback):
      pip install qrcode[pil]    # generate
      pip install opencv-python  # camera scan
      pip install pyzbar         # decode from frame / image
==============================================
"""

import json
import os
import socket
import urllib.parse
import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import datetime

from config import QR_AVAILABLE, QR_SAVE_DIR, QR_CAMERA_IDX, WEB_PORT

# ── Optional library imports ──────────────────────────────────────────────────
_qrcode_ok  = False
_cv2_ok     = False
_pyzbar_ok  = False

try:
    import qrcode
    from PIL import Image, ImageTk
    _qrcode_ok = True
except ImportError:
    pass

try:
    import cv2 as _cv2
    _cv2_ok = True
except ImportError:
    pass

try:
    from pyzbar import pyzbar as _pyzbar
    _pyzbar_ok = True
except Exception:
    pass


# ══════════════════════════════════════════════════════════════════════════════
#   QR MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class QRManager:
    """
    Generates and decodes QR code tickets for parking sessions.

    On entry   → generate_session_qr() creates a PNG and shows a popup.
    On exit    → decode_qr_from_camera() or decode_qr_from_image() reads it.

    If any required library is missing, enabled = False and all methods
    return None / False without crashing.

    Attributes:
        enabled (bool) : True only when qrcode + PIL are available
        camera_idx (int) : OpenCV camera index (default from config.py)
        save_dir   (str) : directory for QR PNG files
    """

    def __init__(self, save_dir: str = QR_SAVE_DIR, camera_idx: int = QR_CAMERA_IDX):
        """
        Parameters:
            save_dir   : directory for saving QR PNG files
            camera_idx : OpenCV camera index for live scan
        """
        self.enabled    = _qrcode_ok
        self.save_dir   = save_dir
        self.camera_idx = camera_idx

    # ══════════════════════════════════════════════
    #   GENERATE
    # ══════════════════════════════════════════════

    def generate_session_qr(
        self,
        plate:      str,
        session_id: int,
        floor:      int,
        slot:       int,
        entry_time: str,
        is_new:     bool = False,
    ) -> str | None:
        """
        Generate a QR code PNG for a parking session.

        The QR payload is a compact JSON string:
            {"plate": "ABC-123", "session_id": 42, "floor": 1, "slot": 3,
             "entry": "2025-01-01 10:00:00"}

        Parameters:
            plate      : licence plate string
            session_id : DB session row id
            floor      : assigned floor
            slot       : assigned slot
            entry_time : ISO timestamp string

        Returns:
            str  — absolute path of the saved PNG
            None — if qrcode / PIL not installed
        """
        if not self.enabled:
            return None

        # Attempt to get local IP (preferred over 127.0.0.1)
        try:
            # Try to find the IP on the network interface
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            
            # If we are on the user's specific network (172.20.10.x), ensure we use it
            if ip.startswith("127.") or ip == "localhost":
                # Fallback to searching interfaces
                hostname = socket.gethostname()
                ips = socket.gethostbyname_ex(hostname)[2]
                for i in ips:
                    if i.startswith("172.20.10."):
                        ip = i
                        break
        except:
            ip = "172.20.10.4" # User's fixed IP as ultimate fallback
            
        safe_plate = urllib.parse.quote(plate)
        safe_entry = urllib.parse.quote(entry_time)
        if is_new:
            if plate:
                payload = f"http://{ip}:{WEB_PORT}/register?plate={safe_plate}"
            else:
                payload = f"http://{ip}:{WEB_PORT}/register"
        else:
            payload = f"http://{ip}:{WEB_PORT}/ticket?plate={safe_plate}&session_id={session_id}&floor={floor}&slot={slot}&entry={safe_entry}"

        try:
            os.makedirs(self.save_dir, exist_ok=True)
            if plate:
                safe_plate_fs = plate.replace("/", "-").replace("\\", "-")
                filename   = f"qr_{safe_plate_fs}_{session_id}.png"
            else:
                filename   = f"qr_generic_register.png"
            path       = os.path.join(self.save_dir, filename)

            qr  = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=8,
                border=2,
            )
            qr.add_data(payload)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(path)
            return os.path.abspath(path)
        except Exception:
            return None

    # ══════════════════════════════════════════════
    #   DECODE — CAMERA
    # ══════════════════════════════════════════════

    def decode_qr_from_camera(self, timeout_sec: int = 30) -> dict | None:
        """
        Open the camera and read the first QR code found within timeout_sec.

        Displays an OpenCV window — press Q or ESC to cancel.

        Parameters:
            timeout_sec : seconds to wait before auto-cancelling (default 30)

        Returns:
            dict  {"plate", "session_id", "floor", "slot", "entry"}
            None  if cancelled, timed out, or libraries not available
        """
        if not (_cv2_ok and _pyzbar_ok):
            messagebox.showwarning(
                "QR Scanner",
                "Camera scan requires:\n  pip install opencv-python pyzbar",
            )
            return None

        cap = _cv2.VideoCapture(self.camera_idx)
        if not cap.isOpened():
            messagebox.showerror("QR Scanner", f"Cannot open camera (index {self.camera_idx}).")
            return None

        start      = datetime.now()
        result     = None
        window_name = "QR Scanner — Press Q to cancel"

        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                elapsed = (datetime.now() - start).total_seconds()
                if elapsed > timeout_sec:
                    break

                codes = _pyzbar.decode(frame)
                for code in codes:
                    try:
                        raw_data = code.data.decode("utf-8")
                        if raw_data.startswith("http"):
                            import urllib.parse
                            parsed = urllib.parse.urlparse(raw_data)
                            q = urllib.parse.parse_qs(parsed.query)
                            data = {
                                "plate": q.get("plate", [None])[0],
                                "session_id": int(q.get("session_id", [0])[0]),
                                "floor": int(q.get("floor", [0])[0]),
                                "slot": int(q.get("slot", [0])[0]),
                                "entry": q.get("entry", [None])[0]
                            }
                        else:
                            data = json.loads(raw_data)
                            
                        if data.get("plate") and data.get("session_id"):
                            # draw green rectangle on found QR
                            pts = code.polygon
                            if len(pts) == 4:
                                import numpy as np
                                poly = np.array([(p.x, p.y) for p in pts], dtype=int)
                                _cv2.polylines(frame, [poly], True, (0, 255, 0), 3)
                            result = data
                    except Exception:
                        pass

                # HUD overlay
                remaining = max(0, int(timeout_sec - elapsed))
                _cv2.putText(frame, f"Scanning QR...  {remaining}s  (Q=cancel)",
                             (10, 30), _cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                             (0, 255, 0) if result is None else (0, 200, 255), 2)

                _cv2.imshow(window_name, frame)
                key = _cv2.waitKey(1) & 0xFF

                if result or key in (ord("q"), ord("Q"), 27):  # Q or ESC
                    break
        finally:
            cap.release()
            _cv2.destroyAllWindows()

        return result

    # ══════════════════════════════════════════════
    #   DECODE — IMAGE FILE
    # ══════════════════════════════════════════════

    def decode_qr_from_image(self, image_path: str) -> dict | None:
        """
        Decode a QR code from a saved image file.

        Parameters:
            image_path : absolute or relative path to the image

        Returns:
            dict  {"plate", "session_id", "floor", "slot", "entry"}
            None  if decoding fails or library not available
        """
        if not (_cv2_ok and _pyzbar_ok):
            return None
        try:
            frame = _cv2.imread(image_path)
            if frame is None:
                return None
            codes = _pyzbar.decode(frame)
            for code in codes:
                raw_data = code.data.decode("utf-8")
                if raw_data.startswith("http"):
                    import urllib.parse
                    parsed = urllib.parse.urlparse(raw_data)
                    q = urllib.parse.parse_qs(parsed.query)
                    data = {
                        "plate": q.get("plate", [None])[0],
                        "session_id": int(q.get("session_id", [0])[0]),
                        "floor": int(q.get("floor", [0])[0]),
                        "slot": int(q.get("slot", [0])[0]),
                        "entry": q.get("entry", [None])[0]
                    }
                else:
                    data = json.loads(raw_data)
                    
                if data.get("plate") and data.get("session_id"):
                    return data
        except Exception:
            pass
        return None

    # ══════════════════════════════════════════════
    #   POPUP
    # ══════════════════════════════════════════════

    def show_qr_popup(
        self,
        parent_window,
        plate:      str,
        session_id: int,
        floor:      int,
        slot:       int,
        entry_time: str,
        is_new:     bool = False,
    ) -> None:
        """
        Display a Tkinter popup with the session QR code and details.

        The popup includes a Save button and an optional Print button.
        Safe to call even if PIL is not installed — falls back to a text-only dialog.

        Parameters:
            parent_window : Tk root or Toplevel
            plate         : licence plate
            session_id    : DB session row id
            floor / slot  : parking location
            entry_time    : ISO entry timestamp
        """
        qr_path = self.generate_session_qr(plate, session_id, floor, slot, entry_time, is_new=is_new)

        # ── Colours from config (copied locally to avoid circular import) ─────
        bg, bg2, text_, success, mono, sans = (
            "#111827", "#1f2937", "#f9fafb", "#10b981", "Courier New", "Segoe UI"
        )

        win = tk.Toplevel(parent_window)
        win.title(f"Parking Ticket — {plate}")
        win.configure(bg=bg)
        win.resizable(False, False)

        title_text = "REGISTRATION KIOSK" if not plate else ("REGISTRATION TICKET" if is_new else "SESSION TICKET")
        tk.Label(win, text=f"🅿  SMART PARKING — {title_text}",
                 font=(mono, 10, "bold"), bg=bg, fg=success).pack(pady=(14, 4))

        # Session info
        info_frame = tk.Frame(win, bg=bg2, padx=20, pady=10)
        info_frame.pack(fill="x", padx=20, pady=(0, 8))
        
        info_items = []
        if plate:
            info_items = [
                ("Plate:",      plate),
                ("Floor:",      str(floor)),
                ("Slot:",       str(slot)),
                ("Entry:",      entry_time),
                ("Session ID:", str(session_id)),
            ]
        else:
            info_items = [
                ("Instruction:", "Scan QR to register"),
                ("Action:", "Enter your details"),
                ("Access:", "Gate will open auto"),
            ]
            
        for label, value in info_items:
            row = tk.Frame(info_frame, bg=bg2)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, font=(mono, 8), bg=bg2,
                     fg="#64748b", width=12, anchor="w").pack(side="left")
            tk.Label(row, text=value, font=(mono, 9, "bold"), bg=bg2,
                     fg=text_).pack(side="left")

        # QR image
        if qr_path and _qrcode_ok:
            try:
                pil_img = Image.open(qr_path).resize((200, 200), Image.LANCZOS)
                tk_img  = ImageTk.PhotoImage(pil_img)
                lbl_img = tk.Label(win, image=tk_img, bg=bg)
                lbl_img.image = tk_img   # keep reference
                lbl_img.pack(pady=8)
                tk.Label(win, text=f"Saved: {qr_path}",
                         font=(mono, 7), bg=bg, fg="#64748b").pack()
            except Exception:
                tk.Label(win, text="[QR image preview unavailable]",
                         font=(mono, 9), bg=bg, fg="#64748b").pack(pady=8)
        else:
            tk.Label(win,
                     text="QR generation requires:\npip install qrcode[pil]",
                     font=(mono, 9), bg=bg, fg="#ef4444").pack(pady=8)

        # Buttons
        btn_row = tk.Frame(win, bg=bg)
        btn_row.pack(pady=(8, 14))

        def _open_qr():
            if qr_path and os.path.exists(qr_path):
                import subprocess, platform
                if platform.system() == "Windows":
                    os.startfile(qr_path)
                else:
                    subprocess.Popen(["xdg-open", qr_path])

        tk.Button(btn_row, text="Open Image", font=(sans, 9, "bold"),
                  bg="#1e3a8a", fg="#60a5fa",
                  relief="flat", cursor="hand2", padx=14, pady=5,
                  command=_open_qr).pack(side="left", padx=4)
        tk.Button(btn_row, text="Close", font=(sans, 9, "bold"),
                  bg="#374151", fg=text_,
                  relief="flat", cursor="hand2", padx=14, pady=5,
                  command=win.destroy).pack(side="left", padx=4)

        # ── Auto-Close logic if it's a NEW registration ──────────────────────
        if is_new:
            def _poll_registration():
                if not win.winfo_exists(): return
                # We need to check if the plate now has a real name/phone in DB
                # Since we don't have direct DB access here easily without passing it,
                # we'll look for a 'check_reg_func' attribute on parent if it exists.
                check_func = getattr(parent_window, "check_registration_finished", None)
                if check_func:
                    if plate and check_func(plate):
                        win.destroy()
                        return
                    elif not plate and check_func("GENERIC_CHECK"):
                        # For generic, we might just close it if ANY new registration happened recently
                        win.destroy()
                        return
                win.after(2000, _poll_registration) # Check every 2 seconds
            
            win.after(2000, _poll_registration)
