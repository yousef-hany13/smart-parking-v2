"""
api_server.py
Standalone module for mobile REST API on port 5001.
Event-driven architecture — broadcasts WebSocket events instead of
direct GUI calls. All clients (GUI, Web, Mobile) react to events.
"""
from flask import Flask, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import threading
from flask_socketio import SocketIO, emit
import logging

# Configure debug logging for ESP32 camera interactions
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('api_server')

try:
    from flask_jwt_extended import JWTManager, create_access_token, jwt_required
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

# Temporary in-memory state for valet service demo
VALET_STATUS = {}
    
try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address
    LIMITER_AVAILABLE = True
except ImportError:
    LIMITER_AVAILABLE = False

from database import ParkingDB
from config import API_SERVER_PORT, API_JWT_SECRET, NUM_FLOORS, NUM_SLOTS, DB_PATH, VIP_PLATES, REQUIRE_QR_ENTRY
from pricing_engine import DynamicPricingEngine
from services.lpr_service import LPRScanner

app = Flask(__name__)
# 🤫 Silence verbose logs
logging.getLogger('werkzeug').setLevel(logging.ERROR)
logging.getLogger('apscheduler').setLevel(logging.WARNING)
app.config["JWT_SECRET_KEY"] = API_JWT_SECRET
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = False  # tokens don't expire (simplify dev)

# --- SocketIO ---
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# ── CORS: allow all origins (web app + mobile app + Flutter) ──────────────────
@app.after_request
def add_cors_headers(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization,X-Requested-With')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS,PATCH')
    response.headers.add('Access-Control-Max-Age', '86400')  # cache preflight 24h
    return response

# ── Handle OPTIONS preflight for all routes ───────────────────────────────────
@app.route('/api/v1/<path:path>', methods=['OPTIONS'])
def handle_options(path):
    """Respond 200 to all CORS preflight requests."""
    return '', 200

if JWT_AVAILABLE:
    jwt = JWTManager(app)
else:
    def jwt_required():
        def decorator(fn):
            return fn
        return decorator
        
if LIMITER_AVAILABLE:
    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["200 per minute"]  # generous limit for dev
    )

