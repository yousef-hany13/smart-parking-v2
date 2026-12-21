"""
system_test.py — Smart Parking System Full Integration Test
===========================================================
يقوم هذا السكريبت باختبار جميع مكونات النظام خطوة بخطوة:
  1. الاتصال بقاعدة البيانات
  2. تسجيل دخول سيارة (Entry)
  3. التحقق من وجود جلسة مفتوحة
  4. تسجيل خروج السيارة وحساب الفاتورة (Exit)
  5. اختبار API السيرفر (upload_entry / upload_exit)
  6. اختبار نظام الـ MQTT
  7. اختبار نظام الـ Serial (Arduino)
  8. ملخص شامل بالنتائج

الاستخدام:
    python system_test.py
"""

import sys
import os
import time
import json
import traceback
from datetime import datetime

# ── Colors for terminal output ──────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
BLUE   = "\033[94m"
CYAN   = "\033[96m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

def ok(msg):   print(f"  [PASS] {msg}")
def fail(msg): print(f"  [FAIL] {msg}")
def warn(msg): print(f"  [WARN] {msg}")
def info(msg): print(f"  [INFO] {msg}")
def header(msg): print(f"\n{'='*60}\n  {msg}\n{'='*60}")


results = []  # (test_name, passed, detail)

def record(name, passed, detail=""):
    results.append((name, passed, detail))

# ──────────────────────────────────────────────────────────────
# TEST 1 — Database connection
# ──────────────────────────────────────────────────────────────
header("TEST 1: Database Connection")
try:
    from database import ParkingDB
    db = ParkingDB()
    db.ensure_tables()
    stats = db.get_stats()
    ok(f"Database connected. Total entries: {stats['total_entries']}, exits: {stats['total_exits']}")
    record("Database Connection", True, f"entries={stats['total_entries']}")
except Exception as e:
    fail(f"Database error: {e}")
    record("Database Connection", False, str(e))
    print(f"{RED}Cannot continue without DB. Exiting.{RESET}")
    sys.exit(1)

# ──────────────────────────────────────────────────────────────
# TEST 2 — Config & constants
# ──────────────────────────────────────────────────────────────
header("TEST 2: Config & Constants")
try:
    from config import (
        NUM_FLOORS, NUM_SLOTS, SERIAL_PORT, SERIAL_BAUD,
        MQTT_BROKER, MQTT_PORT, SERIAL_AVAILABLE, MQTT_AVAILABLE,
        FLASK_AVAILABLE, QR_AVAILABLE, WEB_PORT
    )
    ok(f"Config loaded. Layout: {NUM_FLOORS} floor(s), {NUM_SLOTS} slots each.")
    info(f"Serial: {'Available (' + SERIAL_PORT + ')' if SERIAL_AVAILABLE else 'NOT installed (pyserial missing)'}")
    info(f"MQTT  : {'Available (broker=' + MQTT_BROKER + ')' if MQTT_AVAILABLE else 'NOT installed (paho-mqtt missing)'}")
    info(f"Flask : {'Available (port=' + str(WEB_PORT) + ')' if FLASK_AVAILABLE else 'NOT installed'}")
    info(f"QR    : {'Available' if QR_AVAILABLE else 'NOT installed (qrcode/opencv/pyzbar missing)'}")
    record("Config & Constants", True)
