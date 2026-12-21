"""
location_manager.py
Manages multiple parking locations.
"""
from database import ParkingDB
from datetime import datetime

class LocationManager:
    def __init__(self, db: ParkingDB):
        self.db = db
        self.ensure_default_location()

    def ensure_default_location(self):
        locs = self.get_all_locations()
        if not locs:
            from config import NUM_FLOORS, NUM_SLOTS
            self.add_location("Main Branch", "Downtown", NUM_FLOORS, NUM_SLOTS, 30.0, 31.0)

    def add_location(self, name: str, address: str, floors: int, slots: int, lat: float, lng: float) -> int:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                INSERT INTO parking_locations (name, address, total_floors, total_slots, lat, lng, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (name, address, floors, slots, lat, lng, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.db.conn.commit()
            return cur.lastrowid

    def get_all_locations(self) -> list:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM parking_locations ORDER BY id")
            return [dict(r) for r in cur.fetchall()]

    def get_location_stats(self, location_id: int) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT COUNT(*) FROM sessions WHERE location_id=? AND exit_time IS NULL", (location_id,))
            active = cur.fetchone()[0]
            
            cur.execute("SELECT COALESCE(SUM(fee), 0) FROM sessions WHERE location_id=? AND date(exit_time)=?", (location_id, today))
            rev = cur.fetchone()[0]
            
            cur.execute("SELECT COUNT(*) FROM alerts WHERE location_id=? AND date(alert_time)=?", (location_id, today))
            alerts = cur.fetchone()[0]
            
            cur.execute("SELECT total_floors * total_slots FROM parking_locations WHERE id=?", (location_id,))
            row = cur.fetchone()
            cap = row[0] if row else 1
            occ = (active / cap) * 100 if cap else 0
            
            return {
                "active_sessions": active,
                "revenue_today": rev,
                "alerts_count": alerts,
                "occupancy": occ
            }

    def get_combined_stats(self) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
            active = cur.fetchone()[0]
            
            cur.execute("SELECT COALESCE(SUM(fee), 0) FROM sessions WHERE date(exit_time)=?", (today,))
            rev = cur.fetchone()[0]
            
            cur.execute("SELECT SUM(total_floors * total_slots) FROM parking_locations")
            cap = cur.fetchone()[0] or 1
            
            return {
                "total_active_sessions": active,
                "total_revenue_today": rev,
                "total_capacity": cap,
                "total_occupied": active
            }

    def switch_active_location(self, app, location_id: int):
        app.active_location_id = location_id
        locs = self.get_all_locations()
        loc = next((l for l in locs if l["id"] == location_id), None)
        if loc:
            import config
            config.NUM_FLOORS = loc["total_floors"]
            config.NUM_SLOTS = loc["total_slots"]
            
        if hasattr(app, "_rebuild_building_state"):
            app._rebuild_building_state()
