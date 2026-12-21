####SerialListener, MQTTListener####


"""
iot.py — Smart Parking System
================================
Hardware communication layer: Serial (Arduino) and MQTT (ESP32/WiFi).

Classes:
    SerialListener  — reads sensor data from Arduino over USB Serial
    MQTTListener    — subscribes to an MQTT broker topic (ESP32 / WiFi sensors)

Both classes fire the same callback interface so the GUI layer stays
hardware-agnostic:

    callback("serial_status", {"connected": True,  "port": "COM3"})
    callback("serial_status", {"connected": False, "error": "..."})
    callback("mqtt_status",   {"connected": True,  "broker": "..."})
    callback("mqtt_status",   {"connected": False})
    callback("sensor",        {"floor": 1, "slot": 3, "state": "OCCUPIED", "plate": "ABC-123"})

Supported Serial message formats from Arduino:
    JSON  : {"floor":1,"slot":3,"state":"OCCUPIED","plate":"ABC-123"}
    Plain : F1S3:OCCUPIED:ABC-123   (plate optional, defaults to SEN-13)

Usage:
    from iot import SerialListener, MQTTListener

    def on_event(event_type, data):
        print(event_type, data)

    serial = SerialListener("COM3", 9600, on_event)
    serial.start()

    mqtt = MQTTListener("broker.hivemq.com", 1883, "smart_parking/slots", on_event)
    mqtt.start()
"""

import json
import random
import threading
import time

from config import SERIAL_AVAILABLE, MQTT_AVAILABLE

# Optional imports — only available if libraries are installed
if SERIAL_AVAILABLE:
    import serial

if MQTT_AVAILABLE:
    import paho.mqtt.client as mqtt_client


# ══════════════════════════════════════════════════════════════════════════════
#   SERIAL LISTENER  (Arduino / USB)
# ══════════════════════════════════════════════════════════════════════════════

class SerialListener(threading.Thread):
    """
    Background thread that reads lines from an Arduino over USB Serial.

    Automatically reconnects every 3 seconds on connection loss.
    Parses both JSON and plain-text "F1S3:OCCUPIED:ABC-123" formats.

    Attributes:
        connected (bool) : True while the serial port is open and reading
    """

    def __init__(self, port: str, baud: int, callback):
        """
        Parameters:
            port     : serial port, e.g. "COM3" or "/dev/ttyUSB0"
            baud     : baud rate, e.g. 9600
            callback : fn(event_type: str, data: dict)
        """
        super().__init__(daemon=True)
        self.port      = port
        self.baud      = baud
        self.callback  = callback
        self.running   = False
        self.connected = False
        self.ser       = None
        self.sensor_states = {}       # Track states to prevent spam
        self.last_change_times = {}   # For temporal debouncing

    # ── Thread entry point ────────────────────────────────────────────────────

    def run(self) -> None:
        """Main loop: open port, read lines, auto-reconnect on error."""
        if not SERIAL_AVAILABLE:
            return

        self.running = True
        while self.running:
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=1)
                self.connected = True
                self.callback("serial_status", {"connected": True, "port": self.port})

                while self.running:
                    line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if line:
                        self._parse(line)

            except Exception as e:
                self.connected = False
                self.callback("serial_status", {"connected": False, "error": str(e)})
                time.sleep(3)

    # ── Message parser ────────────────────────────────────────────────────────

    def _parse(self, line: str) -> None:
        """
        Parse one line from the serial port and fire the sensor callback.
        """
        # ── Prevent spamming the terminal if the data hasn't changed ──────
        last = getattr(self, "last_line", "")
        if line != last:
            print(f"[Arduino Data] {line}")
            self.last_line = line

        # ── Try comma-separated values (e.g. 1,0,0,0,0,0) ─────────────────
        if "," in line and all(part.strip().isdigit() for part in line.split(",")):
            parts = [int(p.strip()) for p in line.split(",")]
            for idx, val in enumerate(parts):
                slot = idx + 1
                state = "OCCUPIED" if val == 1 else "FREE"
                
                prev_state = self.sensor_states.get(slot)
                if state != prev_state:
                    now = time.time()
                    last_time = self.last_change_times.get(slot, 0)
                    
                    # 0.8 second debounce. Allow the very first event to pass immediately.
                    if prev_state is None or (now - last_time > 0.8):
                        self.sensor_states[slot] = state
                        self.last_change_times[slot] = now
                        self.callback("sensor", {
                            "floor": 1,
                            "slot": slot,
                            "state": state,
                            "plate": f"SEN-1{slot}",
                        })
            return

        # ── Try JSON first ────────────────────────────────────────────────
        try:
            data = json.loads(line)
            self.callback("sensor", data)
            return
        except json.JSONDecodeError:
            pass

        # ── Fall back to plain "F1S3:OCCUPIED[:plate]" format ─────────────
        # Also supports flexible formats like "Slot 1 OCCUPIED", "1:OCCUPIED", etc.
        import re
        line_upper = line.upper()
        
        # Determine State
        state = None
        if "OCCUPIED" in line_upper or "OCC" in line_upper or "FULL" in line_upper:
            state = "OCCUPIED"
        elif "FREE" in line_upper or "EMPTY" in line_upper or "AVAIL" in line_upper:
            state = "FREE"
            
        if state:
            # Try to find Floor and Slot numbers. Default to Floor 1 if not found.
            # Look for F<num> and S<num> first:
            match_fs = re.search(r'F(\d+).*?S(\d+)', line_upper)
            if match_fs:
                floor = int(match_fs.group(1))
                slot = int(match_fs.group(2))
            else:
                # If no F/S, just look for the first number and assume it's the slot on floor 1
                match_num = re.search(r'\d+', line_upper)
                floor = 1
                if match_num:
                    slot = int(match_num.group(0))
                else:
                    slot = 1 # Fallback
            
            # Extract plate if there's a third part in colon-separated, or just use default
            plate = f"SEN-{floor}{slot}"
            if ":" in line:
                parts = line.split(":")
                if len(parts) > 2:
                    plate = parts[2].strip()
                    
            self.callback("sensor", {
                "floor": floor,
                "slot":  slot,
                "state": state,
                "plate": plate,
            })
            return


    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def send_command(self, cmd: str) -> bool:
        """
        Send a string command to the Arduino.
        Used for opening gates, changing LED colors, etc.
        """
        if self.ser and self.connected and self.ser.is_open:
            try:
                self.ser.write(f"{cmd}\n".encode("utf-8"))
                return True
            except Exception:
                return False
        return False

    def stop(self) -> None:
        """Signal the thread to stop and close the serial port."""
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()


