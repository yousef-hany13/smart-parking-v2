"""
ev_manager.py
Manages Electric Vehicle charging stations and sessions.
"""

from database import ParkingDB
from datetime import datetime
from config import EV_DEFAULT_PRICE_AC, EV_DEFAULT_PRICE_DC50, EV_DEFAULT_PRICE_DC150

class EVChargingManager:
    def __init__(self, db: ParkingDB):
        self.db = db
        self.ensure_default_stations()

    def ensure_default_stations(self):
        stations = self.get_all_stations()
        if not stations:
            with self.db._lock:
                cur = self.db.conn.cursor()
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                # F1 S1 -> AC
                cur.execute("INSERT INTO ev_stations (floor, slot, charger_type, created_at) VALUES (1, 1, 'AC_7kW', ?)", (now,))
                # F1 S2 -> DC50
                cur.execute("INSERT INTO ev_stations (floor, slot, charger_type, created_at) VALUES (1, 2, 'DC_50kW', ?)", (now,))
                self.db.conn.commit()

    def _get_price_and_kw(self, charger_type: str) -> tuple[float, float]:
        if charger_type == "AC_7kW": return EV_DEFAULT_PRICE_AC, 7.0
        if charger_type == "DC_50kW": return EV_DEFAULT_PRICE_DC50, 50.0
        if charger_type == "DC_150kW": return EV_DEFAULT_PRICE_DC150, 150.0
        return 0.0, 0.0

    def get_all_stations(self) -> list:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM ev_stations ORDER BY id")
            return [dict(r) for r in cur.fetchall()]

    def get_station_status(self, station_id: int) -> dict:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM ev_stations WHERE id = ?", (station_id,))
            row = cur.fetchone()
            return dict(row) if row else {}

    def start_charging(self, station_id: int, plate: str, charger_type: str) -> int:
        start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        price, kw = self._get_price_and_kw(charger_type)
        
        with self.db._lock:
            cur = self.db.conn.cursor()
            # create session
            cur.execute("""
                INSERT INTO ev_sessions (station_id, plate, start_time)
                VALUES (?, ?, ?)
            """, (station_id, plate, start_time))
            session_id = cur.lastrowid
            
            # update station
            cur.execute("""
                UPDATE ev_stations 
                SET status='charging', current_plate=?, charge_start=?, charge_kw=?, price_per_kwh=?
                WHERE id=?
            """, (plate, start_time, kw, price, station_id))
            self.db.conn.commit()
            return session_id

    def calculate_ev_cost(self, duration_m: int, charger_type: str, price_per_kwh: float) -> tuple[float, float]:
        _, kw = self._get_price_and_kw(charger_type)
        hours = duration_m / 60.0
        energy_kwh = hours * kw
        cost = energy_kwh * price_per_kwh
        return energy_kwh, cost

    def stop_charging(self, station_id: int) -> dict:
        station = self.get_station_status(station_id)
        if not station or station.get("status") != "charging": return {}
        
        end_time = datetime.now()
        start_time = datetime.strptime(station["charge_start"], "%Y-%m-%d %H:%M:%S")
        duration_m = max(1, int((end_time - start_time).total_seconds() / 60))
        
        energy, cost = self.calculate_ev_cost(duration_m, station["charger_type"], station["price_per_kwh"])
        end_str = end_time.strftime("%Y-%m-%d %H:%M:%S")
        
        with self.db._lock:
            cur = self.db.conn.cursor()
            # update session
            cur.execute("""
                UPDATE ev_sessions
                SET end_time=?, energy_kwh=?, cost_egp=?
                WHERE station_id=? AND plate=? AND end_time IS NULL
            """, (end_str, energy, cost, station_id, station["current_plate"]))
            
            # free station
            cur.execute("""
                UPDATE ev_stations
                SET status='available', current_plate=NULL, charge_start=NULL
                WHERE id=?
            """, (station_id,))
            self.db.conn.commit()
            
        return {
            "duration_m": duration_m,
            "energy_kwh": energy,
            "cost_egp": cost,
            "plate": station["current_plate"]
        }

    def get_ev_stats(self) -> dict:
        stations = self.get_all_stations()
        active = sum(1 for s in stations if s["status"] == "charging")
        avail = sum(1 for s in stations if s["status"] == "available")
        
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                SELECT sum(energy_kwh) as tkwh, sum(cost_egp) as trev 
                FROM ev_sessions 
                WHERE date(end_time) = date('now')
            """)
            row = cur.fetchone()
            
        return {
            "active_sessions": active,
            "available_count": avail,
            "total_energy_today": row["tkwh"] or 0.0,
            "total_ev_revenue": row["trev"] or 0.0
        }
