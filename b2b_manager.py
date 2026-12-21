"""
b2b_manager.py
Manages corporate B2B subscriptions, company plates, and invoicing.
"""

from database import ParkingDB
from datetime import datetime

class B2BManager:
    def __init__(self, db: ParkingDB):
        self.db = db

    def register_company(self, name: str, contact_name: str, contact_phone: str, contact_email: str, monthly_slots: int, price: float) -> int:
        start_date = datetime.now().strftime("%Y-%m-%d")
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                INSERT INTO companies (name, contact_name, contact_phone, contact_email, monthly_slots, start_date, price_per_month, active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """, (name, contact_name, contact_phone, contact_email, monthly_slots, start_date, price, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.db.conn.commit()
            return cur.lastrowid

    def add_company_plate(self, company_id: int, plate: str, employee_name: str) -> int:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                INSERT INTO company_plates (company_id, plate, employee_name, active, added_at)
                VALUES (?, ?, ?, 1, ?)
            """, (company_id, plate, employee_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.db.conn.commit()
            return cur.lastrowid

    def get_company_plates(self, company_id: int) -> list:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM company_plates WHERE company_id = ? AND active = 1", (company_id,))
            return [dict(r) for r in cur.fetchall()]

    def get_company_usage(self, company_id: int, from_date: str = None, to_date: str = None) -> list:
        # Get plates
        plates = [p['plate'] for p in self.get_company_plates(company_id)]
        if not plates:
            return []
            
        placeholders = ",".join("?" * len(plates))
        query = f"SELECT plate, COUNT(*) as sessions, SUM(fee) as amount FROM sessions WHERE plate IN ({placeholders}) AND exit_time IS NOT NULL"
        params = list(plates)
        
        if from_date:
            query += " AND date(entry_time) >= ?"
            params.append(from_date)
        if to_date:
            query += " AND date(entry_time) <= ?"
            params.append(to_date)
            
        query += " GROUP BY plate"
        
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]

    def get_all_companies(self) -> list:
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                SELECT c.*, 
                (SELECT COUNT(*) FROM company_plates cp WHERE cp.company_id = c.id AND cp.active=1) as active_plates
                FROM companies c
                WHERE c.active = 1
            """)
            return [dict(r) for r in cur.fetchall()]

    def update_company(self, company_id: int, name: str, contact_name: str, contact_phone: str, contact_email: str, monthly_slots: int, price: float, start_date: str, end_date: str):
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                UPDATE companies 
                SET name=?, contact_name=?, contact_phone=?, contact_email=?, monthly_slots=?, price_per_month=?, start_date=?, end_date=?
                WHERE id=?
            """, (name, contact_name, contact_phone, contact_email, monthly_slots, price, start_date, end_date, company_id))
            self.db.conn.commit()

    def delete_company(self, company_id: int):
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("UPDATE companies SET active = 0 WHERE id = ?", (company_id,))
            self.db.conn.commit()

    def delete_company_plate(self, company_id: int, plate: str):
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("UPDATE company_plates SET active = 0 WHERE company_id = ? AND plate = ?", (company_id, plate))
            self.db.conn.commit()

    def generate_company_invoice(self, company_id: int, period_start: str, period_end: str) -> dict:
        # get company
        companies = [c for c in self.get_all_companies() if c['id'] == company_id]
        if not companies: return {}
        company = companies[0]
        
        usage = self.get_company_usage(company_id, period_start, period_end)
        total_sessions = sum(u['sessions'] for u in usage)
        
        # Base price per month
        amount_egp = company.get('price_per_month', 0.0)
        
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("""
                INSERT INTO company_invoices (company_id, period_start, period_end, total_slots, total_sessions, amount_egp, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'draft', ?)
            """, (company_id, period_start, period_end, company.get('monthly_slots', 0), total_sessions, amount_egp, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.db.conn.commit()
            invoice_id = cur.lastrowid
            
        return {
            "id": invoice_id,
            "period_start": period_start,
            "period_end": period_end,
            "amount_egp": amount_egp,
            "total_sessions": total_sessions
        }
