#########TelegramNotifier, WhatsAppNotifier, OccupancyPredictor#####s


"""
services.py â€” Smart Parking System
=====================================
External service integrations and ML prediction.

Classes:
    TelegramNotifier  â€” sends alert messages via Telegram Bot API
    WhatsAppNotifier  â€” sends alert messages via Twilio WhatsApp API
    OccupancyPredictor â€” predicts future entry counts using Linear Regression
    VoiceService â€” handles text-to-speech announcements
    WeatherService â€” simulates weather conditions for the dashboard

Usage:
    from services import TelegramNotifier, WhatsAppNotifier, OccupancyPredictor

    # Telegram
    notifier = TelegramNotifier(token="123:ABC...", chat_id="-100...")
    notifier.send("HIGH OCCUPANCY 85% - AI Alert")

    # WhatsApp (Twilio)
    wa = WhatsAppNotifier(sid="ACxxx", token="xxx", from_num="whatsapp:+01142141090",
                          to_num="whatsapp:+01117969655")
    wa.send("High occupancy alert!")

    # ML Predictor
    predictor = OccupancyPredictor()
    predictor.train(db)                        # db: ParkingDB instance
    predictions = predictor.predict_next_hours(6)
    # -> [(14, 8), (15, 11), (16, 14), ...]   (hour, predicted_entries)
"""

import random
from datetime import datetime

import requests

from config import ML_AVAILABLE, TELEGRAM_TOKEN, TELEGRAM_CHAT, TWILIO_AVAILABLE
from config import TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, TWILIO_TO

# Optional ML imports â€” only available if scikit-learn + numpy are installed
if ML_AVAILABLE:
    import numpy as np
    from sklearn.linear_model import LinearRegression

# Optional Twilio import
if TWILIO_AVAILABLE:
    from twilio.rest import Client as TwilioClient

# pywhatkit will be lazy-loaded inside the notifier class to prevent startup crashes
PWK_AVAILABLE = True # Assume available, will check during send


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   TELEGRAM NOTIFIER
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

class TelegramNotifier:
    """
    Sends alert messages to a Telegram chat via the Bot API.

    If token or chat_id are empty the instance is silently disabled â€”
    all calls to send() become no-ops so the rest of the app works unchanged.

    Attributes:
        enabled (bool) : False when token or chat_id are missing/empty
    """

    def __init__(self, token: str = TELEGRAM_TOKEN, chat_id: str = TELEGRAM_CHAT):
        """
        Parameters:
            token   : Telegram bot token, e.g. "123456:ABCdef..."
            chat_id : target chat / group ID, e.g. "-1001234567890"
        """
        self.token   = token
        self.chat_id = chat_id
        self.enabled = bool(token and chat_id)

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def send(self, message: str) -> None:
        """
        Send a plain-text alert message to the configured Telegram chat.

        Fails silently on any network or API error so it never crashes
        the main application thread.

        Parameters:
            message : alert body text (appended after "Smart Parking Alert\\n")
        """
        if not self.enabled:
            return

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        try:
            requests.post(
                url,
                json={
                    "chat_id": self.chat_id,
                    "text":    f"Smart Parking Alert\n{message}",
                },
                timeout=5,
            )
        except Exception:
            pass   # network error â€” silently ignore

    def send_document(self, file_path: str, caption: str = "") -> None:
        """Send a PDF or Excel document to the configured Telegram chat."""
        import os
        if not self.enabled or not os.path.exists(file_path):
            return
        url = f"https://api.telegram.org/bot{self.token}/sendDocument"
        try:
            with open(file_path, "rb") as f:
                requests.post(
                    url,
                    data={"chat_id": self.chat_id, "caption": caption},
                    files={"document": f},
                    timeout=15
                )
        except Exception:
            pass

    def reconfigure(self, token: str, chat_id: str) -> None:
        """
        Update credentials at runtime (called from Settings tab).

        Parameters:
            token   : new bot token
            chat_id : new chat ID
        """
        self.token   = token
        self.chat_id = chat_id
        self.enabled = bool(token and chat_id)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   WHATSAPP NOTIFIER  (Twilio)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

