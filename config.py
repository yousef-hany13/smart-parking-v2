##########
# NUM_FLOORS, colors, VIP_PLATES, paths####


"""
==============================================
  Smart Parking System — config.py
  All constants, colors, and settings
  in one place. Change here → affects all.
==============================================
"""

# ── Optional library availability flags ───────────────────────────────────────
# Each flag is True only if the library is installed.
# The rest of the project reads these flags before using the library.

try:
    import serial                           # pip install pyserial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

try:
    import paho.mqtt.client                 # pip install paho-mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False

try:
    import numpy                            # pip install numpy scikit-learn
    from sklearn.linear_model import LinearRegression
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False

try:
    from flask import Flask                 # pip install flask flask-socketio
    from flask_socketio import SocketIO
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4  # pip install reportlab
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    import openpyxl                         # pip install openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    from twilio.rest import Client          # pip install twilio
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False

try:
    import qrcode                           # pip install qrcode[pil]
    import cv2                              # pip install opencv-python
    import pyzbar                           # pip install pyzbar
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False


# ── Building layout ────────────────────────────────────────────────────────────

NUM_FLOORS = 1          # total number of parking floors
NUM_SLOTS  = 6          # slots per floor  →  total capacity = 6

FLOOR_NAMES = {
    1: "Ground Floor",
}

FLOOR_COLORS = {        # accent color shown next to each floor label in the GUI
    1: "#2563eb",       # blue
}


# ── VIP & sample plates ────────────────────────────────────────────────────────

VIP_PLATES = ["VIP-001", "VIP-002", "VIP-003"]

# Used by scenarios and the random-entry button when no plate is typed
SAMPLE_PLATES = [
    "ABC-123", "XYZ-789", "QQR-456", "MNO-222",
    "TTT-333", "KKK-987", "LLL-654", "PPP-111",
    "VIP-001", "VIP-002", "DDD-555", "EEE-666",
    "FFF-777", "GGG-888", "HHH-999", "ABC-123", "XYZ-789", "QQR-456", "MNO-222",
    "TTT-333", "KKK-987", "LLL-654", "PPP-111",
    "VIP-001", "VIP-002", "DDD-555", "EEE-666",
    "FFF-777", "GGG-888", "HHH-999", "ABC-123", "XYZ-789", "QQR-456", "MNO-222",
    "TTT-333", "KKK-987", "LLL-654", "PPP-111",
    "VIP-001", "VIP-002", "DDD-555", "EEE-666",
    "FFF-777", "GGG-888", "HHH-999","ABC-123", "XYZ-789", "QQR-456", "MNO-222",
    "TTT-333", "KKK-987", "LLL-654", "PPP-111",
    "VIP-001", "VIP-002", "DDD-555", "EEE-666",
    "FFF-777", "GGG-888", "HHH-999",
]


# ── GUI color palette (dark theme) ─────────────────────────────────────────────
# All tkinter widgets read from this dict so colors are changed in one place.

DARK_THEME = {
    "bg":       "#0B1120",   # deep midnight
    "bg2":      "#151E33",   # slate navy
    "bg3":      "#1E293B",   # lighter navy
    "border":   "#334155",   # subtle border
    "text":     "#F8FAFC",   # white slate
    "text2":    "#94A3B8",   # muted slate
    "text3":    "#64748B",   # darker slate
    "free_bg":  "#064E3B", "free_bd":  "#10B981", "free_fg":  "#34D399",
    "occ_bg":   "#1E3A8A", "occ_bd":   "#3B82F6", "occ_fg":   "#93C5FD",
    "res_bg":   "#78350F", "res_bd":   "#F59E0B", "res_fg":   "#FCD34D",
    "vip_bg":   "#4C1D95", "vip_bd":   "#A855F7", "vip_fg":   "#D8B4FE",
    "success":  "#22C55E", "danger":   "#EF4444", "warning":  "#F59E0B", "info": "#0EA5E9",
    "mono":     "Consolas", "sans":     "Inter",
}

LIGHT_THEME = {
    "bg":       "#F1F5F9",   # soft slate (off-white)
    "bg2":      "#F8FAFC",   # very light surface
    "bg3":      "#E2E8F0",   # light gray-blue
    "border":   "#CBD5E1",   # soft border
    "text":     "#1E293B",   # dark slate (less harsh than black)
    "text2":    "#475569",   # medium slate
    "text3":    "#64748B",   # muted slate
    "free_bg":  "#DCFCE7", "free_bd":  "#22C55E", "free_fg":  "#166534",
    "occ_bg":   "#DBEAFE", "occ_bd":   "#3B82F6", "occ_fg":   "#1E40AF",
    "res_bg":   "#FEF3C7", "res_bd":   "#F59E0B", "res_fg":   "#92400E",
    "vip_bg":   "#F3E8FF", "vip_bd":   "#A855F7", "vip_fg":   "#6B21A8",
    "success":  "#15803D", "danger":   "#B91C1C", "warning":  "#B45309", "info": "#0369A1",
    "mono":     "Consolas", "sans":     "Inter",
}

C = DARK_THEME.copy()

def switch_theme(theme_name="dark"):
    global C
    if theme_name == "light":
        C.update(LIGHT_THEME)
    else:
        C.update(DARK_THEME)


# ── Heatmap color ramp ─────────────────────────────────────────────────────────
# 10 stops: index 0 = coldest (0 visits), index 9 = hottest (max visits)

HEAT_RAMP = [
    "#0f1117",   # 0  — cold (no usage)
    "#0d2137",   # 1
    "#0d3460",   # 2
    "#0a4a8a",   # 3
    "#1a6fb5",   # 4
    "#2d9cdb",   # 5
    "#f59e0b",   # 6  — warm
    "#ef4444",   # 7
    "#dc2626",   # 8
    "#991b1b",   # 9  — hot (highest usage)
]


