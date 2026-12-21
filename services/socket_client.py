"""
services/socket_client.py — WebSocket Client for Desktop GUI
=============================================================
Listens for real-time events (occupancy updates, bookings, gate triggers)
from the Flask API server and schedules UI refreshes.
"""

import socketio
import threading
from config import API_SERVER_PORT, VIP_PLATES

class SmartParkingSocketClient:
    def __init__(self, app_instance, api_base_url=None):
        self.app = app_instance
        self.sio = socketio.Client()
        self.connected = False
        
        if api_base_url is None:
            self.server_url = f"http://127.0.0.1:{API_SERVER_PORT}"
        else:
            # Strip trailing /api/v1 if present to get the root host
            self.server_url = api_base_url.split('/api/v1')[0].rstrip('/')

        self._setup_events()

    def _setup_events(self):
        @self.sio.event
        def connect():
            self.connected = True
            print(f"[SocketClient] Connected to real-time event server at {self.server_url}")
            self.app._log("Real-time WebSocket connection established ✓", "OK")

        @self.sio.event
        def disconnect():
            self.connected = False
            print("[SocketClient] Disconnected from event server.")
            self.app._log("WebSocket connection lost. Reconnecting...", "WARN")

        @self.sio.on('occupancy_update')
        def on_occupancy_update(data):
            print(f"[SocketClient] Event 'occupancy_update': {data}")
            # Refresh building state and GUI
            def _task():
                self.app.sync_building_from_db()
                self.app._refresh()
                event = data.get('event', '')
                plate = data.get('plate', '')
                floor = data.get('floor', 1)
                slot  = data.get('slot', 1)
                self.app._log(f"Realtime Update: Vehicle {plate} {event}ed", "INFO")
                
                # Trigger voice welcome for entry events
                if event == 'entry' and plate:
                    try:
                        if plate in VIP_PLATES:
                            self.app.voice.welcome_vip(plate, floor, slot)
                        else:
                            self.app.voice.welcome_car(plate, floor, slot)
                    except Exception as e:
                        print(f"[SocketClient] Voice error: {e}")
                # Log fee info for exit events
                elif event == 'exit' and data.get('fee'):
                    self.app._log(f"Fee collected: {data['fee']:.2f} EGP | Tier: {data.get('tier', 'normal')}", "OK")
            self.app.ui_queue.put(_task)

        @self.sio.on('new_booking')
        def on_new_booking(data):
            print(f"[SocketClient] Event 'new_booking': {data}")
            # Refresh bookings tab
            if hasattr(self.app, "_bookings_refresh_fn") and self.app._bookings_refresh_fn:
                self.app.ui_queue.put(self.app._bookings_refresh_fn)
                self.app.ui_queue.put(lambda: self.app._log(f"New Booking: {data.get('plate')} via {data.get('source')}", "INFO"))

        @self.sio.on('cancel_booking')
        def on_cancel_booking(data):
            print(f"[SocketClient] Event 'cancel_booking': {data}")
            if hasattr(self.app, "_bookings_refresh_fn") and self.app._bookings_refresh_fn:
                self.app.ui_queue.put(self.app._bookings_refresh_fn)

        @self.sio.on('gate_trigger')
        def on_gate_trigger(data):
            print(f"[SocketClient] Event 'gate_trigger': {data}")
            # Trigger physical/simulated gates
            gate = data.get('gate', 'entry')
            action = data.get('action', 'open')
            def _trigger():
                if gate == 'entry':
                    self.app._log("Opening Entry Gate (WebSocket Trigger)", "OK")
                    try:
                        self.app.serial_listener.send_command("GATE_ENTRY_OPEN")
                        self.app.mqtt_listener.send_command("smart_parking/gates", "ENTRY_OPEN")
                    except Exception as e:
                        print(f"[SocketClient] Error sending entry gate hardware command: {e}")
                else:
                    self.app._log("Opening Exit Gate (WebSocket Trigger)", "OK")
                    try:
                        self.app.serial_listener.send_command("GATE_EXIT_OPEN")
                        self.app.mqtt_listener.send_command("smart_parking/gates", "EXIT_OPEN")
                    except Exception as e:
                        print(f"[SocketClient] Error sending exit gate hardware command: {e}")
            self.app.ui_queue.put(_trigger)

        @self.sio.on('desktop_alert')
        def on_desktop_alert(data):
            print(f"[SocketClient] Event 'desktop_alert': {data}")
            # Push alert to GUI list
            msg = data.get('msg', '')
            def _alert():
                self.app._push_alert(msg)
                self.app._log(msg, "ERR")
            self.app.ui_queue.put(_alert)

        @self.sio.on('esp32_activity')
        def on_esp32_activity(data):
            print(f"[SocketClient] Event 'esp32_activity': {data}")
            import time as _time
            action = data.get('action')
            plate = data.get('plate', 'Unknown')
            conf = data.get('confidence', 0.0)
            crop = data.get('crop_path', '')
            ts   = _time.time()  # timestamp for freshness check in cameras_tab
            
            if action == "Entry":
                self.app.entry_lpr_data = {
                    "plate": plate, "confidence": conf,
                    "crop_path": crop, "received_at": ts
                }
            else:
                self.app.exit_lpr_data = {
                    "plate": plate, "confidence": conf,
                    "crop_path": crop, "received_at": ts
                }
                
            msg = f"ESP32-CAM {action} plate detected: {plate} ({int(conf * 100)}% Conf)"
            self.app.ui_queue.put(lambda: self.app.update_lpr_activity(msg))

        @self.sio.on('entry_request')
        def on_entry_request(data):
            print(f"[SocketClient] Event 'entry_request': {data}")
            plate = data.get('plate')
            def _entry():
                self.app.do_enter(plate, manual=False)
            self.app.ui_queue.put(_entry)

        @self.sio.on('exit_request')
        def on_exit_request(data):
            print(f"[SocketClient] Event 'exit_request': {data}")
            plate = data.get('plate')
            skip_ui = data.get('skip_ui', False)
            def _exit():
                self.app.do_exit(plate, skip_ui=skip_ui)
            self.app.ui_queue.put(_exit)

    # ── Broadcast methods (GUI → Server → All clients) ─────────────────────
    # These let the GUI emit events to the server, which re-broadcasts
    # them to ALL connected clients (Web, Mobile, other GUIs).

    def broadcast_occupancy(self, data):
        """Send occupancy update to server for re-broadcast to all clients."""
        if self.connected:
            try:
                self.sio.emit('broadcast_occupancy', data)
            except Exception as e:
                print(f"[SocketClient] broadcast_occupancy error: {e}")

    def broadcast_booking(self, data):
        """Send booking update to server for re-broadcast to all clients."""
        if self.connected:
            try:
                self.sio.emit('broadcast_booking', data)
            except Exception as e:
                print(f"[SocketClient] broadcast_booking error: {e}")

    def broadcast_alert(self, data):
        """Send alert to server for re-broadcast to all GUI clients."""
        if self.connected:
            try:
                self.sio.emit('broadcast_alert', data)
            except Exception as e:
                print(f"[SocketClient] broadcast_alert error: {e}")

    def start(self):
        def _connect_thread():
            try:
                self.sio.connect(self.server_url, wait_timeout=5)
                self.sio.wait()
            except Exception as e:
                print(f"[SocketClient] Connection failed: {e}. Will retry in background.")
        
        t = threading.Thread(target=_connect_thread, daemon=True, name="SocketIOClientThread")
        t.start()

    def stop(self):
        try:
            self.sio.disconnect()
        except Exception:
            pass