class WhatsAppNotifier:
    """
    Sends WhatsApp messages via Twilio API.

    If any credential is empty, or if twilio is not installed,
    the instance is silently disabled â€” all calls to send() become no-ops
    so the rest of the app works unchanged.

    Dependencies:
        pip install twilio

    Config values in config.py:
        TWILIO_SID   â€” Account SID from Twilio Console
        TWILIO_TOKEN â€” Auth Token
        TWILIO_FROM  â€” Twilio Sandbox number  "whatsapp:+01142141090"
        TWILIO_TO    â€” Your WhatsApp number   "whatsapp:+20XXXXXXXXXX"

    Attributes:
        enabled (bool) : False when any credential is missing/empty
                         or when twilio is not installed
    """

    def __init__(
        self,
        sid:      str = None,
        token:    str = None,
        from_num: str = None,
        to_num:   str = None,
        service:  str = None,
        cmb_phone: str = None,
        cmb_apikey: str = None
    ):
        from config import (
            WHATSAPP_SERVICE, TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM, TWILIO_TO,
            CALLMEBOT_PHONE, CALLMEBOT_APIKEY
        )
        self.service = service or WHATSAPP_SERVICE
        # Twilio params
        self.sid      = sid      if sid is not None else TWILIO_SID
        self.token    = token    if token is not None else TWILIO_TOKEN
        self.from_num = from_num if from_num is not None else TWILIO_FROM
        self.to_num   = to_num   if to_num is not None else TWILIO_TO
        # CallMeBot params
        self.cmb_phone = cmb_phone if cmb_phone is not None else CALLMEBOT_PHONE
        self.cmb_apikey = cmb_apikey if cmb_apikey is not None else CALLMEBOT_APIKEY
        
        if self.service == "twilio":
            self.enabled  = bool(TWILIO_AVAILABLE and self.sid and self.token and self.from_num and self.to_num)
        elif self.service == "pywhatkit":
            self.enabled = PWK_AVAILABLE
        elif self.service == "wwebjs":
            self.enabled = True
        else: # callmebot
            self.enabled = bool(self.cmb_phone and self.cmb_apikey)

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def send(self, message: str, to: str = None, pdf_path: str = None) -> bool:
        """
        Send a WhatsApp message via the selected service.
        """
        if not self.enabled:
            return False
        try:
            full_msg = f"Smart Parking Alert\n{message}"
            target_to = to or self.to_num
            if not target_to:
                return False
                
            if self.service == "wwebjs":
                import requests
                payload = {
                    "phone": target_to,
                    "message": message
                }
                if pdf_path:
                    import os
                    payload["pdfPath"] = os.path.abspath(pdf_path)
                
                try:
                    res = requests.post("http://localhost:3000/api/send", json=payload, timeout=10)
                    if res.status_code == 200:
                        return True
                    else:
                        print(f"[WhatsApp] Server returned error: {res.text}")
                        return False
                except Exception as e:
                    print(f"[WhatsApp] Failed to connect to Node.js server: {e}")
                    return False

            elif self.service == "twilio":
                client = TwilioClient(self.sid, self.token)
                f_num = self.from_num if self.from_num.startswith("whatsapp:") else f"whatsapp:{self.from_num}"
                t_num = target_to if target_to.startswith("whatsapp:") else f"whatsapp:{target_to}"
                
                client.messages.create(
                    from_=f_num,
                    to=t_num,
                    body=full_msg,
                )
                return True
            elif self.service == "pywhatkit":
                # Lazy load to avoid startup internet checks
                try:
                    import pywhatkit
                except Exception as e:
                    print(f"[WhatsApp] Cannot send: No internet connection ({e})")
                    return False
                    
                # Run in thread because it's blocking and slow
                def _send_pwk():
                    try:
                        # Ensure phone starts with + and has country code
                        # Default to +20 (Egypt) if it starts with 01
                        if target_to.startswith("01") and len(target_to) == 11:
                            phone = "+20" + target_to
                        else:
                            phone = target_to if target_to.startswith("+") else f"+{target_to}"
                            
                        # Remove 'whatsapp:' prefix if present
                        phone = phone.replace("whatsapp:", "")
                        
                        print(f"[WhatsApp] Attempting to send to {phone} (Fast Mode: 12s)...")
                        pywhatkit.sendwhatmsg_instantly(
                            phone_no=phone,
                            message=full_msg,
                            wait_time=12,
                            tab_close=False,
                            close_time=0
                        )
                        # Explicitly force Enter key press
                        import pyautogui
                        import time
                        time.sleep(2) # Wait for Chrome to open
                        
                        # Click in the middle of the screen to ensure focus
                        screen_width, screen_height = pyautogui.size()
                        pyautogui.click(screen_width // 2, screen_height // 2)
                        time.sleep(0.5)
                        
                        pyautogui.press("enter")
                        print(f"[WhatsApp] Enter pressed.")
                        
                        time.sleep(2) # Wait for message to be sent
                        
                        # Try multiple closing shortcuts
                        pyautogui.hotkey("ctrl", "w")
                        time.sleep(0.5)
                        pyautogui.hotkey("ctrl", "f4") # Alternative shortcut
                        print(f"[WhatsApp] Close commands sent.")
                    except Exception as e:
                        print(f"PyWhatKit Thread Error: {e}")
                
                import threading
                threading.Thread(target=_send_pwk, daemon=True).start()
                return True
            else: # callmebot
                import requests
                import urllib.parse
                text_quoted = urllib.parse.quote(full_msg)
                phone = target_to.replace("+", "").replace(" ", "").replace("whatsapp:", "")
                url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={text_quoted}&apikey={self.cmb_apikey}"
                resp = requests.get(url, timeout=10)
                return resp.status_code == 200
                
        except Exception as e:
            print(f"WhatsApp Error ({self.service}): {e}")
            return False

    def test_send(self, message: str, to: str = None) -> str:
        """Same as send, but returns 'OK' or the exact exception string."""
        if not self.enabled:
            return "Not enabled. Check credentials."
        try:
            full_msg = f"Test from Smart Parking âœ…\n{message}"
            target_to = to or self.to_num
            if not target_to: return "No target phone number."

            if self.service == "twilio":
                client = TwilioClient(self.sid, self.token)
                f_num = self.from_num if self.from_num.startswith("whatsapp:") else f"whatsapp:{self.from_num}"
                t_num = target_to if target_to.startswith("whatsapp:") else f"whatsapp:{target_to}"
                client.messages.create(from_=f_num, to=t_num, body=full_msg)
                return "OK"
            else: # callmebot
                import requests
                import urllib.parse
                text_quoted = urllib.parse.quote(full_msg)
                phone = target_to.replace("+", "").replace(" ", "").replace("whatsapp:", "")
                url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={text_quoted}&apikey={self.cmb_apikey}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    return "OK"
                else:
                    return f"CallMeBot Error: {resp.text}"
        except Exception as e:
            return str(e)

    def reconfigure(self, **kwargs) -> None:
        """
        Update credentials at runtime.
        Supported kwargs: sid, token, from_num, to_num, service, cmb_phone, cmb_apikey
        """
        for k, v in kwargs.items():
            setattr(self, k, v)
            
        if self.service == "twilio":
            self.enabled  = bool(TWILIO_AVAILABLE and self.sid and self.token and self.from_num and self.to_num)
        else: # callmebot
            self.enabled = bool(self.cmb_phone and self.cmb_apikey)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   OCCUPANCY PREDICTOR  (ML)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

class OccupancyPredictor:
    """
    Predicts future parking entry counts using Linear Regression on
    historical hourly entry data from the SQLite database.

    Falls back gracefully when scikit-learn / numpy are not installed â€”
    predict_next_hours() returns an empty list so callers need no guard.

    Attributes:
        trained (bool) : True after a successful call to train()

    Example predictions output:
        [(14, 8), (15, 11), (16, 14), (17, 12), (18, 9), (19, 6)]
         hour     entries
    """

    # Minimum real DB rows needed before we trust the data.
    # Below this threshold we seed with a synthetic bell-curve so the
    # chart always has something to show on a fresh install.
    _MIN_REAL_ROWS: int = 3

    def __init__(self):
        self.model:   object = None
        self.trained: bool   = False

    # â”€â”€ Training â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def train(self, db) -> None:
        """
        Fit a Linear Regression model on hourly entry counts from the DB.

        If the DB has fewer than _MIN_REAL_ROWS hours of data, a synthetic
        bell-curve centred on noon is used so the Predict tab always renders.

        Parameters:
            db : ParkingDB instance (must expose get_hourly_entries())
        """
        if not ML_AVAILABLE:
            return

        hourly = db.get_hourly_entries()   # {hour_int: count_int}

        # â”€â”€ Seed with synthetic data when DB is nearly empty â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        if len(hourly) < self._MIN_REAL_ROWS:
            hourly = _synthetic_hourly_curve()

        hours  = np.array(list(hourly.keys())).reshape(-1, 1)
        counts = np.array(list(hourly.values()))

        self.model   = LinearRegression().fit(hours, counts)
        self.trained = True

    # â”€â”€ Prediction â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def predict_next_hours(self, n: int = 6) -> list[tuple[int, int]]:
        """
        Predict entry counts for the next n hours starting from now.

        Parameters:
            n : number of future hours to predict (default 6)

        Returns:
            List of (hour: int, predicted_count: int) tuples.
            Empty list if ML is unavailable or model is not trained.
        """
        if not self.trained or not ML_AVAILABLE:
            return []

        current_h = datetime.now().hour
        future    = np.array([(current_h + i) % 24 for i in range(n)]).reshape(-1, 1)
        preds     = self.model.predict(future)

        return [
            ((current_h + i) % 24, max(0, round(float(p))))
            for i, p in enumerate(preds)
        ]


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   PRIVATE HELPERS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def _synthetic_hourly_curve() -> dict[int, int]:
    """
    Generate a fake bell-curve of hourly entries centred around noon.

    Used when the DB has too few rows to train on, so the ML tab always
    shows a meaningful chart on a fresh installation.

    Returns:
        {hour (0-23): entry_count} for all 24 hours
    """
    return {
        h: max(1, int(10 * abs(12 - h) / 6 + random.randint(0, 3)))
        for h in range(24)
    }


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   VOICE SERVICE  (TTS)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

import threading
try:
    import pyttsx3
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False


class VoiceService:
    """
    Text-to-speech announcements for the Smart Parking System.

    Methods:
        speak(text)             â€” raw TTS, any text
        welcome_car(plate, floor, slot, vtype)  â€” entry greeting
        welcome_vip(plate, floor, slot)         â€” VIP entry greeting
        farewell_car(plate, fee)                â€” exit farewell
        announce_full()                         â€” lot-full alert
        announce(text)                          â€” alias for speak()
    """

    # Varied welcome templates (non-VIP)
    _WELCOME_MSGS = [
        "Welcome! Your {vtype} has been registered. Please proceed to floor {floor}, slot {slot}.",
        "Hello and welcome! Head to floor {floor}, slot {slot}. Enjoy your stay!",
        "Good day! We have reserved floor {floor}, slot {slot} for your {vtype}.",
        "Welcome to Smart Parking! Please go to floor {floor}, slot {slot}. Have a great visit!",
        "Your {vtype} is registered. Kindly proceed to floor {floor}, slot {slot}. Welcome!",
    ]

    # VIP-specific welcome templates
    _VIP_MSGS = [
        "Welcome, valued VIP guest! Your exclusive slot is floor {floor}, slot {slot}. Enjoy priority service!",
        "VIP detected! Welcome, plate {plate}. Your premium spot on floor {floor}, slot {slot} is ready.",
        "A warm welcome to our VIP member! Please proceed directly to floor {floor}, slot {slot}.",
        "Welcome back, VIP! Floor {floor}, slot {slot} has been reserved especially for you.",
    ]

    # Exit farewell templates
    _BYE_MSGS = [
        "Thank you for using Smart Parking! Your total fee is {fee} pounds. Drive safely!",
        "Goodbye! Your charge is {fee} pounds. We hope to see you again soon!",
        "Thank you for visiting! Total fee: {fee} pounds. Have a safe journey!",
        "Farewell! {fee} pounds has been charged. Thank you and drive carefully!",
    ]

    def __init__(self):
        self.enabled   = VOICE_AVAILABLE
        self._lock     = threading.Lock()
        self._msg_idx  = {"welcome": 0, "vip": 0, "bye": 0}  # round-robin index
        # Removed pyttsx3.init() from main thread to prevent COM deadlock with Tkinter

    # â”€â”€ Core TTS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def speak(self, text: str) -> None:
        """Speak any text in a background thread (non-blocking)."""
        if not self.enabled or not text:
            return

        def _say():
            try:
                import subprocess, sys
                # Run pyttsx3 completely isolated from the main process COM apartments
                # This guarantees Tkinter modal windows (grab_set) will not deadlock!
                code = f"import pyttsx3; engine = pyttsx3.init(); engine.setProperty('rate', 155); engine.setProperty('volume', 1.0); engine.say({repr(text)}); engine.runAndWait()"
                # Use CREATE_NO_WINDOW (0x08000000) on Windows to hide the console pop-up
                flags = 0x08000000 if sys.platform == "win32" else 0
                subprocess.run([sys.executable, "-c", code], creationflags=flags)
            except Exception as e:
                print(f"Voice Error: {e}")

        threading.Thread(target=_say, daemon=True).start()

    # Alias
    def announce(self, text: str) -> None:
        self.speak(text)

    # â”€â”€ Smart Announcement Methods â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def welcome_car(self, plate: str, floor: int, slot: int, vtype: str = "car") -> None:
        """
        Play a warm entry greeting for a regular vehicle.
        Cycles through varied messages so it never sounds repetitive.
        """
        with self._lock:
            idx = self._msg_idx["welcome"] % len(self._WELCOME_MSGS)
            self._msg_idx["welcome"] += 1
        msg = self._WELCOME_MSGS[idx].format(
            plate=plate, floor=floor, slot=slot, vtype=vtype
        )
        self.speak(msg)

    def welcome_vip(self, plate: str, floor: int, slot: int) -> None:
        """
        Play a premium VIP entry greeting.
        """
        with self._lock:
            idx = self._msg_idx["vip"] % len(self._VIP_MSGS)
            self._msg_idx["vip"] += 1
        msg = self._VIP_MSGS[idx].format(plate=plate, floor=floor, slot=slot)
        self.speak(msg)

    def farewell_car(self, plate: str, fee: float) -> None:
        """
        Play a warm exit farewell with the total fee.
        """
        with self._lock:
            idx = self._msg_idx["bye"] % len(self._BYE_MSGS)
            self._msg_idx["bye"] += 1
        msg = self._BYE_MSGS[idx].format(plate=plate, fee=int(fee))
        self.speak(msg)

    def announce_full(self) -> None:
        """Announce that the parking lot is full."""
        self.speak("Attention! The parking lot is now full. We apologize for the inconvenience.")


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   WEATHER SERVICE  (Simulation)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

class WeatherService:
    def __init__(self):
        self.conditions = ["Sunny", "Cloudy", "Rainy", "Foggy", "Clear"]
        self.current = "Sunny"
        self.temp = 25

    def update(self):
        self.current = random.choice(self.conditions)
        self.temp = random.randint(15, 38)
        return self.current, self.temp

    def get_status_emoji(self):
        emojis = {
            "Sunny": "â˜€ï¸",
            "Cloudy": "â˜ï¸",
            "Rainy": "ðŸŒ§ï¸",
            "Foggy": "ðŸŒ«ï¸",
            "Clear": "ðŸŒ™"
        }
        return emojis.get(self.current, "ðŸŒ¡ï¸")


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#   EMAIL SERVICE  (free â€” stdlib smtplib, no external deps)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


class EmailService:
    """
    Send emails via Gmail SMTP (or any STARTTLS server) using only stdlib.

    Config (config.py):
        EMAIL_SENDER    = "yourparking@gmail.com"
        EMAIL_PASSWORD  = "xxxx xxxx xxxx xxxx"   # Gmail App Password
        EMAIL_SMTP_HOST = "smtp.gmail.com"
        EMAIL_SMTP_PORT = 587

    Methods:
        send(to, subject, body)          â€” single email (HTML supported)
        broadcast(customers, subj, body) â€” bulk send to list of customer dicts
        send_invoice(customer, sessions) â€” formatted invoice email
        test()                           â€” returns 'OK' or error string
    """

    def __init__(self):
        from config import EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_SMTP_HOST, EMAIL_SMTP_PORT
        self.sender   = EMAIL_SENDER
        self.password = EMAIL_PASSWORD
        self.host     = EMAIL_SMTP_HOST
        self.port     = EMAIL_SMTP_PORT
        self.enabled  = bool(self.sender and self.password)

    def reconfigure(self, sender: str, password: str,
                    host: str = None, port: int = None) -> None:
        """Update credentials at runtime (called from Settings tab)."""
        self.sender   = sender
        self.password = password
        if host: self.host = host
        if port: self.port = port
        self.enabled  = bool(self.sender and self.password)

    # â”€â”€ Core send â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def send(self, to_email: str, subject: str, body: str,
             html: bool = True) -> tuple[bool, str]:
        """
        Send a single email.

        Returns (True, '') on success or (False, error_message) on failure.
        """
        if not self.enabled:
            return False, "Email not configured. Add sender/password in Settings."
        if not to_email:
            return False, "Recipient email is empty."
        to_email = to_email.strip()
        if "@" not in to_email:
            return False, f"Invalid email address: {to_email}"
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"]    = self.sender
            msg["To"]      = to_email
            part = MIMEText(body, "html" if html else "plain", "utf-8")
            msg.attach(part)

            ctx = ssl.create_default_context()
            with smtplib.SMTP(self.host, self.port, timeout=10) as srv:
                srv.ehlo()
                srv.starttls(context=ctx)
                srv.login(self.sender, self.password)
                srv.sendmail(self.sender, to_email, msg.as_string())
            return True, ""
        except Exception as e:
            return False, str(e)

    def test(self) -> str:
        """Send a test email to self. Returns 'OK' or error string."""
        ok, err = self.send(
            self.sender,
            "Smart Parking â€” Email Test âœ…",
            "<h2>Email service is working!</h2><p>Your Smart Parking System "
            "can now send emails to customers.</p>",
        )
        return "OK" if ok else err

    # â”€â”€ Broadcast â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def broadcast(self, customers: list, subject: str,
                  body_template: str) -> tuple[int, int]:
        """
        Send an email to each customer in the list.
        Uses a single connection to avoid being blocked by Gmail.
        """
        if not self.enabled or not customers:
            return 0, 0

        sent, failed = 0, 0
        try:
            ctx = ssl.create_default_context()
            with smtplib.SMTP(self.host, self.port, timeout=15) as srv:
                srv.ehlo()
                srv.starttls(context=ctx)
                srv.login(self.sender, self.password)

                for c in customers:
                    email = c.get("email", "")
                    if not email or "@" not in email:
                        failed += 1
                        continue
                    
                    email = email.strip()
                    name  = c.get("name") or c.get("plate", "Customer")
                    plate = c.get("plate", "")
                    body  = body_template.replace("{name}", name).replace("{plate}", plate)

                    try:
                        msg = MIMEMultipart("alternative")
                        msg["Subject"] = subject
                        msg["From"]    = self.sender
                        msg["To"]      = email
                        part = MIMEText(body, "html", "utf-8")
                        msg.attach(part)

                        srv.sendmail(self.sender, email, msg.as_string())
                        sent += 1
                    except Exception as e:
                        print(f"[Email Broadcast] Error sending to {email}: {e}")
                        failed += 1
        except Exception as e:
            print(f"[Email Broadcast] Connection Error: {e}")
            failed += len(customers) - sent
            
        return sent, failed

    # â”€â”€ Invoice email â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def send_invoice(self, customer: dict, sessions: list) -> tuple[bool, str]:
        """
        Send a formatted parking invoice to a customer.

        Parameters:
            customer : dict with 'email', 'name', 'plate', 'points'
            sessions : list of session dicts from db.get_customer_sessions()
        """
        from datetime import datetime
        name  = customer.get("name") or customer.get("plate", "Customer")
        plate = customer.get("plate", "")
        email = customer.get("email", "")
        pts   = customer.get("points", 0)
        today = datetime.now().strftime("%Y-%m-%d %H:%M")

        # Build session rows
        rows_html = ""
        total_fee = 0.0
        for s in sessions:
            fee  = s.get("fee", 0) or 0
            total_fee += fee
            rows_html += f"""
            <tr>
              <td style="padding:8px;border-bottom:1px solid #333;">{s.get('entry_time','')}</td>
              <td style="padding:8px;border-bottom:1px solid #333;">{s.get('exit_time','')}</td>
              <td style="padding:8px;border-bottom:1px solid #333;">
                  F{s.get('floor','')} / S{s.get('slot','')}</td>
              <td style="padding:8px;border-bottom:1px solid #333;color:#f59e0b;">
                  {fee:.2f} EGP</td>
            </tr>"""

        body = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;background:#111827;color:#f9fafb;
                    padding:30px;max-width:600px;margin:auto;border-radius:10px;">
          <h1 style="color:#3b82f6;">ðŸ…¿ï¸ Smart Parking Invoice</h1>
          <p style="color:#9ca3af;">Generated: {today}</p>
          <hr style="border-color:#374151;"/>
          <h3>Customer: {name} &nbsp;|&nbsp; Plate: <code>{plate}</code></h3>
          <p>Loyalty Points: <strong style="color:#f59e0b;">{pts} pts</strong></p>
          <table width="100%" style="border-collapse:collapse;margin-top:15px;">
            <thead>
              <tr style="background:#1f2937;color:#d1d5db;">
                <th style="padding:10px;text-align:left;">Entry</th>
                <th style="padding:10px;text-align:left;">Exit</th>
                <th style="padding:10px;text-align:left;">Location</th>
                <th style="padding:10px;text-align:left;">Fee</th>
              </tr>
            </thead>
            <tbody>{rows_html}</tbody>
          </table>
          <div style="margin-top:20px;padding:15px;background:#1f2937;border-radius:8px;">
            <h2 style="color:#10b981;margin:0;">Total: {total_fee:.2f} EGP</h2>
          </div>
          <p style="color:#6b7280;font-size:12px;margin-top:20px;">
            Thank you for using Smart Parking! This is an automated invoice.</p>
        </div>"""

        return self.send(email, f"Smart Parking Invoice — {plate}", body)


# ══════════════════════════════════════════════════════════════════════════════
#   BACKGROUND WORKER POOL
#   Serializes all slow I/O tasks (WhatsApp, Telegram, PDF, JSON logging)
#   through a persistent queue so the Tkinter main thread NEVER blocks.
# ══════════════════════════════════════════════════════════════════════════════

import queue as _queue
import threading as _threading
import traceback as _traceback

class BackgroundWorkerPool:
    """
    A thread-safe background task queue.
    All slow operations (network calls, file writes, PDF generation) 
    must be submitted here instead of running on the main thread.
    
    Usage:
        pool = BackgroundWorkerPool(num_workers=3)
        pool.submit(my_func, arg1, arg2)
        pool.submit(lambda: notifier.send("Hello"))
    """

    def __init__(self, num_workers: int = 3):
        self._task_queue = _queue.Queue()
        self._workers = []
        self._running = True
        for i in range(num_workers):
            t = _threading.Thread(
                target=self._worker_loop,
                daemon=True,
                name=f"BGWorker-{i+1}"
            )
            t.start()
            self._workers.append(t)
        print(f"[BackgroundWorkerPool] Started {num_workers} worker threads.")

    def submit(self, fn, *args, **kwargs):
        """Submit a callable to be executed in the background."""
        if self._running:
            self._task_queue.put((fn, args, kwargs))

    def submit_with_retry(self, fn, retries: int = 3, delay: float = 2.0, *args, **kwargs):
        """Submit a callable with automatic retry on failure."""
        def _retry_wrapper():
            import time
            for attempt in range(1, retries + 1):
                try:
                    fn(*args, **kwargs)
                    return  # Success
                except Exception as e:
                    print(f"[BGWorker] Attempt {attempt}/{retries} failed for {fn.__name__}: {e}")
                    if attempt < retries:
                        time.sleep(delay * attempt)  # Exponential backoff
            print(f"[BGWorker] All {retries} retries exhausted for {fn.__name__}.")
        self._task_queue.put((_retry_wrapper, (), {}))

    def _worker_loop(self):
        """Internal loop that processes tasks from the queue."""
        while self._running:
            try:
                fn, args, kwargs = self._task_queue.get(timeout=1.0)
                try:
                    fn(*args, **kwargs)
                except Exception as e:
                    print(f"[BGWorker] Task failed: {e}")
                    _traceback.print_exc()
                finally:
                    self._task_queue.task_done()
            except _queue.Empty:
                continue

    def stop(self, wait: bool = False):
        """Stop the pool. If wait=True, drain remaining tasks first."""
        if wait:
            self._task_queue.join()
        self._running = False

    @property
    def pending_count(self) -> int:
        """Return the number of tasks currently waiting in the queue."""
        return self._task_queue.qsize()


# Global singleton pool — import and use from anywhere in the app
# Example: from services import bg_pool; bg_pool.submit(my_fn, arg1)
bg_pool = BackgroundWorkerPool(num_workers=3)