# ── Persistent storage ─────────────────────────────────────────────────────────

DB_PATH = "parking_data.db"     # SQLite file created next to main.py


# ── Serial / Arduino settings ──────────────────────────────────────────────────
# Change SERIAL_PORT to match your OS:
#   Windows → "COM3", "COM4", ...
#   Linux   → "/dev/ttyUSB0", "/dev/ttyACM0"
#   macOS   → "/dev/cu.usbmodem..."

SERIAL_PORT = "COM3"
SERIAL_BAUD = 9600
ENABLE_SERIAL = False  # Set to True only if you connect a physical Arduino via USB (e.g. COM3)

# ── Camera IPs ───────────────────────────────────────────────────────────────
# Set to None to disable local webcams and use ESP32-CAM Push method (Port 5002)
CAMERA_ENTRY_URL = None
CAMERA_EXIT_URL  = None


# ── MQTT / ESP32 settings ──────────────────────────────────────────────────────

MQTT_BROKER = "broker.hivemq.com"   # public broker for testing
MQTT_PORT   = 1883
MQTT_TOPIC  = "smart_parking/slots"


# ── Telegram bot ───────────────────────────────────────────────────────────────
# Leave empty strings to disable notifications.
# To enable: create a bot via @BotFather, get the token and your chat ID.

TELEGRAM_TOKEN = ""     # e.g. "123456:ABC-DEF..."
TELEGRAM_CHAT  = ""     # e.g. "987654321"


# ── Web dashboard ──────────────────────────────────────────────────────────────

WEB_PORT = 5002         # open http://localhost:5002 in your browser


# ── Billing defaults ───────────────────────────────────────────────────────────
# These are the starting values; the Settings tab can override them at runtime.

BILLING_FEE_PER_HOUR = 5.0    # EGP per hour
BILLING_VIP_DISCOUNT = 0.20   # 20% off for VIP plates


# ── WhatsApp settings ─────────────────────────────────────────────────────────
# Choose between "twilio" (requires account/payment), "callmebot" (free), or "pywhatkit" (free).
WHATSAPP_SERVICE = "wwebjs"  

# Twilio Settings (Paid/Trial)
TWILIO_SID   = ""                        # Account SID from Twilio Console
TWILIO_TOKEN = ""                        # Auth Token
TWILIO_FROM  = "whatsapp:+14155238886"   # Twilio Sandbox number (default)
TWILIO_TO    = ""                        # Your WhatsApp number e.g. whatsapp:+20XXXXXXXXXX

# CallMeBot Settings (Free)
# Instructions: Send "I allow callmebot to send me messages" to +34 621 07 30 13 to get your API Key.
CALLMEBOT_PHONE  = ""                    # Your phone number with country code, e.g. +20123456789
CALLMEBOT_APIKEY = ""                    # The API Key received from the bot


# ── QR Code settings ──────────────────────────────────────────────────────────

QR_SAVE_DIR    = "receipts/qr"   # directory to save generated QR PNGs
QR_CAMERA_IDX  = 0               # OpenCV camera device index


# ── Payment Gateway Settings ──────────────────────────────────────────────────
FAWRY_MERCHANT_CODE = ""   # from Fawry developer portal
FAWRY_SECURITY_KEY  = ""   # SHA-256 hash key
VODAFONE_API_KEY    = ""
VODAFONE_MERCHANT   = ""
PAYMENT_SANDBOX     = True  # False in production


# ── EV Charging Settings ──────────────────────────────────────────────────────
EV_DEFAULT_PRICE_AC    = 3.50  # EGP per kWh for AC_7kW
EV_DEFAULT_PRICE_DC50  = 4.00  # EGP per kWh for DC_50kW
EV_DEFAULT_PRICE_DC150 = 4.50  # EGP per kWh for DC_150kW


# ── B2B Settings ──────────────────────────────────────────────────────────────
B2B_VAT_RATE = 0.14            # 14% VAT


# ── Mobile API Settings ───────────────────────────────────────────────────────
API_SERVER_PORT = 8000
API_JWT_SECRET  = "super-secret-jwt-key-change-in-prod"


# ── Reporting Settings ────────────────────────────────────────────────────────
REPORTS_DIR             = "reports"
REPORT_SCHEDULE_WEEKLY  = "23:55"
REPORT_SCHEDULE_MONTHLY = "23:55"


# ── QR Gate Control ───────────────────────────────────────────────────────────
# If True, a car can only enter if it has a confirmed booking in the system.
# Can be toggled at runtime from the Settings tab.
REQUIRE_QR_ENTRY = False


# ── Email / SMTP Settings (free via Gmail) ────────────────────────────────────
# To enable: use your Gmail address + an App Password (not your main password).
# Instructions: Google Account → Security → 2-Step Verification → App Passwords
# Leave empty to disable email sending.
EMAIL_SENDER    = ""          # e.g. "yourparking@gmail.com"
EMAIL_PASSWORD  = ""          # Gmail App Password (16-char)
EMAIL_SMTP_HOST = "smtp.gmail.com"
EMAIL_SMTP_PORT = 587         # TLS port

# ── ALPR Camera Settings ──────────────────────────────────────────────────────
# Set to None to disable local webcams and use ESP32-CAM Push method (Port 8000)
CAMERA_ENTRY_URL = None
CAMERA_EXIT_URL  = None

# ── API Gateway Settings ──────────────────────────────────────────────────────
USE_API_GATEWAY = True