except Exception as e:
    fail(f"Config error: {e}")
    record("Config & Constants", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 3 — Entry: Log a test vehicle
# ──────────────────────────────────────────────────────────────
header("TEST 3: Vehicle Entry (تسجيل دخول)")
TEST_PLATE = "TEST-999"
try:
    # Clean up any leftover session from previous test
    existing = db.get_open_session(TEST_PLATE)
    if existing:
        db.log_exit_with_fee(TEST_PLATE, 0.0)
        warn(f"Cleaned up leftover session for {TEST_PLATE}")

    # Register customer if needed
    if not db.get_customer(TEST_PLATE):
        db.register_customer(TEST_PLATE, "Test Customer", "0100000000")

    # Find a free slot using ai_route
    from core import ai_route
    building_state = db.get_building_state()
    result = ai_route(building_state, TEST_PLATE, 1)
    if result:
        floor, slot = result
        session_id = db.log_entry(TEST_PLATE, floor, slot, is_vip=0, vtype="car")
        db.increment_heatmap(floor, slot)
        ok(f"Entry logged → Plate={TEST_PLATE}, Floor={floor}, Slot={slot}, SessionID={session_id}")
        record("Vehicle Entry", True, f"F{floor}S{slot}")
    else:
        fail("No available slots — ai_route returned None")
        record("Vehicle Entry", False, "No slots available")
except Exception as e:
    fail(f"Entry error: {e}")
    traceback.print_exc()
    record("Vehicle Entry", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 4 — Verify open session exists
# ──────────────────────────────────────────────────────────────
header("TEST 4: Session Verification (التحقق من الجلسة)")
try:
    sess = db.get_open_session(TEST_PLATE)
    if sess:
        ok(f"Open session found: Plate={sess['plate']}, Floor={sess['floor']}, Slot={sess['slot']}, Entry={sess['entry_time']}")
        record("Session Verification", True)
    else:
        fail(f"No open session found for {TEST_PLATE}")
        record("Session Verification", False, "Session not found")
except Exception as e:
    fail(f"Session check error: {e}")
    record("Session Verification", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 5 — Dynamic pricing engine
# ──────────────────────────────────────────────────────────────
header("TEST 5: Dynamic Pricing Engine (حساب الأسعار)")
try:
    from pricing_engine import DynamicPricingEngine
    engine = DynamicPricingEngine()
    entry_t = "2026-06-15 08:00:00"
    exit_t  = "2026-06-15 10:30:00"
    result = engine.calculate_dynamic_fee(entry_t, exit_t, TEST_PLATE, False, db, occupancy_pct=50)
    fee = result["final_fee"]
    dur = result["duration_m"]
    ok(f"Fee calculated: {fee:.2f} EGP for {dur} minutes (tier={result['tier']})")
    record("Dynamic Pricing", True, f"{fee:.2f} EGP / {dur} min")
except Exception as e:
    fail(f"Pricing error: {e}")
    record("Dynamic Pricing", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 6 — Vehicle Exit + Billing
# ──────────────────────────────────────────────────────────────
header("TEST 6: Vehicle Exit + Billing (تسجيل خروج وفاتورة)")
try:
    time.sleep(1)  # simulate 1 second parked
    open_sess = db.get_open_session(TEST_PLATE)
    if open_sess:
        exit_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.log_exit_with_fee(TEST_PLATE, 0.5, exit_t)
        ok(f"Exit logged for {TEST_PLATE} at {exit_t} with fee 0.5 EGP")
        # Verify session is now closed
        still_open = db.get_open_session(TEST_PLATE)
        if still_open:
            fail("Session still open after exit!")
            record("Vehicle Exit", False, "Session not closed")
        else:
            ok("Session correctly closed after exit ✓")
            record("Vehicle Exit", True, "Fee=0.5 EGP")
    else:
        fail("No open session found to exit!")
        record("Vehicle Exit", False, "No session")
except Exception as e:
    fail(f"Exit error: {e}")
    traceback.print_exc()
    record("Vehicle Exit", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 7 — API Server reachability
# ──────────────────────────────────────────────────────────────
header("TEST 7: API Server Connectivity (اتصال بالسيرفر)")
try:
    import socket as sock_module
    import urllib.request

    # Detect local IP
    s = sock_module.socket(sock_module.AF_INET, sock_module.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80)); local_ip = s.getsockname()[0]; s.close()
    info(f"Local IP detected: {local_ip}")

    # Test upload_entry endpoint
    entry_url = f"http://172.20.10.5:{WEB_PORT}/upload_entry"
    exit_url  = f"http://172.20.10.5:{WEB_PORT}/upload_exit"
    
    for url, label in [(entry_url, "Entry"), (exit_url, "Exit")]:
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                body = resp.read().decode()
                ok(f"/{label.lower()} endpoint reachable → {resp.status} {body[:80]}")
                record(f"API {label} Endpoint", True, f"HTTP {resp.status}")
        except Exception as api_err:
            if "172.20.10.5" in str(api_err) or "Connection refused" in str(api_err) or "timed out" in str(api_err):
                warn(f"/{label.lower()} not reachable at 172.20.10.5 — is main.py running?")
                record(f"API {label} Endpoint", False, f"Not reachable: {api_err}")
            else:
                fail(f"/{label.lower()} error: {api_err}")
                record(f"API {label} Endpoint", False, str(api_err))

except Exception as e:
    fail(f"API server check error: {e}")
    record("API Server", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 8 — Serial / Arduino
# ──────────────────────────────────────────────────────────────
header("TEST 8: Serial / Arduino Connection")
try:
    if not SERIAL_AVAILABLE:
        warn("pyserial not installed — skipping Serial test. Run: pip install pyserial")
        record("Serial Arduino", False, "pyserial not installed")
    else:
        import serial as _serial
        try:
            ser = _serial.Serial(SERIAL_PORT, SERIAL_BAUD, timeout=1)
            if ser.is_open:
                ok(f"Serial port {SERIAL_PORT} opened at {SERIAL_BAUD} baud ✓")
                ser.write(b"GATE_TEST\n")
                time.sleep(0.5)
                resp_bytes = ser.read_all()
                if resp_bytes:
                    ok(f"Arduino responded: {resp_bytes.decode('utf-8', errors='ignore').strip()}")
                else:
                    warn("No response from Arduino (port open but no data — might be normal if no serial message is sent)")
                ser.close()
                record("Serial Arduino", True, f"{SERIAL_PORT}")
        except Exception as ser_e:
            if "PermissionError" in str(type(ser_e)):
                fail(f"Port {SERIAL_PORT} is in use by another program")
            elif "FileNotFoundError" in str(type(ser_e)) or "could not open port" in str(ser_e).lower():
                warn(f"Port {SERIAL_PORT} not found — is Arduino connected?")
            else:
                fail(f"Serial error: {ser_e}")
            record("Serial Arduino", False, str(ser_e))
except Exception as e:
    fail(f"Serial test error: {e}")
    record("Serial Arduino", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 9 — MQTT
# ──────────────────────────────────────────────────────────────
header("TEST 9: MQTT Broker Connection")
try:
    if not MQTT_AVAILABLE:
        warn("paho-mqtt not installed — skipping MQTT test. Run: pip install paho-mqtt")
        record("MQTT Broker", False, "paho-mqtt not installed")
    else:
        import paho.mqtt.client as mqtt
        connected_flag = [False]
        def on_connect(client, userdata, flags, rc, properties=None):
            connected_flag[0] = (rc == 0)

        # Support both paho v1.x and v2.x
        try:
            client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION1,
                client_id=f"test_client_{int(time.time())}"
            )
        except AttributeError:
            client = mqtt.Client(client_id=f"test_client_{int(time.time())}")

        client.on_connect = on_connect
        client.connect_async(MQTT_BROKER, MQTT_PORT, keepalive=5)
        client.loop_start()
        time.sleep(3)
        client.loop_stop()
        client.disconnect()

        if connected_flag[0]:
            ok(f"MQTT connected to {MQTT_BROKER}:{MQTT_PORT} ✓")
            record("MQTT Broker", True, MQTT_BROKER)
        else:
            warn(f"MQTT could not connect to {MQTT_BROKER}:{MQTT_PORT} — check internet/broker")
            record("MQTT Broker", False, "Connection timeout")
except Exception as e:
    fail(f"MQTT test error: {e}")
    record("MQTT Broker", False, str(e))

# ──────────────────────────────────────────────────────────────
# TEST 10 — parking_events.json (JSON log)
# ──────────────────────────────────────────────────────────────
header("TEST 10: JSON Event Log (ملف السجلات)")
try:
    log_file = "parking_events.json"
    if os.path.exists(log_file):
        with open(log_file, "r") as f:
            events = json.load(f)
        ok(f"parking_events.json found — {len(events)} event(s) logged")
        if events:
            latest = events[-1]
            info(f"Latest event: {latest}")
        record("JSON Event Log", True, f"{len(events)} events")
    else:
        warn("parking_events.json not found yet — will be created when first camera reads a plate")
        record("JSON Event Log", False, "File not yet created")
except Exception as e:
    fail(f"JSON log error: {e}")
    record("JSON Event Log", False, str(e))

# ──────────────────────────────────────────────────────────────
# SUMMARY
# ──────────────────────────────────────────────────────────────
header("FINAL TEST SUMMARY")
passed = sum(1 for _, p, _ in results if p)
total  = len(results)

for name, p, detail in results:
    status = f"{GREEN}✅ PASS{RESET}" if p else f"{RED}❌ FAIL{RESET}"
    detail_str = f"  ({detail})" if detail else ""
    print(f"  {status}  {name}{detail_str}")

print(f"\n{BOLD}Result: {passed}/{total} tests passed{RESET}")
if passed == total:
    print(f"{GREEN}{BOLD}🎉 All tests passed! System is fully operational.{RESET}")
elif passed >= total - 2:
    print(f"{YELLOW}{BOLD}⚠️  Most tests passed. Check the failed items above.{RESET}")
else:
    print(f"{RED}{BOLD}❌ Multiple failures detected. Review the errors above.{RESET}")
