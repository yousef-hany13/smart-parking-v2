"""
camera_test.py — ESP32-CAM Simulator
======================================
يحاكي هذا السكريبت ارسال صورة لوحة سيارة من الكاميرا للسيرفر.
يساعدك في معرفة هل السيرفر جاهز لاستقبال الصور من الكاميرا ام لا.

الاستخدام:
    python camera_test.py
"""

import sys, io, os, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

SERVER_IP  = "172.20.10.5"
SERVER_PORT = 5002
ENTRY_URL = f"http://{SERVER_IP}:{SERVER_PORT}/upload_entry"
EXIT_URL  = f"http://{SERVER_IP}:{SERVER_PORT}/upload_exit"

print("="*55)
print("  ESP32-CAM Simulator - Camera Connection Test")
print("="*55)

# -- Step 1: Check if server is reachable
import urllib.request, urllib.error
print("\n[1] Checking server connectivity...")
for url, label in [(ENTRY_URL, "ENTRY"), (EXIT_URL, "EXIT")]:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode()
            print(f"  [OK] {label} endpoint reachable -> {body[:60]}")
    except urllib.error.URLError as e:
        print(f"  [FAIL] {label} endpoint NOT reachable: {e.reason}")
        print(f"         Make sure main.py is running first!")
    except Exception as e:
        print(f"  [FAIL] {label} error: {e}")

# -- Step 2: Create a test image with plate text
print("\n[2] Creating a test plate image...")
try:
    import cv2
    import numpy as np

    # Create a fake license plate image
    img = np.ones((120, 300, 3), dtype=np.uint8) * 255  # White background
    cv2.rectangle(img, (5, 5), (295, 115), (0, 0, 0), 3)  # Border
    cv2.putText(img, "ABC-123", (30, 80), cv2.FONT_HERSHEY_SIMPLEX, 2.5, (0, 0, 0), 4)
    test_image_path = "test_plate.jpg"
    cv2.imwrite(test_image_path, img)
    print(f"  [OK] Test plate image created: {test_image_path}")
    cv2.destroyAllWindows()
except ImportError:
    print("  [WARN] opencv not installed. Using a blank image instead.")
    test_image_path = None
except Exception as e:
    print(f"  [FAIL] Image creation error: {e}")
    test_image_path = None

# -- Step 3: Send test image to entry endpoint
print("\n[3] Sending test image to /upload_entry...")
try:
    import requests

    if test_image_path and os.path.exists(test_image_path):
        with open(test_image_path, 'rb') as f:
            files = {'image': ('test_plate.jpg', f, 'image/jpeg')}
            resp = requests.post(ENTRY_URL, files=files, timeout=10)
            print(f"  [OK] Server responded: HTTP {resp.status_code}")
            print(f"       Response: {resp.text[:200]}")
            data = resp.json()
            if data.get("open_gate"):
                print("  [OK] GATE COMMAND SENT! The entry gate WOULD open now.")
            elif data.get("plate"):
                print(f"  [INFO] Plate detected: {data['plate']} but gate not opened ({data.get('message', '')})")
            else:
                print(f"  [INFO] No plate found in test image (this is normal for a fake image)")
    else:
        print("  [SKIP] No test image available to send")

except ImportError:
    print("  [WARN] 'requests' library not installed. Run: pip install requests")
except Exception as e:
    print(f"  [FAIL] Send error: {e}")

# -- Step 4: Check JSON log for recent activity
print("\n[4] Checking parking_events.json for camera activity...")
import json
log_file = "parking_events.json"
if os.path.exists(log_file):
    try:
        with open(log_file, 'r') as f:
            events = json.load(f)
        print(f"  [OK] Log file found with {len(events)} total events")
        # Show last 3 events
        recent = events[-3:] if len(events) >= 3 else events
        for ev in reversed(recent):
            print(f"       -> [{ev['action']}] Plate: {ev['plate']} at {ev['timestamp']}")
    except Exception as e:
        print(f"  [FAIL] Could not read log: {e}")
else:
    print("  [WARN] parking_events.json not found yet.")
    print("         It will be created after the first camera reads a plate successfully.")

print("\n" + "="*55)
print("  Camera Test Complete")
print("="*55)
print("""
HOW TO VERIFY CAMERAS ARE WORKING:
  1. Run main.py first in a separate terminal.
  2. Power on your ESP32-CAM cameras.
  3. Open Arduino IDE -> Serial Monitor (115200 baud).
  4. You should see:
       WiFi connected.
       IP Address: 172.20.10.xx
       Sending image to Python Server...
       HTTP Response code: 200
  5. Watch the main.py terminal for:
       [ESP32-CAM Entry] Detected plate: ABC-123
  6. The gate servo will move when a valid plate is detected!
""")

# Cleanup
if test_image_path and os.path.exists(test_image_path):
    os.remove(test_image_path)
