#################


"""
==============================================
  pricing_engine.py
  Dynamic Surge Pricing Engine
  Smart Parking System — Graduation Project
==============================================
  Automatic price adjustment based on occupancy.
  Supports: Surge tiers, Loyalty discount,
  Pre-booking discount, VIP discount,
  Surge prediction, 7-day history.
==============================================
"""

import json as _json
import math
from datetime import datetime, timedelta

from config import NUM_FLOORS, NUM_SLOTS


# ══════════════════════════════════════════════
#   TIER COLOR / EMOJI MAPS
# ══════════════════════════════════════════════

TIER_COLORS = {
    "normal": "#22c55e",
    "medium": "#f59e0b",
    "high":   "#ef4444",
    "surge":  "#dc2626",
}

TIER_EMOJIS = {
    "normal": "🟢",
    "medium": "🟡",
    "high":   "🔴",
    "surge":  "🚨",
}

TIER_LABELS = {
    "normal": "NORMAL",
    "medium": "MEDIUM DEMAND",
    "high":   "HIGH DEMAND",
    "surge":  "SURGE PRICING",
}


# ══════════════════════════════════════════════
#   DYNAMIC PRICING ENGINE
# ══════════════════════════════════════════════

VEHICLE_MULTIPLIERS = {
    "bike":  0.5,
    "car":   1.0,
    "truck": 2.0
}

