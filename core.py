# create_building, ai_route, enter/exit logic######
"""
==============================================
  Smart Parking System — core.py
  Pure parking logic — no UI, no DB, no I/O.

  This module owns the in-memory building state
  and the AI routing algorithm.  Everything here
  is a plain Python dict or function — easy to
  unit-test without launching the GUI.
==============================================

  The "building" object
  ─────────────────────
  A nested dict:  building[floor][slot] → SlotInfo dict

  SlotInfo keys
  ─────────────
    status      : "FREE" | "OCCUPIED"
    plate       : str | None          — licence plate when occupied
    reserved    : bool                — True = pre-booked, blocks AI routing
    ai_assigned : bool                — True = slot chosen by ai_route()
    session_id  : int | None          — DB row id from ParkingDB.log_entry()

  Public API
  ──────────
    create_building()              → building dict
    building_enter(building, plate, current_floor) → (ok, floor, slot, msg)
    building_exit(building, plate)                 → (ok, floor, slot, msg)
    building_stats(building)       → stats dict
    find_plate(building, plate)    → (floor, slot) | (None, None)
    is_full(building)              → bool
    occupied_slots(building)       → [(floor, slot), ...]
    free_slots(building)           → [(floor, slot), ...]
==============================================
"""

import random
from typing import Optional

from config import NUM_FLOORS, NUM_SLOTS, VIP_PLATES


# ══════════════════════════════════════════════════════════════════════════════
#   BUILDING FACTORY
# ══════════════════════════════════════════════════════════════════════════════

def create_building() -> dict:
    """
    Allocate a fresh in-memory building with every slot FREE.

    Returns
    -------
    dict  →  building[floor][slot] = SlotInfo
             floors: 1 .. NUM_FLOORS
             slots:  1 .. NUM_SLOTS
    """
    return {
        f: {
            s: {
                "status":      "FREE",
                "plate":       None,
                "reserved":    False,
                "ai_assigned": False,
                "session_id":  None,
            }
            for s in range(1, NUM_SLOTS + 1)
        }
        for f in range(1, NUM_FLOORS + 1)
    }


# ══════════════════════════════════════════════════════════════════════════════
#   AI ROUTING
# ══════════════════════════════════════════════════════════════════════════════

def ai_route(building: dict, plate: str, current_floor: int = 1) -> Optional[tuple]:
    """
    Choose the best available slot for a car arriving at `current_floor`.

    Algorithm
    ─────────
    1. VIP priority  — VIP plates always get Floor 1 Slot 1 if it is free
                       and not reserved.  Falls through to normal routing
                       if that slot is taken.
    2. Nearest floor — sort floors by |floor - current_floor| ascending,
                       so the elevator travels the fewest floors possible.
    3. First slot    — within each floor, pick the lowest slot number.
    4. Skip reserved — reserved slots are never assigned by the AI.

    Parameters
    ----------
    building      : the live building dict (mutated by building_enter/exit)
    plate         : licence plate string
    current_floor : floor where the elevator / entrance currently sits

    Returns
    -------
    (floor, slot) tuple  or  None if the building is completely full / blocked
    """
    # ── VIP fast-path: Floor 1 Slot 1 ────────────────────────────────────────
    if plate in VIP_PLATES:
        vip_slot = building[1][1]
        if vip_slot["status"] == "FREE" and not vip_slot["reserved"]:
            return (1, 1)
        # VIP slot unavailable → fall through to normal nearest-floor logic

    # ── Nearest-floor search ──────────────────────────────────────────────────
    floors_by_distance = sorted(
        range(1, NUM_FLOORS + 1),
        key=lambda f: abs(f - current_floor),
    )

    for f in floors_by_distance:
        for s in range(1, NUM_SLOTS + 1):
            slot = building[f][s]
            if slot["status"] == "FREE" and not slot["reserved"]:
                return (f, s)

    return None   # building is full or all free slots are reserved


# ══════════════════════════════════════════════════════════════════════════════
#   ENTER
# ══════════════════════════════════════════════════════════════════════════════

def building_enter(
    building:      dict,
    plate:         str,
    current_floor: int = 1,
) -> tuple:
    """
    Park a car in the best available slot chosen by ai_route().
    Mutates the building dict in-place.

    Parameters
    ----------
    building      : live building dict
    plate         : licence plate string
    current_floor : floor the elevator is currently on (affects slot choice)

    Returns
    -------
    (ok, floor, slot, message)

    ok      : bool   — True on success
    floor   : int | None
    slot    : int | None
    message : str    — human-readable log line shown in the activity log

    Examples
    --------
    >>> ok, fl, sl, msg = building_enter(building, "ABC-123", current_floor=2)
    >>> # msg → "ABC-123 -> Floor 2 Slot 1 | No elevator needed"
    >>> ok, fl, sl, msg = building_enter(building, "VIP-001", current_floor=1)
    >>> # msg → "VIP-001 -> Floor 1 Slot 1 [VIP] | No elevator needed"
    """
    # ── Full check ────────────────────────────────────────────────────────────
    total_capacity = NUM_FLOORS * NUM_SLOTS
    occupied_count = sum(
        1
        for f in building.values()
        for s in f.values()
        if s["status"] == "OCCUPIED"
    )
    if occupied_count >= total_capacity:
        return False, None, None, "BUILDING FULL"

    # ── AI picks a slot ───────────────────────────────────────────────────────
    result = ai_route(building, plate, current_floor)
    if result is None:
        return False, None, None, "No available slot (all free slots reserved)"

    floor, slot = result

    # ── Mark slot as occupied ─────────────────────────────────────────────────
    building[floor][slot].update(
        status      = "OCCUPIED",
        plate       = plate,
        ai_assigned = True,
    )

    # ── Build log message ─────────────────────────────────────────────────────
    vip_tag     = " [VIP]" if plate in VIP_PLATES else ""
    travel      = abs(floor - current_floor)
    elev_note   = f" | Elevator: {travel} floor(s)" if travel else " | No elevator needed"
    message     = f"{plate} -> Floor {floor} Slot {slot}{vip_tag}{elev_note}"

    return True, floor, slot, message


