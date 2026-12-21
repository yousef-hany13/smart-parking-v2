"""
services/api_client.py — REST API Client for Desktop GUI
=========================================================
Proxies all direct SQLite database queries to the REST API server over HTTP.
Provides automatic fallback to a local SQLite database instance if the API is offline.
Performs a SINGLE connection check at startup — if API is unreachable, ALL subsequent
calls go directly to the local SQLite fallback without any HTTP overhead.
"""

import requests
import threading
import time
from database import ParkingDB
from config import API_SERVER_PORT

# How often (seconds) to retry the API server connection after going offline
_RECONNECT_INTERVAL = 10.0
# Timeout per HTTP request (keep very short so UI never freezes)
_HTTP_TIMEOUT = 0.5


class MockRow:
    def __init__(self, data):
        if isinstance(data, dict):
            self._dict = data
            self._list = list(data.values())
            self._keys = list(data.keys())
        elif isinstance(data, (list, tuple)):
            self._list = list(data)
            self._keys = [str(i) for i in range(len(data))]
            self._dict = {str(i): v for i, v in enumerate(data)}
        else:
            self._dict = {}
            self._list = []
            self._keys = []

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._list[key]
        return self._dict[key]

    def keys(self):
        return self._keys

    def values(self):
        return self._list

    def items(self):
        return self._dict.items()

    def get(self, key, default=None):
        return self._dict.get(key, default)

    def __len__(self):
        return len(self._list)

    def __repr__(self):
        return f"MockRow({self._dict})"


class MockCursor:
    def __init__(self, client):
        self.client = client
        self.rows = []
        self.rowcount = 0
        self.lastrowid = None

    def execute(self, sql, params=None):
        if params is None:
            params = []
        params_list = list(params) if isinstance(params, (list, tuple)) else [params] if params else []

        # Only try API if online
        if self.client.api_online:
            res = self.client._post("desktop/raw_query", {"sql": sql, "params": params_list})
            if res is not None:
                raw_rows = res.get("rows", [])
                self.rowcount = res.get("rowcount", 0)
                self.lastrowid = res.get("lastrowid")
                self.rows = [MockRow(r) for r in raw_rows]
                return

        # Local fallback
        if self.client.local_db:
            try:
                with self.client.local_db._lock:
                    cur = self.client.local_db.conn.cursor()
                    cur.execute(sql, params)
                    write_op = any(k in sql.upper() for k in ["INSERT", "UPDATE", "DELETE", "DROP", "CREATE"])
                    if write_op:
                        self.client.local_db.conn.commit()
                        self.rowcount = cur.rowcount
                        self.lastrowid = cur.lastrowid
                    else:
                        raw_rows = [dict(r) for r in cur.fetchall()]
                        self.rowcount = len(raw_rows)
                        self.lastrowid = cur.lastrowid
                        self.rows = [MockRow(r) for r in raw_rows]
            except Exception as e:
                print(f"[APIClient] Local DB error: {e}")
                self.rows = []
                self.rowcount = 0
                self.lastrowid = None
        else:
            self.rows = []
            self.rowcount = 0
            self.lastrowid = None

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None



class MockConnection:
    def __init__(self, client):
        self.client = client

    def cursor(self):
        return MockCursor(self.client)

    def execute(self, sql, params=None):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        pass


class MockLock:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