# ── Health check (no auth required) ─────────────────────────────────────────
@app.route('/api/v1/health', methods=['GET'])
def health_check():
    """Simple liveness probe for web app and Flutter to verify connectivity."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
    except:
        ip = "localhost"
    return jsonify({
        "status": "ok",
        "service": "Smart Parking API",
        "version": "2.0",
        "server_ip": ip,
        "port": API_SERVER_PORT,
        "web_app_url": f"http://{ip}:5173",
        "api_base": f"http://{ip}:{API_SERVER_PORT}/api/v1",
        "docs": f"http://{ip}:{API_SERVER_PORT}/docs",
    })

# --- Documentation ---
@app.route('/')
def index():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
    except:
        ip = "localhost"
    return jsonify({
        "msg": "Smart Parking API is running",
        "docs": f"http://{ip}:{API_SERVER_PORT}/docs",
        "health": f"http://{ip}:{API_SERVER_PORT}/api/v1/health",
        "version": "2.0",
        "server_ip": ip,
        "web_app": f"http://{ip}:5173",
        "flutter_config": f"const API_BASE = 'http://{ip}:{API_SERVER_PORT}/api/v1';",
    })

@app.route('/docs')
def api_docs():
    html = """
    <html>
    <head>
        <title>Smart Parking API Docs</title>
        <style>
            body { font-family: sans-serif; background: #111; color: #eee; padding: 40px; }
            h1 { color: #3b82f6; }
            table { width: 100%; border-collapse: collapse; margin-top: 20px; background: #1e1e1e; }
            th, td { padding: 12px; text-align: left; border-bottom: 1px solid #333; }
            th { background: #3b82f6; color: white; }
            code { background: #333; padding: 2px 6px; border-radius: 4px; color: #facc15; }
            .method { font-weight: bold; color: #10b981; }
        </style>
    </head>
    <body>
        <h1>🚀 Smart Parking Mobile API v1</h1>
        <p>Base URL: <code id="base-url">http://localhost:8000</code></p>
        <script>
            document.getElementById('base-url').innerText = window.location.origin;
        </script>
        <table>
            <tr><th>Endpoint</th><th>Method</th><th>Description</th><th>Auth</th></tr>
            <tr><td><code>/api/v1/auth/login</code></td><td class="method">POST</td><td>Get access token (PIN: 1234)</td><td>No</td></tr>
            <tr><td><code>/api/v1/parking/status</code></td><td class="method">GET</td><td>Get current floor occupancy</td><td>No</td></tr>
            <tr><td><code>/api/v1/pricing/current</code></td><td class="method">GET</td><td>Real-time rates & occupancy %</td><td>No</td></tr>
            <tr><td><code>/api/v1/booking/create</code></td><td class="method">POST</td><td>Reserve a slot</td><td>Yes</td></tr>
            <tr><td><code>/api/v1/customer/profile</code></td><td class="method">GET</td><td>Loyalty points & visit history</td><td>Yes</td></tr>
            <tr><td><code>/api/v1/valet/request</code></td><td class="method">POST</td><td>Request valet retrieval</td><td>Yes</td></tr>
            <tr><td><code>/api/v1/gate/remote_open</code></td><td class="method">POST</td><td>Simulate gate trigger</td><td>Yes</td></tr>
        </table>
    </body>
    </html>
    """
    return html

db = ParkingDB()
engine = DynamicPricingEngine()
lpr_scanner = LPRScanner()
LAST_SEEN_PLATES = {}

def notify_occupancy_update(data):
    """Broadcast occupancy changes to all connected SocketIO clients."""
    socketio.emit('occupancy_update', data)

# ── Client-to-server relay events ──────────────────────────────────────────
# These allow GUI/Web/Mobile clients to emit events to the server,
# which then re-broadcasts them to ALL connected clients.
@socketio.on('broadcast_occupancy')
def handle_broadcast_occupancy(data):
    """Re-broadcast occupancy updates received from any client."""
    socketio.emit('occupancy_update', data)
    if data.get('event') == 'entry':
        socketio.emit('gate_trigger', {"gate": "entry", "action": "open"})
    elif data.get('event') == 'exit':
        socketio.emit('gate_trigger', {"gate": "exit", "action": "open"})

@socketio.on('broadcast_booking')
def handle_broadcast_booking(data):
    """Re-broadcast booking updates received from any client."""
    event = data.get('event', 'new_booking')
    socketio.emit(event, data)

@socketio.on('broadcast_alert')
def handle_broadcast_alert(data):
    """Re-broadcast desktop alerts received from any client."""
    socketio.emit('desktop_alert', data)

@app.route('/api/v1/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    pin = data.get('pin', '')
    if pin == '1234': # Simple PIN auth
        if JWT_AVAILABLE:
            access_token = create_access_token(identity='mobile_user')
            return jsonify(access_token=access_token)
        return jsonify(access_token="mock-token-no-jwt-installed")
    return jsonify({"msg": "Bad pin"}), 401

@app.route('/api/v1/auth/signup', methods=['POST'])
def signup():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    plate = data.get('plate', '')
    name = data.get('name', 'Web User')
    phone = data.get('phone', '')

    if not email or not password:
        return jsonify({"msg": "Email and password required"}), 400

    existing = db.get_web_user_by_email(email)
    if existing:
        return jsonify({"msg": "Email already registered"}), 400

    pwd_hash = generate_password_hash(password)
    db.create_web_user(email, pwd_hash, plate.upper(), name, phone)
    
    # Also register in customers table for consistency
    if plate:
        db.register_customer(plate.upper(), name, phone)
        db.update_customer_email(plate.upper(), email)

    return jsonify({"msg": "User created successfully"}), 201

@app.route('/api/v1/auth/web_login', methods=['POST'])
def web_login():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')

    user = db.get_web_user_by_email(email)
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"msg": "Invalid email or password"}), 401

    if JWT_AVAILABLE:
        # Use string email as identity to fix 'Subject must be a string'
        identity_str = email
        user_info = {"email": email, "plate": user['plate'], "name": user['name'], "phone": user.get('phone', '')}
        access_token = create_access_token(identity=identity_str)
        return jsonify(access_token=access_token, user=user_info)
    
    return jsonify({"msg": "JWT not available on server"}), 500

@app.route('/api/v1/auth/change_password', methods=['POST'])
@jwt_required()
def change_password():
    from flask_jwt_extended import get_jwt_identity
    current_user_email = get_jwt_identity()
    data = request.get_json() or {}
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    
    user = db.get_web_user_by_email(current_user_email)
    if not user or not check_password_hash(user['password'], old_password):
        return jsonify({"msg": "Invalid old password"}), 400
        
    db.update_web_user_password(current_user_email, generate_password_hash(new_password))
    return jsonify({"msg": "Password updated successfully"})

@app.route('/api/v1/customer/update', methods=['POST'])
@jwt_required()
def update_profile():
    from flask_jwt_extended import get_jwt_identity
    current_user_email = get_jwt_identity()
    data = request.get_json() or {}
    
    name = data.get('name')
    phone = data.get('phone')
    plate = data.get('plate')
    
    db.update_web_user(current_user_email, name, phone, plate)
    
    # Return updated user info
    updated_user = {"email": current_user_email, "name": name, "phone": phone, "plate": plate}
    return jsonify({"msg": "Profile updated", "user": updated_user})

@app.route('/api/v1/parking/status', methods=['GET'])
def parking_status():
    status = []
    building = db.get_building_state()
    for f, slots in building.items():
        occupied = {}
        reserved = []
        for s, info in slots.items():
            slot_key = str(s)  # JSON keys must be strings
            if info["status"] == "OCCUPIED":
                occupied[slot_key] = info.get("plate", "")
            elif info["status"] == "RESERVED":
                reserved.append(int(s) if str(s).isdigit() else s)
        status.append({
            "floor": f,
            "total_slots": len(slots),
            "occupied_slots": occupied,
            "reserved_slots": reserved
        })
    return jsonify(status)

@app.route('/api/v1/parking/floors', methods=['GET'])
def parking_floors():
    floors = []
    with db._lock:
        cur = db.conn.cursor()
        for f in range(1, NUM_FLOORS + 1):
            cur.execute("SELECT COUNT(*) FROM sessions WHERE floor=? AND exit_time IS NULL", (f,))
            occ = cur.fetchone()[0]
            free = NUM_SLOTS - occ
            floors.append({"floor": f, "free": free, "occupied": occ})
    return jsonify(floors)

@app.route('/api/v1/booking/create', methods=['POST'])
@jwt_required()
def create_booking():
    data = request.get_json() or {}
    try:
        plate = data['plate']
        arrive = data['arrive']
        depart = data['depart']
        floor_pref = data.get('floor_pref', 1)
        source     = data.get('source', 'Mobile') # Default to Mobile if not specified
        
        # Check availability at the requested arrival time
        building_at_time = db.get_building_state(for_datetime=arrive)
        
        # Allocate a real slot
        from core import ai_route
        result = ai_route(building_at_time, plate, floor_pref)
        
        if result:
            floor, slot = result
            bid = db.add_booking(plate, floor, slot, arrive, depart, True, source=source)
            
            # Real-time sync with all clients via SocketIO
            socketio.emit('new_booking', {
                "plate": plate, 
                "floor": floor, 
                "slot": slot, 
                "source": source
            })
            
            return jsonify({
                "booking_id": bid, 
                "status": "success", 
                "floor": floor, 
                "slot": slot,
                "msg": f"Slot S{slot} reserved for {arrive}"
            })
        else:
            return jsonify({"msg": "No slots available for the requested time"}), 400
    except KeyError as e:
        return jsonify({"msg": f"Missing field: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"msg": str(e)}), 500


@app.route('/api/v1/booking/list', methods=['GET'])
@jwt_required()
def list_bookings():
    plate = request.args.get('plate')
    with db._lock:
        cur = db.conn.cursor()
        if plate:
            cur.execute("SELECT * FROM bookings WHERE plate=?", (plate,))
        else:
            cur.execute("SELECT * FROM bookings ORDER BY id DESC LIMIT 50")
        return jsonify([dict(r) for r in cur.fetchall()])


@app.route('/api/v1/booking/cancel', methods=['POST'])
@jwt_required()
def cancel_booking():
    data = request.get_json() or {}
    bid = data.get('id')
    if not bid:
        return jsonify({"msg": "Booking ID is required"}), 400
        
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT * FROM bookings WHERE id=?", (bid,))
        row = cur.fetchone()
        if not row:
            return jsonify({"msg": "Booking not found"}), 404
            
        # Check 12-hour cancellation window
        from datetime import datetime
        try:
            # arrive_time is stored as full datetime: "YYYY-MM-DD HH:MM:SS" or "YYYY-MM-DD HH:MM"
            arrive_str = row['arrive_time']
            try:
                booking_dt = datetime.strptime(arrive_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                booking_dt = datetime.strptime(arrive_str, "%Y-%m-%d %H:%M")
            
            hours_until = (booking_dt - datetime.now()).total_seconds() / 3600
            
            if hours_until < 0:
                return jsonify({"msg": "Cannot cancel a booking that has already started or passed"}), 400
            
            if hours_until < 12:
                return jsonify({
                    "msg": f"Cannot cancel within 12 hours of booking. Your booking starts in {int(hours_until)}h {int((hours_until % 1) * 60)}m."
                }), 400
        except Exception as e:
            print(f"[API] Cancel check error: {e}")

        cur.execute("DELETE FROM bookings WHERE id=?", (bid,))
        db.conn.commit()
        
    # Real-time sync with all clients
    socketio.emit('cancel_booking', {"booking_id": bid})
        
    return jsonify({"status": "cancelled"})

@app.route('/api/v1/pricing/current', methods=['GET'])
def current_pricing():
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
        occ_count = cur.fetchone()[0]
        total = NUM_FLOORS * NUM_SLOTS
        
        # Cap occupied count to total capacity for display purposes
        display_occ = min(occ_count, total)
        pct = (display_occ / total) * 100 if total > 0 else 0
        tier = engine.get_current_tier(pct)
        
        return jsonify({
            "tier": tier["label"],
            "rate": tier["current_rate"],
            "occupancy_pct": round(pct, 1),
            "available_spots": max(0, total - display_occ),
            "total_spots": total,
            "emoji": tier["emoji"],
            "actual_occupied_db": occ_count # for debugging
        })

@app.route('/')
@app.route('/api/v1')
@app.route('/api/v1/')
def api_root_redirect():
    """Redirect API root to docs to avoid 404 confusion."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
    except: ip = "localhost"
    return jsonify({
        "msg": "Smart Parking API v2.0 is running",
        "docs": f"http://{ip}:{API_SERVER_PORT}/docs",
        "health": f"http://{ip}:{API_SERVER_PORT}/api/v1/health"
    })

@app.route('/api/v1/customer/register', methods=['POST'])
def register_customer():
    data = request.get_json() or {}
    plate = data.get('plate')
    name = data.get('name', 'Anonymous')
    phone = data.get('phone', '')
    email = data.get('email', '')
    is_vip = 1 if data.get('is_vip') else 0
    
    if not plate:
        return jsonify({"msg": "Plate is required"}), 400
        
    db.register_customer(plate.upper(), name, phone, email, is_vip)
    
    # WhatsApp Welcome for Registration
    from services import WhatsAppNotifier
    wa = WhatsAppNotifier()
    if wa.enabled and phone:
        wa_msg = f"Welcome to Smart Parking! 🅿️\nVehicle {plate.upper()} has been successfully registered. You can now use our facility anytime!"
        import threading
        threading.Thread(target=wa.send, args=(wa_msg, phone), daemon=True).start()

    return jsonify({"status": "registered", "plate": plate.upper()})


@app.route('/api/v1/customer/profile', methods=['GET'])
@jwt_required()
def customer_profile():
    plate = request.args.get('plate')
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT * FROM customers WHERE plate=?", (plate,))
        row = cur.fetchone()
        if not row:
            return jsonify({"msg": "Profile not found"}), 404
    return jsonify({
        "plate": plate,
        "name": row['name'] or "N/A",
        "visits": row['visit_count'] or 0,
        "points": row['points'] or 0,
        "is_vip": bool(row['is_vip']),
        "last_visit": row['last_visit'] or "Never"
    })

@app.route('/api/v1/valet/request', methods=['POST'])
@jwt_required()
def request_valet():
    data = request.get_json()
    rid = db.add_valet_record(data['plate'], "Mobile Request", "APP-KEY", data.get('notes', ''))
    return jsonify({"request_id": rid, "status": "parked"})

@app.route('/api/v1/valet/status', methods=['GET'])
@jwt_required()
def valet_status():
    plate = request.args.get('plate')
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT status FROM valet_records WHERE plate=? ORDER BY id DESC LIMIT 1", (plate,))
        row = cur.fetchone()
        if not row: return jsonify({"status": "none"})
    return jsonify({"status": row['status']})

@app.route('/api/v1/gate/remote_open', methods=['POST'])
@jwt_required()
def remote_open_gate():
    # Simulate gate opening for a specific plate
    data = request.get_json()
    plate = data.get('plate')
    return jsonify({"status": "gate_opening", "plate": plate, "msg": f"Welcome {plate}, Gate is opening!"})

@app.route('/api/v1/payment/initiate', methods=['POST'])
@jwt_required()
def initiate_payment():
    data = request.get_json() or {}
    plate = data.get('plate')
    amount = data.get('amount')
    method = data.get('method', 'visa') # 'visa', 'fawry', 'wallet'
    
    # In a real app, you'd call a payment gateway API here (e.g. Stripe, Paymob)
    # For now, we simulate a transaction reference
    import uuid
    ref = f"PAY-{uuid.uuid4().hex[:8].upper()}"
    
    return jsonify({
        "status": "pending",
        "payment_ref": ref,
        "amount": amount,
        "method": method,
        "msg": f"Please complete payment for {plate}"
    })

@app.route('/api/v1/payment/verify', methods=['POST'])
@jwt_required()
def verify_payment():
    data = request.get_json() or {}
    ref = data.get('payment_ref')
    # Simulate verification
    return jsonify({"status": "success", "msg": "Payment verified. Gate will open."})

@app.route('/api/v1/locations', methods=['GET'])
def list_locations():
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT * FROM parking_locations")
        locs = [dict(r) for r in cur.fetchall()]
    return jsonify(locs)

@app.route('/api/v1/stats', methods=['GET'])
def get_stats():
    """Real system statistics for the web dashboard analytics."""
    stats = db.get_stats()
    
    # Also get today's summary
    today_summary = db.get_daily_summary()
    
    # Weekly revenue for chart
    weekly = db.get_weekly_revenue()
    
    # Current occupancy
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
        current_occ = cur.fetchone()[0]
    
    total = NUM_FLOORS * NUM_SLOTS
    
    return jsonify({
        "total_entries":    stats["total_entries"],
        "total_exits":      stats["total_exits"],
        "avg_duration_min": stats["avg_duration"],
        "total_revenue":    stats["revenue"],
        "today_entries":    today_summary["entries"],
        "today_exits":      today_summary["exits"],
        "today_revenue":    today_summary["revenue"],
        "current_occupied": min(current_occ, total),
        "total_capacity":   total,
        "weekly_revenue":   weekly,
    })

@app.route('/api/v1/sessions', methods=['GET'])
@jwt_required()
def get_sessions():
    """Recent sessions list for analytics."""
    limit = int(request.args.get('limit', 50))
    sessions = db.get_recent_sessions(limit)
    return jsonify([dict(r) for r in sessions])

# ── Receipt serving ───────────────────────────────────────────────────────────

@app.route('/receipt/<plate>', methods=['GET'])
def get_receipt(plate):
    """Serve the latest PDF receipt for a plate."""
    import os
    from flask import send_from_directory
    
    receipt_dir = "receipts"
    if not os.path.exists(receipt_dir):
        return "Receipts directory not found", 404
        
    # Find files starting with receipt_PLATE
    files = [f for f in os.listdir(receipt_dir) if f.startswith(f"receipt_{plate}_") and f.endswith(".pdf")]
    if not files:
        return f"No receipt found for plate {plate}", 404
        
    # Sort by filename (which includes timestamp) to get the latest
    files.sort(reverse=True)
    latest_file = files[0]
    
    return send_from_directory(receipt_dir, latest_file)

# ── ESP32-CAM Endpoints (Legacy compatibility) ────────────────────────────────

@app.route('/upload_entry', methods=['GET', 'POST'])
def esp32_entry():
    if request.method == 'GET':
        return jsonify({"status": "ready", "message": "Send image via POST to this URL"}), 200
    return handle_esp32_cam(request, "Entry")

@app.route('/upload_exit', methods=['GET', 'POST'])
def esp32_exit():
    if request.method == 'GET':
        return jsonify({"status": "ready", "message": "Send image via POST to this URL"}), 200
    return handle_esp32_cam(request, "Exit")

def _calculate_exit_fee(plate, open_sess):
    """
    Calculate fee using DynamicPricingEngine, log pricing decision,
    and return (fee, duration_m, tier_label).
    """
    from datetime import datetime
    entry_t = open_sess["entry_time"]
    exit_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    is_vip = bool(open_sess.get("is_vip", 0))
    try:
        vtype = open_sess.get("vehicle_type", "car")
    except (IndexError, KeyError):
        vtype = "car"

    total = NUM_FLOORS * NUM_SLOTS
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
        occ_count = cur.fetchone()[0]
    occ_pct = round((min(occ_count, total) / total) * 100, 1) if total > 0 else 0

    has_pre = db.has_confirmed_booking(plate)
    result = engine.calculate_dynamic_fee(
        entry_t, exit_t, plate, is_vip, db,
        occupancy_pct=occ_pct,
        has_prebooking=has_pre,
        vtype=vtype
    )
    fee = result["final_fee"]
    duration_m = result["duration_m"]

    import json
    db.log_pricing_decision(
        plate, entry_t, exit_t, occ_pct,
        result["tier"], result["multiplier"],
        result["base_fee"], fee,
        json.dumps({
            "loyalty": result.get("loyalty_discount", 0),
            "vip": result.get("vip_discount", 0),
            "pre": result.get("prebooking_discount", 0),
        })
    )
    return fee, duration_m, result["tier"]


def handle_esp32_cam(req, action):
    """
    Handle incoming image from ESP32-CAM.
    Processes entry/exit independently using DB + LPR, then broadcasts
    events via SocketIO. No direct GUI coupling.
    """
    print(f"DEBUG: Received {action} request from {req.remote_addr}")
    plate_text = "Processing..."
    confidence = 0.0
    crop_path = ""
    socketio.emit('esp32_activity', {"action": action, "ip": req.remote_addr, "plate": plate_text, "confidence": float(confidence), "crop_path": crop_path})
    try:
        if 'image' not in req.files:
            print("DEBUG: No 'image' field in POST request!")
            return jsonify({"status": "error", "message": "No image received"}), 400
        
        file = req.files['image']
        import cv2
        import numpy as np
        from datetime import datetime
        import os
        
        # Decode image
        raw_data = file.read()
        img = cv2.imdecode(np.frombuffer(raw_data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return jsonify({"status": "error", "message": "Failed to decode image"}), 400
            
        # Save for documentation (DISABLED BY USER REQUEST)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_dir = 'captured_plates'
        if not os.path.exists(save_dir): os.makedirs(save_dir)
        # filename = f"{save_dir}/esp32_{action}_{timestamp}.jpg"
        # cv2.imwrite(filename, img)
        
        # Process with LPR
        res = lpr_scanner.scan_frame(img)
        if isinstance(res, tuple):
            plate_text, confidence, crop_img = res
        else:
            plate_text, confidence, crop_img = res, 0.90, None
            
        if not plate_text:
            socketio.emit('esp32_activity', {"action": action, "ip": req.remote_addr, "plate": "No plate detected", "confidence": 0.0, "crop_path": ""})
            return jsonify({"status": "fail", "open_gate": False, "message": "No valid plate"}), 200

        # Anti-Flicker Debounce check (10 seconds)
        import time
        now = time.time()
        last_seen = LAST_SEEN_PLATES.get(plate_text, 0)
        if now - last_seen < 10:
            print(f"[Debounce] Duplicate read ignored for plate: {plate_text}")
            socketio.emit('esp32_activity', {"action": action, "ip": req.remote_addr, "plate": f"{plate_text} (Debounced)", "confidence": float(confidence), "crop_path": ""})
            return jsonify({"status": "success", "open_gate": False, "message": "Duplicate reading ignored (debounce)"}), 200
        LAST_SEEN_PLATES[plate_text] = now

        # Save crop image (DISABLED BY USER REQUEST)
        crop_path = ""
        # if crop_img is not None:
        #     crop_filename = f"{save_dir}/crop_{action}_{plate_text}_{timestamp}.jpg"
        #     cv2.imwrite(crop_filename, crop_img)
        #     crop_path = crop_filename

        print(f"✅ {action} Detected: '{plate_text}' (Confidence: {confidence:.2f})")
        socketio.emit('esp32_activity', {"action": action, "ip": req.remote_addr, "plate": plate_text, "confidence": float(confidence), "crop_path": crop_path})

        # --- JSON LOGGING ---
        import json
        log_file = "parking_events.json"
        event = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "plate": plate_text,
            "ip": req.remote_addr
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
        except Exception as e:
            print(f"Error writing JSON log: {e}")

        open_gate = True
        message = "Success"

        if action == "Entry":
            # Double entry prevention
            if db.get_open_session(plate_text):
                open_gate = False
                message = f"Vehicle {plate_text} is already inside."
                print(f"⚠️ {action} Denied: '{plate_text}' is already inside.")
                socketio.emit('desktop_alert', {
                    "msg": f"⚠️ Entry Denied: {plate_text} is already inside.",
                    "type": "warning"
                })
            # QR/Booking with registered customer bypass
            elif REQUIRE_QR_ENTRY and plate_text not in VIP_PLATES:
                is_registered_customer = False
                customer_row = db.get_customer(plate_text)
                if customer_row:
                    cust_dict = dict(customer_row)
                    if cust_dict.get("is_vip") == 1 or (cust_dict.get("name") and cust_dict.get("name") != "New Customer"):
                        is_registered_customer = True
                        
                if not is_registered_customer and not db.has_confirmed_booking(plate_text):
                    open_gate = False
                    message = f"Entry denied. No booking or active registration for {plate_text}."
                    print(f"⚠️ {action} Denied: '{plate_text}' has no booking.")
                    socketio.emit('desktop_alert', {
                        "msg": f"🔒 Entry Denied: {plate_text} — no booking or registration.",
                        "type": "error"
                    })

            if open_gate:
                # Auto-register new customer if needed
                customer = db.get_customer(plate_text)
                if not customer:
                    db.register_customer(plate_text, "New Customer", "")
                    customer = db.get_customer(plate_text)

                # Assign slot via AI routing
                building_state = db.get_building_state()
                from core import ai_route
                result = ai_route(building_state, plate_text, 1)
                if result:
                    floor, slot = result
                    is_vip = 1 if plate_text in VIP_PLATES else 0
                    session_id = db.log_entry(plate_text, floor, slot, is_vip=is_vip, vtype="car")
                    db.increment_heatmap(floor, slot)

                    # Broadcast occupancy update
                    socketio.emit('occupancy_update', {
                        "event": "entry",
                        "plate": plate_text,
                        "floor": floor,
                        "slot": slot,
                        "manual": False,
                        "session_id": session_id,
                        "confidence": float(confidence),
                        "crop_path": crop_path
                    })
                    
                    # Gate trigger event
                    socketio.emit('gate_trigger', {"gate": "entry", "action": "open"})

                    message = f"Entry: {plate_text} → F{floor} S{slot}"
                    print(f"✅ {message}")
                else:
                    open_gate = False
                    message = "No available slots."
                    socketio.emit('desktop_alert', {
                        "msg": "Parking lot is full — entry denied.",
                        "type": "error"
                    })
                
        else:  # Exit
            # Fuzzy matching
            if not db.get_open_session(plate_text):
                import difflib
                all_open = [s["plate"] for s in db.get_all_open_sessions()]
                matches = difflib.get_close_matches(plate_text, all_open, n=1, cutoff=0.7)
                if matches:
                    print(f"Fuzzy Match [API]: '{plate_text}' corrected to '{matches[0]}'")
                    plate_text = matches[0]

            open_sess = db.get_open_session(plate_text)
            if not open_sess:
                open_gate = False
                message = f"Vehicle {plate_text} is not parked inside."
                print(f"⚠️ {action} Denied: '{plate_text}' is not inside.")
                socketio.emit('desktop_alert', {
                    "msg": f"⚠️ Exit Denied: {plate_text} is not inside.",
                    "type": "warning"
                })
            elif open_gate:
                # Process billing and log exit
                floor = open_sess["floor"]
                slot = open_sess["slot"]
                fee, duration_m, tier = _calculate_exit_fee(plate_text, open_sess)
                exit_t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db.log_exit_with_fee(plate_text, fee, exit_t)

                # Broadcast occupancy update
                socketio.emit('occupancy_update', {
                    "event": "exit",
                    "plate": plate_text,
                    "floor": floor,
                    "slot": slot,
                    "fee": fee,
                    "duration_m": duration_m,
                    "tier": tier,
                    "confidence": float(confidence),
                    "crop_path": crop_path
                })
                
                # Gate trigger event
                socketio.emit('gate_trigger', {"gate": "exit", "action": "open"})

                message = f"Exit: {plate_text} | Fee: {fee:.2f} EGP"
                print(f"✅ {message}")

        return jsonify({
            "status": "success" if open_gate else "fail",
            "open_gate": open_gate,
            "plate": plate_text,
            "message": message
        }), 200

    except Exception as e:
        print(f"❌ ESP32-CAM Critical Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "open_gate": False}), 500


# ── Session History ───────────────────────────────────────────────────────────

@app.route('/api/v1/sessions/history', methods=['GET'])
@jwt_required()
def session_history():
    """Return completed parking sessions for a specific plate."""
    plate = request.args.get('plate')
    limit = int(request.args.get('limit', 30))
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    with db._lock:
        cur = db.conn.cursor()
        cur.execute(
            """SELECT id, plate, floor, slot, entry_time, exit_time, fee, is_vip, rating
               FROM sessions WHERE plate=? AND exit_time IS NOT NULL
               ORDER BY id DESC LIMIT ?""",
            (plate, limit)
        )
        rows = [dict(r) for r in cur.fetchall()]
        # Calculate duration for each session
        from datetime import datetime
        _FMT = "%Y-%m-%d %H:%M:%S"
        for row in rows:
            try:
                entry = datetime.strptime(row['entry_time'], _FMT)
                exit_ = datetime.strptime(row['exit_time'], _FMT)
                row['duration_min'] = int((exit_ - entry).total_seconds() / 60)
            except Exception:
                row['duration_min'] = 0
    return jsonify(rows)


# ── Current Parking Session ───────────────────────────────────────────────────

@app.route('/api/v1/sessions/current', methods=['GET'])
@jwt_required()
def current_session():
    """Return the currently active parking session for a plate (if any)."""
    plate = request.args.get('plate')
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    session = db.get_open_session(plate)
    if not session:
        return jsonify({"active": False})
    from datetime import datetime
    _FMT = "%Y-%m-%d %H:%M:%S"
    entry_dt = datetime.strptime(session['entry_time'], _FMT)
    elapsed_min = int((datetime.now() - entry_dt).total_seconds() / 60)
    return jsonify({
        "active": True,
        "id": session['id'],
        "plate": session['plate'],
        "floor": session['floor'],
        "slot": session['slot'],
        "entry_time": session['entry_time'],
        "elapsed_min": elapsed_min,
    })


# ── Booking Extension ─────────────────────────────────────────────────────────

@app.route('/api/v1/booking/extend', methods=['POST'])
@jwt_required()
def extend_booking():
    """Extend the departure time of an existing booking."""
    data = request.get_json() or {}
    bid = data.get('id')
    extra_hours = int(data.get('extra_hours', 1))
    if not bid:
        return jsonify({"msg": "Booking ID required"}), 400
    if extra_hours < 1 or extra_hours > 24:
        return jsonify({"msg": "extra_hours must be between 1 and 24"}), 400
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT * FROM bookings WHERE id=?", (bid,))
        row = cur.fetchone()
        if not row:
            return jsonify({"msg": "Booking not found"}), 404
        # Parse current depart time and extend it
        from datetime import datetime, timedelta
        depart_str = row['depart_time']
        try:
            depart_dt = datetime.strptime(depart_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            depart_dt = datetime.strptime(depart_str, "%Y-%m-%d %H:%M")
        new_depart = depart_dt + timedelta(hours=extra_hours)
        new_depart_str = new_depart.strftime("%Y-%m-%d %H:%M:%S")
        cur.execute("UPDATE bookings SET depart_time=? WHERE id=?", (new_depart_str, bid))
        db.conn.commit()
    return jsonify({"msg": f"Booking extended by {extra_hours}h", "new_depart_time": new_depart_str})


# ── Wallet ────────────────────────────────────────────────────────────────────

def _ensure_wallet_table():
    """Create wallet table if it doesn't exist."""
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS wallets (
                plate      TEXT PRIMARY KEY,
                balance    REAL DEFAULT 0.0,
                updated_at TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS wallet_transactions (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                plate      TEXT NOT NULL,
                amount     REAL NOT NULL,
                type       TEXT NOT NULL,  -- 'topup', 'payment', 'refund'
                ref        TEXT,
                note       TEXT,
                created_at TEXT NOT NULL
            )
        """)
        db.conn.commit()

_ensure_wallet_table()

@app.route('/api/v1/wallet/balance', methods=['GET'])
@jwt_required()
def wallet_balance():
    plate = request.args.get('plate')
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT balance FROM wallets WHERE plate=?", (plate,))
        row = cur.fetchone()
        balance = row['balance'] if row else 0.0
        # Get last 10 transactions
        cur.execute(
            "SELECT * FROM wallet_transactions WHERE plate=? ORDER BY id DESC LIMIT 10",
            (plate,)
        )
        txns = [dict(r) for r in cur.fetchall()]
    return jsonify({"plate": plate, "balance": round(balance, 2), "transactions": txns})

@app.route('/api/v1/wallet/topup', methods=['POST'])
@jwt_required()
def wallet_topup():
    data = request.get_json() or {}
    plate = data.get('plate')
    amount = float(data.get('amount', 0))
    method = data.get('method', 'card')
    if not plate or amount <= 0:
        return jsonify({"msg": "Plate and positive amount required"}), 400
    import uuid
    ref = f"TU-{uuid.uuid4().hex[:8].upper()}"
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with db._lock:
        cur = db.conn.cursor()
        cur.execute(
            "INSERT OR IGNORE INTO wallets (plate, balance, updated_at) VALUES (?, 0, ?)",
            (plate, now)
        )
        cur.execute("UPDATE wallets SET balance = balance + ?, updated_at=? WHERE plate=?", (amount, now, plate))
        cur.execute(
            "INSERT INTO wallet_transactions (plate, amount, type, ref, note, created_at) VALUES (?,?,?,?,?,?)",
            (plate, amount, 'topup', ref, f'Top-up via {method}', now)
        )
        db.conn.commit()
        cur.execute("SELECT balance FROM wallets WHERE plate=?", (plate,))
        new_balance = cur.fetchone()['balance']
    return jsonify({"msg": f"Topped up {amount} EGP", "new_balance": round(new_balance, 2), "ref": ref})

@app.route('/api/v1/wallet/pay', methods=['POST'])
@jwt_required()
def wallet_pay():
    data = request.get_json() or {}
    plate = data.get('plate')
    amount = float(data.get('amount', 0))
    note = data.get('note', 'Parking fee')
    if not plate or amount <= 0:
        return jsonify({"msg": "Plate and positive amount required"}), 400
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT balance FROM wallets WHERE plate=?", (plate,))
        row = cur.fetchone()
        balance = row['balance'] if row else 0.0
        if balance < amount:
            return jsonify({"msg": f"Insufficient balance. Have {balance:.2f} EGP, need {amount:.2f} EGP"}), 400
        cur.execute("UPDATE wallets SET balance = balance - ?, updated_at=? WHERE plate=?", (amount, now, plate))
        cur.execute(
            "INSERT INTO wallet_transactions (plate, amount, type, ref, note, created_at) VALUES (?,?,?,?,?,?)",
            (plate, -amount, 'payment', None, note, now)
        )
        db.conn.commit()
        cur.execute("SELECT balance FROM wallets WHERE plate=?", (plate,))
        new_balance = cur.fetchone()['balance']
    return jsonify({"msg": "Payment successful", "new_balance": round(new_balance, 2)})


# ── Notifications ─────────────────────────────────────────────────────────────

def _ensure_notifications_table():
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                plate      TEXT NOT NULL,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL,
                type       TEXT DEFAULT 'info',  -- 'info', 'success', 'warning', 'booking'
                is_read    INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        db.conn.commit()

_ensure_notifications_table()

def add_notification(plate, title, body, notif_type='info'):
    """Helper to add a notification for a plate."""
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db._lock:
            cur = db.conn.cursor()
            cur.execute(
                "INSERT INTO notifications (plate, title, body, type, created_at) VALUES (?,?,?,?,?)",
                (plate, title, body, notif_type, now)
            )
            db.conn.commit()
        socketio.emit('new_notification', {'plate': plate, 'title': title, 'body': body, 'type': notif_type})
    except Exception as e:
        print(f"[notifications] Error: {e}")

@app.route('/api/v1/notifications', methods=['GET'])
@jwt_required()
def get_notifications():
    plate = request.args.get('plate')
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    with db._lock:
        cur = db.conn.cursor()
        cur.execute(
            "SELECT * FROM notifications WHERE plate=? ORDER BY id DESC LIMIT 30",
            (plate,)
        )
        notifs = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT COUNT(*) FROM notifications WHERE plate=? AND is_read=0", (plate,))
        unread = cur.fetchone()[0]
    return jsonify({"notifications": notifs, "unread_count": unread})

@app.route('/api/v1/notifications/mark_read', methods=['POST'])
@jwt_required()
def mark_notifications_read():
    data = request.get_json() or {}
    plate = data.get('plate')
    notif_id = data.get('id')  # optional: specific ID, or all if omitted
    if not plate:
        return jsonify({"msg": "Plate required"}), 400
    with db._lock:
        cur = db.conn.cursor()
        if notif_id:
            cur.execute("UPDATE notifications SET is_read=1 WHERE id=? AND plate=?", (notif_id, plate))
        else:
            cur.execute("UPDATE notifications SET is_read=1 WHERE plate=?", (plate,))
        db.conn.commit()
    return jsonify({"msg": "Marked as read"})

# ── Live Stats (no auth — for landing page) ───────────────────────────────────

@app.route('/api/v1/live', methods=['GET'])
def live_stats():
    """Public endpoint for the landing page hero section."""
    with db._lock:
        cur = db.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
        current_occ = cur.fetchone()[0]
    total = NUM_FLOORS * NUM_SLOTS
    pct = round((min(current_occ, total) / total) * 100, 1) if total > 0 else 0
    available = max(0, total - current_occ)
    tier = engine.get_current_tier(pct)
    return jsonify({
        "available_spots": available,
        "total_spots": total,
        "occupancy_pct": pct,
        "current_rate": tier["current_rate"],
        "tier_label": tier["label"],
        "emoji": tier["emoji"],
    })


# ── Desktop API Gateway Endpoints ─────────────────────────────────────────────

@app.route('/api/v1/desktop/heatmap', methods=['GET'])
def desktop_heatmap():
    return jsonify(db.get_heatmap())

@app.route('/api/v1/desktop/stats', methods=['GET'])
def desktop_stats():
    return jsonify(db.get_stats())

@app.route('/api/v1/desktop/total_revenue', methods=['GET'])
def desktop_total_revenue():
    return jsonify(db.get_total_revenue())

@app.route('/api/v1/desktop/avg_rating', methods=['GET'])
def desktop_avg_rating():
    return jsonify(db.get_avg_rating())

@app.route('/api/v1/desktop/customer', methods=['GET'])
def desktop_customer():
    plate = request.args.get('plate')
    row = db.get_customer(plate)
    return jsonify(dict(row) if row else None)

@app.route('/api/v1/desktop/register_customer', methods=['POST'])
def desktop_register_customer():
    data = request.json
    db.register_customer(
        data['plate'], data.get('name', 'New Customer'), data.get('phone', ''),
        data.get('email', ''), data.get('is_vip', 0)
    )
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/log_entry', methods=['POST'])
def desktop_log_entry():
    data = request.json
    sid = db.log_entry(
        data['plate'], data['floor'], data['slot'],
        is_vip=data.get('is_vip', 0), vtype=data.get('vtype', 'car')
    )
    return jsonify({"session_id": sid})

@app.route('/api/v1/desktop/increment_heatmap', methods=['POST'])
def desktop_increment_heatmap():
    data = request.json
    db.increment_heatmap(data['floor'], data['slot'])
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/open_session', methods=['GET'])
def desktop_open_session():
    plate = request.args.get('plate')
    row = db.get_open_session(plate)
    return jsonify(dict(row) if row else None)

@app.route('/api/v1/desktop/open_session_by_slot', methods=['GET'])
def desktop_open_session_by_slot():
    floor = int(request.args.get('floor'))
    slot = int(request.args.get('slot'))
    row = db.get_open_session_by_slot(floor, slot)
    return jsonify(dict(row) if row else None)

@app.route('/api/v1/desktop/all_open_sessions', methods=['GET'])
def desktop_all_open_sessions():
    rows = db.get_all_open_sessions()
    return jsonify([dict(r) for r in rows])

@app.route('/api/v1/desktop/confirmed_booking', methods=['GET'])
def desktop_confirmed_booking():
    plate = request.args.get('plate')
    val = db.has_confirmed_booking(plate)
    return jsonify({"confirmed": val})

@app.route('/api/v1/desktop/log_pricing_decision', methods=['POST'])
def desktop_log_pricing_decision():
    data = request.json
    db.log_pricing_decision(
        data['plate'], data['entry_t'], data['exit_t'], data['occ_pct'],
        data['tier'], data['multiplier'], data['base_fee'], data['fee'], data['discounts']
    )
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/log_exit_with_fee', methods=['POST'])
def desktop_log_exit_with_fee():
    data = request.json
    db.log_exit_with_fee(data['plate'], data['fee'], data['exit_t'])
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/log_exit', methods=['POST'])
def desktop_log_exit():
    data = request.json
    db.log_exit(data['plate'])
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/last_completed_session', methods=['GET'])
def desktop_last_completed_session():
    plate = request.args.get('plate')
    row = db.get_last_completed_session(plate)
    return jsonify(dict(row) if row else None)

@app.route('/api/v1/desktop/log_alert', methods=['POST'])
def desktop_log_alert():
    data = request.json
    db.log_alert(data['msg'], data.get('alert_type', 'GENERAL'))
    return jsonify({"status": "ok"})

@app.route('/api/v1/desktop/alerts', methods=['GET'])
def desktop_alerts():
    limit = int(request.args.get('limit', 5))
    rows = db.get_alerts(limit)
    return jsonify([dict(r) for r in rows])

@app.route('/api/v1/desktop/building_state', methods=['GET'])
def desktop_building_state():
    return jsonify(db.get_building_state())

@app.route('/api/v1/desktop/hourly_entries', methods=['GET'])
def desktop_hourly_entries():
    return jsonify(db.get_hourly_entries())

@app.route('/api/v1/desktop/start_shift', methods=['POST'])
def desktop_start_shift():
    data = request.json
    db.start_shift(data['username'])
    return jsonify({"status": "ok"})


@app.route('/api/v1/desktop/raw_query', methods=['POST'])
def desktop_raw_query():
    data = request.json
    sql = data['sql']
    params = data.get('params', [])
    write_op = any(k in sql.upper() for k in ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE"])
    
    with db._lock:
        cur = db.conn.cursor()
        cur.execute(sql, params)
        if write_op:
            db.conn.commit()
            return jsonify({"status": "ok", "rowcount": cur.rowcount, "lastrowid": cur.lastrowid})
        else:
            rows = cur.fetchall()
            # Convert sqlite3.Row or tuples to list of dicts
            result = []
            for r in rows:
                result.append(dict(r) if hasattr(r, 'keys') else list(r))
            return jsonify({"status": "ok", "rows": result, "lastrowid": cur.lastrowid})


@app.route('/api/v1/desktop/call_db_method', methods=['POST'])
def desktop_call_db_method():
    data = request.json or {}
    method_name = data.get("method")
    args = data.get("args", [])
    kwargs = data.get("kwargs", {})
    
    if not hasattr(db, method_name):
        return jsonify({"status": "error", "error": f"Method {method_name} not found"}), 404
        
    method = getattr(db, method_name)
    if not callable(method):
        return jsonify({"status": "error", "error": f"Attribute {method_name} is not callable"}), 400
        
    try:
        with db._lock:
            res = method(*args, **kwargs)
        
        # Helper to recursively serialize sqlite3.Row objects to dicts
        def serialize(obj):
            import sqlite3
            if isinstance(obj, sqlite3.Row):
                return dict(obj)
            if isinstance(obj, list):
                return [serialize(x) for x in obj]
            if isinstance(obj, dict):
                return {k: serialize(v) for k, v in obj.items()}
            if isinstance(obj, tuple):
                return tuple(serialize(x) for x in obj)
            return obj

        return jsonify({"status": "ok", "result": serialize(res)})
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500





def start_api_server():

    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
    except:
        ip = "localhost"

    print(f"🚀 [API] REST Server running on http://{ip}:{API_SERVER_PORT}")

    try:
        socketio.run(
            app,
            host='0.0.0.0',
            port=API_SERVER_PORT,
            debug=False,
            use_reloader=False,
            allow_unsafe_werkzeug=True,
        )
    except OSError as e:
        if 'address already in use' in str(e).lower() or '10048' in str(e):
            print(f"⚠️  [api_server] Port {API_SERVER_PORT} is already in use.")
            print(f"    The API may already be running — this is OK.")
        else:
            print(f"❌ [api_server] FAILED TO START: {e}")
    except Exception as e:
        print(f"❌ [api_server] FAILED TO START: {e}")

if __name__ == '__main__':
    start_api_server()
