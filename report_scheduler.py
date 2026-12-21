"""
report_scheduler.py
Background daemon for auto-generating reports using apscheduler.
"""

import os
import threading
from datetime import datetime
import calendar

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    APSCHEDULER_AVAILABLE = True
except ImportError:
    APSCHEDULER_AVAILABLE = False

from database import ParkingDB
from billing import BillingManager, generate_weekly_report_pdf, generate_monthly_report_pdf
from config import REPORTS_DIR, REPORT_SCHEDULE_WEEKLY, REPORT_SCHEDULE_MONTHLY

class ReportScheduler:
    """
    Runs in a background daemon thread.
    Checks if a report is due.
    Generates PDF and saves to reports/ folder.
    Optionally sends via WhatsApp/Telegram.
    """
    
    REPORT_TYPES = ["daily", "weekly", "monthly", "b2b_invoice"]

    def __init__(self, db: ParkingDB = None, telegram=None, whatsapp=None):
        self.db = db or ParkingDB()
        self.telegram = telegram
        self.whatsapp = whatsapp
        self.scheduler = BackgroundScheduler() if APSCHEDULER_AVAILABLE else None
        if self.scheduler:
            self.scheduler.start()

            
    def schedule_report(self, report_type: str, destination: str):
        """
        destination: 'file' | 'whatsapp' | 'telegram' | 'all'
        """
        if not self.scheduler:
            self.db.log_alert("APScheduler not available, scheduling failed.", "ERR")
            return None
            
        hour_w, min_w = map(int, REPORT_SCHEDULE_WEEKLY.split(':'))
        hour_m, min_m = map(int, REPORT_SCHEDULE_MONTHLY.split(':'))
            
        if report_type == "daily":
            # runs at 23:55 every day
            job = self.scheduler.add_job(
                self._generate_daily_task, 
                trigger=CronTrigger(hour=23, minute=55),
                args=[destination],
                id=f"auto_daily_{destination}",
                replace_existing=True
            )
            return job.id
            
        elif report_type == "weekly":
            # runs every Sunday at 23:55
            job = self.scheduler.add_job(
                self._generate_weekly_task,
                trigger=CronTrigger(day_of_week='sun', hour=hour_w, minute=min_w),
                args=[destination],
                id=f"auto_weekly_{destination}",
                replace_existing=True
            )
            return job.id
            
        elif report_type == "monthly":
            # runs on last day of month at 23:55
            job = self.scheduler.add_job(
                self._generate_monthly_task,
                trigger=CronTrigger(day='last', hour=hour_m, minute=min_m),
                args=[destination],
                id=f"auto_monthly_{destination}",
                replace_existing=True
            )
            return job.id
            
        return None

    def run_now(self, report_type: str) -> str:
        """Manual trigger from GUI, returns file path"""
        if report_type == "daily":
            return self._generate_daily_task("file")
        elif report_type == "weekly":
            return self._generate_weekly_task("file")
        elif report_type == "monthly":
            return self._generate_monthly_task("file")
        elif report_type == "b2b_invoice":
            # Generate a general corporate usage report
            from b2b_manager import B2BManager
            b2b = B2BManager(self.db)
            companies = b2b.get_all_companies()
            if not companies: return ""
            # For "Manual Generation", we'll just pick the first one or generate a list
            # Better: Generate a summary of all companies
            from billing import export_company_report_pdf
            # Just as a placeholder for the "Manual" button, we pick the first company
            # or we could make a "Global B2B Report"
            path = export_company_report_pdf(companies[0], b2b.get_company_usage(companies[0]['id']))
            return path
        elif report_type == "shift_summary":
            # Export last shift
            shifts = self.db.get_shifts()
            if not shifts: return ""
            from billing import generate_db_history_excel
            return generate_db_history_excel(self.db.get_sessions_filtered(limit=100))
        return ""

    def get_scheduled_jobs(self) -> list:
        if not self.scheduler: return []
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": str(job.next_run_time)[:19] if job.next_run_time else "Paused"
            })
        return jobs

    def cancel_job(self, job_id: str):
        if not self.scheduler: return
        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass

    def stop(self):
        """Clean shutdown"""
        if self.scheduler:
            self.scheduler.shutdown()

    # --- Internal tasks ---

    def _generate_daily_task(self, destination: str) -> str:
        today = datetime.now().strftime("%Y-%m-%d")
        sessions = self.db.get_sessions_by_date(today)
        summary = self.db.get_daily_summary(today)
        path = BillingManager.generate_daily_report_pdf(today, sessions, summary)
        self._deliver(path, destination)
        return path or ""

    def _generate_weekly_task(self, destination: str) -> str:
        today = datetime.now()
        date_range = f"Last 7 Days (Ending {today.strftime('%Y-%m-%d')})"
        sessions = self.db.get_sessions_filtered(limit=1000)
        summary = self.db.get_stats()
        
        # New: Get weekly bookings
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM bookings ORDER BY id DESC LIMIT 50")
            bookings = [dict(r) for r in cur.fetchall()]
            
        # New: Get company usage
        from b2b_manager import B2BManager
        b2b = B2BManager(self.db)
        companies = b2b.get_all_companies()
        for c in companies:
            usage = b2b.get_company_usage(c['id'])
            c['total_sessions'] = sum(u['sessions'] for u in usage)
            
        path = generate_weekly_report_pdf(sessions, summary, date_range, bookings=bookings, company_usage=companies)
        self._deliver(path, destination)
        return path or ""

    def _generate_monthly_task(self, destination: str) -> str:
        month_str = datetime.now().strftime("%B %Y")
        sessions = self.db.get_sessions_filtered(limit=5000)
        summary = self.db.get_stats()
        
        # New: Get monthly bookings
        with self.db._lock:
            cur = self.db.conn.cursor()
            cur.execute("SELECT * FROM bookings ORDER BY id DESC LIMIT 200")
            bookings = [dict(r) for r in cur.fetchall()]

        # New: Get company usage
        from b2b_manager import B2BManager
        b2b = B2BManager(self.db)
        companies = b2b.get_all_companies()
        for c in companies:
            usage = b2b.get_company_usage(c['id'])
            c['total_sessions'] = sum(u['sessions'] for u in usage)
            
        path = generate_monthly_report_pdf(sessions, summary, month_str, bookings=bookings, company_usage=companies)
        self._deliver(path, destination)
        return path or ""

    def _deliver(self, path: str, destination: str):
        if not path or not os.path.exists(path):
            return
            
        filename = os.path.basename(path)
        msg = f"Scheduled Report Generated: {filename}"

        if destination in ["whatsapp", "all"]:
            self.db.log_alert(f"{msg}. Sent via WhatsApp.", "INFO")
            # WhatsApp media sending is more complex with Twilio (requires URL)
            # For now, we just send a text alert
            if hasattr(self, 'whatsapp') and self.whatsapp:
                self.whatsapp.send(f"New report available: {filename}")
            
        if destination in ["telegram", "all"]:
            self.db.log_alert(f"{msg}. Sent via Telegram.", "INFO")
            if hasattr(self, 'telegram') and self.telegram:
                self.telegram.send_document(path, caption=msg)