class DynamicPricingEngine:
    """
    Calculates real-time parking fees based on lot occupancy.

    Pricing tiers scale with demand. Additional discounts apply
    for loyalty customers, pre-booked slots, and VIP plates.
    """

    # ── Tier Definitions ──────────────────────────────────────────────────────
    TIERS = [
        {"min_pct":  0, "max_pct":  50, "multiplier": 1.0, "label": "normal"},
        {"min_pct": 50, "max_pct":  75, "multiplier": 1.6, "label": "medium"},
        {"min_pct": 75, "max_pct":  90, "multiplier": 2.4, "label": "high"},
        {"min_pct": 90, "max_pct": 101, "multiplier": 3.6, "label": "surge"},
    ]

    # ── Parameters ────────────────────────────────────────────────────────────
    BASE_FEE          = 5.0   # EGP / hour at normal rate
    LOYALTY_THRESHOLD = 3     # visits / 7 days to qualify
    LOYALTY_DISCOUNT  = 0.15  # 15 %
    PREBOOKING_DISC   = 0.10  # 10 %
    VIP_DISCOUNT      = 0.20  # 20 %
    PREDICTION_AHEAD  = 30    # minutes look-ahead for surge warning
    enabled           = True  # master toggle

    # ── Tier Resolution ───────────────────────────────────────────────────────

    def get_current_tier(self, occupancy_pct: float) -> dict:
        """
        Return the pricing tier dict for a given occupancy percentage.

        Parameters:
            occupancy_pct : float  0.0 – 100.0

        Returns:
            dict  {"label", "multiplier", "color", "emoji",
                   "min_pct", "max_pct", "current_rate"}
        """
        for tier in self.TIERS:
            if tier["min_pct"] <= occupancy_pct < tier["max_pct"]:
                r = dict(tier)
                r["color"]        = TIER_COLORS[tier["label"]]
                r["emoji"]        = TIER_EMOJIS[tier["label"]]
                r["current_rate"] = round(self.BASE_FEE * tier["multiplier"], 2)
                return r
        # Fallback → full surge
        r = dict(self.TIERS[-1])
        r["color"]        = TIER_COLORS["surge"]
        r["emoji"]        = TIER_EMOJIS["surge"]
        r["current_rate"] = round(self.BASE_FEE * r["multiplier"], 2)
        return r

    def get_recommended_price_display(self, occupancy_pct: float) -> str:
        """
        One-line rate string for the UI status card.

        Returns:
            str  e.g. "Current Rate: 12 EGP/h  🔴 HIGH DEMAND"
        """
        t = self.get_current_tier(occupancy_pct)
        return f"Current Rate: {t['current_rate']} EGP/h  {t['emoji']} {TIER_LABELS[t['label']]}"

    # ── Fee Calculation ───────────────────────────────────────────────────────

    def calculate_dynamic_fee(
        self,
        entry_time: str,
        exit_time: str,
        plate: str,
        is_vip: bool,
        db,
        occupancy_pct: float = 0.0,
        has_prebooking: bool = False,
        vtype: str = "car",
    ) -> dict:
        """
        Full fee calculation with all discounts applied.

        Parameters:
            entry_time     : str   "YYYY-MM-DD HH:MM:SS"
            exit_time      : str   "YYYY-MM-DD HH:MM:SS" or None → uses now
            plate          : str
            is_vip         : bool
            db             : ParkingDB instance
            occupancy_pct  : float  current lot occupancy 0–100
            has_prebooking : bool   pre-booking discount flag
            vtype          : str    "bike", "car", "truck"

        Returns:
            dict  {duration_m, base_fee, dynamic_fee, tier, multiplier,
                   loyalty_discount, prebooking_discount, vip_discount,
                   total_discount, final_fee, breakdown, savings}
        """
        fmt        = "%Y-%m-%d %H:%M:%S"
        entry_dt   = datetime.strptime(entry_time, fmt)
        exit_dt    = datetime.strptime(exit_time, fmt) if exit_time else datetime.now()
        duration_m = max(1, int((exit_dt - entry_dt).total_seconds() / 60))

        tier       = self.get_current_tier(occupancy_pct)
        
        # Base multiplier from occupancy
        base_multiplier = tier["multiplier"] if self.enabled else 1.0
        
        # Vehicle type multiplier
        v_mult = VEHICLE_MULTIPLIERS.get(vtype.lower(), 1.0)
        
        multiplier = round(base_multiplier * v_mult, 2)

        # Use math.ceil for billing hours (standard practice)
        duration_h = math.ceil(duration_m / 60)
        
        base_fee    = round(duration_h * self.BASE_FEE, 2)
        dynamic_fee = round(duration_h * self.BASE_FEE * multiplier, 2)

        # ── Discounts ─────────────────────────────────────────────────────
        loyalty_visits      = self.get_loyalty_visits(plate, db)
        has_loyalty         = loyalty_visits >= self.LOYALTY_THRESHOLD
        loyalty_disc        = round(dynamic_fee * self.LOYALTY_DISCOUNT, 2) if has_loyalty else 0.0
        prebooking_disc     = round(dynamic_fee * self.PREBOOKING_DISC, 2)  if has_prebooking else 0.0
        vip_disc            = round(dynamic_fee * self.VIP_DISCOUNT, 2)     if is_vip else 0.0

        total_discount = round(loyalty_disc + prebooking_disc + vip_disc, 2)
        final_fee      = max(0.0, round(dynamic_fee - total_discount, 2))
        savings        = round(final_fee - base_fee, 2)  # negative = cheaper than normal

        # ── Breakdown Lines ───────────────────────────────────────────────
        h_str     = f"{duration_m // 60}h {duration_m % 60}m"
        breakdown = [
            f"Duration       : {h_str} ({duration_m} min) -> billed {duration_h}h",
            f"Vehicle Type   : {vtype.upper()} ({v_mult}x)",
            f"Base rate      : {self.BASE_FEE} EGP/h",
            f"Tier           : {tier['label'].upper()} {tier['emoji']}",
            f"Multiplier     : {multiplier}x  →  {round(self.BASE_FEE * multiplier, 2)} EGP/h",
            f"Gross fee      : {dynamic_fee} EGP",
        ]
        if loyalty_disc:
            breakdown.append(f"Loyalty disc.  : -{loyalty_disc} EGP  ({loyalty_visits} visits/wk)")
        if prebooking_disc:
            breakdown.append(f"Pre-book disc. : -{prebooking_disc} EGP")
        if vip_disc:
            breakdown.append(f"VIP discount   : -{vip_disc} EGP  (20%)")
        breakdown.append("─" * 35)
        breakdown.append(f"TOTAL FEE      : {final_fee} EGP")

        return {
            "duration_m":          duration_m,
            "base_fee":            base_fee,
            "dynamic_fee":         dynamic_fee,
            "tier":                tier["label"],
            "multiplier":          multiplier,
            "loyalty_discount":    loyalty_disc,
            "prebooking_discount": prebooking_disc,
            "vip_discount":        vip_disc,
            "total_discount":      total_discount,
            "final_fee":           final_fee,
            "breakdown":           breakdown,
            "savings":             savings,
        }

    # ── Loyalty ───────────────────────────────────────────────────────────────

    def get_loyalty_visits(self, plate: str, db) -> int:
        """
        Count completed sessions for this plate in the last 7 days.

        Returns:
            int  visit count
        """
        try:
            week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
            with db._lock:
                cur = db.conn.cursor()
                cur.execute(
                    """SELECT COUNT(*) FROM sessions
                       WHERE plate=? AND exit_time IS NOT NULL
                       AND entry_time >= ?""",
                    (plate, week_ago),
                )
                return cur.fetchone()[0]
        except Exception:
            return 0

    def has_confirmed_booking(self, plate: str, db) -> bool:
        """
        True if plate has at least one confirmed booking in DB.
        """
        try:
            with db._lock:
                cur = db.conn.cursor()
                cur.execute(
                    "SELECT COUNT(*) FROM bookings WHERE plate=? AND confirmed=1",
                    (plate,),
                )
                return cur.fetchone()[0] > 0
        except Exception:
            return False

    # ── Surge Prediction ──────────────────────────────────────────────────────

    def predict_upcoming_surge(self, predictor, db, current_occ_pct: float = 0.0) -> dict:
        """
        Look PREDICTION_AHEAD minutes ahead and warn if surge is expected.

        Parameters:
            predictor       : OccupancyPredictor
            db              : ParkingDB
            current_occ_pct : float (optional) current occupancy to add predictions to

        Returns:
            dict  {surge_expected, minutes_until, predicted_pct, tier, message}
        """
        empty = {"surge_expected": False, "minutes_until": 0,
                 "predicted_pct": 0.0, "tier": "normal", "message": ""}
        try:
            preds = predictor.predict_next_hours(1)
            if not preds:
                return empty

            TOTAL = (NUM_FLOORS * NUM_SLOTS) or 1  # Avoid division by zero
            
            # Predict how many new entries in the next hour
            predicted_entries = preds[0][1]
            
            # Estimated occupancy = current + predicted entries (rough estimate)
            # We assume some exits too, so let's say 20% of entries are offset by exits
            estimated_inflow_pct = (predicted_entries / TOTAL) * 100
            final_predicted_pct  = min(100.0, current_occ_pct + estimated_inflow_pct)
            
            tier           = self.get_current_tier(final_predicted_pct)
            surge_expected = tier["label"] in ("high", "surge") and final_predicted_pct > current_occ_pct + 5

            message = ""
            if surge_expected:
                message = (f"⚠️ Surge expected in ~{self.PREDICTION_AHEAD} min  |  "
                           f"Predicted Load → {int(final_predicted_pct)}%  "
                           f"{tier['emoji']} {tier['label'].upper()}")

            return {
                "surge_expected": surge_expected,
                "minutes_until":  self.PREDICTION_AHEAD if surge_expected else 0,
                "predicted_pct":  round(final_predicted_pct, 1),
                "tier":           tier["label"],
                "message":        message,
            }
        except Exception as e:
            print(f"[PricingEngine] Prediction Error: {e}")
            return empty

    # ── Pricing History ───────────────────────────────────────────────────────

    def get_pricing_history(self, db, days: int = 7) -> list:
        """
        Aggregate avg multiplier per day from pricing_log.

        Returns:
            list[dict]  [{"date", "avg_multiplier", "avg_tier", "revenue"}, ...]
        """
        try:
            with db._lock:
                cur = db.conn.cursor()
                cur.execute(
                    """SELECT date(entry_time) as day,
                              AVG(multiplier)   as avg_mult,
                              SUM(final_fee)    as rev
                       FROM pricing_log
                       WHERE date(entry_time) >= date('now', ?)
                       GROUP BY day ORDER BY day""",
                    (f"-{days} days",),
                )
                rows = cur.fetchall()
            result = []
            for r in rows:
                avg_m = round(r["avg_mult"] or 1.0, 2)
                tier  = self.get_current_tier((avg_m - 1.0) / 2.6 * 100)["label"]
                result.append({
                    "date":           r["day"],
                    "avg_multiplier": avg_m,
                    "avg_tier":       tier,
                    "revenue":        round(r["rev"] or 0.0, 2),
                })
            return result
        except Exception:
            return []

    def log_pricing_decision(self, db, plate, entry_time, exit_time,
                             occupancy_pct, fee_result: dict):
        """
        Persist a pricing decision row to pricing_log.

        Parameters:
            db            : ParkingDB
            plate         : str
            entry_time    : str
            exit_time     : str
            occupancy_pct : float
            fee_result    : dict  from calculate_dynamic_fee()
        """
        now       = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        discounts = _json.dumps({
            "loyalty":    fee_result.get("loyalty_discount", 0),
            "prebooking": fee_result.get("prebooking_discount", 0),
            "vip":        fee_result.get("vip_discount", 0),
        })
        try:
            with db._lock:
                db.conn.execute(
                    """INSERT INTO pricing_log
                       (plate, entry_time, exit_time, occupancy_pct,
                        tier, multiplier, base_fee, final_fee, discounts, logged_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (plate, entry_time, exit_time, occupancy_pct,
                     fee_result["tier"], fee_result["multiplier"],
                     fee_result["base_fee"], fee_result["final_fee"],
                     discounts, now),
                )
                db.conn.commit()
        except Exception:
            pass


# ══════════════════════════════════════════════
#   STANDALONE HELPER  (imported in billing.py)
# ══════════════════════════════════════════════

def calculate_fee_with_engine(entry, exit_, plate, is_vip, db,
                               engine=None, occupancy_pct=0.0):
    """
    Drop-in replacement for BillingManager.calculate_fee() that uses
    DynamicPricingEngine when available and enabled.

    Parameters:
        entry         : str   entry_time
        exit_         : str   exit_time or None
        plate         : str
        is_vip        : bool
        db            : ParkingDB
        engine        : DynamicPricingEngine | None
        occupancy_pct : float

    Returns:
        (duration_m: int, final_fee: float)
    """
    if engine and engine.enabled:
        has_pre = engine.has_confirmed_booking(plate, db)
        # Try to get vtype from session if possible
        vtype = "car"
        sess = db.get_open_session(plate)
        if sess and "vehicle_type" in sess.keys():
            vtype = sess["vehicle_type"]
            
        result  = engine.calculate_dynamic_fee(
            entry, exit_, plate, is_vip, db,
            occupancy_pct=occupancy_pct,
            has_prebooking=has_pre,
            vtype=vtype
        )
        return result["duration_m"], result["final_fee"]

    # ── Fallback: standard flat rate ──────────────────────────────────────
    fmt  = "%Y-%m-%d %H:%M:%S"
    e    = datetime.strptime(entry, fmt)
    x    = datetime.strptime(exit_, fmt) if exit_ else datetime.now()
    mins = max(1, int((x - e).total_seconds() / 60))
    fee  = round((mins / 60) * 5.0 * (0.80 if is_vip else 1.0), 2)
    return mins, fee