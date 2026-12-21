from database import ParkingDB
db = ParkingDB()
cur = db.conn.cursor()
cur.execute("SELECT COUNT(*) FROM sessions WHERE exit_time IS NULL")
print("Open sessions after fix:", cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM sessions")
print("Total sessions in DB:", cur.fetchone()[0])
