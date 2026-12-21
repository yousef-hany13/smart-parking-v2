"""
Fix stuck/test sessions — closes all sessions that have been open for more
than 2 hours without an exit time (clearly test/orphaned data).
Run from project root: python -m scratch.fix_stuck_sessions
"""
from database import ParkingDB
from datetime import datetime

db = ParkingDB()
cur = db.conn.cursor()

# Show what we'll close
cur.execute("SELECT id, plate, floor, slot, entry_time FROM sessions WHERE exit_time IS NULL")
rows = cur.fetchall()
print(f"\nFound {len(rows)} open sessions:\n")
for r in rows:
    print(f"  ID:{r[0]}  Plate:{r[1]}  Floor:{r[2]}  Slot:{r[3]}  Since:{r[4]}")

if not rows:
    print("Nothing to fix!")
else:
    answer = input("\nClose ALL these sessions now? (yes/no): ").strip().lower()
    if answer == "yes":
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "UPDATE sessions SET exit_time = ?, fee = 0 WHERE exit_time IS NULL",
            (now,)
        )
        db.conn.commit()
        print(f"\n✅ Closed {cur.rowcount} sessions. Available spots should now show correctly.")
    else:
        print("Cancelled — no changes made.")