# ══════════════════════════════════════════════════════════════════════════════
#   MQTT LISTENER  (ESP32 / WiFi sensors)
# ══════════════════════════════════════════════════════════════════════════════

class MQTTListener:
    """
    MQTT subscriber that listens for sensor payloads from ESP32 devices.

    Compatible with paho-mqtt v1.x and v2.x (auto-detected at runtime).
    Runs in a daemon background thread; reconnects every 5 seconds on failure.

    Expected MQTT payload format (JSON):
        {"floor": 1, "slot": 3, "state": "OCCUPIED", "plate": "ABC-123"}

    Attributes:
        connected (bool) : True while the MQTT loop is active
    """

    def __init__(self, broker: str, port: int, topic: str, callback):
        """
        Parameters:
            broker   : MQTT broker hostname, e.g. "broker.hivemq.com"
            port     : broker port, typically 1883
            topic    : subscription topic, e.g. "smart_parking/slots"
            callback : fn(event_type: str, data: dict)
        """
        self.broker    = broker
        self.port      = port
        self.topic     = topic
        self.callback  = callback
        self.connected = False
        self.client    = None

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Create MQTT client and start the background connection thread."""
        if not MQTT_AVAILABLE:
            return

        self.client = _make_mqtt_client()
        self.client.on_connect    = self._on_connect
        self.client.on_message    = self._on_message
        self.client.on_disconnect = self._on_disconnect

        threading.Thread(target=self._connect_loop, daemon=True).start()

    def send_command(self, topic: str, payload: str) -> bool:
        """Publish a command to a specific MQTT topic."""
        if self.client and self.connected:
            try:
                self.client.publish(topic, payload)
                return True
            except Exception:
                return False
        return False

    def stop(self) -> None:
        """Disconnect the MQTT client gracefully."""
        if self.client:
            try:
                self.client.disconnect()
            except Exception:
                pass

    # ── Connection loop ───────────────────────────────────────────────────────

    def _connect_loop(self) -> None:
        """
        Keep trying to connect to the broker.
        Retries every 5 seconds after any error.
        """
        while True:
            try:
                self.client.connect(self.broker, self.port, keepalive=60)
                self.client.loop_forever()
            except Exception as e:
                self.connected = False
                self.callback("mqtt_status", {"connected": False, "error": str(e)})
                time.sleep(5)

    # ── paho callbacks ────────────────────────────────────────────────────────

    def _on_connect(self, client, userdata, flags, rc, properties=None) -> None:
        """Called when the broker accepts the connection (rc == 0)."""
        if rc == 0:
            self.connected = True
            client.subscribe(self.topic)
            self.callback("mqtt_status", {"connected": True, "broker": self.broker})

    def _on_disconnect(self, client, userdata, rc, properties=None, reasonCode=None) -> None:
        """Called on any disconnection (clean or unexpected)."""
        self.connected = False
        self.callback("mqtt_status", {"connected": False})

    def _on_message(self, client, userdata, msg) -> None:
        """
        Called for each incoming message on the subscribed topic.
        Parses JSON payload and fires the sensor callback.
        """
        try:
            data = json.loads(msg.payload.decode())
            self.callback("sensor", data)
        except Exception:
            pass   # malformed payload — silently ignore


# ══════════════════════════════════════════════════════════════════════════════
#   PRIVATE HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _make_mqtt_client():
    """
    Create a paho MQTT Client compatible with both v1.x and v2.x.

    paho-mqtt v2 introduced CallbackAPIVersion; v1 doesn't have it.
    We try v2 first and fall back to the v1 constructor on AttributeError.

    Returns:
        paho.mqtt.client.Client instance
    """
    client_id = f"smart_parking_{random.randint(0, 9999)}"
    try:
        return mqtt_client.Client(
            mqtt_client.CallbackAPIVersion.VERSION2,
            client_id=client_id,
        )
    except AttributeError:
        # paho-mqtt v1.x — no CallbackAPIVersion
        return mqtt_client.Client(client_id=client_id)