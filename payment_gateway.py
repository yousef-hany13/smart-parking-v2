"""
payment_gateway.py
Handles external payment integrations (Fawry, Vodafone Cash).
"""

import requests
import hashlib
import time
from dataclasses import dataclass
from datetime import datetime
from config import FAWRY_MERCHANT_CODE, FAWRY_SECURITY_KEY, VODAFONE_API_KEY, VODAFONE_MERCHANT, PAYMENT_SANDBOX

@dataclass
class PaymentResult:
    success: bool
    method: str
    amount: float
    reference: str
    timestamp: str
    receipt_url: str = ""

class PaymentGateway:
    PROVIDERS = ["fawry", "vodafone_cash", "visa", "instapay", "smart_wallet", "cash"]
    FAWRY_BASE_URL = "https://atfawry.fawrystaging.com" if PAYMENT_SANDBOX else "https://www.atfawry.com"

    @classmethod
    def generate_fawry_reference(cls, plate: str, amount: float) -> str:
        # Mock logic to return a 14 digit ref
        return f"{int(time.time())}{plate[-4:]}".zfill(14)[:14]

    @classmethod
    def create_fawry_order(cls, plate: str, amount: float, phone: str, description: str) -> dict:
        ref = cls.generate_fawry_reference(plate, amount)
        # Sandbox logic since we don't have real valid credentials usually
        return {
            "reference_number": ref,
            "status": "UNPAID",
            "payment_url": f"{cls.FAWRY_BASE_URL}/pay/{ref}"
        }

    @classmethod
    def check_fawry_status(cls, reference_number: str) -> dict:
        # Mocking check for demo
        return {"status": "PAID"}

    @classmethod
    def create_vodafone_request(cls, phone: str, amount: float, plate: str) -> dict:
        tx_id = f"VC-{int(time.time())}"
        return {
            "transaction_id": tx_id,
            "status": "PENDING"
        }

    @classmethod
    def check_vodafone_status(cls, transaction_id: str) -> dict:
        return {"status": "SUCCESS"}

    @classmethod
    def process_payment(cls, plate: str, amount: float, method: str, phone: str = "") -> PaymentResult:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if method == "fawry":
            order = cls.create_fawry_order(plate, amount, phone, "Parking Fee")
            status = cls.check_fawry_status(order["reference_number"])
            success = status["status"] == "PAID"
            return PaymentResult(success, method, amount, order["reference_number"], timestamp)
        elif method == "vodafone_cash":
            req = cls.create_vodafone_request(phone, amount, plate)
            status = cls.check_vodafone_status(req["transaction_id"])
            success = status["status"] == "SUCCESS"
            return PaymentResult(success, method, amount, req["transaction_id"], timestamp)
        elif method in ["visa", "instapay", "smart_wallet"]:
            # Logic for digital payments
            ref = f"{method.upper()[:3]}-{int(time.time())}"
            return PaymentResult(True, method, amount, ref, timestamp)
        else: # Cash
            return PaymentResult(True, "cash", amount, f"CASH-{int(time.time())}", timestamp)

    @classmethod
    def log_payment(cls, db, plate: str, result: PaymentResult):
        status_str = "SUCCESS" if result.success else "FAILED"
        with db._lock:
            cur = db.conn.cursor()
            cur.execute("""
                INSERT INTO payments (plate, amount, method, reference, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (plate, result.amount, result.method, result.reference, status_str, result.timestamp))
            db.conn.commit()
            return cur.lastrowid
