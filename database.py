# parkingDB class (SQLite)#####



"""
==============================================
  Smart Parking System — database.py
  Persistent SQLite storage layer.

  Single class: ParkingDB
  Thread-safe via threading.Lock on every query.
  All other modules import this and call its methods —
  nothing else touches SQLite directly.
==============================================

  Tables
  ──────
  sessions  — one row per car entry/exit
  bookings  — pre-booked slots
  heatmap   — cumulative usage count per (floor, slot)
  alerts    — system alert log

  Usage
  ─────
  from database import ParkingDB
  db = ParkingDB()          # opens / creates parking_data.db
  db.log_entry("ABC-123", floor=1, slot=3)
  duration, fee = db.log_exit("ABC-123")
  db.close()
==============================================
"""

import sqlite3
import threading
from datetime import datetime
from collections import defaultdict

from config import DB_PATH, NUM_FLOORS, NUM_SLOTS, VIP_PLATES


# ── Datetime format used everywhere ───────────────────────────────────────────
_FMT = "%Y-%m-%d %H:%M:%S"


def _now() -> str:
    """Return the current local time as a formatted string."""
    return datetime.now().strftime(_FMT)


# ══════════════════════════════════════════════════════════════════════════════
#   ParkingDB
# ══════════════════════════════════════════════════════════════════════════════

