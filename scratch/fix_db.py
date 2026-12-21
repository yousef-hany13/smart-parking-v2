import sqlite3
import os

DB_PATH = "parking_data.db"

def fix_database():
    if not os.path.exists(DB_PATH):
        print("DB not found")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    
    # 1. Close sessions for slots that are out of bounds or just close all to reset
    # Given the user's issue, closing all open sessions is the safest way to "re-sync"
    print("Closing all open sessions to re-sync with current configuration...")
    conn.execute("UPDATE sessions SET exit_time = datetime('now'), fee = 0 WHERE exit_time IS NULL")
    
    # 2. Delete old bookings that are in the past
    print("Cleaning up old bookings...")
    conn.execute("DELETE FROM bookings WHERE depart_time < datetime('now')")
    
    conn.commit()
    conn.close()
    print("Database fixed successfully.")

if __name__ == "__main__":
    fix_database()