class SmartParkingAPIClient:
    def __init__(self, api_base_url=None, fallback_db_path="parking_data.db"):
        if api_base_url is None:
            self.api_url = f"http://127.0.0.1:{API_SERVER_PORT}/api/v1"
        else:
            self.api_url = api_base_url.rstrip('/')

        # Mock Lock and Conn objects for transparent tab compatibility
        self._lock = MockLock()
        self.conn = MockConnection(self)

        # Online flag — set by _check_connection()
        self.api_online = False
        self._last_check = 0.0

        # Instantiate local DB as a robust offline fallback
        try:
            self.local_db = ParkingDB(fallback_db_path)
        except Exception as e:
            self.local_db = None
            print(f"[APIClient] Failed to initialize local SQLite fallback: {e}")

        # Fast single connection check (no retry, just probe)
        self._check_connection_once()

    def __getattr__(self, name):
        # Fall back to local DB if it has this attribute
        if self.local_db and hasattr(self.local_db, name):
            attr = getattr(self.local_db, name)
            if callable(attr):
                def dynamic_wrapper(*args, **kwargs):
                    if self.api_online:
                        res = self._post("desktop/call_db_method", {
                            "method": name,
                            "args": list(args),
                            "kwargs": kwargs
                        })
                        if res is not None and res.get("status") == "ok":
                            return res.get("result")
                    
                    # Local fallback
                    with self.local_db._lock:
                        return attr(*args, **kwargs)
                return dynamic_wrapper
            return attr
        raise AttributeError(f"'SmartParkingAPIClient' object has no attribute '{name}'")


    # ─── Connection management ──────────────────────────────────────────────

    def _check_connection_once(self):
        """Non-blocking quick probe to see if the API server is up."""
        try:
            r = requests.get(f"{self.api_url}/health", timeout=0.4)
            if r.status_code == 200:
                self.api_online = True
                self._last_check = time.time()
                print(f"[APIClient] API server online at {self.api_url}")
                return
        except Exception:
            pass
        self.api_online = False
        self._last_check = time.time()
        print(f"[APIClient] API server offline — using local SQLite (all calls will be fast).")

    def _maybe_recheck(self):
        """Periodically retry connection in background (non-blocking)."""
        now = time.time()
        if not self.api_online and (now - self._last_check) > _RECONNECT_INTERVAL:
            self._last_check = now  # prevent hammering
            t = threading.Thread(target=self._check_connection_once, daemon=True)
            t.start()

    # ─── HTTP helpers ───────────────────────────────────────────────────────

    def _get(self, endpoint, params=None):
        self._maybe_recheck()
        if not self.api_online:
            return None
        try:
            r = requests.get(f"{self.api_url}/{endpoint}", params=params, timeout=_HTTP_TIMEOUT)
            if r.status_code == 200:
                return r.json()
        except Exception:
            self.api_online = False
        return None

    def _post(self, endpoint, json_data):
        self._maybe_recheck()
        if not self.api_online:
            return None
        try:
            r = requests.post(f"{self.api_url}/{endpoint}", json=json_data, timeout=_HTTP_TIMEOUT)
            if r.status_code == 200:
                return r.json()
        except Exception:
            self.api_online = False
        return None

    # ─── API Wrapper Methods mapping to ParkingDB ───────────────────────────

    def ensure_tables(self):
        pass

    def start_shift(self, username):
        res = self._post("desktop/start_shift", {"username": username})
        if res is None and self.local_db:
            self.local_db.start_shift(username)

    def close(self):
        if self.local_db:
            try:
                self.local_db.close()
            except Exception:
                pass

    def get_heatmap(self):
        res = self._get("desktop/heatmap")
        if res is not None:
            return {int(k): {int(sk): sv for sk, sv in v.items()} for k, v in res.items()}
        return self.local_db.get_heatmap() if self.local_db else {}

    def get_stats(self):
        res = self._get("desktop/stats")
        if res is not None:
            return res
        return self.local_db.get_stats() if self.local_db else {
            "total_entries": 0, "total_exits": 0, "revenue": 0.0, "avg_duration": 0
        }

    def get_total_revenue(self):
        res = self._get("desktop/total_revenue")
        if res is not None:
            return res
        return self.local_db.get_total_revenue() if self.local_db else 0.0

    def get_avg_rating(self):
        res = self._get("desktop/avg_rating")
        if res is not None:
            return res
        return self.local_db.get_avg_rating() if self.local_db else 0.0

    def get_customer(self, plate):
        if not plate:
            return None
        res = self._get("desktop/customer", params={"plate": plate})
        if res is not None:
            return res
        return self.local_db.get_customer(plate) if self.local_db else None

    def register_customer(self, plate, name="New Customer", phone="", email="", is_vip=0):
        res = self._post("desktop/register_customer", {
            "plate": plate, "name": name, "phone": phone, "email": email, "is_vip": is_vip
        })
        if res is None and self.local_db:
            self.local_db.register_customer(plate, name, phone, email, is_vip)

    def log_entry(self, plate, floor, slot, is_vip=0, vtype="car"):
        res = self._post("desktop/log_entry", {
            "plate": plate, "floor": floor, "slot": slot, "is_vip": is_vip, "vtype": vtype
        })
        if res is not None:
            return res.get("session_id")
        return self.local_db.log_entry(plate, floor, slot, is_vip, vtype) if self.local_db else None

    def increment_heatmap(self, floor, slot):
        res = self._post("desktop/increment_heatmap", {"floor": floor, "slot": slot})
        if res is None and self.local_db:
            self.local_db.increment_heatmap(floor, slot)

    def get_open_session(self, plate):
        res = self._get("desktop/open_session", params={"plate": plate})
        if res is not None:
            return res
        return self.local_db.get_open_session(plate) if self.local_db else None

    def get_open_session_by_slot(self, floor, slot):
        res = self._get("desktop/open_session_by_slot", params={"floor": floor, "slot": slot})
        if res is not None:
            return res
        return self.local_db.get_open_session_by_slot(floor, slot) if self.local_db else None

    def get_all_open_sessions(self):
        res = self._get("desktop/all_open_sessions")
        if res is not None:
            return res
        return self.local_db.get_all_open_sessions() if self.local_db else []

    def has_confirmed_booking(self, plate):
        res = self._get("desktop/confirmed_booking", params={"plate": plate})
        if res is not None:
            return res.get("confirmed", False)
        return self.local_db.has_confirmed_booking(plate) if self.local_db else False

    def log_pricing_decision(self, plate, entry_t, exit_t, occ_pct, tier, multiplier, base_fee, fee, discounts):
        res = self._post("desktop/log_pricing_decision", {
            "plate": plate, "entry_t": entry_t, "exit_t": exit_t, "occ_pct": occ_pct,
            "tier": tier, "multiplier": multiplier, "base_fee": base_fee, "fee": fee, "discounts": discounts
        })
        if res is None and self.local_db:
            self.local_db.log_pricing_decision(
                plate, entry_t, exit_t, occ_pct, tier, multiplier, base_fee, fee, discounts
            )

    def log_exit_with_fee(self, plate, fee, exit_t):
        res = self._post("desktop/log_exit_with_fee", {"plate": plate, "fee": fee, "exit_t": exit_t})
        if res is None and self.local_db:
            self.local_db.log_exit_with_fee(plate, fee, exit_t)

    def log_exit(self, plate):
        res = self._post("desktop/log_exit", {"plate": plate})
        if res is None and self.local_db:
            self.local_db.log_exit(plate)

    def get_last_completed_session(self, plate):
        res = self._get("desktop/last_completed_session", params={"plate": plate})
        if res is not None:
            return res
        return self.local_db.get_last_completed_session(plate) if self.local_db else None

    def log_alert(self, msg, alert_type="GENERAL"):
        res = self._post("desktop/log_alert", {"msg": msg, "alert_type": alert_type})
        if res is None and self.local_db:
            self.local_db.log_alert(msg, alert_type)

    def get_alerts(self, limit=5):
        res = self._get("desktop/alerts", params={"limit": limit})
        if res is not None:
            return res
        return self.local_db.get_alerts(limit) if self.local_db else []

    def get_hourly_entries(self):
        res = self._get("desktop/hourly_entries")
        if res is not None:
            return {int(k): v for k, v in res.items()}
        return self.local_db.get_hourly_entries() if self.local_db else {}

    def get_building_state(self):
        res = self._get("desktop/building_state")
        if res is not None:
            return {int(k): {int(sk): sv for sk, sv in v.items()} for k, v in res.items()}
        return self.local_db.get_building_state() if self.local_db else {}