class ParkingDB:
    """
    Thread-safe SQLite wrapper for the Smart Parking system.

    Every public method acquires self._lock before touching the connection,
    so it is safe to call from the GUI thread and background IoT threads
    simultaneously.

    Parameters
    ----------
    db_path : str
        File path for the SQLite database.
        Default is DB_PATH from config.py ("parking_data.db").
    """

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn    = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.row_factory = sqlite3.Row   # rows accessible as dicts
        self._lock   = threading.RLock()
        self._create_tables()
        self._apply_migrations()

    # ── Schema migration ────────────────────────────────────────────────────────

    def _apply_migrations(self):
        """Add missing columns to existing tables for backward compatibility."""
        with self._lock:
            cur = self.conn.cursor()
            
            # 1. Check sessions table
            cur.execute("PRAGMA table_info(sessions)")
            columns = [col[1] for col in cur.fetchall()]
            
            if "vehicle_type" not in columns:
                cur.execute("ALTER TABLE sessions ADD COLUMN vehicle_type TEXT DEFAULT 'car'")
            if "rating" not in columns:
                cur.execute("ALTER TABLE sessions ADD COLUMN rating INTEGER DEFAULT 0")
            if "payment_method" not in columns:
                cur.execute("ALTER TABLE sessions ADD COLUMN payment_method TEXT DEFAULT 'cash'")

            # 2. Check bookings table
            cur.execute("PRAGMA table_info(bookings)")
            columns_b = [col[1] for col in cur.fetchall()]
            if "confirmed" not in columns_b:
                cur.execute("ALTER TABLE bookings ADD COLUMN confirmed INTEGER DEFAULT 0")
            if "source" not in columns_b:
                cur.execute("ALTER TABLE bookings ADD COLUMN source TEXT DEFAULT 'Manual'")

            # 3. Check customers table — add email column if missing
            cur.execute("PRAGMA table_info(customers)")
            columns_c = [col[1] for col in cur.fetchall()]
            if columns_c and "email" not in columns_c:
                cur.execute("ALTER TABLE customers ADD COLUMN email TEXT DEFAULT ''")

            self.conn.commit()

    # ── Schema creation ────────────────────────────────────────────────────────

    def _create_tables(self):
        """
        Create all four tables if they don't exist yet.
        Also seeds the heatmap table with a zero row for every (floor, slot)
        so the heatmap canvas always has data to draw.
        Called once in __init__.
        """
        with self._lock:
            cur = self.conn.cursor()

            # sessions — one row per car visit
            cur.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate      TEXT    NOT NULL,
                    floor      INTEGER NOT NULL,
                    slot       INTEGER NOT NULL,
                    entry_time TEXT    NOT NULL,
                    exit_time     TEXT,
                    fee           REAL DEFAULT 0.0,
                    is_vip        INTEGER DEFAULT 0,
                    vehicle_type  TEXT DEFAULT 'car',
                    rating        INTEGER DEFAULT 0 -- 1-5 stars
                )
            """)

            # bookings — pre-reserved slots
            cur.execute("""
                CREATE TABLE IF NOT EXISTS bookings (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate       TEXT    NOT NULL,
                    floor       INTEGER,
                    slot        INTEGER,
                    arrive_time TEXT    NOT NULL,
                    depart_time TEXT    NOT NULL,
                    created_at  TEXT    NOT NULL,
                    confirmed   INTEGER DEFAULT 0
                )
            """)

            # heatmap — cumulative usage per (floor, slot)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS heatmap (
                    floor       INTEGER NOT NULL,
                    slot        INTEGER NOT NULL,
                    usage_count INTEGER DEFAULT 0,
                    PRIMARY KEY (floor, slot)
                )
            """)

            # alerts — system event log
            cur.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    message    TEXT NOT NULL,
                    alert_time TEXT NOT NULL,
                    alert_type TEXT DEFAULT 'INFO'
                )
            """)
            cur.execute("""CREATE TABLE IF NOT EXISTS pricing_log (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                plate         TEXT NOT NULL,
                entry_time    TEXT,
                exit_time     TEXT,
                occupancy_pct REAL,
                tier          TEXT,
                multiplier    REAL,
                base_fee      REAL,
                final_fee     REAL,
                discounts     TEXT,
                logged_at     TEXT
            )""")

            # Seed heatmap with zeros so every cell always has a row
            for f in range(1, NUM_FLOORS + 1):
                for s in range(1, NUM_SLOTS + 1):
                    cur.execute(
                        "INSERT OR IGNORE INTO heatmap (floor, slot, usage_count) VALUES (?, ?, 0)",
                        (f, s),
                    )

            self.conn.commit()

        # Call migration methods (these acquire their own locks if needed, but we are in init so it's safe)
        self.ensure_user_tables()
        self.ensure_web_user_tables()
        self.ensure_loyalty_tables()
        self.ensure_whatsapp_tables()

    def ensure_tables(self):
        """Wrapper to call all ensure_* methods."""
        self.ensure_payment_tables()
        self.ensure_location_tables()
        self.ensure_ev_tables()
        self.ensure_b2b_tables()
        self.ensure_valet_tables()
        self.ensure_loyalty_tables()
        self.ensure_maintenance_tables()
        self.ensure_shift_tables()
        self.ensure_user_tables()
        self.ensure_web_user_tables()


    def ensure_user_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS system_users (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    username     TEXT UNIQUE NOT NULL,
                    password     TEXT NOT NULL,
                    role         TEXT DEFAULT 'cashier' -- 'admin', 'cashier'
                )
            """)
            # Add default admin
            cur.execute("INSERT OR IGNORE INTO system_users (username, password, role) VALUES ('admin', 'admin', 'admin')")
            self.conn.commit()
        self.ensure_shift_tables()

    def ensure_web_user_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS web_users (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    email        TEXT UNIQUE NOT NULL,
                    password     TEXT NOT NULL,
                    plate        TEXT,
                    name         TEXT,
                    phone        TEXT,
                    created_at   TEXT NOT NULL
                )
            """)
            self.conn.commit()

    def ensure_shift_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shifts (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_name    TEXT NOT NULL,
                    start_time   TEXT NOT NULL,
                    end_time     TEXT,
                    total_collected REAL DEFAULT 0.0
                )
            """)
            self.conn.commit()

    def ensure_maintenance_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS maintenance_log (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    item        TEXT NOT NULL,
                    description TEXT,
                    cost        REAL DEFAULT 0.0,
                    status      TEXT DEFAULT 'pending', -- 'pending', 'completed'
                    logged_at   TEXT NOT NULL
                )
            """)
            self.conn.commit()

    def ensure_valet_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS valet_records (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate          TEXT NOT NULL,
                    driver_name    TEXT,
                    key_tag        TEXT,
                    status         TEXT DEFAULT 'parked', -- 'parked', 'retrieving', 'delivered'
                    notes          TEXT,
                    created_at     TEXT NOT NULL
                )
            """)
            self.conn.commit()

    def ensure_loyalty_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS customers (
                    plate          TEXT PRIMARY KEY,
                    name           TEXT,
                    phone          TEXT,
                    email          TEXT DEFAULT '',
                    visit_count    INTEGER DEFAULT 0,
                    points         INTEGER DEFAULT 0,
                    is_vip         INTEGER DEFAULT 0,
                    last_visit     TEXT
                )
            """)
            self.conn.commit()

    def ensure_payment_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS payments (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate      TEXT    NOT NULL,
                    amount     REAL    NOT NULL,
                    method     TEXT    NOT NULL,
                    reference  TEXT    NOT NULL,
                    status     TEXT    NOT NULL,
                    created_at TEXT    NOT NULL,
                    session_id INTEGER
                )
            """)
            self.conn.commit()

    def ensure_location_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS parking_locations (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    name          TEXT NOT NULL,
                    address       TEXT,
                    total_floors  INTEGER,
                    total_slots   INTEGER,
                    lat           REAL,
                    lng           REAL,
                    manager_name  TEXT,
                    manager_phone TEXT,
                    active        INTEGER DEFAULT 1,
                    created_at    TEXT NOT NULL
                )
            """)
            
            # Add location_id to existing tables
            tables_to_alter = ["sessions", "bookings", "alerts"]
            for table in tables_to_alter:
                try:
                    cur.execute(f"ALTER TABLE {table} ADD COLUMN location_id INTEGER DEFAULT 1")
                except sqlite3.OperationalError:
                    pass
                    
            # Recreate heatmap to include location_id in primary key
            try:
                cur.execute("SELECT location_id FROM heatmap LIMIT 1")
            except sqlite3.OperationalError:
                cur.execute("ALTER TABLE heatmap RENAME TO heatmap_old")
                cur.execute("""
                    CREATE TABLE heatmap (
                        location_id INTEGER DEFAULT 1,
                        floor       INTEGER NOT NULL,
                        slot        INTEGER NOT NULL,
                        usage_count INTEGER DEFAULT 0,
                        PRIMARY KEY (location_id, floor, slot)
                    )
                """)
                cur.execute("INSERT INTO heatmap (floor, slot, usage_count) SELECT floor, slot, usage_count FROM heatmap_old")
                cur.execute("DROP TABLE heatmap_old")
            
            self.conn.commit()

    def ensure_ev_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ev_stations (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    floor         INTEGER NOT NULL,
                    slot          INTEGER NOT NULL,
                    charger_type  TEXT NOT NULL,
                    status        TEXT DEFAULT 'available',
                    current_plate TEXT,
                    charge_start  TEXT,
                    charge_kw     REAL DEFAULT 0.0,
                    price_per_kwh REAL DEFAULT 0.0,
                    created_at    TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS ev_sessions (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    station_id     INTEGER NOT NULL,
                    plate          TEXT NOT NULL,
                    start_time     TEXT NOT NULL,
                    end_time       TEXT,
                    energy_kwh     REAL DEFAULT 0.0,
                    cost_egp       REAL DEFAULT 0.0,
                    payment_method TEXT,
                    payment_ref    TEXT
                )
            """)
            self.conn.commit()

    def ensure_b2b_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS companies (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    name            TEXT NOT NULL,
                    contact_name    TEXT,
                    contact_phone   TEXT,
                    contact_email   TEXT,
                    monthly_slots   INTEGER DEFAULT 0,
                    start_date      TEXT,
                    end_date        TEXT,
                    price_per_month REAL DEFAULT 0.0,
                    active          INTEGER DEFAULT 1,
                    created_at      TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS company_plates (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id    INTEGER NOT NULL,
                    plate         TEXT NOT NULL,
                    employee_name TEXT,
                    active        INTEGER DEFAULT 1,
                    added_at      TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS company_invoices (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id     INTEGER NOT NULL,
                    period_start   TEXT NOT NULL,
                    period_end     TEXT NOT NULL,
                    total_slots    INTEGER DEFAULT 0,
                    total_sessions INTEGER DEFAULT 0,
                    amount_egp     REAL DEFAULT 0.0,
                    status         TEXT DEFAULT 'draft',
                    created_at     TEXT NOT NULL
                )
            """)
            self.conn.commit()

    # ══════════════════════════════════════════════════════════════════════════
    #   SESSION WRITES
    # ══════════════════════════════════════════════════════════════════════════

    def log_entry(self, plate, floor, slot, is_vip=0, vtype='car'):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO sessions (plate, floor, slot, entry_time, is_vip, vehicle_type)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (plate, floor, slot, _now(), is_vip, vtype))
            self.conn.commit()
            return cur.lastrowid

    def log_exit(self, plate: str, fee_per_hour: float = 5.0):
        """
        Record a car exiting — calculates the fee internally.
        Use this only when BillingManager is NOT involved.
        For full billing flow use log_exit_with_fee() instead.

        Returns
        -------
        (duration_minutes, fee) : (int, float)
            (0, 0.0) if no open session is found for the plate.
        """
        now = _now()
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT id, entry_time FROM sessions "
                "WHERE plate = ? AND exit_time IS NULL "
                "ORDER BY id DESC LIMIT 1",
                (plate,),
            )
            row = cur.fetchone()
            if not row:
                return 0, 0.0

            entry_dt   = datetime.strptime(row["entry_time"], _FMT)
            exit_dt    = datetime.strptime(now, _FMT)
            duration_m = max(1, int((exit_dt - entry_dt).total_seconds() / 60))
            fee        = round((duration_m / 60) * fee_per_hour, 2)

            cur.execute(
                "UPDATE sessions SET exit_time = ?, fee = ? WHERE id = ?",
                (now, fee, row["id"]),
            )
            self.conn.commit()
            self.update_customer_visit(plate)
            return duration_m, fee

    def log_exit_with_fee(self, plate: str, fee: float, exit_time: str = None, rating: int = 0):
        """
        Record a car exiting with a pre-calculated fee from BillingManager or PricingEngine.
        
        Parameters
        ----------
        plate     : licence plate
        fee       : pre-calculated fee in EGP
        exit_time : optional ISO timestamp string; defaults to now
        rating    : optional 1-5 star rating

        Returns
        -------
        (duration_minutes, fee) : (int, float)
        """
        now = exit_time or _now()
        with self._lock:
            try:
                cur = self.conn.cursor()
                cur.execute(
                    "SELECT id, entry_time FROM sessions "
                    "WHERE plate = ? AND exit_time IS NULL "
                    "ORDER BY id DESC LIMIT 1",
                    (plate,),
                )
                row = cur.fetchone()
                if not row:
                    return 0, fee

                entry_dt   = datetime.strptime(row["entry_time"], _FMT)
                exit_dt    = datetime.strptime(now, _FMT)
                duration_m = max(1, int((exit_dt - entry_dt).total_seconds() / 60))

                cur.execute(
                    "UPDATE sessions SET exit_time = ?, fee = ?, rating = ? WHERE id = ?",
                    (now, fee, rating, row["id"]),
                )
                self.conn.commit()
                self.update_customer_visit(plate)
                return duration_m, fee
            except Exception as e:
                self.conn.rollback()
                print(f"[DB Error] log_exit_with_fee failed: {e}")
                raise


    # ══════════════════════════════════════════════════════════════════════════
    #   SESSION READS
    # ══════════════════════════════════════════════════════════════════════════

    def get_open_session(self, plate: str):
        """
        Return the currently active (not yet exited) session for a plate.

        Returns
        -------
        sqlite3.Row with columns (id, plate, floor, slot, entry_time, is_vip)
        or None if the plate is not currently parked.
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT id, plate, floor, slot, entry_time, is_vip, vehicle_type "
                "FROM sessions "
                "WHERE plate = ? AND exit_time IS NULL "
                "ORDER BY id DESC LIMIT 1",
                (plate,),
            )
            return cur.fetchone()

    def get_open_session_by_slot(self, floor: int, slot: int):
        """
        Return the active session for a specific (floor, slot) — used when
        plate is unknown (e.g. sensor exit without plate ID).

        Returns
        -------
        sqlite3.Row with columns (id, plate, floor, slot, entry_time, is_vip)
        or None if no open session exists for that slot.
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT id, plate, floor, slot, entry_time, is_vip, vehicle_type "
                "FROM sessions "
                "WHERE floor = ? AND slot = ? AND exit_time IS NULL "
                "ORDER BY id DESC LIMIT 1",
                (floor, slot),
            )
            return cur.fetchone()

    def get_all_open_sessions(self):
        """Return all sessions currently inside the parking."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM sessions WHERE exit_time IS NULL")
            return [dict(r) for r in cur.fetchall()]

    def close_all_open_sessions(self):
        """Force close all open sessions by setting exit_time to now (for cleanup)."""
        from datetime import datetime
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("UPDATE sessions SET exit_time = ?, fee = 0.0 WHERE exit_time IS NULL", (now,))
            self.conn.commit()

    def get_recent_sessions(self, limit: int = 50):
        """Return the most recent completed sessions (exit_time IS NOT NULL)."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT plate, floor, slot, entry_time, exit_time, fee, is_vip "
                "FROM sessions WHERE exit_time IS NOT NULL "
                "ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            return cur.fetchall()

    def get_last_completed_session(self, plate: str):
        """
        Return the most recent completed session for a specific plate.
        Used by the Billing tab to generate a receipt for the last visit.

        Returns
        -------
        sqlite3.Row or None
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT plate, floor, slot, entry_time, exit_time, fee, is_vip "
                "FROM sessions "
                "WHERE plate = ? AND exit_time IS NOT NULL "
                "ORDER BY id DESC LIMIT 1",
                (plate,),
            )
            return cur.fetchone()

    def get_total_revenue(self) -> float:
        """Sum of all fees for completed sessions (all time)."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT COALESCE(SUM(fee), 0) FROM sessions WHERE exit_time IS NOT NULL"
            )
            return round(cur.fetchone()[0], 2)

    def get_stats(self) -> dict:
        """
        Return a summary dict used by the Dashboard tab and KPI cards.

        Returns
        -------
        {
          "total_entries" : int,
          "total_exits"   : int,
          "avg_duration"  : float,   # minutes
          "revenue"       : float,   # EGP
        }
        """
        with self._lock:
            cur = self.conn.cursor()

            cur.execute("SELECT COUNT(*) FROM sessions")
            total = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NOT NULL")
            exits = cur.fetchone()[0]

            cur.execute(
                "SELECT COALESCE(AVG("
                "  CAST((strftime('%s', exit_time) - strftime('%s', entry_time)) AS REAL) / 60"
                "), 0) FROM sessions WHERE exit_time IS NOT NULL"
            )
            avg = round(cur.fetchone()[0], 1)

            cur.execute("SELECT COALESCE(SUM(fee), 0) FROM sessions")
            rev = round(cur.fetchone()[0], 2)

            return {
                "total_entries": total,
                "total_exits":   exits,
                "avg_duration":  avg,
                "revenue":       rev,
            }

    def get_hourly_entries(self) -> dict:
        """
        Return entry counts grouped by hour of day.
        Used by OccupancyPredictor to train the ML model.

        Returns
        -------
        {hour_int: count_int, ...}   e.g. {8: 12, 9: 18, 14: 7}
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT strftime('%H', entry_time) AS hour, COUNT(*) AS cnt "
                "FROM sessions GROUP BY hour ORDER BY hour"
            )
            return {int(r["hour"]): r["cnt"] for r in cur.fetchall()}

    # ── Filtered / date-scoped queries (used by Billing tab) ──────────────────

    def get_sessions_by_date(self, date_str: str = None, plate_filter: str = None):
        """
        Return all sessions whose entry_time falls on a given date.

        Parameters
        ----------
        date_str     : 'YYYY-MM-DD' string; defaults to today
        plate_filter : optional partial plate string for search (LIKE %filter%)

        Returns
        -------
        list of sqlite3.Row
        """
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            cur = self.conn.cursor()
            if plate_filter:
                cur.execute(
                    "SELECT plate, floor, slot, entry_time, exit_time, fee, is_vip "
                    "FROM sessions "
                    "WHERE date(entry_time) = ? AND plate LIKE ? "
                    "ORDER BY entry_time",
                    (date_str, f"%{plate_filter}%"),
                )
            else:
                cur.execute(
                    "SELECT plate, floor, slot, entry_time, exit_time, fee, is_vip "
                    "FROM sessions "
                    "WHERE date(entry_time) = ? "
                    "ORDER BY entry_time",
                    (date_str,),
                )
            return cur.fetchall()

    def get_daily_summary(self, date_str: str = None) -> dict:
        """
        Aggregate stats for a single day.
        Used by the Billing tab daily summary panel.

        Returns
        -------
        {
          "date"         : str,
          "entries"      : int,
          "exits"        : int,
          "revenue"      : float,
          "avg_duration" : float,   # minutes
        }
        """
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            cur = self.conn.cursor()

            cur.execute(
                "SELECT COUNT(*) FROM sessions WHERE date(entry_time) = ?",
                (date_str,),
            )
            entries = cur.fetchone()[0]

            cur.execute(
                "SELECT COUNT(*) FROM sessions "
                "WHERE date(entry_time) = ? AND exit_time IS NOT NULL",
                (date_str,),
            )
            exits = cur.fetchone()[0]

            cur.execute(
                "SELECT COALESCE(SUM(fee), 0) FROM sessions "
                "WHERE date(entry_time) = ? AND exit_time IS NOT NULL",
                (date_str,),
            )
            revenue = round(cur.fetchone()[0], 2)

            cur.execute(
                "SELECT COALESCE(AVG("
                "  CAST((strftime('%s', exit_time) - strftime('%s', entry_time)) AS REAL) / 60"
                "), 0) FROM sessions "
                "WHERE date(entry_time) = ? AND exit_time IS NOT NULL",
                (date_str,),
            )
            avg = round(cur.fetchone()[0], 1)

            return {
                "date":         date_str,
                "entries":      entries,
                "exits":        exits,
                "revenue":      revenue,
                "avg_duration": avg,
            }

    def get_weekly_revenue(self) -> dict:
        """
        Return daily revenue totals for the past 7 days.
        Used by the Excel export weekly-revenue sheet.

        Returns
        -------
        {"YYYY-MM-DD": revenue_float, ...}  ordered by date ascending
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT date(entry_time) AS day, COALESCE(SUM(fee), 0) AS rev "
                "FROM sessions "
                "WHERE exit_time IS NOT NULL "
                "  AND date(entry_time) >= date('now', '-6 days') "
                "GROUP BY day ORDER BY day"
            )
            return {r["day"]: round(r["rev"], 2) for r in cur.fetchall()}

    # ── Advanced history query (used by History tab with filters) ─────────────

    def get_sessions_filtered(
        self,
        plate_filter: str = None,
        from_date:    str = None,
        to_date:      str = None,
        limit:        int = 200,
    ):
        """
        Flexible query for the History tab search bar.
        All parameters are optional — omit any to skip that filter.

        Parameters
        ----------
        plate_filter : partial plate string (LIKE match)
        from_date    : 'YYYY-MM-DD' lower bound (inclusive)
        to_date      : 'YYYY-MM-DD' upper bound (inclusive)
        limit        : max rows returned (default 200)

        Returns
        -------
        list of sqlite3.Row  with columns:
            rowid, plate, floor, slot, entry_time, exit_time, fee, is_vip
        """
        query  = (
            "SELECT rowid, plate, floor, slot, entry_time, exit_time, fee, is_vip "
            "FROM sessions WHERE exit_time IS NOT NULL"
        )
        params = []

        if plate_filter:
            query  += " AND plate LIKE ?"
            params.append(f"%{plate_filter}%")
        if from_date:
            query  += " AND date(entry_time) >= ?"
            params.append(from_date)
        if to_date:
            query  += " AND date(entry_time) <= ?"
            params.append(to_date)

        query += " ORDER BY rowid DESC LIMIT ?"
        params.append(limit)

        with self._lock:
            cur = self.conn.cursor()
            cur.execute(query, params)
            return cur.fetchall()

    # ══════════════════════════════════════════════════════════════════════════
    #   HEATMAP
    # ══════════════════════════════════════════════════════════════════════════

    def increment_heatmap(self, floor: int, slot: int):
        """Add 1 to the usage counter for a specific (floor, slot) cell."""
        with self._lock:
            self.conn.execute(
                "UPDATE heatmap SET usage_count = usage_count + 1 "
                "WHERE floor = ? AND slot = ?",
                (floor, slot),
            )
            self.conn.commit()

    def get_heatmap(self) -> defaultdict:
        """
        Return the full heatmap as a nested defaultdict.

        Returns
        -------
        defaultdict(lambda: defaultdict(int))
            Access as: data[floor][slot] → usage_count
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT floor, slot, usage_count FROM heatmap")
            result = defaultdict(lambda: defaultdict(int))
            for row in cur.fetchall():
                result[row["floor"]][row["slot"]] = row["usage_count"]
            return result

    def reset_heatmap(self):
        """Zero all heatmap counters (does NOT delete rows)."""
        with self._lock:
            self.conn.execute("UPDATE heatmap SET usage_count = 0")
            self.conn.commit()

    # ══════════════════════════════════════════════════════════════════════════
    #   BOOKINGS
    # ══════════════════════════════════════════════════════════════════════════

    def add_booking(
        self,
        plate:     str,
        floor:     int,
        slot:      int,
        arrive:    str,
        depart:    str,
        confirmed: bool,
        source:    str = "Manual"
    ) -> int:
        """
        Save a pre-booking record.

        Parameters
        ----------
        plate     : licence plate
        floor     : assigned floor (None if no slot found)
        slot      : assigned slot  (None if no slot found)
        arrive    : arrival time string "HH:MM"
        depart    : departure time string "HH:MM"
        confirmed : True if a slot was successfully reserved
        source    : Source of booking (Manual, Web, Mobile)

        Returns
        -------
        int : new booking row id
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "INSERT INTO bookings "
                "(plate, floor, slot, arrive_time, depart_time, created_at, confirmed, source) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (plate, floor, slot, arrive, depart, _now(), 1 if confirmed else 0, source),
            )
            self.conn.commit()
            return cur.lastrowid

    def get_bookings(self, limit: int = 30):
        """
        Return the most recent bookings ordered newest-first.

        Returns
        -------
        list of sqlite3.Row with columns:
            plate, floor, slot, arrive_time, depart_time, confirmed, created_at, source
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT plate, floor, slot, arrive_time, depart_time, confirmed, created_at, source "
                "FROM bookings ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            return cur.fetchall()

    # ══════════════════════════════════════════════════════════════════════════
    #   ALERTS
    # ══════════════════════════════════════════════════════════════════════════

    def log_alert(self, message: str, alert_type: str = "INFO"):
        """
        Persist a system alert.

        Parameters
        ----------
        message    : human-readable description
        alert_type : "INFO" | "HIGH_OCC" | "VIP" | "ERR"
        """
        with self._lock:
            self.conn.execute(
                "INSERT INTO alerts (message, alert_time, alert_type) VALUES (?, ?, ?)",
                (message, _now(), alert_type),
            )
            self.conn.commit()

    def get_alerts(self, limit: int = 20):
        """
        Return the most recent alerts ordered newest-first.

        Returns
        -------
        list of sqlite3.Row with columns: message, alert_time, alert_type
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT message, alert_time, alert_type "
                "FROM alerts ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            return cur.fetchall()

    # ══════════════════════════════════════════════════════════════════════════
    #   MAINTENANCE
    # ══════════════════════════════════════════════════════════════════════════

    def clear_all_sessions(self):
        """
        Delete every session record.
        Called from the History tab "Clear All Sessions" button.
        Heatmap and bookings are NOT affected.
        """
        with self._lock:
            self.conn.execute("DELETE FROM sessions")
            self.conn.commit()
        ################

    def log_pricing_decision(self, plate, entry_time, exit_time,
                              occupancy_pct, tier, multiplier,
                              base_fee, final_fee, discounts_json):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            self.conn.execute(
                """INSERT INTO pricing_log
                   (plate, entry_time, exit_time, occupancy_pct, tier,
                    multiplier, base_fee, final_fee, discounts, logged_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (plate, entry_time, exit_time, occupancy_pct, tier,
                 multiplier, base_fee, final_fee, discounts_json, now)
            )
            self.conn.commit()

    def get_pricing_history(self, days=7):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT date(logged_at) as day,
                       AVG(multiplier)    as avg_mult,
                       AVG(occupancy_pct) as avg_occ,
                       SUM(final_fee)     as total_rev,
                       COUNT(*)           as count
                FROM pricing_log
                WHERE date(logged_at) >= date('now', ?)
                GROUP BY day ORDER BY day
            """, (f"-{days} days",))
            return cur.fetchall()

    def get_loyalty_visits(self, plate, days=7):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT COUNT(*) FROM sessions
                WHERE plate=? AND exit_time IS NOT NULL
                AND date(entry_time) >= date('now', ?)
            """, (plate, f"-{days} days"))
            return cur.fetchone()[0]

    def has_confirmed_booking(self, plate):
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE plate=? AND confirmed=1
                AND date(created_at)=?
            """, (plate, today))
            return cur.fetchone()[0] > 0
        

        ###########

    

    def get_pricing_history_full(self, days: int = 30) -> list:
        """
        Return every row in pricing_log for the last N days.
        Used by the pricing tab export functions.

        Parameters
        ----------
        days : number of calendar days to look back (default 30)

        Returns
        -------
        list of dicts with keys:
            plate, entry_time, exit_time, tier, multiplier,
            base_fee, final_fee, discounts, logged_at
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT plate, entry_time, exit_time, tier, multiplier,
                       base_fee, final_fee, discounts, logged_at
                FROM pricing_log
                WHERE date(logged_at) >= date('now', ?)
                ORDER BY logged_at DESC
            """, (f"-{days} days",))
            return [dict(r) for r in cur.fetchall()]

    def register_customer(self, plate: str, name: str, phone: str, email: str = "", is_vip: int = 0):
        with self._lock:
            cur = self.conn.cursor()
            p_val = plate.strip().upper() if plate else ""
            n_val = name.strip() if name else ""
            ph_val = phone.strip() if phone else ""
            e_val = email.strip() if email else ""
            
            cur.execute("""
                INSERT INTO customers (plate, name, phone, email, is_vip)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(plate) DO UPDATE SET
                    name = excluded.name,
                    phone = excluded.phone,
                    email = excluded.email,
                    is_vip = excluded.is_vip
            """, (p_val, n_val, ph_val, e_val, is_vip))
            self.conn.commit()

    def update_customer(self, plate: str, name: str = None, phone: str = None, email: str = None):
        """
        Update an existing customer's name / phone / email.
        Only the fields that are not None will be updated.
        Used by the camera smart-entry popup when the operator fills in
        registration data for a newly detected plate.
        """
        with self._lock:
            cur = self.conn.cursor()
            # Build SET clause dynamically
            fields, values = [], []
            if name  is not None: fields.append("name = ?");  values.append(name.strip())
            if phone is not None: fields.append("phone = ?"); values.append(phone.strip())
            if email is not None: fields.append("email = ?"); values.append(email.strip())
            if not fields:
                return  # nothing to do
            values.append(plate.strip().upper())
            cur.execute(
                f"UPDATE customers SET {', '.join(fields)} WHERE plate = ?",
                values
            )
            self.conn.commit()

    def update_customer_visit(self, plate: str):

        """Increment visit count and update last visit time for a plate."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("INSERT OR IGNORE INTO customers (plate, visit_count) VALUES (?, 0)", (plate,))
            cur.execute("""
                UPDATE customers 
                SET visit_count = visit_count + 1, 
                    last_visit = ?,
                    points = points + 10
                WHERE plate = ?
            """, (_now(), plate))
            self.conn.commit()

    def get_customer(self, plate: str):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM customers WHERE plate = ?", (plate,))
            return cur.fetchone()

    def add_valet_record(self, plate: str, driver: str, key_tag: str, notes: str = ""):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO valet_records (plate, driver_name, key_tag, status, notes, created_at)
                VALUES (?, ?, ?, 'parked', ?, ?)
            """, (plate, driver, key_tag, notes, _now()))
            self.conn.commit()
            return cur.lastrowid

    def get_active_valet(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM valet_records WHERE status != 'delivered' ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]

    def update_valet_status(self, record_id: int, status: str):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("UPDATE valet_records SET status = ? WHERE id = ?", (status, record_id))
            self.conn.commit()

    def log_maintenance(self, item, desc, cost):
        with self._lock:
            self.conn.execute("""
                INSERT INTO maintenance_log (item, description, cost, logged_at)
                VALUES (?, ?, ?, ?)
            """, (item, desc, cost, _now()))
            self.conn.commit()

    def get_maintenance_logs(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM maintenance_log ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]

    def start_shift(self, user):
        with self._lock:
            self.conn.execute("INSERT INTO shifts (user_name, start_time) VALUES (?, ?)", (user, _now()))
            self.conn.commit()



    def get_shifts(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM shifts ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]

    def authenticate_user(self, username, password):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT role FROM system_users WHERE username=? AND password=?", (username, password))
            row = cur.fetchone()
            return row['role'] if row else None

    def get_system_users(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT username, role FROM system_users")
            return [dict(r) for r in cur.fetchall()]

    def add_system_user(self, username, password, role):
        with self._lock:
            try:
                self.conn.execute("INSERT INTO system_users (username, password, role) VALUES (?, ?, ?)", (username, password, role))
                self.conn.commit()
                return True
            except: return False

    def delete_system_user(self, username):
        with self._lock:
            if username == 'admin': return False # Prevent self-delete
            self.conn.execute("DELETE FROM system_users WHERE username=?", (username,))
            self.conn.commit()
            return True

    def get_avg_rating(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT AVG(rating) FROM sessions WHERE rating > 0")
            val = cur.fetchone()[0]
            return round(val, 1) if val else 0.0

    # ══════════════════════════════════════════════════════════════════════════
    #   QR GATE & MESSAGING HELPERS
    # ══════════════════════════════════════════════════════════════════════════

    def has_confirmed_booking(self, plate: str) -> bool:
        """
        Return True if the plate has an active confirmed booking in the system.
        Used by the QR gate to allow/deny entry.
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT id FROM bookings "
                "WHERE plate = ? AND confirmed = 1 "
                "  AND datetime(arrive_time) <= datetime('now', '+30 minutes') "
                "  AND datetime(depart_time)  >= datetime('now', '-30 minutes') "
                "LIMIT 1",
                (plate,),
            )
            return cur.fetchone() is not None

    def get_all_customers_with_email(self) -> list:
        """
        Return all customers that have a non-empty email address.
        Used for broadcast messaging.
        """
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT plate, name, phone, email, visit_count, points, is_vip "
                "FROM customers "
                "WHERE email IS NOT NULL AND email != '' "
                "ORDER BY plate"
            )
            return [dict(r) for r in cur.fetchall()]

    def get_customer_sessions(self, plate: str, limit: int = 10) -> list:
        """Return the last N completed sessions for a plate (for invoice)."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT plate, floor, slot, entry_time, exit_time, fee, vehicle_type "
                "FROM sessions "
                "WHERE plate = ? AND exit_time IS NOT NULL "
                "ORDER BY id DESC LIMIT ?",
                (plate, limit),
            )
            return [dict(r) for r in cur.fetchall()]

    def update_customer_email(self, plate: str, email: str) -> None:
        """Update the email address for a customer."""
        with self._lock:
            self.conn.execute(
                "UPDATE customers SET email = ? WHERE plate = ?",
                (email.strip(), plate.strip().upper()),
            )
            self.conn.commit()

    # ── Web Users ─────────────────────────────────────────────────────────────
    def create_web_user(self, email: str, password_hash: str, plate: str, name: str, phone: str):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO web_users (email, password, plate, name, phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (email, password_hash, plate, name, phone, _now()))
            self.conn.commit()
            return cur.lastrowid

    def get_web_user_by_email(self, email: str):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM web_users WHERE email = ?", (email,))
            row = cur.fetchone()
            return dict(row) if row else None

    def update_web_user(self, email: str, name: str, phone: str, plate: str):
        with self._lock:
            self.conn.execute("""
                UPDATE web_users SET name = ?, phone = ?, plate = ? WHERE email = ?
            """, (name, phone, plate, email))
            # Also sync with customers table
            if plate:
                self.conn.execute("""
                    INSERT OR IGNORE INTO customers (plate, name, phone, email) 
                    VALUES (?, ?, ?, ?)
                """, (plate, name, phone, email))
                self.conn.execute("""
                    UPDATE customers SET name = ?, phone = ?, email = ? WHERE plate = ?
                """, (name, phone, email, plate))
            self.conn.commit()

    def update_web_user_password(self, email: str, password_hash: str):
        with self._lock:
            self.conn.execute("UPDATE web_users SET password = ? WHERE email = ?", (password_hash, email))
            self.conn.commit()

    def close(self):
        """Close the SQLite connection. Call on app shutdown."""
        with self._lock:
            self.conn.close()

    def get_building_state(self, for_datetime=None):
        """
        Returns a dict representation of the building occupancy for ai_route.
        If for_datetime is provided (ISO string or datetime), it considers 
        reservations active at that specific time.
        """
        from config import NUM_FLOORS, NUM_SLOTS
        from datetime import datetime
        
        if for_datetime is None:
            target_dt = datetime.now()
        elif isinstance(for_datetime, str):
            try:
                target_dt = datetime.strptime(for_datetime, "%Y-%m-%d %H:%M:%S")
            except:
                target_dt = datetime.strptime(for_datetime, "%Y-%m-%d %H:%M")
        else:
            target_dt = for_datetime
            
        target_str = target_dt.strftime("%Y-%m-%d %H:%M:%S")
        
        building = {f: {s: {"status": "FREE", "plate": None, "reserved": False} for s in range(1, NUM_SLOTS + 1)} for f in range(1, NUM_FLOORS + 1)}
        
        with self._lock:
            cur = self.conn.cursor()
            # 1. Current active sessions (block them for the whole day to prevent same-day overlap)
            if target_dt.date() == datetime.now().date():
                cur.execute("SELECT floor, slot, plate FROM sessions WHERE exit_time IS NULL")
                for row in cur.fetchall():
                    f, s, p = row['floor'], row['slot'], row['plate']
                    if f in building and s in building[f]:
                        building[f][s].update({"status": "OCCUPIED", "plate": p})
            
            # 2. Confirmed bookings that overlap with target_str
            # A booking overlaps if: arrive <= target AND depart >= target
            cur.execute("""
                SELECT floor, slot FROM bookings 
                WHERE confirmed = 1 
                AND arrive_time <= ? AND depart_time >= ?
            """, (target_str, target_str))
            
            for row in cur.fetchall():
                f, s = row['floor'], row['slot']
                if f in building and s in building[f]:
                    building[f][s]["reserved"] = True
                    if building[f][s]["status"] == "FREE":
                        building[f][s]["status"] = "RESERVED"
                        
        return building

    def ensure_whatsapp_tables(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS whatsapp_logs (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone      TEXT NOT NULL,
                    message    TEXT NOT NULL,
                    pdf_path   TEXT,
                    sent_at    TEXT NOT NULL,
                    status     TEXT DEFAULT 'Success'
                )
            """)
            self.conn.commit()

    def log_whatsapp(self, phone: str, message: str, pdf_path: str = None, status: str = "Success"):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO whatsapp_logs (phone, message, pdf_path, sent_at, status)
                VALUES (?, ?, ?, ?, ?)
            """, (phone, message, pdf_path, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), status))
            self.conn.commit()

    def get_whatsapp_logs(self, limit: int = 100):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM whatsapp_logs ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(row) for row in cur.fetchall()]