# ══════════════════════════════════════════════════════════════════════════════
#   EXIT
# ══════════════════════════════════════════════════════════════════════════════

def building_exit(
    building: dict,
    plate:    Optional[str] = None,
) -> tuple:
    """
    Remove a car from the building.
    Mutates the building dict in-place.

    Two modes
    ─────────
    • plate is given  → find that specific car and free its slot.
    • plate is None   → pick a random occupied slot (used by scenarios /
                        the "Exit" button when no plate is typed).

    Parameters
    ----------
    building : live building dict
    plate    : licence plate, or None for random exit

    Returns
    -------
    (ok, floor, slot, message)

    ok      : bool
    floor   : int | None
    slot    : int | None
    message : str
    """
    # ── Specific plate ────────────────────────────────────────────────────────
    if plate:
        for f in range(1, NUM_FLOORS + 1):
            for s in range(1, NUM_SLOTS + 1):
                if building[f][s]["plate"] == plate:
                    _free_slot(building, f, s)
                    return True, f, s, f"Car {plate} exited Floor {f} Slot {s}"
        return False, None, None, f"Plate {plate} not found in building"

    # ── Random exit ───────────────────────────────────────────────────────────
    occ = occupied_slots(building)
    if not occ:
        return False, None, None, "No cars to exit — building is empty"

    f, s  = random.choice(occ)
    plate = building[f][s]["plate"]
    _free_slot(building, f, s)
    return True, f, s, f"Car {plate} exited Floor {f} Slot {s}"


def _free_slot(building: dict, floor: int, slot: int):
    """
    Internal helper — reset a slot to FREE state.
    Keeps the `reserved` flag untouched so pre-booked slots
    remain reserved after the car leaves.
    """
    building[floor][slot].update(
        status      = "FREE",
        plate       = None,
        ai_assigned = False,
        session_id  = None,
        # NOTE: reserved is intentionally NOT reset here.
        # A reserved slot stays reserved until manually toggled.
    )


# ══════════════════════════════════════════════════════════════════════════════
#   QUERY HELPERS  (read-only — never mutate the building)
# ══════════════════════════════════════════════════════════════════════════════

def is_full(building: dict) -> bool:
    """Return True if every slot is OCCUPIED."""
    return all(
        s["status"] == "OCCUPIED"
        for f in building.values()
        for s in f.values()
    )


def occupied_slots(building: dict) -> list:
    """
    Return a list of (floor, slot) tuples for every OCCUPIED slot.

    Example
    -------
    >>> occupied_slots(building)
    [(1, 1), (1, 3), (2, 2)]
    """
    return [
        (f, s)
        for f in range(1, NUM_FLOORS + 1)
        for s in range(1, NUM_SLOTS + 1)
        if building[f][s]["status"] == "OCCUPIED"
    ]


def free_slots(building: dict) -> list:
    """
    Return a list of (floor, slot) tuples for every FREE and non-reserved slot.
    These are the slots the AI can assign.
    """
    return [
        (f, s)
        for f in range(1, NUM_FLOORS + 1)
        for s in range(1, NUM_SLOTS + 1)
        if building[f][s]["status"] == "FREE"
        and not building[f][s]["reserved"]
    ]


def find_plate(building: dict, plate: str) -> tuple:
    """
    Locate a plate in the building.

    Returns
    -------
    (floor, slot) if found, or (None, None) if not parked.
    """
    for f in range(1, NUM_FLOORS + 1):
        for s in range(1, NUM_SLOTS + 1):
            if building[f][s]["plate"] == plate:
                return f, s
    return None, None


def building_stats(building: dict) -> dict:
    """
    Return a quick snapshot of the building state.
    Used by the GUI to update the KPI cards and status badge.

    Returns
    -------
    {
      "total"    : int,   total slots
      "occupied" : int,
      "free"     : int,   free AND not reserved
      "reserved" : int,   reserved AND currently FREE
      "pct"      : int,   occupancy percentage 0-100
    }
    """
    total    = NUM_FLOORS * NUM_SLOTS
    occupied = sum(
        1 for f in building.values()
        for s in f.values() if s["status"] == "OCCUPIED"
    )
    reserved = sum(
        1 for f in building.values()
        for s in f.values()
        if s["reserved"] and s["status"] == "FREE"
    )
    free = total - occupied
    pct  = int(occupied / total * 100) if total else 0

    return {
        "total":    total,
        "occupied": occupied,
        "free":     free,
        "reserved": reserved,
        "pct":      pct,
    }